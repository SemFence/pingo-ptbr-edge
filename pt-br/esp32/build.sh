#!/bin/bash
# Builds, flashes and measures the benchmark on a classic ESP32 with ESP-IDF 5.5.
#   ./build.sh PORT OUTDIR        PORT "-" only builds
# Options, as variables before the command:
#   RAM=1                    copy the vocoder's weights to RAM (default: read from flash)
#   LETTERS=64..254          letters read at a time (default 96)
#   CORES=1                  one core instead of two
set -e
[ $# -ge 2 ] || { sed -n '2,7p' "$0"; exit 1; }
HERE="$(cd "$(dirname "$0")" && pwd)"
. "${IDF_PATH:-$HOME/esp/esp-idf}/export.sh" > /dev/null 2>&1
mkdir -p "$2"; OUT="$(cd "$2" && pwd)"
printf "CONFIG_PINGO_WEIGHTS_IN_RAM=%s\nCONFIG_PINGO_LETTERS_AT_A_TIME=%s\n" \
    "$([ "${RAM:-0}" = 1 ] && echo y || echo n)" "${LETTERS:-96}" > "$OUT/options"
DEFS="$([ "${CORES:-2}" = 2 ] && echo PINGO_TWO_CORES=1 || echo PINGO_ONE_CORE=1)"
rm -f "$OUT/sdkconfig"
idf.py -C "$HERE" -B "$OUT/build" -D SDKCONFIG="$OUT/sdkconfig" \
    -D SDKCONFIG_DEFAULTS="$HERE/sdkconfig.defaults;$HERE/sdkconfig.qio;$OUT/options" \
    -D PINGO_CODE_IN_RAM=1 -D PINGO_DEFS="$DEFS" build > "$OUT/build.log" 2>&1 || { tail -30 "$OUT/build.log"; exit 1; }
echo "firmware: $(wc -c < "$OUT/build/pingo_ptbr.bin") bytes, $(grep -c 'warning:' "$OUT/build.log" || true) warnings"
[ "$1" = "-" ] && exit
(cd "$OUT/build" && esptool.py --chip esp32 -p "$1" -b 921600 write_flash @flash_args) > "$OUT/flash.log" 2>&1 \
    || { tail -5 "$OUT/flash.log"; exit 1; }
python "$HERE/receive.py" "$1" "$OUT/audio"
