CFLAGS ?= -O2 -Wall -Wextra
SRC = pingo.c pingo_texto.c acoustic.c hn.c
falar: falar.c $(SRC) $(wildcard *.h)
	$(CC) $(CFLAGS) -o $@ falar.c $(SRC) -lm
clean:
	rm -f falar
.PHONY: clean
