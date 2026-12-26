# Pingo em inglês no ESP32

`./mede.sh PORTA PASTA_TEMPORARIA ram PASTA_DE_PESOS [1|2 núcleos]` compila, grava, mede e traz o áudio pela USB (`-` no lugar da porta só compila). Precisa do ESP-IDF 5.5 em `~/esp/esp-idf`. `PASTA_DE_PESOS` tem `ac_weights.h` e `hn_weights.h` (ex.: `../pc/e48`).

## Dicionário opcional e em arquivo separado

| Compilar com | Texto ocupa | Firmware (`j40L`) | Sons diferentes do anotado (296 frases) |
|---|---:|---:|---:|
| nada (completo embutido, 58,5 mil palavras) | 296 KiB | não medido | 1,34% |
| `DIC=EN_DICIONARIO_PEQUENO` (7,3 mil palavras) | 111 KiB | 410 KiB | 1,52% |
| `DIC=EN_SEM_DICIONARIO` (só regras; dicionário em arquivo) | 83 KiB | 382 KiB | 16,30% sem arquivo; igual às linhas acima com o arquivo |
| `PINGO_SO_SONS` (sem texto, só `pingo_sons`) | ~1 KiB | - | - |

A flash tem duas áreas próprias (`partitions.csv`), lidas sem copiar para a RAM: `dic` (512 KiB), que entra no lugar do dicionário embutido, e `meu` (64 KiB), palavras de quem usa, consultadas antes. Para trocar sem recompilar:

    ./troca_dicionario.sh PORTA dic ../dicionarios/pequeno.dic
    ./troca_dicionario.sh PORTA meu minhas.dic
    ./troca_dicionario.sh PORTA meu apaga

Como criar um `.dic`: [../ferramenta/README.md](../ferramenta/README.md). Medido na TTGO: gravar o pequeno leva 0,5 s, abrir 1,8 ms (o completo, 13,6 ms), e a velocidade da fala não muda (6,56x nos dois). Um arquivo gravado continua lá quando o programa é trocado, e vale mais que o dicionário embutido.

Também dá para responder por código: aponte `en_meu_dicionario` para uma função sua (`c/en_texto.h`); ela é consultada antes de tudo.

## Velocidade (TTGO T-Display V1, ESP32 a 240 MHz, sem PSRAM, 6 frases, 30 s de fala)

| Versão | Tempo real | Primeiro som | Leitura | Decodificador | Vocoder |
|---|---:|---:|---:|---:|---:|
| antes, um núcleo | 1,68x | | 56 ms/s | 292 | 247 |
| antes, dois núcleos | 2,50x | 92 a 291 ms | 56 | 332 | ~236 |
| decodificador novo, dois núcleos | 3,71x | 46 a 133 ms | 25 | 107 | ~236 |
| **vocoder novo, dois núcleos** | **7,06x** | 44 a 132 ms | 25 | 108 | ~105 |
| **`j40L` (recomendado: 26 mil no vocoder, treino longo), dois núcleos** | **6,57x** | 45 a 132 ms | 23 | 108 | - |
| vocoder novo, um núcleo | 4,25x | 132 ms | 25 | 105 | 105 |
| vocoder de 26 mil, dois núcleos | 6,42x | 132 ms | 25 | 109 | |

RAM: `pingo_t` 92 KiB + ~32 KiB de tabelas do vocoder (pesos em 16 bits e fase); sobram ~154 KiB livres com o de 11 mil. A primeira frase depois de ligar gasta ~20 ms a mais montando as tabelas.

`c/acoustic.c`: contas em inteiros de 16 bits com a instrução MAC16 (`c/mac16.h`; C comum nos outros chips), 10 quadros por vez (cada linha de pesos é desempacotada uma vez para os 10), sigmoide por tabela, rotação de posição incremental. As características batem com as da versão antiga a -78 dB; a onda difere mais (-30 dB) porque a fase do tom acumula esses desvios.

`c/hn.c`: a fase mínima é linear no envelope, então uma tabela (fase de cada banda em cada frequência, 11 KiB) troca duas das três transformadas do período; FFT de dois passos por vez; rede com as mesmas contas em inteiros. A onda bate com a da versão antiga a -75 dB no pior caso de 30 frases.
