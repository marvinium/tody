#!/bin/sh
# Self-hosting fixpoint.
#
#   stage1 = ./tody        builds src/main.tody -> tody.stage1
#   stage2 = tody.stage1   builds src/main.tody -> tody.stage2
#   stage3 = tody.stage2   builds src/main.tody -> tody.stage3
#
# Fixpoint: the Scheme programs that the three stages print for
# src/main.tody (`tody emit`) are byte-identical. The ELF files themselves
# are not compared: Chez boot files are not byte-reproducible. Also checks
# that bootstrap/tody.ss equals that program. The stage binaries are
# deleted at the end unless KEEP=1.
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export TODY_HOME="$ROOT"
SEED="${TODY_SEED:-./tody}"
ENTRY=src/main.tody
KEEP="${KEEP:-0}"

md5_of() {
    if command -v md5sum >/dev/null 2>&1; then md5sum "$1" | cut -d' ' -f1
    else md5 -q "$1"; fi
}
# GNU time (Linux) reports wall time and peak RSS; BSD time (macOS) has no -f.
gnu_time() { [ -x /usr/bin/time ] && /usr/bin/time -f '' true >/dev/null 2>&1; }

stage() {
    n="$1"; compiler="$2"
    echo "[$n/3] tody.stage$n <- $compiler"
    if gnu_time; then
        set -- /usr/bin/time -f "      %e s wall, %M KB max RSS" "$compiler"
    else
        set -- "$compiler"
    fi
    "$@" build "$ENTRY" -o "tody.stage$n" > "tody.stage$n.log" 2>&1 \
        || { tail -20 "tody.stage$n.log" >&2; echo "fixpoint: stage $n failed" >&2; exit 1; }
    [ "$1" = /usr/bin/time ] && tail -1 "tody.stage$n.log"
    rm -f "tody.stage$n.log"
}

stage 1 "$SEED"
stage 2 ./tody.stage1
stage 3 ./tody.stage2

for n in 1 2 3; do ./tody.stage$n emit "$ENTRY" > "tody.stage$n.ss"; done
m1=$(md5_of tody.stage1.ss); m2=$(md5_of tody.stage2.ss); m3=$(md5_of tody.stage3.ss)
echo "emit md5: stage1 $m1"
echo "          stage2 $m2"
echo "          stage3 $m3"
rc=0
if [ "$m1" = "$m2" ] && [ "$m2" = "$m3" ]; then
    echo "fixpoint: OK (three stages emit the same program)"
else
    echo "fixpoint: FAILED (the stages emit different programs)" >&2
    rc=1
fi
if cmp -s tody.stage3.ss bootstrap/tody.ss; then
    echo "fixpoint: bootstrap/tody.ss matches"
else
    echo "fixpoint: bootstrap/tody.ss is stale; run 'bash build.sh bootstrap-update'" >&2
    rc=1
fi
rm -f tody.stage1.ss tody.stage2.ss tody.stage3.ss
[ "$KEEP" = 1 ] || rm -f tody.stage1 tody.stage2 tody.stage3
exit $rc
