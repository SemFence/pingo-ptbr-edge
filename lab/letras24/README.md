# Pingo 24: o pingo que lê letras, em 24 kHz

Não confundir com o **Pingo 16** (`../letras48-hn/`, 16 kHz), o outro experimento.

**Para usar ou mexer no C, parta do Pingo 24 leve (`../letras24-leve/`)**, o padrão desde 2026-12-25: mesmos pesos, código menor. Esta pasta é a origem dos pesos, do treino e das medições.

Texto puro em português -> voz de 24 kHz, em C, sem fonemizador nem dicionário: Letras 48 + vocoder hn (tons + ruído) de 11 mil, 127 mil parâmetros no total. Tamanho escolhido de ouvido pelo autor em 2026-12-24; ainda não publicado.

```c
#include "pingo.h"
static int tocar(const int16_t *pcm, int n, void *u) { /* até 240 amostras = 10 ms, a 24000 Hz */ return 1; }
pingo_t *p = malloc(sizeof *p);                       /* 92 KiB com AC_MAXTOK=96 */
pingo_falar(p, "São 14h30 e está 25% mais frio.", PINGO_VOZ_FEMININA, 1.0f, tocar, NULL);
```

No computador: `cd c && cc -O2 -o falar falar.c pingo.c pingo_texto.c acoustic.c hn.c -lm && ./falar "Olá!" ola.wav`

**Arquivos**
- `c/`: biblioteca. `hn.c` é o vocoder; `ac_weights.h` (4 bits) e `hn_weights.h` (8 bits) saem de `export_c.py` e `export_hn.py`. `t_hn.c` e `t_ac.c` são só testes.
- `pesos/`: padrão = `voz_l48.pt` (acústico) + `voc_11.pt` (vocoder). Os outros são os tamanhos testados: `voz_l64` ... `voz_l24` e `voc_36`, `voc_18`, `voc_06` (milhares de parâmetros); `voc_36_v1` é só a etapa 1.
- `escuta24.html`: mesma frase no publicado, no Letras 64 de 16 kHz e no Letras 64 de 24 kHz.
- `escuta_tamanhos.html`: compara cinco tamanhos, de 231 mil a 42 mil.
- `tocador.py`: tocador das páginas de escuta (feitas por `pagina24.py`). Funciona também em visualizadores que desligam scripts, como o painel de arquivos do app.

**Treino** (PC 4070, `C:\Users\voce\jobs\pingo-24k`)
1. `pack24.py`: áudio de 24 kHz alinhado aos quadros + 4 features novas (energia em 8-9, 9-10, 10-11 e 11-12 kHz).
2. `starts.py` e `join24.py`: juntam as 24 features aos clipes do `../letras`.
3. `fila24.ps1`: `voz24.py` (acústico) e `train.py` (vocoder, etapa 1) juntos; `pred24.py` (features previstas); `train.py --gan 1` (etapa 2). 1h24 no total.

**Trocar de tamanho:** gere os dois cabeçalhos e recompile, sem mexer no resto do código:

```bash
python export_c.py pesos/voz_l48.pt c/ac_weights.h && python export_hn.py pesos/voc_11.pt c/hn_weights.h
```

A varredura (`varre.ps1` treina, `avalia.ps1` mede cada par no PC, `avalia_wav.py` mede o áudio da biblioteca em C, `wer24.py` faz a tabela) levou 2h47 na 4070.

`hn.py`, `data.py` e `train.py` são cópias de `../vocoder-hn` adaptadas para 24 kHz.

**Testes:** `t_hn.py` (vocoder em C x PyTorch, amostra por amostra), `t_fim.py` (biblioteca inteira x PyTorch, por espectro), `mede.sh` e `mede_c.sh` (WER, nota de som e agudos; precisam das pastas de rascunho em `S` e `W`).

Resultados e limites: seção 9 de `docs/DIARIO.md`.
