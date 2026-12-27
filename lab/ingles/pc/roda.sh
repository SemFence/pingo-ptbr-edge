cd "$(dirname "$0")"; mkdir -p pcm
for e in e48 e96; do make TAM=$e ARCH=znver2 mede_$e libpingo_$e.so 2>&1 | grep -E "error|warning"; echo "== $e C"; for i in 1 2 3; do taskset -c 2 ./mede_$e 0 pcm | tail -1; done; done
for e in e48 e96; do echo "== $e Python"; for i in 1 2 3; do taskset -c 2 python3 mede_lista.py ./libpingo_$e.so lista_$e | tail -$((i==3?6:1)); done; done
