#!/usr/bin/env python3
"""Check docs/std-surface.md against std/: every documented function exists, every public
function is documented, and each heading count equals its functions plus constants."""
import glob
import re
import sys

DOC = "docs/std-surface.md"
HEADING = re.compile(r"^#{3,4} ([a-z/0-9]+) \(\+?(\d+)")
PUB_FN = re.compile(r'^pub (?:extern (?:"[^"]*" )?)?fn ([a-z_0-9]+)', re.M)


def doc_sections(lines):
    sections, cur = [], None
    for n, line in enumerate(lines, 1):
        m = HEADING.match(line)
        if m:
            cur = {"module": m.group(1), "claim": int(m.group(2)), "line": n, "fns": set(), "consts": 0}
            sections.append(cur)
        elif re.match(r"^#{2,4} ", line):
            cur = None
        elif cur and line.startswith("| `"):
            for code in re.findall(r"`([^`]+)`", line.split(" | ")[0]):
                if code.startswith("const "):
                    cur["consts"] += 1
                elif not code.startswith("type "):
                    name = re.match(r"[a-z_][a-z_0-9]*", code)
                    if name:
                        cur["fns"].add(name.group(0))
    return sections


def source_fns(module):
    names = set()
    for f in [f"std/{module}.tody"] + glob.glob(f"std/{module}_*.tody"):
        try:
            names |= set(PUB_FN.findall(open(f, encoding="utf-8").read()))
        except FileNotFoundError:
            pass
    return names


def main():
    sections = doc_sections(open(DOC, encoding="utf-8").read().split("\n"))
    problems, documented = [], {}
    for s in sections:
        count = len(s["fns"]) + s["consts"]
        if count != s["claim"]:
            problems.append(f"{DOC}:{s['line']}: {s['module']} says {s['claim']}, the table has {count}")
        documented.setdefault(s["module"], set()).update(s["fns"])
    for module, names in documented.items():
        src = source_fns(module)
        for name in sorted(names - src):
            problems.append(f"{DOC}: {module}.{name} is documented but std/ has no such public function")
        for name in sorted(src - names):
            problems.append(f"{DOC}: {module}.{name} is public in std/ but not documented")
    for p in problems:
        print(p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
