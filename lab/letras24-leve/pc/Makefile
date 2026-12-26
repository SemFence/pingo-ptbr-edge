# motor para computador: mesmos pesos e mesmo som de ../c. No servidor da lista: make ARCH=znver2
ARCH ?= native
CFLAGS ?= -std=gnu11 -O3 -march=$(ARCH) -ffast-math
SRC = pingo.c pingo_texto.c acoustic.c hn.c
falar: falar.c $(SRC) $(wildcard *.h)
	$(CC) $(CFLAGS) -o $@ falar.c $(SRC) -lm
mede: mede.c $(SRC) $(wildcard *.h)
	$(CC) $(CFLAGS) -o $@ mede.c $(SRC) -lm
clean:
	rm -f falar mede
.PHONY: clean
