// Text -> pieces the board takes in one request: whole sentences, up to max bytes of UTF-8. The board reads the text by itself.
const size = (s) => new TextEncoder().encode(s.normalize("NFC")).length;
export function plan(text, max) {
  const pieces = []; let piece = "";
  const add = (s, glue) => { const next = piece ? piece + glue + s : s; if (size(next) <= max) piece = next; else { if (piece) pieces.push(piece); piece = s; } };
  for (const line of text.split(/\n+/)) for (const sentence of line.trim().split(/(?<=[.!?…]["”')]*)\s+(?=[\p{Lu}\d"“'(¿¡])/u)) {
    if (!sentence) continue; if (size(sentence) <= max) { add(sentence, " "); continue; }
    for (const word of sentence.split(/\s+/)) if (size(word) <= max) add(word, " "); else for (const c of word) add(c, "");
  }
  if (piece) pieces.push(piece); return pieces.filter((p) => /[\p{L}\p{N}]/u.test(p));
}
export function wavBytes(samples, rate) {                       // Int16Array -> WAV file
  const b = new ArrayBuffer(44 + samples.length * 2), v = new DataView(b), tag = (o, s) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  tag(0, "RIFF"); v.setUint32(4, 36 + samples.length * 2, true); tag(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  tag(36, "data"); v.setUint32(40, samples.length * 2, true); new Int16Array(b, 44).set(samples); return b;
}
