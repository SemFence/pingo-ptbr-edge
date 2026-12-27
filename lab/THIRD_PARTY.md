# Third-party materials in `lab/`

Code: PolyForm Noncommercial 1.0.0. Weights: CC BY-NC 4.0 (SemFence). Commercial use needs written permission from SemFence: `../LICENSE.md`. In addition to `../THIRD_PARTY.md`:

| Part | Source | License |
|---|---|---|
| English weights and pronunciations (`ingles/`, `pc/pingo-en/`) | trained on [tiny-voca](https://huggingface.co/datasets/n4ze3m/tiny-voca), Muhammed Nazeem | CC BY 4.0; changes: trained models, aligned pronunciations |
| English dictionary (`ingles/dicionarios`, `en_dados.h`) | [misaki](https://github.com/hexgrad/misaki) us_gold/us_silver, hexgrad, converted to our phones | Apache-2.0 (`../LICENSES/Apache-2.0.txt`) |
| Same, names and missing words | [CMUdict](https://github.com/cmusphinx/cmudict), Carnegie Mellon University, converted | [BSD style](LICENSES/CMUdict.txt) |
| `ingles/texto/nomes_eua.txt`, `nomes_comuns.txt` | names from [Faker](https://github.com/joke2k/faker) and system word lists | MIT |
| `ingles/texto/frequentes.txt` | whole words of the [Whisper](https://github.com/openai/whisper) vocabulary, OpenAI | MIT |
| Portuguese letter-to-sound rules | trained on the Montreal Forced Aligner Portuguese (Brazil) dictionary | [CC BY 4.0](LICENSES/MFA-dictionary-CC-BY-4.0.md) |
| Screen font in `ttgo/` | DejaVu Sans Mono | [DejaVu/Bitstream Vera](LICENSES/DejaVu-Sans-Mono.txt) |
| 16 kHz vocoder in `letras/`, `edge24k/` | FARGAN, Xiph/Opus | BSD-3-Clause (`../LICENSES/Opus-BSD-3-Clause.txt`) |
