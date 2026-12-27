# pingo em inglês, motor de computador. make TAM=e48|e96 ARCH=znver2 (servidor da lista)
ARCH ?= native
TAM ?= e96
CFLAGS ?= -std=gnu11 -O3 -march=$(ARCH) -ffast-math
SRC = pingo.c en_texto.c acoustic.c hn.c
all: falar_$(TAM) mede_$(TAM)
%_$(TAM): %.c $(SRC) $(wildcard *.h $(TAM)/*.h)
	$(CC) $(CFLAGS) -I. -I$(TAM) -o $@ $< $(SRC) -lm
clean:
	rm -f falar_e* mede_e*
.PHONY: all clean
# for Python: pingo.py
libpingo_$(TAM).so: $(SRC) $(wildcard *.h $(TAM)/*.h)
	$(CC) $(CFLAGS) -flto -shared -fPIC -I. -I$(TAM) -o $@ $(SRC) -lm
