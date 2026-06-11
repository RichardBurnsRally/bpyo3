#!/usr/bin/env bash
# Create or update .venv with the pinned bpy wheel (see requirements.txt).
# Anything needing the pinned Blender-as-a-module should use this venv, so
# the python and bpy versions are controlled in this repo only.
set -euo pipefail
cd "$(dirname "$0")"

# The bpy wheel is built for a specific CPython version.
PYTHON=python3.13

if ! command -v "$PYTHON" >/dev/null; then
    echo "error: $PYTHON is required (the bpy wheel is built against it)" >&2
    exit 1
fi

# Recreate the venv if it was made with a different python version.
if [ -d .venv ]; then
    want=$("$PYTHON" -c 'import sys; print("%d.%d" % sys.version_info[:2])')
    have=$(.venv/bin/python -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || echo none)
    if [ "$want" != "$have" ]; then
        rm -rf .venv
    fi
fi
if [ ! -d .venv ]; then
    "$PYTHON" -m venv .venv
fi
.venv/bin/pip install --quiet -r requirements.txt
