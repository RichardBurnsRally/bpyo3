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
. scripts/venv.sh

STAMP=".venv/stamp"
WANT="bpy==$BLENDER python==$PY"

if [ -f "$STAMP" ] && [ "$(cat "$STAMP")" = "$WANT" ]; then
    exit 0
fi

PYTHON=$(find_pinned_python)

rm -rf .venv
$PYTHON -m venv .venv
"$VENV_PYTHON" -m pip install --quiet "bpy==$BLENDER"
echo "$WANT" > "$STAMP"
