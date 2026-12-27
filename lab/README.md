# Laboratório do Pingo edge

**Experimentos, não é a versão pronta.** O modelo publicado está na raiz deste repositório. Aqui fica o que está sendo testado para o ESP32, inclusive o que deu errado. Números e decisões: [`DIARIO.md`](DIARIO.md).

*Work in progress, in Portuguese. The released model is at the root of this repository.*

| Pasta | O que é |
|---|---|
| `letras/` | leitor que recebe letras, sem dicionário (16 kHz) |
| `vocoder-hn/` | vocoder de harmônicos + ruído |
| `letras24/`, `letras24-leve/` | Pingo 24 (24 kHz) e a versão leve, medida na TTGO |
| `letras48-hn/` | Pingo 16 |
| `ingles/` | versão em inglês, com dicionário separado e ferramenta de conversão |
| `ttgo/` | fonte do firmware e da página de instalação ([versão pronta](https://semfence.github.io/pingo-edge-ttgo/)) |
| `edge24k/` | primeiro teste do edge em 24 kHz |
| `pc/` | pesos finais, configurações e registros dos treinos |

Os scripts supõem as pastas e os dados do computador de treino; use-os como referência. Os dados de treino não estão aqui. Licenças: [`THIRD_PARTY.md`](THIRD_PARTY.md).
