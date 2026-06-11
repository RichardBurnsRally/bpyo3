#!/usr/bin/env bash
# Core (addon-free) generation: writes manifest.json from the pinned
# Blender version (see requirements.txt).
set -euo pipefail
cd "$(dirname "$0")"

# The bpy wheel is built for a specific CPython version.
PYTHON=python3.11

if ! command -v "$PYTHON" >/dev/null; then
    echo "error: $PYTHON is required (the bpy wheel is built against it)" >&2
    exit 1
fi

if [ ! -d .venv ]; then
    "$PYTHON" -m venv .venv
fi
.venv/bin/pip install --quiet -r requirements.txt

# Deterministic set/dict iteration so regeneration is diff-stable.
PYTHONHASHSEED=0 exec .venv/bin/python regen_core.py
