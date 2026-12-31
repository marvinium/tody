"""Core primitives (`%int_add`, `%record:...`) and runtime bindings (`tody_list:map`) for interp.py.

Each primitive checks its argument types as SPEC states them; anything else is Stuck.
"""

import math
import os
import unicodedata

import persistent

from values import (
    UNIT, Const, Cons, Function, Native, ProgramExit, Record, Stuck, Tuple, Unsupported, Variant,
    compare, equal, from_pylist, is_bool, is_float, is_int, is_list, is_str, kind, show, show_float, some,
    to_pylist,
)


def need(pred, v, what, prim):
    if not pred(v):
        raise Stuck(f"{prim} expects {what}, got {kind(v)}")
    return v


def cons(h, t):
    need(is_list, t, "a list tail", "cons")
    return Cons(h, t)


def trunc_div(a, b):
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def trunc_mod(a, b):
    return a - b * trunc_div(a, b)


def fl_div(a, b):
    if b == 0.0:
        if a == 0.0 or math.isnan(a):
            return math.nan
        neg = (a < 0) != (math.copysign(1.0, b) < 0)
        return -math.inf if neg else math.inf
    return a / b


def ints(prim, *vs):
    for v in vs:
        need(is_int, v, "Int", prim)


def floats(prim, *vs):
    for v in vs:
        need(is_float, v, "Float", prim)


def strs(prim, *vs):
    for v in vs:
        need(is_str, v, "String", prim)


def bools(prim, *vs):
    for v in vs:
        need(is_bool, v, "Bool", prim)


def variants(prim, *vs):
    for v in vs:
        need(lambda x: isinstance(x, Variant) and not x.args, v, "a fieldless variant", prim)


def same_num(prim, a, b):
    if is_int(a) and is_int(b) or is_float(a) and is_float(b):
        return
    raise Stuck(f"{prim} expects two Ints or two Floats, got {kind(a)} and {kind(b)}")


def same_ord(prim, a, b):
    if is_int(a) and is_int(b) or is_float(a) and is_float(b) or is_str(a) and is_str(b):
        return
    raise Stuck(f"{prim} expects two Ints, Floats or Strings, got {kind(a)} and {kind(b)}")


def ordered(op):
    def f(a, b):
        c = compare(a, b)
        if c is None:
            return False
        return {"lt": c < 0, "le": c <= 0, "gt": c > 0, "ge": c >= 0}[op]
    return f


class Prims:
    def __init__(self, interp):
        self.interp = interp
        self.cache = {}

    def panic(self, loc, msg):
        prefix = f"panic at {loc}: " if loc else "panic: "
        self.write(self.interp.err, prefix + msg + "\n")
        raise ProgramExit(1)

    def call(self, name, a, loc):
        if name.startswith("%record:"):
            names = name[len("%record:"):].split(".")
            if len(names) != len(a):
                raise Stuck(f"{name} given {len(a)} values")
            return Record(dict(zip(names, a)))
        if name.startswith("%record_set:"):
            all_names, updated = name[len("%record_set:"):].split("|")
            rec = a[0]
            if type(rec) is not Record or sorted(rec.fields) != sorted(all_names.split(".")):
                raise Stuck(f"{name} on {kind(rec)}")
            fields = dict(rec.fields)
            for n, v in zip(updated.split("."), a[1:]):
                fields[n] = v
            return Record(fields)
        if name.startswith("%record_with:"):
            names = name[len("%record_with:"):].split(".")
            rec = a[0]
            if type(rec) is not Record or any(n not in rec.fields for n in names):
                raise Stuck(f"{name} on {kind(rec)}")
            fields = dict(rec.fields)
            for n, v in zip(names, a[1:]):
                fields[n] = v
            return Record(fields)
        if name in ("%int_add", "%int_sub", "%int_mul", "%int_div", "%int_mod"):
            ints(name, *a)
            return self.arith(name.split("_")[1], a[0], a[1], loc)
        if name in ("%fl_add", "%fl_sub", "%fl_mul", "%fl_div"):
            floats(name, *a)
            return self.arith(name.split("_")[1], a[0], a[1], loc)
        if name in ("%fl_mod",):
            raise Stuck("% on Float (SPEC 1.4 defines % on Int only)")
        if name in ("%add", "%sub", "%mul", "%div", "%mod"):
            same_num(name, a[0], a[1])
            if name == "%mod" and is_float(a[0]):
                raise Stuck("% on Float (SPEC 1.4 defines % on Int only)")
            return self.arith(name[1:], a[0], a[1], loc)
        if name == "%add_any":
            same_ord(name, a[0], a[1])
            return a[0] + a[1]
        if name == "%concat":
            strs(name, *a)
            return a[0] + a[1]
        if name in ("%int_neg", "%fl_neg", "%neg"):
            if name == "%int_neg":
                ints(name, a[0])
            elif name == "%fl_neg":
                floats(name, a[0])
            elif not (is_int(a[0]) or is_float(a[0])):
                raise Stuck(f"{name} on {kind(a[0])}")
            return -a[0]
        if name == "%not":
            bools(name, a[0])
            return not a[0]
        for prefix, check in (("%int_", ints), ("%fl_", floats), ("%str_", strs), ("%bool_", bools), ("%enum_", variants)):
            if name.startswith(prefix):
                op = name[len(prefix):]
                if op == "show":
                    check(name, a[0])
                    return show(a[0])
                check(name, *a)
                return self.relation(name, op, a[0], a[1])
        if name in ("%eq", "%ne", "%lt", "%le", "%gt", "%ge"):
            return self.relation(name, name[1:], a[0], a[1])
        if name == "%show":
            return show(a[0])
        if name == "%show_d":
            return show(a[1])
        if name == "%show_d_fn":
            return Native("show", 1, lambda v: show(v))
        if name in ("%register_descs", "%set_err_desc"):
            return UNIT
        if name in ("%some", "%plain_some"):
            return some(a[0])
        if name == "%concat_all":
            parts = to_pylist(a[0])
            strs(name, *parts)
            return "".join(parts)
        if name == "%panic":
            strs(name, a[0])
            self.panic(loc, a[0])
        if name == "%unreachable":
            raise Stuck("reached %unreachable: a case that passed the exhaustiveness check matched no arm")
        if name == "%const":
            thunk = a[0]
            if not isinstance(thunk, Function):
                raise Stuck("%const of a non-function")
            c = Const(thunk)
            return Native("const", 0, lambda: self.interp.force_const(c))
        raise Stuck(f"unknown primitive {name}")

    def arith(self, op, x, y, loc):
        if op == "add":
            return x + y
        if op == "sub":
            return x - y
        if op == "mul":
            return x * y
        if is_float(x):
            if op == "div":
                return fl_div(x, y)
            raise Stuck("% on Float")
        if y == 0:
            self.panic(loc, "division by zero")
        if op == "div":
            return trunc_div(x, y)
        return trunc_mod(x, y)

    def relation(self, name, op, x, y):
        if op == "eq":
            return equal(x, y)
        if op == "ne":
            return not equal(x, y)
        if op in ("lt", "le", "gt", "ge"):
            same_ord(name, x, y)
            return ordered(op)(x, y)
        raise Stuck(f"unknown primitive {name}")

    def binding(self, name):
        if name.startswith("%desc:"):
            return name
        if name in self.cache:
            return self.cache[name]
        spec = BINDINGS.get(name)
        if spec is None:
            fn = Native(name, -1, lambda *a: self.unsupported(name))
        else:
            arity, impl = spec
            fn = Native(name, arity, lambda *a: impl(self, *a))
        self.cache[name] = fn
        return fn

    def unsupported(self, name):
        raise Unsupported(f"runtime binding {name}")

    def apply(self, f, args):
        return self.interp.apply(f, args)

    def write(self, stream, text):
        if stream is self.interp.err:
            self.interp.out.flush()
        stream.write(text)
        if stream is self.interp.err:
            stream.flush()


def b_println(p, v):
    p.write(p.interp.out, show(v) + "\n")
    return UNIT


def b_print(p, v):
    p.write(p.interp.out, show(v))
    return UNIT


def b_eprintln(p, v):
    p.write(p.interp.err, show(v) + "\n")
    return UNIT


def b_eprint(p, v):
    p.write(p.interp.err, show(v))
    return UNIT


def b_list_map(p, xs, f):
    return from_pylist([p.apply(f, [x]) for x in to_pylist(xs)])


def b_sort_by(p, xs, lt):
    items = to_pylist(xs)

    def less_than(a, b):
        r = p.apply(lt, [a, b])
        need(is_bool, r, "a Bool from the comparison", "list.sort_by")
        return r

    def merge_sort(seq):
        if len(seq) <= 1:
            return seq
        mid = len(seq) // 2
        left, right = merge_sort(seq[:mid]), merge_sort(seq[mid:])
        out = []
        i = j = 0
        while i < len(left) and j < len(right):
            if less_than(right[j], left[i]):
                out.append(right[j])
                j += 1
            else:
                out.append(left[i])
                i += 1
        out.extend(left[i:])
        out.extend(right[j:])
        return out

    return from_pylist(merge_sort(items))


def b_unique(p, xs):
    out = []
    for x in to_pylist(xs):
        if not any(equal(x, y) for y in out):
            out.append(x)
    return from_pylist(out)


def b_str_length(p, s):
    strs("string.length", s)
    return len(s)


def str_index(s, i, prim):
    strs(prim, s)
    ints(prim, i)
    if not 0 <= i < len(s):
        raise Stuck(f"{prim} index {i} out of range for a String of length {len(s)}")


def b_char_at(p, s, i):
    str_index(s, i, "tody_string:char_at")
    return s[i]


def b_codepoint_at(p, s, i):
    str_index(s, i, "tody_string:codepoint_at")
    return ord(s[i])


def b_substring(p, s, a, b):
    strs("tody_string:substring", s)
    ints("tody_string:substring", a, b)
    if not 0 <= a <= b <= len(s):
        raise Stuck(f"tody_string:substring bounds {a}..{b} for length {len(s)}")
    return s[a:b]


def b_search(p, s, sub, start):
    strs("tody_string:search", s, sub)
    ints("tody_string:search", start)
    return s.find(sub, start)


def b_concat_all(p, parts):
    items = to_pylist(parts)
    strs("tody_string:concat_all", *items)
    return "".join(items)


def b_digits_to_int(p, s):
    strs("tody_string:digits_to_int", s)
    return int(s, 10)


def b_str_to_float(p, s):
    strs("tody_string:to_float", s)
    return float(s)


def first_char(s, pred):
    return len(s) > 0 and pred(s[0])


def b_is_alpha(p, s):
    strs("string.is_alpha", s)
    return first_char(s, lambda c: unicodedata.category(c).startswith("L"))


def b_is_digit(p, s):
    strs("string.is_digit", s)
    return first_char(s, lambda c: unicodedata.category(c) == "Nd")


def b_is_space(p, s):
    strs("string.is_space", s)
    return first_char(s, lambda c: c.isspace())


def b_string_less(p, a, b):
    strs("string<?", a, b)
    return a < b


DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"


def b_number_to_string(p, n, base):
    ints("number->string", n, base)
    if n == 0:
        return "0"
    neg, n = n < 0, abs(n)
    out = []
    while n:
        n, d = divmod(n, base)
        out.append(DIGITS[d])
    return ("-" if neg else "") + "".join(reversed(out))


def b_parse_int_base(p, s, base):
    strs("parse_int_base", s)
    ints("parse_int_base", base)
    body = s[1:] if s[:1] in ("+", "-") else s
    if not body or any(DIGITS.find(c.lower()) < 0 or DIGITS.find(c.lower()) >= base for c in body):
        return Tuple([False, 0])
    return Tuple([True, int(s, base)])


def b_format_float(p, x, digits):
    floats("format_float", x)
    ints("format_float", digits)
    if math.isnan(x) or math.isinf(x):
        return show_float(x)
    return f"{x:.{digits}f}"


def b_from_codepoint(p, cp):
    ints("from_codepoint", cp)
    return chr(cp)


def b_str_show(p, v):
    return show(v)


def b_upcase(p, s):
    strs("string.to_upper", s)
    return s.upper()


def b_downcase(p, s):
    strs("string.to_lower", s)
    return s.lower()


def finite(x, prim, p):
    if math.isnan(x) or math.isinf(x):
        raise Unsupported(f"{prim} of a non-finite Float panics with a message SPEC does not give")


def b_floor(p, x):
    floats("math.floor", x)
    finite(x, "math.floor", p)
    return math.floor(x)


def b_ceil(p, x):
    floats("math.ceil", x)
    finite(x, "math.ceil", p)
    return math.ceil(x)


def b_round(p, x):
    floats("math.round", x)
    finite(x, "math.round", p)
    r = math.floor(abs(x) + 0.5)
    return -r if x < 0 else r


def b_to_int(p, x):
    floats("math.to_int", x)
    finite(x, "math.to_int", p)
    return int(x)


def b_to_float(p, n):
    ints("math.to_float", n)
    try:
        return float(n)
    except OverflowError:
        return math.inf if n > 0 else -math.inf


def b_sqrt(p, x):
    floats("math.sqrt", x)
    return math.sqrt(x) if x >= 0 else math.nan


def b_pow(p, a, b):
    floats("math.pow", a, b)
    try:
        return math.pow(a, b)
    except (OverflowError, ValueError):
        raise Unsupported("math.pow outside the finite range")


def b_fmod(p, a, b):
    floats("math.fmod", a, b)
    if b == 0.0 or math.isinf(a) or math.isnan(a) or math.isnan(b):
        return math.nan
    return math.fmod(a, b)


def bitop(f, prim):
    def impl(p, a, b):
        ints(prim, a, b)
        return f(a, b)
    return impl


def b_shift_left(p, n, bits):
    ints("math.shift_left", n, bits)
    return n << bits if bits >= 0 else n >> -bits


def b_shift_right(p, n, bits):
    ints("math.shift_right", n, bits)
    return n >> bits if bits >= 0 else n << -bits


def b_expt(p, a, b):
    ints("expt", a, b)
    if b < 0:
        raise Unsupported("expt with a negative exponent")
    return a ** b


def b_isqrt(p, n):
    ints("isqrt", n)
    return math.isqrt(n)


def b_gcd(p, a, b):
    ints("gcd", a, b)
    return math.gcd(a, b)


def b_args(p):
    return from_pylist(list(p.interp.args))


def b_exit(p, code):
    ints("process.exit", code)
    raise ProgramExit(code % 256)


def b_sleep_ms(p, ms):
    ints("time.sleep_ms", ms)
    return UNIT


def b_env(p, name):
    strs("process.env", name)
    v = os.environ.get(name)
    return Tuple([v is not None, v if v is not None else ""])


BINDINGS = {
    **persistent.BINDINGS,
    "tody_list:cons": (2, lambda p, h, t: cons(h, t)),
    "tody_list:map": (2, b_list_map),
    "tody_list:sort_by": (2, b_sort_by),
    "tody_list:unique": (1, b_unique),
    "tody_io:println": (1, b_println),
    "tody_io:print": (1, b_print),
    "tody_io:eprintln": (1, b_eprintln),
    "tody_io:eprint": (1, b_eprint),
    "tody_string:length": (1, b_str_length),
    "tody_string:char_at": (2, b_char_at),
    "tody_string:codepoint_at": (2, b_codepoint_at),
    "tody_string:substring": (3, b_substring),
    "tody_string:search": (3, b_search),
    "tody_string:concat_all": (1, b_concat_all),
    "tody_string:digits_to_int": (1, b_digits_to_int),
    "tody_string:to_float": (1, b_str_to_float),
    "tody_string:is_alpha": (1, b_is_alpha),
    "tody_string:is_digit": (1, b_is_digit),
    "tody_string:is_space": (1, b_is_space),
    "tody_string:parse_int_base": (2, b_parse_int_base),
    "tody_string:format_float": (2, b_format_float),
    "tody_string:from_codepoint": (1, b_from_codepoint),
    "tody_string:show": (1, b_str_show),
    "string<?": (2, b_string_less),
    "number->string": (2, b_number_to_string),
    "string-upcase": (1, b_upcase),
    "string-downcase": (1, b_downcase),
    "tody_math:floor": (1, b_floor),
    "tody_math:ceil": (1, b_ceil),
    "tody_math:round": (1, b_round),
    "tody_math:to_int": (1, b_to_int),
    "tody_math:to_float": (1, b_to_float),
    "tody_math:sqrt": (1, b_sqrt),
    "tody_math:pow": (2, b_pow),
    "tody_math:fmod": (2, b_fmod),
    "tody_math:bit_and": (2, bitop(lambda a, b: a & b, "math.bit_and")),
    "tody_math:bit_or": (2, bitop(lambda a, b: a | b, "math.bit_or")),
    "tody_math:bit_xor": (2, bitop(lambda a, b: a ^ b, "math.bit_xor")),
    "tody_math:shift_left": (2, b_shift_left),
    "tody_math:shift_right": (2, b_shift_right),
    "expt": (2, b_expt),
    "isqrt": (1, b_isqrt),
    "gcd": (2, b_gcd),
    "tody_process:args": (0, b_args),
    "tody_process:exit": (1, b_exit),
    "tody_process:env": (1, b_env),
    "tody_time:sleep_ms": (1, b_sleep_ms),
}
