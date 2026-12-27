# Pingo pt-BR edge no ESP32

Testado com o ESP-IDF 5.5 num ESP32 comum (TTGO T-Display, 240 MHz, 4 MB de flash, sem PSRAM).

```bash
./build.sh /dev/ttyUSB0 /tmp/pingo            # compila, grava, mede e salva o áudio feito pela placa
RAM=1 ./build.sh /dev/ttyUSB0 /tmp/pingo      # pesos do vocoder na RAM: mais rápido, gasta 79 KB a mais
./build.sh - /tmp/pingo                       # só compila
```

## No seu projeto

Compile `c/*.c` e `../common/pt_text.c`, e ponha `../weights/esp32`, `../weights` e `../common` nas pastas de include, nesta ordem.
`main/CMakeLists.txt` é um exemplo que funciona.

```c
#include "pingo.h"

static pingo_t p;                                   /* 94 KB: estático, não na pilha */

static int tocar(const int16_t *pcm, int n, void *user) {
    /* mande n amostras para o I2S aqui; pode esperar; devolva 0 para parar */
    return 1;
}

pingo_say(&p, "A porta está aberta.", PINGO_FEMALE, 1.0f, tocar, NULL);
```

Dê 16 KB de pilha à tarefa que fala; o teste deixa 10 KB sobrando.

| Pesos do vocoder | Memória de trabalho | RAM livre | Velocidade | Primeiro som |
|---|---:|---:|---:|---:|
| na flash (padrão) | 94 KB | 170 KB | 1,74× o tempo real | 87 a 160 ms |
| na RAM | 94 KB + pesos | 91 KB | 4,03× o tempo real | 74 a 147 ms |

O Wi-Fi estava desligado. Outros chips da família não foram medidos.
