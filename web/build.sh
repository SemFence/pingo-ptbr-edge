#!/bin/bash
# Builds pt.wasm and en.wasm from ../pt-br and ../en. Needs Emscripten (emcc).
set -e; cd "$(dirname "$0")"
build() {
    emcc -std=gnu11 -Os -ffast-math -msimd128 -I../$2/c -I../$2/common -I../$2/weights pingo_wasm.c ../$2/c/{pingo,acoustic,hn}.c ../$2/common/$1_text.c \
        --no-entry -sSTANDALONE_WASM -sALLOW_MEMORY_GROWTH=0 -sSTACK_SIZE=262144 -sINITIAL_MEMORY=4194304 -o $1.wasm
    chmod 644 $1.wasm
}
build pt pt-br & a=$!; build en en & wait $a; wait $!; ls -l *.wasm
