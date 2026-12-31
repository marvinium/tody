#!/bin/sh
# Format round-trip differential test.
#
# `tody format` must be semantics-preserving: formatting a program and
# recompiling it must produce a binary that behaves identically. This is the
# identity case of EMI (equivalence modulo inputs) — the formatted source is
# the "transformed" program and the original run is the oracle.
#
# Found (and now guards against) four format unparse bugs: precedence parens
# dropped (`(1+2)*3` → `1+2*3`), unary/short-circuit parens dropped, record
# update `name: v` emitted as `name = v`, and `extern "c"` ABI lost.
#
# For every tests/*.tody with a `// OUTPUT:` marker (= deterministic stdout):
#   1. build + run the original          → out0
#   2. `tody format` it, build + run that → out1
#   3. require out0 == out1 and same exit code
# Files that don't build (negative tests) are skipped.
# Then for every .tody file under src, std, tests, examples, bench and
# scripts/llm-conformance/reference: format keeps every comment (the same
# comment texts, in the same order), is idempotent, and `tody dump` shows
# the same AST after formatting.
#
# Usage:   sh scripts/format-roundtrip.sh
# Exit code: 0 if every round-trip matches, 1 otherwise.

set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TODY="${TODY:-$ROOT/tody}"
[ -x "$TODY" ] || { echo "error: tody binary not found at $TODY" >&2; exit 2; }

if JOBS=$(nproc 2>/dev/null); then :
elif JOBS=$(sysctl -n hw.ncpu 2>/dev/null); then :
else JOBS=4; fi

tmp_dir="$(mktemp -d -t tody-rt.XXXXXX)"
trap 'rm -rf "$tmp_dir"' EXIT
mkdir -p "$tmp_dir/res"

cat > "$tmp_dir/worker.sh" <<'WK'
TODY="$1"; tmp="$2"; f="$3"
name=$(basename "$f"); d="$tmp/b_$name"; mkdir -p "$d"
if ! "$TODY" build "$f" -o "$d/r0" >/dev/null 2>&1; then
    printf 'SKIP %s\n' "$name" > "$tmp/res/$name"; exit 0
fi
out0=$("$d/r0" 2>&1); rc0=$?
# The formatted copy sits next to the original so its local imports
# resolve the same way (they are searched in the importing file's directory).
fmt="$(dirname "$f")/.fmtrt_$name"
if ! "$TODY" format "$f" > "$fmt" 2>/dev/null; then
    rm -f "$fmt"; printf 'FORMATFAIL %s\n' "$name" > "$tmp/res/$name"; exit 0
fi
if ! "$TODY" build "$fmt" -o "$d/r1" >/dev/null 2>&1; then
    rm -f "$fmt"; printf 'BUILDFAIL %s\n' "$name" > "$tmp/res/$name"; exit 0
fi
rm -f "$fmt"
out1=$("$d/r1" 2>&1); rc1=$?
# Panics print `file:line`. The copy has another file name,
# and formatting may move lines, so compare with paths mapped back to the
# original and line numbers dropped; everything else must match.
fmt_re=$(printf '%s' "$fmt" | sed 's/[][\\.*^$|]/\\&/g')
locations() { sed -e "s|$fmt_re|$f|g" -e 's/\(\.tody\):[0-9][0-9]*/\1:N/g'; }
out0=$(printf '%s\n' "$out0" | locations)
out1=$(printf '%s\n' "$out1" | locations)
if [ "$out0" = "$out1" ] && [ "$rc0" = "$rc1" ]; then
    printf 'PASS %s\n' "$name" > "$tmp/res/$name"
else
    printf 'DIVERGE %s\n' "$name" > "$tmp/res/$name"
fi
WK

grep -rl '// OUTPUT:' "$ROOT"/tests/*.tody \
    | xargs -P "$JOBS" -I{} sh "$tmp_dir/worker.sh" "$TODY" "$tmp_dir" {}

# The comments of a source file, one per line (scanned independently of the
# compiler: strings are skipped, the code in their holes is not).
cat > "$tmp_dir/comments.awk" <<'AWK'
# Print the text of every // comment (doc comments included) of a Tody
# source file, one per line, trimmed. Quoted and backquoted strings are
# skipped, except for the code in their #{...} holes.
{ src = src $0 "\n" }
END {
    n = length(src); sp = 0; st[0] = "C"; depth[0] = 0; i = 1
    while (i <= n) {
        c = substr(src, i, 1); s = st[sp]
        if (s == "C" || s == "H") {
            if (c == "/" && substr(src, i + 1, 1) == "/") {
                j = index(substr(src, i), "\n"); line = substr(src, i, j - 1)
                sub(/[ \t\r]+$/, "", line); print line
                i += j - 1; continue
            }
            if (c == "\"") { sp++; st[sp] = "S" }
            else if (c == "`") { sp++; st[sp] = "R" }
            else if (s == "H" && c == "{") depth[sp]++
            else if (s == "H" && c == "}") { if (depth[sp] == 0) sp--; else depth[sp]-- }
            i++; continue
        }
        q = (s == "S") ? "\"" : "`"
        if (c == "\\" && !(s == "R" && substr(src, i + 1, 1) == "`")) i++
        else if (c == q) sp--
        else if (c == "#" && substr(src, i + 1, 1) == "{") { i++; sp++; st[sp] = "H"; depth[sp] = 0 }
        i++
    }
}
AWK

# Second pass over every source file in the repository: formatting keeps
# every comment (same texts, same order), is idempotent (format of the
# formatted text is the same text) and keeps the parsed program (`tody dump`
# prints the same AST before and after).
cat > "$tmp_dir/stable.sh" <<'WK'
TODY="$1"; tmp="$2"; f="$3"
name=$(printf '%s' "$f" | tr '/' '_'); d="$tmp/s_$name"; mkdir -p "$d"
key="stable:$name"
# Files that do not parse (negative tests) have no AST to keep.
if "$TODY" dump "$f" 2>&1 >/dev/null | grep -q 'error'; then
    printf 'SKIP %s\n' "$key" > "$tmp/res/$key"; exit 0
fi
if ! "$TODY" format "$f" > "$d/f1.tody" 2>/dev/null; then
    printf 'FORMATFAIL %s\n' "$key" > "$tmp/res/$key"; exit 0
fi
awk -f "$tmp/comments.awk" "$f" > "$d/c0"
awk -f "$tmp/comments.awk" "$d/f1.tody" > "$d/c1"
if ! cmp -s "$d/c0" "$d/c1"; then
    printf 'COMMENTSLOST %s (%s -> %s comments)\n' "$key" "$(wc -l < "$d/c0")" "$(wc -l < "$d/c1")" > "$tmp/res/$key"; exit 0
fi
"$TODY" format "$d/f1.tody" > "$d/f2.tody" 2>/dev/null
if ! cmp -s "$d/f1.tody" "$d/f2.tody"; then
    printf 'NOTIDEMPOTENT %s\n' "$key" > "$tmp/res/$key"; exit 0
fi
"$TODY" dump "$f" > "$d/a0" 2>&1
# Dumped from beside the original: its local imports (macros the module
# calls) resolve from the same directory.
side="$(dirname "$f")/.format-roundtrip-$$-$(basename "$f")"
cp "$d/f1.tody" "$side"
"$TODY" dump "$side" > "$d/a1" 2>&1
rm -f "$side"
# A binding a module's macro introduces is renamed after the module's
# scope, which comes from its path: the copy's differs.
sed 's/%n[0-9]*/%n/g' "$d/a0" > "$d/a0n"; mv "$d/a0n" "$d/a0"
sed 's/%n[0-9]*/%n/g' "$d/a1" > "$d/a1n"; mv "$d/a1n" "$d/a1"
if cmp -s "$d/a0" "$d/a1"; then printf 'PASS %s\n' "$key" > "$tmp/res/$key"
else printf 'ASTCHANGED %s\n' "$key" > "$tmp/res/$key"; fi
WK

(cd "$ROOT" && ls src/*.tody std/*.tody std/tests/*.tody tests/*.tody tests/helpers/*.tody \
    examples/*.tody bench/*.tody scripts/llm-conformance/reference/*.tody 2>/dev/null) \
    | sed "s|^|$ROOT/|" \
    | xargs -P "$JOBS" -I{} sh "$tmp_dir/stable.sh" "$TODY" "$tmp_dir" {}

passed=0; skipped=0; failed=0; failures=""
for rf in "$tmp_dir/res"/*; do
    [ -f "$rf" ] || continue
    status=$(awk '{print $1}' "$rf")
    case "$status" in
        PASS) passed=$((passed + 1)) ;;
        SKIP) skipped=$((skipped + 1)) ;;
        *)    failed=$((failed + 1)); failures="${failures}$(cat "$rf")
" ;;
    esac
done

echo "format round-trip: passed=$passed, failed=$failed, skipped=$skipped (stable:* entries are the comment + idempotency + AST pass)"
if [ "$failed" -gt 0 ]; then
    printf '\n--- failures (DIVERGE = format changed behavior; COMMENTSLOST / NOTIDEMPOTENT / ASTCHANGED = second pass) ---\n%s' "$failures"
    exit 1
fi
exit 0
