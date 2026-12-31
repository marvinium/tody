#!/usr/bin/env bash
# Build the in-browser engine: the Tody compiler and runtime on Chez Scheme
# compiled to WebAssembly (pb, the portable bytecode machine type, without
# threads). Output: OUT/engine.{js,wasm,data}.
#
#   1. Build Chez Scheme $CHEZ_VERSION twice, once per cache: a native pb
#      build (it compiles our Scheme to pb fasl) and an Emscripten build (its
#      libkernel.a links into the engine). Both are cached across runs.
#   2. Compile the runtime and web/engine/start.ss into tody.boot, and the
#      compiler (emitted from src/ by ./tody) into tody.so.
#   3. Link web/engine/main.c against libkernel.a; the boot files, tody.so,
#      std/ and runtime/chez/ are preloaded into the virtual file system.
#
# Usage: bash scripts/build_engine.sh [OUT]   (default _build/web/engine)
# Environment: TODY_WEB_CACHE (default ~/.cache/tody-web), JOBS (default 8).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
OUT="${1:-_build/web/engine}"
CHEZ_VERSION=10.4.1
CACHE="${TODY_WEB_CACHE:-$HOME/.cache/tody-web}"
CHEZ="$CACHE/chez-$CHEZ_VERSION"
JOBS="${JOBS:-8}"
WORK="_build/web/engine-work"

for tool in git make emcc; do
    command -v "$tool" >/dev/null || { echo "error: $tool not found" >&2; exit 1; }
done
[ -x ./tody ] || { echo "error: ./tody not found; run 'bash build.sh' first" >&2; exit 1; }

mkdir -p "$CACHE"
if [ ! -d "$CHEZ/.git" ]; then
    echo "Cloning Chez Scheme $CHEZ_VERSION..."
    git clone -q --depth 1 --branch "v$CHEZ_VERSION" https://github.com/cisco/ChezScheme.git "$CHEZ"
    (cd "$CHEZ" && git submodule update --init --depth 1 -q)
fi
if [ ! -x "$CHEZ/pb/bin/pb/scheme" ]; then
    echo "Building native pb Chez Scheme (a few minutes)..."
    (cd "$CHEZ" && ./configure --pb >/dev/null && make -j"$JOBS" >/dev/null)
fi
if [ ! -f "$CHEZ/em-pb/boot/pb/libkernel.a" ]; then
    echo "Building Emscripten Chez Scheme..."
    (cd "$CHEZ" && ./configure --pb --emscripten >/dev/null && make -j"$JOBS" >/dev/null)
fi
PB="$CHEZ/pb/bin/pb/scheme"
EMBOOT="$CHEZ/em-pb/boot/pb"

rm -rf "$WORK"
mkdir -p "$WORK/rt" "$WORK/fs/boot" "$WORK/fs/tody/runtime/chez" "$OUT"

cp runtime/chez/{pvec,core,ffi,prims,program}.ss web/engine/start.ss "$WORK/rt/"
./tody emit src/main.tody > "$WORK/rt/tody.ss"

cat > "$WORK/compile.ss" <<'EOF'
(library-directories '(("." . ".")))
(optimize-level 3)
(debug-level 0)
(generate-inspector-information #f)
(generate-procedure-source-information #f)
(define libs '("pvec" "core" "ffi" "prims" "program"))
(for-each (lambda (l) (compile-library (string-append l ".ss") (string-append l ".so"))) libs)
(compile-file "start.ss" "start.so")
(apply make-boot-file "tody.boot" '("scheme")
       (map (lambda (l) (string-append l ".so")) (append libs '("start"))))
(compile-program "tody.ss" "tody.so")
EOF
echo "Compiling the runtime and the compiler to pb..."
(cd "$WORK/rt" && "$PB" -q ../compile.ss < /dev/null > /dev/null)

cp "$EMBOOT/petite.boot" "$EMBOOT/scheme.boot" "$WORK/rt/tody.boot" "$WORK/fs/boot/"
cp "$WORK/rt/tody.so" "$WORK/fs/tody/"
cp runtime/chez/*.ss "$WORK/fs/tody/runtime/chez/"
(cd std && find . -name '*.tody' -not -path './tests/*' | while read -r f; do
    mkdir -p "$ROOT/$WORK/fs/tody/std/$(dirname "$f")"
    cp "$f" "$ROOT/$WORK/fs/tody/std/$f"
done)

echo "Linking the engine..."
emcc -O2 -I"$EMBOOT" web/engine/main.c "$EMBOOT/libkernel.a" "$CHEZ/em-pb/lz4/lib/liblz4.a" \
    -o "$OUT/engine.js" \
    --preload-file "$WORK/fs@/" \
    -sMODULARIZE=1 -sEXPORT_NAME=createEngine -sEXPORT_ES6=0 \
    -sENVIRONMENT=web,worker,node \
    -sINVOKE_RUN=0 -sEXIT_RUNTIME=0 --no-entry \
    -sEXPORTED_FUNCTIONS=_tody_boot,_tody_start,_malloc,_free \
    -sEXPORTED_RUNTIME_METHODS=FS,ccall,stringToUTF8,lengthBytesUTF8,setValue \
    -sALLOW_MEMORY_GROWTH=1 -sINITIAL_MEMORY=64MB -sSTACK_SIZE=4MB -sUSE_ZLIB=1 \
    2> >(grep -v '^cache:INFO\|^system_libs:INFO' >&2)
ls -l "$OUT"/engine.*
