# Third-party materials

| Part | Source | License | What we did with it |
|---|---|---|---|
| Training speech and phoneme durations | [tiny-voca](https://huggingface.co/datasets/n4ze3m/tiny-voca), Muhammed Nazeem (synthetic speech made with Qwen3-TTS) | CC BY 4.0 | trained the weights; aligned pronunciations. The audio is not in this repository |
| Pronunciations (`common/en_data.h`, `dictionary/`) | [misaki](https://github.com/hexgrad/misaki) us_gold and us_silver, hexgrad | [Apache-2.0](LICENSES/Apache-2.0.txt) | converted to our sounds; words that the reading rules get right were removed |
| Names and missing words, and the ARPAbet conversion in `dictionary/sounds.json` | [CMUdict](https://github.com/cmusphinx/cmudict), Carnegie Mellon University | [BSD style](LICENSES/CMUdict.txt) | converted to our sounds |
| Choice of which names and everyday words to keep | [Faker](https://github.com/joke2k/faker) name lists; [Whisper](https://github.com/openai/whisper) vocabulary | MIT | word lists only, not included |
| Layout of the reader | [PiVo-1.4M](https://huggingface.co/empero-ai/PiVo-1.4M), Empero Research | [Apache-2.0](LICENSES/PiVo-Apache-2.0.txt), [notice](LICENSES/PiVo-NOTICE.txt) | design ideas and dimensions from its report; code written from scratch, no weights used |
| 20 of the 24 speech features | FARGAN, in [Opus](https://gitlab.xiph.org/xiph/opus), Xiph.Org | [BSD-3-Clause](LICENSES/Opus-BSD-3-Clause.txt) | its tool extracts the features for training; not included here |
| ESP32 build | [ESP-IDF](https://github.com/espressif/esp-idf), Espressif | Apache-2.0 | needed to build `esp32/`; not included here |

The vocoder, both C engines, the text front end and the training scripts are our own code.
