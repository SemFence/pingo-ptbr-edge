# pingo-ptbr-edge no ESP32

O pingo-ptbr-edge falando de dentro de um ESP32, com o áudio voltando pela USB. Começou na **TTGO T-Display V1** (ESP32-D0WDQ6, 240 MHz, 4 MB de flash, sem PSRAM), que mostra o andamento na tela de 135×240; desde a 0.2.0 compila também para ESP32 comum, S2, S3, C3, C5, C6, C61, H2 e P4.

## Usar

Página publicada: **https://semfence.github.io/pingo-edge-ttgo/** (repositório `SemFence/pingo-edge-ttgo`, uma cópia de `web/dist/`).

Abra essa página no Chrome ou no Edge (no computador), escolha a placa, clique em **Conectar**, escolha a porta (na TTGO, "CP2104 USB to UART") e, se a placa ainda não tiver o firmware, em **Instalar firmware** (substitui o programa que está nela). O chip é lido antes de gravar; se for outro, nada é gravado. Depois é só escrever e clicar em **Gerar na placa**.
Para usar a partir desta pasta, sirva `web/dist` por HTTP (`python3 -m http.server -d web/dist`): o firmware é um arquivo à parte, baixado só na hora de instalar.

## Situação de cada placa (2026-12-23)

| Placa | Versão no site | O que foi verificado |
|---|---|---|
| TTGO T-Display V1 | 0.1.0 | placa de verdade. A 0.2.0 só rodou no emulador; quando passar na placa, apague a linha dela em `RELEASED` (`web/build.mjs`) |
| ESP32, S3, C3 | 0.2.0 | emulador da Espressif: 229 quadros e o mesmo volume do modelo publicado, frase mais longa cabe na RAM; no ESP32 e no C3, também a instalação pela página, do zero |
| S2, H2 | 0.2.0 | compila; a frase mais longa coube num C3 emulado com a RAM reduzida à deles |
| C5, C6, C61, P4 | 0.2.0 | compila |

Chips sem ponto flutuante (S2, C3, C5, C6, C61, H2) usam `vocoder_fx.c` e a atenção em inteiros: no C3, de 1.653 para 455 milhões de instruções por segundo de voz. Velocidade real deles: ainda não medida.

## Medido na TTGO, versão 0.1.0 (2026-12-23)

| | |
|---|---:|
| Tempo real, com a leitura do texto incluída | **1,12×** (66,1 s de áudio em 59,2 s, 8 frases) |
| Primeiro áudio | 0,2 a 0,5 s, conforme o tamanho da frase |
| Com o C publicado, sem os núcleos MAC16 | 0,47× |
| RAM livre: parada / durante a geração | ~138 KB / ~95 KB |
| Maior pedaço de texto | 104 fonemas (a página divide o texto sozinha) |

WER nas 200 frases do MiniMax `pt`, Whisper large-v3-turbo, normalizador do open-tts-leaderboard (o mesmo código da placa, rodado no Mac): **0,81%** (F_s4) e **1,05%** (M_sm4).
Versão em inteiros, mesmas frases e mesmo ASR: **0,76%** e **1,00%**.
Pelo mesmo ASR: edge publicado 0,81% / 1,09%; pingo-ptbr original 0,67% / 0,57%. Os números antigos do pingo (0,86% / 0,81%) são com o Qwen3-ASR e não se comparam com estes.

## Como funciona

- Página: texto → fonemas (dizione) → placa. Placa: fonemas → áudio de 16 kHz, um quadro de 10 ms por vez, a 921.600 baud (`firmware/main/proto.h`).
- Núcleo 1: encoder, vocoder e envio. Núcleo 0: decoder acústico, entrada serial e tela.
- `kernels.c`: produtos de matriz com as instruções MAC16 do ESP32 e do S3, conferidas contra a versão em C na partida; os outros chips usam a versão em C.
- `link.c`: UART0 e, nos chips que têm, a USB nativa (Serial/JTAG). A resposta vai por onde veio o pedido.
- `acoustic_fast.c` e `vocoder_fast.c` são o código de `release/edge/c` usando esses núcleos; os pesos são lidos direto de `release/edge/c`.

## Compilar

```bash
~/esp/esp-idf/install.sh all && . ~/esp/esp-idf/export.sh     # ESP-IDF 5.5.7, com o compilador dos chips RISC-V
tools/build_all.sh                 # todas as placas; ou só algumas: tools/build_all.sh ttgo esp32c3
node web/build.mjs                 # monta o site em web/dist
```

## Conferir

```bash
tools/check_host.sh                # áudio das duas versões contra o runtime publicado, no computador
tools/build_all.sh esp32s3-emu && python tools/qemu_test.py ttgo esp32 esp32s3-emu esp32c3     # no emulador da Espressif
node tools/check_installer.mjs     # o instalador da página contra um carregador simulado de cada chip
```

O ESP32 do emulador erra as instruções MAC16 (o firmware percebe e usa a versão em C) e trava se receber bytes enquanto liga; na placa isso não acontece.
