"""Golden test for the core-surface manifest writer."""
from gen.ir import (
    Collection,
    Enum,
    EnumItem,
    SomeType,
    Trait,
    TypeDirectedItem,
    TypeDirectedPair,
)
from gen.manifest import build_manifest, render_manifest

from gen.tests.test_emit import check_golden


def test_manifest() -> None:
    thing = Trait(
        pyid="Thing",
        supertrait_pyid="ID",
        concrete_impl_pyids=["BThing", "AThing"],
        trait_pyids=["ID", "Thing"],
        props=[],
        functions=[],
    )
    gadget = Trait(
        pyid="Gadget",
        supertrait_pyid=None,
        concrete_impl_pyids=[],
        trait_pyids=["Gadget"],
        props=[],
        functions=[],
    )
    gadgets = Trait(
        pyid="Gadgets",
        supertrait_pyid=None,
        concrete_impl_pyids=[],
        trait_pyids=["Gadgets"],
        props=[],
        functions=[],
    )
    enum = Enum(rs_name="WidgetKind", items=[EnumItem("PLAIN"), EnumItem("FANCY")])
    reachable: dict[str, SomeType] = {
        "Thing": thing,
        "Gadget": gadget,
        "Gadgets": gadgets,
        "WidgetKind": enum,
        "SomeTypeOfCollectionGadgets": Collection(collection_type=gadgets, item_type=gadget),
        "SomeTypeOfCollectionGadget": Collection(collection_type=None, item_type=gadget),
    }
    manifest = build_manifest(
        reachable_types=reachable,
        collection_target_pyids={"Gadget"},
        traits_reached_by_prop={"Thing"},
        type_directed_pairs=[
            TypeDirectedPair(
                trait_type="Thing",
                items_type="ThingTypeItems",
                items=[TypeDirectedItem("AThing", "A"), TypeDirectedItem("BThing", "B")],
            )
        ],
        all_structs=["Thing", "Gadget", "Gadgets", "AThing", "BThing", "PrunedType"],
        blender_version=(1, 2, 3),  # synthetic; not the real pin
    )
    check_golden("manifest.json", render_manifest(manifest))
