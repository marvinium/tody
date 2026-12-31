#!/bin/sh
# The Tody test suite: every tests/*.tody, std/tests/*.tody and
# web/site/*_test.tody file, plus web/build_site.tody,
# examples/*.tody and bench/*.tody, which must build (they are not run).
#
#   sh scripts/test.sh [--filter PAT] [-j N] [--verbose]
#   (also `./tody test` without file arguments)
#
# A file is one of:
#   marker test     `// OUTPUT: line` (expected output, stdout and stderr
#                   together, one marker per line; `// OUTPUT:` alone is an
#                   empty line), `// WARN: text` (the build log contains
#                   text), `// ERROR: text` (the build fails and its log
#                   contains text), `// EXIT: n` (the program exits with n;
#                   unchecked when absent). A file with `test` blocks and no
#                   `main` may use markers too: it is run with `tody test`
#                   (a plain build has no tests, SPEC 4.4) and its output is
#                   what the tests print.
#   test-block file `test "..." { }` blocks and no markers: run with
#                   `tody test FILE`, which must exit 0.
# Anything else is reported as SKIP.
# Without --filter the no-comments check (scripts/no_comments.py), the Chez
# primitive checks (runtime/chez/prims-test.ss), the in-place array write
# differential (scripts/owned_fuzz.py) and the Are We Fast Yet ports, each
# verified at a small size (scripts/awfy.py --quick --langs tody), run too.
#
# Environment: TODY (compiler, default ./tody), TODY_CHEZ (Chez executable), JOBS (parallelism),
# TEST_TIMEOUT (seconds per build or run, default 120).
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 2
TODY="${TODY:-$ROOT/tody}"
JOBS="${JOBS:-}"
FILTER=""
VERBOSE="${VERBOSE:-0}"
TEST_TIMEOUT="${TEST_TIMEOUT:-120}"
export TODY_HOME="$ROOT"

if [ "${TODY_TEST_WORKER:-0}" = "1" ]; then
    WORKER_FILE="$1"; set --
fi
while [ $# -gt 0 ]; do
    case "$1" in
        --filter)  FILTER="$2"; shift 2 ;;
        -j*)       JOBS="${1#-j}"; [ -n "$JOBS" ] || { JOBS="$2"; shift; }; shift ;;
        --jobs)    JOBS="$2"; shift 2 ;;
        --verbose) VERBOSE=1; shift ;;
        *) echo "usage: sh scripts/test.sh [--filter PAT] [-j N] [--verbose]" >&2; exit 2 ;;
    esac
done
[ -x "$TODY" ] || { echo "error: tody binary not found at $TODY (run 'bash build.sh')" >&2; exit 2; }

limit() {
    if command -v timeout >/dev/null 2>&1; then
        timeout "$TEST_TIMEOUT" "$@"
    else
        # macOS ships no timeout(1); SIGALRM survives exec and kills the child.
        perl -e 'alarm shift; exec @ARGV or exit 127' "$TEST_TIMEOUT" "$@"
    fi
}

timed_out() { [ "$1" = 124 ] || [ "$1" = 142 ]; }

run_one() {
    f="$1"
    name=$(printf '%s' "$f" | tr '/' '_' | sed 's/\.tody$//')
    r="$TMP/results/$name"
    nl='
'
    expected=""; has_output=0; has_warn=0; has_error=0; want_exit=""
    : > "$r.warns"; : > "$r.errs"
    while IFS= read -r line; do
        case "$line" in
            "// OUTPUT: "*) expected="${expected}${line#// OUTPUT: }${nl}"; has_output=1 ;;
            "// OUTPUT:")   expected="${expected}${nl}"; has_output=1 ;;
            "// WARN: "*)   printf '%s\n' "${line#// WARN: }" >> "$r.warns"; has_warn=1 ;;
            "// ERROR: "*)  printf '%s\n' "${line#// ERROR: }" >> "$r.errs"; has_error=1 ;;
            "// EXIT: "*)   want_exit="${line#// EXIT: }" ;;
        esac
    done < "$f"
    expected="${expected%$nl}"
    d="$TMP/build-$name"; mkdir -p "$d"

    case "$f" in
        examples/*|bench/*|web/build_site.tody)
            if limit "$TODY" build "$f" -o "$d/exe" > "$r.log" 2>&1; then printf 'PASS\n' > "$r.r"
            else printf 'FAIL build failed\n' > "$r.r"; fi
            return ;;
    esac

    if [ $has_output -eq 0 ] && [ $has_warn -eq 0 ] && [ $has_error -eq 0 ] && [ -z "$want_exit" ]; then
        if grep -q '^test "' "$f"; then
            if limit "$TODY" test "$f" > "$r.log" 2>&1; then printf 'PASS\n' > "$r.r"
            else printf 'FAIL test blocks failed\n' > "$r.r"; fi
        else
            printf 'SKIP no OUTPUT/WARN/ERROR/EXIT marker and no test blocks\n' > "$r.r"
        fi
        return
    fi

    if grep -q '^test "' "$f" && ! grep -q '^\(pub \)\{0,1\}fn main' "$f"; then
        rc=0
        limit "$TODY" test "$f" > "$r.out" 2>&1 || rc=$?
        if timed_out "$rc"; then printf 'FAIL timed out after %ss\n' "$TEST_TIMEOUT" > "$r.r"; return; fi
        actual=$(grep -v '^--- test files:' "$r.out")
        if [ $has_output -eq 1 ] && [ "$actual" != "$expected" ]; then
            printf 'FAIL output differs\n' > "$r.r"
            printf '%s\n' "$expected" > "$r.exp"; printf '%s\n' "$actual" > "$r.act"
            return
        fi
        if [ -n "$want_exit" ] && [ "$rc" != "$want_exit" ]; then
            printf 'FAIL exit code %s, expected %s\n' "$rc" "$want_exit" > "$r.r"; return
        fi
        printf 'PASS\n' > "$r.r"
        return
    fi

    rc=0
    limit "$TODY" build "$f" -o "$d/exe" > "$r.log" 2>&1 || rc=$?
    if [ $has_error -eq 1 ]; then
        if [ $rc -eq 0 ]; then printf 'FAIL expected the build to fail\n' > "$r.r"; return; fi
        missing=""
        while IFS= read -r e; do
            [ -z "$e" ] && continue
            grep -qF -- "$e" "$r.log" || missing="${missing}${e}; "
        done < "$r.errs"
        if [ -n "$missing" ]; then printf 'FAIL missing error text: %s\n' "$missing" > "$r.r"
        else printf 'PASS\n' > "$r.r"; fi
        return
    fi
    if [ $rc -ne 0 ]; then printf 'FAIL build failed\n' > "$r.r"; return; fi
    if [ $has_warn -eq 1 ]; then
        missing=""
        while IFS= read -r w; do
            [ -z "$w" ] && continue
            grep -qF -- "$w" "$r.log" || missing="${missing}${w}; "
        done < "$r.warns"
        if [ -n "$missing" ]; then printf 'FAIL missing warning text: %s\n' "$missing" > "$r.r"; return; fi
    fi
    if [ $has_output -eq 0 ] && [ -z "$want_exit" ]; then printf 'PASS\n' > "$r.r"; return; fi
    actual=$(cd "$d" && limit ./exe 2>&1); code=$?
    if timed_out "$code"; then printf 'FAIL timed out after %ss\n' "$TEST_TIMEOUT" > "$r.r"; return; fi
    if [ $has_output -eq 1 ] && [ "$actual" != "$expected" ]; then
        printf 'FAIL output differs\n' > "$r.r"
        printf '%s\n' "$expected" > "$r.exp"; printf '%s\n' "$actual" > "$r.act"
        return
    fi
    if [ -n "$want_exit" ] && [ "$code" != "$want_exit" ]; then
        printf 'FAIL exit code %s, expected %s\n' "$code" "$want_exit" > "$r.r"; return
    fi
    printf 'PASS\n' > "$r.r"
}

if [ "${TODY_TEST_WORKER:-0}" = "1" ]; then
    run_one "$WORKER_FILE"
    exit 0
fi

if [ -z "$JOBS" ]; then JOBS=$(nproc 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo 4); fi
TMP="$(mktemp -d -t tody-test.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/results"
export TODY TMP TEST_TIMEOUT

: > "$TMP/files"
for f in tests/*.tody std/tests/*.tody web/site/*_test.tody examples/*.tody bench/*.tody web/build_site.tody; do
    [ -f "$f" ] || continue
    if [ -n "$FILTER" ]; then case "$f" in *"$FILTER"*) ;; *) continue ;; esac; fi
    printf '%s\n' "$f" >> "$TMP/files"
done
TODY_TEST_WORKER=1 xargs -P "$JOBS" -I{} sh "$0" {} < "$TMP/files"

pass=0; fail=0; skip=0
for rf in "$TMP"/results/*.r; do
    [ -f "$rf" ] || continue
    name=$(basename "$rf" .r)
    status=$(cat "$rf")
    case "$status" in
        PASS*) pass=$((pass + 1)); [ "$VERBOSE" = 1 ] && echo "PASS  $name" ;;
        SKIP*) skip=$((skip + 1)); echo "SKIP  $name  (${status#SKIP })" ;;
        *)     fail=$((fail + 1)); echo "FAIL  $name  (${status#FAIL })"
               if [ "$VERBOSE" = 1 ]; then
                   [ -f "$TMP/results/$name.exp" ] && { echo "  expected:"; sed 's/^/    /' "$TMP/results/$name.exp"
                       echo "  actual:"; sed 's/^/    /' "$TMP/results/$name.act"; }
                   [ -f "$TMP/results/$name.log" ] && tail -n 15 "$TMP/results/$name.log" | sed 's/^/    | /'
               fi ;;
    esac
done
if [ -z "$FILTER" ] && ! python3 scripts/no_comments.py > "$TMP/comments" 2>&1; then
    fail=$((fail + 1)); echo "FAIL  no comments (AGENTS.md)"
    sed 's/^/    /' "$TMP/comments"
fi
if [ -z "$FILTER" ] && ! python3 scripts/check_std_surface.py > "$TMP/surface" 2>&1; then
    fail=$((fail + 1)); echo "FAIL  std surface (docs/std-surface.md against std/)"
    sed 's/^/    /' "$TMP/surface"
fi
if [ -z "$FILTER" ] && ! python3 scripts/owned_fuzz.py 40 1 > "$TMP/owned" 2>&1; then
    fail=$((fail + 1)); echo "FAIL  in-place array writes differ from copying ones (scripts/owned_fuzz.py)"
    grep -E '^(MISMATCH|BUILD FAILED)' "$TMP/owned" | sed 's/^/    /'
fi
if [ -z "$FILTER" ] && ! python3 scripts/awfy.py --quick --langs tody > "$TMP/awfy" 2>&1; then
    fail=$((fail + 1)); echo "FAIL  Are We Fast Yet ports (scripts/awfy.py --quick --langs tody)"
    tail -5 "$TMP/awfy" | sed 's/^/    /'
fi
if [ -z "$FILTER" ]; then
    chez="${TODY_CHEZ:-}"
    [ -n "$chez" ] || for c in scheme chez chezscheme; do command -v "$c" >/dev/null 2>&1 && { chez=$c; break; }; done
    if [ -z "$chez" ]; then
        fail=$((fail + 1)); echo "FAIL  runtime prims (Chez Scheme not found)"
    elif ! "$chez" --script runtime/chez/prims-test.ss > "$TMP/prims" 2>&1; then
        fail=$((fail + 1)); echo "FAIL  runtime prims (runtime/chez/prims-test.ss)"
        grep -E '^FAIL' "$TMP/prims" | sed 's/^/    /'
    fi
fi
echo ""
echo "Tests: passed=$pass, failed=$fail, skipped=$skip (files: $((pass + fail + skip)))"
[ $fail -eq 0 ] || { [ "$VERBOSE" = 1 ] || echo "(VERBOSE=1 or --verbose shows details)"; exit 1; }
