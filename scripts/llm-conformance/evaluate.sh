#!/usr/bin/env bash
# Evaluation side of the LLM conformance run: for every task directory under
# RUN_DIR that holds a generated program.tody, run check, build and the
# program (or its test blocks), and compare stdout with expected.out.
#
# Writes into each task directory: check.log, build.log, stdout, stderr and
# status (key=value lines: compile, run, error). Called by run.sh (directly,
# or through `container exec` when CONTAINER is set); can also be run by hand:
#   bash scripts/llm-conformance/evaluate.sh _build/llm-conformance/<stamp>
#
# Environment: TODY (default ./tody), BUILD_CMD (default build),
# TEST_CMD (default test; empty means build the file and run the binary).

set -u
# `timeout` is GNU coreutils; macOS has none by default, so run unlimited there.
limit() {
    secs="$1"; shift
    if command -v timeout >/dev/null 2>&1; then timeout "$secs" "$@"; else "$@"; fi
}

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

RUN_DIR="${1:?usage: evaluate.sh RUN_DIR}"
case "$RUN_DIR" in
    /*) ;;
    *) RUN_DIR="$ROOT/$RUN_DIR" ;;
esac

TODY="${TODY:-./tody}"
BUILD_CMD="${BUILD_CMD:-build}"
TEST_CMD="${TEST_CMD-test}"
case "$TODY" in
    /*) ;;
    *) TODY="$ROOT/${TODY#./}" ;;
esac

first_error() {
    local line
    line="$(grep -m1 -iE 'error|panic|exception' "$1" 2>/dev/null)"
    [ -n "$line" ] || line="$(grep -m1 -v '^[[:space:]]*$' "$1" 2>/dev/null)"
    printf '%s' "$line" | tr '\t' ' '
}

# Test runners print one line per block plus a summary; keep only those so
# the comparison does not depend on how the runner is invoked.
test_lines() {
    grep -E '^(ok |FAIL |[0-9]+ passed)' "$1" || true
}

for dir in "$RUN_DIR"/*/; do
    dir="${dir%/}"
    task="$(basename "$dir")"
    [ -f "$dir/expected.out" ] || continue
    status="$dir/status"
    : > "$status"
    if [ ! -s "$dir/program.tody" ]; then
        printf 'compile=fail\nrun=skip\nerror=no program in model output\n' > "$status"
        echo "$task: no program"
        continue
    fi
    for d in std runtime bootstrap; do
        [ -e "$ROOT/$d" ] && ln -sfn "$ROOT/$d" "$dir/$d"
    done

    (cd "$dir" && limit 120 "$TODY" check program.tody) > "$dir/check.log" 2>&1
    if [ $? -ne 0 ]; then
        printf 'compile=fail\nrun=skip\nerror=%s\n' "$(first_error "$dir/check.log")" > "$status"
        echo "$task: check failed"
        continue
    fi

    mode=main
    if ! grep -q '^pub fn main()' "$dir/program.tody" && grep -q '^test "' "$dir/program.tody"; then
        mode=test
    fi

    if [ $mode = test ] && [ -n "$TEST_CMD" ]; then
        (cd "$dir" && limit 120 "$TODY" "$TEST_CMD" program.tody) > "$dir/stdout" 2> "$dir/stderr"
        rc=$?
        : > "$dir/build.log"
    else
        (cd "$dir" && limit 120 "$TODY" "$BUILD_CMD" program.tody -o program.bin) > "$dir/build.log" 2>&1
        if [ $? -ne 0 ]; then
            printf 'compile=fail\nrun=skip\nerror=%s\n' "$(first_error "$dir/build.log")" > "$status"
            echo "$task: build failed"
            continue
        fi
        (cd "$dir" && limit 30 ./program.bin) > "$dir/stdout" 2> "$dir/stderr" < /dev/null
        rc=$?
    fi

    if [ $mode = test ]; then
        test_lines "$dir/stdout" > "$dir/stdout.cmp"
    else
        cp "$dir/stdout" "$dir/stdout.cmp"
    fi
    if cmp -s "$dir/expected.out" "$dir/stdout.cmp"; then
        if [ $rc -eq 0 ] || [ $mode = test ]; then
            printf 'compile=ok\nrun=ok\nerror=\n' > "$status"
            echo "$task: ok"
            continue
        fi
    fi
    printf 'compile=ok\nrun=fail\nerror=%s\n' "exit $rc; $(first_error "$dir/stderr")" > "$status"
    echo "$task: wrong output (exit $rc)"
done
