# Pingo 24 leve: o Pingo 24 com dois truques do Pingo 16

**Versão padrão do pingo que lê letras, escolhida pelo autor em 2026-12-25.** Mesma rede e mesmos pesos do Pingo 24 (`../letras24`, que fica como origem dos pesos e referência), em 24 kHz. Só muda o C. Ainda sem commit, não publicada e não medida em placa.

    cd c && make && ./falar "São 14h30 e está 25% mais frio." ola.wav 0      # voz 0 feminina, 1 masculina

**O que mudou**
1. `hn.c`: os tons saem de uma tabela com um ciclo da voz (uma FFT inversa por quadro, lida com 4 pontos), em vez de somar tom por tom. Junto, uma exponencial aproximada (erro < 1e-4).
2. `meia.h`: escalas e vetores em 16 bits. `-DPINGO_F32` volta aos 32 bits, só para comparar.

| | Pingo 24 | Pingo 24 leve |
|---|---:|---:|
| Compilado para ESP32 (`-O2`) | 105,7 KiB | **98,3 KiB** |
| Firmware mínimo | 279.840 bytes | 273.232 bytes |
| Milhões de instruções por segundo de fala, F / M | 106 / 111 | **98 / 98** |
| RAM (`pingo_t` + fixa) | 100 KiB | 100 KiB |
| WER, 100 frases por voz, F / M | 1,05% / 1,09% | 1,09% / 0,95% |
| DNSMOS, 100 frases por voz, F / M | 3,10 / 3,04 | 3,11 / 3,05 |

**Conferência:** com 32 bits, 200 frases batem com o Pingo 24 a -68 dB ou menos, e o vocoder bate com o PyTorch a -96 dB (`testes/t_hn.py ../letras24/pesos/voc_11.pt`, caminho absoluto). Com 16 bits, 41% das frases mudam um pouco de duração e a onda não bate amostra por amostra; WER e DNSMOS ficam iguais.

**Onde estão as instruções** (voz masculina, 97 milhões): leitura 9, decodificador 49, vocoder 39. Próximo corte provável: a exponencial do decodificador (`expf` custa ~159 instruções, ~700 por quadro). Estimativa: uns 10 milhões a menos.

**Refazer os pesos:** `python para_meia.py ../letras24/c/ac_weights.h c/ac_weights.h`, e o mesmo com `hn_weights.h`.
