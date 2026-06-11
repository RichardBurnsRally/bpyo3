"""Pure IR dataclasses and helpers.

This module must not import bpy (or gen.emit / gen.collect / gen.patches).
"""
from __future__ import annotations
import dataclasses
from dataclasses import dataclass
import re
from typing import Dict, List, Optional, Set, Tuple, Union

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
    "macro",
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

# Utility functions

def snake_case_to_camel_case(s: str) -> str:
    if s[0].isdigit():
        s = "N" + s
    s = s.replace(" ", "_").replace(".", "_").replace("@", "_")
    return "".join(map(lambda x: x.title(), s.split("_")))

camel_pattern = re.compile(r"(?<!^)(?=[A-Z])")

def camel_case_to_snake_case(s: str) -> str:
    return camel_pattern.sub('_', s).lower()

def type_to_module(name: str) -> str:
    """Convert type name to module name (CamelCase -> snake_case)."""
    s1 = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', name)
    snake_case = re.sub('([a-z0-9])([A-Z])', r'\1_\2', s1).lower()
    # Sanitize for Rust keywords
    return sanitise_rs_arg(snake_case)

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

# types and processed globals

@dataclass
class EnumItem:
    pyid: str
    is_already_camel_case: bool = False
    # compare=False keeps deduplication keyed on the identifier alone
    description: str = dataclasses.field(default="", compare=False)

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
    description: str = ""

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
    description: str = ""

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
        if len(parts) == 1:
            return parts[0]
        return "(" + ", ".join(parts) + ")"

@dataclass
class SocketInfo:
    index: int
    full_name: str
    suffix: Optional[int]
    typ: str

    def rs_name(self) -> str:
        """Return Rust-compatible name for the socket."""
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
    description: str = ""
    node_socket_inputs: Dict[str, List[SocketInfo]] = dataclasses.field(default_factory=dict)
    node_socket_outputs: Dict[str, List[SocketInfo]] = dataclasses.field(default_factory=dict)

    def arg_type(self) -> str:
        if len(self.concrete_impl_pyids) > 1:
            # return "Some" + self.pyid
            return f"&impl Is{self.pyid}<'py>"
        else:
            # TODO?
            return f"&{self.pyid}<'py>"

    def result_type(self) -> str:
        if len(self.concrete_impl_pyids) > 1:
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
    # UNSIGNED-subtype ints; affects the foreach buffer format ('I' vs 'i'),
    # storage stays i32 either way
    unsigned: bool = False

    def rs_name(self) -> str:
        if isinstance(self.ty, PrimBool):
            return "bool"
        elif isinstance(self.ty, PrimFloat):
            return "f32"
        elif isinstance(self.ty, PrimInt):
            return "i32"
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

@dataclass
class SomeProp:
    struct_pyid: str
    prop_pyid: str

    def __hash__(self) -> int:
        return (self.struct_pyid, self.prop_pyid).__hash__()
