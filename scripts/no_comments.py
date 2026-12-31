#!/usr/bin/env python3
"""Fail on any comment in .tody, Chez .ss or .c sources: tody code has none.

  no_comments.py [paths...]   default: src std runtime tests bench examples web

Test markers (`// OUTPUT:` and friends, scripts/test.sh) are expectations, not comments.
"""
import os
import re
import sys

MARKER = re.compile(r"// (OUTPUT|WARN|ERROR|EXIT):")
EXTS = (".tody", ".ss", ".c")


def skip_string(src, i, quote, escapes=True):
    j = i + 1
    while j < len(src) and src[j] != quote:
        j += 2 if escapes and src[j] == "\\" else 1
    return j + 1


def line_comment(src, i):
    j = src.find("\n", i)
    return len(src) if j < 0 else j


def comments_tody(src):
    i, n = 0, len(src)
    while i < n:
        if src.startswith("//", i):
            j = line_comment(src, i)
            if not MARKER.match(src, i):
                yield i
            i = j
        elif src[i] in '"`':
            i = skip_string(src, i, src[i], escapes=src[i] == '"')
        else:
            i += 1


def comments_scheme(src):
    i, n = 0, len(src)
    while i < n:
        if src[i] == ";" or src.startswith("#|", i) or src.startswith("#;", i):
            yield i
            i = line_comment(src, i)
        elif src.startswith("#\\", i):
            i += 3
        elif src[i] == '"':
            i = skip_string(src, i, '"')
        else:
            i += 1


def comments_c(src):
    i, n = 0, len(src)
    while i < n:
        if src.startswith("//", i) or src.startswith("/*", i):
            yield i
            i = line_comment(src, i)
        elif src[i] in "\"'":
            i = skip_string(src, i, src[i])
        else:
            i += 1


def comments(path, src):
    if path.endswith(".ss"):
        return comments_scheme(src)
    if path.endswith(".c"):
        return comments_c(src)
    return comments_tody(src)


def source_files(paths):
    for p in paths:
        if os.path.isfile(p):
            yield p
            continue
        for root, dirs, files in os.walk(p):
            dirs[:] = [d for d in dirs if not d.startswith((".", "_"))]
            yield from (os.path.join(root, f) for f in files if f.endswith(EXTS))


def main(args):
    found = 0
    for f in sorted(source_files(args or ["src", "std", "runtime", "tests", "bench", "examples", "web"])):
        with open(f, encoding="utf-8") as fh:
            src = fh.read()
        for i in comments(f, src):
            line = src[i:line_comment(src, i)].strip()
            print(f"{f}:{src.count(chr(10), 0, i) + 1}: {line}")
            found += 1
    if found:
        print(f"\n{found} comment(s): tody code has none. Say it with names, tests or docs.", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
