# fala_tam.sh HEADERS_DIR OUT_DIR LETTERS_VOCODER ...: speaks the 10 listening sentences with the C library at each size (HEADERS_DIR has ac_<letters>.h and hn_<vocoder>.h).
H=$1; O=$2; shift 2; c=$(cd "$(dirname "$0")" && pwd)/c; F=$c/../../letras/treino/frases.txt
um() { t=$(mktemp -d); cp $c/{pingo,pingo_texto,acoustic,hn}.[ch] $c/falar.c $t/; cp $H/ac_${1%_*}.h $t/ac_weights.h; cp $H/hn_${1#*_}.h $t/hn_weights.h
  cc -O2 -Wall -Wextra -o $t/falar $t/{falar,pingo,pingo_texto,acoustic,hn}.c -lm || return 1; for v in 0 1; do mkdir -p $O/$1/$v; $t/falar -l $F $O/$1/$v $v > /dev/null || return 1; done; echo "$1 $(ls $O/$1/0 $O/$1/1 | grep -c wav) frases"; }
for q in "$@"; do um $q & done; wait
