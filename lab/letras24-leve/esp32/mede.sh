#!/bin/bash
# ./mede.sh PORTA PASTA_TEMPORARIA [simples|qio|ram]   compila, grava e mede; PORTA "-" so compila
# simples: C puro, tudo na flash DIO | qio: flash com 4 fios | ram: qio + vocoder e codigo quente na RAM
set -e; export DEVELOPER_DIR=/Library/Developer/CommandLineTools; D="$(cd "$(dirname "$0")" && pwd)"; V="${3:-simples}"; mkdir -p "$2"; O="$2/$V"; . ~/esp/esp-idf/export.sh > /dev/null 2>&1
C="$D/sdkconfig.defaults"; R=0; [ "$V" = simples ] || C="$C;$D/sdkconfig.qio"; [ "$V" = ram ] && R=1
idf.py -C "$D" -B "$O" -D SDKCONFIG="$O/sdkconfig" -D SDKCONFIG_DEFAULTS="$C" -D PINGO_RAM=$R build > "$O.build.log" 2>&1 || { grep -iE "error:|overflow" "$O.build.log" | cut -c1-300 | head; tail -3 "$O.build.log" | cut -c1-300; exit 1; }
echo "$V: $(stat -f %z "$O/pingo24_leve.bin") bytes, $(grep -cE "warning:" "$O.build.log" || true) avisos"
[ "$1" = "-" ] || { (cd "$O" && esptool.py --chip esp32 -p "$1" -b 921600 write_flash @flash_args) > "$O.flash.log" 2>&1 || { tail -5 "$O.flash.log"; exit 1; }; python "$D/recebe.py" "$1" "$O.audio"; }
