#!/usr/bin/env python3
"""Are We Fast Yet: Tody against the official C++, Java and Lua implementations.

  awfy.py [--only Bounce,CD] [--langs tody,cpp,java,lua] [--iterations N] [--quick] [--report DIR]

The official sources are fetched once, at AWFY_COMMIT, into build/awfy/src; the Tody ports are in
bench/awfy/tody. Every implementation runs the same harness protocol (`Harness NAME ITERATIONS
INNER`, one `runtime: Nus` line per iteration, nonzero exit if verification fails). As in AWFY,
the reported time is the mean of the iterations after warm-up: the first half of each run is
discarded. Peak RSS is that of the whole process. --quick runs each benchmark twice at the smallest
inner size it can verify, for checking that everything builds and verifies.
--report DIR writes DIR/RESULTS.md and DIR/results.html (charts, from scripts/awfy_report.html).
"""
import argparse
import datetime
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, "build", "awfy")
UPSTREAM = os.path.join(WORK, "src")
BIN = os.path.join(WORK, "bin")
AWFY_REPO = "https://github.com/smarr/are-we-fast-yet"
AWFY_COMMIT = "74306fec151070fd07157cefeacf19e7e0bcdc89"

BENCHMARKS = [
    ("DeltaBlue", 12000),
    ("Richards", 100),
    ("Json", 100),
    ("CD", 250),
    ("Havlak", 1500),
    ("Bounce", 1500),
    ("List", 1500),
    ("Mandelbrot", 500),
    ("NBody", 250000),
    ("Permute", 1000),
    ("Queens", 1000),
    ("Sieve", 3000),
    ("Storage", 1000),
    ("Towers", 600),
]

QUICK_INNER = {"CD": 2}

ITERATIONS = {"tody": 30, "cpp": 30, "java": 100, "lua": 10}
NAMES = {"tody": "Tody", "cpp": "C++", "java": "Java", "lua": "Lua"}
CPP_SOURCES = ["harness.cpp", "deltablue.cpp", "memory/object_tracker.cpp", "richards.cpp"]
CPP_FLAGS = ["-O3", "-flto", "-march=native", "-ffp-contract=off", "-std=c++17"]
RUNTIME = re.compile(rb"iterations=1 runtime: (\d+)us")


def fetch():
    if os.path.exists(os.path.join(UPSTREAM, ".awfy-commit")):
        if open(os.path.join(UPSTREAM, ".awfy-commit")).read().strip() == AWFY_COMMIT:
            return
    shutil.rmtree(UPSTREAM, ignore_errors=True)
    os.makedirs(UPSTREAM)
    git = lambda *a: subprocess.run(["git", *a], cwd=UPSTREAM, check=True, capture_output=True)
    git("init", "-q")
    git("fetch", "-q", "--depth", "1", AWFY_REPO, AWFY_COMMIT)
    git("checkout", "-q", "FETCH_HEAD")
    with open(os.path.join(UPSTREAM, ".awfy-commit"), "w") as f:
        f.write(AWFY_COMMIT + "\n")


def java_bin(tool):
    home = os.environ.get("JAVA_HOME")
    candidates = ([os.path.join(home, "bin", tool)] if home else []) + [
        shutil.which(tool) or "", f"/opt/homebrew/opt/openjdk/bin/{tool}", f"/usr/local/opt/openjdk/bin/{tool}"]
    for c in candidates:
        if c and os.path.exists(c) and subprocess.run([c, "-version"], capture_output=True).returncode == 0:
            return c
    return None


def tool(lang):
    if lang == "tody":
        return os.path.join(ROOT, "tody")
    if lang == "cpp":
        return shutil.which(os.environ.get("CXX", "clang++"))
    if lang == "java":
        return java_bin("javac") and java_bin("java")
    return shutil.which("lua")


def build(lang):
    os.makedirs(BIN, exist_ok=True)
    if lang == "tody":
        exe = os.path.join(BIN, "tody-harness")
        subprocess.run([tool("tody"), "build", os.path.join(ROOT, "bench", "awfy", "tody", "harness.tody"), "-o", exe],
                       check=True)
        return [exe], None
    if lang == "cpp":
        src = os.path.join(UPSTREAM, "benchmarks", "C++", "src")
        exe = os.path.join(BIN, "cpp-harness")
        subprocess.run([tool("cpp"), *CPP_FLAGS, *[os.path.join(src, s) for s in CPP_SOURCES], "-o", exe], check=True)
        return [exe], None
    if lang == "java":
        src = os.path.join(UPSTREAM, "benchmarks", "Java", "src")
        classes = os.path.join(BIN, "java-classes")
        shutil.rmtree(classes, ignore_errors=True)
        files = [os.path.join(d, f) for d, _, fs in os.walk(src) for f in fs if f.endswith(".java")]
        subprocess.run([java_bin("javac"), "-d", classes, *files], check=True)
        return [java_bin("java"), "-cp", classes, "Harness"], None
    return [tool("lua"), "harness.lua"], os.path.join(UPSTREAM, "benchmarks", "Lua")


def run(cmd, cwd, name, iterations, inner):
    start = time.perf_counter()
    p = subprocess.Popen([*cmd, name, str(iterations), str(inner)], cwd=cwd, stdout=subprocess.PIPE)
    out = p.stdout.read()
    _, status, usage = os.wait4(p.pid, 0)
    wall = time.perf_counter() - start
    code = os.waitstatus_to_exitcode(status)
    times = [int(t) for t in RUNTIME.findall(out)]
    if code != 0 or len(times) != iterations:
        sys.stderr.write(out.decode(errors="replace"))
        sys.exit(f"{' '.join(cmd)} {name} {iterations} {inner}: exit {code}, {len(times)} of {iterations} iterations")
    scale = 1 if platform.system() == "Darwin" else 1024
    return times, usage.ru_maxrss * scale, wall


def steady_ms(times):
    rest = times[len(times) // 2:]
    return sum(rest) / len(rest) / 1000


def tool_version(cmd):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return (out.stdout or out.stderr).strip().splitlines()[0]
    except (OSError, subprocess.CalledProcessError, IndexError, TypeError):
        return ""


def versions(langs):
    out = []
    if "tody" in langs:
        chez = next((c for c in ["scheme", "chez", "chezscheme"] if shutil.which(c)), None)
        out.append("Tody on Chez Scheme " + (tool_version([chez, "--version"]) if chez else ""))
    if "cpp" in langs:
        out.append(tool_version([tool("cpp"), "--version"]))
    if "java" in langs:
        out.append(tool_version([java_bin("java"), "-version"]))
    if "lua" in langs:
        out.append(tool_version([tool("lua"), "-v"]).split("  Copyright")[0])
    return [v.strip() for v in out if v.strip()]


def machine():
    system = {"Darwin": "macOS", "Linux": "Linux"}.get(platform.system(), platform.system())
    return f"{system} {platform.machine()}"


def geomean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float("nan")


def fmt_ms(x):
    return f"{x:,.0f}" if x >= 100 else f"{x:.1f}" if x >= 10 else f"{x:.2f}"


def write_report(outdir, langs, results, iterations):
    rows = []
    for name, inner in BENCHMARKS:
        if not all((name, l) in results for l in langs):
            continue
        row = {"benchmark": name, "inner": inner}
        for l in langs:
            ms, rss = results[(name, l)]
            row[l] = {"time_ms": round(ms, 3), "rss_mb": round(rss / 2**20, 1)}
        rows.append(row)
    report = {
        "date": datetime.date.today().isoformat(),
        "machine": machine(),
        "versions": versions(langs),
        "commit": AWFY_COMMIT,
        "iterations": {l: iterations[l] for l in langs},
        "langs": langs,
        "results": rows,
    }
    os.makedirs(outdir, exist_ok=True)
    template = open(os.path.join(ROOT, "scripts", "awfy_report.html")).read()
    with open(os.path.join(outdir, "results.html"), "w") as f:
        f.write(template.replace("/*REPORT*/null", json.dumps(report)))
    its = ", ".join(f"{NAMES[l]} {iterations[l]}" for l in langs)
    lines = [
        "# Are We Fast Yet results",
        "",
        f"Measured {report['date']} on {report['machine']} by `python3 scripts/awfy.py --report bench/awfy`,",
        "with:",
        "",
        *[f"- {v}" for v in report["versions"]],
        "",
        "The C++, Java and Lua programs are the official AWFY implementations at commit",
        f"`{AWFY_COMMIT[:7]}`; the Tody ports are in `tody/` (see `README.md`).",
        "",
        "Time is milliseconds per iteration at the standard inner size: the mean of the second half of",
        "the iterations, the first half being warm-up. Memory is the peak RSS of the whole process.",
        f"Iterations per run: {its}. Lower is better in every column.",
        "Charts: `results.html` in this directory.",
        "",
        "| benchmark | inner | " + " | ".join(f"{NAMES[l]} ms | {NAMES[l]} MB" for l in langs) + " |",
        "|---|---:|" + "---:|---:|" * len(langs),
    ]
    for r in rows:
        cells = " | ".join(f"{fmt_ms(r[l]['time_ms'])} | {r[l]['rss_mb']}" for l in langs)
        lines.append(f"| {r['benchmark']} | {r['inner']:,} | {cells} |")
    lines.append("")
    for base in [b for b in ["java", "cpp"] if b in langs]:
        for l in langs:
            if l == base:
                continue
            t = geomean([r[l]["time_ms"] / r[base]["time_ms"] for r in rows])
            m = geomean([r[l]["rss_mb"] / r[base]["rss_mb"] for r in rows])
            lines.append(f"Geometric mean of {NAMES[l]} / {NAMES[base]}: time {t:.2f}x, peak RSS {m:.2f}x.  ")
    with open(os.path.join(outdir, "RESULTS.md"), "w") as f:
        f.write("\n".join(lines).rstrip() + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--langs", default="tody,cpp,java,lua")
    ap.add_argument("--iterations", type=int, default=0)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--report", default="")
    args = ap.parse_args()

    langs = []
    for l in args.langs.split(","):
        if tool(l):
            langs.append(l)
        else:
            print(f"skipping {l}: toolchain not found", file=sys.stderr)
    iterations = {l: 2 if args.quick else args.iterations or ITERATIONS[l] for l in langs}
    names = [(n, i) for n, i in BENCHMARKS if not args.only or n in args.only.split(",")]
    if any(l != "tody" for l in langs):
        fetch()
    cmds = {l: build(l) for l in langs}
    results = {}
    for name, inner in names:
        inner = QUICK_INNER.get(name, 1) if args.quick else inner
        cells = []
        for l in langs:
            cmd, cwd = cmds[l]
            times, rss, _ = run(cmd, cwd, name, iterations[l], inner)
            results[(name, l)] = (steady_ms(times), rss)
            cells.append(f"{l} {fmt_ms(steady_ms(times)):>8}ms {rss / 2**20:7.1f}MB")
        print(f"{name:11} {inner:>7}  {'  '.join(cells)}", flush=True)
    for base in [b for b in ["java", "cpp"] if b in langs and not args.quick]:
        for l in langs:
            if l == base:
                continue
            pairs = [(results[(n, l)], results[(n, base)]) for n, _ in names]
            print(f"geomean {l} / {base}: time {geomean([a[0] / b[0] for a, b in pairs]):.2f}x"
                  f"  peak RSS {geomean([a[1] / b[1] for a, b in pairs]):.2f}x")
    if args.report and not args.quick:
        write_report(args.report, langs, results, iterations)


if __name__ == "__main__":
    main()
