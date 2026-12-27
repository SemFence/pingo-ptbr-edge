# Pingo 24 leve para computador

Mesmos pesos e mesmo som de `../c`, com contas para AVX2/NEON: pesos abertos em float ao iniciar e FFT vetorial. O ESP32 continua usando `../c`.

`make && ./falar "Olá!" ola.wav 0`; `make mede && ./mede 0 PASTA` mede como o small_tts_bench (5 textos em português, mediana de 3, 1 thread). Os outros arquivos são links para `../c`.

Ryzen 5 5600GT (Zen 3, AVX2), Linux no WSL, 1 thread, 2026-12-25:

| | primeiro som | velocidade | memória do programa |
|---|---:|---:|---:|
| `../c`, `-O2` | 3,21 ms | 183x | 3,3 MB |
| `../c`, `-O3 -march=native -ffast-math` | 1,86 ms | 304x | 3,7 MB |
| **este motor** | **0,24 ms** (pior 0,47) | **1.430x a 1.480x** | 4,4 MB |

Dentro do Python (ctypes): +2 MB, 0,26 ms, ~1.090x com uma chamada Python a cada 10 ms.
