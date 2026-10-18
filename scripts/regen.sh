#!/usr/bin/env bash
# Regenerate src/generated from the pinned Blender version (see .blender-version).
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/venv.sh

scripts/ensure-venv.sh

# Deterministic set/dict iteration so regeneration is diff-stable.
PYTHONHASHSEED=0 exec "$VENV_PYTHON" generator/regen.py
