"""Tests for extension-mode classification and emission."""
import pytest

from gen import emit
from gen.emit import RustWriter
from gen.extension import InjectedMembers, check_collection_targets, classify
from gen.ir import Enum, EnumItem, Prim, PrimFloat, Prop, SomeType, Trait

from gen.tests.test_emit import check_golden, render

# Synthetic version: these tests exercise the machinery, not the real pin.
BLENDER = (1, 2, 3)


def core_manifest() -> dict:
    return {
        "schema_version": 1,
        "blender_version": list(BLENDER),
        "structs": {
            "Scene": {
                "base": "ID",
                "props": ["name"],
                "functions": ["frame_set"],
                "has_is_trait": False,
                "has_some_enum": False,
                "concrete_impls": [],
                "is_collection_target": False,
            },
            "PropertyGroup": {
                "base": None,
                "props": [],
                "functions": [],
                "has_is_trait": True,
                "has_some_enum": True,
                "concrete_impls": ["CoreGroupA", "CoreGroupB"],
                "is_collection_target": False,
            },
        },
        "enums": {"WidgetKind": ["PLAIN", "FANCY"]},
        "collection_targets": ["Scene"],
        "named_collections": [],
        "all_structs": ["Scene", "PropertyGroup", "CoreGroupA", "CoreGroupB", "PrunedThing"],
        "type_directed_items": {},
    }


def float_prop(pyid: str) -> Prop:
    return Prop(pyid, read_only=False, nullable=False, prop_type=Prim(PrimFloat(), (0, 0, 0)))


def make_scene(extra_props: list) -> Trait:
    return Trait(
        pyid="Scene",
        supertrait_pyid="ID",
        concrete_impl_pyids=[],
        trait_pyids=["Scene"],
        props=[float_prop("name"), *extra_props],
        functions=[],
    )


def test_classify_injected_and_owned() -> None:
    scene = make_scene([float_prop("ext_setting")])
    group = Trait(
        pyid="PropertyGroup",
        supertrait_pyid=None,
        concrete_impl_pyids=["CoreGroupA", "CoreGroupB", "ExtSettings"],
        trait_pyids=["PropertyGroup"],
        props=[],
        functions=[],
    )
    own = Trait(
        pyid="ExtSettings",
        supertrait_pyid="PropertyGroup",
        concrete_impl_pyids=[],
        trait_pyids=["PropertyGroup", "ExtSettings"],
        props=[float_prop("value")],
        functions=[],
    )
    own_enum = Enum(rs_name="ExtMode", items=[EnumItem("A")])
    core_enum = Enum(rs_name="WidgetKind", items=[EnumItem("PLAIN"), EnumItem("FANCY")])
    reachable: dict[str, SomeType] = {
        "Scene": scene,
        "PropertyGroup": group,
        "ExtSettings": own,
        "ExtMode": own_enum,
        "WidgetKind": core_enum,
    }
    ext = classify(reachable, core_manifest(), "Ext", BLENDER)
    assert [t.pyid for t in ext.own_traits] == ["ExtSettings"]
    assert [e.rs_name for e in ext.own_enums] == ["ExtMode"]
    assert len(ext.injected) == 1
    assert ext.injected[0].core_pyid == "Scene"
    assert [p.pyid for p in ext.injected[0].props] == ["ext_setting"]
    assert ext.added_impls == {"PropertyGroup": ["ExtSettings"]}
    # core trait stamped back to the manifest's impls
    assert group.concrete_impl_pyids == ["CoreGroupA", "CoreGroupB"]


def test_classify_rejects_pruned_core_types() -> None:
    pruned = Trait(
        pyid="PrunedThing",
        supertrait_pyid=None,
        concrete_impl_pyids=[],
        trait_pyids=["PrunedThing"],
        props=[],
        functions=[],
    )
    with pytest.raises(AssertionError, match="force_include"):
        classify({"PrunedThing": pruned}, core_manifest(), "Ext", BLENDER)


def test_classify_rejects_is_trait_flip() -> None:
    scene = make_scene([])
    scene.concrete_impl_pyids = ["ExtScene"]
    with pytest.raises(AssertionError, match="no IsScene trait"):
        classify({"Scene": scene}, core_manifest(), "Ext", BLENDER)


def test_classify_rejects_enum_drift() -> None:
    drifted = Enum(rs_name="WidgetKind", items=[EnumItem("PLAIN")])
    with pytest.raises(AssertionError, match="WidgetKind"):
        classify({"WidgetKind": drifted}, core_manifest(), "Ext", BLENDER)


def test_collection_target_check() -> None:
    ext = classify({}, core_manifest(), "Ext", BLENDER)
    # a core item type without core foreach targets is an error
    with pytest.raises(AssertionError, match="PropertyGroup"):
        check_collection_targets({"PropertyGroup"}, ext, core_manifest())
    # core targets and own types are fine
    check_collection_targets({"Scene"}, ext, core_manifest())


def test_extension_trait_concrete() -> None:
    inj = InjectedMembers(
        core_pyid="Scene",
        props=[float_prop("ext_setting")],
        functions=[],
        core_has_is_trait=False,
    )
    rendered = render(lambda w: emit.write_extension_trait(w, inj, "Ext"))
    check_golden("ext_trait_concrete.rs", rendered)


def test_extension_trait_blanket() -> None:
    inj = InjectedMembers(
        core_pyid="Curve",
        props=[float_prop("ext_setting")],
        functions=[],
        core_has_is_trait=True,
    )
    rendered = render(lambda w: emit.write_extension_trait(w, inj, "Ext"))
    check_golden("ext_trait_blanket.rs", rendered)


def test_downcast_enum() -> None:
    rendered = render(
        lambda w: emit.write_downcast_enum(w, "PropertyGroup", ["ExtSettings", "ExtOther"], "Ext")
    )
    check_golden("downcast_enum.rs", rendered)
