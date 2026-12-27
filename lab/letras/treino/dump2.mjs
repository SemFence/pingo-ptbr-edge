// Same token order as dizione's phonemize(): items are [letters, phones] for words, [" ", "<sp>"] for spaces and [c, c] for punctuation.
import { readFileSync, createWriteStream } from "node:fs"; import { homedir } from "node:os";
const H = homedir() + "/Projects/fun/", D = H + "pingo-ptbr/release/edge/web/public/assets/dizione/"; const { Dizione } = await import(D + "engine.js"); const { normalize } = await import(D + "normalize.js");
const src = readFileSync(D + "engine.js", "utf8"), names = Function("return " + src.match(/const LETTER_NAMES = (\{[\s\S]*?\});/)[1])(), z = new Dizione(readFileSync(D + "data/lexicon.tsv", "utf8"), JSON.parse(readFileSync(D + "data/open_table.json", "utf8"))), out = createWriteStream(process.argv[2]);
const map = [["“", '"'], ["”", '"'], ["‘", "'"], ["’", "'"], ["–", "—"], ["-", "—"], ["[", "("], ["]", ")"], ["«", '"'], ["»", '"']], W = "a-záàâãéêíóôõúüç", TOKEN = new RegExp(`[${W}]+(?:-[${W}]+)*|[,.;:?!…—"'()]|\\s+|\\S`, "giu"), IS = new RegExp(`^[${W}]`, "iu"), P = new Set([...',.?!;:"\'()—…']);
const flat = (a) => a.map(([p, s]) => (s ? "ˈ" : "") + p).join(" "), spelled = (w) => [...w.toLowerCase()].map((c) => names[c] ?? c), same = (a, b) => a.replace(/ˈ/g, "") === b.replace(/ˈ/g, "");
function letters(tok) {                                  // what the board's text cleaner would write: acronyms become letter names
  const p = flat(z.pronounce(tok, true)), plural = /^[A-Z]{2,5}s$/.test(tok), core = plural ? tok.slice(0, -1) : tok;
  if (/^[A-Z]{2,5}$/.test(core) || !/[aeiouáàâãéêíóôõúy]/i.test(tok)) { const n = spelled(core); if (same(n.map((x) => flat(z.pronounce(x, true))).join(" ") + (plural ? " s" : ""), p)) return [n.join("-") + (plural ? "s" : ""), p]; }
  return [tok.toLowerCase(), p];
}
const emit = (meta, text) => {
  let t = normalize(text).replace(new RegExp(`(?<=[${W}])-(?=[${W}])`, "giu"), "\u0001"), space = false; for (const [a, b] of map) t = t.replaceAll(a, b); const s = [];
  for (const [m] of t.matchAll(TOKEN)) { if (m === "\u0001") { s.push(["-", "—"]); continue; } if (/^\s+$/u.test(m)) { space = s.length > 0; continue; } if (IS.test(m)) { if (space && !P.has(s.at(-1)[0])) s.push([" ", "<sp>"]); space = false; s.push(letters(m.normalize("NFC"))); } else if (P.has(m)) { if (s.length && s.at(-1)[0] === m) continue; s.push([m, m]); if ("(\"'".includes(m)) space = false; } }
  const ph = z.phonemize(text), pun = (i) => i >= 5 && i <= 16, keep = ph.ids.map((_, i) => i).filter((i) => !(i && pun(ph.ids[i - 1]) && (ph.ids[i] === 3 || ph.ids[i] === ph.ids[i - 1]))); out.write(JSON.stringify({ ...meta, s, ids: meta.voz ? keep.map((i) => ph.ids[i]) : undefined, stress: meta.voz ? keep.map((i) => ph.stress[i]) : undefined }) + "\n");
};
const lines = (f) => readFileSync(H + f, "utf8").split("\n").filter(Boolean), F = "ptbr-voz-dataset/frases/", seen = new Set();
for (const x of new Map(JSON.parse(readFileSync("RASCUNHO/wer/edge/manifest.json", "utf8")).map((x) => [x.id, x.text])).values()) { seen.add(x); emit({ set: "minimax" }, x); }
for (const sp of ["train", "validation", "test"]) for (const l of lines(`pivo-ptbr/data/prep/${sp}.jsonl`)) { const j = JSON.parse(l); if (seen.has(j.text)) continue; seen.add(j.text); emit({ set: "fala_" + sp, voz: j.text_id }, j.text); }
const texto = [...lines(F + "corpus.jsonl"), ...lines(F + "fontes/llm_sentences.jsonl"), ...lines(F + "fontes/template_sentences.jsonl")].map((l) => { const j = JSON.parse(l); return j.text ?? j.sentence; }).concat(lines(F + "fontes/cv_pt_sentences.txt"));
for (const t of texto) if (t && !seen.has(t)) { seen.add(t); emit({ set: "texto" }, t); }
for (const w of z.lexicon.keys()) if (/^[a-záàâãéêíóôõúüç]+$/.test(w) && w.length > 1) out.write(JSON.stringify({ set: "lexico", s: [[w, flat(z.pronounce(w, true))]] }) + "\n");
out.end();
