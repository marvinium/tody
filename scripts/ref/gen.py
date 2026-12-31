"""Random well-typed Tody programs that carry their own expected output.

    python3 -I scripts/ref/gen.py --seed N --out DIR [--count K]

Each program is built as a typed tree here, evaluated here by the rules of SPEC.md, and printed
as Tody source. Nothing goes through the Tody compiler, so the expected output is independent of
its front end (inference, method resolution, pattern compilation, interpolation). Every program is
printed in several equivalent forms (with and without annotations, method calls or prefixed
calls); all of them must print the expected output. Writes DIR/<name>.<form>.tody files with
`// OUTPUT:` markers, ready for scripts/ref/difftest.py.
"""

import argparse
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from values import (  # noqa: E402
    NIL, NONE, Function, Record, Tuple, Variant, equal, from_pylist, show, show_float, some,
    to_pylist,
)

INT, BOOL, STR, FLOAT = ("Int",), ("Bool",), ("String",), ("Float",)


def List(t):
    return ("List", t)


def Opt(t):
    return ("Option", t)


def Tup(*ts):
    return ("Tuple",) + tuple(ts)


def Rec(fields):
    return ("Rec", tuple(sorted(fields)))


def Adt(name):
    return ("Adt", name)


def Fn(params, ret):
    return ("Fn", tuple(params), ret)


def ann(t):
    k = t[0]
    if k in ("Int", "Bool", "String", "Float", "Unit"):
        return "()" if k == "Unit" else k
    if k == "List":
        return f"[{ann(t[1])}]"
    if k == "Option":
        return f"Option({ann(t[1])})"
    if k == "Tuple":
        return "(" + ", ".join(ann(x) for x in t[1:]) + ")"
    if k == "Rec":
        return "{ " + ", ".join(f"{n}: {ann(ft)}" for n, ft in t[1]) + " }"
    if k == "Adt":
        return t[1]
    if k == "Fn":
        return "fn(" + ", ".join(ann(x) for x in t[1]) + ") -> " + ann(t[2])
    raise ValueError(t)


def has_tuple(t):
    k = t[0]
    if k == "Tuple":
        return True
    if k in ("List", "Option"):
        return has_tuple(t[1])
    if k == "Rec":
        return any(has_tuple(ft) for _, ft in t[1])
    if k == "Fn":
        return any(has_tuple(x) for x in t[1]) or has_tuple(t[2])
    return False


def shape_ann(t):
    if not has_tuple(t):
        return None
    k = t[0]
    sub = lambda x: shape_ann(x) or "_"  # noqa: E731
    if k == "Tuple":
        return "(" + ", ".join(sub(x) for x in t[1:]) + ")"
    if k == "List":
        return f"[{sub(t[1])}]"
    if k == "Option":
        return f"Option({sub(t[1])})"
    if k == "Rec":
        return "{ " + ", ".join(f"{n}: {sub(ft)}" for n, ft in t[1]) + " }"
    return "fn(" + ", ".join(sub(x) for x in t[1]) + ") -> " + sub(t[2])


class TryReturn(Exception):
    def __init__(self, value):
        self.value = value


class GFun(Function):
    __slots__ = ("arity", "call")

    def __init__(self, arity, call):
        self.arity = arity
        self.call = call


class Printer:
    def __init__(self, annotate, methods):
        self.annotate = annotate
        self.methods = methods


def pad(ind):
    return "    " * ind


PREC = {"or": 1, "and": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4, ">=": 4,
        "+": 5, "-": 5, "*": 6, "/": 6, "%": 6}


class E:
    prec = 10

    def atom(self, p, ind):
        s = self.pr(p, ind)
        return s if self.prec >= 10 else f"({s})"


class Lit(E):
    def __init__(self, ty, value, text):
        self.ty, self.value, self.text = ty, value, text

    def ev(self, env, rt):
        return self.value

    def pr(self, p, ind):
        return self.text

    @property
    def prec(self):
        return 9 if self.text.startswith("-") else 10


class Var(E):
    def __init__(self, name, ty):
        self.name, self.ty = name, ty

    def ev(self, env, rt):
        return env[self.name]

    def pr(self, p, ind):
        return self.name


class Let(E):
    def __init__(self, name, value, body, ty_ann=None, destructure=None):
        self.name, self.value, self.body = name, value, body
        self.ty = body.ty
        self.ty_ann = ty_ann
        self.destructure = destructure

    def ev(self, env, rt):
        v = self.value.ev(env, rt)
        env2 = dict(env)
        if self.destructure:
            for n, x in zip(self.destructure, v.items):
                env2[n] = x
        else:
            env2[self.name] = v
        return self.body.ev(env2, rt)

    def pr(self, p, ind):
        lines = []
        e = self
        while isinstance(e, Let):
            if e.destructure:
                head = "let (" + ", ".join(e.destructure) + ")"
            elif p.annotate and e.ty_ann:
                head = f"let {e.name}: {ann(e.ty_ann)}"
            else:
                head = f"let {e.name}"
            lines.append(pad(ind + 1) + head + " = " + e.value.pr(p, ind + 1))
            e = e.body
        lines.append(pad(ind + 1) + e.pr(p, ind + 1))
        return "{\n" + "\n".join(lines) + "\n" + pad(ind) + "}"


class If(E):
    def __init__(self, c, a, b):
        self.c, self.a, self.b = c, a, b
        self.ty = a.ty

    def ev(self, env, rt):
        return self.a.ev(env, rt) if self.c.ev(env, rt) else self.b.ev(env, rt)

    def pr(self, p, ind):
        return (f"if {self.c.pr(p, ind)} " + block(self.a, p, ind) + " else " +
                block(self.b, p, ind))

    prec = 0


def block(e, p, ind):
    if isinstance(e, Let):
        return e.pr(p, ind)
    s = e.pr(p, ind + 1)
    if "\n" in s:
        return "{\n" + pad(ind + 1) + s + "\n" + pad(ind) + "}"
    return "{ " + s + " }"


def int_div(a, b):
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


class Bin(E):
    def __init__(self, op, a, b, ty):
        self.op, self.a, self.b, self.ty = op, a, b, ty
        self.prec = PREC[op]

    def ev(self, env, rt):
        op = self.op
        if op == "and":
            return self.a.ev(env, rt) and self.b.ev(env, rt)
        if op == "or":
            return self.a.ev(env, rt) or self.b.ev(env, rt)
        x = self.a.ev(env, rt)
        y = self.b.ev(env, rt)
        if op == "+":
            return x + y
        if op == "-":
            return x - y
        if op == "*":
            return x * y
        if op == "/":
            return int_div(x, y) if type(x) is int else x / y
        if op == "%":
            return x - y * int_div(x, y)
        if op == "==":
            return equal(x, y)
        if op == "!=":
            return not equal(x, y)
        return {"<": x < y, "<=": x <= y, ">": x > y, ">=": x >= y}[op]

    def pr(self, p, ind):
        left = self.a.pr(p, ind)
        if self.a.prec < self.prec:
            left = f"({left})"
        right = self.b.pr(p, ind)
        if self.b.prec <= self.prec:
            right = f"({right})"
        return f"{left} {self.op} {right}"


class Un(E):
    prec = 9

    def __init__(self, op, a):
        self.op, self.a, self.ty = op, a, a.ty

    def ev(self, env, rt):
        v = self.a.ev(env, rt)
        return (not v) if self.op == "!" else -v

    def pr(self, p, ind):
        return self.op + self.a.atom(p, ind)


class Call(E):
    def __init__(self, fn, args, ty):
        self.fn, self.args, self.ty = fn, args, ty

    def ev(self, env, rt):
        vals = [a.ev(env, rt) for a in self.args]
        return rt.call(self.fn, vals)

    def pr(self, p, ind):
        return f"{self.fn.name}(" + ", ".join(a.pr(p, ind) for a in self.args) + ")"


class Apply(E):
    def __init__(self, f, args, ty):
        self.f, self.args, self.ty = f, args, ty

    def ev(self, env, rt):
        fv = self.f.ev(env, rt)
        vals = [a.ev(env, rt) for a in self.args]
        return fv.call(*vals)

    def pr(self, p, ind):
        return f"{self.f.atom(p, ind)}(" + ", ".join(a.pr(p, ind) for a in self.args) + ")"


class Std(E):
    def __init__(self, module, name, recv, args, ty, impl, method_ok=True):
        self.module, self.name, self.recv, self.args, self.ty, self.impl = module, name, recv, args, ty, impl
        self.method_ok = method_ok

    def ev(self, env, rt):
        r = self.recv.ev(env, rt)
        vals = [a.ev(env, rt) for a in self.args]
        return self.impl(rt, r, *vals)

    def pr(self, p, ind):
        args = ", ".join(a.pr(p, ind) for a in self.args)
        if p.methods and self.method_ok:
            return f"{self.recv.atom(p, ind)}.{self.name}({args})"
        all_args = self.recv.pr(p, ind) + (", " + args if args else "")
        return f"{self.module}.{self.name}({all_args})"


class Lambda(E):
    def __init__(self, params, body, ty):
        self.params, self.body, self.ty = params, body, ty

    def ev(self, env, rt):
        names = [n for n, _ in self.params]

        def call(*vals):
            env2 = dict(env)
            env2.update(zip(names, vals))
            return self.body.ev(env2, rt)

        return GFun(len(names), call)

    def pr(self, p, ind):
        if p.annotate:
            ps = ", ".join(f"{n}: {ann(t)}" for n, t in self.params)
            head = f"fn({ps}) -> {ann(self.ty[2])} "
        else:
            ps = ", ".join(n if shape_ann(t) is None else f"{n}: {shape_ann(t)}" for n, t in self.params)
            head = f"fn({ps}) "
        return head + block(self.body, p, ind)


class FnRef(E):
    def __init__(self, fn):
        self.fn, self.ty = fn, Fn([t for _, t in fn.params], fn.ret)

    def ev(self, env, rt):
        return GFun(len(self.fn.params), lambda *vals: rt.call(self.fn, list(vals)))

    def pr(self, p, ind):
        return self.fn.name


class CtorE(E):
    def __init__(self, adt, cname, args):
        self.adt, self.cname, self.args = adt, cname, args
        self.ty = Adt(adt) if adt not in ("Option",) else None

    def ev(self, env, rt):
        vals = [a.ev(env, rt) for a in self.args]
        if self.adt == "Option":
            return some(vals[0]) if self.cname == "Some" else NONE
        return Variant("", self.adt, self.cname, vals)

    def pr(self, p, ind):
        if not self.args:
            return self.cname
        return f"{self.cname}(" + ", ".join(a.pr(p, ind) for a in self.args) + ")"


class ListLit(E):
    def __init__(self, items, tail, ty):
        self.items, self.tail, self.ty = items, tail, ty

    def ev(self, env, rt):
        vals = [a.ev(env, rt) for a in self.items]
        tail = self.tail.ev(env, rt) if self.tail else NIL
        return from_pylist(vals, tail)

    def pr(self, p, ind):
        parts = [a.pr(p, ind) for a in self.items]
        if self.tail:
            parts.append(".." + self.tail.atom(p, ind))
        return "[" + ", ".join(parts) + "]"


class TupLit(E):
    def __init__(self, items):
        self.items = items
        self.ty = Tup(*[a.ty for a in items])

    def ev(self, env, rt):
        return Tuple([a.ev(env, rt) for a in self.items])

    def pr(self, p, ind):
        return "(" + ", ".join(a.pr(p, ind) for a in self.items) + ")"


class TupIdx(E):
    def __init__(self, e, i):
        self.e, self.i = e, i
        self.ty = e.ty[1 + i]

    def ev(self, env, rt):
        return self.e.ev(env, rt).items[self.i]

    def pr(self, p, ind):
        return f"{self.e.atom(p, ind)}.{self.i}"


class RecLit(E):
    def __init__(self, fields):
        self.fields = fields
        self.ty = Rec([(n, e.ty) for n, e in fields])

    def ev(self, env, rt):
        return Record({n: e.ev(env, rt) for n, e in self.fields})

    def pr(self, p, ind):
        return "{ " + ", ".join(f"{n}: {e.pr(p, ind)}" for n, e in self.fields) + " }"


class Field(E):
    def __init__(self, e, name, ty):
        self.e, self.name, self.ty = e, name, ty

    def ev(self, env, rt):
        return self.e.ev(env, rt).fields[self.name]

    def pr(self, p, ind):
        return f"{self.e.atom(p, ind)}.{self.name}"


class RecUpd(E):
    def __init__(self, e, updates):
        self.e, self.updates, self.ty = e, updates, e.ty

    def ev(self, env, rt):
        r = self.e.ev(env, rt)
        fields = dict(r.fields)
        for n, x in self.updates:
            fields[n] = x.ev(env, rt)
        return Record(fields)

    def pr(self, p, ind):
        return "{ .." + self.e.atom(p, ind) + ", " + ", ".join(
            f"{n}: {x.pr(p, ind)}" for n, x in self.updates) + " }"


class Interp(E):
    ty = STR

    def __init__(self, parts):
        self.parts = parts

    def ev(self, env, rt):
        return "".join(x if isinstance(x, str) else show(x.ev(env, rt)) for x in self.parts)

    def pr(self, p, ind):
        out = ['"']
        for x in self.parts:
            if isinstance(x, str):
                out.append(escape(x))
            else:
                out.append("#{" + x.pr(p, ind) + "}")
        out.append('"')
        return "".join(out)


class Try(E):
    def __init__(self, e):
        self.e, self.ty = e, e.ty[1]

    def ev(self, env, rt):
        v = self.e.ev(env, rt)
        if v.name == "None":
            raise TryReturn(v)
        return v.args[0]

    def pr(self, p, ind):
        return self.e.atom(p, ind) + "?"


class Tap(E):
    def __init__(self, tag, e):
        self.tag, self.e, self.ty = tag, e, e.ty

    def ev(self, env, rt):
        v = self.e.ev(env, rt)
        rt.out.append(self.tag)
        return v

    def pr(self, p, ind):
        return f'tap("{self.tag}", {self.e.pr(p, ind)})'


class Case(E):
    prec = 0

    def __init__(self, subjects, arms, ty):
        self.subjects, self.arms, self.ty = subjects, arms, ty

    def ev(self, env, rt):
        vals = [s.ev(env, rt) for s in self.subjects]
        for pats, guard, body in self.arms:
            for alt in pats:
                bound = {}
                if all(match(pt, v, bound) for pt, v in zip(alt, vals)):
                    env2 = dict(env)
                    env2.update(bound)
                    if guard is None or guard.ev(env2, rt):
                        return body.ev(env2, rt)
                    break
        raise AssertionError("generator produced a non-exhaustive case")

    def pr(self, p, ind):
        subj = ", ".join(s.pr(p, ind) for s in self.subjects)
        lines = []
        for pats, guard, body in self.arms:
            alts = " | ".join(", ".join(pp(pt) for pt in alt) for alt in pats)
            g = f" if {guard.pr(p, ind + 1)}" if guard is not None else ""
            lines.append(pad(ind + 1) + alts + g + " -> " + body.pr(p, ind + 1))
        return f"case {subj} {{\n" + "\n".join(lines) + "\n" + pad(ind) + "}"


def match(pt, v, bound):
    k = pt[0]
    if k == "_":
        return True
    if k == "bind":
        bound[pt[1]] = v
        return True
    if k == "lit":
        return equal(pt[1], v)
    if k == "ctor":
        if v.name != pt[2]:
            return False
        return all(match(sp, x, bound) for sp, x in zip(pt[3], v.args))
    if k == "list":
        heads, tail = pt[1], pt[2]
        for h in heads:
            if v is NIL:
                return False
            if not match(h, v.head, bound):
                return False
            v = v.tail
        if tail is None:
            return v is NIL
        if tail != "_":
            bound[tail] = v
        return True
    if k == "tuple":
        return all(match(sp, x, bound) for sp, x in zip(pt[1], v.items))
    if k == "rec":
        return all(match(sp, v.fields[n], bound) for n, sp in pt[1])
    raise ValueError(pt)


def pp(pt):
    k = pt[0]
    if k == "_":
        return "_"
    if k == "bind":
        return pt[1]
    if k == "lit":
        return pt[2]
    if k == "ctor":
        if not pt[3]:
            return pt[2]
        return pt[2] + "(" + ", ".join(pp(x) for x in pt[3]) + ")"
    if k == "list":
        parts = [pp(h) for h in pt[1]]
        if pt[2] is not None:
            parts.append(".." + pt[2])
        return "[" + ", ".join(parts) + "]"
    if k == "tuple":
        return "(" + ", ".join(pp(x) for x in pt[1]) + ")"
    if k == "rec":
        inner = ", ".join(f"{n}: {pp(sp)}" for n, sp in pt[1])
        return "{ " + inner + (", .." if pt[2] else "") + " }"
    raise ValueError(pt)


def escape(s):
    out = []
    for c in s:
        if c == '"':
            out.append('\\"')
        elif c == "\\":
            out.append("\\\\")
        elif c == "\n":
            out.append("\\n")
        elif c == "\t":
            out.append("\\t")
        elif c == "#":
            out.append("\\#")
        else:
            out.append(c)
    return "".join(out)


class FnDecl:
    def __init__(self, name, params, ret, returns_option=False):
        self.name, self.params, self.ret = name, params, ret
        self.body = None
        self.returns_option = returns_option

    def pr(self, p):
        if p.annotate:
            ps = ", ".join(f"{n}: {ann(t)}" for n, t in self.params)
            head = f"fn {self.name}({ps}) -> {ann(self.ret)} "
        else:
            ps = ", ".join(n if shape_ann(t) is None else f"{n}: {shape_ann(t)}" for n, t in self.params)
            head = f"fn {self.name}({ps}) "
        return head + block(self.body, p, 0)


class Runtime:
    def __init__(self):
        self.out = []
        self.depth = 0

    def call(self, fn, vals):
        self.depth += 1
        if self.depth > 400:
            raise TooDeep()
        try:
            env = dict(zip([n for n, _ in fn.params], vals))
            try:
                return fn.body.ev(env, self)
            except TryReturn as t:
                if not fn.returns_option:
                    raise
                return t.value
        finally:
            self.depth -= 1


class TooDeep(Exception):
    pass


STR_POOL = ["", "a", "hi", "Tody", "a b", "x\ny", 'say "hi"', "back\\slash", "tab\there",
            "héllo", "中文", "{brace}", "  pad  ", "ß", "z", "Zz", "-", "0"]
FLOAT_POOL = [0.0, 0.5, 1.5, 2.0, -0.25, 3.75, 10.0, 0.1, 100.5, -2.5, 0.001, 2.5e-4, 1e-7,
              9999999999.0, 1e10, 12345678901.5, 1e21, 5e-324, -1e-5, 0.3]
FIELD_NAMES = ["a", "b", "c", "id", "name", "size"]


class Gen:
    def __init__(self, rng):
        self.rng = rng
        self.counter = 0
        self.fns = []
        self.adts = {}
        self.taps = 0

    def fresh(self, prefix="v"):
        self.counter += 1
        return f"{prefix}{self.counter}"

    def chance(self, p):
        return self.rng.random() < p

    def pick(self, xs):
        return self.rng.choice(xs)

    def gen_type(self, depth=2):
        r = self.rng.random()
        if depth <= 0 or r < 0.45:
            return self.pick([INT, INT, BOOL, STR, STR, FLOAT])
        if r < 0.62:
            return List(self.gen_type(depth - 1))
        if r < 0.72:
            return Opt(self.gen_type(depth - 1))
        if r < 0.8:
            return Tup(self.gen_type(depth - 1), self.gen_type(depth - 1))
        if r < 0.88 and self.adts:
            return Adt(self.pick(sorted(self.adts)))
        names = self.rng.sample(FIELD_NAMES, self.rng.randint(1, 3))
        return Rec([(n, self.gen_type(depth - 1)) for n in names])

    def lit(self, ty):
        k = ty[0]
        if k == "Int":
            v = self.pick([0, 1, 2, 3, 7, 10, 42, -1, -5, 100, 255, 12345678901234567890, -3])
            return Lit(INT, v, str(v))
        if k == "Bool":
            v = self.chance(0.5)
            return Lit(BOOL, v, "true" if v else "false")
        if k == "String":
            v = self.pick(STR_POOL)
            if self.chance(0.25):
                return Lit(STR, v, "`" + escape(v).replace('\\"', '"') + "`")
            return Lit(STR, v, '"' + escape(v) + '"')
        if k == "Float":
            v = self.pick(FLOAT_POOL)
            return Lit(FLOAT, v, show_float(v))
        raise ValueError(ty)

    def vars_of(self, env, ty):
        return [n for n, t in env.items() if t == ty]

    def expr(self, ty, env, depth):
        if depth <= 0:
            return self.leaf(ty, env)
        r = self.rng.random()
        if r < 0.12:
            return self.leaf(ty, env)
        if r < 0.22:
            return self.let_expr(ty, env, depth)
        if r < 0.3:
            return If(self.expr(BOOL, env, depth - 1), self.expr(ty, env, depth - 1),
                      self.expr(ty, env, depth - 1))
        if r < 0.42:
            c = self.case_expr(ty, env, depth)
            if c is not None:
                return c
        if r < 0.5:
            c = self.call_expr(ty, env, depth)
            if c is not None:
                return c
        if r < 0.56:
            c = self.project(ty, env, depth)
            if c is not None:
                return c
        if r < 0.6 and self.taps < 12:
            self.taps += 1
            return Tap(f"t{self.taps}", self.expr(ty, env, depth - 1))
        return self.typed(ty, env, depth)

    def leaf(self, ty, env):
        vs = self.vars_of(env, ty)
        if vs and self.chance(0.7):
            return Var(self.pick(vs), ty)
        return self.value(ty, env, 1)

    def value(self, ty, env, depth):
        k = ty[0]
        if k in ("Int", "Bool", "String", "Float"):
            return self.lit(ty)
        if k == "List":
            n = self.rng.randint(0, 3)
            return ListLit([self.value(ty[1], env, depth - 1) for _ in range(n)], None, ty)
        if k == "Option":
            if self.chance(0.3):
                e = CtorE("Option", "None", [])
            else:
                e = CtorE("Option", "Some", [self.value(ty[1], env, depth - 1)])
            e.ty = ty
            return e
        if k == "Tuple":
            return TupLit([self.value(t, env, depth - 1) for t in ty[1:]])
        if k == "Rec":
            return RecLit([(n, self.value(t, env, depth - 1)) for n, t in ty[1]])
        if k == "Adt":
            ctors = self.adts[ty[1]]
            base = [c for c in ctors if all(t != ty for t in c[1])]
            name, fields = self.pick(base if depth <= 0 else ctors)
            return CtorE(ty[1], name, [self.value(t, env, depth - 1) for t in fields])
        if k == "Fn":
            params = [(self.fresh("p"), t) for t in ty[1]]
            env2 = dict(env)
            env2.update(params)
            return Lambda(params, self.expr(ty[2], env2, 1), ty)
        raise ValueError(ty)

    def let_expr(self, ty, env, depth):
        if self.chance(0.15):
            a, b = self.gen_type(1), self.gen_type(1)
            names = [self.fresh(), self.fresh()]
            value = self.expr(Tup(a, b), env, depth - 1)
            env2 = dict(env)
            env2[names[0]], env2[names[1]] = a, b
            return Let(None, value, self.expr(ty, env2, depth - 1), destructure=names)
        vt = self.gen_type(2)
        name = self.fresh()
        value = self.expr(vt, env, depth - 1)
        env2 = dict(env)
        env2[name] = vt
        return Let(name, value, self.expr(ty, env2, depth - 1), ty_ann=vt)

    def call_expr(self, ty, env, depth):
        cands = [f for f in self.fns if f.ret == ty and f.body is not None]
        fvars = [n for n, t in env.items() if t[0] == "Fn" and t[2] == ty]
        if fvars and self.chance(0.4):
            n = self.pick(fvars)
            ft = env[n]
            return Apply(Var(n, ft), [self.expr(t, env, depth - 1) for t in ft[1]], ty)
        if not cands:
            return None
        f = self.pick(cands)
        return Call(f, [self.arg(f, i, t, env, depth) for i, (_, t) in enumerate(f.params)], ty)

    def arg(self, f, i, t, env, depth):
        e = self.expr(t, env, depth - 1)
        if getattr(f, "bounded", None) == i:
            return Bin("%", e, Lit(INT, 37, "37"), INT)
        return e

    def project(self, ty, env, depth):
        r = self.rng.random()
        if r < 0.35:
            recs = [(n, t) for n, t in env.items() if t[0] == "Rec" and any(ft == ty for _, ft in t[1])]
            if recs:
                n, t = self.pick(recs)
                fname = self.pick([fn for fn, ft in t[1] if ft == ty])
                return Field(Var(n, t), fname, ty)
        if r < 0.65:
            tups = [(n, t) for n, t in env.items() if t[0] == "Tuple" and ty in t[1:]]
            if tups:
                n, t = self.pick(tups)
                i = self.pick([j for j, x in enumerate(t[1:]) if x == ty])
                return TupIdx(Var(n, t), i)
        inner = self.expr(Opt(ty), env, depth - 1)
        return Std("option", "unwrap_or", inner, [self.expr(ty, env, depth - 1)], ty,
                   lambda rt, o, d: o.args[0] if o.name == "Some" else d)

    def typed(self, ty, env, depth):
        k = ty[0]
        d = depth - 1
        if k == "Int":
            return self.int_expr(env, d)
        if k == "Bool":
            return self.bool_expr(env, d)
        if k == "String":
            return self.str_expr(env, d)
        if k == "Float":
            r = self.rng.random()
            if r < 0.6:
                op = self.pick(["+", "-", "*"])
                return Bin(op, self.expr(FLOAT, env, d), self.expr(FLOAT, env, d), FLOAT)
            if r < 0.8:
                return Bin("/", self.expr(FLOAT, env, d), self.lit_nonzero_float(), FLOAT)
            return Un("-", self.expr(FLOAT, env, d))
        if k == "List":
            return self.list_expr(ty, env, d)
        if k == "Option":
            return self.option_expr(ty, env, d)
        if k == "Tuple":
            return TupLit([self.expr(t, env, d) for t in ty[1:]])
        if k == "Rec":
            vs = self.vars_of(env, ty)
            if vs and self.chance(0.5):
                n, ft = self.pick(list(ty[1]))
                return RecUpd(Var(self.pick(vs), ty), [(n, self.expr(ft, env, d))])
            return RecLit([(n, self.expr(t, env, d)) for n, t in ty[1]])
        if k == "Adt":
            name, fields = self.pick(self.adts[ty[1]])
            return CtorE(ty[1], name, [self.expr(t, env, d) for t in fields])
        if k == "Fn":
            if self.chance(0.4):
                fs = [f for f in self.fns if f.body is not None and FnRef(f).ty == ty]
                if fs:
                    return FnRef(self.pick(fs))
            params = [(self.fresh("p"), t) for t in ty[1]]
            env2 = dict(env)
            env2.update(params)
            return Lambda(params, self.expr(ty[2], env2, d), ty)
        raise ValueError(ty)

    def lit_nonzero_float(self):
        v = self.pick([2.0, 4.0, 0.5, -8.0, 1.0, 3.0, 1e-3])
        return Lit(FLOAT, v, show_float(v))

    def int_expr(self, env, d):
        r = self.rng.random()
        if r < 0.35:
            op = self.pick(["+", "-", "*"])
            return Bin(op, self.expr(INT, env, d), self.expr(INT, env, d), INT)
        if r < 0.5:
            v = self.pick([1, 2, 3, 7, -2, -7, 10])
            return Bin(self.pick(["/", "%"]), self.expr(INT, env, d), Lit(INT, v, str(v)), INT)
        if r < 0.55:
            return Un("-", self.expr(INT, env, d))
        if r < 0.7:
            t = self.gen_type(1)
            return Std("list", "length", self.expr(List(t), env, d), [], INT,
                       lambda rt, xs: len(to_pylist(xs)))
        if r < 0.8:
            return Std("string", "length", self.expr(STR, env, d), [], INT, lambda rt, s: len(s))
        if r < 0.9:
            t = self.gen_type(1)
            acc, x = self.fresh("acc"), self.fresh("x")
            env2 = dict(env)
            env2[acc], env2[x] = INT, t
            f = Lambda([(acc, INT), (x, t)], self.expr(INT, env2, d), Fn([INT, t], INT))
            return Std("list", "fold", self.expr(List(t), env, d), [self.expr(INT, env, d), f], INT,
                       lambda rt, xs, init, fn: fold(xs, init, fn))
        return Std("list", "sum", self.expr(List(INT), env, d), [], INT,
                   lambda rt, xs: sum(to_pylist(xs)))

    def bool_expr(self, env, d):
        r = self.rng.random()
        if r < 0.3:
            t = self.pick([INT, STR, FLOAT])
            op = self.pick(["<", "<=", ">", ">="])
            return Bin(op, self.expr(t, env, d), self.expr(t, env, d), BOOL)
        if r < 0.5:
            t = self.gen_type(2)
            return Bin(self.pick(["==", "!="]), self.expr(t, env, d), self.expr(t, env, d), BOOL)
        if r < 0.65:
            return Bin(self.pick(["and", "or"]), self.expr(BOOL, env, d), self.expr(BOOL, env, d), BOOL)
        if r < 0.72:
            return Un("!", self.expr(BOOL, env, d))
        if r < 0.82:
            t = self.gen_type(1)
            x = self.fresh("x")
            env2 = dict(env)
            env2[x] = t
            f = Lambda([(x, t)], self.expr(BOOL, env2, d), Fn([t], BOOL))
            name = self.pick(["any", "all"])
            impl = (lambda rt, xs, fn: any(fn.call(v) for v in to_pylist(xs))) if name == "any" else \
                (lambda rt, xs, fn: all(fn.call(v) for v in to_pylist(xs)))
            return Std("list", name, self.expr(List(t), env, d), [f], BOOL, impl)
        if r < 0.9:
            t = self.gen_type(1)
            return Std("list", "contains", self.expr(List(t), env, d), [self.expr(t, env, d)], BOOL,
                       lambda rt, xs, v: any(equal(x, v) for x in to_pylist(xs)))
        return Std("string", "contains", self.expr(STR, env, d), [self.expr(STR, env, d)], BOOL,
                   lambda rt, s, sub: sub in s)

    def str_expr(self, env, d):
        r = self.rng.random()
        if r < 0.25:
            return Bin("+", self.expr(STR, env, d), self.expr(STR, env, d), STR)
        if r < 0.55:
            parts = []
            for _ in range(self.rng.randint(1, 3)):
                if self.chance(0.5):
                    parts.append(self.pick(STR_POOL[1:]))
                parts.append(self.expr(self.gen_type(2), env, d))
            if self.chance(0.5):
                parts.append(self.pick(STR_POOL))
            return Interp(parts)
        if r < 0.65:
            return Std("string", "repeat", self.expr(STR, env, d),
                       [Bin("%", self.expr(INT, env, d), Lit(INT, 4, "4"), INT)], STR,
                       lambda rt, s, n: s * n if n > 0 else "")
        if r < 0.75:
            return Std("string", "join", self.expr(List(STR), env, d), [self.expr(STR, env, d)], STR,
                       lambda rt, xs, sep: sep.join(to_pylist(xs)))
        if r < 0.85:
            return Std("string", "substring", self.expr(STR, env, d),
                       [self.expr(INT, env, d), self.expr(INT, env, d)], STR, substring)
        return Std("string", "trim", self.expr(STR, env, d), [], STR,
                   lambda rt, s: s.strip(" \t\n\r"))

    def list_expr(self, ty, env, d):
        et = ty[1]
        r = self.rng.random()
        if r < 0.25:
            items = [self.expr(et, env, d) for _ in range(self.rng.randint(0, 3))]
            tail = self.expr(ty, env, d) if items and self.chance(0.3) else None
            return ListLit(items, tail, ty)
        if r < 0.45:
            st = self.gen_type(1)
            x = self.fresh("x")
            env2 = dict(env)
            env2[x] = st
            f = Lambda([(x, st)], self.expr(et, env2, d), Fn([st], et))
            return Std("list", "map", self.expr(List(st), env, d), [f], ty,
                       lambda rt, xs, fn: from_pylist([fn.call(v) for v in to_pylist(xs)]))
        if r < 0.6:
            x = self.fresh("x")
            env2 = dict(env)
            env2[x] = et
            f = Lambda([(x, et)], self.expr(BOOL, env2, d), Fn([et], BOOL))
            return Std("list", "filter", self.expr(ty, env, d), [f], ty,
                       lambda rt, xs, fn: from_pylist([v for v in to_pylist(xs) if fn.call(v)]))
        if r < 0.7:
            return Std("list", "reverse", self.expr(ty, env, d), [], ty,
                       lambda rt, xs: from_pylist(list(reversed(to_pylist(xs)))))
        if r < 0.8:
            return Std("list", "append", self.expr(ty, env, d), [self.expr(ty, env, d)], ty,
                       lambda rt, xs, ys: from_pylist(to_pylist(xs) + to_pylist(ys)))
        if r < 0.88:
            return Std("list", "take", self.expr(ty, env, d), [self.expr(INT, env, d)], ty,
                       lambda rt, xs, n: from_pylist(to_pylist(xs)[:max(n, 0)]))
        if et == INT and self.chance(0.6):
            return Std("list", "range", Lit(INT, 0, "0"), [Bin("%", self.expr(INT, env, d), Lit(INT, 6, "6"), INT)],
                       ty, lambda rt, a, b: from_pylist(list(range(a, b))), method_ok=False)
        a, b = self.fresh("a"), self.fresh("b")
        if et in (INT, STR, FLOAT):
            env2 = dict(env)
            env2[a], env2[b] = et, et
            f = Lambda([(a, et), (b, et)], Bin(self.pick(["<", ">"]), Var(a, et), Var(b, et), BOOL),
                       Fn([et, et], BOOL))
            return Std("list", "sort_by", self.expr(ty, env, d), [f], ty, sort_by)
        return Std("list", "drop", self.expr(ty, env, d), [self.expr(INT, env, d)], ty,
                   lambda rt, xs, n: from_pylist(to_pylist(xs)[max(n, 0):]))

    def option_expr(self, ty, env, d):
        et = ty[1]
        r = self.rng.random()
        if r < 0.35:
            e = CtorE("Option", "Some", [self.expr(et, env, d)])
            e.ty = ty
            return e
        if r < 0.45:
            e = CtorE("Option", "None", [])
            e.ty = ty
            return e
        if r < 0.65:
            return Std("list", "first", self.expr(List(et), env, d), [], ty,
                       lambda rt, xs: some(xs.head) if xs is not NIL else NONE)
        if r < 0.8:
            x = self.fresh("x")
            env2 = dict(env)
            env2[x] = et
            f = Lambda([(x, et)], self.expr(BOOL, env2, d), Fn([et], BOOL))
            return Std("list", "find", self.expr(List(et), env, d), [f], ty, find)
        st = self.gen_type(1)
        x = self.fresh("x")
        env2 = dict(env)
        env2[x] = st
        f = Lambda([(x, st)], self.expr(et, env2, d), Fn([st], et))
        return Std("option", "map", self.expr(Opt(st), env, d), [f], ty,
                   lambda rt, o, fn: some(fn.call(o.args[0])) if o.name == "Some" else NONE)

    def case_expr(self, ty, env, depth):
        st = self.pick([INT, STR, BOOL, List(self.gen_type(1)), Opt(self.gen_type(1)),
                        Tup(self.gen_type(1), self.gen_type(1)), "multi", "adt", "rec"])
        d = depth - 1
        if st == "adt":
            if not self.adts:
                return None
            st = Adt(self.pick(sorted(self.adts)))
        if st == "rec":
            st = Rec([(n, self.pick([INT, STR, BOOL])) for n in self.rng.sample(FIELD_NAMES, 2)])
        if st == "multi":
            return self.multi_case(ty, env, d)
        subj = self.expr(st, env, d)
        while isinstance(subj, CtorE) and subj.cname == "None":
            subj = self.expr(st, env, d)
        arms = []
        k = st[0]
        if k in ("Int", "String"):
            lits = []
            for _ in range(self.rng.randint(1, 4)):
                lit = self.lit(st)
                if not any(equal(lit.value, x.value) for x in lits):
                    lits.append(lit)
            i = 0
            while i < len(lits):
                width = 2 if i + 1 < len(lits) and self.chance(0.3) else 1
                alts = [[("lit", x.value, x.text)] for x in lits[i:i + width]]
                arms.append((alts, None, self.expr(ty, env, d)))
                i += width
            arms.append(self.catch_all(st, ty, env, d))
        elif k == "Bool":
            if self.chance(0.5):
                arms.append(([[("lit", True, "true")]], None, self.expr(ty, env, d)))
                arms.append(([[("lit", False, "false")]], None, self.expr(ty, env, d)))
            else:
                arms.append(([[("lit", False, "false")]], None, self.expr(ty, env, d)))
                arms.append(([[("_",)]], None, self.expr(ty, env, d)))
        elif k == "List":
            et = st[1]
            h, t, h2 = self.fresh("h"), self.fresh("t"), self.fresh("h")
            e_one = dict(env)
            e_one[h] = et
            e_cons = dict(env)
            e_cons[h], e_cons[t] = et, st
            if self.chance(0.2):
                arms.append(([[("list", [], None)], [("list", [("_",)], None)]], None, self.expr(ty, env, d)))
                arms.append(([[("list", [("_",), ("_",)], "_")]], None, self.expr(ty, env, d)))
                return Case([subj], arms, ty)
            arms.append(([[("list", [], None)]], None, self.expr(ty, env, d)))
            one = self.chance(0.4)
            if one:
                arms.append(([[("list", [("bind", h)], None)]], None, self.expr(ty, e_one, d)))
            two_unguarded = False
            if self.chance(0.4):
                e_two = dict(e_cons)
                e_two[h2] = et
                guard = self.maybe_guard(e_two, d)
                two_unguarded = guard is None
                arms.append(([[("list", [("bind", h), ("bind", h2)], t)]], guard, self.expr(ty, e_two, d)))
            if not (one and two_unguarded):
                arms.append(([[("list", [("bind", h)], t)]], None, self.expr(ty, e_cons, d)))
        elif k == "Option":
            v = self.fresh("o")
            e2 = dict(env)
            e2[v] = st[1]
            if self.chance(0.5):
                arms.append(([[("ctor", "Option", "None", [])]], None, self.expr(ty, env, d)))
                arms.append(([[("ctor", "Option", "Some", [("bind", v)])]], self.maybe_guard(e2, d),
                             self.expr(ty, e2, d)))
                if arms[-1][1] is not None:
                    arms.append(([[("ctor", "Option", "Some", [("_",)])]], None, self.expr(ty, env, d)))
            else:
                arms.append(([[("ctor", "Option", "Some", [("bind", v)])]], None, self.expr(ty, e2, d)))
                arms.append(([[("_",)]], None, self.expr(ty, env, d)))
        elif k == "Tuple":
            names = [self.fresh("e") for _ in st[1:]]
            e2 = dict(env)
            e2.update(zip(names, st[1:]))
            if isinstance(subj, TupLit):
                return Case(subj.items, [([[("bind", n) for n in names]], None, self.expr(ty, e2, d))], ty)
            arms.append(([[("tuple", [("bind", n) for n in names])]], None, self.expr(ty, e2, d)))
        elif k == "Rec":
            (n1, t1), (n2, t2) = st[1]
            b1 = self.fresh("f")
            e2 = dict(env)
            e2[b1] = t2
            if t1 in (INT, STR, BOOL):
                lit = self.lit(t1)
                arms.append(([[("rec", [(n1, ("lit", lit.value, lit.text))], True)]], None,
                             self.expr(ty, env, d)))
            arms.append(([[("rec", [(n1, ("_",)), (n2, ("bind", b1))], False)]], None,
                         self.expr(ty, e2, d)))
        elif k == "Adt":
            ctors = self.adts[st[1]]
            if self.chance(0.4):
                name, fields = self.pick(ctors)
                sub = []
                for ft in fields:
                    if ft in (INT, STR) and self.chance(0.6):
                        lit = self.lit(ft)
                        sub.append(("lit", lit.value, lit.text))
                    else:
                        sub.append(("_",))
                if any(x[0] == "lit" for x in sub):
                    arms.append(([[("ctor", st[1], name, sub)]], None, self.expr(ty, env, d)))
            order = list(ctors)
            self.rng.shuffle(order)
            wildcard_after = self.rng.randint(1, len(order)) if self.chance(0.3) else None
            for i, (name, fields) in enumerate(order):
                if wildcard_after is not None and i == wildcard_after:
                    arms.append(([[("_",)]], None, self.expr(ty, env, d)))
                    break
                names = [self.fresh("c") for _ in fields]
                e2 = dict(env)
                e2.update(zip(names, fields))
                arms.append(([[("ctor", st[1], name, [("bind", n) for n in names])]], None,
                             self.expr(ty, e2, d)))
        return Case([subj], arms, ty)

    def catch_all(self, st, ty, env, d):
        if self.chance(0.5):
            v = self.fresh("w")
            e2 = dict(env)
            e2[v] = st
            return ([[("bind", v)]], None, self.expr(ty, e2, d))
        return ([[("_",)]], None, self.expr(ty, env, d))

    def maybe_guard(self, env, d):
        if self.chance(0.35):
            g = self.expr(BOOL, env, max(d - 1, 0))
            if isinstance(g, Lit):
                g = self.bool_expr(env, max(d - 1, 0))
            return None if isinstance(g, Lit) else g
        return None

    def multi_case(self, ty, env, d):
        a = self.expr(INT, env, d)
        b = self.expr(BOOL, env, d)
        x = self.fresh("m")
        e2 = dict(env)
        e2[x] = INT
        lit = self.lit(INT)
        arms = [
            ([[("lit", lit.value, lit.text), ("lit", True, "true")]], None, self.expr(ty, env, d)),
            ([[("bind", x), ("lit", False, "false")]], self.maybe_guard(e2, d), self.expr(ty, e2, d)),
            ([[("_",), ("_",)]], None, self.expr(ty, env, d)),
        ]
        return Case([a, b], arms, ty)

    def gen_adts(self):
        if self.chance(0.8):
            ctors = []
            for name in self.rng.sample(["Red", "Circle", "Pair", "Empty", "Tagged", "Num"], self.rng.randint(2, 4)):
                fields = [self.pick([INT, STR, BOOL, FLOAT]) for _ in range(self.rng.randint(0, 2))]
                ctors.append((name, fields))
            self.adts["Shape"] = ctors
        if self.chance(0.6):
            self.adts["Tree"] = [("Leaf", []), ("Node", [Adt("Tree"), INT, Adt("Tree")])]

    def gen_fns(self):
        for i in range(self.rng.randint(2, 6)):
            params = [(self.fresh("a"), self.gen_type(2)) for _ in range(self.rng.randint(1, 3))]
            ret = self.gen_type(2)
            f = FnDecl(self.fresh("f"), params, ret)
            env = dict(params)
            f.body = self.expr(ret, env, 4)
            self.fns.append(f)
        self.gen_recursive()
        if self.chance(0.5):
            self.gen_try()

    def gen_recursive(self):
        et = self.gen_type(1)
        rt_ = self.pick([INT, STR, List(et)])
        f = FnDecl(self.fresh("r"), [], rt_)
        xs, k, h, t, r = self.fresh("xs"), self.fresh("k"), self.fresh("h"), self.fresh("t"), self.fresh("rest")
        f.params = [(xs, List(et)), (k, INT)]
        base = self.expr(rt_, {k: INT}, 2)
        combine = self.expr(rt_, {h: et, k: INT, r: rt_}, 2)
        f.body = Case([Var(xs, List(et))], [
            ([[("list", [], None)]], None, base),
            ([[("list", [("bind", h)], t)]], None,
             Let(r, Call(f, [Var(t, List(et)), Bin("+", Var(k, INT), Lit(INT, 1, "1"), INT)], rt_), combine,
                 ty_ann=rt_)),
        ], rt_)
        self.fns.append(f)
        n, acc = self.fresh("n"), self.fresh("acc")
        g = FnDecl(self.fresh("loop"), [(n, INT), (acc, INT)], INT)
        g.bounded = 0
        step = self.expr(INT, {n: INT, acc: INT}, 2)
        g.body = If(Bin("<=", Var(n, INT), Lit(INT, 0, "0"), BOOL), Var(acc, INT),
                    Call(g, [Bin("-", Var(n, INT), Lit(INT, 1, "1"), INT), Bin("%", step, Lit(INT, 1000003, "1000003"), INT)], INT))
        self.fns.append(g)
        if "Tree" in self.adts:
            tr, lft, v, rgt = self.fresh("tr"), self.fresh("l"), self.fresh("v"), self.fresh("r")
            tf = FnDecl(self.fresh("walk"), [(tr, Adt("Tree"))], INT)
            lv, rv = self.fresh("lv"), self.fresh("rv")
            combine = self.expr(INT, {lv: INT, v: INT, rv: INT}, 2)
            tf.body = Case([Var(tr, Adt("Tree"))], [
                ([[("ctor", "Tree", "Leaf", [])]], None, self.lit(INT)),
                ([[("ctor", "Tree", "Node", [("bind", lft), ("bind", v), ("bind", rgt)])]], None,
                 Let(lv, Call(tf, [Var(lft, Adt("Tree"))], INT),
                     Let(rv, Call(tf, [Var(rgt, Adt("Tree"))], INT), combine, ty_ann=INT), ty_ann=INT)),
            ], INT)
            self.fns.append(tf)

    def gen_try(self):
        et = self.pick([INT, STR])
        xs = self.fresh("xs")
        f = FnDecl(self.fresh("q"), [(xs, List(et))], Opt(et), returns_option=True)
        x = self.fresh("x")
        env = {xs: List(et), x: et}
        first = Std("list", "first", Var(xs, List(et)), [], Opt(et),
                    lambda rt, v: some(v.head) if v is not NIL else NONE)
        tail = CtorE("Option", "Some", [self.expr(et, env, 2)])
        tail.ty = Opt(et)
        f.body = Let(x, Try(first), tail, ty_ann=et)
        self.fns.append(f)

    def program(self):
        self.gen_adts()
        self.gen_fns()
        stmts = []
        env = {}
        for _ in range(self.rng.randint(4, 9)):
            if self.chance(0.3):
                t = self.gen_type(2)
                n = self.fresh()
                stmts.append(("let", n, self.expr(t, env, 3), t))
                env[n] = t
            else:
                t = self.gen_type(2)
                stmts.append(("print", self.expr(t, env, 4)))
        for f in self.fns:
            if self.chance(0.7):
                stmts.append(("print", Call(f, [self.arg(f, i, t, env, 2) for i, (_, t) in enumerate(f.params)], f.ret)))
        return Program(self.adts, self.fns, stmts, self.rng)


def fold(xs, init, fn):
    acc = init
    for x in to_pylist(xs):
        acc = fn.call(acc, x)
    return acc


def find(rt, xs, fn):
    for x in to_pylist(xs):
        if fn.call(x):
            return some(x)
    return NONE


def substring(rt, s, a, b):
    n = len(s)
    a = max(a, 0)
    b = min(b, n)
    return s[a:b] if b > a else ""


def sort_by(rt, xs, fn):
    items = to_pylist(xs)

    def merge_sort(seq):
        if len(seq) <= 1:
            return seq
        mid = len(seq) // 2
        left, right = merge_sort(seq[:mid]), merge_sort(seq[mid:])
        out = []
        i = j = 0
        while i < len(left) and j < len(right):
            if fn.call(right[j], left[i]):
                out.append(right[j])
                j += 1
            else:
                out.append(left[i])
                i += 1
        return out + left[i:] + right[j:]

    return from_pylist(merge_sort(items))


class Program:
    def __init__(self, adts, fns, stmts, rng):
        self.adts, self.fns, self.stmts = adts, fns, stmts
        self.order = list(range(len(fns)))
        rng.shuffle(self.order)

    def expected(self):
        rt = Runtime()
        env = {}
        for s in self.stmts:
            if s[0] == "let":
                env[s[1]] = s[2].ev(env, rt)
            else:
                rt.out.append(show(s[1].ev(env, rt)))
        return rt.out

    def source(self, p):
        imports = ["import std/io", "import std/list", "import std/option", "import std/string"]
        parts = ["\n".join(imports)]
        for name in sorted(self.adts):
            ctors = []
            for cname, fields in self.adts[name]:
                if fields:
                    ctors.append(f"{cname}(" + ", ".join(f"f{i}: {ann(t)}" for i, t in enumerate(fields)) + ")")
                else:
                    ctors.append(cname)
            parts.append(f"type {name} {{\n" + "\n".join("    " + c for c in ctors) + "\n}")
        parts.append("fn tap(tag: String, x: a) -> a {\n    io.println(tag)\n    x\n}")
        for i in self.order:
            parts.append(self.fns[i].pr(p))
        body = []
        for s in self.stmts:
            if s[0] == "let":
                head = f"let {s[1]}: {ann(s[3])}" if p.annotate else f"let {s[1]}"
                body.append("    " + head + " = " + s[2].pr(p, 1))
            else:
                body.append("    io.println(" + s[1].pr(p, 1) + ")")
        parts.append("pub fn main() {\n" + "\n".join(body) + "\n}")
        return "\n\n".join(parts) + "\n"


FORMS = {
    "annotated": Printer(annotate=True, methods=True),
    "plain": Printer(annotate=False, methods=False),
    "prefixed": Printer(annotate=True, methods=False),
}


def generate(seed):
    rng = random.Random(seed)
    for _ in range(50):
        g = Gen(rng)
        prog = g.program()
        try:
            out = prog.expected()
        except (TooDeep, RecursionError):
            continue
        return prog, out
    raise RuntimeError(f"seed {seed}: could not generate a terminating program")


def write(prog, out, directory, name):
    markers = "".join(f"// OUTPUT: {line}\n" if line else "// OUTPUT:\n"
                      for text in out for line in text.split("\n"))
    paths = []
    for form, printer in FORMS.items():
        path = os.path.join(directory, f"{name}_{form}.tody")
        with open(path, "w", encoding="utf-8") as f:
            f.write(markers + prog.source(printer))
        paths.append(path)
    return paths


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    sys.setrecursionlimit(20000)
    for s in range(args.seed, args.seed + args.count):
        prog, out = generate(s)
        write(prog, out, args.out, f"g{s}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
