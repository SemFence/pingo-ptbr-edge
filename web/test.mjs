// node test.mjs: the WebAssembly must sound like the C engine of this computer.
import { execFileSync } from "node:child_process"; import { mkdtempSync, readFileSync } from "node:fs"; import { tmpdir } from "node:os"; import { Pingo } from "./pingo.js";
const T = mkdtempSync(tmpdir() + "/pingo-"), here = new URL(".", import.meta.url).pathname; let bad = 0; const check = (name, ok, more = "") => { console.log(ok ? "ok  " : "FAIL", name, more); ok || bad++; };
const TEXTS = { pt: ["pt-br", "Olá! Eu sou o Pingo. O voo sai no dia 03/06 às 6h45 e custa R$ 249,90."], en: ["en", "Hello! I am Pingo. The flight leaves on June 3rd at 6:45 a.m. and costs $249.90."] };
for (const [lang, [dir, text]] of Object.entries(TEXTS)) {
  execFileSync("make", ["-s", "-C", `${here}../${dir}/c`, "say"]); const tts = await Pingo.load(lang);
  for (const [v, voice] of ["female", "male"].entries()) {
    execFileSync(`${here}../${dir}/c/say`, [text, `${T}/a.wav`, String(v)]); const f = readFileSync(`${T}/a.wav`), ref = new Int16Array(f.buffer.slice(f.byteOffset + 44, f.byteOffset + f.length));
    const t = performance.now(), pcm = tts.speak(text, { voice }), ms = performance.now() - t; let ab = 0, aa = 0, bb = 0; const n = 24000; for (let i = 0; i < n; i++) { ab += pcm[i] * ref[i]; aa += pcm[i] ** 2; bb += ref[i] ** 2; }
    const same = ab / Math.sqrt(aa * bb), level = Math.sqrt(pcm.reduce((s, x) => s + x * x, 0) / ref.reduce((s, x) => s + x * x, 0));
    check(`${lang} ${voice}`, Math.abs(pcm.length - ref.length) <= 240 && same > 0.98 && Math.abs(level - 1) < 0.05, `${pcm.length} samples (C ${ref.length}), first second ${same.toFixed(4)}, level ${level.toFixed(3)}, ${(pcm.length / 24 / ms).toFixed(0)}x real time`);
  }
  const long = Array(300).fill(text).join(" "), one = tts.speak(text).length; const all = tts.speak(long).length; check(`${lang} long text`, all > one * 280 && all < one * 320, `${(all / 24000 / 60).toFixed(0)} minutes`);
  check(`${lang} empty text`, tts.speak("").length === 0); const s = tts.stream(text); s.next(); let refused = false; try { tts.speak("x"); } catch { refused = true; } s.return(); check(`${lang} two at once`, refused && tts.speak(text).length === one);
  check(`${lang} wav`, tts.wav(text).size === 44 + one * 2);
}
process.exit(bad ? 1 : 0);
