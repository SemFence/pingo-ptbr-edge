# Pingo edge

Speech that runs inside a **plain ESP32**, in **English** and **Brazilian Portuguese**. Text goes in, 24 kHz speech comes out, in plain C, with no internet and no PSRAM. *[Em português](README.md)*

**Try it:** [install it on an ESP32 from the browser](https://semfence.github.io/pingo-edge-ttgo/?lang=en) · [listen in the browser, no board needed](https://huggingface.co/spaces/semfence/pingo-ptbr-demo)

| | English | Portuguese |
|---|---|---|
| Folder | [`en/`](en/) (1.0.2) | [`pt-br/`](pt-br/) (2.0.1) |
| Hugging Face | [pingo-en-edge](https://huggingface.co/semfence/pingo-en-edge) | [pingo-ptbr-edge](https://huggingface.co/semfence/pingo-ptbr-edge) |
| Parameters | 203,014 | 199,318 |
| Weights | 150 KiB | 148 KiB |
| How it reads | rules and a built-in dictionary (296 KiB, or 111 KiB for the small one) | straight from the letters, no dictionary |
| ESP32 at 240 MHz, weights in RAM | 3.96× real time | 4.03× |
| ESP32 at 240 MHz, weights in flash | 1.73× | 1.74× |
| Voices | female and male | female and male |

Speeds were measured on a TTGO T-Display V1 with the example firmware of each folder and Wi-Fi off.

## What is here

| Folder | What it is |
|---|---|
| [`en/`](en/), [`pt-br/`](pt-br/) | each complete model: weights, C engine for computers and for the ESP32, Python package, samples, training and evaluation |
| [`installer/`](installer/) | firmware with both languages, and the page that installs it (notes in Portuguese) |
| [`web/`](web/) | both models in WebAssembly, to `import` in a web page |
| [`lab/`](lab/) | experiments, in Portuguese |

Version 1 (379,814 parameters, 16 kHz, Portuguese only) left the root and is kept at the [`v1` tag](https://github.com/SemFence/pingo-ptbr-edge/tree/v1).

## License

Free for noncommercial use. **Commercial use needs written permission from [SemFence](https://semfence.com).** See [LICENSE.md](LICENSE.md); third-party parts are listed in [THIRD_PARTY.md](THIRD_PARTY.md).
