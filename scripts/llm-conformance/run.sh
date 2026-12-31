#!/usr/bin/env bash
# LLM conformance run: give a model SPEC.md plus two example programs, ask it
# to write one program per task in prompts/, then check, build and run each
# program on this machine (or in a container, see CONTAINER) and compare
# stdout with expected/.
#
# Runs on the host. Usage:
#   bash scripts/llm-conformance/run.sh                 # all 30 tasks
#   bash scripts/llm-conformance/run.sh 01 08 22        # tasks whose name starts with these
#   LIMIT=3 bash scripts/llm-conformance/run.sh         # first 3 tasks
#
# Environment:
#   MODEL           model id (default claude-sonnet-5-5; required with OPENAI_BASE_URL)
#   OPENAI_BASE_URL    call this OpenAI-compatible endpoint, for example
#                   http://localhost:8000/v1 (default: unset)
#   OPENAI_API_KEY  bearer token for OPENAI_BASE_URL (optional)
#   REFERENCE=1     use reference/*.tody instead of calling a model (validates tasks)
#   UPDATE_EXPECTED=1  with REFERENCE=1: overwrite expected/ with the actual output
#   CONTAINER       run the evaluation in this apple/container container
#                   instead of on this machine (default: unset, run locally)
#   CONTAINER_ROOT  repository path inside the container (default /work)
#   TODY, BUILD_CMD, TEST_CMD   passed to evaluate.sh (defaults ./tody, build, test)
#   EXAMPLES        example programs added to the context
#                   (default examples/sqlite.tody examples/sqlite_raii.tody)
#   JOBS            parallel model calls (default 4)
#
# Model access: chat completions at OPENAI_BASE_URL when it is set (needs curl
# and jq), else `claude -p` when the claude CLI is on PATH, otherwise the
# Anthropic Messages API with the key from ANTHROPIC_API_KEY (needs curl and jq).
# Chat completions are streamed, so that a proxy does not time out on a long
# answer. A failed call is not retried; it ends the run.

set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
cd "$ROOT"

if [ -n "${OPENAI_BASE_URL:-}" ] && [ -z "${MODEL:-}" ] && [ "${REFERENCE:-0}" != 1 ]; then
    echo "error: OPENAI_BASE_URL needs MODEL, a model id the endpoint serves" >&2
    exit 2
fi
MODEL="${MODEL:-claude-sonnet-5-5}"
CONTAINER="${CONTAINER:-}"
CONTAINER_ROOT="${CONTAINER_ROOT:-/work}"
EXAMPLES="${EXAMPLES:-examples/sqlite.tody examples/sqlite_raii.tody}"
JOBS="${JOBS:-4}"
REFERENCE="${REFERENCE:-0}"

STAMP="$(date +%Y%m%d-%H%M%S)"
RUN_REL="_build/llm-conformance/$STAMP"
RUN_DIR="$ROOT/$RUN_REL"
mkdir -p "$RUN_DIR"

# ---- task selection ---------------------------------------------------------

tasks=()
for p in "$HERE"/prompts/*.md; do
    name="$(basename "$p" .md)"
    if [ $# -gt 0 ]; then
        keep=0
        for pat in "$@"; do
            case "$name" in "$pat"*) keep=1 ;; esac
        done
        [ $keep = 1 ] || continue
    fi
    tasks+=("$name")
done
if [ -n "${LIMIT:-}" ]; then
    tasks=("${tasks[@]:0:$LIMIT}")
fi
if [ ${#tasks[@]} -eq 0 ]; then
    echo "error: no tasks selected" >&2
    exit 2
fi

# ---- context ----------------------------------------------------------------

CONTEXT="$RUN_DIR/context.md"
{
    cat <<'EOF'
You write programs in Tody, a small statically typed functional language.
Below is the complete language specification, followed by example programs.
Use only the syntax and standard library functions the specification describes.
Reply with exactly one complete Tody source file inside a single ```tody code block,
and nothing else.

EOF
    cat SPEC.md
    for ex in $EXAMPLES; do
        printf '\n\n# Example program: %s\n\n```tody\n' "$ex"
        cat "$ex"
        printf '```\n'
    done
} > "$CONTEXT"

# ---- model call -------------------------------------------------------------

backend=""
if [ "$REFERENCE" = 1 ]; then
    backend="reference"
elif [ -n "${OPENAI_BASE_URL:-}" ]; then
    command -v jq >/dev/null 2>&1 || { echo "error: jq is required for the OpenAI-compatible backend" >&2; exit 2; }
    backend="openai"
elif command -v claude >/dev/null 2>&1; then
    backend="claude-cli"
elif [ -n "${ANTHROPIC_API_KEY:-}" ]; then
    command -v jq >/dev/null 2>&1 || { echo "error: jq is required for the API backend" >&2; exit 2; }
    backend="api"
else
    echo "error: none of OPENAI_BASE_URL, the claude CLI and ANTHROPIC_API_KEY is available" >&2
    exit 2
fi

# The token goes to curl on stdin, so it shows up neither in `ps` nor in the run directory.
authorization_header() {
    [ -z "${OPENAI_API_KEY:-}" ] || printf 'Authorization: Bearer %s\n' "$OPENAI_API_KEY"
}

call_model() {
    local msg="$1" out="$2"
    case "$backend" in
        claude-cli)
            (cd "${TMPDIR:-/tmp}" && claude -p --safe-mode --model "$MODEL" \
                --system-prompt-file "$CONTEXT" --tools "" \
                --no-session-persistence --output-format text < "$msg") > "$out" 2> "$out.err"
            ;;
        api)
            jq -n --arg model "$MODEL" --rawfile system "$CONTEXT" --rawfile user "$msg" \
                '{model: $model, max_tokens: 8192, system: $system,
                  messages: [{role: "user", content: $user}]}' > "$out.req"
            curl -sS https://api.anthropic.com/v1/messages \
                -H "x-api-key: $ANTHROPIC_API_KEY" \
                -H "anthropic-version: 2023-06-01" \
                -H "content-type: application/json" \
                --data @"$out.req" > "$out.json" 2> "$out.err"
            jq -r '[.content[]? | select(.type == "text") | .text] | join("")' "$out.json" > "$out"
            ;;
        openai)
            jq -n --arg model "$MODEL" --rawfile system "$CONTEXT" --rawfile user "$msg" \
                '{model: $model, stream: true, messages: [{role: "system", content: $system},
                  {role: "user", content: $user}]}' > "$out.req"
            local code
            code="$(authorization_header | curl -sS --max-time 900 -w '%{http_code}' \
                -H @- -H "content-type: application/json" --data @"$out.req" \
                -o "$out.sse" "${OPENAI_BASE_URL%/}/chat/completions" 2> "$out.err")"
            if [ "$code" != 200 ]; then
                echo "$(basename "$(dirname "$out")"): model call failed, HTTP $code" | tee -a "$RUN_DIR/call-failures.txt" >&2
                return 1
            fi
            sed -n 's/^data: *//p' "$out.sse" | tr -d '\r' | grep -v '^\[DONE\]' > "$out.json"
            if ! jq -se 'any(.[]; .choices[0].finish_reason? != null)' "$out.json" > /dev/null 2>&1; then
                echo "$(basename "$(dirname "$out")"): model call failed, incomplete stream" | tee -a "$RUN_DIR/call-failures.txt" >&2
                return 1
            fi
            jq -j '.choices[0].delta.content // empty' "$out.json" > "$out"
            ;;
    esac
}

# The first ```tody (or bare ```) block of the reply; the whole reply if it has none.
extract_program() {
    awk '
        !inside && /^```(tody)?[ \t]*$/ { inside = 1; found = 1; next }
        inside && /^```[ \t]*$/ { exit }
        inside { print }
    ' "$1" > "$2"
    if [ ! -s "$2" ] && ! grep -q '^```' "$1"; then
        cp "$1" "$2"
    fi
}

generate() {
    local task="$1" dir="$RUN_DIR/$1"
    mkdir -p "$dir"
    cp "$HERE/expected/$task.out" "$dir/expected.out"
    if [ "$backend" = reference ]; then
        cp "$HERE/reference/$task.tody" "$dir/program.tody"
        return
    fi
    {
        cat "$HERE/prompts/$task.md"
        printf '\nThe standard output must be exactly the following lines:\n```\n'
        cat "$HERE/expected/$task.out"
        printf '```\n'
    } > "$dir/prompt.md"
    if ! call_model "$dir/prompt.md" "$dir/response.md" && [ "$backend" = openai ]; then
        return
    fi
    extract_program "$dir/response.md" "$dir/program.tody"
}

echo "run: $RUN_REL  backend: $backend  model: $MODEL  tasks: ${#tasks[@]}"
running=0
for task in "${tasks[@]}"; do
    if [ ! -f "$HERE/expected/$task.out" ]; then
        if [ "$backend" = reference ]; then
            : > "$HERE/expected/$task.out"
        else
            echo "error: missing expected/$task.out" >&2
            exit 2
        fi
    fi
    generate "$task" &
    running=$((running + 1))
    if [ $running -ge "$JOBS" ]; then
        wait
        running=0
    fi
    [ ! -s "$RUN_DIR/call-failures.txt" ] || break
done
wait
if [ -s "$RUN_DIR/call-failures.txt" ]; then
    echo "error: the endpoint refused a call; no result for this run" >&2
    exit 1
fi
echo "generated ${#tasks[@]} programs"

# The generated programs run below; keep the keys out of their environment.
unset OPENAI_API_KEY ANTHROPIC_API_KEY

# ---- evaluation --------------------------------------------------------------

if [ -n "$CONTAINER" ]; then
    container exec "$CONTAINER" env \
        TODY="${TODY:-./tody}" BUILD_CMD="${BUILD_CMD:-build}" TEST_CMD="${TEST_CMD-test}" \
        bash -c "cd '$CONTAINER_ROOT' && bash scripts/llm-conformance/evaluate.sh '$RUN_REL'"
else
    env TODY="${TODY:-./tody}" BUILD_CMD="${BUILD_CMD:-build}" TEST_CMD="${TEST_CMD-test}" \
        bash scripts/llm-conformance/evaluate.sh "$RUN_REL"
fi

# ---- summary ----------------------------------------------------------------

compiled=0
correct=0
errors="$RUN_DIR/errors.txt"
: > "$errors"
results="$RUN_DIR/results.tsv"
printf 'task\tcompile\trun\terror\n' > "$results"
for task in "${tasks[@]}"; do
    st="$RUN_DIR/$task/status"
    c="$(sed -n 's/^compile=//p' "$st" 2>/dev/null)"
    r="$(sed -n 's/^run=//p' "$st" 2>/dev/null)"
    e="$(sed -n 's/^error=//p' "$st" 2>/dev/null)"
    [ -n "$c" ] || { c=fail; r=skip; e="not evaluated"; }
    [ "$c" = ok ] && compiled=$((compiled + 1))
    [ "$r" = ok ] && correct=$((correct + 1))
    [ "$c" = fail ] && printf '%s\t%s\n' "$task" "$e" >> "$errors"
    printf '%s\t%s\t%s\t%s\n' "$task" "$c" "$r" "$e" >> "$results"
    if [ "$REFERENCE" = 1 ] && [ "${UPDATE_EXPECTED:-0}" = 1 ] && [ "$c" = ok ]; then
        cp "$RUN_DIR/$task/stdout.cmp" "$HERE/expected/$task.out"
    fi
done

total=${#tasks[@]}
pct() { awk -v a="$1" -v b="$2" 'BEGIN { printf "%.1f%%", (b ? 100 * a / b : 0) }'; }

echo
column -t -s "$(printf '\t')" "$results" 2>/dev/null || cat "$results"
echo
echo "first-try compile rate: $compiled/$total ($(pct $compiled $total))"
echo "run correctness rate:   $correct/$total ($(pct $correct $total))"
if [ -s "$errors" ]; then
    echo
    echo "compile errors, clustered by first line (top 10):"
    # Line/column numbers and quoted names vary per program; normalize them away.
    cut -f2 "$errors" \
        | sed -E "s/[0-9]+/N/g; s/\`[^\`]*\`/\`X\`/g; s/'[^']*'/'X'/g" \
        | sort | uniq -c | sort -rn | head -10
fi
echo
echo "details: $RUN_REL/<task>/{prompt.md,response.md,program.tody,check.log,build.log,stdout}"
