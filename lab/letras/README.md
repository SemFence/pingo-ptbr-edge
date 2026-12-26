# pingo que lê letras (sem dicionário)

Texto puro em português -> voz de 16 kHz, em C, sem fonemizador nem dicionário. Experimento de 2026-12-23, não publicado.

```c
#include "pingo.h"
static int tocar(const int16_t *pcm, int n, void *u) { /* 160 amostras = 10 ms */ return 1; }
pingo_t *p = malloc(sizeof *p);                       /* ~92 KiB com AC_MAXTOK=96 */
pingo_falar(p, "São 14h30 e está 25% mais frio.", PINGO_VOZ_FEMININA, 1.0f, tocar, NULL);
```

No computador: `cd c && cc -O2 -DXS_FAST_MATH -o falar falar.c pingo.c pingo_texto.c acoustic.c fargan_xs_q8.c -lm && ./falar "Olá!" ola.wav`

- `c/`: biblioteca (pesos da largura 48). `pingo_texto.c` escreve por extenso números, R$, %, datas, horas, ordinais, romanos, abreviações e siglas.
- `treino/`: `dump2.mjs` (textos) -> `prep2.py` (alinha letra e som, soma as durações dos fonemas) -> `voz2.py` (treino na GPU) -> `synth.py` / `export_c.py`.
- `pesos/`: checkpoints em float (a última etapa do treino usa 4 bits; aplicar `leve.q4` ou `export_c.py`).
- `escuta.html`: mesma frase no modelo publicado e nos de letras.

Resultados e limites: seção 8 de `docs/DIARIO.md`.
