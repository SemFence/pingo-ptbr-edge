#!/bin/bash
# ./mede.sh PORTA PASTA_TEMPORARIA VARIANTE PASTA_DE_PESOS [1|2 nucleos]   compila, grava e mede; PORTA "-" so compila
# simples: C puro, tudo na flash DIO | qio: flash com 4 fios | ram: qio + vocoder e codigo quente na RAM
# DIC=EN_DICIONARIO_PEQUENO ou DIC=EN_SEM_DICIONARIO antes do comando: menos flash, veja c/en_texto.h
set -e; export DEVELOPER_DIR=/Library/Developer/CommandLineTools; D="$(cd "$(dirname "$0")" && pwd)"; V="${3:-ram}"; P="$(cd "$4" && pwd)"; N="${5:-2}"; mkdir -p "$2"; O="$2/$V$N-$(basename "$P")${DIC:+-$DIC}"; . ~/esp/esp-idf/export.sh > /dev/null 2>&1
C="$D/sdkconfig.defaults"; R=0; [ "$V" = simples ] || C="$C;$D/sdkconfig.qio"; [ "$V" = ram ] && R=1
idf.py -C "$D" -B "$O" -D SDKCONFIG="$O/sdkconfig" -D SDKCONFIG_DEFAULTS="$C" -D PINGO_RAM=$R -D PINGO_PESOS="$P" -D PINGO_TOK=${TOK:-96} -D PINGO_DEFS="$([ $N = 2 ] && echo PINGO_DOIS_NUCLEOS=1 || echo UM=1)${DIC:+;$DIC=1}" build > "$O.build.log" 2>&1 || { grep -iE "error:|overflow" "$O.build.log" | cut -c1-300 | head; tail -3 "$O.build.log" | cut -c1-300; exit 1; }
echo "$V: $(stat -f %z "$O/pingo_en.bin") bytes, $(grep -cE "warning:" "$O.build.log" || true) avisos"
[ "$1" = "-" ] || { (cd "$O" && esptool.py --chip esp32 -p "$1" -b 921600 write_flash @flash_args) > "$O.flash.log" 2>&1 || { tail -5 "$O.flash.log"; exit 1; }; python "$D/recebe.py" "$1" "$O.audio"; }
