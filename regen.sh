#!/usr/bin/env bash
# Regenerate src/generated from the pinned Blender version (see requirements.txt).
set -euo pipefail
cd "$(dirname "$0")"

./ensure-venv.sh

# Deterministic set/dict iteration so regeneration is diff-stable.
PYTHONHASHSEED=0 exec .venv/bin/python regen.py
