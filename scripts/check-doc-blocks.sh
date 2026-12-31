#!/usr/bin/env bash
# Extract every ```tody block from the docs and verify it compiles and is
# already in `tody format` layout; blocks
# with `pub fn main()` are built, and those followed by an ```output block
# are also run and their stdout compared. Blocks made only of test blocks
# are run as tests. ```tody-fix blocks (SPEC 11: wrong code, then the fix)
# are checked by check_fix_blocks below.
#
# Block conventions:
#   - A block whose first line is `// file: NAME.tody` is saved under that
#     name in the document's work directory, so later blocks can import it.
#   - An ```output block right after a ```tody block (blank lines allowed)
#     is the expected stdout of that program.
#
# Environment:
#   TODY       compiler binary            (default ./tody)
#   BUILD_CMD  build subcommand           (default build)
#   TEST_CMD   test subcommand for test-only blocks (default test);
#              set to empty to build the block and run the binary instead
#   DOCS       documents to scan          (default: README.md docs/tour.md SPEC.md)
#   KEEP=1     keep the work directory
#
# Run from the repository root, inside the Linux container:
#   bash scripts/check-doc-blocks.sh

set -u
# `timeout` is GNU coreutils; macOS has none by default, so run unlimited there.
limit() {
    secs="$1"; shift
    if command -v timeout >/dev/null 2>&1; then timeout "$secs" "$@"; else "$@"; fi
}

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

TODY="${TODY:-./tody}"
BUILD_CMD="${BUILD_CMD:-build}"
TEST_CMD="${TEST_CMD-test}"
DOCS="${DOCS:-README.md docs/tour.md SPEC.md}"

case "$TODY" in
    /*) ;;
    *) TODY="$ROOT/${TODY#./}" ;;
esac
if [ ! -x "$TODY" ]; then
    echo "error: compiler not found: $TODY" >&2
    exit 2
fi

WORK="$(mktemp -d "${TMPDIR:-/tmp}/tody-doc-blocks.XXXXXX")"
cleanup() { [ "${KEEP:-0}" = 1 ] || rm -rf "$WORK"; }
trap cleanup EXIT

pass=0
fail=0
failures=""

report_fail() {
    fail=$((fail + 1))
    failures="$failures
  $1"
    echo "FAIL  $1"
    if [ -n "${2:-}" ]; then
        printf '%s\n' "$2" | sed -n '1,15p' | sed 's/^/      /'
    fi
}

# Splits DOC into DIR/NNN.tody (or the `// file:` name) plus DIR/NNN.meta
# (line number and target file) and DIR/NNN.expected when an output block follows.
extract() {
    awk -v dir="$2" '
        { line[NR] = $0 }
        END {
            n = 0
            i = 1
            while (i <= NR) {
                if (line[i] ~ /^```tody[ \t]*$/) {
                    n++
                    id = sprintf("%03d", n)
                    start = i
                    j = i + 1
                    first = line[j]
                    target = id ".tody"
                    if (first ~ /^\/\/ file: [A-Za-z_][A-Za-z0-9_]*\.tody[ \t]*$/) {
                        target = first
                        sub(/^\/\/ file: /, "", target)
                        sub(/[ \t]*$/, "", target)
                    }
                    src = dir "/" target
                    printf "" > src
                    while (j <= NR && line[j] !~ /^```[ \t]*$/) {
                        print line[j] >> src
                        j++
                    }
                    close(src)
                    meta = dir "/" id ".meta"
                    print start " " target > meta
                    close(meta)
                    k = j + 1
                    while (k <= NR && line[k] ~ /^[ \t]*$/) k++
                    if (k <= NR && line[k] ~ /^```output[ \t]*$/) {
                        ef = dir "/" id ".expected"
                        printf "" > ef
                        k++
                        while (k <= NR && line[k] !~ /^```[ \t]*$/) {
                            print line[k] >> ef
                            k++
                        }
                        close(ef)
                        j = k
                    }
                    i = j + 1
                } else {
                    i++
                }
            }
        }
    ' "$1"
}

# ```tody-fix blocks: every snippet marked `// wrong` (with its unmarked
# continuation lines) must fail `tody check`, every snippet marked `// right`
# must pass, and every `> ` quote line after the block must appear verbatim
# in the output of one of the wrong snippets. Snippets starting with `fn`,
# `pub fn` or `import` go at top level; others go into the body of a
# function that declares the names the examples use.
FIX_HEADER='import std/io
import std/string
import std/file
import std/list

type Color { Red, Green, Blue }
'

# Writes DIR/fixNNN.{w,r}K.snip and DIR/fixNNN.quotes; prints the block ids.
extract_fix() {
    awk -v dir="$2" '
        function flush() {
            if (kind != "") { close(cur) }
            kind = ""
        }
        /^```tody-fix[ \t]*$/ {
            n++; id = sprintf("fix%03d", n); inblock = 1; nw = 0; nr = 0; kind = ""
            start[n] = NR
            next
        }
        inblock && /^```[ \t]*$/ {
            flush(); inblock = 0; inquote = 1
            print id " " start[n] > (dir "/" id ".meta"); close(dir "/" id ".meta")
            printf "" > (dir "/" id ".quotes")
            next
        }
        inblock {
            line = $0
            if (line ~ /\/\/ wrong/) { flush(); nw++; kind = "w"; cur = dir "/" id ".w" nw ".snip" }
            else if (line ~ /\/\/ right/) { flush(); nr++; kind = "r"; cur = dir "/" id ".r" nr ".snip" }
            sub(/[ \t]*\/\/ (wrong|right).*$/, "", line)
            if (kind != "") print line >> cur
            next
        }
        inquote && /^> / {
            q = $0; sub(/^> /, "", q)
            print q >> (dir "/" id ".quotes")
            next
        }
        inquote && !/^[ \t]*$/ { inquote = 0; close(dir "/" id ".quotes") }
    ' "$1"
}

# Wraps a snippet into a checkable file.
fix_program() {
    snip="$1"
    first="$(sed -n '1p' "$snip")"
    printf '%s\n' "$FIX_HEADER"
    case "$first" in
        fn\ *|pub\ fn\ *|import\ *) cat "$snip" ;;
        *)
            echo 'fn fix_context(n: Int, done: Bool, total: Int, color: Color, xs: [Int]) {'
            sed 's/^/    /' "$snip"
            # An expression snippet is the body's value; a discarded one would not compile.
            case "$first" in let\ *) echo '    ()' ;; esac
            echo '}'
            ;;
    esac
}

check_fix_blocks() {
    fdoc="$1"; fdir="$2"
    extract_fix "$fdoc" "$fdir"
    for meta in "$fdir"/fix*.meta; do
        [ -e "$meta" ] || continue
        read -r fid fstart < "$meta"
        label="$fdoc:$fstart (tody-fix)"
        outs="$fdir/$fid.out"
        : > "$outs"
        bad=""
        for snip in "$fdir/$fid".w*.snip; do
            [ -e "$snip" ] || continue
            fix_program "$snip" > "$fdir/fixprog.tody"
            out="$(cd "$fdir" && "$TODY" check fixprog.tody 2>&1)"
            if [ $? -eq 0 ]; then bad="$bad
wrong snippet compiles: $(head -1 "$snip")"; fi
            printf '%s\n' "$out" >> "$outs"
        done
        for snip in "$fdir/$fid".r*.snip; do
            [ -e "$snip" ] || continue
            fix_program "$snip" > "$fdir/fixprog.tody"
            out="$(cd "$fdir" && "$TODY" check fixprog.tody 2>&1)"
            if [ $? -ne 0 ]; then bad="$bad
right snippet fails: $(head -1 "$snip")
$out"; fi
        done
        nq=0
        while IFS= read -r q; do
            [ -z "$q" ] && continue
            nq=$((nq + 1))
            grep -qF -- "$q" "$outs" || bad="$bad
message not reported: $q"
        done < "$fdir/$fid.quotes"
        [ $nq -eq 0 ] && bad="$bad
no quoted message after the block"
        if [ -n "$bad" ]; then
            report_fail "$label" "$bad"
        else
            echo "ok    $label ($nq message(s))"
            pass=$((pass + 1))
        fi
    done
}

for doc in $DOCS; do
    if [ ! -f "$doc" ]; then
        echo "error: no such document: $doc" >&2
        exit 2
    fi
    dir="$WORK/$(printf '%s' "$doc" | tr '/.' '__')"
    mkdir -p "$dir"
    # Each document gets its own directory: `// file:` modules land next to
    # the blocks that import them (imports resolve against the importing
    # file's directory). std/ and the runtime are linked in for $TODY
    # installs whose home is the working directory.
    for d in std runtime bootstrap; do
        [ -e "$ROOT/$d" ] && ln -sfn "$ROOT/$d" "$dir/$d"
    done
    extract "$doc" "$dir"
    mkdir -p "$dir/fix"
    for d in std runtime bootstrap; do
        [ -e "$ROOT/$d" ] && ln -sfn "$ROOT/$d" "$dir/fix/$d"
    done
    check_fix_blocks "$doc" "$dir/fix"

    for meta in "$dir"/*.meta; do
        [ -e "$meta" ] || continue
        id="$(basename "$meta" .meta)"
        read -r start target < "$meta"
        label="$doc:$start"
        src="$dir/$target"

        out="$(cd "$dir" && "$TODY" check "$target" 2>&1)"
        if [ $? -ne 0 ]; then
            report_fail "$label check" "$out"
            continue
        fi

        formatted="$(cd "$dir" && "$TODY" format "$target" 2>&1)"
        if [ "$formatted" != "$(cat "$src")" ]; then
            report_fail "$label format" "$(printf '%s\n' "$formatted" | diff "$src" - )"
            continue
        fi

        has_main=0
        has_test=0
        grep -q '^pub fn main()' "$src" && has_main=1
        grep -q '^test "' "$src" && has_test=1
        exe="$dir/$id.bin"

        if [ $has_main = 1 ]; then
            out="$(cd "$dir" && "$TODY" "$BUILD_CMD" "$target" -o "$exe" 2>&1)"
            if [ $? -ne 0 ]; then
                report_fail "$label build" "$out"
                continue
            fi
            if [ -f "$dir/$id.expected" ]; then
                actual="$(cd "$dir" && limit 30 "$exe" 2>&1 > "$dir/$id.actual")"
                rc=$?
                if [ $rc -ne 0 ]; then
                    report_fail "$label run (exit $rc)" "$actual"
                    continue
                fi
                if ! cmp -s "$dir/$id.expected" "$dir/$id.actual"; then
                    report_fail "$label output" "$(diff "$dir/$id.expected" "$dir/$id.actual")"
                    continue
                fi
                echo "ok    $label (ran)"
            else
                echo "ok    $label (built)"
            fi
        elif [ $has_test = 1 ]; then
            if [ -n "$TEST_CMD" ]; then
                out="$(cd "$dir" && limit 60 "$TODY" "$TEST_CMD" "$target" 2>&1)"
            else
                out="$(cd "$dir" && "$TODY" "$BUILD_CMD" "$target" -o "$exe" 2>&1 && limit 60 "$exe" 2>&1)"
            fi
            if [ $? -ne 0 ]; then
                report_fail "$label test" "$out"
                continue
            fi
            echo "ok    $label (tests)"
        else
            echo "ok    $label (checked)"
        fi
        pass=$((pass + 1))
    done
done

echo
echo "doc blocks: $pass passed, $fail failed"
if [ $((pass + fail)) -eq 0 ]; then
    echo "error: no tody blocks found" >&2
    exit 1
fi
if [ $fail -ne 0 ]; then
    printf 'failures:%s\n' "$failures"
    exit 1
fi
