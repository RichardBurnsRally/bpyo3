from __future__ import annotations
import dataclasses
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, TextIO, Tuple, Union
from types import MethodType
from collections import OrderedDict

import bpy  # type: ignore
import _bpy  # type: ignore
import _rna_info  # type: ignore

RUST_KEYWORDS: Set[str] = set([
    "as",
    "box",
    "break",
    "const",
    "continue",
    "crate",
    "else",
    "enum",
    "extern",
    "false",
    "fn",
    "for",
    "if",
    "impl",
    "in",
    "let",
    "loop",
    "match",
    "mod",
    "move",
    "mut",
    "pub",
    "ref",
    "return",
    "self",
    "Self",
    "static",
    "struct",
    "super",
    "trait",
    "true",
    "type",
    "unsafe",
    "use",
    "where",
    "while",
])

def sanitise_rs_arg(s: str) -> str:
    if s in RUST_KEYWORDS:
        return s + "_"
    return s

# magic configs

# Type directed pairs turn functions from:
# > fn with_thing(some_item: ThingItems) -> SomeThing
# into generics
# > fn with_thing<A: IsThingItem>() -> A
# and creates the associated trait:
# > trait IsThingItem {
# >     const ITEM_VALUE: IsThingItem;
# > }
# which allows turning the A into a ThingItems
# and impls for that trait:
# > impl IsThingItem for Thing1 {
# >     const ITEM_VALUE: IsThingItem = IsThingItem::Thing1,
# > }
# so users don't have to match on SomeThing.

@dataclass
class TypeDirectedItem:
    struct_name: str
    item_name: str

@dataclass
class TypeDirectedPair:
    trait_type: str
    items_type: str
    items: List[TypeDirectedItem]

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
        TypeDirectedItem("SurfaceDeformModifier", "Surface"), 
        TypeDirectedItem("SurfaceModifier", "SurfaceDeform"), 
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

def substitute_item_type_directed_pair(item_name: str) -> str:
    """Return SomeX for types which have it, else return X"""
    for pair in TYPE_DIRECTED_PAIRS:
        if pair.trait_type == item_name:
            return f"Some{item_name}"
    return item_name

# types and processed globals

@dataclass
class EnumItem:
    pyid: str
    is_already_camel_case: bool = False

    def rs_name(self) -> str:
        if self.is_already_camel_case:
            return self.pyid
        else:
            return snake_case_to_camel_case(self.pyid)

    def __hash__(self):
        return self.pyid.__hash__()

@dataclass
class Enum:
    ptr: int
    rs_name: str
    items: List[EnumItem]

    def arg_type(self) -> str:
        return self.rs_name

    def result_type(self) -> str:
        return self.rs_name

@dataclass
class EnumSet:
    enum: Enum

    def arg_type(self) -> str:
        return f"HashSet<{self.enum.rs_name}>"

    def result_type(self) -> str:
        return f"HashSet<{self.enum.rs_name}>"

@dataclass
class Prop:
    pyid: str
    read_only: bool
    nullable: bool
    prop_type: SomeType

    def arg_type(self) -> str:
        ty = self.prop_type.arg_type()
        return "Option<" + ty + ">" if self.nullable else ty

    def result_type(self) -> str:
        ty = self.prop_type.result_type()
        return "Option<" + ty + ">" if self.nullable else ty

@dataclass
class Arg:
    pyid: str
    is_required: bool
    is_never_none: bool
    typ: SomeType

    def arg_type(self) -> str:
        ty = self.typ.arg_type()
        return ty if self.is_required and self.is_never_none else "Option<" + ty + ">"

@dataclass
class ReturnType:
    typ: SomeType
    is_never_none: bool = False

    def result_type(self) -> str:
        ty = self.typ.result_type()
        return ty if self.is_never_none else "Option<" + ty + ">"

@dataclass
class TypeDirectedOverride:
    arg_index: int
    generic_type_param: str
    return_index: int
    trait_type: str
    items_type: Optional[str]

@dataclass
class Function:
    pyid: str
    args: List[Arg]
    return_types: List[ReturnType]
    type_directed_override: Optional[TypeDirectedOverride]

    def rs_name(self) -> str:
        return sanitise_rs_arg(self.pyid)

    def return_type(self) -> str:
        parts: List[str] = []
        for (i, x) in enumerate(self.return_types):
            t = self.type_directed_override
            if t is not None and t.return_index == i:
                parts.append(t.generic_type_param)
            else:
                parts.append(x.result_type())
        ret = ", ".join(parts)
        return "(" + ret + ")"

@dataclass
class SocketInfo:
    index: int
    full_name: str
    suffix: Optional[int]
    typ: str

    def rust_name(self) -> str:
        n = self.full_name.replace(" ", "").replace("-", "")
        s = self.suffix if self.suffix is not None else ""
        r = f"{n}{s}"
        if r[0].isdigit():
            r = "_" + r
        return r

@dataclass
class Trait:
    pyid: str
    supertrait_pyid: Optional[str]
    concrete_impl_pyids: List[str] # structs which implement this trait
    trait_pyids: List[str] # traits which the struct must implement
    props: List[Prop]
    functions: List[Function]
    node_socket_inputs: Dict[str, List[SocketInfo]] = dataclasses.field(default_factory=dict)
    node_socket_outputs: Dict[str, List[SocketInfo]] = dataclasses.field(default_factory=dict)

    def arg_type(self) -> str:
        if len(self.concrete_impl_pyids) > 0:
            # return "Some" + self.pyid
            return f"&impl Is{self.pyid}<'py>"
        else:
            # TODO?
            return f"&{self.pyid}<'py>"

    def result_type(self) -> str:
        if len(self.concrete_impl_pyids) > 0:
            return f"Some{self.pyid}<'py>"
        else:
            return f"{self.pyid}<'py>"

@dataclass
class PrimBool:
    pass

@dataclass
class PrimFloat:
    pass

@dataclass
class PrimInt:
    pass

@dataclass
class Prim:
    ty: Union[PrimBool, PrimFloat, PrimInt]
    array_dimensions: Tuple[int, int, int]

    def rs_name(self) -> str:
        if isinstance(self.ty, PrimBool):
            return "bool"
        elif isinstance(self.ty, PrimFloat):
            return "f32"
        elif isinstance(self.ty, PrimInt):
            return "i64"
        else:
            raise NotImplementedError

    def arg_type(self) -> str:
        (x, y, _z) = self.array_dimensions
        if x == 1 and y > 1:
            return f"Vec<[{self.rs_name()}; {y}]>"
        elif x == -1:
            return f"Vec<{self.rs_name()}>"
        elif x == 0:
            return self.rs_name()
        elif y > 0:
            return f"[[{self.rs_name()}; {y}]; {x}]"
        else:
            return f"[{self.rs_name()}; {x}]"

    def result_type(self) -> str:
        return self.arg_type()

@dataclass
class String:
    pass

    def arg_type(self) -> str:
        return "&str"

    def result_type(self) -> str:
        return "String"

@dataclass
class Collection:
    collection_type: Optional[Trait]
    item_type: Trait

    def arg_type(self) -> str:
        return "&" + self.result_type()

    def result_type(self) -> str:
        if self.collection_type is None:
            return f"BpyPropCollection<'py, {self.item_type.result_type()}>"
        else:
            return self.collection_type.result_type()


SomeType = Union[EnumSet, Enum, String, Trait, Prim, Collection]

def type_sort_key(x: SomeType):
    if isinstance(x, Enum):
        return (1, x.rs_name)
    elif isinstance(x, Trait):
        return (2, x.pyid)
    elif isinstance(x, Collection):
        return (3, x.item_type.pyid)
    else:
        raise NotImplementedError

# Utility functions

def snake_case_to_camel_case(s: str) -> str:
    if s[0].isdigit():
        s = "N" + s
    s = s.replace(" ", "_").replace(".", "_").replace("@", "_")
    return "".join(map(lambda x: x.title(), s.split("_")))

import re
camel_pattern = re.compile(r"(?<!^)(?=[A-Z])")

def camel_case_to_snake_case(s: str) -> str:
    return camel_pattern.sub('_', s).lower()

def py_prim_type(prop: _rna_info.InfoPropertyRNA) -> Optional[Prim]:
    ty = None
    if prop.type == "boolean":
        ty = PrimBool()
    elif prop.type == "float":
        ty = PrimFloat()
    elif prop.type == "int":
        ty = PrimInt()
    if ty is None:
        return None
    array_dimensions = prop.array_dimensions
    if len(array_dimensions) != 3:
        array_dimensions = (0, 0, 0)
    return Prim(ty, array_dimensions)

################################################################################
# Collect info
################################################################################

# Structs
py_structs, py_funcs, py_ops, py_props = _rna_info.BuildRNAInfo()

#Enums
enum_by_ptr: Dict[int, Enum] = dict()
# Pull global enum data
rna_enum_dict = _bpy.rna_enum_items_static()
# these dummy enums are handled later, where we can get the pointer
for key in ("rna_enum_dummy_NULL_items", "rna_enum_dummy_DEFAULT_items"):
    del rna_enum_dict[key]
for key, enum_items in rna_enum_dict.items():
    rs_name = snake_case_to_camel_case(key.removeprefix("rna_enum_"))
    # Headings have identifier == ""
    item_props = [p for p in enum_items if p.identifier != ""]
    first_prop = item_props[0]
    # there can be duplicate items
    items = list(OrderedDict.fromkeys([EnumItem(p.identifier) for p in item_props]))
    ptr = first_prop.as_pointer()
    enum_by_ptr[ptr] = Enum(ptr, rs_name, items)

# Pull anonymous enum data
extra_enums = dict()
for struct_key in py_structs:
    struct = py_structs[struct_key]
    for prop in struct.properties:
        if prop.type != "enum":
            continue
        assert prop.enum_pointer is not None, ("Null enum pointer!", struct.identifier, prop.identifier)
        if prop.enum_pointer in enum_by_ptr:
            continue
        if prop.enum_pointer in extra_enums:
            extra_enums[prop.enum_pointer].append((struct.identifier, prop))
        else:
            extra_enums[prop.enum_pointer] = [(struct.identifier, prop)]
    for func in struct.functions:
        for arg in func.args:
            if arg.type != "enum":
                continue
            assert arg.enum_pointer is not None, ("Null enum pointer!", struct.identifier, func.identifier, arg.identifier)
            if arg.enum_pointer in enum_by_ptr:
                continue
            struct_name = struct.identifier + snake_case_to_camel_case(func.identifier)
            if arg.enum_pointer in extra_enums:
                extra_enums[arg.enum_pointer].append((struct_name, arg))
            else:
                extra_enums[arg.enum_pointer] = [(struct_name, arg)]
        for return_value in func.return_values:
            if return_value.type != "enum":
                continue
            assert return_value.enum_pointer is not None, ("Null enum pointer!", struct.identifier, return_value.identifier)
            if return_value.enum_pointer in enum_by_ptr:
                continue
            if return_value.enum_pointer in extra_enums:
                extra_enums[return_value.enum_pointer].append((struct.identifier, return_value))
            else:
                extra_enums[return_value.enum_pointer] = [(struct.identifier, return_value)]

for ptr in extra_enums:
    props = extra_enums[ptr]
    if len(props) > 1:
        if all([len(p.enum_items) == 0 for (_, p) in props]):
            enum_by_ptr[ptr] = Enum(ptr, "DummyNullItems", [])
            continue
        if all([all(["DEFAULT" == i[0] for i in p.enum_items]) for (_, p) in props]):
            enum_by_ptr[ptr] = Enum(ptr, "DummyDefaultItems", [EnumItem("DEFAULT")])
            continue
    # assert len(props) == 1, [(s, p.identifier) for (s, p) in props]
    (struct_name, prop) = props[0]
    rs_name = struct_name + snake_case_to_camel_case(prop.identifier)
    items = [EnumItem(n) for (n, _, _) in prop.enum_items if n != ""]
    items = list(OrderedDict.fromkeys(items))
    enum_by_ptr[ptr] = Enum(ptr, rs_name, items)

# hack some 'DUMMY' enums into useful ones
for ptr in enum_by_ptr:
    enum = enum_by_ptr[ptr]
    if enum.rs_name == "ColorManagedViewSettingsViewTransform":
        enum.items = [
            EnumItem("Standard", is_already_camel_case=True),
        ]
        break
else:
    raise NotImplementedError("missing ColorManagedViewSettingsViewTransform")

# all structs, by identifier
py_struct_by_identifier = dict()
for key in py_structs:
    struct = py_structs[key]
    # skip operators
    #if "_OT_" in struct.identifier:
    #    continue
    py_struct_by_identifier[struct.identifier] = struct

# compute subclasses
subclasses_by_pyid = dict()
baseclass_by_pyid = dict()
for id in py_struct_by_identifier:
    subclasses_by_pyid[id] = set()
def walk_to_root(id: str) -> None:
    struct = py_struct_by_identifier[id]
    if struct.base is None:
        return
    base_id = struct.base.identifier
    baseclass_by_pyid[id] = base_id
    subclasses_by_pyid[base_id].add(id)
    walk_to_root(base_id)
for id in py_struct_by_identifier:
    walk_to_root(id)

# reify structs and trait heirarchies
def walk_baseclasses(id: str) -> List[str]:
    baseclasses = []
    while True:
        baseclass = baseclass_by_pyid.get(id)
        if baseclass is None:
            return baseclasses
        else:
            baseclasses.append(baseclass)
            id = baseclass

def walk_trait_impls(id: str) -> List[str]:
    subclasses = subclasses_by_pyid[id]
    result = []
    for subclass in subclasses:
        if len(subclasses_by_pyid[subclass]) == 0:
            result.append(subclass)
        else:
            result.extend(walk_trait_impls(subclass))
    return result

class_by_pyid: Dict[str, Trait] = dict()
traits_reached_by_prop: Set[str] = set()

for id in subclasses_by_pyid:
    subclasses = subclasses_by_pyid[id]
    traits = walk_baseclasses(id)
    traits.append(id)
    supertrait = baseclass_by_pyid.get(id)
    concrete_impl_pyids = walk_trait_impls(id)
    class_by_pyid[id] = Trait(
        pyid=id,
        supertrait_pyid=supertrait,
        concrete_impl_pyids=concrete_impl_pyids,
        trait_pyids=traits,
        props=[], # Filled in later
        functions=[], # Filled in later
    )

collection_target_pyids: Set[str] = set()

def determine_prop_type(prop: _rna_info.InfoPropertyRNA) -> SomeType:
    prim_type = py_prim_type(prop)
    if prim_type is not None:
        return prim_type
    assert prop.array_length == 0
    if prop.type == "enum":
        enum = enum_by_ptr[prop.enum_pointer]
        # Denotes enum set for some reason
        if prop.is_enum_flag:
            return EnumSet(enum)
        else:
            return enum
    elif prop.type == "string":
        return String()
    elif prop.type == "pointer":
        trait = class_by_pyid[prop.fixed_type.identifier]
        if len(trait.concrete_impl_pyids) > 0:
            traits_reached_by_prop.add(trait.pyid)
        return trait
    elif prop.type == "collection":
        collection_type = None
        if prop.collection_type is not None:
            collection_type = class_by_pyid[prop.collection_type.identifier]
        if prop.fixed_type is None:
            # hack for RBR addon CollectionProperty not having fixed_type
            print(f"Warning: {prop.identifier} has no fixed_type")
            item_type = class_by_pyid["ID"]
        else:
            item_type_pyid = prop.fixed_type.identifier
            collection_target_pyids.add(item_type_pyid)
            item_type = class_by_pyid[item_type_pyid]
            if len(item_type.concrete_impl_pyids):
                traits_reached_by_prop.add(item_type.pyid)
        return Collection(
            collection_type=collection_type,
            item_type=item_type,
        )
    else:
        raise NotImplementedError(f"can't convert type {prop.type}")

# fill props
def fill_props(trait: Trait) -> None:
    py_struct = py_struct_by_identifier[trait.pyid]
    for prop in py_struct.properties:
        optional = not (prop.is_never_none or prop.default is not None or prop.is_readonly)
        prop_type = determine_prop_type(prop)
        trait.props.append(Prop(
            pyid=prop.identifier,
            read_only=prop.is_readonly,
            nullable=optional,
            prop_type=prop_type,
        ))

for trait in class_by_pyid.values():
    fill_props(trait)

def make_func_type_directed_pair(
    func: Function,
    pair: TypeDirectedPair,
) -> Optional[TypeDirectedOverride]:
    for (i, arg) in enumerate(func.args):
        if isinstance(arg.typ, Enum):
            arg_index = i
            break
    else:
        return
    for (i, return_type) in enumerate(func.return_types):
        if not return_type.is_never_none:
            continue
        if isinstance(return_type.typ, Trait):
            if return_type.typ.pyid == pair.trait_type:
                return_type_index = i
                break
    else:
        return
    return TypeDirectedOverride(
        arg_index=arg_index,
        generic_type_param="A",
        trait_type=pair.trait_type,
        items_type=pair.items_type,
        return_index=return_type_index,
    )

def make_func_type_directed(
    func: Function,
) -> Optional[TypeDirectedOverride]:
    for pair in TYPE_DIRECTED_PAIRS:
        override = make_func_type_directed_pair(func, pair)
        if override is not None:
            return override


def pyfunc_is_inherited_method(py_func, identifier):
    assert type(py_func) == MethodType
    # Exclude Mix-in classes (after the first), because these don't get their own documentation.
    cls = py_func.__self__
    if (py_func_base := getattr(cls.__base__, identifier, None)) is not None:  # type: ignore
        if type(py_func_base) == MethodType:
            if py_func.__func__ == py_func_base.__func__:
                return True
        elif type(py_func_base) == bpy.types.bpy_func:
            return True
    return False


# fill functions
def fill_functions(trait: Trait) -> None:
    py_struct = py_struct_by_identifier[trait.pyid]
    for func in py_struct.functions:
        if func.is_classmethod:
            continue
        args = []
        for arg in func.args:
            arg_type = determine_prop_type(arg)
            args.append(Arg(
                pyid=arg.identifier,
                is_required=arg.is_required,
                # horrific hack, but arg.is_never_none is often false when it
                # should be true
                is_never_none="or None" not in arg.description,
                typ=arg_type,
            ))
        return_types = []
        for return_value in func.return_values:
            typ = determine_prop_type(return_value)
            return_types.append(ReturnType(
                is_never_none="or None" not in return_value.description,
                typ=typ,
            ))
        func = Function(
            pyid=func.identifier,
            args=args,
            return_types=return_types,
            type_directed_override=None,
        )
        func.type_directed_override = make_func_type_directed(func)
        trait.functions.append(func)
    # there are also functions under this which don't exist in the regular
    # functions list
    for identifier, py_func in py_struct.get_py_functions():
        if type(py_func) == MethodType:
            # Including methods means every operators "poll" function example
            # would be listed in documentation which isn't useful.
            #
            # However, excluding all of them is also incorrect as it means class methods defined
            # in `_bpy_types.py` for example are excluded, making some utility functions entirely hidden.
            if (bl_rna := getattr(py_func.__self__, "bl_rna", None)) is not None:
                if bl_rna.functions.get(identifier) is not None:
                    continue
            del bl_rna

            # Only inline the method if it's not inherited from another class.
            if pyfunc_is_inherited_method(py_func, identifier):
                continue

        import inspect
        signature = inspect.signature(py_func)
        arg_str = str(signature)

        if not (arg_str.startswith("(self, ") or arg_str == "(self)"):
            continue

        arg_str = "()" if (arg_str == "(self)") else ("(" + arg_str[7:])
        if arg_str == "()":
            used_functions = set()
            for f in trait.functions:
                used_functions.add(f.pyid)
            for p in trait.props:
                used_functions.add(f"get_{p.pyid}")
                used_functions.add(f"set_{p.pyid}")
            if py_func.__name__ in used_functions:
                continue
            func = Function(
                pyid=py_func.__name__,
                args=[],
                return_types=[],
                type_directed_override=None,
            )
            trait.functions.append(func)



for trait in class_by_pyid.values():
    fill_functions(trait)

# Hacks to improve usability

class_by_pyid["ID"].concrete_impl_pyids.append("Curve")
class_by_pyid["Curve"].concrete_impl_pyids.append("Curve")

for prop in class_by_pyid["DepsgraphObjectInstance"].props:
    if prop.pyid != "instance_object":
        continue
    prop.nullable = True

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
NODE_TYPES: List[str] = ["Compositor", "Geometry", "Shader"]

NODE_SUB_TYPES: Dict[str, List[str]] = {
    # So-called 'Function' nodes can be used in geometry node trees
    "Compositor": ["NodeGroupInput", "NodeGroupOutput"],
    "Geometry": ["FunctionNode", "NodeGroupInput", "NodeGroupOutput"],
    "Shader": ["NodeGroupInput", "NodeGroupOutput"],
}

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

@dataclass
class SomeProp:
    struct_pyid: str
    prop_pyid: str

    def __hash__(self) -> int:
        return (self.struct_pyid, self.prop_pyid).__hash__()

IGNORE_ARRAY_LENGTHS: Set[SomeProp] = set([
    SomeProp("MeshPolygon", "vertices"),
    SomeProp("Image", "pixels"),
])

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

# Pull node socket information

node_socket_standard = class_by_pyid["NodeSocketStandard"]
node_socket_pyids = set(node_socket_standard.concrete_impl_pyids)

# Some nodes can't be created directly and defer to other types of nodes, seems
# like a blender bug. Probably part of the big node unification?
def fixup_awkward_node_types(node_type):
    if node_type == "CompositorNodeGamma":
        return "ShaderNodeGamma"
    return node_type

for node_type in NODE_TYPES:
    super_node_name = f"{node_type}Node"
    super_node = class_by_pyid[super_node_name]
    node_tree_type = f"{node_type}NodeTree"
    # Make an approprite node tree
    node_tree = bpy.data.node_groups.new(node_tree_type, node_tree_type)
    # Collect concrete node classes
    concrete_nodes = []
    for node_type in super_node.concrete_impl_pyids:
        if "CustomGroup" in node_type:
            # TODO this is useless, the RBR shader nodes aren't showing up in BuildRNAInfo
            custom_group = class_by_pyid[node_type]
            concrete_nodes.extend(custom_group.concrete_impl_pyids)
        else:
            concrete_nodes.append(node_type)
    # Handle each node type for that node tree
    for node_type in concrete_nodes:
        # Make the node
        node_type = fixup_awkward_node_types(node_type)
        node = node_tree.nodes.new(node_type)
        # Pull socket information about the node
        def collect_sockets(node_sockets) -> Dict[str, List[SocketInfo]]:
            sockets = dict()
            for i, socket in enumerate(node_sockets):
                socket_type = type(socket).__name__
                if socket_type == "NodeSocketVirtual":
                    continue
                v = SocketInfo(
                    index = i,
                    full_name=socket.name,
                    typ=socket_type,
                    suffix=None,
                )
                if socket_type in sockets:
                    sockets[socket_type].append(v)
                else:
                    sockets[socket_type] = [v]
            # fixup duplicate node socket names
            # TODO make the suffix more usefully distinguish them!
            for ty in sockets:
              vals = sockets[ty]
              seen = set()
              name_suffixes = dict()
              for socket_info in vals:
                if socket_info.full_name in seen:
                  name_suffixes[socket_info.full_name] = 1
                else:
                  seen.add(socket_info.full_name)

              for i, socket_info in enumerate(vals):
                name = socket_info.full_name
                if name in name_suffixes:
                  suf = name_suffixes[name]
                  name_suffixes[name] += 1
                  socket_info.suffix = suf
                  sockets[ty][i] = socket_info
            return sockets
        node_class = class_by_pyid[node_type]
        node_class.node_socket_inputs = collect_sockets(node.inputs)
        node_class.node_socket_outputs = collect_sockets(node.outputs)

# Prune anything that isn't reachable from our targets

reachable_types: Dict[Union[int, str], SomeType] = dict()

def walk_some_type(some_type: SomeType) -> None:
    if isinstance(some_type, Enum):
        ptr = some_type.ptr
        enum = enum_by_ptr[ptr] 
        reachable_types[ptr] = enum
    elif isinstance(some_type, EnumSet):
        walk_some_type(some_type.enum)
    elif isinstance(some_type, Trait):
        pyid = some_type.pyid
        trait = class_by_pyid[pyid] 
        walk_trait(trait)
    elif isinstance(some_type, Collection):
        col_type = some_type.collection_type
        if col_type is None:
            fake_id = "SomeTypeOfCollection" + some_type.item_type.pyid
        else:
            fake_id = "SomeTypeOfCollection" + col_type.pyid
        reachable_types[fake_id] = some_type
        if col_type is not None:
            walk_trait(col_type)
        item_type = some_type.item_type
        walk_trait(item_type)
    elif isinstance(some_type, String):
        return
    elif isinstance(some_type, Prim):
        return
    else:
        raise NotImplementedError("missing case", type(some_type))


def walk_prop(prop: Prop) -> None:
    walk_some_type(prop.prop_type)

def walk_function(func: Function) -> None:
    for arg in func.args:
        walk_some_type(arg.typ)
    for ty in func.return_types:
        walk_some_type(ty.typ)

def walk_trait(trait: Trait) -> None:
    if trait.pyid in reachable_types:
        return
    reachable_types[trait.pyid] = trait
    for prop in trait.props:
        walk_prop(prop)
    for func in trait.functions:
        walk_function(func)
    if trait.supertrait_pyid is not None:
        supertrait = class_by_pyid[trait.supertrait_pyid]
        walk_trait(supertrait)
    for impl_pyid in trait.concrete_impl_pyids:
        impl = class_by_pyid[impl_pyid]
        walk_trait(impl)
    for trait_pyid in trait.trait_pyids:
        trait = class_by_pyid[trait_pyid]
        walk_trait(trait)

blend_data = class_by_pyid["BlendData"]
walk_trait(blend_data)

context = class_by_pyid["Context"]
walk_trait(context)

######################################################################
# Generate rust
######################################################################

def generate(file: Optional[TextIO]) -> None:
    def write(s: str = "") -> None:
        print(s, file=file)

    def impl_struct(trait: Trait) -> None:
        write(f"impl<'py> BpyStruct<'py> for {trait.pyid}<'py> {{")
        write(f"    const PYTHON_TYPE: &'static str = \"{trait.pyid}\";")
        write(f"    fn unchecked_from_bound(raw: Bound<'py, PyAny>) -> Self {{")
        write(f"        Self(raw)")
        write(f"    }}")
        write(f"    fn bound(&self) -> &Bound<'py, PyAny> {{")
        write(f"        &self.0")
        write(f"    }}")
        write(f"}}")

        write(f"impl<'py> FromPyObject<'_, 'py> for {trait.pyid}<'py> {{")
        write(f"    type Error = PyErr;")
        write(f"    fn extract(ob: Borrowed<'_, 'py, PyAny>) -> Result<Self, Self::Error> {{")
        write(f"        Ok(Self(ob.to_owned()))")
        write(f"    }}")
        write(f"}}")

        write(f"impl<'a, 'py: 'a> IntoPyObject<'py> for &'a {trait.pyid}<'py> {{")
        write(f"    type Target = PyAny;")
        write(f"    type Output = Borrowed<'a, 'py, Self::Target>;")
        write(f"    type Error = PyErr;")
        write(f"    fn into_pyobject(self, py: Python<'py>) -> Result<Self::Output, Self::Error> {{")
        write(f"        Ok(self.0.as_borrowed())")
        write(f"    }}")
        write(f"}}")

        write(f"impl<'py> IntoPyObject<'py> for {trait.pyid}<'py> {{")
        write(f"    type Target = PyAny;")
        write(f"    type Output = Bound<'py, Self::Target>;")
        write(f"    type Error = PyErr;")
        write(f"    fn into_pyobject(self, py: Python<'py>) -> Result<Self::Output, Self::Error> {{")
        write(f"        Ok(self.0)")
        write(f"    }}")
        write(f"}}")

    def def_enum(enum: Enum) -> None:
        write(f"#[derive(Clone, Copy, Debug, PartialEq, Hash, Eq)]")
        write(f"pub enum {enum.rs_name} {{")
        for item in enum.items:
            write(f"    {item.rs_name()},")
        write(f"}}")

    def impl_enum(enum: Enum) -> None:
        write(f"impl {enum.rs_name} {{")
        write(f"    fn to_py_name(self) -> &'static str {{")
        write(f"        match self {{")
        for item in enum.items:
            write(f"            Self::{item.rs_name()} => \"{item.pyid}\",")
        write(f"        }}")
        write(f"    }}")
        write(f"}}")

        write(f"impl<'a, 'py> FromPyObject<'a, 'py> for {enum.rs_name} {{")
        write(f"    type Error = PyErr;")
        write(f"    fn extract(ob: Borrowed<'a, 'py, PyAny>) -> Result<Self, <Self as FromPyObject<'a, 'py>>::Error> {{")
        write(f"        let str = ob.extract::<PyBackedStr>()?;")
        write(f"        match &*str {{")
        for item in enum.items:
            write(f"            \"{item.pyid}\" => Ok(Self::{item.rs_name()}),")
        write(f"            _ => Err(PyValueError::new_err(\"invalid {enum.rs_name}\")),")
        write(f"        }}")
        write(f"    }}")
        write(f"}}")

        #write(f"impl<'a, 'py: 'a> IntoPyObject<'py> for &'a {enum.rs_name} {{")
        #write(f"    type Target = PyString;")
        #write(f"    type Output = Borrowed<'a, 'py, <Self as IntoPyObject<'py>>::Target>;")
        #write(f"    type Error = PyErr;")
        #write(f"    fn into_pyobject(self, py: Python<'py>) -> Result<<Self as IntoPyObject<'py>>::Output, <Self as IntoPyObject<'py>>::Error> {{")
        #write(f"        Ok(PyString::new(py, self.to_py_name()).as_borrowed())")
        #write(f"    }}")
        #write(f"}}")

        write(f"impl<'a, 'py> IntoPyObject<'py> for &'a {enum.rs_name} {{")
        write(f"    type Target = PyString;")
        write(f"    type Output = Bound<'py, <Self as IntoPyObject<'py>>::Target>;")
        write(f"    type Error = PyErr;")
        write(f"    fn into_pyobject(self, py: Python<'py>) -> Result<<Self as IntoPyObject<'py>>::Output, <Self as IntoPyObject<'py>>::Error> {{")
        write(f"        Ok(PyString::new(py, self.to_py_name()))")
        write(f"    }}")
        write(f"}}")

        write(f"impl<'py> IntoPyObject<'py> for {enum.rs_name} {{")
        write(f"    type Target = PyString;")
        write(f"    type Output = Bound<'py, <Self as IntoPyObject<'py>>::Target>;")
        write(f"    type Error = PyErr;")
        write(f"    fn into_pyobject(self, py: Python<'py>) -> Result<<Self as IntoPyObject<'py>>::Output, <Self as IntoPyObject<'py>>::Error> {{")
        write(f"        Ok(PyString::new(py, self.to_py_name()))")
        write(f"    }}")
        write(f"}}")

    def make_indexed_node(trait: Trait) -> None:
        for socket_type in trait.node_socket_inputs.keys():
            write(f"impl<'py> HasInputSocket<'py, {trait.pyid}Input{socket_type}> for {trait.pyid}<'py> {{}}")
        for socket_type in trait.node_socket_outputs.keys():
            write(f"impl<'py> HasOutputSocket<'py, {trait.pyid}Output{socket_type}> for {trait.pyid}<'py> {{}}")

    def make_socket_enums(inout: str, socket_infos: Dict[str, List[SocketInfo]]) -> None:
        for typ, sockets in socket_infos.items():
            name = f"{trait.pyid}{inout}{typ}"
            write(f"#[derive(Clone, Copy, Debug, PartialEq)]")
            write(f"pub enum {name} {{")
            for socket in sockets:
                write(f"    {socket.rust_name()},")
            write(f"}}")
            write(f"impl<'py> IndexedNodeSocket<'py> for {name} {{")
            write(f"    type SocketType = {typ}<'py>;")
            write(f"    fn socket_index(self) -> usize {{")
            write(f"        match self {{")
            for socket in sockets:
                write(f"            Self::{socket.rust_name()} => {socket.index},")
            write(f"        }}")
            write(f"    }}")
            write(f"}}")

    def fn_getter_setter(prop: Prop, visibility: bool = True) -> None:
        pub = "pub " if visibility else ""
        write(f"    {pub}fn get_{prop.pyid}(&self) -> PyResult<{prop.result_type()}> {{")
        write(f"        let x = self.bound().getattr(\"{prop.pyid}\")?;")
        write(f"        x.extract()")
        write(f"    }}")
        if not prop.read_only:
            write(f"    {pub}fn set_{prop.pyid}(&self, v: {prop.arg_type()}) -> PyResult<()> {{")
            write(f"        self.bound().setattr(\"{prop.pyid}\", v)")
            write(f"    }}")

    def fn_function(function: Function, visibility: bool = True) -> None:
        pub = "pub " if visibility else ""
        tdo = function.type_directed_override
        if tdo is None:
            generic = ""
        elif tdo.items_type is not None:
            generic = f"<{tdo.generic_type_param}: Is{tdo.trait_type}<'py> + IntoItems<{tdo.items_type}>>" if tdo is not None else ""
        else:
            generic = f"<{tdo.generic_type_param}: Is{tdo.trait_type}<'py>>" if tdo is not None else ""
        write(f"    {pub}fn {function.rs_name()}{generic}(")
        write(f"        &self,")
        for (i, arg) in enumerate(function.args):
            if tdo is not None and tdo.arg_index == i:
                continue
            write(f"        {sanitise_rs_arg(arg.pyid)}: {arg.arg_type()},")
        write(f"    ) -> PyResult<{function.return_type()}> {{")
        write(f"        let py = self.bound().py();")
        write(f"        let args = (")
        for (i, arg) in enumerate(function.args):
            if arg.is_required:
                if tdo is not None and tdo.arg_index == i:
                    if tdo.items_type is not None:
                        write(f"            A::INTO_ITEMS.into_pyobject(py)?,")
                    else:
                        write(f"            A::PYTHON_TYPE,")
                    continue
                write(f"            {sanitise_rs_arg(arg.pyid)}.into_pyobject(py)?,")
        write(f"        );")
        write(f"        let kwargs = PyDict::new(py);")
        for (i, arg) in enumerate(function.args):
            if not arg.is_required:
                if tdo is not None and tdo.arg_index == i:
                    raise NotImplementedError(function)
                write(f"        if let Some(v) = {sanitise_rs_arg(arg.pyid)} {{")
                write(f"            kwargs.set_item(\"{arg.pyid}\", v)?;")
                write(f"        }}")
        write(f"        let result = self.bound().call_method(\"{function.pyid}\", args, Some(&kwargs))?;")
        if function.return_type() == "()":
            write(f"        Ok(())")
        elif tdo is not None:
            write(f"        Ok(A::unchecked_from_bound(result))")
        else:
            write(f"        Ok(result.extract()?)")
        write(f"    }}")

    def gen_targets(pyid: str, props: List[Prop]) -> None:
        getters: List[Prop] = []
        setters: List[Prop] = []
        for prop in props:
            if not(isinstance(prop.prop_type, Prim)):
                continue
            getters.append(prop)
            if prop.read_only:
                continue
            setters.append(prop)

        # generate target types
        write(f"pub enum Get{pyid}Target {{")
        for prop in getters:
            rs_name = snake_case_to_camel_case(prop.pyid)
            typ = prop.prop_type.arg_type()
            if isinstance(prop.prop_type, Prim):
                if prop.prop_type.array_dimensions == (-1, 0, 0):
                    typ = prop.prop_type.rs_name()
            write(f"    {rs_name}(Vec<{typ}>),")
        write(f"}}")
        write(f"pub enum Set{pyid}Target {{")
        for prop in setters:
            rs_name = snake_case_to_camel_case(prop.pyid)
            typ = prop.prop_type.arg_type()
            if isinstance(prop.prop_type, Prim):
                if prop.prop_type.array_dimensions == (-1, 0, 0):
                    typ = prop.prop_type.rs_name()
            write(f"    {rs_name}(Vec<{typ}>),")
        write(f"}}")
        write(f"impl<'py> HasBpyPropCollectionTargets for {pyid}<'py> {{")
        write(f"    type GetTarget = Get{pyid}Target;")
        write(f"    type SetTarget = Set{pyid}Target;")
        write(f"}}")

        # generate target traits
        def write_target_trait(prefix: str, props: List[Prop]) -> None:
            write(f"impl BpyPropCollectionTarget for {prefix}{pyid}Target {{")
            write(f"    fn attribute_name(&self) -> String {{")
            if len(props) == 0:
                write(f"        panic!(\"should be impossible\")")
            else:
                write(f"        match self {{")
                for prop in props:
                    rs_name = snake_case_to_camel_case(prop.pyid)
                    write(f"            Self::{rs_name}(_) => \"{prop.pyid}\".into(),")
                write(f"        }}")
            write(f"    }}")

            write(f"    fn to_pylist<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyList>> {{")
            if len(props) == 0:
                write(f"        panic!(\"should be impossible\")")
            else:
                write(f"        match self {{")
                for prop in props:
                    rs_name = snake_case_to_camel_case(prop.pyid)
                    prim_type = prop.prop_type
                    assert isinstance(prim_type, Prim)
                    (x, _y, _z) = prim_type.array_dimensions
                    if x == 0:
                        write(f"            Self::{rs_name}(v) => PyList::new(py, v),")
                    elif prim_type.rs_name() == "bool":
                        write(f"            Self::{rs_name}(v) => {{")
                        write(f"                let v: Vec<{prim_type.rs_name()}> = v.iter().flat_map(|v| *v).collect();")
                        write(f"                PyList::new(py, v)")
                        write(f"            }},")
                    else:
                        write(f"            Self::{rs_name}(v) => PyList::new(py, bytemuck::cast_slice::<_, {prim_type.rs_name()}>(v)),")
                write(f"        }}")
            write(f"    }}")

            write(f"    fn set_from_pylist<'py>(&mut self, py: Bound<'py, PyList>) -> PyResult<()> {{")
            if len(props) == 0:
                write(f"        panic!(\"should be impossible\")")
            else:
                write(f"        match self {{")
                for prop in props:
                    rs_name = snake_case_to_camel_case(prop.pyid)
                    prim_type = prop.prop_type
                    assert isinstance(prim_type, Prim)
                    assert prim_type is not None
                    write(f"            Self::{rs_name}(v) => {{")
                    (x, _y, _z) = prim_type.array_dimensions
                    if x == 0:
                        write(f"                *v = py.extract()?;")
                    elif prim_type.rs_name() == "bool":
                        write(f"                let raw: Vec<{prim_type.rs_name()}> = py.extract()?;")
                        write(f"                *v = raw.into_iter().array_chunks::<{x}>().collect();")
                    else:
                        write(f"                let raw: Vec<{prim_type.rs_name()}> = py.extract()?;")
                        write(f"                *v = bytemuck::cast_slice(&raw).to_vec();")
                    write(f"                Ok(())")
                    write(f"            }},")
                write(f"        }}")
            write(f"    }}")
            write(f"}}")

        write_target_trait("Get", getters)
        write_target_trait("Set", setters)
        write()

    def write_struct(trait: Trait) -> None:
        write(f"#[derive(Clone, Debug)]")
        write(f"pub struct {trait.pyid}<'py>(pub Bound<'py, PyAny>);")
        impl_struct(trait)
        for trait_pyid in trait.trait_pyids:
            other = reachable_types[trait_pyid]
            assert isinstance(other, Trait)
            write(f"impl<'py> Is{other.pyid}<'py> for {trait.pyid}<'py> {{}}")
        write(f"impl<'py> {trait.pyid}<'py> {{")
        write(f"}}")

    write(f"// THIS MODULE IS AUTOGENERATED")
    write()
    write(f"use std::collections::HashSet;")
    write(f"use pyo3::exceptions::*;")
    write(f"use pyo3::prelude::*;")
    write(f"use pyo3::types::{{PyDict, PyList, PyString}};")
    write(f"use pyo3::pybacked::PyBackedStr;")
    write(f"use bytemuck;")
    write()
    write(f"use crate::traits::*;")
    write()

    write(f"")

    for ty in sorted(list(reachable_types.values()), key=type_sort_key):
        write()
        if isinstance(ty, Enum):
            enum = ty
            # Write enums
            if enum.rs_name == "DummyNullItems":
                write(f"type {enum.rs_name} = String;")
                continue
            if enum.rs_name == "DummyDefaultItems":
                # these can be treated as a string, except where they cannot :)
                write(f"type {enum.rs_name} = String;")
                continue

            def_enum(enum)
            impl_enum(enum)

        elif isinstance(ty, Trait):
            trait = ty
            if trait.pyid in collection_target_pyids:
                pyid = substitute_item_type_directed_pair(trait.pyid)
                gen_targets(pyid, trait.props)
            if trait.supertrait_pyid is None:
                supertrait = "BpyStruct<'py>"
            else:
                supertrait = reachable_types[trait.supertrait_pyid]
                assert isinstance(supertrait, Trait)
                supertrait = f"Is{supertrait.pyid}<'py>"
            write_struct(trait)
            write(f"pub trait Is{trait.pyid}<'py>: {supertrait} {{")
            for prop in trait.props:
                fn_getter_setter(prop, visibility=False)
            for func in trait.functions:
                fn_function(func, visibility=False)
            write(f"}}")
            # Sockets
            make_socket_enums("Input", trait.node_socket_inputs)
            make_socket_enums("Output", trait.node_socket_outputs)
            if len(trait.node_socket_inputs) > 0 or len(trait.node_socket_outputs) > 0:
                make_indexed_node(trait)
            # SomeX types
            if trait.pyid in traits_reached_by_prop:
                write(f"pub enum Some{trait.pyid}<'py> {{")
                for impl in sorted(trait.concrete_impl_pyids):
                    write(f"    {impl}({impl}<'py>),")
                write(f"}}")
                for trait_pyid in trait.trait_pyids:
                    other = reachable_types[trait_pyid]
                    assert isinstance(other, Trait)
                    write(f"impl<'py> Is{other.pyid}<'py> for Some{trait.pyid}<'py> {{}}")
                write(f"impl<'py> BpyStruct<'py> for Some{trait.pyid}<'py> {{")
                write(f"    const PYTHON_TYPE: &'static str = \"{trait.pyid}\";")
                write(f"    fn unchecked_from_bound(raw: Bound<'py, PyAny>) -> Self {{")
                # TODO unwraps
                write(f"        let typ: String = raw.get_type().name().unwrap().extract().unwrap();")
                for impl in sorted(trait.concrete_impl_pyids):
                    write(f"        if typ == {impl}::PYTHON_TYPE {{")
                    write(f"            return Self::{impl}({impl}::unchecked_from_bound(raw));")
                    write(f"        }}")
                write(f"        panic!();")
                write(f"    }}")
                write(f"    fn bound(&self) -> &Bound<'py, PyAny> {{")
                write(f"        match self {{")
                for impl in sorted(trait.concrete_impl_pyids):
                    write(f"            Self::{impl}(x) => x.bound(),")
                write(f"        }}")
                write(f"    }}")
                write(f"}}")
                # write(f"impl<'a, 'py> IntoPyObject<'py> for &'a Some{trait.pyid}<'py> {{")
                # write(f"    type Target = PyAny;")
                # write(f"    type Output = Borrowed<'a, 'py, Self::Target>;")
                # write(f"    type Error = PyErr;")
                # write(f"    fn into_pyobject(self, py: Python<'py>) -> Result<Self::Output, Self::Error> {{")
                # write(f"        match self {{")
                # for impl in sorted(trait.concrete_impl_pyids):
                #     write(f"            Self::{impl}(x) => x.into_pyobject(py),")
                # write(f"        }}")
                # write(f"    }}")
                # write(f"}}")
                write(f"impl<'py> IntoPyObject<'py> for Some{trait.pyid}<'py> {{")
                write(f"    type Target = PyAny;")
                write(f"    type Output = Bound<'py, Self::Target>;")
                write(f"    type Error = PyErr;")
                write(f"    fn into_pyobject(self, py: Python<'py>) -> Result<Self::Output, Self::Error> {{")
                write(f"        match self {{")
                for impl in sorted(trait.concrete_impl_pyids):
                    write(f"            Self::{impl}(x) => x.into_pyobject(py),")
                write(f"        }}")
                write(f"    }}")
                write(f"}}")
                write(f"impl<'py> FromPyObject<'_, 'py> for Some{trait.pyid}<'py> {{")
                write(f"    type Error = PyErr;")
                write(f"    fn extract(ob: Borrowed<'_, 'py, PyAny>) -> Result<Self, Self::Error> {{")
                write(f"        let ty = ob.get_type();")
                write(f"        match ty.name()?.extract::<String>()?.as_ref() {{")
                for item in sorted(trait.concrete_impl_pyids):
                    write(f"            \"{item}\" => Ok(Self::{item}(ob.extract()?)),")
                write(f"            _ => Err(PyValueError::new_err(\"invalid {trait.pyid}\")),")
                write(f"        }}")
                write(f"    }}")
                write(f"}}")

        elif isinstance(ty, Collection):
            collection = ty
            # write collection traits
            item_name = substitute_item_type_directed_pair(collection.item_type.pyid)
            if collection.collection_type is None:
                struct_name = f"BpyPropCollection<'py, {item_name}<'py>>"
            else:
                struct_name = f"{collection.collection_type.pyid}<'py>"
            write(f"impl<'py> IsBpyPropCollection<'py> for {struct_name} {{")
            write(f"    type Item = {item_name}<'py>;")
            write(f"}}")

    write()
    for pair in TYPE_DIRECTED_PAIRS:
        for item in pair.items:
            write(f"impl<'py> IntoItems<{pair.items_type}> for {item.struct_name}<'py> {{")
            write(f"    const INTO_ITEMS: {pair.items_type} = {pair.items_type}::{item.item_name};")
            write(f"}}")

# Write file
import bpy  # type: ignore
import os
cwd = bpy.path.abspath("//")
with open(os.path.join(cwd, "src/generated.rs"), "w") as f:
    generate(f)
