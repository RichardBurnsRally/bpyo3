"""Pure-helper tests: no blender required."""
from gen.ir import (
    SocketInfo,
    camel_case_to_snake_case,
    sanitise_rs_arg,
    snake_case_to_camel_case,
    type_to_module,
)
from gen.emit import _target_values_kind
from gen.ir import Prim, PrimBool, PrimFloat, PrimInt
from gen.patches import nullability


def test_snake_case_to_camel_case() -> None:
    assert snake_case_to_camel_case("frame_current") == "FrameCurrent"
    assert snake_case_to_camel_case("use_nodes") == "UseNodes"
    # leading digits get a prefix, separators are normalized
    # (str.title() upper-cases letters after digits, hence 3D)
    assert snake_case_to_camel_case("3d_cursor") == "N3DCursor"
    assert snake_case_to_camel_case("a.b c@d") == "ABCD"


def test_camel_case_to_snake_case() -> None:
    assert camel_case_to_snake_case("FrameCurrent") == "frame_current"
    assert camel_case_to_snake_case("RGBA") == "r_g_b_a"


def test_type_to_module() -> None:
    assert type_to_module("MeshVertex") == "mesh_vertex"
    assert type_to_module("FCurve") == "f_curve"
    # rust keywords get suffixed
    assert type_to_module("Box") == "box_"


def test_sanitise_rs_arg() -> None:
    assert sanitise_rs_arg("type") == "type_"
    assert sanitise_rs_arg("frame") == "frame"


def test_socket_rs_name() -> None:
    assert SocketInfo(0, "Color", None, "NodeSocketColor").rs_name() == "Color"
    assert SocketInfo(1, "Color", 1, "NodeSocketColor").rs_name() == "Color1"
    # spaces/dashes dropped, leading digit prefixed
    assert SocketInfo(2, "Base - Color", None, "x").rs_name() == "BaseColor"
    assert SocketInfo(3, "2D Vector", None, "x").rs_name() == "_2DVector"


def test_nullability_override() -> None:
    # heuristic passes through by default
    assert nullability("Scene", "camera", True) is True
    assert nullability("Scene", "camera", False) is False
    # the table wins when present
    assert nullability("DepsgraphObjectInstance", "instance_object", False) is True


def test_target_values_kind() -> None:
    assert _target_values_kind(Prim(PrimFloat(), (0, 0, 0))) == "F32"
    assert _target_values_kind(Prim(PrimInt(), (0, 0, 0))) == "I32"
    assert _target_values_kind(Prim(PrimInt(), (0, 0, 0), unsigned=True)) == "U32"
    assert _target_values_kind(Prim(PrimBool(), (3, 0, 0))) == "Bool"
