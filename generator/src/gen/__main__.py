"""Orchestration: collect RNA info (with manual patches applied), then emit
the rust bindings and/or the core-surface manifest."""
import argparse
import os

import bpy

from gen import collect, emit, extension, manifest, patches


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
    parser.add_argument("--ext-name", default=None, help="extension crate type prefix, e.g. MyAddon")
    parser.add_argument("--manifest", default=None, help="core manifest to diff against (extension mode)")
    parser.add_argument("--out", default=None, help="output directory (default: <blend dir>/src/generated)")
    args = parser.parse_args()

    # Paths are relative to the directory of the open .blend file
    cwd = bpy.path.abspath("//")
    if not cwd:
        raise RuntimeError("Could not determine working directory")

    state = collect.collect()

    if args.mode == "extension":
        assert args.ext_name and args.out, "--ext-name and --out are required in extension mode"
        m = manifest.load_manifest(args.manifest or os.path.join(cwd, "manifest.json"))
        ext = extension.classify(
            state.reachable_types, m, args.ext_name, patches.EXPECTED_BLENDER_VERSION
        )
        extension.check_collection_targets(state.collection_target_pyids, ext, m)
        gen_state = emit.GenState(
            reachable_types=state.reachable_types,
            collection_target_pyids=state.collection_target_pyids,
            traits_reached_by_prop=state.traits_reached_by_prop,
            type_directed_pairs=patches.TYPE_DIRECTED_PAIRS,
            expected_blender_version=patches.EXPECTED_BLENDER_VERSION,
        )
        emit.generate_extension(args.out, ext, gen_state)
        return

    if args.mode == "core":
        # The core surface manifest, for extension crates to diff against.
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
        # fall through to generate the core bindings

    gen_state = emit.GenState(
        reachable_types=state.reachable_types,
        collection_target_pyids=state.collection_target_pyids,
        traits_reached_by_prop=state.traits_reached_by_prop,
        type_directed_pairs=patches.TYPE_DIRECTED_PAIRS,
        expected_blender_version=patches.EXPECTED_BLENDER_VERSION,
    )
    output_dir = args.out or os.path.join(cwd, "src", "generated")
    emit.generate(output_dir, gen_state)


if __name__ == "__main__":
    main()
