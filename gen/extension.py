"""Extension-mode classification: diff an addon-registered collection pass
against a core manifest, deciding what the extension crate must emit.

Everything named in the manifest belongs to the core crate and is only
referenced; the extension emits (a) addon-owned structs/enums, (b) extension
traits for members the addon injects onto core types, and (c) downcast enums
for core SomeX enums that gained addon subtypes.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Set, Tuple

from gen.ir import Enum, Function, Prop, SomeType, Trait


@dataclass
class InjectedMembers:
    """Addon-injected members on one core struct."""
    core_pyid: str
    props: List[Prop]
    functions: List[Function]
    # Shape of the extension trait: blanket over IsX when the core type has
    # an IsX trait, concrete impl for the struct otherwise.
    core_has_is_trait: bool


@dataclass
class ExtensionState:
    ext_name: str
    own_traits: List[Trait] = field(default_factory=list)
    own_enums: List[Enum] = field(default_factory=list)
    injected: List[InjectedMembers] = field(default_factory=list)
    # core pyid -> addon-added concrete impls (for downcast enums; only
    # recorded when the core type has a SomeX enum to downcast from)
    added_impls: Dict[str, List[str]] = field(default_factory=dict)


def classify(
    reachable_types: Dict[str, SomeType],
    manifest: dict,
    ext_name: str,
    expected_blender_version: Tuple[int, int, int],
) -> ExtensionState:
    assert tuple(manifest["blender_version"]) == tuple(expected_blender_version), (
        f"manifest is for blender {manifest['blender_version']}, "
        f"generator expects {expected_blender_version}; regenerate the core"
    )
    core_structs = manifest["structs"]
    core_enums = manifest["enums"]
    all_structs = set(manifest["all_structs"])

    state = ExtensionState(ext_name=ext_name)
    pruned_core_needed: List[str] = []

    for name, some_type in sorted(reachable_types.items()):
        if isinstance(some_type, Trait):
            trait = some_type
            core = core_structs.get(trait.pyid)
            if core is None:
                if trait.pyid in all_structs:
                    # A stock type the core pruned, now reachable only via
                    # addon props. It must come from the core crate: add it
                    # to the core's force_include roots and regenerate.
                    pruned_core_needed.append(trait.pyid)
                else:
                    state.own_traits.append(trait)
                continue

            injected_props = [p for p in trait.props if p.pyid not in set(core["props"])]
            injected_funcs = [f for f in trait.functions if f.pyid not in set(core["functions"])]
            if injected_props or injected_funcs:
                state.injected.append(InjectedMembers(
                    core_pyid=trait.pyid,
                    props=injected_props,
                    functions=injected_funcs,
                    core_has_is_trait=core["has_is_trait"],
                ))

            added = sorted(set(trait.concrete_impl_pyids) - set(core["concrete_impls"]))
            if added:
                if not core["has_is_trait"]:
                    # The addon turned a single-impl core type into a
                    # multi-impl one; core has no IsX trait to hang the
                    # subtype off, which is unrepresentable across crates.
                    raise AssertionError(
                        f"addon adds subclasses {added} to core type "
                        f"{trait.pyid} which has no Is{trait.pyid} trait; "
                        "unsupported (would need a core regen treating "
                        f"{trait.pyid} as multi-impl)"
                    )
                if core["has_some_enum"]:
                    state.added_impls[trait.pyid] = added

            # Stamp the trait so reference-shape decisions (arg/result types,
            # IsX existence) made while emitting addon-owned types match the
            # core crate rather than the addon-inflated live counts.
            trait.concrete_impl_pyids = list(core["concrete_impls"])

        elif isinstance(some_type, Enum):
            enum = some_type
            core_items = core_enums.get(enum.rs_name)
            if core_items is None:
                state.own_enums.append(enum)
            else:
                assert [i.pyid for i in enum.items] == core_items, (
                    f"enum {enum.rs_name} differs between core manifest and "
                    f"extension pass; name collision or version skew"
                )

    if pruned_core_needed:
        raise AssertionError(
            "extension props reach stock types the core pruned: "
            f"{sorted(set(pruned_core_needed))}; add them to force_include "
            "in gen/patches.py and regenerate the core"
        )

    return state


def check_collection_targets(
    collection_target_pyids: Set[str],
    ext: ExtensionState,
    manifest: dict,
) -> None:
    """Foreach targets for core item types can't be emitted by the extension
    (orphan rule); they must already exist in core."""
    own_pyids = {t.pyid for t in ext.own_traits}
    core_targets = set(manifest["collection_targets"])
    missing = {
        pyid for pyid in collection_target_pyids
        if pyid not in own_pyids and pyid not in core_targets
    }
    assert not missing, (
        f"extension collections have core item types without core foreach "
        f"targets: {sorted(missing)}; add them to the core's forced "
        "collection targets and regenerate"
    )
