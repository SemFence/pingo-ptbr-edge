# Pingo 24 leve na TTGO: medição

`./mede.sh /dev/cu.usbserial-XXXX PASTA_TEMPORARIA [simples|qio|ram]` compila, grava, mede e traz o áudio pela USB (921600 baud). Precisa do ESP-IDF 5.5 em `~/esp/esp-idf`. A placa fica com este firmware de teste.

TTGO T-Display V1 (ESP32-D0WDQ6, 240 MHz, sem PSRAM), 2026-12-25, 3 frases por voz, 25,4 s de fala, **um núcleo**, C da biblioteca sem mudança:

| Variante | O que muda | Tempo real | Primeiro som |
|---|---|---:|---:|
| `simples` | tudo na flash, DIO | 1,09x | 84 a 304 ms |
| `qio` | flash com 4 fios | 1,30x | 73 a 292 ms |
| **`ram`** | qio + vocoder e código do leitor na RAM (`main/ram.lf`) | **1,66x** | 63 a 281 ms |

Por segundo de fala na `ram`: leitura 50 ms, decodificador 302, vocoder 252. RAM: `pingo_t` 92 KiB + pilha (8,8 KiB usados de 16); sobram ~176 KB antes da pilha e do áudio. O áudio da placa bate com o do Mac a -68 dB ou menos nas 6 frases, nas três variantes.
