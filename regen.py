"""Driver for generate.py using the bpy pip module (see regen.sh).

Registers the RBR track addon (the bindings include its types), opens
gen.blend (matching the original in-Blender workflow, so
bpy.path.abspath("//") resolves to the project root), then runs
generate.py in its own namespace.
"""
import os
import runpy
import sys
import tempfile

import bpy  # type: ignore
import addon_utils  # type: ignore

ROOT = os.path.dirname(os.path.abspath(__file__))

# Directory containing the rbr_track_addon/ package.
# Override with RBR_ADDON_DIR.
ADDON_DIR = os.path.abspath(os.environ.get(
    "RBR_ADDON_DIR",
    os.path.join(ROOT, "..", "blender-rbr-track-addon", "master"),
))

if not os.path.isdir(os.path.join(ADDON_DIR, "rbr_track_addon")):
    raise RuntimeError(
        f"rbr_track_addon not found in {ADDON_DIR}; set RBR_ADDON_DIR"
    )

# Expose only rbr_track_addon to the import system, not whatever else lives
# in ADDON_DIR (e.g. the legacy rbr_track_formats package): put a directory
# on sys.path whose only entry is a symlink to the addon package.
_import_root = tempfile.mkdtemp(prefix="bpyo3-regen-")
os.symlink(
    os.path.join(ADDON_DIR, "rbr_track_addon"),
    os.path.join(_import_root, "rbr_track_addon"),
)
sys.path.insert(0, _import_root)

# The addon compiles viewport shaders at import time, which fails in
# background mode (and the bpy module is always headless). They are only
# used for drawing, which never happens here, so stub them out.
# TODO: fix the addon to not create shaders at import time in background
# mode, then remove this.
if bpy.app.background:
    import gpu  # type: ignore
    import gpu_extras.batch  # type: ignore
    gpu.shader.create_from_info = lambda info: None
    gpu_extras.batch.batch_for_shader = lambda *args, **kwargs: None
if addon_utils.enable("rbr_track_addon", default_set=False, persistent=False) is None:
    raise RuntimeError("failed to enable rbr_track_addon")

bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "gen.blend"))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
runpy.run_module("gen", run_name="__main__")
