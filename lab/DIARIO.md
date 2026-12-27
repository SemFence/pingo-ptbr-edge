# Diário dos experimentos do Pingo edge

As seções 1 a 7 tratam do Pingo normal e não estão aqui.

## 8. Modelo que lê letras, sem dicionário (2026-12-23)
Objetivo do usuário: o menor modelo possível e o mais fácil de usar no ESP. O dicionário de pronúncia (932 KB, 33 mil palavras) pesava mais que o modelo
e obrigava a passar pelo computador. Código, pesos e página de escuta em `letras/`.

**Dados.** Cada letra é alinhada aos sons que produz (EM rígido, 0 a 3 fonemas por letra) e recebe a soma das durações deles: não foi preciso refazer o
alinhamento do áudio. 19.019 dos 19.024 clipes aproveitados; 24% das letras são mudas (duração 0). As durações antigas não têm `<sp>` depois de pontuação.
**Rede.** O leitor de texto (atenção + convolução densa) virou só convoluções separáveis (k=9), que erram menos na leitura com menos parâmetros.
**Treino.** RTX 4070 (`pc`), sem custo: 20 mil passos só de leitura (50 mil frases + dicionário, cabeça descartada depois), depois 14 mil passos de voz
(lote 64, lr 1e-3, leitura junto com peso 0,5), os 3 mil últimos com pesos de 4 bits. Três redes em paralelo, ~22 min.
Atenção em blocos de 64 quadros: sem isso, lote 64 enche os 12 GB e o Windows passa a usar a RAM (fica parado). Teto de memória por processo: 0,29.

WER (Whisper large-v3-turbo, 100 frases MiniMax por voz, pesos de 4 bits, vocoder xxs int8; uma semente por modelo, ruído ~±0,2):

| modelo | parâmetros do acústico | F_s4 | M_sm4 |
|---|---:|---:|---:|
| publicado (fonemas) | 270.081 | 0,81% | 1,09% |
| fonemas, receita nova | 270.081 | 0,67% | 0,67% |
| letras, largura 64 | 194.625 | 1,09% | 0,76% |
| letras, largura 48, 9 camadas | 145.073 | 0,90% | 0,90% |
| **letras, largura 48** | 115.985 | 0,90% | 1,14% |
| letras, largura 40 | 84.729 | 1,62% | 1,48% |
| letras, largura 32, 8 camadas | 67.681 | 1,52% | 1,67% |

Biblioteca em C (largura 48, texto puro -> áudio, 96 letras por vez): 1,24% / 1,05%. Pronúncia igual à do dicionário em ~95-97% das palavras de texto novo.
**Tamanho no ESP32** (compilado): 217 KiB somando modelo (71), vocoder (113), limpeza de texto e código; firmware mínimo 371 KiB. RAM: 92 KiB de trabalho
+ 113 KiB dos pesos do vocoder. Roda no QEMU. **Não medido:** velocidade na placa e qualidade ao ouvido.
O vocoder (109.733 parâmetros) agora é metade do modelo: é o próximo lugar para cortar.

## 9. Letras 64 em 24 kHz com o vocoder hn (2026-12-24)
**Nomes:** o experimento de `letras24/` (24 kHz) se chama **Pingo 24**; o de `letras48-hn/` (16 kHz), **Pingo 16**.

Pergunta do usuário: "e se subir pra 25khz com letras 64?". Foi feito em 24 kHz, a taxa das gravações originais. Tudo em `letras24/`.

**Ideia.** O acústico prevê 24 features: as 20 do Opus + a energia em 8-9, 9-10, 10-11 e 11-12 kHz. O vocoder é o hn (`vocoder-hn/`) adaptado: tons do pitch
até 8 kHz e ruído moldado até 12 kHz. A rede só prevê envelopes, por isso subir a taxa custa pouco.
**Treino.** RTX 4070, 1h24: acústico (14 mil passos) e etapa 1 do vocoder (20 mil) juntos em 25 min; etapa 2 (GAN, metade das features previstas pelo próprio Letras 64) 14 mil passos em 58 min.

100 frases MiniMax por voz, pesos de 4 bits no acústico (F_s4 / M_sm4). DNSMOS geral em 20 frases por voz, erro ~0,03, só enxerga até 8 kHz:

| | WER | WER da biblioteca em C | DNSMOS | parâmetros |
|---|---:|---:|---:|---:|
| Letras 64, 16 kHz (FARGAN xxs) | 1,09 / 0,76 | 1,14 / 0,62 (128 letras) | 2,65 / 2,70 | 304.358 |
| 24 kHz, só etapa 1 | 1,05 / 0,86 | 1,29 / 1,00 | 2,92 / 2,96 | 230.982 |
| 24 kHz, etapa 2 no passo 6 mil | 1,14 / 0,81 | | 3,06 / 2,97 | 230.982 |
| **24 kHz, final** | **0,95 / 0,76** | **1,09 / 1,05** (96 letras) | **3,09 / 3,05** | 230.982 |

Energia média em relação a 0-4 kHz (dB; 4-6, 6-8, 8-10, 10-12 kHz): gravações -20,4 / -22,6 / -22,3 / -27,1; final -20,9 / -21,7 / -22,2 / -26,2.

**ESP32** (C simples, sem os kernels do `ttgo/firmware`): firmware mínimo 348.160 bytes (o de 16 kHz: 421.584). `pingo_t` 97,8 KiB; os 113 KiB de pesos do
vocoder antigo em RAM deixaram de existir. No QEMU com relógio preso às instruções: 151 milhões de instruções por segundo de fala, contra 522 milhões do
Letras 64 de 16 kHz. **Estimativa**, com 1 instrução por ciclo a 240 MHz: 1,6x o tempo real num núcleo. A mesma conta dá 0,46x para o de 16 kHz; o
modelo publicado, também em C simples, mediu 0,47x na TTGO.
**Não medido:** velocidade na placa e qualidade ao ouvido (página `letras24/escuta24.html`).

**Erros que custaram tempo.** `export_c.py` tinha `FEATURE_DIM` fixo em 20 e o C lia lixo nos agudos (agora `pingo.h` recusa pesos de versões diferentes).
O `#include "hn_weights.h"` acha primeiro o arquivo da mesma pasta, então o teste comparava com pesos velhos (agora compila numa pasta separada).

**Menores ainda.** O sanoTTS tem vozes "nano" de ~110 mil parâmetros (24 kHz, pt incluído), mas recebe fonemas do espeak-ng. Letras menores já treinadas em
16 kHz + hn de 16 kHz (`hn16_aprovado_passo6000.pt`), sem treinar nada (WER e DNSMOS, F_s4 / M_sm4):

| | parâmetros no total | WER | DNSMOS |
|---|---:|---:|---:|
| Letras 48 + hn | 151.118 | 1,00 / 1,00 | 2,95 / 3,09 |
| Letras 40 + hn | 119.862 | 1,57 / 1,57 | 2,81 / 2,85 |
| Letras 32 + hn | 102.814 | 1,43 / 1,29 | 2,82 / 2,80 |

**Varredura de tamanhos em 24 kHz (2026-12-24, PC 4070, 2h41 de treino).** 7 leitores de letras x 4 vocoders hn = 28 pares, todos sem dicionário. WER e DNSMOS abaixo são
a média das duas vozes e dos 4 vocoders (ou dos 7 leitores); uma semente por modelo, então diferenças de WER até ~0,2 podem ser acaso.

| Leitor | largura / camadas / ff | parâmetros | WER | DNSMOS |
|---|---|---:|---:|---:|
| l64 | já existia | 194.753 | 1,00 | 3,03 |
| l48 | 48 | 116.081 | 1,06 | 3,01 |
| l40 | 40 / 8 / 60 | 72.937 | 1,40 | 2,92 |
| l32 | 32 / 8 | 60.129 | 1,43 | 2,92 |
| l32m | 32 / 8 / 48 | 48.865 | 1,46 | 2,86 |
| l24 | 24 / 8 / 48 | 36.121 | 2,08 | 2,84 |
| l24g | 24 / 12 / 48 | 46.297 | 3,27 | 2,90 |

| Vocoder (largura) | parâmetros | WER | DNSMOS | instruções a menos por segundo |
|---|---:|---:|---:|---:|
| 48 | 36.101 | 1,71 | 2,93 | 0 |
| 32 | 17.989 | 1,65 | 2,92 | 13 M |
| 24 | 11.237 | 1,68 | 2,94 | 18 M |
| 16 | 6.021 | 1,64 | 2,90 | 23 M |

O tamanho do vocoder quase não muda as notas; o de 6 mil perde 1 a 2 dB acima de 8 kHz. Os vocoders pequenos treinaram com um terço dos clipes. Abaixo da largura 32 o leitor começa a errar.

Melhores pares, medidos com o áudio da biblioteca em C (texto cru, 100 frases por voz) e contados no emulador (`-icount`, 1 instrução por ciclo; **velocidade estimada, nunca medida na placa**):

| Par | parâmetros | WER F / M | DNSMOS F / M | firmware mínimo | `pingo_t` | M instr/s | estimativa |
|---|---:|---:|---:|---:|---:|---:|---:|
| l64 + 36 mil | 230.982 | 1,14 / 1,05 | 3,08 / 3,04 | 340 KiB | 98 KiB | 151 | 1,6x |
| **l48 + 11 mil** | 127.414 | 1,05 / 1,09 | 3,10 / 3,02 | 273 KiB | 92 KiB | 106 | 2,3x |
| l32 + 11 mil | 71.430 | 1,76 / 1,52 | 2,95 / 3,00 | 241 KiB | 50 KiB | 85 | 2,8x |
| l32m + 11 mil | 60.166 | 1,76 / 1,48 | 2,95 / 3,01 | 234 KiB | 50 KiB | 82 | 2,9x |
| **l32m + 6 mil** | 54.950 | 1,57 / 1,33 | 2,90 / 2,94 | 231 KiB | 50 KiB | 78 | 3,1x |
| l24 + 6 mil | 42.190 | 2,10 / 1,90 | 2,90 / 2,82 | 222 KiB | 47 KiB | 73 | 3,3x |

**Escolhido: l48 + 11 mil (127 mil parâmetros).** O o autor ouviu os cinco tamanhos: 127 mil "parece ser o limite entendível", e a qualidade está "bem melhor que o edge original". Ele é o padrão de `letras24/c/` desde então.
Os de 60, 55 e 42 mil foram reprovados de ouvido, mesmo com WER de 1,5 a 2%: o Whisper adivinha pelo contexto o que uma pessoa não entende. **WER baixo não basta para aprovar um tamanho; a escuta decide.** Falta medir na placa.

**Edge publicado x novo padrão**, mesmas 100 frases por voz e mesmo avaliador (F_s4 / M_sm4):

| | edge publicado | Pingo 24 (l48 + 11 mil) |
|---|---:|---:|
| parâmetros | 379.814 | 127.414 |
| pesos compilados | 263 KiB | 84 KiB |
| RAM | ~155 KiB (113 de pesos + ~43 KB medidos na TTGO) | 92 KiB (`pingo_t`) |
| WER | 0,81 / 1,09 | 1,05 / 1,09 |
| DNSMOS | 2,78 / 2,87 | 3,10 / 3,02 |
| C simples no Mac, `-O2` | ~130x | ~200x |
| C simples no ESP32 | 0,47x, dois núcleos (medido) | 2,3x, um núcleo (estimado) |
| firmware otimizado na TTGO | 1,12x (medido) | ainda não existe |

## 10. Pingo 16, Pingo 24 e a comparação em C (2026-12-24)
**Nomes.** Dois experimentos com a mesma técnica, para não confundir:
- **Pingo 16** = `letras48-hn/` (16 kHz, 151 mil parâmetros), feito na sessão "pingo letras48-hn".
- **Pingo 24** = `letras24/` (24 kHz, Letras 48 + vocoder de 11 mil, 127 mil parâmetros), feito na sessão "pingo letras24". **Foi o modelo escolhido de ouvido:** o autor ouviu os dois lado a lado e disse "48, 24 kHz é o melhor". O Pingo 16 ele achou "um pouco pior" que o publicado. O de 16 kHz fica guardado como experimento.
- **Pingo 24 leve** = `letras24-leve/` (os mesmos pesos do Pingo 24, com o C mais econômico). **É o padrão desde 2026-12-25:** "vamos ficar com o modelo menor que voce achou". `letras24/` fica como origem dos pesos e referência de comparação.

**Como se chegou aqui.** O edge publicado soava sujo por causa do vocoder xxs. O vocoder hn (tons + ruído, `vocoder-hn/`) resolveu: DNSMOS de 2,74 / 2,86 para 3,06 / 3,09 com o mesmo acústico, e ele achou "muito melhor". Depois a pergunta foi quanto dava para diminuir.

**Técnica dos dois.** Regras escrevem números por extenso -> o leitor Letras 48 lê letras, sem dicionário, e prevê duração e features a cada 10 ms (4 bits) -> uma rede pequena prevê envelopes (8 bits) -> contas fixas somam tons do pitch até 8 kHz e ruído moldado. Diferenças:

| | Pingo 16 | Pingo 24 |
|---|---|---|
| features por quadro | 20 | 24 (as 4 a mais: energia de 8 a 12 kHz) |
| rede do vocoder | 35 mil | 11 mil |
| soma dos tons | tabela com um ciclo da voz (FFT inversa), lida com interpolação de 4 pontos | tom por tom (Horner) |
| escalas e vetores | 16 bits (`meia.h`) | 32 bits |
| vocoder treinado com features previstas por | acústico de fonemas do edge | leitor de letras |

A última linha pode explicar parte da perda no Pingo 16 (o vocoder nunca treinou com um leitor de letras). Hipótese, não testada.

**Medidas em C, do mesmo jeito** (ESP32 `-O2`; instruções no QEMU com `-icount`, `-O3 -ffast-math`, 2 frases por voz; WER e DNSMOS F / M):

| | edge publicado | Pingo 16 | Pingo 24 |
|---|---:|---:|---:|
| compilado, modelo + código | 276,7 KiB | 122,2 KiB | **105,7 KiB** |
| firmware mínimo | 438 KiB | 291 KiB | **273 KiB** |
| RAM (`pingo_t` + fixa), 96 letras | ~209 KiB calculados | 102 KiB | 100 KiB |
| milhões de instruções por segundo de fala, F / M | 537 / - | 113 / 114 | **106 / 111** |
| WER | 0,81 / 1,05 | 1,09 / 0,90 | 1,05 / 1,09 |
| DNSMOS | 2,74 / 2,86 | 3,01 / 3,11 | 3,10 / 3,02 |

O Pingo 24 é mais eficiente, mas por pouco em velocidade; a voz masculina pesa mais nele porque tem mais tons para somar. WER e DNSMOS não mostram a diferença que ele ouviu: decidir de ouvido.

**Correção da velocidade estimada.** O 0,47x do publicado na TTGO usou os dois núcleos; a conta de 1 instrução por ciclo dá 0,67x para o núcleo do vocoder, então o real foi ~70% da conta. Para o Pingo 24, em vez de 2,3x, esperar ~1,6x num núcleo. **Nada disso foi medido na placa.**

**Cortes testados sem treino.** Escalas e vetores em 16 bits: -10 KiB, DNSMOS igual, WER 1,09 / 0,90 contra 0,90 / 0,86 em 32 bits (~5 palavras em ~4.200, dentro do ruído). Escalas em 8 bits: features mudam 0,13 desvio, descartado. Acústico em 3 bits sem retreino: a duração total muda 11%, descartado. Vocoder em 4 bits nas camadas pontuais: DNSMOS masculino cai de 3,02 para 2,93.

**Teste: Pingo 24 leve** (`letras24-leve/`, mesma rede e mesmos pesos do Pingo 24, só o C muda). Dois truques do Pingo 16: tabela com um ciclo da voz no lugar da soma tom por tom (com exponencial aproximada) e valores em 16 bits.

| | Pingo 24 | Pingo 24 leve |
|---|---:|---:|
| compilado para ESP32 | 105,7 KiB | **98,3 KiB** |
| firmware mínimo | 273 KiB | 267 KiB |
| milhões de instruções por segundo de fala, F / M | 106 / 111 | **98 / 98** |
| RAM | 100 KiB | 100 KiB |
| WER, F / M | 1,05 / 1,09 | 1,09 / 0,95 |
| DNSMOS, F / M | 3,10 / 3,04 | 3,11 / 3,05 |

Funcionou: 7% menor, 10% menos instruções, mesmas notas. A tabela não muda o som (-68 dB ou menos em 200 frases). Os 16 bits mudam um pouco a duração de 41% das frases, sem efeito nas notas. **Falta:** medir na placa. O que sobra (voz masculina): leitura 9, decodificador 49, vocoder 39 milhões; o próximo corte provável é a exponencial do decodificador (~10 milhões, estimado).

**Separar as vozes (2026-12-25, só analisado).** As duas vozes usam a mesma rede; cada uma é um vetor de 48 números (96 bytes em 16 bits). Tirar uma voz, sem treinar, não diminui nada. Uma rede menor treinada com uma voz só (leitor de 73 mil, ~75 KiB estimados) foi proposta e não foi feita: ele preferiu ficar com o Pingo 24 leve.

## 11. Pingo 24 leve na TTGO e a meta do small_tts_bench (2026-12-25)

**Na placa, medido.** TTGO T-Display V1, um núcleo, C da biblioteca sem mudança (`letras24-leve/esp32/`): 1,09x o tempo real com tudo na flash, 1,30x com a flash em QIO e **1,66x** com o vocoder e o código do leitor na RAM. Primeiro som em 63 a 281 ms. O áudio bate com o do Mac (-68 dB ou menos). O edge publicado, com o C simples e dois núcleos, faz 0,47x; com o firmware MAC16, 1,12x. Ainda sobra um núcleo inteiro.

**Meta nova do autor:** "precisamos bater todos dessa lista e ficar em top 1", https://erogol.com/small_tts_bench/ (47 modelos, 5 frases, só inglês, 1 thread num EPYC Rome de 2,0 GHz; ordenada por primeiro som). O Pingo não fala inglês, então hoje não entra.

| Coluna | Melhor em 2026-12-25 | Pingo 24 leve em português |
|---|---|---|
| primeiro som | 1 ms (stealth-tts, 103 mil) | ~1,8 ms (Mac M5 ocupado) |
| velocidade | 291x (stealth-tts) | ~350x (Mac M5, melhor de 60) |
| memória | 41 MB (Darian, quase tudo é o Python do teste) | 2,9 MB (programa em C, sem o Python) |
| WER | 0,0% (5 modelos, todos com 7,9 milhões ou mais) | 1,09 / 0,95 em 100 frases |
| UTMOS | 4,50 (nano-edge-tts Kokoro, 30 milhões) | não medido |

O processador deles é mais lento que o M5: as nossas colunas de velocidade não se comparam direto. Nenhum modelo lidera todas as colunas. Até 1 milhão de parâmetros, o melhor UTMOS é 4,45 (Chotu, 792 mil); na faixa de 100 mil, 4,18 (stealth-tts).

**Motor para PC (`letras24-leve/pc/`), medido em português no Ryzen 5 5600GT**, do jeito da lista (5 textos, mediana de 3, 1 thread): o C do ESP faz 304x e 1,86 ms; com os pesos abertos em float e FFT vetorial, **~1.450x e 0,24 ms**, mesmo som. Dentro do Python soma 2 MB. O líder da lista (stealth-tts) tem 291x e 1 ms no EPYC Rome de 2,0 GHz deles, que é mais lento que o Ryzen: supondo até 2,7 vezes mais lento, ficaríamos em ~540x e ~0,65 ms (**estimado**). Conclusão: sobra velocidade para um modelo inglês maior, o que ajuda WER e UTMOS.

**Inglês, o que já se sabe.** PC 4070 livre (42 GB de disco). Professor pretendido: Kokoro-82M, voz af_heart (Apache-2.0), que já entrega a duração de cada som; não está em nenhum dos dois computadores. As frases de teste da lista ficam fora do treino.

**WER em português do motor de PC** (mesmas 100 frases, Whisper large-v3-turbo na 4070): feminina 1,05%, masculina 0,71% (C do ESP: 1,09% / 0,95%); DNSMOS 3,07 / 2,96 (C do ESP: 3,11 / 3,02). Parte dos erros é grafia (arquitecto/arquiteto, cerimónia/cerimônia). Nos 5 textos da lista traduzidos: 3,91%, todo ele de "15h45" lido certo como "15 horas e 45 minutos"; nenhuma palavra errada de fato. Os 5 textos são poucas palavras: servem de conferência, não de nota.

**Dados em inglês: `n4ze3m/tiny-voca`** (indicado pelo autor; CC BY 4.0, creditar Muhammed Nazeem): 17.371 clipes, 19,1 h, 24 kHz, vozes sintéticas F2 e M2, com a duração de cada fonema em quadros de 10,7 ms (`annotations/v4`). Substitui o Kokoro e o Tatoeba. Cuidados: quase não tem algarismos (as regras de números ficam no nosso código) e os quadros são de 10,7 ms, não de 10. Baixado para `C:\Users\voce\jobs\pingo-en\dados`.

**UTMOS (o avaliador da lista, SHA-256 conferido; no PC em `jobs\utmos`, código em `ingles/treino/{nota_utmos,porque}.py`), 2026-12-25.** Médias F / M:

| Áudio | F | M |
|---|---:|---:|
| Pingo 24 leve em português, 5 textos da lista traduzidos | 1,66 | 1,41 |
| português original do dataset | 3,26 | 3,08 |
| português, vocoder de 11 mil com características reais | 2,31 | 1,78 |
| inglês original (tiny-voca) | 4,44 | 4,45 |
| inglês, vocoder de 11 mil (português, sem ajuste), características reais | 3,27 | 2,91 |
| inglês, vocoder de 11 mil ajustado (3-4 mil passos, ainda em treino) | 3,36 | 2,77 |
| inglês, vocoder de 36 mil (português, sem ajuste) | 3,19 | 3,39 |

Conclusões: (1) o UTMOS desconta mais de 1 ponto do português mesmo com áudio original, então não serve para comparar entre línguas; volume não muda a nota. (2) **O vocoder hn é o gargalo**: com características perfeitas perde mais de 1 ponto, e triplicar o tamanho quase não ajuda. Um leitor maior sozinho não resolve. Para a lista, testar um vocoder maior de outro tipo (iSTFT com espectro completo, código nosso), já que há folga de velocidade.

**Inglês em treino**: `ingles/` (prepara.py: 17.326 clipes, 0 perdidos; `treino/fila_en.ps1`): leitor de fonemas 48 (120 mil) e 96 (424 mil) + vocoder de 11 mil ajustado do português.

**PARA DEPOIS (pedido do autor, 2026-12-25): vocoder iSTFT.** Trocar o hn por uma rede que prevê magnitude e fase do espectro completo e volta ao som com uma iSTFT; código nosso, 24 kHz, tamanho a testar entre ~100 mil e ~400 mil parâmetros. Motivo: o hn trava o UTMOS em ~3,0-3,4 mesmo com características perfeitas. Verificar também se as 24 características atuais bastam ou se é preciso mel. Não iniciar sem ele pedir.

**De onde vêm os dados dos modelos da lista (lido nas páginas deles, 2026-12-25).**

| Origem dos dados | Modelos (UTMOS na lista) | Como |
|---|---|---|
| Kokoro-82M lendo frases (destilação) | nano-edge 4,50 / v2 4,43, BHOLE 4,42, Paradee 4,39, sanoTTS heart 3,71-3,97 | Paradee: 12 mil frases do WikiText-103 = 23,9 h, com duração, tom e energia tirados do próprio Kokoro; nano-edge v2: 91.812 frases + 30 mil |
| Maya-1, vozes desenhadas por texto | Kale tiny 4,49, nano 4,37 | 204,7 h, 10 vozes, dataset aberto `KaleComputer/kale-tts-1-data` (CC BY 4.0, 19,9 GB); eles dizem que ~25 h por voz basta |
| Qwen3-TTS, vozes desenhadas | tiny-voca 4,42, PiVo 4,36 | 17,6 h e 12,3 h, duas vozes; **é o que usamos** |
| Gravações reais | small_tts 4,18, SmollerTTS 3,53, Linnet 4,07, wilga 4,21 | LJSpeech, Hi-Fi TTS etc. |
| Não divulgado | stealth-tts 4,18, Darian 3,97-4,32, Inflect | |

- O nosso dataset tira 4,45 no nosso medidor; o Kokoro tira 4,51-4,52 segundo as páginas do Paradee, Inflect e BHOLE. Trocar rende no máximo ~0,06: **os dados não são o gargalo**, o vocoder é.
- Ganho real do Kokoro seria outro: duração, tom e energia exatos por fonema e frases à vontade.
- **Correção ao item do iSTFT:** harmônico + ruído NÃO é ruim por natureza: o 1º em UTMOS (nano-edge, decodificador de 1,75M) e o Kale nano (3,7M) usam harmônico + ruído. O nosso é ~100 vezes menor (11 mil). Comparar os dois tipos com tamanho igual.
- O PiVo e o tiny-voca chegam a 4,36-4,42 com dados iguais ou parecidos aos nossos: prova de que o dataset permite passar de 4.

**Primeiro modelo em inglês (2026-12-25), 100 frases fora do treino, a partir dos fonemas do dataset.** Pesos em `ingles/pesos/` (voz_e48, voz_e96, voc_en11). Leitor com pesos de 4 bits; vocoder em float (PyTorch, não o C).

| | parâmetros | WER F / M / todos | DNSMOS F / M | UTMOS F / M |
|---|---:|---:|---:|---:|
| pequeno (48) + vocoder 11 mil | 131.110 | 1,11 / 0,76 / 0,94 | 3,02 / 3,01 | 3,21 / 2,60 |
| maior (96) + vocoder 11 mil | 435.430 | 0,97 / 0,30 / 0,65 | 3,12 / 3,13 | 3,52 / 2,92 |
| gravação original | | 0,69 / 0,61 / 0,65 | 3,18 / 3,29 | 4,45 / 4,44 |

Treino: 41 min (leitores e etapa 1 do vocoder juntos em 16 min; etapa 2 em 25 min). O vocoder da etapa 2 foi treinado com as características previstas pelo leitor pequeno. Os nomes próprios concentram os erros. Falta: texto -> fonemas em inglês (dicionário + regras de números), exportar para C, medir nos 5 textos da lista.

**Inglês em C, de texto puro a som (2026-12-25).** `ingles/texto/monta.py` + `exporta.py` montam o dicionário; `ingles/c/en_texto.c` lê o texto; `ingles/pc/` é o motor (`make TAM=e48|e96`), com `pingo.py` para Python.

- Dicionário: pronúncia do próprio tiny-voca (só o treino) + misaki us_gold/us_silver (Apache-2.0) convertido para os mesmos símbolos. 176 mil palavras; guardamos só as 55 mil que as regras de letras erram. Dados: ~1,6 MB. Palavra desconhecida: regras de letras (acertam 65% das palavras fora, sem contar o acento).
- Números, datas, horas, dinheiro, %, unidades, siglas, telefone, abreviações: em C, sem dicionário extra. ASan/UBSan limpo com 20 mil linhas aleatórias; C = Python em 25.136 palavras.
- Contra as anotações das 296 frases de teste: 1,48% de sons diferentes (quase tudo vogal fraca, "ə"/"ɐ").

| 100 frases fora do treino | WER dos fonemas, PyTorch | WER dos fonemas, C | WER do texto puro, C | UTMOS C (F / M) |
|---|---:|---:|---:|---:|
| pequeno (131 mil) | 0,94 | 0,80 | 0,94 | 3,20 / 2,60 |
| maior (435 mil) | 0,65 | 0,65 | 0,94 | 3,48 / 2,91 |

| 5 textos da lista, Ryzen 5 5600GT, 1 thread, voz feminina | pequeno | maior |
|---|---:|---:|
| primeiro som, mediana (pior), C | 0,23 (0,42) ms | 0,68 (1,23) ms |
| primeiro som, mediana, em Python | 0,25-0,27 ms | 0,69-0,71 ms |
| velocidade, C | ~1.215x | ~680x |
| memória do processo em Python, sem numpy | 16,4 MB | 17,9 MB |
| WER F / M (Whisper turbo; só formato: "March 14", "3.45") | 0,82 / 2,46 | 2,46 / 2,46 |
| UTMOS F / M | 2,77 / 2,34 | 3,09 / 2,72 |

- Não é a medição oficial: a lista usa EPYC 2,0 GHz e Whisper large-v3, e o WSL do PC não tem numpy (a memória deles inclui). Estimativa no servidor deles (até 2,7x mais lento): pequeno ~0,7 ms e ~450x (1º em primeiro som e velocidade); maior ~1,9 ms e ~250x (perderia o 1º nos dois; os líderes têm 1,02 ms e 291x).
- Ideia para o maior: ler só o começo da frase antes do primeiro som (o leitor enxerga ~26 símbolos à frente), sem mudar pesos.
- UTMOS nos textos da lista fica entre os últimos (mínimo de lá: 2,60).
- Falhas conhecidas: nome fora do dicionário ("Louise" sai "Luz") e palavra composta rara ("drumbeats").

**Inglês com foco no ESP32 (2026-12-25, pedido do autor: "precisa ser bem pequeno e rápido").** UTMOS nas mesmas 60 frases, leitor e48, F / M:

| Vocoder | UTMOS | Na TTGO |
|---|---:|---|
| 11 mil, receita antiga | 3,21 / 2,60 | cabe |
| 11 mil, receita nova (`v2_h24`, 20 mil passos) | 3,55 / 3,45 | cabe |
| 26 mil, receita nova (`v2_h40`, 10 mil passos) | 3,58 / 3,35 | cabe, mesma velocidade no motor antigo |
| 115 mil (`v2_h80`) | 3,82 / 3,61 | 0,81x: não acompanha a fala |
| 167 mil (`v2_hn`) | 3,89 / 3,70 | não medido |
| iSTFT de 180 mil | 1,31 / 1,38 com 8 mil passos | abandonado: não aprende a fase |

Receita nova (`treino/treina2.py`): 2 mil passos só com distância espectral, depois discriminadores de espectrograma e de períodos. O ajuste conjunto (`treina3.py`) está abaixo.
Dicionário: 1.618 -> 289 KiB (palavras guardadas como impressão digital de 12 bits), e agora opcional, com um pequeno de 19 KiB. Motor do ESP32: 2,50x -> 3,71x (decodificador em inteiros) -> 7,06x com dois núcleos (vocoder: fase por tabela, FFT nova, inteiros), 4,25x com um; o vocoder de 26 mil faz 6,42x; tabelas em `ingles/esp32/README.md`. No Ryzen (C): vocoder de 11 mil ~1.420x, de 115 mil ~950x.

**Escolhido: `j40`** (leitor e48 + vocoder de 26 mil ajustados juntos por 24 mil passos; pesos em `ingles/pc/j40/`, treinos em `ingles/pacote/j40/`, fora do git). Do texto puro ao som, código C do ESP32, 100 frases (UTMOS nas 60 primeiras):

| Versão | UTMOS F / M | DNSMOS F / M | WER | UTMOS nos 5 textos da lista |
|---|---:|---:|---:|---:|
| `h24` (11 mil, sem ajuste), completo | 3,55 / 3,39 | 2,96 / 3,03 | 0,87% | 3,31 / 3,23 |
| `j24` (11 mil, ajustado), completo | 3,55 / 3,40 | 3,06 / 3,17 | 1,23% | 3,39 / 3,17 |
| **`j40`, completo** | **3,71 / 3,52** | 3,11 / 3,14 | 1,16% | 3,54 / 3,34 |
| **`j40`, dicionário pequeno** | **3,72 / 3,51** | 3,10 / 3,15 | 1,45% | 3,55 / 3,33 |

O ganho só apareceu na segunda metade do treino (3,52 aos 12 mil passos, 3,67 no fim). TTGO: 6,56x, primeiro som 45 a 132 ms, 126 KiB de RAM livres, firmware de 397 KiB com o dicionário pequeno. Ryzen: ~1.255x em C, 1.050x e 0,28 ms pelo Python, 15,2 MB sem numpy.


**De onde vêm os erros de pronúncia (586 gravações de teste, Whisper large-v3-turbo, 2026-12-25).** WER: gravação original 0,56%; `j40` lendo os sons anotados 0,74%; leitor e96 lendo os sons 0,60%; `j40` a partir do texto 1,08% (dicionário pequeno 1,32%). Ou seja, a articulação está perto do teto e o maior pedaço evitável era o texto. Defeitos achados e corrigidos: a conversão do misaki aprendia trocas raras como regra ("practically" terminava em "-lai", "owl" virava "al", ~1.600 palavras com o ditongo trocado), agora só aceita trocas que ocorrem em 5% das vezes ou mais; o compactador tratava "ʌ" e "ə" como iguais na sílaba forte ("plum"); "Ms." era lido "maiz"; "Beth" vem errada no misaki; palavra desconhecida em "-s" passa a ser lida como singular + s. Depois: 0,98% e 1,24%. Quase tudo que sobra é nome próprio (Jerry, Louise, Natasha, Toby), que o misaki não tem.

**Nomes próprios do CMUdict (BSD, Carnegie Mellon; baixado com ok do autor, 2026-12-25).** `texto/nomes.py` converte o CMUdict para os nossos sons (858 palavras reservadas: 91,3% iguais fora vogais fracas). No dicionário completo entram só os 3.055 nomes que estão nas listas do macOS ou da Faker (MIT): +7 KiB, 212,6 KiB. No pequeno, só os nomes mais comuns: +2 KiB, 21,4 KiB. WER nas 586 gravações com o `j40`: completo 0,98% -> **0,80%**; pequeno 1,24% -> **1,07%** (lendo os sons anotados: 0,74%; gravação original: 0,56%). Guardar as 74 mil palavras custaria +175 KiB. Se publicar: citar CMUdict e Faker.

**Leitores com treino longo + ajuste conjunto com todas as gravações (2026-12-26).** `voz_e48L` (largura 48, 40 mil passos) e `voz_e64` (largura 64); depois `treina3.py` com PARTE=1, 24 mil passos, um de cada vez (1h25 cada; os dois juntos não cabem em 12 GB e travam). Tudo pelo motor C do ESP, 586 gravações, dicionário novo:

| | j40 (aprovado) | **j40L** | j64 |
|---|---:|---:|---:|
| WER lendo os sons | 0,74% | 0,62% | 0,62% |
| WER do texto, dic. completo | 0,80% | **0,75%** | 0,76% |
| WER do texto, dic. pequeno | 1,07% | 1,06% | 1,02% |
| UTMOS F / M (60 primeiras) | 3,71 / 3,49 | **3,87 / 3,76** | 3,88 / 3,82 |
| DNSMOS F / M | 3,11 / 3,18 | 3,03 / 3,16 | 2,97 / 3,17 |
| TTGO, 2 núcleos, dic. pequeno | 6,56x | **6,57x** | 4,76x |
| Firmware, dic. pequeno | 407 kB | 410 kB | 451 kB |

Original: WER 0,56%, UTMOS 4,42 / 4,44. O `j40L` empata com o j64 em pronúncia, com o tamanho e a velocidade do aprovado: é o recomendado; falta a escuta. Pesos em `ingles/pc/j40L/`, checkpoints em `ingles/pacote/j40L/`, áudios em `ingles/out/pron_*.mp3`. O DNSMOS caiu um pouco na voz F.

**`j40L` no Ryzen 5 5600GT, 1 thread (2026-12-26):** C 1.193 a 1.218x, 0,25 a 0,27 ms; por Python (jeito da lista) ~1.000x, 15,2 MB sem numpy. Nas 5 frases da lista: nenhuma palavra errada nas duas vozes, UTMOS 3,69 / 3,52. A lista tem agora 50 modelos (atualizada em 2026-12-26); líder stealth-tts 1 ms e 291x; UTMOS melhor 4,51, só 3 abaixo de 3,69.

**Dicionário pequeno com as palavras do dia a dia (2026-12-26).** `texto/frequentes.txt`: 15.252 palavras inteiras do vocabulário do Whisper (MIT), em ordem de uso; entram só as que as regras erram. 21,4 -> 28,0 KiB (7.272 palavras). **Como os rivais tratam o texto (lido nas páginas deles, 2026-12-26):** stealth-tts tem 103 mil parâmetros de voz (0,44 MB) + 8,4 MB de texto à parte (léxico e palpites em .tsv.gz, rede de pronúncia 3,3 MB, etiquetador); sanoTTS heart-nano 104 mil de voz + rede de 96,5 mil + dois dicionários + tabela de 618.928 palavras, pacote de 4,2 MB; no ESP32-S3 usa espeak-ng. Os "200 mil parâmetros" não contam os dicionários. O stealth tem UTMOS 4,18 com voz do nosso tamanho: há espaço para naturalidade sem crescer.

**Dicionário em arquivo separado (2026-12-26, pedido do autor).** `ferramenta/faz_dicionario.py` (só Python 3) transforma lista de palavras (ARPAbet ou os nossos sons) em `.dic`; `en_abre(lugar, memoria, n)` lê no lugar, sem copiar: 0 = palavras próprias, 1 = no lugar do embutido. Na TTGO há duas áreas (`dic` em 0x200000, `meu` em 0x280000) e `troca_dicionario.sh` grava só o arquivo. Provas: 35.906 linhas iguais entre embutido e arquivo (completo e pequeno); 124.911 palavras do CMUdict voltam iguais pelo C; 255 arquivos estragados, todos recusados, sanitizadores limpos; na placa pequeno e completo a 6,56x, som igual ao do Mac. O arquivo leva a soma das regras de leitura: mudou a regra, gere de novo (`exporta.py` já refaz `dicionarios/`).

**Meta nova do autor (2026-12-26): a qualidade tem que bater o stealth-tts (UTMOS 4,18 na lista).** Onde se perde (`treino/onde.py`, 60 frases, F/M): gravação 4,43/4,43; características reais + maior vocoder (167 mil) 3,70/3,83; `j40L` 3,80/3,76. O limite é o vocoder. `teto.py` (sem rede, controles ajustados à gravação, 12 frases; gravação 4,18/4,45): síntese atual só 3,29/3,85. `partes.py`: a fase é o que mais pesa (voz M: fase mínima 3,37; fase medida até 2 kHz 3,96, até 4 kHz 4,04); a resolução do envelope (32, 48 pontos) quase não muda. São 12 frases: tendência, não número final. Em teste (`fila11.ps1`, 16 mil passos, PARTE=3): f_a = atual, f_b = rede prevê 24 pontos de fase, f_c = b + envelope a cada 5 ms, f_d = c + harmônicos até 11,8 kHz. `j40M` (treino longo do j40L) interrompido no passo 5 mil, dá para retomar. Regra: não treinar usando o próprio UTMOS como perda, porque sobe a nota sem melhorar a voz.

**Mesmo juiz para os dois (2026-12-26, áudios do stealth baixados de erogol.com com ok do autor; só para medir e ouvir, nunca treinar, não publicar).** 5 frases da lista: stealth UTMOS 4,179 (a lista diz 4,18: o nosso avaliador confere) e DNSMOS 3,36; `j40L` 3,69 / 3,52 e 3,01 / 3,08. Passar o nosso por MP3 96 kbps não muda (3,70 / 3,53). Meta: passar de 4,18 e de 3,36.

**Resultado da fase prevista (16 mil passos, 60 frases, leitor `voz_e48L`):** f_a (atual) 3,69 / 3,42; f_c (fase + envelope a cada 5 ms) 3,45 / 3,25: **pior**, também com características reais (3,28 / 3,25 contra 3,42 / 3,15 do f_a, aí a voz M sobe um pouco). f_b e f_d ainda treinando. Dados de treino: UTMOS 4,44 nas duas vozes (200 gravações cada), portanto o dataset não limita essa nota. Próximas apostas na fila (`fila13.ps1`): f_r = hn + rede de retoque no espectro até ~4 kHz (`treino/ret.py`, 76 mil parâmetros), f_v = f_a só com a voz feminina (`VOZ=0`; comparar só a coluna F).
