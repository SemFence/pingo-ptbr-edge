#!/bin/bash
# ./troca_dicionario.sh PORTA dic|meu ARQUIVO.dic   grava so o dicionario, sem recompilar nem mexer no programa
# ./troca_dicionario.sh PORTA dic|meu apaga         volta ao dicionario embutido
set -e; case "$2" in dic) E=0x200000; T=524288;; meu) E=0x280000; T=65536;; *) sed -n 2,3p "$0"; exit 1;; esac
command -v esptool.py > /dev/null || . ~/esp/esp-idf/export.sh > /dev/null 2>&1
if [ "$3" = apaga ]; then esptool.py --chip esp32 -p "$1" -b 921600 erase_region $E $T; exit; fi
[ "$(head -c 4 "$3")" = PDIC ] || { echo "$3 nao e um .dic"; exit 1; }
N=$(wc -c < "$3"); [ "$N" -le $T ] || { echo "$3 tem $N bytes e a area tem $T"; exit 1; }
esptool.py --chip esp32 -p "$1" -b 921600 write_flash $E "$3"
