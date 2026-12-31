"""Have a language model write test programs; the machine judges them.

    python3 -I scripts/ref/llm_programs.py --mode tricky|adversarial --count N --out DIR [--focus TEXT]

The model only writes programs. It never states what a program prints: expected behaviour comes
from scripts/ref/difftest.py (reference interpreter, safe and unsafe builds). In `adversarial`
mode the model tries to get an ill-typed program past the checker; if `tody` accepts one and
the reference interpreter gets stuck running it, that is a confirmed soundness hole, with no
false positives. Uses the `claude` CLI (`claude -p`).
"""

import argparse
import concurrent.futures
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

COMMON = """You are testing the compiler of Tody, a small statically typed functional language.
The language specification follows; it is the only authority. Write ONE complete Tody program
(a single file with `pub fn main()`), as plain source inside one ```tody fenced block, and
nothing else after the block.

Rules for the program:
- Use only std/io, std/list, std/option, std/result, std/string and std/math. No files,
  processes, Dict, randomness or time.
- Print results with io.println. Keep it under 120 lines and make it terminate quickly.
- Do not write comments, and do not say what the program prints.
"""

MODES = {
    "tricky": """Goal: a VALID program that exercises corners where a compiler is likely to be
wrong: evaluation order (left to right, observable through printing inside arguments),
shadowing, closures capturing shadowed names, nested and guarded patterns, or-patterns,
multi-value case, list patterns with rest, record update and open records, tuple indexing,
`?` on Option and Result, integer division and remainder of negative numbers, big integers,
string escapes and interpolation with nested expressions, Float formatting, recursion and
higher-order functions, generic functions inferred without annotations.
""",
    "adversarial": """Goal: a program that SHOULD be rejected by a sound type checker but might be
accepted by a buggy one: try to make a value of one type flow where another type is expected
(through inference without annotations, generic functions, open records, record update,
shadowing, method-call resolution, constants, `?`, pattern matching, recursion through several
functions, lambdas stored in records or lists). The program must still look plausible and be
syntactically valid. Use the value in a way that would go wrong at run time if the checker let
it through (arithmetic on it, field access, pattern matching on it).
""",
}


def spec():
    with open(os.path.join(ROOT, "SPEC.md"), encoding="utf-8") as f:
        return f.read()


def ask(prompt, timeout):
    p = subprocess.run(["claude", "-p", prompt], capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip()[:300])
    m = re.search(r"```tody\n(.*?)```", p.stdout, re.S)
    if not m:
        raise RuntimeError("no ```tody block in the answer")
    return m.group(1)


def strip_comments(src):
    out = []
    for line in src.splitlines():
        if line.strip().startswith("//"):
            continue
        out.append(line)
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=sorted(MODES), default="tricky")
    ap.add_argument("--count", type=int, default=5)
    ap.add_argument("--out", required=True)
    ap.add_argument("--focus", default="", help="an extra instruction, e.g. a feature to target")
    ap.add_argument("-j", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    base = COMMON + MODES[args.mode]
    if args.focus:
        base += f"\nFocus: {args.focus}\n"

    def one(i):
        prompt = base + f"\nVariation {i}: pick a different angle from other variations.\n\n" + spec()
        try:
            src = strip_comments(ask(prompt, args.timeout))
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            return i, None, str(e)
        path = os.path.join(args.out, f"llm_{args.mode}_{i}.tody")
        with open(path, "w", encoding="utf-8") as f:
            f.write(src)
        return i, path, None

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.j) as pool:
        for i, path, err in pool.map(one, range(1, args.count + 1)):
            print(f"{i}: {path or 'failed: ' + err}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
