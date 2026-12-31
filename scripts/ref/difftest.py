"""Differential test: compiled Tody against the reference interpreter.

    python3 -I scripts/ref/difftest.py [-j N] [--keep DIR] FILE_OR_DIR...

For every program that `tody check` accepts, compares three runs:

    ref     scripts/ref/interp.py on `tody expand --core-json`
    unsafe  the program built as usual (Chez optimize-level 3)
    safe    the program built with TODY_CHEZ_OPT=2, where Chez checks every primitive

Verdicts:
    agree         all three print the same stdout, stderr and exit code
    STUCK         the reference interpreter hit a type error: the checker accepted a wrong program
    SAFE-TRAP     the safe build raised a Chez error the unsafe build skips
    MISMATCH      the runs disagree
    rejected      `tody` refused the program (nothing to compare)
    skipped       the program uses something the reference interpreter does not model, or ran too long

A file may carry an expected output (`// OUTPUT:` lines, as in the test suite); it is then a fourth
party, and a run that differs from it is a MISMATCH too.

Exit code 1 when any STUCK, SAFE-TRAP or MISMATCH is found.
"""

import argparse
import concurrent.futures
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INTERP = os.path.join(ROOT, "scripts", "ref", "interp.py")
STUCK_EXIT, UNSUPPORTED_EXIT, LIMIT_EXIT, INTERNAL_EXIT = 100, 101, 102, 103
BAD = ("STUCK", "SAFE-TRAP", "MISMATCH")


def tody_bin():
    return os.environ.get("TODY", os.path.join(ROOT, "tody"))


def run(cmd, timeout, env=None, stdin=None):
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, env=env, stdin=stdin)
        return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return None, "", "timeout"


def expected_output(path):
    lines = []
    found = False
    with open(path, encoding="utf-8") as f:
        for line in f:
            s = line.rstrip("\n")
            if s.startswith("// OUTPUT:"):
                found = True
                rest = s[len("// OUTPUT:"):]
                lines.append(rest[1:] if rest.startswith(" ") else rest)
            elif s.startswith("// ERROR:") or s.startswith("// WARN:"):
                return None
    return "\n".join(lines) + "\n" if found else None


def base_env(opt):
    env = dict(os.environ)
    env["TODY_HOME"] = ROOT
    env["TODY_CHEZ_OPT"] = opt
    return env


def ref_env(seed):
    env = base_env("3")
    env["REF_HASH_SEED"] = str(seed)
    return env


def build_and_run(path, work, opt, timeout, stdin):
    exe = os.path.join(work, f"prog{opt}")
    rc, out, err = run([tody_bin(), "build", path, "-o", exe], timeout, base_env(opt))
    if rc != 0:
        return ("build-failed", out + err)
    return run([exe], timeout, base_env(opt), stdin)


def safe_trap(result):
    return result[0] == 70 and "tody: internal error" in result[2]


def judge(path, args):
    work = tempfile.mkdtemp(prefix="difftest-")
    try:
        core = os.path.join(work, "core.json")
        rc, out, err = run([tody_bin(), "expand", "--core-json", path], args.timeout, base_env("3"))
        if rc != 0:
            return path, "rejected", (out + err).strip().splitlines()[:3]
        with open(core, "w", encoding="utf-8") as f:
            f.write(out)
        stdin = subprocess.DEVNULL
        ref = run([sys.executable, "-I", INTERP, core], args.timeout * 4, ref_env(0), stdin)
        if ref[0] not in (None, LIMIT_EXIT, UNSUPPORTED_EXIT) and '"tody_dict:' in out:
            again = run([sys.executable, "-I", INTERP, core], args.timeout * 4, ref_env(1), stdin)
            if again != ref:
                return path, "skipped", ["output depends on the undefined iteration order of a Dict"]
        if ref[0] is None or ref[0] == LIMIT_EXIT:
            return path, "skipped", ["reference interpreter: " + (ref[2].strip() or "timeout")]
        if ref[0] == UNSUPPORTED_EXIT:
            return path, "skipped", [ref[2].strip().splitlines()[-1]]
        unsafe = build_and_run(path, work, "3", args.timeout, stdin)
        safe = build_and_run(path, work, "2", args.timeout, stdin)
        if unsafe[0] == "build-failed" or safe[0] == "build-failed":
            return path, "MISMATCH", ["expand --core-json accepted the program but build failed",
                                      str(unsafe[1] if unsafe[0] == "build-failed" else safe[1])[:400]]
        detail = []
        verdict = "agree"
        if ref[0] == STUCK_EXIT:
            verdict = "STUCK"
            detail.append(ref[2].strip().splitlines()[-1])
        elif safe_trap(safe) and not safe_trap(unsafe):
            verdict = "SAFE-TRAP"
            detail.append(safe[2].strip()[:400])
        else:
            parties = [("ref", ref), ("unsafe", unsafe), ("safe", safe)]
            want = expected_output(path) if args.markers else None
            if want is not None:
                parties.append(("expected", (None, want, None)))
            for name, r in parties[1:]:
                diffs = describe(parties[0], (name, r))
                if diffs:
                    verdict = "MISMATCH"
                    detail.extend(diffs)
        if verdict in BAD and args.keep:
            keep(args.keep, path, core, [("ref", ref), ("unsafe", unsafe), ("safe", safe)])
        return path, verdict, detail
    finally:
        shutil.rmtree(work, ignore_errors=True)


def describe(a, b):
    (an, (ac, ao, ae)), (bn, (bc, bo, be)) = a, b
    out = []
    if bc is None and be is None:
        # As in scripts/test.sh: `// OUTPUT:` markers cannot say whether the last line ends in a newline.
        want = bo.rstrip("\n")
        if want not in ((ao + ae).rstrip("\n"), ao.rstrip("\n")):
            out.append(f"stdout of {an} differs from {bn}:\n{snippet(ao, bo)}")
        return out
    if ac != bc:
        out.append(f"exit {an}={ac} {bn}={bc}")
    if ao != bo:
        out.append(f"stdout {an} vs {bn}:\n{snippet(ao, bo)}")
    if ae != be:
        out.append(f"stderr {an} vs {bn}:\n{snippet(ae, be)}")
    return out


def snippet(x, y):
    xl, yl = x.splitlines(), y.splitlines()
    for i in range(max(len(xl), len(yl))):
        a = xl[i] if i < len(xl) else "<missing>"
        b = yl[i] if i < len(yl) else "<missing>"
        if a != b:
            return f"    line {i + 1}:\n      - {a[:300]}\n      + {b[:300]}"
    return "    (trailing newline differs)"


def keep(dest, path, core, results):
    h = hashlib.sha1(path.encode()).hexdigest()[:8]
    d = os.path.join(dest, f"{os.path.basename(path)}-{h}")
    os.makedirs(d, exist_ok=True)
    shutil.copy(path, d)
    shutil.copy(core, d)
    for name, (code, out, err) in results:
        with open(os.path.join(d, f"{name}.txt"), "w", encoding="utf-8") as f:
            f.write(f"exit {code}\n--- stdout\n{out}\n--- stderr\n{err}\n")


def collect(targets):
    files = []
    for t in targets:
        if os.path.isdir(t):
            for name in sorted(os.listdir(t)):
                if name.endswith(".tody"):
                    files.append(os.path.join(t, name))
        else:
            files.append(t)
    return files


def has_main(path):
    with open(path, encoding="utf-8") as f:
        return "fn main()" in f.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("targets", nargs="+")
    ap.add_argument("-j", type=int, default=min(4, os.cpu_count() or 4),
                    help="programs judged at once (default 4)")
    ap.add_argument("--keep", help="copy every failing program and its three runs here")
    ap.add_argument("--timeout", type=int, default=30)
    ap.add_argument("--no-markers", dest="markers", action="store_false",
                    help="ignore // OUTPUT: markers")
    ap.add_argument("--quiet", action="store_true", help="list only failures")
    args = ap.parse_args()
    files = [f for f in collect(args.targets) if has_main(f)]
    counts = {}
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.j) as pool:
        for path, verdict, detail in pool.map(lambda p: judge(p, args), files):
            counts[verdict] = counts.get(verdict, 0) + 1
            rel = os.path.relpath(path, ROOT) if os.path.abspath(path).startswith(ROOT + os.sep) else path
            if verdict in BAD:
                bad += 1
                print(f"{verdict:9} {rel}")
                for d in detail:
                    print("          " + d.replace("\n", "\n          "))
            elif not args.quiet:
                print(f"{verdict:9} {rel}" + (f"  ({detail[0]})" if detail else ""))
    summary = ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
    print(f"difftest: {len(files)} programs: {summary}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
