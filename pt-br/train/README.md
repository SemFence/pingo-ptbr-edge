# Training data

The scripts expect these files. All frames are 10 ms.

| File | What is in it |
|---|---|
| `data/symbols.json` | the 53 symbols: pad, start, end, space, marks and letters |
| `data/{train,validation}.npz` | one entry per clip: `tokens` (letters), `durations` (frames of each letter), `lengths`, `features`, `frames`, `voice`, `start` |
| `data/reading.npz` | written sentences and words: `letters`, `sounds` (0 = nothing), `lengths`, `sound_count` |
| `data/{train,validation}/pcm24.s16` | the 24 kHz audio, clip after clip |
| `data/{train,validation}/real.f16`, `high.f16` | 20 features from `fargan_demo` (Opus) and the energies of 8-9, 9-10, 10-11 and 11-12 kHz |
| `data/{train,validation}/meta.json` | `[name, voice, frames]` of each clip |

How they were made:

1. Audio: [ptbr-synthetic-speech](https://huggingface.co/datasets/semfence/ptbr-synthetic-speech), 24 kHz. The features are extracted as in
   [`prepare.py` of the English edition](https://huggingface.co/semfence/pingo-en-edge/blob/main/train/prepare.py).
2. Each phoneme got its duration from an alignment of the audio, with the pronunciations of dizione-ptbr.
3. Each letter was matched to the zero to three sounds it makes, by repeated counting over the word list, and took the sum of their
   durations. About a quarter of the letters are silent and have duration 0.
4. The reading exercise uses the same matching on about 50 thousand sentences and the word list. Two thousand words were kept out, to test.

The scripts of steps 2 and 3 depend on our internal folders and are not included.
