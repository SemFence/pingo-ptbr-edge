// Pingo edge for the web: text in, 24 kHz speech out. No server and no dependencies; works in pages, workers and Node.
//   import { Pingo } from "./pingo.js";
//   const tts = await Pingo.load("en");               // or "pt"
//   audio.src = URL.createObjectURL(tts.wav("Hello!"));
// Copyright 2026 SemFence (https://semfence.com). Noncommercial use only; see README.md.
export const SAMPLE_RATE = 24000;
const VOICES = { female: 0, male: 1 }, LANGUAGES = ["pt", "en"], LIMIT = 8000, utf8 = new TextEncoder();

async function bytes(url) {
  if (url.protocol === "file:") return (await import("node:fs/promises")).readFile(url);
  const r = await fetch(url); if (!r.ok) throw new Error(`Pingo: ${url} answered ${r.status}`); return r.arrayBuffer();
}
function halves(text) {                       // cut near the middle, between sentences or at least between words
  const mid = Math.ceil(text.length / 2), head = text.slice(0, mid), at = Math.max(...[". ", "! ", "? ", "\n"].map((s) => head.lastIndexOf(s)));
  const cut = at > mid / 4 ? at + 1 : head.lastIndexOf(" ") > 0 ? head.lastIndexOf(" ") : mid; return [text.slice(0, cut), text.slice(cut)];
}

export class Pingo {
  #wasm; #busy = false;
  constructor(wasm, language) { this.#wasm = wasm; this.language = language; this.sampleRate = SAMPLE_RATE; }

  /** language: "pt" or "en". options.url: where the .wasm file is, if it is not next to this file. */
  static async load(language = "en", { url } = {}) {
    if (!LANGUAGES.includes(language)) throw new Error(`Pingo: no "${language}"; use "pt" or "en"`);
    const { instance } = await WebAssembly.instantiate(await bytes(url ? new URL(url, globalThis.location?.href ?? import.meta.url) : new URL(`./${language}.wasm`, import.meta.url)), {});
    instance.exports._initialize?.(); return new Pingo(instance.exports, language);
  }

  /** The audio as it is made: Int16Array pieces of up to 240 samples (10 ms). */
  *stream(text, { voice = "female", speed = 1 } = {}) {
    const v = VOICES[voice], w = this.#wasm; if (v === undefined) throw new Error(`Pingo: no voice "${voice}"; use "female" or "male"`);
    if (!(speed >= 0.5 && speed <= 2)) throw new Error("Pingo: speed goes from 0.5 to 2");
    if (this.#busy) throw new Error("Pingo: already speaking; load a second one to speak two texts at once");
    this.#busy = true;
    try {
      for (const todo = [String(text).normalize("NFC").replaceAll("\0", " ")]; todo.length;) {
        const piece = todo.shift(), b = utf8.encode(piece); if (b.length > LIMIT) { todo.unshift(...halves(piece)); continue; }
        const m = new Uint8Array(w.memory.buffer, w.pingo_text(), b.length + 1); m.set(b); m[b.length] = 0;
        if (w.pingo_begin(v, speed) < 0) {    // numbers grow when they are written out in words
          if (piece.length < 40) throw new Error("Pingo: could not read this text"); todo.unshift(...halves(piece)); continue;
        }
        for (let n; (n = w.pingo_more()) !== 0;) { if (n < 0) throw new Error("Pingo: could not speak this text"); yield new Int16Array(w.memory.buffer, w.pingo_pcm(), n).slice(); }
      }
    } finally { this.#busy = false; }
  }

  /** The whole audio, as one Int16Array. */
  speak(text, options) {
    const parts = [...this.stream(text, options)], all = new Int16Array(parts.reduce((n, p) => n + p.length, 0)); let at = 0;
    for (const p of parts) { all.set(p, at); at += p.length; } return all;
  }

  /** The whole audio, as a WAV file in a Blob. */
  wav(text, options) {
    const pcm = this.speak(text, options), v = new DataView(new ArrayBuffer(44)), tag = (o, s) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
    tag(0, "RIFF"); v.setUint32(4, 36 + pcm.byteLength, true); tag(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
    v.setUint32(24, SAMPLE_RATE, true); v.setUint32(28, SAMPLE_RATE * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); tag(36, "data"); v.setUint32(40, pcm.byteLength, true);
    return new Blob([v, pcm], { type: "audio/wav" });
  }
}
