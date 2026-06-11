"""Orchestration: collect RNA info (with manual patches applied), then emit
the rust bindings and/or the core-surface manifest."""
import argparse
import os

import bpy

from gen import collect, emit, manifest, patches


def main() -> None:
    parser = argparse.ArgumentParser(prog="gen")
    parser.add_argument(
        "--mode",
        choices=["monolith", "core", "extension"],
        default="monolith",
        help="monolith: emit everything collected (today's behavior); "
        "core: addon-free pass, also records the manifest; "
        "extension: emit only the delta against a core manifest",
    )
    parser.add_argument("--manifest-out", default=None)
    args = parser.parse_args()

    # Paths are relative to the directory of the open .blend file
    cwd = bpy.path.abspath("//")
    if not cwd:
        raise RuntimeError("Could not determine working directory")

    state = collect.collect()

    if args.mode == "extension":
        raise NotImplementedError("extension mode lands in a later step")

    if args.mode == "core":
        # The core surface manifest. (Core generated output replaces the
        # monolith output in a later step.)
        m = manifest.build_manifest(
            reachable_types=state.reachable_types,
            collection_target_pyids=state.collection_target_pyids,
            traits_reached_by_prop=state.traits_reached_by_prop,
            type_directed_pairs=patches.TYPE_DIRECTED_PAIRS,
            all_structs=list(state.py_struct_by_identifier.keys()),
            blender_version=patches.EXPECTED_BLENDER_VERSION,
        )
        manifest_path = args.manifest_out or os.path.join(cwd, "manifest.json")
        with emit.changed_file(manifest_path) as f:
            f.write(manifest.render_manifest(m))
        return

    gen_state = emit.GenState(
        reachable_types=state.reachable_types,
        collection_target_pyids=state.collection_target_pyids,
        traits_reached_by_prop=state.traits_reached_by_prop,
        type_directed_pairs=patches.TYPE_DIRECTED_PAIRS,
        expected_blender_version=patches.EXPECTED_BLENDER_VERSION,
    )
    output_dir = os.path.join(cwd, "src", "generated")
    emit.generate(output_dir, gen_state)


if __name__ == "__main__":
    main()
