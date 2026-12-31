"""Reference interpreter for core Tody, the output of `tody expand --core-json`.

    python3 -I scripts/ref/interp.py PROGRAM.json [ARGS...]

Runs the program and mirrors its stdout, stderr and exit code. Every primitive checks the
types of its arguments; a check that fails means the type checker accepted a program that
goes wrong, and the interpreter exits with STUCK_EXIT after printing `ref: stuck: ...`.
Features it does not model exit with UNSUPPORTED_EXIT.
"""

import json
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from values import (  # noqa: E402
    NIL, UNIT, Closure, Native, ProgramExit, Record, Stuck, Tuple, Unsupported, Variant,
    is_bool, is_int, is_list, kind, show,
)
import prims  # noqa: E402

STUCK_EXIT = 100
UNSUPPORTED_EXIT = 101
LIMIT_EXIT = 102
INTERNAL_EXIT = 103

BUILTIN_CTORS = {"true": True, "false": False, "nil": NIL, "unit": UNIT}

ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", '"': '"', "\\": "\\", "#": "#"}


def decode_string(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == "\\" and i + 1 < n:
            nxt = text[i + 1]
            if nxt not in ESCAPES:
                raise Stuck(f"unknown escape \\{nxt} in a string literal")
            out.append(ESCAPES[nxt])
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def parse_int(text):
    neg = text.startswith("-")
    t = text[1:] if neg else text
    t = t.replace("_", "")
    if t[:2] in ("0x", "0X"):
        v = int(t[2:], 16)
    elif t[:2] in ("0b", "0B"):
        v = int(t[2:], 2)
    elif t[:2] in ("0o", "0O"):
        v = int(t[2:], 8)
    else:
        v = int(t, 10)
    return -v if neg else v


class Env:
    __slots__ = ("name", "value", "parent")

    def __init__(self, name, value, parent):
        self.name = name
        self.value = value
        self.parent = parent


def lookup(env, name):
    e = env
    while e is not None:
        if e.name == name:
            return e.value
        e = e.parent
    raise Stuck(f"unbound local {name}")


class Interp:
    def __init__(self, program, args):
        self.out = sys.stdout
        self.err = sys.stderr
        self.args = args
        self.modules = {}
        self.globals = {}
        self.steps = 0
        self.max_steps = int(os.environ.get("REF_MAX_STEPS", "200000000"))
        for m in program["modules"]:
            defs = {}
            for d in m["decls"]:
                if d["kind"] == "def":
                    defs[d["name"]] = d["value"]
            self.modules[m["alias"]] = defs
        self.entry = program["entry"]
        self.int_main = program["int_main"]
        self.prims = prims.Prims(self)

    def global_value(self, module, name):
        key = (module, name)
        if key in self.globals:
            return self.globals[key]
        defs = self.modules.get(module)
        if defs is None or name not in defs:
            raise Stuck(f"unknown global {module}.{name}")
        v = self.eval_def(module, defs[name])
        self.globals[key] = v
        return v

    def eval_def(self, module, e):
        if e[0] == "call" and e[1] == ["prim", "%binding"]:
            return self.prims.binding(decode_string(e[2][0][2]))
        if e[0] == "call" and e[1] == ["prim", "%extern"]:
            lib = e[2][0][2]
            return Native(f"extern {lib}", -1, lambda *a: self.unsupported(f"C extern from \"{lib}\""))
        return self.eval(e, None, module)

    def unsupported(self, what):
        raise Unsupported(what)

    def ctor_value(self, ref):
        _, module, type_name, variant, fields = ref
        if module == "%builtin":
            if variant in BUILTIN_CTORS:
                return BUILTIN_CTORS[variant]
            if variant == "cons":
                return Native("cons", 2, prims.cons)
            if variant == "tuple":
                return Native("tuple", -1, lambda *xs: Tuple(xs))
            raise Stuck(f"unknown builtin constructor {variant}")
        if not fields:
            return Variant(module, type_name, variant, [])
        n = len(fields)

        def make(*xs):
            if len(xs) != n:
                raise Stuck(f"{variant} takes {n} fields, got {len(xs)}")
            return Variant(module, type_name, variant, xs)

        return Native(variant, n, make)

    def var(self, ref, env, module):
        tag = ref[0]
        if tag == "local":
            return lookup(env, ref[1])
        if tag == "global":
            return self.global_value(ref[1], ref[2])
        if tag == "ctor":
            return self.ctor_value(ref)
        if tag == "prim":
            return self.prims.binding(ref[1])
        raise Stuck(f"bad reference {ref}")

    def lit(self, e):
        k, text = e[1], e[2]
        if k == "int":
            return parse_int(text)
        if k == "float":
            return float(text.replace("_", ""))
        return decode_string(text)

    def tick(self):
        self.steps += 1
        if self.steps > self.max_steps:
            raise StepLimit()

    def apply(self, f, args):
        if isinstance(f, Closure):
            if len(args) != f.arity:
                raise Stuck(f"function of {f.arity} parameters called with {len(args)} arguments")
            env = f.env
            for p, a in zip(f.params, args):
                env = Env(p, a, env)
            return self.eval(f.body, env, f.module)
        if isinstance(f, Native):
            if f.arity >= 0 and len(args) != f.arity:
                raise Stuck(f"{f.name} takes {f.arity} arguments, got {len(args)}")
            return f.fn(*args)
        raise Stuck(f"call of a non-function {kind(f)}")

    def eval(self, e, env, module):
        while True:
            self.tick()
            tag = e[0]
            if tag == "lit":
                return self.lit(e)
            if tag in ("local", "global", "ctor", "prim"):
                return self.var(e, env, module)
            if tag == "fn":
                return Closure(e[1], e[2], env, module)
            if tag == "let":
                name, value, body = e[1], e[2], e[3]
                if value[0] == "fn":
                    c = Closure(value[1], value[2], None, module)
                    env = Env(name, c, env)
                    c.env = env
                else:
                    v = self.eval(value, env, module)
                    if name != "_":
                        env = Env(name, v, env)
                e = body
                continue
            if tag == "case":
                subject = self.eval(e[1], env, module)
                for pat, body in e[2]:
                    bound = self.match(pat, subject)
                    if bound is not None:
                        for n, v in bound:
                            if n != "_":
                                env = Env(n, v, env)
                        e = body
                        break
                else:
                    raise Stuck(f"no case arm matches {kind(subject)}")
                continue
            if tag == "field":
                return self.field(self.eval(e[1], env, module), e[2])
            if tag == "call":
                callee, args, loc = e[1], e[2], e[3]
                if callee == ["prim", "%values"]:
                    return Tuple([self.eval(a, env, module) for a in args])
                if callee == ["prim", "%receive"]:
                    produced = self.eval(args[0], env, module)
                    if type(produced) is not Tuple:
                        raise Stuck(f"%receive of {kind(produced)}")
                    if args[1] == ["prim", "vector"]:
                        return produced
                    f = self.eval(args[1], env, module)
                    if not isinstance(f, Closure) or f.arity != len(produced.items):
                        raise Stuck(f"%receive into {kind(f)}")
                    env = f.env
                    for p, a in zip(f.params, produced.items):
                        env = Env(p, a, env)
                    module = f.module
                    e = f.body
                    continue
                if callee[0] == "prim" and callee[1].startswith("%"):
                    vals = [self.eval(a, env, module) for a in args]
                    return self.prims.call(callee[1], vals, loc)
                f = self.eval(callee, env, module)
                vals = [self.eval(a, env, module) for a in args]
                if isinstance(f, Closure):
                    if len(vals) != f.arity:
                        raise Stuck(f"function of {f.arity} parameters called with {len(vals)} arguments")
                    env = f.env
                    for p, a in zip(f.params, vals):
                        env = Env(p, a, env)
                    module = f.module
                    e = f.body
                    continue
                return self.apply(f, vals)
            raise Stuck(f"bad expression {tag}")

    def field(self, obj, name):
        if type(obj) is Tuple:
            if not name.isdigit():
                raise Stuck(f"field {name} of a tuple")
            i = int(name)
            if i >= len(obj.items):
                raise Stuck(f"tuple index {i} out of range for {kind(obj)}")
            return obj.items[i]
        if type(obj) is Record:
            if name not in obj.fields:
                raise Stuck(f"field {name} missing from {kind(obj)}")
            return obj.fields[name]
        raise Stuck(f"field {name} of {kind(obj)}")

    def match(self, pat, v):
        if pat[0] == "bind":
            return [(pat[1], v)]
        ref, binds = pat[1], pat[2]
        if ref[0] != "ctor":
            raise Stuck(f"bad pattern {pat}")
        _, module, type_name, variant, _ = ref
        if module == "%builtin":
            if variant in ("true", "false"):
                if not is_bool(v):
                    raise Stuck(f"Bool pattern against {kind(v)}")
                return [] if v == (variant == "true") else None
            if variant == "nil":
                if not is_list(v):
                    raise Stuck(f"[] pattern against {kind(v)}")
                return [] if v is NIL else None
            if variant == "cons":
                if not is_list(v):
                    raise Stuck(f"cons pattern against {kind(v)}")
                if v is NIL:
                    return None
                return list(zip(binds, (v.head, v.tail)))
            if variant == "tuple":
                if type(v) is not Tuple or len(v.items) != len(binds):
                    raise Stuck(f"{len(binds)}-tuple pattern against {kind(v)}")
                return list(zip(binds, v.items))
            if variant == "unit":
                if v is not UNIT:
                    raise Stuck(f"() pattern against {kind(v)}")
                return []
            raise Stuck(f"unknown builtin pattern {variant}")
        if type(v) is not Variant or (v.module, v.type) != (module, type_name):
            raise Stuck(f"{type_name}.{variant} pattern against {kind(v)}")
        if v.name != variant:
            return None
        if len(binds) != len(v.args):
            raise Stuck(f"{variant} pattern binds {len(binds)} of {len(v.args)} fields")
        return list(zip(binds, v.args))

    def force_const(self, c):
        if not c.done:
            if c.busy:
                raise Stuck("a constant depends on itself")
            c.busy = True
            c.value = self.apply(c.thunk, [])
            c.done = True
            c.busy = False
        return c.value

    def run(self):
        """Runs `main` and returns the exit code of the program."""
        try:
            result = self.apply(self.global_value("", self.entry), [])
        except ProgramExit as e:
            return e.code
        if self.int_main and is_int(result):
            return result
        if type(result) is Variant and result.module == "%prelude" and result.name == "Err":
            self.prims.write(self.err, "error: " + show(result.args[0]) + "\n")
            return 1
        return 0


class StepLimit(Exception):
    pass


def describe_error(e):
    if isinstance(e, Stuck):
        return STUCK_EXIT, f"ref: stuck: {e}"
    if isinstance(e, Unsupported):
        return UNSUPPORTED_EXIT, f"ref: unsupported: {e}"
    if isinstance(e, StepLimit):
        return LIMIT_EXIT, "ref: step limit reached"
    if isinstance(e, RecursionError):
        return LIMIT_EXIT, "ref: recursion too deep for the reference interpreter"
    return INTERNAL_EXIT, f"ref: internal error: {type(e).__name__}: {e}"


def run_program(path, args):
    with open(path, encoding="utf-8") as f:
        interp = Interp(json.load(f), args)
    try:
        return interp.run()
    except Exception as e:
        code, text = describe_error(e)
        interp.prims.write(interp.err, text + "\n")
        return code


def main():
    args = sys.argv[1:]
    if not args:
        sys.stderr.write("usage: interp.py PROGRAM.json [ARGS...]\n")
        return 2
    code = []
    sys.setrecursionlimit(1_000_000)
    threading.stack_size(1 << 28)
    big_stack = threading.Thread(target=lambda: code.append(run_program(args[0], args[1:])))
    big_stack.start()
    big_stack.join()
    return code[0]


if __name__ == "__main__":
    sys.exit(main())
