# Pingo edge na web

Voz em **português do Brasil** e em **inglês** dentro do navegador, em WebAssembly. Sem servidor, sem dependências, e o texto não sai do aparelho. *English below.*

| Arquivo | Tamanho |
|---|---:|
| `pingo.js` | 4 KB |
| `pt.wasm` (modelo em português) | 218 KB |
| `en.wasm` (modelo em inglês, com o dicionário) | 531 KB |

Só o idioma pedido é baixado. Copie `pingo.js` e o `.wasm` para o seu site, na mesma pasta:

```js
import { Pingo } from "./pingo.js";

const tts = await Pingo.load("pt");                       // ou "en"
const audio = new Audio(URL.createObjectURL(tts.wav("São 14h30 e está 25% mais frio.")));
audio.play();                                             // dentro de um clique: o navegador exige
```

Ou importe direto, sem copiar nada:

```js
import { Pingo } from "https://cdn.jsdelivr.net/gh/SemFence/pingo-ptbr-edge@web-1.0.0/web/pingo.js";
```

| Chamada | Devolve |
|---|---|
| `await Pingo.load("pt" \| "en", { url })` | o modelo pronto; `url` só se o `.wasm` estiver em outro lugar |
| `tts.wav(texto, { voice, speed })` | um `Blob` WAV |
| `tts.speak(texto, { voice, speed })` | `Int16Array` com o áudio inteiro, em 24 kHz |
| `tts.stream(texto, { voice, speed })` | o áudio aos poucos, de 10 em 10 ms |

`voice` é `"female"` ou `"male"`; `speed` vai de 0,5 a 2. Funciona também em Web Workers (melhor para textos longos) e no Node. Precisa de um navegador com SIMD em WebAssembly.

Exemplo completo: [`example.html`](example.html). Demonstração: [Space no Hugging Face](https://huggingface.co/spaces/semfence/pingo-ptbr-demo).

**Licença:** livre para uso não comercial. Uso comercial, inclusive num site ou produto, só com autorização por escrito da [SemFence](https://semfence.com). Código em [PolyForm Noncommercial 1.0.0](LICENSE.md), modelos em CC BY-NC 4.0, terceiros em [THIRD_PARTY.md](THIRD_PARTY.md).

## In English

Speech in **English** and **Brazilian Portuguese** inside the browser, in WebAssembly. No server, no dependencies, and the text never leaves the device. Only the language you ask for is downloaded (531 KB for English, dictionary included; 218 KB for Portuguese).

```js
import { Pingo } from "./pingo.js";                       // or the jsDelivr address above

const tts = await Pingo.load("en");
const audio = new Audio(URL.createObjectURL(tts.wav("It is 2:30 p.m. and 25% colder.", { voice: "male" })));
audio.play();                                             // inside a click: browsers require it
```

`wav()` returns a WAV `Blob`, `speak()` the whole audio as `Int16Array` at 24 kHz, `stream()` the same audio 10 ms at a time. It also works in Web Workers and in Node, and needs a browser with WebAssembly SIMD.

**License:** free for noncommercial use. Commercial use, including in a website or product, needs written permission from [SemFence](https://semfence.com).

## Compilar / Build

`./build.sh` (Emscripten) e / and `node test.mjs`, que compara com o motor em C / which compares it with the C engine.
