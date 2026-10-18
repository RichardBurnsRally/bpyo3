"""Collection of RNA information from a running Blender.

This is the only module in the package that imports bpy / _bpy / _rna_info.
"""
from __future__ import annotations
from dataclasses import dataclass
import inspect
from typing import Any, Dict, List, Optional, Set, Tuple, Union
from types import MethodType
from collections import OrderedDict

import bpy
import _bpy
try:
    import _rna_info
except ModuleNotFoundError:
    # renamed to _rna_info in blender 5.0
    import rna_info as _rna_info  # type: ignore

from gen import patches
from gen.ir import (
    Arg,
    Collection,
    Enum,
    EnumItem,
    EnumSet,
    Function,
    Prim,
    PrimBool,
    PrimFloat,
    PrimInt,
    Prop,
    ReturnType,
    SocketInfo,
    SomeType,
    String,
    Trait,
    TypeDirectedOverride,
    TypeDirectedPair,
    snake_case_to_camel_case,
)
from gen.patches import (
    DUMMY_ENUM_KEYS,
    EXPECTED_BLENDER_VERSION,
    NODE_TYPES,
    TYPE_DIRECTED_PAIRS,
)

def check_blender_version() -> None:
    if tuple(bpy.app.version) != EXPECTED_BLENDER_VERSION:
        raise RuntimeError(
            f"generate.py must run under Blender {EXPECTED_BLENDER_VERSION}, "
            f"got {tuple(bpy.app.version)}"
        )

@dataclass
class CollectedState:
    """All state built up during collection (and mutated by the patches)."""
    py_struct_by_identifier: Dict[str, _rna_info.InfoStructRNA]
    enum_by_ptr: Dict[int, Enum]
    subclasses_by_pyid: Dict[str, Set[str]]
    baseclass_by_pyid: Dict[str, str]
    class_by_pyid: Dict[str, Trait]
    traits_reached_by_prop: Set[str]
    collection_target_pyids: Set[str]
    reachable_types: Dict[str, SomeType]

def py_prim_type(prop: _rna_info.InfoPropertyRNA) -> Optional[Prim]:
    ty: Optional[Union[PrimBool, PrimFloat, PrimInt]] = None
    if prop.type == "boolean":
        ty = PrimBool()
    elif prop.type == "float":
        ty = PrimFloat()
    elif prop.type == "int":
        ty = PrimInt()
    if ty is None:
        return None
    # rna_info reports only the used dimensions, e.g. (3,) or (4, 4); the IR
    # wants a fixed 3 slots.
    dims = tuple(prop.array_dimensions)
    assert len(dims) <= 3, (prop.identifier, dims)
    array_dimensions = dims + (0,) * (3 - len(dims))
    unsigned = prop.type == "int" and getattr(prop, "subtype", "") == "UNSIGNED"
    return Prim(ty, array_dimensions, unsigned=unsigned)

def collect_enums(py_structs) -> Dict[int, Enum]:
    """Collect every enum reachable from RNA, keyed by RNA pointer.

    Globally registered enums come from rna_enum_items_static (named after
    their registry key); anonymous per-prop enums are named after the first
    struct+prop that uses them. Enum *identity* is by rs_name: pointer
    aliases of the same name are canonicalized to a single Enum object, and
    same-name/different-items collisions are an error.
    """
    #Enums
    enum_by_ptr: Dict[int, Enum] = dict()
    # Pull global enum data
    rna_enum_dict = _bpy.rna_enum_items_static()
    # these dummy enums are handled later, where we can get the pointer
    for key in DUMMY_ENUM_KEYS:
        del rna_enum_dict[key]
    for key, enum_items in rna_enum_dict.items():
        rs_name = snake_case_to_camel_case(key.removeprefix("rna_enum_"))
        # Headings have identifier == ""
        item_props = [p for p in enum_items if p.identifier != ""]
        first_prop = item_props[0]
        # there can be duplicate items
        items = list(OrderedDict.fromkeys([EnumItem(p.identifier, description=p.description) for p in item_props]))
        ptr = first_prop.as_pointer()
        enum_by_ptr[ptr] = Enum(rs_name, items)

    # Pull anonymous enum data
    extra_enums: Dict[int, List[Tuple[str, Any]]] = dict()
    for struct_key in py_structs:
        py_struct = py_structs[struct_key]
        for prop in py_struct.properties:
            if prop.type != "enum":
                continue
            assert prop.enum_pointer is not None, ("Null enum pointer!", py_struct.identifier, prop.identifier)
            if prop.enum_pointer in enum_by_ptr:
                continue
            if prop.enum_pointer in extra_enums:
                extra_enums[prop.enum_pointer].append((py_struct.identifier, prop))
            else:
                extra_enums[prop.enum_pointer] = [(py_struct.identifier, prop)]
        for func in py_struct.functions:
            for arg in func.args:
                if arg.type != "enum":
                    continue
                assert arg.enum_pointer is not None, ("Null enum pointer!", py_struct.identifier, func.identifier, arg.identifier)
                if arg.enum_pointer in enum_by_ptr:
                    continue
                struct_name = py_struct.identifier + snake_case_to_camel_case(func.identifier)
                if arg.enum_pointer in extra_enums:
                    extra_enums[arg.enum_pointer].append((struct_name, arg))
                else:
                    extra_enums[arg.enum_pointer] = [(struct_name, arg)]
            for return_value in func.return_values:
                if return_value.type != "enum":
                    continue
                assert return_value.enum_pointer is not None, ("Null enum pointer!", py_struct.identifier, return_value.identifier)
                if return_value.enum_pointer in enum_by_ptr:
                    continue
                if return_value.enum_pointer in extra_enums:
                    extra_enums[return_value.enum_pointer].append((py_struct.identifier, return_value))
                else:
                    extra_enums[return_value.enum_pointer] = [(py_struct.identifier, return_value)]

    for ptr in extra_enums:
        props = extra_enums[ptr]
        if len(props) > 1:
            if all([len(p.enum_items) == 0 for (_, p) in props]):
                enum_by_ptr[ptr] = Enum("DummyNullItems", [])
                continue
            if all([all(["DEFAULT" == i[0] for i in p.enum_items]) for (_, p) in props]):
                enum_by_ptr[ptr] = Enum("DummyDefaultItems", [EnumItem("DEFAULT")])
                continue
        # assert len(props) == 1, [(s, p.identifier) for (s, p) in props]
        (struct_name, prop) = props[0]
        rs_name = struct_name + snake_case_to_camel_case(prop.identifier)
        items = [EnumItem(n, description=d) for (n, _, d) in prop.enum_items if n != ""]
        items = list(OrderedDict.fromkeys(items))
        enum_by_ptr[ptr] = Enum(rs_name, items)

    # Enum identity is by name: canonicalize ptr aliases of the same enum to
    # one object, and refuse colliding names with different items.
    by_name: Dict[str, Enum] = {}
    for ptr, enum in enum_by_ptr.items():
        existing = by_name.get(enum.rs_name)
        if existing is None:
            by_name[enum.rs_name] = enum
        else:
            assert [i.pyid for i in existing.items] == [i.pyid for i in enum.items], (
                f"enum name collision with different items: {enum.rs_name}"
            )
            enum_by_ptr[ptr] = existing

    return enum_by_ptr

def compute_hierarchy(
    py_struct_by_identifier: Dict[str, _rna_info.InfoStructRNA],
) -> Tuple[Dict[str, Set[str]], Dict[str, str]]:
    """Walk every struct to the RNA root, returning (subclasses, baseclass)
    maps. These drive the trait model: a struct with subclasses becomes an
    IsX trait (methods as trait defaults) and its *leaf* subclasses become
    the concrete impls listed in SomeX enums."""
    # compute subclasses
    subclasses_by_pyid: Dict[str, Set[str]] = dict()
    baseclass_by_pyid = dict()
    for pyid in py_struct_by_identifier:
        subclasses_by_pyid[pyid] = set()
    def walk_to_root(pyid: str) -> None:
        py_struct = py_struct_by_identifier[pyid]
        if py_struct.base is None:
            return
        base_pyid = py_struct.base.identifier
        baseclass_by_pyid[pyid] = base_pyid
        subclasses_by_pyid[base_pyid].add(pyid)
        walk_to_root(base_pyid)
    for pyid in py_struct_by_identifier:
        walk_to_root(pyid)
    return subclasses_by_pyid, baseclass_by_pyid

def build_class_by_pyid(
    py_struct_by_identifier: Dict[str, _rna_info.InfoStructRNA],
    subclasses_by_pyid: Dict[str, Set[str]],
    baseclass_by_pyid: Dict[str, str],
) -> Dict[str, Trait]:
    # reify structs and trait heirarchies
    def walk_baseclasses(pyid: str) -> List[str]:
        baseclasses: List[str] = []
        while True:
            baseclass = baseclass_by_pyid.get(pyid)
            if baseclass is None:
                return baseclasses
            else:
                baseclasses.append(baseclass)
                pyid = baseclass

    def walk_trait_impls(pyid: str) -> List[str]:
        subclasses = subclasses_by_pyid[pyid]
        result = []
        for subclass in sorted(subclasses):
            if len(subclasses_by_pyid[subclass]) == 0:
                result.append(subclass)
            else:
                result.extend(walk_trait_impls(subclass))
        return result

    class_by_pyid: Dict[str, Trait] = dict()

    for pyid in subclasses_by_pyid:
        subclasses = subclasses_by_pyid[pyid]
        traits = walk_baseclasses(pyid)
        traits.append(pyid)
        supertrait = baseclass_by_pyid.get(pyid)
        concrete_impl_pyids = walk_trait_impls(pyid)
        class_by_pyid[pyid] = Trait(
            pyid=pyid,
            supertrait_pyid=supertrait,
            concrete_impl_pyids=concrete_impl_pyids,
            trait_pyids=traits,
            props=[], # Filled in later
            functions=[], # Filled in later
            description=py_struct_by_identifier[pyid].description or "",
        )

    return class_by_pyid

def determine_prop_type(state: CollectedState, prop: _rna_info.InfoPropertyRNA) -> SomeType:
    """Map an RNA property/arg/return to its IR type. Side effects: records
    multi-impl traits reached by props (they get SomeX enums) and collection
    item types (they get foreach targets)."""
    prim_type = py_prim_type(prop)
    if prim_type is not None:
        return prim_type
    assert prop.array_length == 0
    if prop.type == "enum":
        enum = state.enum_by_ptr[prop.enum_pointer]
        # Denotes enum set for some reason
        if prop.is_enum_flag:
            return EnumSet(enum)
        else:
            return enum
    elif prop.type == "string":
        return String()
    elif prop.type == "pointer":
        trait = state.class_by_pyid[prop.fixed_type.identifier]
        if len(trait.concrete_impl_pyids) > 1:
            state.traits_reached_by_prop.add(trait.pyid)
        return trait
    elif prop.type == "collection":
        collection_type = None
        if prop.collection_type is not None:
            collection_type = state.class_by_pyid[prop.collection_type.identifier]
        if prop.fixed_type is None:
            # hack for addon-defined CollectionProperties without fixed_type
            print(f"Warning: {prop.identifier} has no fixed_type")
            item_type = state.class_by_pyid["ID"]
        else:
            item_type_pyid = prop.fixed_type.identifier
            state.collection_target_pyids.add(item_type_pyid)
            item_type = state.class_by_pyid[item_type_pyid]
            if len(item_type.concrete_impl_pyids) > 1:
                state.traits_reached_by_prop.add(item_type.pyid)
        return Collection(
            collection_type=collection_type,
            item_type=item_type,
        )
    else:
        raise NotImplementedError(f"can't convert type {prop.type}")

# fill props
def fill_props(state: CollectedState, trait: Trait) -> None:
    py_struct = state.py_struct_by_identifier[trait.pyid]
    for prop in py_struct.properties:
        optional = not (prop.is_never_none or prop.default is not None or prop.is_readonly)
        optional = patches.nullability(trait.pyid, prop.identifier, optional)
        prop_type = determine_prop_type(state, prop)
        trait.props.append(Prop(
            pyid=prop.identifier,
            read_only=prop.is_readonly,
            nullable=optional,
            prop_type=prop_type,
            description=prop.description or "",
        ))

def make_func_type_directed_pair(
    func: Function,
    pair: TypeDirectedPair,
) -> Optional[TypeDirectedOverride]:
    """Detect functions of the shape `new(type: SomeEnum, ..) -> Trait` and
    rewrite them as type-directed generics: `new::<A: IsTrait>() -> A`, with
    the enum value supplied by A's IntoItems impl. See TYPE_DIRECTED_PAIRS."""
    for (i, arg) in enumerate(func.args):
        if isinstance(arg.typ, Enum):
            arg_index = i
            break
    else:
        return None
    for (i, return_type) in enumerate(func.return_types):
        if not return_type.is_never_none:
            continue
        if isinstance(return_type.typ, Trait):
            if return_type.typ.pyid == pair.trait_type:
                return_type_index = i
                break
    else:
        return None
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
    return None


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
def fill_functions(state: CollectedState, trait: Trait) -> None:
    py_struct = state.py_struct_by_identifier[trait.pyid]
    for func in py_struct.functions:
        if func.is_classmethod:
            continue
        args = []
        for arg in func.args:
            arg_type = determine_prop_type(state, arg)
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
            typ = determine_prop_type(state, return_value)
            return_types.append(ReturnType(
                is_never_none="or None" not in return_value.description,
                typ=typ,
            ))
        func = Function(
            pyid=func.identifier,
            args=args,
            return_types=return_types,
            type_directed_override=None,
            description=func.description or "",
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

# Pull node socket information

def collect_sockets(node_sockets) -> Dict[str, List[SocketInfo]]:
    sockets: Dict[str, List[SocketInfo]] = dict()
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
    for socket_type in sockets:
      vals = sockets[socket_type]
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
          sockets[socket_type][i] = socket_info
    return sockets

def collect_node_sockets(state: CollectedState) -> None:
    node_socket_standard = state.class_by_pyid["NodeSocketStandard"]
    node_socket_pyids = set(node_socket_standard.concrete_impl_pyids)

    for node_type in NODE_TYPES:
        super_node_name = f"{node_type}Node"
        super_node = state.class_by_pyid[super_node_name]
        node_tree_type = f"{node_type}NodeTree"
        # Make an approprite node tree
        node_tree = bpy.data.node_groups.new(node_tree_type, node_tree_type)
        # Collect concrete node classes
        concrete_nodes = []
        for node_type in super_node.concrete_impl_pyids:
            if "CustomGroup" in node_type:
                # TODO this is useless, addon custom-group nodes don't show up in BuildRNAInfo
                custom_group = state.class_by_pyid[node_type]
                concrete_nodes.extend(custom_group.concrete_impl_pyids)
            else:
                concrete_nodes.append(node_type)
        # RNA structs that aren't registered node types (e.g.
        # GeometryNodeApplySimulatedData) can't be created with nodes.new.
        unregistered = [
            n for n in concrete_nodes
            if not getattr(bpy.types, n).is_registered_node_type()
        ]
        for n in unregistered:
            print(f"skipping unregistered node type {n}")
            concrete_nodes.remove(n)
            super_node.concrete_impl_pyids.remove(n)
        # Handle each node type for that node tree
        for node_type in concrete_nodes:
            # Make the node
            node = node_tree.nodes.new(node_type)
            # Pull socket information about the node
            node_class = state.class_by_pyid[node_type]
            node_class.node_socket_inputs = collect_sockets(node.inputs)
            node_class.node_socket_outputs = collect_sockets(node.outputs)

# Prune anything that isn't reachable from our targets

def walk_some_type(state: CollectedState, some_type: SomeType) -> None:
    if isinstance(some_type, Enum):
        state.reachable_types[some_type.rs_name] = some_type
    elif isinstance(some_type, EnumSet):
        walk_some_type(state, some_type.enum)
    elif isinstance(some_type, Trait):
        pyid = some_type.pyid
        trait = state.class_by_pyid[pyid]
        walk_trait(state, trait)
    elif isinstance(some_type, Collection):
        col_type = some_type.collection_type
        if col_type is None:
            fake_id = "SomeTypeOfCollection" + some_type.item_type.pyid
        else:
            fake_id = "SomeTypeOfCollection" + col_type.pyid
        state.reachable_types[fake_id] = some_type
        if col_type is not None:
            walk_trait(state, col_type)
        item_type = some_type.item_type
        walk_trait(state, item_type)
    elif isinstance(some_type, String):
        return
    elif isinstance(some_type, Prim):
        return
    else:
        raise NotImplementedError("missing case", type(some_type))


def walk_prop(state: CollectedState, prop: Prop) -> None:
    walk_some_type(state, prop.prop_type)

def walk_function(state: CollectedState, func: Function) -> None:
    for arg in func.args:
        walk_some_type(state, arg.typ)
    for ty in func.return_types:
        walk_some_type(state, ty.typ)

def walk_trait(state: CollectedState, trait: Trait) -> None:
    """Reachability: mark a trait and everything its props/functions/
    supertraits/concrete impls mention, recursively. Generation prunes to
    what these walks reach from BlendData and Context."""
    if trait.pyid in state.reachable_types:
        return
    state.reachable_types[trait.pyid] = trait
    for prop in trait.props:
        walk_prop(state, prop)
    for func in trait.functions:
        walk_function(state, func)
    if trait.supertrait_pyid is not None:
        supertrait = state.class_by_pyid[trait.supertrait_pyid]
        walk_trait(state, supertrait)
    for impl_pyid in trait.concrete_impl_pyids:
        impl = state.class_by_pyid[impl_pyid]
        walk_trait(state, impl)
    for trait_pyid in trait.trait_pyids:
        trait = state.class_by_pyid[trait_pyid]
        walk_trait(state, trait)

def collect() -> CollectedState:
    check_blender_version()

    # Structs
    py_structs, py_funcs, py_ops, py_props = _rna_info.BuildRNAInfo()

    enum_by_ptr = collect_enums(py_structs)
    patches.fix_dummy_enums(enum_by_ptr)

    # all structs, by identifier
    py_struct_by_identifier = dict()
    for key in py_structs:
        py_struct = py_structs[key]
        # skip operators
        #if "_OT_" in py_struct.identifier:
        #    continue
        py_struct_by_identifier[py_struct.identifier] = py_struct

    subclasses_by_pyid, baseclass_by_pyid = compute_hierarchy(py_struct_by_identifier)
    class_by_pyid = build_class_by_pyid(
        py_struct_by_identifier, subclasses_by_pyid, baseclass_by_pyid,
    )

    state = CollectedState(
        py_struct_by_identifier=py_struct_by_identifier,
        enum_by_ptr=enum_by_ptr,
        subclasses_by_pyid=subclasses_by_pyid,
        baseclass_by_pyid=baseclass_by_pyid,
        class_by_pyid=class_by_pyid,
        traits_reached_by_prop=set(),
        collection_target_pyids=set(),
        reachable_types=dict(),
    )

    for trait in state.class_by_pyid.values():
        fill_props(state, trait)

    for trait in state.class_by_pyid.values():
        fill_functions(state, trait)

    patches.apply_manual_patches(state.class_by_pyid)

    collect_node_sockets(state)

    blend_data = state.class_by_pyid["BlendData"]
    walk_trait(state, blend_data)

    context = state.class_by_pyid["Context"]
    walk_trait(state, context)

    return state
