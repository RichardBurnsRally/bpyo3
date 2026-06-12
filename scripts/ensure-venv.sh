#!/usr/bin/env bash
# Create or update .venv with the pinned bpy wheel. The Blender pin lives in
# .blender-version, and the CPython version the wheel is built for lives in
# .python-version: those two files are the single source of truth for
# everything downstream.
#
# A stamp records what the venv was built with, so re-running this is free
# until a pin changes (it is run from direnv and the regen scripts).
set -euo pipefail
cd "$(dirname "$0")/.."

BLENDER=$(cat .blender-version)
PY=$(cat .python-version)
PYTHON="python$PY"
STAMP=".venv/stamp"
WANT="bpy==$BLENDER python==$PY"

if [ -f "$STAMP" ] && [ "$(cat "$STAMP")" = "$WANT" ]; then
    exit 0
fi

if ! command -v "$PYTHON" >/dev/null; then
    echo "error: $PYTHON is required (the bpy wheel is built against it)" >&2
    exit 1
fi

rm -rf .venv
"$PYTHON" -m venv .venv
.venv/bin/pip install --quiet "bpy==$BLENDER"
echo "$WANT" > "$STAMP"
