#!/usr/bin/env python3
"""Differential test for in-place array writes (src/owned.tody).

  owned_fuzz.py [COUNT] [SEED]

Generates programs that build arrays and share them in every way the language allows (aliases,
lists, records, closures that run later, helper functions that hand arrays on or keep them),
then prints a random subset of the arrays. Each program is built twice, with TODY_ARRAY_OWNED=1 and
=0; the outputs must be identical. A difference means an in-place write was visible.
"""
import os
import random
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PRELUDE = """import std/array
import std/io
import std/list
import std/option

fn fill(a: array.Array(Int), i: Int, n: Int, x: Int) -> array.Array(Int) {
    if i >= n { a } else { fill(a.set(i, x), i + 1, n, x) }
}

fn bump(a: array.Array(Int), i: Int) -> array.Array(Int) {
    a.set(i, a.get(i).unwrap_or(0) + 1)
}

fn twice(a: array.Array(Int), i: Int) -> array.Array(Int) {
    let b = a.set(i, 7)
    b.set(i, b.get(i).unwrap_or(0) + 1)
}

fn grow(a: array.Array(Int), k: Int) -> array.Array(Int) {
    if k == 0 { a } else { grow(a.push(k), k - 1) }
}

fn pick(a: array.Array(Int), b: array.Array(Int), flag: Bool) -> array.Array(Int) {
    if flag { a } else { b }
}

fn hold_and_return(a: array.Array(Int), held: [array.Array(Int)]) -> (array.Array(Int), [array.Array(Int)]) {
    (a, [a, ..held])
}

fn fresh_and_held(n: Int, held: [array.Array(Int)]) -> (array.Array(Int), [array.Array(Int)]) {
    let b = array.generate(n, fn(i) { i * 3 })
    (b, [b, ..held])
}

fn store(a: array.Array(Int), held: [array.Array(Int)]) -> [array.Array(Int)] {
    [a, ..held]
}

fn sum(a: array.Array(Int)) -> Int {
    a.fold(0, fn(s, x) { s + x })
}

fn first_set(a: array.Array(Int), x: Int) -> array.Array(Int) {
    if a.length() > 0 { a.set(0, x) } else { a }
}

type Box = { arr: array.Array(Int), n: Int }

fn boxed(a: array.Array(Int)) -> Box {
    { arr: a, n: 0 }
}

fn box_set(b: Box, i: Int, x: Int) -> Box {
    if i < b.arr.length() { { ..b, arr: b.arr.set(i, x) } } else { b }
}

fn box_fill(b: Box, i: Int, n: Int, x: Int) -> Box {
    if i >= n { b } else { box_fill({ ..b, arr: b.arr.set(i, x), n: b.n + 1 }, i + 1, n, x) }
}

fn box_bump(b: Box) -> Box {
    { ..b, n: b.n + 1 }
}

fn unbox(b: Box) -> array.Array(Int) {
    b.arr
}

fn box_pair(b: Box) -> (Box, array.Array(Int)) {
    (b, b.arr)
}

fn pair_set(a: array.Array(Int), i: Int, x: Int) -> (array.Array(Int), Int) {
    if i < a.length() { (a.set(i, x), x) } else { (a, x) }
}

fn dup(a: array.Array(Int)) -> (array.Array(Int), array.Array(Int)) {
    (a, a)
}

fn swap_pair(a: array.Array(Int), b: array.Array(Int)) -> (array.Array(Int), array.Array(Int)) {
    (b, a)
}

fn keep_box(b: Box, held: [array.Array(Int)]) -> [array.Array(Int)] {
    [b.arr, ..held]
}

type Hold = { items: array.Array(Int) }

fn peek(h: Hold) -> Int {
    h.items.fold(0, fn(s, x) { s * 3 + x })
}

"""


class Gen:
    def __init__(self, rng):
        self.rng = rng
        self.vars = []
        self.lines = []

    def var(self):
        return self.rng.choice(self.vars)

    def new_name(self):
        return f"v{len(self.vars)}"

    def expr(self):
        r = self.rng
        name, n = self.var()
        other, m = self.var()
        x = r.randint(-9, 99)
        choices = [
            (lambda: (f"fill({name}, {r.randint(0, n)}, {n}, {x})", n), 3),
            (lambda: (f"{name}.set({r.randrange(n)}, {x})", n) if n else (name, n), 3),
            (lambda: (f"bump({name}, {r.randrange(n)})", n) if n else (name, n), 2),
            (lambda: (f"twice({name}, {r.randrange(n)})", n) if n else (name, n), 2),
            (lambda: (f"{name}.push({x})", n + 1), 2),
            (lambda: self.grow(name, n), 2),
            (lambda: self.slice(name, n), 1),
            (lambda: (f"{name}.append({other})", n + m), 1),
            (lambda: (f"pick({name}, {other}, {str(r.random() < 0.5).lower()})", min(n, m)), 2),
            (lambda: (name, n), 2),
            (lambda: (f"first_set({name}, {x})", n), 1),
            (lambda: (f"(fn() {{ {name} }})()", n), 1),
            (lambda: self.sized("array.generate({k}, fn(i) {{ i + " + str(x) + " }})"), 2),
            (lambda: (f"unbox(box_set(boxed({name}), {r.randint(0, n)}, {x}))", n), 2),
            (lambda: (f"box_fill(boxed({name}), {r.randint(0, n)}, {n}, {x}).arr", n), 2),
            (lambda: (f"unbox(box_bump(boxed({name})))", n), 1),
            (lambda: (f"pair_set({name}, {r.randint(0, n)}, {x}).0", n), 2),
            (lambda: (f"swap_pair({name}, {other}).1", n), 1),
            (lambda: (f"box_pair(boxed({name})).1", n), 1),
        ] + ([
            (lambda: self.from_box(), 4),
        ] if self.boxes else [])
        pick = r.choices([c for c, _ in choices], weights=[w for _, w in choices])[0]
        return pick()

    def from_box(self):
        r = self.rng
        b, n = r.choice(self.boxes)
        x = r.randint(-9, 99)
        return r.choice([
            (f"unbox(box_set({b}, {r.randint(0, n)}, {x}))", n),
            (f"box_fill({b}, 0, {n}, {x}).arr", n),
            (f"{b}.arr", n),
            (f"{{ ..{b}, n: {x} }}.arr", n),
            (f"box_pair({b}).0.arr", n),
            (f"box_pair(box_set({b}, 0, {x})).1", n),
        ])

    def sized(self, template):
        k = self.rng.randint(0, 70)
        return (template.format(k=k), k)

    def grow(self, name, n):
        k = self.rng.randint(0, 40)
        return (f"grow({name}, {k})", n + k)

    def slice(self, name, n):
        a = self.rng.randint(0, n)
        b = self.rng.randint(a, n)
        return (f"{name}.slice({a}, {b})", b - a)

    def tuple_statement(self):
        r = self.rng
        k = len(self.lines)
        name, n = self.var()
        other, m = self.var()
        if r.random() < 0.4:
            n = r.randint(0, 9)
            name = f"array.generate({n}, fn(i) {{ i * 5 }})"
        roll = r.random()
        if roll < 0.3:
            self.lines.append(f"    let p{k} = ({name}, {other})")
            self.pairs.append((f"p{k}", n, m))
        elif roll < 0.55 and self.pairs:
            p, pn, pm = r.choice(self.pairs)
            self.lines.append(f"    let (t{k}, u{k}) = {p}")
            self.vars.append((f"t{k}", pn))
            self.vars.append((f"u{k}", pm))
        elif roll < 0.8:
            steps = r.randint(0, 4)
            items = r.choice([f"list.range(0, {steps})", f"array.generate({steps}, fn(i) {{ i }})"])
            self.lines.append(
                f"    let (t{k}, u{k}) = {items}.fold(({name}, {other}), fn(st, x) {{\n"
                f"        let (a, b) = st\n"
                f"        (a.push(x), b)\n"
                f"    }})"
            )
            self.vars.append((f"t{k}", n + steps))
            self.vars.append((f"u{k}", m))
        else:
            self.lines.append(f"    let w{k} = {name}")
            self.lines.append(f"    let (t{k}, u{k}) = (w{k}, w{k})")
            self.vars.append((f"t{k}", n))
            self.vars.append((f"u{k}", n))

    def capture_statement(self):
        r = self.rng
        k = len(self.lines)
        name, n = self.var()
        roll = r.random()
        if roll < 0.3:
            self.lines.append(f"    let a{k} = {name}")
            self.vars.append((f"a{k}", n))
        elif roll < 0.7:
            body = r.choice([f"acc + x * {name}.length()", f"acc + {name}.get(x).unwrap_or(1)", f"acc + {name}.push(x).length()"])
            self.lines.append(f"    let c{k} = array.generate({r.randint(0, 4)}, fn(i) {{ i }}).fold(0, fn(acc, x) {{ {body} }})")
            self.lines.append(f"    io.println(c{k})")
        else:
            self.lines.append(f"    let f{k} = fn(acc, x) {{ acc + x + {name}.length() }}")
            self.lines.append(f"    let c{k} = list.range(0, {r.randint(0, 3)}).fold(0, f{k}) + array.generate(2, fn(i) {{ i }}).fold(0, f{k})")
            self.lines.append(f"    io.println(c{k})")

    def escape_statement(self):
        r = self.rng
        k = len(self.lines)
        name, n = self.var()
        roll = r.random()
        if roll < 0.3:
            self.lines.append(f"    let (e{k}, held) = hold_and_return({name}, held)")
            self.vars.append((f"e{k}", n))
        elif roll < 0.7:
            size = r.randint(0, 70)
            self.lines.append(f"    let (e{k}, held) = fresh_and_held({size}, held)")
            self.vars.append((f"e{k}", size))
        else:
            self.lines.append(f"    let later = [fn() {{ sum({name}) }}, ..later]")

    def statement(self):
        r = self.rng
        if r.random() < 0.15:
            self.tuple_statement()
            return
        if r.random() < 0.15:
            self.capture_statement()
            return
        if r.random() < 0.12:
            self.escape_statement()
            return
        roll = r.random()
        if roll < 0.12:
            name, _ = self.var()
            self.lines.append(f"    let held = store({name}, held)")
        elif roll < 0.24:
            name, n = self.var()
            b = f"b{len(self.lines)}"
            x = r.randint(-9, 99)
            if self.boxes and r.random() < 0.15:
                old, n = r.choice(self.boxes)
                self.lines.append(f"    let kept_boxes = [{old}, ..kept_boxes]")
                src = f"{{ ..{old}, n: {x} }}"
            elif self.boxes and r.random() < 0.5:
                old, n = r.choice(self.boxes)
                src = r.choice([f"box_set({old}, {r.randint(0, n)}, {x})", f"{{ ..{old}, n: {x} }}", old, f"box_bump({old})"])
            else:
                src = r.choice([f"boxed({name})", f"box_fill(boxed({name}), 0, {n}, {x})"])
            self.lines.append(f"    let {b} = {src}")
            self.boxes.append((b, n))
        elif roll < 0.30:
            name, n = self.var()
            other, m = self.var()
            k = len(self.lines)
            if r.random() < 0.5:
                self.lines.append(f"    let (t{k}, u{k}) = dup({name})")
                self.vars.append((f"t{k}", n))
                self.vars.append((f"u{k}", n))
            else:
                self.lines.append(f"    let (t{k}, u{k}) = swap_pair({name}, {other})")
                self.vars.append((f"t{k}", m))
                self.vars.append((f"u{k}", n))
        elif roll < 0.33:
            name, n = self.var()
            h = f"h{len(self.lines)}"
            self.lines.append(f"    let {h} = {{ items: {name} }}")
            self.holds.append((h, n))
        elif roll < 0.35 and self.holds:
            h, n = r.choice(self.holds)
            v = self.new_name()
            self.lines.append(f"    let {v} = {h}.items")
            self.vars.append((v, n))
        elif roll < 0.37 and self.boxes:
            b, _ = r.choice(self.boxes)
            self.lines.append(f"    let held = keep_box({b}, held)")
        else:
            text, n = self.expr()
            if n is None:
                n = "?"
            v = self.new_name()
            self.lines.append(f"    let {v} = {text}")
            self.vars.append((v, n if isinstance(n, int) else 0))
            if not isinstance(n, int):
                self.lines.append(f"    io.println({v}.length())")
                self.unknown.append(v)

    def program(self):
        r = self.rng
        self.unknown = []
        self.boxes = []
        self.holds = []
        self.pairs = []
        self.lines = ["    let held: [array.Array(Int)] = []", "    let kept_boxes: [Box] = []", "    let later: [fn() -> Int] = []"]
        size = r.randint(0, 70)
        self.lines.append(f"    let v0 = array.generate({size}, fn(i) {{ i }})")
        self.vars = [("v0", size)]
        for _ in range(r.randint(3, 14)):
            self.statement()
        shown = [v for v, _ in self.vars if r.random() < 0.5]
        out = [f"    io.println({v}.to_list())" for v in shown]
        out += [f"    io.println(({b}.n, {b}.arr.to_list()))" for b, _ in self.boxes if r.random() < 0.6]
        out.append("    io.println(kept_boxes.map(fn(b) { b.n }))")
        out += [f"    io.println(peek({h}))" for h, _ in self.holds]
        out += [f"    io.println(({p}.0.to_list(), {p}.1.to_list()))" for p, _, _ in self.pairs if r.random() < 0.6]
        out.append("    io.println(held.map(fn(a) { a.to_list() }))")
        out.append("    io.println(later.map(fn(f) { f() }))")
        body = "\n".join(self.lines + out)
        return PRELUDE + "pub fn main() {\n" + body + "\n}\n"


def run(src, owned, workdir, i):
    path = os.path.join(workdir, f"p{i}.tody")
    exe = os.path.join(workdir, f"p{i}-{owned}")
    with open(path, "w") as f:
        f.write(src)
    env = dict(os.environ, TODY_ARRAY_OWNED=owned)
    b = subprocess.run([os.path.join(ROOT, "tody"), "build", path, "-o", exe], env=env,
                       capture_output=True, text=True)
    if b.returncode != 0:
        return ("build failed", b.stdout + b.stderr)
    p = subprocess.run([exe], capture_output=True, text=True, timeout=60)
    return (p.returncode, p.stdout + p.stderr)


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    rng = random.Random(seed)
    workdir = tempfile.mkdtemp(prefix="owned-fuzz-")
    bad = 0
    for i in range(count):
        src = Gen(rng).program()
        on = run(src, "1", workdir, i)
        off = run(src, "0", workdir, i)
        if on != off or on[0] == "build failed":
            bad += 1
            keep = os.path.join(workdir, f"p{i}.tody")
            print(f"MISMATCH {keep}" if on != off else f"BUILD FAILED {keep}\n{on[1]}")
            if on != off:
                print(f"  owned:   {on[1][:400]!r}")
                print(f"  copying: {off[1][:400]!r}")
    print(f"owned-fuzz: {count} programs from seed {seed}: {count - bad} agree, {bad} differ")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
