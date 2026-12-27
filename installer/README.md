# Instalador do Pingo edge

Firmware com o Pingo em português e em inglês, e a página que o instala pela USB e fala com ele.

**Página no ar: https://semfence.github.io/pingo-edge-ttgo/** (Chrome ou Edge, no computador). O repositório [pingo-edge-ttgo](https://github.com/SemFence/pingo-edge-ttgo) é uma cópia de `web/dist/`.

## Situação de cada placa (versão 1.0.0)

| Placa | O que foi verificado |
|---|---|
| TTGO T-Display V1 | placa de verdade: instalação pela página, os dois idiomas e as duas vozes |
| ESP32-S3, ESP32-C3 | emulador da Espressif: os dois idiomas, com o som igual ao do motor de computador |
| ESP32 comum, S2, C5, C6, C61, H2, P4 | só compila |

Medido na TTGO, com 8 frases:

| | |
|---|---:|
| Só o chip, sem mandar o áudio | **3,87 a 3,96×** o tempo real |
| Mandando o áudio de 24 kHz pela USB | 1,81 a 1,83× (o limite é a porta serial) |
| Primeiro som | 61 a 145 ms, conforme o tamanho da frase |
| RAM livre enquanto fala | 40 KB em português, 32 KB em inglês |

A RAM livre é menor que a dos exemplos de `pt-br/` e `en/` porque este firmware leva os dois idiomas, a tela e as filas da serial. A velocidade dos outros chips não foi medida.

## Como funciona

- A página manda texto comum e o idioma. A placa lê, fala e devolve o áudio, 10 ms por vez, a 921.600 baud (`firmware/main/proto.h`).
- `firmware/voices/` compila o motor de `../pt-br` e o de `../en` com nomes separados. Os dois usam a mesma memória, porque só um fala por vez.
- Nos chips com mais RAM os pesos do vocoder vão para a RAM. No S2, C3, C61 e H2 eles são lidos da flash.
- Núcleo 1: leitura, vocoder e envio. Núcleo 0: decoder, entrada serial e tela.

## Compilar

```bash
. ~/esp/esp-idf/export.sh          # ESP-IDF 5.5.7
tools/build_all.sh                 # todas as placas, ou só algumas: tools/build_all.sh ttgo esp32c3
node web/build.mjs                 # monta o site em web/dist
```

## Conferir

```bash
python tools/board_test.py /dev/PORTA          # numa placa ligada: fala, confere o áudio e mede
tools/build_all.sh esp32s3-emu esp32c3-emu && python tools/qemu_test.py esp32s3-emu esp32c3-emu
node tools/check_installer.mjs                 # o instalador contra um carregador simulado de cada chip
```
