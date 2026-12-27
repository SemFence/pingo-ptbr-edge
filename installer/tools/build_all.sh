#!/bin/bash
# Compiles the firmware for every supported board: tools/build_all.sh [ttgo esp32 esp32s3 ...] (esp32p4v1: P4 chips before revision 3; <chip>-emu: variant for tools/qemu_test.py; <chip>-less<bytes>-emu: the same with that much less RAM). Needs ". ~/esp/esp-idf/export.sh" first. Output: firmware/build/<board>/
cd "$(dirname "$0")/../firmware"; [ $# -gt 0 ] || set -- ttgo esp32 esp32s2 esp32s3 esp32c3 esp32c5 esp32c6 esp32c61 esp32h2 esp32p4 esp32p4v1
build() {
    local b=$1 b2 t=$1 x=(); [ $b = ttgo ] && t=esp32 x=(-D PINGO_BOARD=ttgo "-DSDKCONFIG_DEFAULTS=sdkconfig.defaults;sdkconfig.ttgo"); [ $b = esp32p4v1 ] && t=esp32p4 x=("-DSDKCONFIG_DEFAULTS=sdkconfig.defaults;sdkconfig.p4v1"); [[ $b = *-emu ]] && t=${b%%-*} x=(-D PINGO_EMULATOR=1); [[ $b = *-less*-emu ]] && b2=${b#*-less} x=(-D PINGO_EMULATOR=${b2%-emu}); mkdir -p build
    idf.py -B build/$b -D SDKCONFIG=build/$b/sdkconfig -D IDF_TARGET=$t "${x[@]}" build > build/$b.log 2>&1 && echo "ok   $b $(stat -f %z build/$b/pingo_edge.bin 2>/dev/null || stat -c %s build/$b/pingo_edge.bin) bytes" || { echo "FAIL $b"; grep -E "error|overflow|Error" build/$b.log | head -5; return 1; }
}
bad=0; for b in "$@"; do build $b & while [ $(jobs -r | wc -l) -ge 3 ]; do sleep 1; done; done; for j in $(jobs -p); do wait $j || bad=1; done; exit $bad
