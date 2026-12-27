---
language:
- en
license: cc-by-nc-4.0
pipeline_tag: text-to-speech
datasets:
- n4ze3m/tiny-voca
tags:
- text-to-speech
- tts
- english
- tinyml
- esp32
- microcontroller
- edge
- streaming
- cpu
- small-model
- trained-from-scratch
---

# Pingo English edge

English text-to-speech in **203,014 parameters (150 KiB of weights)**. Text goes in, 24 kHz speech comes out, in plain C with no
libraries. The same model speaks on a **classic ESP32** faster than real time and on **one desktop CPU core at about 800× real time**.

| | |
|---|---|
| Parameters | 203,014: reader 121,025 (4-bit), vocoder 81,989 (8-bit) |
| Weights | 149.7 KiB; dictionary and reading rules 296 KiB, or 111 KiB with the small dictionary |
| Voices | 2: `female` (default) and `male` |
| Audio | 24 kHz, mono, streamed 10 ms at a time |
| First sound on a Ryzen 5 5600GT core | 0.3 ms |
| Speed on the same core | 821–862× real time |
| Speed on an ESP32 at 240 MHz, no PSRAM | 1.73× with weights in flash, 3.96× with weights in RAM |
| Reads | numbers, dates, times, money, units, abbreviations |
| Trained | from scratch, about 2 hours on one RTX 4070 |

> **License:** free for non-commercial use. **Commercial use needs written permission from SemFence**: [how it works](LICENSE-WEIGHTS.md), contact at
> [semfence.com](https://semfence.com).

Portuguese version: [pingo-ptbr-edge](https://huggingface.co/semfence/pingo-ptbr-edge).

**Try it:** [in the browser](https://huggingface.co/spaces/semfence/pingo-ptbr-demo?model=en), [on an ESP32, installed over USB](https://semfence.github.io/pingo-edge-ttgo/?lang=en) or [on your own site, in WebAssembly](https://github.com/SemFence/pingo-ptbr-edge/tree/main/web#in-english).

## Samples

Made by the C engine in this repository, straight from the text, not edited.

**Hello! I am Pingo, a very small voice. I can live inside a five dollar chip.**

<audio controls src="https://huggingface.co/semfence/pingo-en-edge/resolve/main/samples/hello_female.wav"></audio>
<audio controls src="https://huggingface.co/semfence/pingo-en-edge/resolve/main/samples/hello_male.wav"></audio>

**The old lighthouse had been dark for thirty years. Then, one winter night, somebody lit the lamp again.**

<audio controls src="https://huggingface.co/semfence/pingo-en-edge/resolve/main/samples/story_female.wav"></audio>
<audio controls src="https://huggingface.co/semfence/pingo-en-edge/resolve/main/samples/story_male.wav"></audio>

**The flight leaves on June 3rd at 6:45 a.m., gate 12, and the ticket costs $249.90.**

<audio controls src="https://huggingface.co/semfence/pingo-en-edge/resolve/main/samples/numbers_female.wav"></audio>
<audio controls src="https://huggingface.co/semfence/pingo-en-edge/resolve/main/samples/numbers_male.wav"></audio>

**Did you lock the back door, or should I go and check?**

<audio controls src="https://huggingface.co/semfence/pingo-en-edge/resolve/main/samples/question_female.wav"></audio>
<audio controls src="https://huggingface.co/semfence/pingo-en-edge/resolve/main/samples/question_male.wav"></audio>

**Battery at 15%. Temperature is 21.5°C, and the garage door is still open.**

<audio controls src="https://huggingface.co/semfence/pingo-en-edge/resolve/main/samples/device_female.wav"></audio>
<audio controls src="https://huggingface.co/semfence/pingo-en-edge/resolve/main/samples/device_male.wav"></audio>

## Quick start

### Python (Linux, macOS)

Needs a C compiler. NumPy is optional and nothing is downloaded at run time: the weights are inside the library.

```bash
pip install https://huggingface.co/semfence/pingo-en-edge/resolve/main/dist/pingo_en-1.0.2.tar.gz
python -m pingo_en "It's 2:30 p.m. and 25% colder." hello.wav
```

```python
from pingo_en import Pingo

tts = Pingo()                                   # or Pingo(voice="male")
tts.save("Hello from a very small model.", "hello.wav")

for chunk in tts.stream("Played while the rest is still being made."):
    ...                                         # float32 at 24 kHz; the first chunk is short, for a quick start
```

### C

```bash
git clone https://huggingface.co/semfence/pingo-en-edge
cd pingo-en-edge/c && make
./say "The birch canoe slid on the smooth planks." out.wav 0     # 0 female, 1 male
./bench                                                          # speed on your computer
```

```c
#include "pingo.h"

static int play(const int16_t *pcm, int n, void *user) { /* up to 240 samples */ return 1; }

static pingo_t p;
pingo_say(&p, "Hello.", PINGO_FEMALE, 1.0f, play, NULL);
```

`pingo_start` and `pingo_next` do the same by asking for audio instead of receiving it.

### ESP32

With [ESP-IDF 5.5](https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32/get-started/) installed:

```bash
cd esp32
./build.sh /dev/ttyUSB0 /tmp/pingo              # builds, flashes, measures and saves the audio the board made
RAM=1 ./build.sh /dev/ttyUSB0 /tmp/pingo        # same, with the vocoder's weights in RAM
```

To use it in your project, compile `esp32/c/*.c` and `common/en_text.c`; `esp32/main/CMakeLists.txt` shows how.
You choose the trade-offs:

| Choice | How | Effect |
|---|---|---|
| Weights in flash (default) or RAM | `PINGO_WEIGHTS_IN_RAM` | 178 KB or 99 KB of RAM left; 1.73× or 3.96× |
| Size of the dictionary | nothing, `EN_SMALL_DICTIONARY` or `EN_NO_DICTIONARY` | full, 7 thousand words, or rules only |
| Dictionary in a file | `esp32/swap_dictionary.sh` | change it without building again |
| One or two cores | `PINGO_TWO_CORES` | the measurements here use two |

### Your own words

Names and brands go in a small file that is looked up before the built-in dictionary:

```bash
printf 'Pingo  P IH1 NG G OW0\n' > words.txt          # ARPAbet, or the sounds of dictionary/SOUNDS.md
python dictionary/make_dictionary.py words.txt -o mine.dic
python -m pingo_en "Pingo says hi." out.wav --dictionary mine.dic
```

## How it works

```
text ── rules + dictionary ──> phonemes ── reader ──> 24 features + 24 bridge signals, every 10 ms ── vocoder ──> audio
```

1. **Text** (`common/en_text.c`). Numbers, dates and symbols become words. Words become phonemes by letter-to-sound rules, and a
   dictionary stores only how to correct the 58,514 words that the rules get wrong. Entries are hashed and Huffman-coded.
2. **Reader** (121,025 parameters, 4-bit). Six separable convolutions read the phonemes, a small predictor gives each one a
   duration, and two causal attention layers that look back 64 frames write the speech features. The layout follows
   [PiVo-1.4M](https://huggingface.co/empero-ai/PiVo-1.4M), about ten times smaller.
3. **Bridge**. Besides the 24 features with a meaning (18 cepstral bands, pitch, voicing, 4 high-band energies), the reader sends 24
   free signals. Reader and vocoder agree on what they mean while they train together.
4. **Vocoder** (81,989 parameters, 8-bit). The network never makes audio samples. Every 10 ms it predicts envelopes, and fixed math
   does the rest: pitch harmonics up to 8 kHz with minimum phase, plus shaped noise up to 12 kHz. One inverse FFT gives a whole pitch
   period, which is why it is fast.

On the ESP32 all network math uses 16-bit integers and the chip's multiply-accumulate instruction.

## Measurements

### Quality

| | Female | Male |
|---|---:|---:|
| UTMOS22 strong, 5 sentences of [small_tts_bench](https://erogol.com/small_tts_bench/), computer engine | 4.24 | 4.04 |
| Same, ESP32 engine | 4.25 | 4.04 |
| UTMOS22 strong, 60 held-out sentences | 4.21 | 4.11 |
| Word error rate, from plain text, 293 held-out sentences per voice | 0.80% | 0.75% |
| Word error rate, from the annotated phonemes, 586 held-out recordings | 0.78% | 0.66% |

Word errors: Whisper large-v3-turbo, with the normalizer of the Open TTS Leaderboard. The original recordings score 0.56%, and many
of the remaining errors are character names from novels.
The sentences are from the test split of tiny-voca. The five benchmark sentences were never used in training.

### Speed on a computer

AMD Ryzen 5 5600GT, one thread, Linux (WSL 2), five benchmark sentences, median of 3 calls, 5 runs:

| | First sound | Speed | Peak memory |
|---|---:|---:|---:|
| C | 0.26–0.27 ms | 877–893× | 4.7 MB |
| Python without NumPy | 0.29–0.34 ms | 821–862× | 15.8 MB (13 MB are Python itself) |

### Speed on a microcontroller

TTGO T-Display, classic ESP32 at 240 MHz, two cores, 4 MB of flash, no PSRAM, Wi-Fi off, 31.7 s of speech:

| Vocoder weights | Speed | First sound | RAM left | Firmware |
|---|---:|---:|---:|---:|
| in flash (default) | 1.73× | 66–153 ms | 178 KB | 670 KB, full dictionary |
| in RAM | 3.96× | 53–140 ms | 99 KB | 481 KB, small dictionary |

### Side by side with a similar model

[stealth-tts](https://huggingface.co/shadow-line/stealth-tts) 0.1.0 (103,076 parameters, one voice) is the closest model we know in
size and purpose. Both ran on the same Ryzen core with the same program, taking turns, 5 runs:

| | Pingo, female | stealth-tts |
|---|---:|---:|
| Speed, median | **796×** | 473× |
| Time until 25 ms of audio are ready | **0.29 ms** | 0.46–0.61 ms |
| Peak memory, with NumPy | **32 MB** | 402 MB |
| UTMOS, 40 Harvard sentences | 4.214 | 4.213 |
| DNSMOS, same sentences | 3.03 | **3.22** |
| Words transcribed differently, same sentences | 5 of 314 | **1 of 314** |
| Parameters | 203,014 | **103,076** |

Pingo is faster and lighter to run, naturalness is a tie, and stealth-tts pronounces better and has half the parameters.
Its peak memory includes PyTorch, which it used to open its weights.

## How it was trained

Everything ran on **one desktop**: NVIDIA RTX 4070 (12 GB), AMD Ryzen 5 5600GT, 16 GB of RAM, Python 3.12, PyTorch 2.11 (CUDA 12.8).
All the scripts are in [`train/`](train), one per step.

**Data:** [tiny-voca](https://huggingface.co/datasets/n4ze3m/tiny-voca), 24 kHz synthetic speech with the duration of every phoneme:
16,018 training clips, 17.6 hours, two voices (F2 and M2).

```bash
cd train && pip install -r requirements.txt

# 1. features, durations and packed audio          (fargan_demo is built from Opus, see prepare.py)
python prepare.py /path/to/tiny-voca data --fargan-demo /path/to/fargan_demo
# 2. pitch fitted to the 24 kHz audio
python refine_pitch.py data
# 3. the reader, and two helper readers for step 4
python train_reader.py data runs/reader
python train_reader.py data runs/helper48 --steps 14000 --four-bit 3000
python train_reader.py data runs/helper96 --steps 14000 --four-bit 3000 --width 96
# 4. the features as the helpers say them
python predict_features.py data runs/helper48/reader.pt predicted48
python predict_features.py data runs/helper96/reader.pt predicted96
# 5. the vocoder
python train_vocoder.py data runs/vocoder
# 6. reader and vocoder together
python train_joint.py data runs/reader/reader.pt runs/vocoder/last.pt runs/joint --stop 1000
# 7. weights for the C engines
python export_c.py pack runs/joint/last.pt data/symbols.json ..
python export_c.py headers .. ../weights
python ../tools/to_flash.py ../weights/hn_weights.h ../weights/esp32/hn_weights.h
```

| Step | What is learned | Steps | Batch | Learning rate | Time |
|---|---|---:|---:|---:|---:|
| 3. Reader | phonemes → features and durations; last 8,000 steps with 4-bit weights | 40,000 | 64 | 1e-3 | ~40 min |
| 3. Helpers | same, widths 48 and 96; last 3,000 steps in 4 bits | 14,000 each | 64 | 1e-3 | ~16 min each |
| 5. Vocoder | features → audio; 6.2 h of speech; discriminators join at step 2,000 | 20,000 | 16 | 1e-3 | 49 min |
| 6. Joint | phonemes → audio; 9.9 h of speech | 1,000 | 16 | 7e-4, reader 3e-4 | 5 min |

**Losses.** Spectral distance at five resolutions (weight 16), hinge loss against 3 spectrogram and 5 multi-period discriminators,
and feature matching (weight 2). In the joint step the reader must also stay close to the real features (weight 2) and durations
(0.1). AdamW, cosine schedule, and a moving average of the weights is what gets released.

### What made the difference

- **A plain spectral distance.** We started with an energy distance between two random draws, usual for vocoders with noise. It rewards
  noisy output. Going back to a plain distance took a vocoder of the same size from UTMOS 3.75 / 3.51 to 3.87 / 3.89.
- **Training the vocoder on predicted features.** Four clips in five use features written by a reader, so the vocoder gets used to its
  mistakes.
- **A short joint step.** It made the female voice better than either part alone. More was not better: at step 24,000 the
  female voice scored 4.21 on the benchmark sentences, against 4.25 at step 1,000. We released step 1,000.
- **Spending parameters on the vocoder.** Going from 26 thousand to 82 thousand parameters there helped much more than a larger reader.
- **Listening below 4 kHz.** Swapping bands with real recordings showed that almost all the lost naturalness was there.

### What did not work

- Denoising the training audio: no change in the scores.
- A sample-by-sample autoregressive part: 170 thousand parameters and still rough.
- Choosing models by the spectral distance alone: the lowest distance we got had one of the worst scores.

Runs are not bit-for-bit repeatable on a GPU, so expect scores close to these, not the same file. The seven scripts are a
cleaned-up version of the ones that trained the model. The data steps were checked to give identical files, and the training steps to
follow the same losses; the full chain was not run again from zero after the clean-up.

## Limitations

- **Pronunciation is the weak point.** In 40 Harvard sentences it got three words wrong: "hogs" was heard as "hikes", "gnawed a" as
  "not a" and "parked" as "park".
- English only, American accent, two voices. No voice cloning, no control of emotion.
- Unknown words are read by rules. About one unknown word in three gets some sound wrong; add it with your own dictionary.
- Words spelled the same with two pronunciations ("read", "lead") are chosen by simple rules or not at all.
- Only the classic ESP32 was measured. The code is plain C and should build for the ESP32-S3, C3 and others, but we have no numbers.
  With Wi-Fi on there is less RAM left than shown here.
- UTMOS and DNSMOS are automatic scores. There was no listening test with a panel of people.
- Windows: build with WSL. There is no native package.

## Files

| Path | What it is |
|---|---|
| `model.safetensors`, `config.json` | the trained weights as floats, for training and conversion |
| `weights/` | the same weights quantized, as C headers; `weights/esp32/` is ordered to be read from flash |
| `c/`, `common/`, `pingo_en/` | engine for computers, text front end, Python package |
| `dist/` | the Python package, as `pip` installs it |
| `esp32/` | engine for the ESP32, benchmark firmware, scripts |
| `dictionary/` | tool to make dictionaries, the two built-in ones as files, list of sounds |
| `train/`, `tools/` | the training pipeline and the exporters |
| `eval/` | UTMOS script, audio check, the 40 Harvard sentences |

The scripts that built the letter-to-sound rules are not included; their result is in `common/en_data.h`.

## License and credits

Weights and samples: **CC BY-NC 4.0**. Commercial use needs written permission from SemFence, at [semfence.com](https://semfence.com). Code:
**PolyForm Noncommercial 1.0.0**, same rule. Dictionaries: **CC BY 4.0**. Details: [LICENSE-WEIGHTS.md](LICENSE-WEIGHTS.md). Earlier versions keep their licenses.

- Training speech: [tiny-voca](https://huggingface.co/datasets/n4ze3m/tiny-voca) by Muhammed Nazeem, CC BY 4.0, made with Qwen3-TTS.
- Reader layout: [PiVo-1.4M](https://huggingface.co/empero-ai/PiVo-1.4M) by Empero Research, Apache-2.0.
- Pronunciations: [misaki](https://github.com/hexgrad/misaki) by hexgrad, Apache-2.0, and [CMUdict](https://github.com/cmusphinx/cmudict) by
  Carnegie Mellon University.
- Speech features for training: FARGAN, from [Opus](https://gitlab.xiph.org/xiph/opus) by Xiph.Org, BSD-3-Clause.

Full list: [THIRD_PARTY.md](THIRD_PARTY.md). The voices are synthetic. Please tell listeners that the speech is generated.
