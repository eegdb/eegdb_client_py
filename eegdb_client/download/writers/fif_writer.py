"""Write downloaded study data to FIF via MNE."""

from __future__ import annotations

import os
import tempfile
from datetime import datetime
from typing import Any, Dict, List

import mne
import numpy as np

from mne._fiff._digitization import DigPoint

from ...models import Event


def write_fif_from_study(
    output_path: str,
    study: Dict[str, Any],
    channel_data: Dict[int, np.ndarray],
    events: List[Event],
) -> None:
    channels = study.get("channels", [])
    if not channels:
        raise ValueError("no channels")

    sfreq = float(channels[0].get("sample_rate", 256.0))
    ch_names = [str(ch.get("label", f"CH{ch['channel_id']}")) for ch in channels]
    acquisition = study.get("acquisition_metadata") or {}
    is_meg = any(ch.get("type") in {"mag", "grad", "ref_meg"} for ch in channels)
    sample_counts = {len(channel_data[ch["channel_id"]]) for ch in channels}
    if is_meg:
        if acquisition.get("version") != 1:
            raise ValueError("MEG FIF export requires acquisition metadata version 1")
        if len(sample_counts) != 1 or any(float(ch["sample_rate"]) != sfreq for ch in channels):
            raise ValueError("MEG FIF export requires aligned channels with the same sampling rate")
    sample_count = min(sample_counts)
    with tempfile.TemporaryDirectory(prefix="eegdb-fif-") as temp_dir:
        data = np.memmap(
            os.path.join(temp_dir, "channels.bin"),
            dtype=np.float64,
            mode="w+",
            shape=(len(channels), sample_count),
        )
        for i, ch in enumerate(channels):
            data[i] = channel_data[ch["channel_id"]][:sample_count]
        data.flush()

        ch_types = [ch.get("type") or "misc" for ch in channels] if is_meg else "eeg"
        info = mne.create_info(ch_names=ch_names, sfreq=sfreq, ch_types=ch_types)
        if is_meg:
            _restore_acquisition(info, channels, acquisition)
        raw = mne.io.RawArray(data, info, first_samp=acquisition.get("first_sample", 0), copy=None)
        if acquisition.get("measurement_time"):
            raw.set_meas_date(datetime.fromisoformat(acquisition["measurement_time"]))
        # Trigger events derived from the original stimulus samples remain in
        # the stimulus channel. Writing them as annotations would duplicate them on re-import.
        annotations = [event for event in events if event.source != "mne-stim"] if is_meg else events
        if annotations:
            onsets = [e.onset / 1_000_000.0 for e in annotations]
            durations = [e.duration / 1_000_000.0 for e in annotations]
            descriptions = [e.description or e.code for e in annotations]
            raw.set_annotations(mne.Annotations(onsets, durations, descriptions))
        raw.save(output_path, fmt="double" if is_meg else "single", overwrite=True)


def _restore_acquisition(info: mne.Info, channels: list, acquisition: dict) -> None:
    fiff = mne.io.constants.FIFF
    units = {"T": fiff.FIFF_UNIT_T, "T/m": fiff.FIFF_UNIT_T_M, "V": fiff.FIFF_UNIT_V}
    sensors = {sensor["channel_id"]: sensor for sensor in acquisition.get("sensors", [])}
    bads = []
    for channel, target in zip(channels, info["chs"]):
        sensor = sensors.get(channel["channel_id"])
        if sensor is None:
            continue
        unit = channel.get("unit")
        if unit in units:
            target["unit"] = units[unit]
        target["coil_type"] = sensor["coil_type"]
        target["coord_frame"] = sensor["coordinate_frame"]
        if sensor.get("location"):
            target["loc"] = np.asarray(sensor["location"], dtype=np.float64)
        if sensor.get("bad"):
            bads.append(target["ch_name"])
    transform = acquisition.get("device_to_head")
    with info._unlock():
        info["bads"] = bads
        info["dev_head_t"] = (
            mne.transforms.Transform(transform["from"], transform["to"], transform["matrix"])
            if transform else None
        )
        info["dig"] = [
            DigPoint(
                kind=point["kind"],
                ident=point["ident"],
                coord_frame=point["coordinate_frame"],
                r=np.asarray(point["position"]),
            )
            for point in acquisition.get("digitization", [])
        ] or None
