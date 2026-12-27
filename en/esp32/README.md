# Pingo English edge on the ESP32

Tested with ESP-IDF 5.5 on a classic ESP32 (TTGO T-Display, 240 MHz, 4 MB of flash, no PSRAM).

```bash
./build.sh /dev/ttyUSB0 /tmp/pingo                          # build, flash, measure, save the board's audio
RAM=1 ./build.sh /dev/ttyUSB0 /tmp/pingo                    # vocoder weights in RAM: faster, uses 79 KB more
DIC=EN_SMALL_DICTIONARY ./build.sh /dev/ttyUSB0 /tmp/pingo  # 7 thousand words instead of 58 thousand
./build.sh - /tmp/pingo                                     # only build
```

## In your own project

Compile `c/*.c` and `../common/en_text.c`, and add `../weights/esp32`, `../weights` and `../common` to the include folders, in this
order. `main/CMakeLists.txt` is a working example.

```c
#include "pingo.h"

static pingo_t p;                                   /* 94 KB: static, not on the stack */

static int play(const int16_t *pcm, int n, void *user) {
    /* give n samples to I2S here; blocking is fine; return 0 to stop */
    return 1;
}

pingo_say(&p, "The door is open.", PINGO_FEMALE, 1.0f, play, NULL);
```

Give the task that speaks a 16 KB stack; the benchmark leaves 10 KB of it free.

| Weights | Working memory | RAM left | Speed | First sound |
|---|---:|---:|---:|---:|
| in flash | 94 KB | 178 KB | 1.73× real time | 66–153 ms |
| in RAM | 94 KB + weights | 99 KB | 3.96× real time | 53–140 ms |

Wi-Fi was off. Other chips of the family were not measured.

## Dictionary in a file

`partitions.csv` keeps two areas for dictionaries: `dic` replaces the built-in one and `mine` holds your own words, looked up first.

```bash
python ../dictionary/make_dictionary.py words.txt -o mine.dic
./swap_dictionary.sh /dev/ttyUSB0 mine mine.dic       # change it without building the firmware again
./swap_dictionary.sh /dev/ttyUSB0 mine erase
```
