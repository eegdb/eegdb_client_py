# eegdb_client_py

Python CLI, desktop GUI, and notebook client for [EEGDB](https://github.com/eegdb/eegdb). Upload EDF/BDF/FIF/Curry/BrainVision/EEGLAB/XDF,
download EDF/FIF/NPZ, and query events, epochs, and quality.

## Install from source

Use Python 3.10 or newer. Remote commands connect to a running [EEGDB server](https://github.com/eegdb/eegdb). See its quickstart for a local TLS certificate, administrator account, and synthetic EDF file.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .             # CLI and notebook helpers
# For the desktop interface:
python -m pip install '.[gui]'
# For contributors running the GUI tests:
python -m pip install -e '.[gui,dev]'
```

On Windows PowerShell, activate the environment with `.venv\Scripts\Activate.ps1`. Add the `arrow` extra for Arrow IPC support. For embedded storage, install a compatible platform wheel as described below.

## License

The client source uses [Apache-2.0](LICENSE). The optional desktop interface uses PyQt6 and PyQt6-Fluent-Widgets. Before distributing a combined desktop bundle, document the applicable third-party licenses and provide their notices and corresponding source as required by the applicable terms. For a bundle that includes a separately installed codec, include the [WavPack notice](THIRD_PARTY_LICENSES/WAVPACK-LICENSE).

## Desktop GUI

The GUI is a Fluent side-nav app with Connect, Upload, Browse, and Review pages.
Review plots a channel window with quality overlays, previews PSD and ERP
results, edits the complete event table, runs the server quality scan, and
records, reviews, corrects, or deletes quality annotations. Browse can edit
Study metadata or delete a Study after confirmation.

```bash
eegdb-client-gui
```

Connect to your EEGDB host, pick a file, set study attributes, then upload or
download. Host, port, database, and username are remembered with `QSettings`;
the account password is not saved.

When server auth is enabled, fill in the global account username and password.
The client logs in over HTTPS, then uses the short-lived token on the TLS TCP connection.

## CLI

These Bash examples use the server quickstart and its development certificate. For a remote server, set the host, HTTPS endpoint, and account to match your deployment.

```bash
export SSL_CERT_FILE=/absolute/path/to/eegdb/tls.crt
read -rsp 'EEGDB password: ' EEGDB_PASSWORD; printf '\n'
eegdb() {
  eegdb-client --host localhost --http-url https://localhost:8080 \
    --database default --username admin --password "$EEGDB_PASSWORD" "$@"
}

eegdb health
eegdb upload /path/to/eegdb/testdata/sample.edf --lab demo
eegdb list
read -rp "Study ID from upload: " STUDY_ID
eegdb download "$STUDY_ID" -o out.edf
unset EEGDB_PASSWORD
```

Run `eegdb-client --help` for directory, BIDS, LSL, and multi-study export commands.

Uploads are resumable by default. The client records a local checkpoint after
each complete time window and reuses the partial server Study when the same
file and target are retried. Use `--no-resume` to start without recovery, or
`--checkpoint PATH` to choose the single-file upload checkpoint location.
`import-dir` continues after individual failures; rerunning the same command
resumes incomplete files.

Downloads use server-side decoding by default. `--local-decode` is available for deployments that supply a compatible `eegdb_codec` Python package separately. The current codec repository ships a Go API and a C decoder ABI. In local-decode mode, `--codec` sets the server batch encoding to one of `lz4`, `zstd`, `flac`, `wavpack`, `fast`, `balanced`, or `smallest`.

Supported upload formats: `.edf`, `.bdf`, `.fif`, BrainVision (`.vhdr`),
EEGLAB (`.set`), XDF (`.xdf`), and Curry (`.cdt`, `.ceo`, `.dap`, `.rs3`,
`.rs4`). `import-bids` discovers BIDS EEG recordings, maps filename entities
to Study attributes, and imports the matching `events.tsv` annotations.
`upload-lsl` resolves an LSL stream by name or type, captures a bounded segment,
and uploads it as a Study.

Uploads read signal windows on demand. Downloads stage batches in temporary
disk-backed arrays before writing the selected format, so transfer memory usage
does not grow with the full recording size. Downloads therefore need temporary
disk space roughly equal to the uncompressed signal data.

FLOAT channels are uploaded as-is over TCP. Compression, including `uv0.1`
lossy FLOAT compression, is configured on the EEGDB server.

Common options: `--host`, `--port`, `--database`, `--http-url`, `--username`,
`--password`, and `-v`. Use `--insecure-skip-tls-verify` only with a local
self-signed development certificate.

### Embedded local storage

Build a platform wheel using the [storage Python instructions](https://github.com/eegdb/eegdb-storage/tree/main/bindings/python) and install it into the client environment to use a local database directory:

```bash
python -m pip install /path/to/eegdb-storage/dist/python/eegdb_storage-*.whl
eegdb-client --backend local --storage-path ./recording-db list
eegdb-client --backend local --storage-path ./recording-db upload recording.fif
read -rp "Study ID from upload: " STUDY_ID
eegdb-client --backend local --storage-path ./recording-db download "$STUDY_ID" -o out.npz -f npz
```

A local storage directory is process-exclusive. Do not open a directory that
is currently in use by an EEGDB server or another client process. Embedded mode
does not use server authentication. `--local-decode` is TCP-only because local
reads are already decoded by the storage library.

## Logs

Both the GUI and CLI write rotating logs to the platform user log directory.
On Linux the default is typically:

```text
~/.local/state/EEGDBClient/log/eegdb-client.log
```

Use `-v` for debug-level CLI and file logs, or `--log-file PATH` to select a
different CLI log file. Logs rotate at 5 MiB and retain three backups. Account
passwords and access tokens are never logged.

## Epoch analysis helper

`EEGDBEpochs` wraps the server epoch API response as a NumPy tensor shaped
`(epochs, channels, samples)`, provides averaging, and can convert to
`mne.EpochsArray`.

```python
from eegdb_client import EEGDBEpochs

epochs = EEGDBEpochs.from_http(
    "https://localhost:8080",
    "STUDY_ID",
    database="default",
    username="reader",
    password="ACCOUNT_PASSWORD",
    channels=[0, 1],
    event_type="stimulus",
    code="target",
    pre_ms=200,
    post_ms=800,
    reject_artifact=True,
)

average = epochs.average()
mne_epochs = epochs.to_mne()
```

You can also use `EEGDBEpochs.from_server(client, ...)` with any client object
that implements `query_epochs(...)`.

For long recordings, iterate aligned multi-channel chunks and convert only the
current chunk to Pandas or Arrow:

```python
from eegdb_client.analysis import EEGDBTrials

for chunk in client.iter_signal_chunks(
    "STUDY_ID", [0, 1], start=0, end=100_000, chunk_samples=4096
):
    frame = chunk.to_pandas()

trials = EEGDBTrials.from_server(client, "STUDY_ID", condition="target")
trial_frame = trials.to_pandas()
```

`eegdb_client.analysis.read_arrow_table(...)` reads the server's Arrow IPC
channel export when the optional `pyarrow` package is installed.

## HTTP query helper

Network uploads and downloads use TCP. Use `EEGDBQueryClient` for HTTP queries. The following example requires read access to the database. Use the trust settings from the CLI quickstart.

```python
from eegdb_client import EEGDBQueryClient

client = EEGDBQueryClient(
    "https://localhost:8080",
    database="default",
    username="reader",
    password="ACCOUNT_PASSWORD",
)

studies = client.list_studies()
study = client.get_study("STUDY_ID")
events = client.query_events("STUDY_ID", event_type="stimulus", code="target")
quality = client.quality_scores("STUDY_ID", channels=[0, 1], range_samples=1024)
psd = client.query_psd("STUDY_ID", channels=[0, 1], idx_start=0, idx_end=4096)

```

`replace_events(study_id, events)` requires write access and replaces the entire event table. An empty list clears it. To edit events, fetch the full event table without filters, apply the changes, and submit the complete list. Use a test Study when trying a replacement. `submit_job` and `get_job` require a global administrator account.

## Authentication

EEGDB uses global accounts and TLS. The client posts the username and password
to `https://HOST:HTTP_PORT/api/v1/auth/login`, receives a
short-lived access token, then sends it as `AuthRequest.access_token` on the TLS
TCP connection. Tokens expire and stop working immediately when the account is
disabled. User identities are global, while ordinary users receive read or
write permission per database. Administrators can access every database and
all process/account-management interfaces. Grant changes affect existing
tokens immediately.

## Build standalone app

Linux:

```bash
chmod +x scripts/build_linux.sh
./scripts/build_linux.sh
# Output: dist/EEGDBClient/
# To build inside a virtual environment:
PYTHON_BIN=.venv/bin/python ./scripts/build_linux.sh
```

macOS:

```bash
chmod +x scripts/build_macos.sh
./scripts/build_macos.sh
# Output: dist/EEGDBClient.app and dist/EEGDBClient-macos-<arch>.zip
```

The macOS script applies an ad-hoc signature by default. Set
`MACOS_SIGN_IDENTITY` to a Developer ID Application identity for release
signing; Apple notarization is still required for a warning-free public
download.

Windows:

```powershell
scripts/build_windows.ps1
```

The Windows installer script is `scripts/eegdb_client.iss`.
The standalone app includes the native local decoder when the optional
`eegdb_codec` wheel is installed at build time; network download remains
available without it.

## Related

- [EEGDB server](https://github.com/eegdb/eegdb)
- [eegdb-codec](https://github.com/eegdb/eegdb-codec)
- [eegdb-storage](https://github.com/eegdb/eegdb-storage)
- [go-edflib](https://github.com/eegdb/go-edflib)
