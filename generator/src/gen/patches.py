"""MANUAL PATCHES: hand-maintained fixups layered over the RNA data.

Everything here is knowledge that is not derivable from BuildRNAInfo.
Review these when bumping the pin in the .blender-version file.

This module must not import bpy at module level; patch functions receive the
collected state they manipulate.
"""
from __future__ import annotations
import os
from typing import Dict, List, Set, Tuple

from gen.ir import (
    Arg,
    Enum,
    EnumItem,
    Function,
    Prim,
    Prop,
    ReturnType,
    SomeProp,
    String,
    Trait,
    TypeDirectedItem,
    TypeDirectedOverride,
    TypeDirectedPair,
)

# Bindings are version-specific. The pin lives in the .blender-version file
# at the repo root (found by walking up, so this file can move freely), and
# a version bump is a single-file change.
def _pinned_blender_version() -> Tuple[int, int, int]:
    d = os.path.dirname(os.path.abspath(__file__))
    while not os.path.isfile(os.path.join(d, ".blender-version")):
        parent = os.path.dirname(d)
        if parent == d:
            raise RuntimeError(".blender-version not found above " + __file__)
        d = parent
    with open(os.path.join(d, ".blender-version")) as f:
        major, minor, patch = f.read().strip().split(".")
    return (int(major), int(minor), int(patch))


EXPECTED_BLENDER_VERSION = _pinned_blender_version()

# Blender-specific constants
DUMMY_ENUM_KEYS = ["rna_enum_dummy_NULL_items", "rna_enum_dummy_DEFAULT_items"]
NODE_TYPES: List[str] = ["Compositor", "Geometry", "Shader"]
NODE_SUB_TYPES: Dict[str, List[str]] = {
    "Compositor": ["NodeGroupInput", "NodeGroupOutput"],
    "Geometry": ["FunctionNode", "NodeGroupInput", "NodeGroupOutput"],
    "Shader": ["NodeGroupInput", "NodeGroupOutput"],
}

ATTRIBUTE_PAIR = TypeDirectedPair(
    trait_type="Attribute",
    items_type="AttributeTypeItems",
    items=[
        TypeDirectedItem("FloatAttribute", "Float"),
        TypeDirectedItem("IntAttribute", "Int"),
        TypeDirectedItem("FloatVectorAttribute", "FloatVector"),
        TypeDirectedItem("FloatColorAttribute", "FloatColor"),
        TypeDirectedItem("ByteColorAttribute", "ByteColor"),
        TypeDirectedItem("StringAttribute", "String"),
        TypeDirectedItem("BoolAttribute", "Boolean"),
        TypeDirectedItem("Float2Attribute", "Float2"),
        TypeDirectedItem("ByteIntAttribute", "Int8"),
        TypeDirectedItem("Int2Attribute", "Int322D"),
        TypeDirectedItem("QuaternionAttribute", "Quaternion"),
        TypeDirectedItem("Float4Attribute", "Float4"),
    ],
)

CURVE_PAIR = TypeDirectedPair(
    trait_type="Curve",
    items_type="ObjectTypeCurveItems",
    items=[
        TypeDirectedItem("Curve", "Curve"),
        TypeDirectedItem("SurfaceCurve", "Surface"),
        TypeDirectedItem("TextCurve", "Font"),
    ],
)

LIGHT_PAIR = TypeDirectedPair(
    trait_type="Light",
    items_type="LightTypeItems",
    items=[
        TypeDirectedItem("PointLight", "Point"),
        TypeDirectedItem("SunLight", "Sun"),
        TypeDirectedItem("SpotLight", "Spot"),
        TypeDirectedItem("AreaLight", "Area"),
    ],
)

OBJECT_MODIFIER_PAIR = TypeDirectedPair(
    trait_type="Modifier",
    items_type="ObjectModifierTypeItems",
    items=[
        TypeDirectedItem("ArmatureModifier", "Armature"),
        TypeDirectedItem("ArrayModifier", "Array"),
        TypeDirectedItem("BevelModifier", "Bevel"),
        TypeDirectedItem("BooleanModifier", "Boolean"),
        TypeDirectedItem("BuildModifier", "Build"),
        TypeDirectedItem("CastModifier", "Cast"),
        TypeDirectedItem("ClothModifier", "Cloth"),
        TypeDirectedItem("CollisionModifier", "Collision"),
        TypeDirectedItem("CorrectiveSmoothModifier", "CorrectiveSmooth"),
        TypeDirectedItem("CurveModifier", "Curve"),
        TypeDirectedItem("DataTransferModifier", "DataTransfer"),
        TypeDirectedItem("DecimateModifier", "Decimate"),
        TypeDirectedItem("DisplaceModifier", "Displace"),
        TypeDirectedItem("DynamicPaintModifier", "DynamicPaint"),
        TypeDirectedItem("EdgeSplitModifier", "EdgeSplit"),
        TypeDirectedItem("ExplodeModifier", "Explode"),
        TypeDirectedItem("FluidModifier", "Fluid"),
        TypeDirectedItem("HookModifier", "Hook"),
        TypeDirectedItem("LaplacianDeformModifier", "Laplaciandeform"),
        TypeDirectedItem("LaplacianSmoothModifier", "Laplaciansmooth"),
        TypeDirectedItem("LatticeModifier", "Lattice"),
        TypeDirectedItem("MaskModifier", "Mask"),
        TypeDirectedItem("MeshCacheModifier", "MeshCache"),
        TypeDirectedItem("MeshDeformModifier", "MeshDeform"),
        TypeDirectedItem("MeshSequenceCacheModifier", "MeshSequenceCache"),
        TypeDirectedItem("MeshToVolumeModifier", "MeshToVolume"),
        TypeDirectedItem("MirrorModifier", "Mirror"),
        TypeDirectedItem("MultiresModifier", "Multires"),
        TypeDirectedItem("NodesModifier", "Nodes"),
        TypeDirectedItem("NormalEditModifier", "NormalEdit"),
        TypeDirectedItem("OceanModifier", "Ocean"),
        TypeDirectedItem("ParticleInstanceModifier", "ParticleInstance"),
        TypeDirectedItem("ParticleSystemModifier", "ParticleSystem"),
        TypeDirectedItem("RemeshModifier", "Remesh"),
        TypeDirectedItem("ScrewModifier", "Screw"),
        TypeDirectedItem("ShrinkwrapModifier", "Shrinkwrap"),
        TypeDirectedItem("SimpleDeformModifier", "SimpleDeform"),
        TypeDirectedItem("SkinModifier", "Skin"),
        TypeDirectedItem("SmoothModifier", "Smooth"),
        TypeDirectedItem("SoftBodyModifier", "SoftBody"),
        TypeDirectedItem("SolidifyModifier", "Solidify"),
        TypeDirectedItem("SubsurfModifier", "Subsurf"),
        TypeDirectedItem("SurfaceDeformModifier", "SurfaceDeform"),
        TypeDirectedItem("SurfaceModifier", "Surface"),
        TypeDirectedItem("TriangulateModifier", "Triangulate"),
        TypeDirectedItem("UVProjectModifier", "UvProject"),
        TypeDirectedItem("UVWarpModifier", "UvWarp"),
        TypeDirectedItem("VertexWeightEditModifier", "VertexWeightEdit"),
        TypeDirectedItem("VertexWeightMixModifier", "VertexWeightMix"),
        TypeDirectedItem("VertexWeightProximityModifier", "VertexWeightProximity"),
        TypeDirectedItem("VolumeDisplaceModifier", "VolumeDisplace"),
        TypeDirectedItem("VolumeToMeshModifier", "VolumeToMesh"),
        TypeDirectedItem("WarpModifier", "Warp"),
        TypeDirectedItem("WaveModifier", "Wave"),
        TypeDirectedItem("WeightedNormalModifier", "WeightedNormal"),
        TypeDirectedItem("WeldModifier", "Weld"),
        TypeDirectedItem("WireframeModifier", "Wireframe"),
    ],
)

OBJECT_CONSTRAINT_NEW_PAIR = TypeDirectedPair(
    trait_type="Constraint",
    items_type="ConstraintTypeItems",
    items=[
        TypeDirectedItem("CameraSolverConstraint", "CameraSolver"),
        TypeDirectedItem("FollowTrackConstraint", "FollowTrack"),
        TypeDirectedItem("ObjectSolverConstraint", "ObjectSolver"),
        TypeDirectedItem("CopyLocationConstraint", "CopyLocation"),
        TypeDirectedItem("CopyRotationConstraint", "CopyRotation"),
        TypeDirectedItem("CopyScaleConstraint", "CopyScale"),
        TypeDirectedItem("CopyTransformsConstraint", "CopyTransforms"),
        TypeDirectedItem("LimitDistanceConstraint", "LimitDistance"),
        TypeDirectedItem("LimitLocationConstraint", "LimitLocation"),
        TypeDirectedItem("LimitRotationConstraint", "LimitRotation"),
        TypeDirectedItem("LimitScaleConstraint", "LimitScale"),
        TypeDirectedItem("MaintainVolumeConstraint", "MaintainVolume"),
        TypeDirectedItem("TransformConstraint", "Transform"),
        TypeDirectedItem("TransformCacheConstraint", "TransformCache"),
        TypeDirectedItem("ClampToConstraint", "ClampTo"),
        TypeDirectedItem("DampedTrackConstraint", "DampedTrack"),
        TypeDirectedItem("KinematicConstraint", "Ik"),
        TypeDirectedItem("LockedTrackConstraint", "LockedTrack"),
        TypeDirectedItem("SplineIKConstraint", "SplineIk"),
        TypeDirectedItem("StretchToConstraint", "StretchTo"),
        TypeDirectedItem("TrackToConstraint", "TrackTo"),
        TypeDirectedItem("ActionConstraint", "Action"),
        TypeDirectedItem("ArmatureConstraint", "Armature"),
        TypeDirectedItem("ChildOfConstraint", "ChildOf"),
        TypeDirectedItem("FloorConstraint", "Floor"),
        TypeDirectedItem("FollowPathConstraint", "FollowPath"),
        TypeDirectedItem("PivotConstraint", "Pivot"),
        TypeDirectedItem("ShrinkwrapConstraint", "Shrinkwrap"),
    ],
)

TYPE_DIRECTED_PAIRS: List[TypeDirectedPair] = [
    ATTRIBUTE_PAIR,
    CURVE_PAIR,
    LIGHT_PAIR,
    OBJECT_MODIFIER_PAIR,
    OBJECT_CONSTRAINT_NEW_PAIR,
]

# MANUAL PATCH: nullability overrides.
#
# Whether a property can be None is guessed from RNA flags, which are
# sometimes wrong. Wrongly non-nullable pointer props now fail loudly at
# runtime ("unexpected None for non-nullable property") -- add an entry
# (struct, prop) -> nullable here when that happens.
NULLABILITY_OVERRIDES: Dict[Tuple[str, str], bool] = {
    ("DepsgraphObjectInstance", "instance_object"): True,
    ("DepsgraphObjectInstance", "particle_system"): True,
}

def nullability(struct_pyid: str, prop_pyid: str, heuristic: bool) -> bool:
    """The final nullability decision for a property: the RNA-derived
    heuristic unless explicitly overridden."""
    return NULLABILITY_OVERRIDES.get((struct_pyid, prop_pyid), heuristic)


IGNORE_ARRAY_LENGTHS: Set[SomeProp] = set([
    SomeProp("MeshPolygon", "vertices"),
    SomeProp("Image", "pixels"),
])

def fix_dummy_enums(enum_by_ptr: Dict[int, Enum]) -> None:
    # MANUAL PATCH: hack some 'DUMMY' enums into useful ones
    for ptr in enum_by_ptr:
        enum = enum_by_ptr[ptr]
        if enum.rs_name == "ColorManagedViewSettingsViewTransform":
            enum.items = [
                EnumItem("Standard", is_already_camel_case=True),
            ]
            break
    else:
        raise NotImplementedError("missing ColorManagedViewSettingsViewTransform")

def apply_manual_patches(class_by_pyid: Dict[str, Trait]) -> None:
    class_by_pyid["ID"].concrete_impl_pyids.append("Curve")
    class_by_pyid["Curve"].concrete_impl_pyids.append("Curve")


    # InlineShaderNodes is special for some reason: it doesn't appear in the bpy.types stuff
    # https://projects.blender.org/blender/blender/src/commit/4961ed3befbd723cfa8c5dbc1f0f18ba39a9be7b/doc/python_api/sphinx_doc_gen.py#L2192
    inline_shader_nodes = Trait(
        pyid="InlineShaderNodes",
        supertrait_pyid=None,
        concrete_impl_pyids=[],
        trait_pyids=["InlineShaderNodes"],
        props=[
            Prop(
                pyid="node_tree",
                read_only=True,
                nullable=False,
                prop_type=class_by_pyid["NodeTree"],
            )],
        functions=[],
    )
    class_by_pyid["InlineShaderNodes"] = inline_shader_nodes
    # And fix the function to get it...
    for func in class_by_pyid["Material"].functions:
        if func.pyid != "inline_shader_nodes":
            continue
        func.return_types = [ReturnType(typ=inline_shader_nodes, is_never_none=True)]
        break
    else:
        raise AssertionError("Missing inline_shader_nodes")

    # 1. make 'Nodes.new' type directed:
    # FROM > Nodes.new(typ_: &str) -> SomeNode;
    #   TO > ShaderNodes.new::<A: IsShaderNode>() -> A;

    # Remove new
    nodes = class_by_pyid["Nodes"]
    nodes.functions = [f for f in nodes.functions if f.pyid != "new"]
    # TODO save the old one for below

    # Make concrete versions for each

    for node_type in NODE_TYPES:
        pyid = f"{node_type}Nodes"
        class_by_pyid[pyid] = Trait(
            pyid=pyid,
            supertrait_pyid="Nodes",
            concrete_impl_pyids=[], # TODO needed?
            trait_pyids=["Nodes", pyid], # TODO more needed (bpypropcollection, etc)?
            props=[],
            functions=[Function(
                pyid="new",
                args=[Arg(
                    pyid="type",
                    is_required=True,
                    is_never_none=True,
                    typ=String(),
                )],
                return_types=[ReturnType(typ=String())],
                type_directed_override=TypeDirectedOverride(
                    arg_index=0,
                    return_index=0,
                    trait_type=f"{node_type}Node",
                    generic_type_param="A",
                    items_type=None,
                ),
            )],
        )

    # raise NotImplementedError()
    node_tree = class_by_pyid["NodeTree"]
    node_tree.props = [p for p in node_tree.props if p.pyid != "nodes"]
    # TODO save the old one for below

    for node_type in NODE_TYPES:
        pyid = f"{node_type}NodeTree"
        this_node_tree = class_by_pyid[pyid]
        this_node_tree.props.append(Prop(
            pyid="nodes",
            read_only=True, # TODO correct?
            nullable=False,
            prop_type=class_by_pyid[f"{node_type}Nodes"],
        ))

    #
    # 2. Concrete impls get specialised 'new'
    # struct ShaderNodes {
    #   fn new<A: IsShaderNode>(&self) -> A
    # }
    # impl IsNodes for ShaderNodes {}
    # impl BpyPropCollection for ShaderNodes {
    #   type Item = ShaderNode;
    # }
    # 3. IsNodeTree loses 'get_nodes'
    # 4. Concrete 'XNodeTree's get specialised 'get_nodes'
    # 5. get_node_tree specialised return type where necessary
    # etc.

    for ignore in IGNORE_ARRAY_LENGTHS:
        trait = class_by_pyid[ignore.struct_pyid]
        prop = next(x for x in trait.props if x.pyid == ignore.prop_pyid)
        assert prop is not None
        assert isinstance(prop.prop_type, Prim)
        prop.prop_type.array_dimensions = (-1, 0, 0)

    # Also make some shared nodes available to all XNodeTrees
    # This is a hack
    for node_type in NODE_TYPES:
        node_name = f"{node_type}Node"
        node = class_by_pyid[node_name]
        sub_types = NODE_SUB_TYPES[node_type]
        expanded_sub_types = []
        for sub_type in sub_types:
            cl = class_by_pyid[sub_type]
            if len(cl.concrete_impl_pyids) > 0:
                # We're a super class node
                expanded_sub_types.extend(cl.concrete_impl_pyids)
            else:
                # We're a real node
                expanded_sub_types.append(sub_type)
        for sub_type in expanded_sub_types:
            node.concrete_impl_pyids.append(sub_type)
            class_by_pyid[sub_type].trait_pyids.append(node_name)
