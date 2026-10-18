"""The core-surface manifest.

A core (addon-free) generation pass records what it emitted here; an
extension pass diffs its collected state against the manifest so it can emit
only the addon's delta and reference everything else from the core crate.
Identity is by name throughout (struct pyids, enum rs_names).
"""
import json
from typing import Dict, List, Set, Tuple

from gen.ir import Collection, Enum, SomeType, Trait, TypeDirectedPair

SCHEMA_VERSION = 1


def build_manifest(
    reachable_types: Dict[str, SomeType],
    collection_target_pyids: Set[str],
    traits_reached_by_prop: Set[str],
    type_directed_pairs: List[TypeDirectedPair],
    all_structs: List[str],
    blender_version: Tuple[int, int, int],
) -> dict:
    structs = {}
    named_collections = []
    enums = {}
    for name, some_type in reachable_types.items():
        if isinstance(some_type, Trait):
            has_is_trait = len(some_type.concrete_impl_pyids) > 1
            structs[some_type.pyid] = {
                "base": some_type.supertrait_pyid,
                "props": [p.pyid for p in some_type.props],
                "functions": [f.pyid for f in some_type.functions],
                "has_is_trait": has_is_trait,
                "has_some_enum": has_is_trait and some_type.pyid in traits_reached_by_prop,
                "concrete_impls": sorted(some_type.concrete_impl_pyids),
                "is_collection_target": some_type.pyid in collection_target_pyids,
            }
        elif isinstance(some_type, Enum):
            enums[some_type.rs_name] = [i.pyid for i in some_type.items]
        elif isinstance(some_type, Collection):
            if some_type.collection_type is not None:
                named_collections.append(some_type.collection_type.pyid)

    return {
        "schema_version": SCHEMA_VERSION,
        "blender_version": list(blender_version),
        "structs": structs,
        "enums": enums,
        "collection_targets": sorted(collection_target_pyids),
        "named_collections": sorted(set(named_collections)),
        "all_structs": sorted(all_structs),
        "type_directed_items": {
            pair.trait_type: {
                "items_type": pair.items_type,
                "impls": {item.struct_name: item.item_name for item in pair.items},
            }
            for pair in type_directed_pairs
        },
    }


def render_manifest(manifest: dict) -> str:
    return json.dumps(manifest, indent=2, sort_keys=True) + "\n"


def load_manifest(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        manifest = json.load(f)
    assert manifest.get("schema_version") == SCHEMA_VERSION, (
        f"manifest schema {manifest.get('schema_version')} != {SCHEMA_VERSION}; regenerate the core"
    )
    return manifest
