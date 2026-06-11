"""Orchestration: collect RNA info (with manual patches applied), then emit
the rust bindings."""
import os

import bpy  # type: ignore

from gen import collect, emit, patches


def main() -> None:
    state = collect.collect()
    gen_state = emit.GenState(
        reachable_types=state.reachable_types,
        collection_target_pyids=state.collection_target_pyids,
        traits_reached_by_prop=state.traits_reached_by_prop,
        type_directed_pairs=patches.TYPE_DIRECTED_PAIRS,
        expected_blender_version=patches.EXPECTED_BLENDER_VERSION,
    )
    # Generate files to the directory of the open .blend file
    cwd = bpy.path.abspath("//")
    if not cwd:
        raise RuntimeError("Could not determine working directory")
    output_dir = os.path.join(cwd, "src", "generated")
    emit.generate(output_dir, gen_state)


if __name__ == "__main__":
    main()
