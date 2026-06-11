"""Core (addon-free) generation driver: records the core-surface manifest.

Opens gen.blend only so bpy.path.abspath("//") resolves to the project root,
then runs the gen package in core mode. See regen-core.sh.
"""
import os
import runpy
import sys

import bpy  # type: ignore

ROOT = os.path.dirname(os.path.abspath(__file__))

bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "gen.blend"))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.argv = ["gen", "--mode", "core"]
runpy.run_module("gen", run_name="__main__")
