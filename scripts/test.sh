#!/usr/bin/env bash
# Run the smoke test against the pinned bpy wheel (see .blender-version).
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/venv.sh

scripts/ensure-venv.sh

# PYO3_PYTHON is a stable path into .venv, so its value doesn't change when
# the pinned python version does. pyo3 only regenerates its interpreter
# config when a watched env var changes value, so carry the version in the
# signature — otherwise a python bump links against a stale libpython.
export PYO3_ENVIRONMENT_SIGNATURE="cpython-$PY"
export PYO3_PYTHON="$VENV_PYTHON"

# On windows the test binary links python3.dll dynamically, and that lives
# in the base install (the venv only has a launcher). Make it findable.
if [ "$ON_WINDOWS" = 1 ]; then
    BASE_PREFIX=$("$VENV_PYTHON" -c 'import sys; print(sys.base_prefix)')
    export PATH="$(cygpath -u "$BASE_PREFIX"):$PATH"
fi

# The test embeds the venv's python, so build for the wheel's architecture
# (the rust host triple may differ, e.g. rosetta rustup on arm64). When the
# host already matches, skip --target so tests share artifacts with plain
# cargo build instead of compiling everything twice.
TARGET=$("$VENV_PYTHON" -c '
import platform
arch = {"arm64": "aarch64", "aarch64": "aarch64", "x86_64": "x86_64",
        "AMD64": "x86_64", "ARM64": "aarch64"}[platform.machine()]
suffix = {"Darwin": "apple-darwin", "Linux": "unknown-linux-gnu",
          "Windows": "pc-windows-msvc"}[platform.system()]
print(f"{arch}-{suffix}")')
HOST=$(rustc -vV | sed -n 's/^host: //p')

if [ "$TARGET" = "$HOST" ]; then
    exec cargo test "$@"
fi
rustup target add "$TARGET" >/dev/null 2>&1 || true
exec cargo test --target "$TARGET" "$@"
