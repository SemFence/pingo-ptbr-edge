# Pingo edge

Voz que roda dentro de um **ESP32 comum**, em **português do Brasil** e em **inglês**. Entra texto, sai fala em 24 kHz, em C puro, sem internet e sem PSRAM. *[In English](README.en.md)*

**Experimente:** [instalar num ESP32 pelo navegador](https://semfence.github.io/pingo-edge-ttgo/) · [ouvir no navegador, sem placa](https://huggingface.co/spaces/semfence/pingo-ptbr-demo)

| | Português | English |
|---|---|---|
| Pasta | [`pt-br/`](pt-br/) (2.0.1) | [`en/`](en/) (1.0.2) |
| Hugging Face | [pingo-ptbr-edge](https://huggingface.co/semfence/pingo-ptbr-edge) | [pingo-en-edge](https://huggingface.co/semfence/pingo-en-edge) |
| Parâmetros | 199.318 | 203.014 |
| Pesos | 148 KiB | 150 KiB |
| Como lê o texto | direto das letras, sem dicionário | regras e dicionário embutido (296 KiB, ou 111 KiB na versão pequena) |
| ESP32 a 240 MHz, pesos na RAM | 4,03× o tempo real | 3,96× |
| ESP32 a 240 MHz, pesos na flash | 1,74× | 1,73× |
| Vozes | feminina e masculina | feminina e masculina |

As velocidades foram medidas numa TTGO T-Display V1, com o firmware de exemplo de cada pasta e sem Wi-Fi.

## O que tem aqui

| Pasta | O que é |
|---|---|
| [`pt-br/`](pt-br/), [`en/`](en/) | cada modelo completo: pesos, motor em C para computador e para ESP32, pacote Python, exemplos de áudio, treino e avaliação |
| [`installer/`](installer/) | firmware com os dois idiomas juntos e a página que o instala |
| [`web/`](web/) | os dois modelos em WebAssembly, para usar num site com `import` |
| [`lab/`](lab/) | experimentos, em português, inclusive o que deu errado |

A versão 1 (379.814 parâmetros, 16 kHz, só português) saiu da raiz e continua na [tag `v1`](https://github.com/SemFence/pingo-ptbr-edge/tree/v1).

## Licença

Livre para uso não comercial. **Uso comercial exige autorização por escrito da [SemFence](https://semfence.com).** Detalhes em [LICENSE.md](LICENSE.md); partes de terceiros em [THIRD_PARTY.md](THIRD_PARTY.md).
