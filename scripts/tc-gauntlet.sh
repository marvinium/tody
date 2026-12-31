#!/bin/sh
# tc-gauntlet.sh — type-checker adversarial sentinel. Chains the
# type-checking regression defences into one gate; any red blocks.
#
#   1. build.sh + fixpoint.sh               self-host fixpoint
#   2. negative-corpus gate                 every `// ERROR:` file must be
#                                           REJECTED by `tody build`, with each
#                                           asserted substring in the build log
#   3. tc_adv_* probe gate                  OUTPUT probes build+run+match;
#                                           ERROR probes are rejected+match
#   4. check robustness gate                `tody check` on every tests/*.tody:
#                                           exit in {0,1} (segfault/abort=red),
#                                           20s wall limit (hang=red), 4 GiB RSS
#   5. check/emit AGREE gate                over the ERROR corpus + tc_adv
#                                           probes, `tody check` and
#                                           `tody emit` must agree on
#                                           accept/reject (two front-end env
#                                           builders: build_infer_base_disk vs
#                                           collect_transitive/build_infer_base)
#   6. safe-mode suite                      the whole test suite with programs
#                                           built at Chez optimize-level 2, so
#                                           every primitive checks its operands
#                                           (a type hole traps instead of
#                                           reading the wrong memory)
#   7. differential gate                    scripts/ref/difftest.py over the
#                                           corpus and DIFF_COUNT generated
#                                           programs (fixed seed DIFF_SEED):
#                                           reference interpreter, safe and
#                                           unsafe builds and expected output
#                                           must all agree (at most DIFF_JOBS
#                                           programs at once, default 4)
#
# After build.sh, the fixpoint runs in the background (it only touches its own
# tody.stageN files) while gates 2-5 run every (gate, file) job in parallel.
# Each job writes its verdict to $WORK/res/<gate>/<file>; the report is put
# together afterwards in file order, so the output does not depend on timing.
#
# known-fail whitelist: tests/tc_adv_known_*.tody hold SOUNDNESS holes — programs
# that SHOULD be rejected but the current build accepts. The gate asserts they
# still BUILD (exit 0) and REPORTs them without blocking; when one is fixed,
# rewrite it as a `// ERROR:` probe and drop the `known_` prefix to promote it.
#
# Usage: sh scripts/tc-gauntlet.sh [-j N]     (or JOBS=N; default: CPU count)
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
LIMIT_KB=4194304                       # 4 GiB RSS watchdog
TIME_LIMIT=20                          # per-file wall-clock limit (check gate)
WORK="${TMPDIR:-/tmp}/tc_gauntlet"
JOBS="${JOBS:-}"

nl='
'

# grun_deadline OUT SECS CMD... : run CMD with stdout/stderr→OUT(.err), a
# wall-clock deadline of SECS, and the 4 GiB RSS watchdog, polling every
# 0.1 s. Returns the command's code, or 124 (deadline) / 137 (RSS kill).
grun_deadline() {
    out="$1"; secs="$2"; shift 2
    "$@" >"$out" 2>"$out.err" &
    pid=$!
    ticks=0
    while kill -0 "$pid" 2>/dev/null; do
        rss=$(ps -o rss= -p "$pid" 2>/dev/null | tr -d ' ')
        if [ -n "$rss" ] && [ "$rss" -gt "$LIMIT_KB" ]; then
            kill -9 "$pid" 2>/dev/null; wait "$pid" 2>/dev/null
            echo "[killed >4GiB RSS]" >> "$out.err"; return 137
        fi
        if [ "$ticks" -ge $((secs * 10)) ]; then
            kill -9 "$pid" 2>/dev/null; wait "$pid" 2>/dev/null
            echo "[killed >${secs}s]" >> "$out.err"; return 124
        fi
        sleep 0.1; ticks=$((ticks + 1))
    done
    wait "$pid"
}

expected_output() { grep '^// OUTPUT:' "$1" | sed 's|^// OUTPUT: \{0,1\}||'; }

# reject_matches FILE LOG : print `miss: <text>` for every `// ERROR:`
# substring of FILE that the build log lacks; status 0 when none is missing.
# grun_deadline splits stdout ($LOG) from stderr ($LOG.err) and the compiler
# emits diagnostics on stderr, so match against BOTH streams.
reject_matches() {
    file="$1"; log="$2"; ok=1
    grep '^// ERROR:' "$file" | sed 's|^// ERROR: \{0,1\}||' | {
        while IFS= read -r e; do
            [ -z "$e" ] && continue
            cat "$log" "$log.err" 2>/dev/null | grep -qF -- "$e" \
                || { echo "miss: <$e>"; ok=0; }
        done
        [ "$ok" -eq 1 ]
    }
}

# ---- per-file jobs ----------------------------------------------------------
# Each prints its verdict: a first line `ok`, `red` or `known`, then the lines
# to show in the report.

# Gate 2. Uses `tody build` (not `check`): it is the authoritative reject path
# that the test suite uses.
job_neg() {
    f="$1"; name=$(basename "$f")
    grun_deadline "$WORK/neg_$name.log" 60 ./tody build "$f" -o "$WORK/neg_$name.bin"
    brc=$?
    if [ "$brc" -eq 0 ]; then
        printf 'red\n  RED  %s — build SUCCEEDED (expected rejection)\n' "$name"; return
    fi
    if [ "$brc" -ge 124 ]; then
        printf 'red\n  RED  %s — build crashed/hung (rc=%s)\n' "$name" "$brc"; return
    fi
    miss=$(reject_matches "$f" "$WORK/neg_$name.log")
    if [ -n "$miss" ]; then
        printf 'red\n  RED  %s — rejected but error text mismatch:\n' "$name"
        printf '%s\n' "$miss" | sed 's/^/       /'
    else
        echo ok
    fi
}

# Gate 3. An ERROR probe must be rejected with matching text (a known-fail one
# asserts the hole is still open: the build SUCCEEDS); an OUTPUT probe must
# build, run and print the expected output.
job_probe() {
    f="$1"; name=$(basename "$f" .tody)
    case "$name" in tc_adv_known_*) known=1 ;; *) known=0 ;; esac
    if grep -q '^// ERROR:' "$f"; then
        grun_deadline "$WORK/$name.log" 60 ./tody build "$f" -o "$WORK/$name.bin"
        brc=$?
        if [ "$known" -eq 1 ]; then
            if [ "$brc" -eq 0 ]; then printf 'known\n  %s: still open (builds; awaiting checker fix)\n' "$name"
            else printf 'known\n  %s: NOW REJECTED — promote to // ERROR: and drop known_ prefix\n' "$name"; fi
            return
        fi
        if [ "$brc" -eq 0 ]; then
            printf 'red\n  RED  %s — ERROR probe BUILT (soundness/leniency hole)\n' "$name"; return
        fi
        if [ "$brc" -ge 124 ]; then
            printf 'red\n  RED  %s — checker crashed/hung on reject path (rc=%s)\n' "$name" "$brc"; return
        fi
        miss=$(reject_matches "$f" "$WORK/$name.log")
        if [ -n "$miss" ]; then
            printf 'red\n  RED  %s — error text mismatch:\n' "$name"
            printf '%s\n' "$miss" | sed 's/^/       /'
        else
            echo ok
        fi
    else
        exp=$(expected_output "$f")
        grun_deadline "$WORK/$name.blog" 60 ./tody build "$f" -o "$WORK/$name.bin"
        if [ $? -ne 0 ]; then
            printf 'red\n  RED  %s — OUTPUT probe failed to build\n' "$name"
            cat "$WORK/$name.blog" "$WORK/$name.blog.err" 2>/dev/null | tail -3 | sed 's/^/       /'
            return
        fi
        grun_deadline "$WORK/$name.run" "$TIME_LIMIT" "$WORK/$name.bin"
        rrc=$?
        act=$(cat "$WORK/$name.run"); act="${act%$nl}"
        if [ "$rrc" -ge 124 ]; then printf 'red\n  RED  %s — run crashed/hung (rc=%s)\n' "$name" "$rrc"
        elif [ "$act" = "$exp" ]; then echo ok
        else printf 'red\n  RED  %s — output mismatch: exp=[%s] act=[%s]\n' "$name" "$exp" "$act"; fi
    fi
}

# Gate 4. `tody check` must never segfault, abort, hang, or blow memory on ANY
# corpus file — well-formed accept (0) or reject (1) only. This is the fuzz
# sentinel: malformed / adversarial probes exercise the front-end's crash surface.
job_check() {
    f="$1"; name=$(basename "$f")
    grun_deadline "$WORK/chk_$name.out" "$TIME_LIMIT" ./tody check "$f"
    crc=$?
    case "$crc" in
        0|1) echo ok ;;
        124) printf 'red\n  RED  %s — check HUNG (>%ss)\n' "$name" "$TIME_LIMIT" ;;
        137) printf 'red\n  RED  %s — check exceeded 4GiB RSS\n' "$name" ;;
        *)   printf 'red\n  RED  %s — check abnormal exit (rc=%s, likely crash)\n' "$name" "$crc"
             tail -2 "$WORK/chk_$name.out.err" | sed 's/^/       /' ;;
    esac
}

# Gate 5. `tody check` (build_infer_base_disk) and `tody emit`
# (collect_transitive + build_infer_base) route the SAME infer engine through
# two different import-env builders. They must agree on accept/reject for every
# ERROR-corpus + tc_adv file; a split means the two env paths diverge (the
# cross-module refine soundness surface). Scoped to these files because they are
# main-based and self-contained (files with `test {}` blocks, which only `check`
# expands, are left out of the list).
job_agree() {
    f="$1"; name=$(basename "$f")
    ./tody check "$f" >/dev/null 2>&1; cacc=$?     # 0 accept, nonzero reject
    ./tody emit "$f" >/dev/null 2>&1; iacc=$?
    if [ "$cacc" -eq 0 ] && [ "$iacc" -ne 0 ]; then
        printf 'red\n  RED  %s — check ACCEPTS but emit REJECTS\n' "$name"
    elif [ "$cacc" -ne 0 ] && [ "$iacc" -eq 0 ]; then
        printf 'red\n  RED  %s — check REJECTS but emit ACCEPTS\n' "$name"
    else
        echo ok
    fi
}

if [ "${TC_GAUNTLET_WORKER:-0}" = "1" ]; then
    gate="$1"; f="$2"
    "job_$gate" "$f" > "$WORK/res/$gate/$(basename "$f").tmp"
    mv "$WORK/res/$gate/$(basename "$f").tmp" "$WORK/res/$gate/$(basename "$f")"
    exit 0
fi

while [ $# -gt 0 ]; do
    case "$1" in
        -j*)    JOBS="${1#-j}"; [ -n "$JOBS" ] || { JOBS="$2"; shift; }; shift ;;
        --jobs) JOBS="$2"; shift 2 ;;
        *)      echo "usage: sh scripts/tc-gauntlet.sh [-j N]" >&2; exit 2 ;;
    esac
done
if [ -z "$JOBS" ]; then JOBS=$(nproc 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo 4); fi

rm -rf "$WORK"; mkdir -p "$WORK/res/neg" "$WORK/res/probe" "$WORK/res/check" "$WORK/res/agree"
fail=0

# ---- 1. rebuild + fixpoint (in the background) -----------------------------
echo "== 1/7 build.sh + fixpoint.sh =="
if ! bash build.sh >"$WORK/rebuild.log" 2>&1; then
    echo "FAIL  build.sh — compiler broken, cannot continue"
    tail -5 "$WORK/rebuild.log"; exit 1
fi
sh scripts/fixpoint.sh >"$WORK/fixpoint.log" 2>&1 &
fixpoint_pid=$!

# ---- 2-5. every (gate, file) job, in parallel ------------------------------
neg_files=$(grep -l '^// ERROR:' tests/*.tody)
probe_files=$(ls tests/tc_adv_*.tody 2>/dev/null)
check_files=$(ls tests/*.tody)
agree_files=$(for f in $neg_files $probe_files; do grep -q 'test {' "$f" || echo "$f"; done)

{
    for f in $neg_files; do echo "neg $f"; done
    for f in $probe_files; do echo "probe $f"; done
    for f in $check_files; do echo "check $f"; done
    for f in $agree_files; do echo "agree $f"; done
} > "$WORK/jobs"
WORK="$WORK" TIME_LIMIT="$TIME_LIMIT" TC_GAUNTLET_WORKER=1 \
    xargs -P "$JOBS" -L 1 sh "$0" < "$WORK/jobs"

# report GATE FILES... : print the gate's verdicts in file order; sets
# gate_total / gate_ok / gate_known and flags red ones.
report() {
    gate="$1"; shift
    gate_total=0; gate_ok=0; gate_known=""
    for f in "$@"; do
        gate_total=$((gate_total + 1))
        r="$WORK/res/$gate/$(basename "$f")"
        if [ ! -f "$r" ]; then
            echo "  RED  $(basename "$f") — no verdict (job died)"; fail=1; continue
        fi
        case "$(head -1 "$r")" in
            ok) gate_ok=$((gate_ok + 1)) ;;
            known) gate_ok=$((gate_ok + 1)); gate_known="${gate_known}${nl}$(tail -n +2 "$r")" ;;
            *) tail -n +2 "$r"; fail=1 ;;
        esac
    done
}

echo "== 2/7 negative-corpus gate (// ERROR: files must be rejected) =="
report neg $neg_files
echo "  negative corpus: $gate_ok/$gate_total rejected with matching diagnostics"

echo "== 3/7 tc_adv_* probe gate (OUTPUT run / ERROR reject) =="
report probe $probe_files
known_report="$gate_known"
echo "  probes: $gate_ok/$gate_total green (known-fail excluded from block)"

echo "== 4/7 check robustness gate (exit in {0,1}, ${TIME_LIMIT}s, 4GiB) =="
report check $check_files
echo "  robustness: $gate_ok/$gate_total files exited cleanly (0/1)"

echo "== 5/7 check/emit AGREE gate (check verdict == emit verdict) =="
report agree $agree_files
echo "  agreement: $gate_ok/$gate_total files agree on accept/reject"

echo "== 6/7 safe-mode suite (TODY_CHEZ_OPT=2) =="
if env TODY_CHEZ_OPT=2 sh scripts/test.sh -j "$JOBS" >"$WORK/safe.log" 2>&1; then
    echo "  $(grep '^Tests:' "$WORK/safe.log")"
else
    grep '^FAIL' "$WORK/safe.log" | sed 's/^/  RED  /'; grep '^Tests:' "$WORK/safe.log"; fail=1
fi

echo "== 7/7 differential gate (reference interpreter vs safe/unsafe builds) =="
DIFF_COUNT="${DIFF_COUNT:-100}"
DIFF_SEED="${DIFF_SEED:-1}"
mkdir -p "$WORK/gen"
if python3 -I scripts/ref/selftest.py >"$WORK/refself.log" 2>&1 &&
    python3 -I scripts/ref/gen.py --seed "$DIFF_SEED" --count "$DIFF_COUNT" --out "$WORK/gen" &&
    python3 -I scripts/ref/difftest.py --quiet -j "${DIFF_JOBS:-4}" tests "$WORK/gen" >"$WORK/diff.log" 2>&1; then
    echo "  $(tail -1 "$WORK/diff.log")"
else
    cat "$WORK/refself.log" "$WORK/diff.log" 2>/dev/null | grep -v '^difftest:' | sed 's/^/  /'
    tail -1 "$WORK/diff.log" 2>/dev/null; fail=1
fi

if wait "$fixpoint_pid"; then
    echo "PASS  fixpoint"
else
    echo "FAIL  fixpoint"; tail -8 "$WORK/fixpoint.log"; fail=1
fi

# ---- summary --------------------------------------------------------------
echo ""
if [ -n "$known_report" ]; then
    echo "known-fail whitelist (tc_adv_known_*, reported not blocking):$known_report"
fi
if [ "$fail" -eq 0 ]; then
    echo "tc-gauntlet: OK — all gates green (known-fail excluded)"
else
    echo "tc-gauntlet: FAILED — see red entries above" >&2
fi
exit $fail
