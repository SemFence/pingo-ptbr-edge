# make            builds ./say and ./libpingo.so for this computer
# make ARCH=...   any -march value, e.g. znver2
ARCH ?= native
CFLAGS ?= -std=gnu11 -O3 -march=$(ARCH) -ffast-math
WEIGHTS ?= ../weights
SRC = pingo.c acoustic.c hn.c ../common/en_text.c
INC = -I. -I../common -I$(WEIGHTS)
DEPS = $(SRC) $(wildcard *.h ../common/*.h $(WEIGHTS)/*.h)

all: say bench libpingo.so
say bench: %: %.c $(DEPS)
	$(CC) $(CFLAGS) $(INC) -o $@ $< $(SRC) -lm
libpingo.so: $(DEPS)
	$(CC) $(CFLAGS) -shared -fPIC $(INC) -o $@ $(SRC) -lm
clean:
	rm -f say bench libpingo.so
.PHONY: all clean
