#!/bin/sh
# Build the Tody compiler.
#
# The compiler is written in Tody and compiles through Chez Scheme into a
# single-file ELF. bootstrap/tody.ss is the Scheme program the compiler
# prints for its own source (`tody emit src/main.tody`); with it a fresh
# clone needs nothing but Chez Scheme and a C toolchain:
#
#   no ./tody:  scheme runs bootstrap/tody.ss to build ./tody from src/,
#               then that ./tody rebuilds itself
#   ./tody:     ./tody rebuilds itself from src/
#
# Usage: bash build.sh [build|rebuild|bootstrap-update|bootstrap-check|test|selftest]
set -e

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
export TODY_HOME="$ROOT"
SNAPSHOT=bootstrap/tody.ss

for f in std/io.tody runtime/chez/core.ss src/main.tody; do
    [ -f "$f" ] || { echo "error: $ROOT/$f is missing" >&2; exit 1; }
done

require_tody() {
    [ -x ./tody ] || { echo "error: ./tody not found; run 'bash build.sh' first" >&2; exit 1; }
}

# Build ./tody from src/ with compiler command "$@" and swap it in.
build_with() {
    if "$@" build src/main.tody -o tody.new; then
        mv tody.new tody
    else
        rm -f tody.new
        echo "error: building ./tody failed" >&2
        exit 1
    fi
}

# The Chez Scheme executable: $TODY_CHEZ, else scheme (Debian), chez
# (Homebrew) or chezscheme, whichever is on PATH.
chez_exe() {
    if [ -n "${TODY_CHEZ:-}" ]; then echo "$TODY_CHEZ"; return 0; fi
    for c in scheme chez chezscheme; do
        if command -v "$c" >/dev/null 2>&1; then echo "$c"; return 0; fi
    done
    echo "error: Chez Scheme not found (looked for scheme, chez, chezscheme; or set TODY_CHEZ)" >&2
    exit 1
}

# True when $1 exists and runs here: a ./tody built on another platform
# (the same tree shared with a Linux container) fails with 126/127.
runnable() {
    [ -x "$1" ] || return 1
    "$1" >/dev/null 2>&1
    rc=$?
    [ $rc -ne 126 ] && [ $rc -ne 127 ]
}

seed_from_snapshot() {
    CHEZ=$(chez_exe)
    [ -f "$SNAPSHOT" ] || { echo "error: $SNAPSHOT is missing" >&2; exit 1; }
    echo "Building ./tody from $SNAPSHOT..."
    build_with "$CHEZ" --libdirs runtime/chez --program "$SNAPSHOT"
}

# 0 when the snapshot equals what the current source emits.
snapshot_current() {
    ./tody emit src/main.tody > tody.emit.ss
    if cmp -s tody.emit.ss "$SNAPSHOT"; then rm -f tody.emit.ss; return 0
    else rm -f tody.emit.ss; return 1; fi
}

case "${1:-build}" in
    build|rebuild)
        runnable ./tody || seed_from_snapshot
        echo "Rebuilding ./tody..."
        build_with ./tody
        echo "Done. Binary at: $ROOT/tody"
        if ! snapshot_current; then
            echo "note: $SNAPSHOT differs from src/; run 'bash build.sh bootstrap-update'" >&2
        fi
        ;;
    bootstrap-update)
        require_tody
        ./tody emit src/main.tody > "$SNAPSHOT.new"
        mv "$SNAPSHOT.new" "$SNAPSHOT"
        # The snapshot must reproduce itself: the compiler it builds emits it again.
        rm -rf build.bootstrap && mkdir build.bootstrap
        "$(chez_exe)" --libdirs runtime/chez --program "$SNAPSHOT" build src/main.tody -o build.bootstrap/tody
        build.bootstrap/tody emit src/main.tody > build.bootstrap/tody.ss
        if cmp -s build.bootstrap/tody.ss "$SNAPSHOT"; then
            rm -rf build.bootstrap
            echo "Updated $SNAPSHOT ($(wc -c < "$SNAPSHOT") bytes); it reproduces itself."
        else
            echo "error: the compiler built from $SNAPSHOT emits a different program (kept in build.bootstrap/)" >&2
            exit 1
        fi
        ;;
    bootstrap-check)
        require_tody
        if snapshot_current; then echo "$SNAPSHOT matches src/"
        else echo "error: $SNAPSHOT differs from 'tody emit src/main.tody'" >&2; exit 1; fi
        ;;
    test)
        require_tody
        sh scripts/test.sh
        ;;
    selftest)
        require_tody
        for f in src/*.tody std/*.tody; do
            ./tody check "$f" > /dev/null || { echo "error: ./tody check $f failed" >&2; exit 1; }
        done
        ./tody build tests/hello_world.tody -o tody.selftest
        out=$(./tody.selftest); rm -f tody.selftest
        [ "$out" = "hello world" ] || { echo "error: hello_world printed '$out'" >&2; exit 1; }
        echo "OK — ./tody checks src/ and std/ and builds a working program."
        ;;
    *)
        echo "usage: bash build.sh [build|rebuild|bootstrap-update|bootstrap-check|test|selftest]" >&2
        echo "" >&2
        echo "  build             build ./tody (from $SNAPSHOT when ./tody is missing)" >&2
        echo "  rebuild           same as build" >&2
        echo "  bootstrap-update  regenerate $SNAPSHOT from src/ and verify it reproduces itself" >&2
        echo "  bootstrap-check   fail when $SNAPSHOT differs from src/" >&2
        echo "  test              run the whole test suite (scripts/test.sh)" >&2
        echo "  selftest          check src/ and std/, build and run hello_world" >&2
        exit 2
        ;;
esac
