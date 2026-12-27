# Pingo pt-BR edge

Brazilian Portuguese text-to-speech in **199,318 parameters (148 KiB of weights)**. Plain text goes in, 24 kHz speech comes out, in plain C
with no libraries and **no dictionary**: the model reads letters. It speaks on a **classic ESP32** faster than real time and on one
desktop CPU core at about 800× real time. Main page, with samples and training details: [README.md](README.md) (Portuguese).

> **License:** free for non-commercial use. **Commercial use needs written permission from SemFence**: [details](LICENSE-WEIGHTS.md), contact
> at [semfence.com](https://semfence.com).

English model: [pingo-en-edge](https://huggingface.co/semfence/pingo-en-edge).

## Quick start

```bash
pip install https://huggingface.co/semfence/pingo-ptbr-edge/resolve/main/dist/pingo_ptbr-2.0.1.tar.gz
python -m pingo_ptbr "São 14h30 e está 25% mais frio." ola.wav
```

```python
from pingo_ptbr import Pingo
Pingo(voice="male").save("Olá, eu sou um modelo bem pequeno.", "ola.wav")
```

```c
#include "pingo.h"

static int play(const int16_t *pcm, int n, void *user) { return 1; }   /* gets up to 240 samples */

static pingo_t p;
pingo_say(&p, "Olá!", PINGO_FEMALE, 1.0f, play, NULL);
```

ESP32, with ESP-IDF 5.5: `cd esp32 && ./build.sh /dev/ttyUSB0 /tmp/pingo` (add `RAM=1` in front for the faster option).

## Measurements

| | Version 1 | **Version 2** |
|---|---:|---:|
| Parameters | 379,814 | **199,318** |
| Audio | 16 kHz | **24 kHz** |
| Input | phonemes, dictionary outside the chip | **plain text, on the chip** |
| Word error rate, female / male | 0.81% / 1.09% | **0.81% / 0.48%** |
| Same, ESP32 code | 0.81% / 1.05% | 1.00% / **0.52%** |
| DNSMOS, female / male | 2.8 / 2.9 | **3.12 / 3.09** |
| Speed on the same ESP32 | 1.12× | **1.74× (weights in flash), 4.03× (in RAM)** |

Word errors: 100 MiniMax sentences per voice, Whisper large-v3-turbo, normalizer of the Open TTS Leaderboard. DNSMOS: 40 of those
sentences per voice. Board: TTGO T-Display, classic ESP32 at 240 MHz, two cores, no PSRAM, Wi-Fi off; 170 KB of RAM left with the weights
in flash, 91 KB with them in RAM; firmware 354 KB; first sound in 74 to 160 ms.

## Limitations

- Brazilian Portuguese only, two voices, no voice cloning.
- There is no dictionary, so rare words, names and foreign words may be mispronounced.
- Only the classic ESP32 was measured. Windows: use WSL.

Version 1 (16 kHz, JavaScript, WebAssembly, PyTorch and MLX) stays at the
[`v1` tag](https://huggingface.co/semfence/pingo-ptbr-edge/tree/v1), under CC BY 4.0. Made by **SemFence**. The voices are synthetic: please tell
listeners that the speech is generated.
