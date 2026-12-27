#!/bin/bash
# Changes the dictionary on the board without building or touching the program.
#   ./swap_dictionary.sh PORT dic|mine FILE.dic    dic: in place of the built-in one; mine: your words, asked first
#   ./swap_dictionary.sh PORT dic|mine erase       back to the built-in dictionary
set -e
case "$2" in
    dic) AT=0x200000; ROOM=524288 ;;
    mine) AT=0x280000; ROOM=65536 ;;
    *) sed -n '2,4p' "$0"; exit 1 ;;
esac
command -v esptool.py > /dev/null || . "${IDF_PATH:-$HOME/esp/esp-idf}/export.sh" > /dev/null 2>&1
if [ "$3" = erase ]; then esptool.py --chip esp32 -p "$1" -b 921600 erase_region $AT $ROOM; exit; fi
[ "$(head -c 4 "$3")" = PDIC ] || { echo "$3 is not a .dic file"; exit 1; }
SIZE=$(wc -c < "$3")
[ "$SIZE" -le $ROOM ] || { echo "$3 has $SIZE bytes and the area holds $ROOM"; exit 1; }
esptool.py --chip esp32 -p "$1" -b 921600 write_flash $AT "$3"
