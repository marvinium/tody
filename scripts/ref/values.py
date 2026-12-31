"""Tody runtime values and the operations SPEC defines on them (show, ==, ordering).

Written from SPEC.md, not from the Chez runtime, so that the two can be compared.
"""

import decimal
import math


class Stuck(Exception):
    """The program reached a state the type system promises cannot happen."""


class Unsupported(Exception):
    """The program uses something the reference interpreter does not model."""


class ProgramExit(Exception):
    def __init__(self, code):
        self.code = code


class Const:
    __slots__ = ("thunk", "done", "value", "busy")

    def __init__(self, thunk):
        self.thunk = thunk
        self.done = False
        self.value = None
        self.busy = False


class UnitType:
    __slots__ = ()

    def __repr__(self):
        return "()"


UNIT = UnitType()


class Nil:
    __slots__ = ()


NIL = Nil()


class Cons:
    __slots__ = ("head", "tail")

    def __init__(self, head, tail):
        self.head = head
        self.tail = tail


class Tuple:
    __slots__ = ("items",)

    def __init__(self, items):
        self.items = tuple(items)


class Record:
    __slots__ = ("fields",)

    def __init__(self, fields):
        self.fields = fields


class Variant:
    __slots__ = ("module", "type", "name", "args")

    def __init__(self, module, type_name, name, args):
        self.module = module
        self.type = type_name
        self.name = name
        self.args = tuple(args)


class StencilVector:
    __slots__ = ("mask", "items")

    def __init__(self, mask, items):
        self.mask = mask
        self.items = tuple(items)


class PArray:
    __slots__ = ("items",)

    def __init__(self, items):
        self.items = tuple(items)


class Function:
    __slots__ = ()


class Closure(Function):
    __slots__ = ("params", "body", "env", "module")

    def __init__(self, params, body, env, module):
        self.params = params
        self.body = body
        self.env = env
        self.module = module

    @property
    def arity(self):
        return len(self.params)


class Native(Function):
    __slots__ = ("name", "arity", "fn")

    def __init__(self, name, arity, fn):
        self.name = name
        self.arity = arity
        self.fn = fn


def some(v):
    return Variant("%prelude", "Option", "Some", [v])


NONE = Variant("%prelude", "Option", "None", [])


def is_int(v):
    return type(v) is int


def is_float(v):
    return type(v) is float


def is_str(v):
    return type(v) is str


def is_bool(v):
    return type(v) is bool


def is_list(v):
    return v is NIL or type(v) is Cons


def to_pylist(v):
    out = []
    while type(v) is Cons:
        out.append(v.head)
        v = v.tail
    if v is not NIL:
        raise Stuck(f"expected a list, got {kind(v)}")
    return out


def from_pylist(items, tail=NIL):
    out = tail
    for x in reversed(items):
        out = Cons(x, out)
    return out


def is_std(v, module, type_name):
    return type(v) is Variant and v.module == module and v.type == type_name


def dict_pairs(d):
    out = []
    stack = [d.args[0]]
    while stack:
        node = stack.pop()
        if node.name == "Collision":
            out.extend((kv.items[0], kv.items[1]) for kv in to_pylist(node.args[1]))
        else:
            kvs, children = node.args
            out.extend((kv.items[0], kv.items[1]) for kv in kvs.items)
            stack.extend(children.items)
    return out


def dict_equal(a, b):
    pa, pb = dict_pairs(a), dict_pairs(b)
    if len(pa) != len(pb):
        return False
    for k, v in pa:
        match = [w for kb, w in pb if equal(k, kb)]
        if not match or not equal(v, match[0]):
            return False
    return True


def kind(v):
    if is_bool(v):
        return "Bool"
    if is_int(v):
        return "Int"
    if is_float(v):
        return "Float"
    if is_str(v):
        return "String"
    if v is UNIT:
        return "Unit"
    if is_list(v):
        return "List"
    if type(v) is Tuple:
        return f"Tuple/{len(v.items)}"
    if type(v) is Record:
        return "Record{" + ",".join(sorted(v.fields)) + "}"
    if type(v) is Variant:
        return f"{v.type}.{v.name}"
    if isinstance(v, Function):
        return f"fn/{v.arity}"
    return type(v).__name__


def show_float(x):
    if math.isnan(x):
        return "nan"
    if math.isinf(x):
        return "inf" if x > 0 else "-inf"
    if x == 0.0:
        return "-0.0" if math.copysign(1.0, x) < 0 else "0.0"
    sign, digits, exp = decimal.Decimal(repr(x)).normalize().as_tuple()
    ds = "".join(map(str, digits))
    point = len(ds) + exp
    neg = "-" if sign else ""
    if 1e-3 <= abs(x) < 1e10:
        if point <= 0:
            return neg + "0." + "0" * -point + ds
        if point >= len(ds):
            return neg + ds + "0" * (point - len(ds)) + ".0"
        return neg + ds[:point] + "." + ds[point:]
    mant = ds[0] + "." + (ds[1:] or "0")
    return f"{neg}{mant}e{point - 1}"


def quote(s):
    out = ['"']
    for c in s:
        if c == '"':
            out.append('\\"')
        elif c == "\\":
            out.append("\\\\")
        elif c == "\n":
            out.append("\\n")
        elif c == "\t":
            out.append("\\t")
        elif c == "\r":
            out.append("\\r")
        else:
            out.append(c)
    out.append('"')
    return "".join(out)


def show(v):
    if is_str(v):
        return v
    return show_nested(v)


def show_nested(v):
    if is_str(v):
        return quote(v)
    if is_bool(v):
        return "true" if v else "false"
    if is_int(v):
        return str(v)
    if is_float(v):
        return show_float(v)
    if v is UNIT:
        return "()"
    if is_list(v):
        return "[" + ", ".join(show_nested(x) for x in to_pylist(v)) + "]"
    if type(v) is Tuple:
        return "(" + ", ".join(show_nested(x) for x in v.items) + ")"
    if type(v) is Record:
        return "{" + ", ".join(f"{k}: {show_nested(v.fields[k])}" for k in sorted(v.fields)) + "}"
    if is_std(v, "dict", "Dict"):
        shown = sorted((show_nested(k), show_nested(x)) for k, x in dict_pairs(v))
        return "dict.from_list([" + ", ".join(f"({k}, {x})" for k, x in shown) + "])"
    if is_std(v, "set", "Set"):
        shown = sorted(show_nested(k) for k, _ in dict_pairs(v.args[0]))
        return "set.from_list([" + ", ".join(shown) + "])"
    if is_std(v, "array", "Array"):
        return "array.from_list([" + ", ".join(show_nested(x) for x in v.args[0].items) + "])"
    if type(v) is Variant:
        if not v.args:
            return v.name
        return v.name + "(" + ", ".join(show_nested(x) for x in v.args) + ")"
    if isinstance(v, Function):
        return f"<fn/{v.arity}>"
    raise Unsupported(f"show of {kind(v)}")


def equal(a, b):
    stack = [(a, b)]
    while stack:
        x, y = stack.pop()
        if is_bool(x) or is_bool(y):
            if not (is_bool(x) and is_bool(y)):
                raise Stuck(f"== between {kind(x)} and {kind(y)}")
            if x != y:
                return False
        elif is_int(x) or is_int(y):
            if not (is_int(x) and is_int(y)):
                raise Stuck(f"== between {kind(x)} and {kind(y)}")
            if x != y:
                return False
        elif is_float(x) or is_float(y):
            if not (is_float(x) and is_float(y)):
                raise Stuck(f"== between {kind(x)} and {kind(y)}")
            if not (x == y):
                return False
        elif is_str(x) or is_str(y):
            if not (is_str(x) and is_str(y)):
                raise Stuck(f"== between {kind(x)} and {kind(y)}")
            if x != y:
                return False
        elif x is UNIT or y is UNIT:
            if not (x is UNIT and y is UNIT):
                raise Stuck(f"== between {kind(x)} and {kind(y)}")
        elif is_list(x) or is_list(y):
            if not (is_list(x) and is_list(y)):
                raise Stuck(f"== between {kind(x)} and {kind(y)}")
            if x is NIL or y is NIL:
                if x is not y:
                    return False
            else:
                stack.append((x.tail, y.tail))
                stack.append((x.head, y.head))
        elif type(x) is Tuple or type(y) is Tuple:
            if not (type(x) is Tuple and type(y) is Tuple and len(x.items) == len(y.items)):
                raise Stuck(f"== between {kind(x)} and {kind(y)}")
            stack.extend(reversed(list(zip(x.items, y.items))))
        elif type(x) is Record or type(y) is Record:
            if not (type(x) is Record and type(y) is Record and x.fields.keys() == y.fields.keys()):
                raise Stuck(f"== between {kind(x)} and {kind(y)}")
            stack.extend((x.fields[k], y.fields[k]) for k in sorted(x.fields, reverse=True))
        elif is_std(x, "dict", "Dict") and is_std(y, "dict", "Dict"):
            if not dict_equal(x, y):
                return False
        elif type(x) is PArray or type(y) is PArray:
            if not (type(x) is PArray and type(y) is PArray):
                raise Stuck(f"== between {kind(x)} and {kind(y)}")
            if len(x.items) != len(y.items):
                return False
            stack.extend(reversed(list(zip(x.items, y.items))))
        elif type(x) is Variant or type(y) is Variant:
            if not (type(x) is Variant and type(y) is Variant and (x.module, x.type) == (y.module, y.type)):
                raise Stuck(f"== between {kind(x)} and {kind(y)}")
            if x.name != y.name:
                return False
            stack.extend(reversed(list(zip(x.args, y.args))))
        elif isinstance(x, Function) or isinstance(y, Function):
            raise Stuck("== on functions")
        else:
            raise Unsupported(f"== on {kind(x)}")
    return True


def compare(a, b):
    if is_int(a) and is_int(b) or is_float(a) and is_float(b) or is_str(a) and is_str(b):
        return (a > b) - (a < b) if not (is_float(a) and (math.isnan(a) or math.isnan(b))) else None
    raise Stuck(f"ordering between {kind(a)} and {kind(b)}")
