"""Core generation driver: emits the stock-blender bindings and the
core-surface manifest (which extension crates diff against).

Opens gen.blend for a deterministic empty scene, then runs the gen package
in core mode with explicit repo-root output paths. See regen.sh.
"""
import os
import runpy
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src")

bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "gen.blend"))
if SRC not in sys.path:
    sys.path.insert(0, SRC)
REPO = os.path.dirname(HERE)
sys.argv = [
    "gen",
    "--mode", "core",
    "--manifest-out", os.path.join(REPO, "manifest.json"),
    "--out", os.path.join(REPO, "src", "generated"),
]
runpy.run_module("gen", run_name="__main__")
