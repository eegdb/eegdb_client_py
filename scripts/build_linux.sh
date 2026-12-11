#!/usr/bin/env bash
# Build PyInstaller onedir bundle on Linux/macOS.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "${ROOT}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

"${PYTHON_BIN}" -m pip install -q pyinstaller -r requirements.txt

"${PYTHON_BIN}" -m PyInstaller --noconfirm --clean EEGDBClient.spec

echo "Build output: ${ROOT}/dist/EEGDBClient/"
echo "Run: ${ROOT}/dist/EEGDBClient/EEGDBClient"
