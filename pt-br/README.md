---
language:
- pt
license: cc-by-nc-4.0
pipeline_tag: text-to-speech
datasets:
- semfence/ptbr-synthetic-speech
- semfence/ptbr-sentences
tags:
- text-to-speech
- tts
- pt-br
- brazilian-portuguese
- tinyml
- esp32
- microcontroller
- edge
- streaming
- cpu
- small-model
- trained-from-scratch
---

# Pingo pt-BR edge

Voz em português do Brasil com **199.318 parâmetros (148 KiB de pesos)**. Entra texto comum, sai fala em 24 kHz, em C puro, sem
bibliotecas e **sem dicionário**: o modelo lê as letras. Fala num **ESP32 comum** mais rápido que o tempo real e, num núcleo de
computador, a cerca de 800× o tempo real.

> **Licença:** livre para uso não comercial. **Uso comercial exige autorização por escrito da SemFence**: [como funciona](LICENSE-WEIGHTS.md),
> contato em [semfence.com](https://semfence.com).

| | |
|---|---|
| Parâmetros | 199.318: leitor 117.329 (4 bits), vocoder 81.989 (8 bits) |
| Firmware completo no ESP32 | 354 KB, com o modelo e a leitura do texto |
| Vozes | 2: `female` (padrão) e `male` |
| Áudio | 24 kHz, mono, entregue de 10 em 10 ms |
| ESP32 a 240 MHz, sem PSRAM | 1,74× o tempo real com os pesos na flash, 4,03× na RAM |
| Um núcleo de Ryzen 5 5600GT | 787 a 922× o tempo real, primeiro som em 0,4 ms |
| Lê | números, datas, horas, R$, %, ordinais, abreviações e siglas |
| Treino | do zero, menos de 3 horas numa RTX 4070, somando as etapas |

**English:** [README.en.md](README.en.md). **Modelo em inglês:** [pingo-en-edge](https://huggingface.co/semfence/pingo-en-edge).

**Experimente:** [no navegador](https://huggingface.co/spaces/semfence/pingo-ptbr-demo), [num ESP32, instalando pela USB](https://semfence.github.io/pingo-edge-ttgo/) ou [no seu site, em WebAssembly](https://github.com/SemFence/pingo-ptbr-edge/tree/main/web).

## Ouça

Feito pelo código em C deste repositório, direto do texto, sem edição. Primeiro a voz feminina, depois a masculina.

**Olá! Eu sou o Pingo, uma voz bem pequena. Eu caibo dentro de um chip de poucos reais.**

<audio controls src="https://huggingface.co/semfence/pingo-ptbr-edge/resolve/main/samples/ola_feminina.wav"></audio>
<audio controls src="https://huggingface.co/semfence/pingo-ptbr-edge/resolve/main/samples/ola_masculina.wav"></audio>

**O velho farol estava apagado havia trinta anos. Então, numa noite de inverno, alguém acendeu a lâmpada de novo.**

<audio controls src="https://huggingface.co/semfence/pingo-ptbr-edge/resolve/main/samples/historia_feminina.wav"></audio>
<audio controls src="https://huggingface.co/semfence/pingo-ptbr-edge/resolve/main/samples/historia_masculina.wav"></audio>

**O voo sai no dia 03/06 às 6h45, portão 12, e a passagem custa R$ 249,90.**

<audio controls src="https://huggingface.co/semfence/pingo-ptbr-edge/resolve/main/samples/numeros_feminina.wav"></audio>
<audio controls src="https://huggingface.co/semfence/pingo-ptbr-edge/resolve/main/samples/numeros_masculina.wav"></audio>

**Você trancou a porta dos fundos, ou é melhor eu ir conferir?**

<audio controls src="https://huggingface.co/semfence/pingo-ptbr-edge/resolve/main/samples/pergunta_feminina.wav"></audio>
<audio controls src="https://huggingface.co/semfence/pingo-ptbr-edge/resolve/main/samples/pergunta_masculina.wav"></audio>

**Bateria em 15%. A temperatura é de 21,5 graus, e o portão da garagem continua aberto.**

<audio controls src="https://huggingface.co/semfence/pingo-ptbr-edge/resolve/main/samples/aparelho_feminina.wav"></audio>
<audio controls src="https://huggingface.co/semfence/pingo-ptbr-edge/resolve/main/samples/aparelho_masculina.wav"></audio>

## Como usar

### Python (Linux, macOS)

Precisa de um compilador C. O NumPy é opcional e nada é baixado na hora de falar: os pesos vão dentro da biblioteca.

```bash
pip install https://huggingface.co/semfence/pingo-ptbr-edge/resolve/main/dist/pingo_ptbr-2.0.1.tar.gz
python -m pingo_ptbr "São 14h30 e está 25% mais frio." ola.wav
```

```python
from pingo_ptbr import Pingo

tts = Pingo()                                   # ou Pingo(voice="male")
tts.save("Olá, eu sou um modelo bem pequeno.", "ola.wav")

for pedaco in tts.stream("Toca enquanto o resto ainda está sendo feito."):
    ...                                         # float32 em 24 kHz
```

### C

```bash
git clone https://huggingface.co/semfence/pingo-ptbr-edge
cd pingo-ptbr-edge/c && make
./say "O café está pronto." saida.wav 0         # 0 feminina, 1 masculina
./bench                                         # velocidade no seu computador
```

```c
#include "pingo.h"

static int tocar(const int16_t *pcm, int n, void *user) { return 1; }   /* recebe até 240 amostras */

static pingo_t p;
pingo_say(&p, "Olá!", PINGO_FEMALE, 1.0f, tocar, NULL);
```

### ESP32

Com o [ESP-IDF 5.5](https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32/get-started/) instalado:

```bash
cd esp32
./build.sh /dev/ttyUSB0 /tmp/pingo              # compila, grava, mede e salva o áudio feito pela placa
RAM=1 ./build.sh /dev/ttyUSB0 /tmp/pingo        # o mesmo, com os pesos do vocoder na RAM
```

Como usar no seu projeto: [esp32/README.md](esp32/README.md).

## Como funciona

```
texto ── regras ──> letras ── leitor ──> 24 características + 24 sinais livres, a cada 10 ms ── vocoder ──> áudio
```

1. **Texto** (`common/pt_text.c`). Números, datas e símbolos viram palavras. Não há dicionário nem fonemas.
2. **Leitor** (117.329 parâmetros, 4 bits). Seis convoluções leem as letras, uma parte pequena decide a duração de cada uma, e duas
   camadas de atenção que olham 64 quadros para trás escrevem as características da fala. O desenho segue o
   [PiVo-1.4M](https://huggingface.co/empero-ai/PiVo-1.4M), cerca de dez vezes menor.
3. **Sinais livres**. Além das 24 características com significado, o leitor manda 24 sinais que ele e o vocoder combinam durante o treino.
4. **Vocoder** (81.989 parâmetros, 8 bits). A rede não gera amostras de áudio. A cada 10 ms ela prevê envelopes, e contas fixas fazem o
   resto: os harmônicos da voz até 8 kHz e ruído moldado até 12 kHz.

## Medições

### Versão 2 contra a versão 1

| | Versão 1 | **Versão 2** |
|---|---:|---:|
| Parâmetros | 379.814 | **199.318** |
| Áudio | 16 kHz | **24 kHz** |
| Entrada | fonemas, com dicionário fora do chip | **texto comum, no próprio chip** |
| Palavras erradas, feminina / masculina | 0,81% / 1,09% | **0,81% / 0,48%** |
| O mesmo, com o código do ESP32 | 0,81% / 1,05% | 1,00% / **0,52%** |
| DNSMOS, feminina / masculina | 2,8 / 2,9 | **3,12 / 3,09** |
| Velocidade na mesma placa | 1,12× | **1,74× ou 4,03×** |

Palavras erradas: 100 frases do conjunto MiniMax em português por voz, transcritas pelo Whisper large-v3-turbo, com o normalizador do
Open TTS Leaderboard. DNSMOS: nota automática de qualidade, em 40 dessas frases por voz.

### ESP32

TTGO T-Display, ESP32 comum a 240 MHz, dois núcleos, 4 MB de flash, sem PSRAM, Wi-Fi desligado, 45,4 s de fala:

| Pesos do vocoder | Velocidade | Primeiro som | RAM livre | Firmware |
|---|---:|---:|---:|---:|
| na flash (padrão) | 1,74× | 87 a 160 ms | 170 KB | 354 KB |
| na RAM | 4,03× | 74 a 147 ms | 91 KB | 354 KB |

### Computador

Ryzen 5 5600GT, um núcleo, Linux (WSL 2), cinco frases, mediana de 21 repetições, 4 rodadas: 787 a 922× o tempo real, primeiro som em no
máximo 0,34 a 0,39 ms, pico de 3,6 MB de memória. Uma quinta rodada, a primeira, fez 633×. Outro programa usava parte do computador.

## Como foi treinado

Um computador: RTX 4070 (12 GB), Ryzen 5 5600GT, 16 GB de RAM, PyTorch com CUDA. Os scripts estão em [`train/`](train).

**Dados:** [ptbr-synthetic-speech](https://huggingface.co/datasets/semfence/ptbr-synthetic-speech), 19.024 gravações de treino, 23 horas, duas
vozes sintéticas. O formato dos arquivos está em [train/README.md](train/README.md).

```bash
cd train && pip install -r requirements.txt
python refine_pitch.py data                                                              # tom ajustado ao áudio
python train_reader.py data runs/reader                                                  # o leitor
python train_reader.py data runs/helper48 --steps 14000 --four-bit 3000                  # dois leitores auxiliares
python train_reader.py data runs/helper64 --steps 14000 --four-bit 3000 --width 64
python predict_features.py data runs/helper48/reader.pt predicted48
python predict_features.py data runs/helper64/reader.pt predicted96
python train_vocoder.py data runs/vocoder                                                # o vocoder
python train_joint.py data runs/reader/reader.pt runs/vocoder/last.pt runs/joint --stop 1000   # os dois juntos
python export_c.py pack runs/joint/last.pt data/symbols.json ..
python export_c.py headers .. ../weights
python ../tools/to_flash.py ../weights/hn_weights.h ../weights/esp32/hn_weights.h
```

| Etapa | O que aprende | Passos | Lote | Taxa | Tempo |
|---|---|---:|---:|---:|---:|
| Leitura | que som cada letra faz, em frases escritas e palavras soltas | 20.000 | 64 | 3e-3 | incluído abaixo |
| Leitor | letras → características e durações; 8.000 passos finais em 4 bits | 40.000 | 64 | 1e-3 | 55 min |
| Vocoder | características → áudio; as redes que julgam entram no passo 2.000 | 20.000 | 16 | 1e-3 | 57 min |
| Conjunto | letras → áudio | 1.000 | 16 | 7e-4, leitor 3e-4 | 6 min |

O leitor e o vocoder treinaram ao mesmo tempo, dividindo a placa. Os dois auxiliares (14.000 passos cada) já existiam.

**O que fez diferença:** aprender a ler antes de falar, o que dispensa o dicionário; treinar o vocoder com características previstas por um
leitor; gastar mais parâmetros no vocoder; e um ajuste conjunto curto.

O script do leitor é uma versão organizada do original e só foi testado em um treino curto. Treinos em GPU não se repetem bit a bit: espere notas parecidas.

## Limitações

- Só português do Brasil, duas vozes, sem clonagem e sem controle de emoção.
- Sem dicionário, palavras raras, nomes e estrangeirismos podem sair com a pronúncia errada. Escreva como se fala: "uáifai".
- Os agudos acima de 8 kHz são mais fracos que nas gravações de treino.
- Só o ESP32 comum foi medido. O código é C puro e deve compilar para outros chips, mas não temos números.
- WER e DNSMOS são medidas automáticas. A escolha da voz foi de ouvido, por uma pessoa.
- Windows: use o WSL.

## Versão 1

A primeira versão (16 kHz, com exemplos em JavaScript, WebAssembly, PyTorch e MLX) continua disponível na
[tag `v1`](https://huggingface.co/semfence/pingo-ptbr-edge/tree/v1), em CC BY 4.0.

## Licença e créditos

Pesos e áudios: **CC BY-NC 4.0**. Código: **PolyForm Noncommercial 1.0.0**. Uso comercial só com autorização da SemFence. Detalhes:
[LICENSE-WEIGHTS.md](LICENSE-WEIGHTS.md) e [THIRD_PARTY.md](THIRD_PARTY.md).

Feito pela **SemFence** · <https://semfence.com>. As vozes são sintéticas. Avise a quem ouve que a fala é gerada.
