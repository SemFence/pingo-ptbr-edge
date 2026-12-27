# Third-party materials

| Part | Source | License | What we did with it |
|---|---|---|---|
| Training speech | [ptbr-synthetic-speech](https://huggingface.co/datasets/semfence/ptbr-synthetic-speech), SemFence, made with [Chatterbox Multilingual pt-BR](https://huggingface.co/ResembleAI/Chatterbox-Multilingual-pt-br) (Resemble AI, MIT) | CC BY 4.0 | trained the weights. The audio is not in this repository |
| Sentences | [ptbr-sentences](https://huggingface.co/datasets/semfence/ptbr-sentences), SemFence; includes Mozilla Common Voice sentences (CC0) | see its page | read aloud in the training speech; reading exercise |
| Pronunciations used only in training | dizione-ptbr, SemFence, derived from the [Portuguese (Brazil) MFA dictionary v2.0.0a](https://github.com/MontrealCorpusTools/mfa-models) by Michael McAuliffe and Morgan Sonderegger | [CC BY 4.0](LICENSES/MFA-dictionary.md) | taught the model which sound each letter makes. No dictionary is included or needed |
| Layout of the reader | [PiVo-1.4M](https://huggingface.co/empero-ai/PiVo-1.4M), Empero Research | [Apache-2.0](LICENSES/PiVo-Apache-2.0.txt), [notice](LICENSES/PiVo-NOTICE.txt) | design ideas and dimensions from its report; code written from scratch, no weights used |
| 20 of the 24 speech features | FARGAN, in [Opus](https://gitlab.xiph.org/xiph/opus), Xiph.Org | [BSD-3-Clause](LICENSES/Opus-BSD-3-Clause.txt) | its tool extracts the features for training; not included here |
| ESP32 build | [ESP-IDF](https://github.com/espressif/esp-idf), Espressif | Apache-2.0 | needed to build `esp32/`; not included here |

The vocoder, both C engines, the text front end and the training scripts are our own code.
