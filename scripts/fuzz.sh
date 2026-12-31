#!/bin/sh
# Differential fuzzing: random well-typed programs (scripts/ref/gen.py), each checked against
# its own expected output, the reference interpreter, and the safe and unsafe builds
# (scripts/ref/difftest.py). See docs/testing.md.
#
#   sh scripts/fuzz.sh [COUNT] [SEED]
#
# COUNT programs (default 200, each printed in three forms), starting at SEED (default: random).
# Failing programs are kept in fuzz-failures/ with their three runs. Exit code 1 on any failure.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 2
COUNT="${1:-200}"
SEED="${2:-$(od -An -N4 -tu4 /dev/urandom | tr -d ' ')}"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/tody-fuzz.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT
echo "fuzz: $COUNT programs from seed $SEED"
python3 -I scripts/ref/gen.py --seed "$SEED" --count "$COUNT" --out "$WORK" || exit 2
python3 -I scripts/ref/difftest.py --quiet --keep "$ROOT/fuzz-failures" "$WORK"
