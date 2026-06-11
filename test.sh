#!/usr/bin/env bash
# Run the smoke test against the bpy wheel in .venv (see requirements.txt).
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
    python3.11 -m venv .venv
fi
.venv/bin/pip install --quiet -r requirements.txt

# The test embeds the venv's python, so build for the wheel's architecture
# (the rust host triple may differ, e.g. rosetta rustup on arm64). When the
# host already matches, skip --target so tests share artifacts with plain
# cargo build instead of compiling everything twice.
TARGET=$(.venv/bin/python -c '
import platform
arch = {"arm64": "aarch64", "aarch64": "aarch64", "x86_64": "x86_64"}[platform.machine()]
suffix = {"Darwin": "apple-darwin", "Linux": "unknown-linux-gnu"}[platform.system()]
print(f"{arch}-{suffix}")')
HOST=$(rustc -vV | sed -n 's/^host: //p')

if [ "$TARGET" = "$HOST" ]; then
    PYO3_PYTHON="$PWD/.venv/bin/python" exec cargo test "$@"
fi
rustup target add "$TARGET" >/dev/null 2>&1 || true
PYO3_PYTHON="$PWD/.venv/bin/python" exec cargo test --target "$TARGET" "$@"
