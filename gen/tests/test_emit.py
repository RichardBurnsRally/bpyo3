"""Golden-file tests for the Rust emitters: construct small IR fixtures and
compare the emitted code against gen/tests/golden/*.rs.

To update goldens after an intended emitter change:
    UPDATE_GOLDEN=1 python3 -m pytest gen/tests
then review the .rs diffs like any generated-code change.
"""
import io
import os
from pathlib import Path

from gen import emit
from gen.emit import RustWriter
from gen.ir import (
    Arg,
    Collection,
    Enum,
    EnumItem,
    Function,
    Prim,
    PrimBool,
    PrimFloat,
    PrimInt,
    Prop,
    ReturnType,
    SomeType,
    String,
    Trait,
)

GOLDEN = Path(__file__).parent / "golden"


def check_golden(name: str, rendered: str) -> None:
    path = GOLDEN / name
    if os.environ.get("UPDATE_GOLDEN"):
        path.write_text(rendered)
        return
    assert path.exists(), f"missing golden file {path}; run with UPDATE_GOLDEN=1"
    assert rendered == path.read_text(), (
        f"{name} drifted from golden output; "
        "run with UPDATE_GOLDEN=1 and review the diff"
    )


def render(write) -> str:
    buf = io.StringIO()
    writer = RustWriter(buf)
    write(writer)
    return buf.getvalue()


# A multi-impl trait usable as a pointer prop target (forces the generic
# setter and the SomeX result type).
def multi_impl_trait() -> Trait:
    return Trait(
        pyid="Thing",
        supertrait_pyid=None,
        concrete_impl_pyids=["AThing", "BThing"],
        trait_pyids=["Thing"],
        props=[],
        functions=[],
        description="A thing",
    )


def single_impl_trait() -> Trait:
    return Trait(
        pyid="Gadget",
        supertrait_pyid=None,
        concrete_impl_pyids=[],
        trait_pyids=["Gadget"],
        props=[],
        functions=[],
    )


def test_enum() -> None:
    enum = Enum(
        rs_name="WidgetKind",
        items=[
            EnumItem("PLAIN", description="An ordinary widget"),
            EnumItem("3D"),
            EnumItem("Custom", is_already_camel_case=True),
        ],
    )
    def write(w: RustWriter) -> None:
        emit.write_enum_definition(w, enum)
        emit.write_enum_impl(w, enum)

    rendered = render(write)
    check_golden("enum.rs", rendered)


def test_struct_definition() -> None:
    thing = multi_impl_trait()
    gadget = single_impl_trait()
    widget = Trait(
        pyid="Widget",
        supertrait_pyid=None,
        concrete_impl_pyids=[],
        trait_pyids=["Widget"],
        description="A widget datablock",
        props=[
            Prop(
                pyid="location",
                read_only=False,
                nullable=False,
                prop_type=Prim(PrimFloat(), (3, 0, 0)),
                description="Where it is",
            ),
            Prop(
                pyid="count",
                read_only=True,
                nullable=False,
                prop_type=Prim(PrimInt(), (0, 0, 0), unsigned=True),
            ),
            # keyword prop names must be sanitised in the generated fn names
            Prop(
                pyid="type",
                read_only=True,
                nullable=False,
                prop_type=String(),
            ),
            # non-nullable pointer props get the None check; multi-impl
            # targets get the generic setter
            Prop(
                pyid="thing",
                read_only=False,
                nullable=False,
                prop_type=thing,
            ),
            # nullable single-impl pointer
            Prop(
                pyid="gadget",
                read_only=False,
                nullable=True,
                prop_type=gadget,
            ),
            # anonymous collection
            Prop(
                pyid="gadgets",
                read_only=True,
                nullable=False,
                prop_type=Collection(collection_type=None, item_type=gadget),
            ),
        ],
        functions=[
            Function(
                pyid="frob",
                description="Frob the widget",
                args=[
                    Arg("name", is_required=True, is_never_none=True, typ=String()),
                    Arg("thing", is_required=True, is_never_none=True, typ=thing),
                    Arg("strength", is_required=False, is_never_none=True, typ=Prim(PrimFloat(), (0, 0, 0))),
                ],
                return_types=[ReturnType(typ=gadget, is_never_none=True)],
                type_directed_override=None,
            ),
        ],
    )
    reachable: dict[str, SomeType] = {t.pyid: t for t in (widget, thing, gadget)}
    rendered = render(lambda w: emit.write_struct_definition(w, widget, reachable))
    check_golden("struct.rs", rendered)


def test_some_enum() -> None:
    thing = multi_impl_trait()
    reachable: dict[str, SomeType] = {"Thing": thing}
    rendered = render(lambda w: emit.write_some_enum(w, thing, reachable))
    check_golden("some_enum.rs", rendered)


def test_foreach_targets() -> None:
    trait = Trait(
        pyid="Elem",
        supertrait_pyid=None,
        concrete_impl_pyids=[],
        trait_pyids=["Elem"],
        functions=[],
        props=[
            Prop("weight", read_only=False, nullable=False, prop_type=Prim(PrimFloat(), (0, 0, 0))),
            Prop("co", read_only=False, nullable=False, prop_type=Prim(PrimFloat(), (3, 0, 0))),
            Prop("index", read_only=True, nullable=False, prop_type=Prim(PrimInt(), (0, 0, 0), unsigned=True)),
            Prop("steps", read_only=False, nullable=False, prop_type=Prim(PrimInt(), (0, 0, 0))),
            Prop("hide", read_only=False, nullable=False, prop_type=Prim(PrimBool(), (0, 0, 0))),
            Prop("matrix", read_only=False, nullable=False, prop_type=Prim(PrimFloat(), (2, 2, 0))),
        ],
    )
    rendered = render(lambda w: emit.write_targets(w, trait, "Elem"))
    check_golden("targets.rs", rendered)


def test_args_struct() -> None:
    gadget = single_impl_trait()
    enum = Enum(rs_name="WidgetKind", items=[EnumItem("PLAIN")])
    func = Function(
        pyid="configure",
        description="Configure the widget",
        args=[
            Arg("name", is_required=True, is_never_none=True, typ=String()),
            Arg("active", is_required=False, is_never_none=True, typ=Prim(PrimBool(), (0, 0, 0))),
            Arg("label", is_required=False, is_never_none=True, typ=String()),
            Arg("kind", is_required=False, is_never_none=True, typ=enum),
            Arg("target", is_required=False, is_never_none=True, typ=gadget),
        ],
        return_types=[],
        type_directed_override=None,
    )
    spec = emit.args_struct_spec("Widget", func)
    assert spec is not None
    assert spec.needs_a and spec.needs_py

    def write(w: RustWriter) -> None:
        emit.write_args_struct(w, spec)
        emit.write_function(w, func, owner_pyid="Widget")

    check_golden("args_struct.rs", render(write))
