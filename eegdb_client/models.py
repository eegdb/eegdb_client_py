from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

import numpy as np


# Data types matching eegdb-codec pkg/wire (and EEGDB SSTable / TCP).
DT_INT16 = 0x01
DT_INT24 = 0x02
DT_FLOAT32 = 0x03
DT_FLOAT64 = 0x04
DT_INT64 = 0x05


@dataclass
class StudyAttrs:
    lab: str = ""
    pi: str = ""
    device_type: str = ""
    device_serial: str = ""
    sampling_rate: str = ""
    paradigm: str = ""
    population: str = ""
    condition: str = ""
    session: str = ""
    ethics_approval: str = ""
    custom: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        if not d["custom"]:
            del d["custom"]
        return {k: v for k, v in d.items() if v}


@dataclass
class ChannelDef:
    label: str
    channel_id: int
    sample_rate: float
    data_type: int = DT_INT16
    type: str = "EEG"
    unit: str = "uV"
    physical_min: float = -32768.0
    physical_max: float = 32767.0
    digital_min: int = -32768
    digital_max: int = 32767
    scale_factor: float = 1.0
    offset: float = 0.0
    transducer: str = ""
    prefilter: str = ""
    samples_per_record: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Event:
    onset: int
    event_id: str = ""
    type: str = ""
    duration: int = 0
    channel_id: int = 0xFFFF
    code: str = ""
    description: str = ""
    trial_id: str = ""
    source: str = ""
    confidence: float = 0.0
    attributes: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        out = {
            "onset_us": self.onset,
            "duration_us": self.duration,
            "channel_id": self.channel_id,
            "code": self.code,
        }
        optional = {
            "event_id": self.event_id,
            "type": self.type,
            "description": self.description,
            "trial_id": self.trial_id,
            "source": self.source,
            "confidence": self.confidence,
            "attributes": self.attributes,
        }
        for key, value in optional.items():
            if value:
                out[key] = value
        return out

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Event":
        return cls(
            event_id=data.get("event_id", ""),
            type=data.get("type", ""),
            onset=int(data.get("onset_us", data.get("onset", 0))),
            duration=int(data.get("duration_us", data.get("duration", 0))),
            channel_id=int(data.get("channel_id", 0xFFFF)),
            code=data.get("code", ""),
            description=data.get("description", ""),
            trial_id=data.get("trial_id", ""),
            source=data.get("source", ""),
            confidence=float(data.get("confidence", 0.0) or 0.0),
            attributes={str(k): str(v) for k, v in (data.get("attributes") or {}).items()},
        )


@dataclass
class SourceFile:
    path: str
    format: str  # edf | fif
    name: str
    channels: List[ChannelDef]
    events: List[Event] = field(default_factory=list)
    patient_id: str = ""
    recording_id: str = ""
    start_time: Optional[datetime] = None
    data_record_dur_sec: float = 1.0
    channel_data: Dict[int, Any] = field(default_factory=dict)
    channel_lengths: Dict[int, int] = field(default_factory=dict)
    channel_reader: Optional[Callable[[int, int, int], np.ndarray]] = None
    close_callback: Optional[Callable[[], None]] = None
    acquisition_metadata: Optional[Dict[str, Any]] = None

    def channel_length(self, channel_id: int) -> int:
        if channel_id in self.channel_lengths:
            return int(self.channel_lengths[channel_id])
        return len(self.channel_data[channel_id])

    def read_channel(self, channel_id: int, start: int, stop: int) -> np.ndarray:
        if start < 0 or stop < start:
            raise ValueError(f"invalid channel range [{start}, {stop})")
        if self.channel_reader is not None:
            return np.asarray(self.channel_reader(channel_id, start, stop))
        return np.asarray(self.channel_data[channel_id][start:stop])

    def close(self) -> None:
        callback, self.close_callback = self.close_callback, None
        if callback is not None:
            callback()
