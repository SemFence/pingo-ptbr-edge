# Pingo 16: Letras 48 + vocoder hn, em C, 16 kHz

Experimento preterido: o escolhido de ouvido foi o **Pingo 24** (`../letras24`, 24 kHz).

Texto puro em português -> voz de 16 kHz, sem dicionário nem fonemizador. 151.118 parâmetros (acústico 115.985, vocoder 35.133). Experimento de 2026-12-24, não publicado, não medido em placa.

    cd c && make && ./falar "São 14h30 e está 25% mais frio." ola.wav 0      # voz 0 feminina, 1 masculina

| | edge publicado | este |
|---|---:|---:|
| Compilado para ESP32 (-O2), modelo + código | 276,7 KiB (recebe fonemas) | **122,7 KiB** (já lê texto) |
| Firmware mínimo | 448.688 bytes | 298.048 bytes |
| RAM para 96 letras/fonemas | ~209 KiB (113 são pesos do vocoder) | ~102 KiB |
| Instruções por segundo de fala no ESP32 emulado | 537 milhões | 113 milhões |
| Velocidade no Mac, 1 núcleo, sem vetorizar | 53x | 250x |
| WER, 100 frases por voz (F / M) | 0,81% / 1,05% | 1,09% / 0,90% |
| DNSMOS geral, 100 frases por voz (F / M) | 2,74 / 2,86 | 3,01 / 3,11 |

**Efeito dos 16 bits:** com escalas e vetores em 32 bits, WER 0,90% / 0,86% e DNSMOS 3,00 / 3,10. São ~5 palavras a menos em ~4.200, dentro da variação do teste (~0,2 ponto).

**Emulador:** QEMU com relógio preso às instruções (`-icount shift=2`), `-O3 -ffast-math`. Com 1 instrução por ciclo a 240 MHz, a conta dá 0,45x o tempo real para o publicado (medido na TTGO: 0,47x) e 2,1x para este. É estimativa: aqui todos os pesos ficam na flash, e a espera por ela não entra na conta.

**Arquivos**
- `c/`: biblioteca. `acoustic.c` e `pingo_texto.c` vêm de `../letras24/c`; `hn.c` de `../vocoder-hn/c`. `meia.h`: escalas e vetores em 16 bits (-10 KiB; `-DPINGO_F32` volta aos 32 bits, só para comparar).
- `para_meia.py ENTRADA.h SAIDA.h`: converte `../letras/c/ac_weights.h` (de `../letras/treino/export_c.py`) e `../vocoder-hn/c/hn_weights.h` (de `../vocoder-hn/exporta_c.py`).
- `testes/confere.py PASTA`: C contra PyTorch. Em 32 bits, features iguais e harmônicos a -64 dB ou menos; em 16 bits, features a 0,0006 desvio e harmônicos a -57 dB.
