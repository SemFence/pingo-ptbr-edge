// Text -> pieces the board can speak. Reuses the published page's phonemizer and sentence splitting; only the synthesis goes to the board.
import { PingoEdge } from "pingo/engine";
export class Planner extends PingoEdge {
  constructor(dizione, maxTokens) { super({ pingo_maxtok: () => maxTokens }, dizione); }
  synthesizeTokens(phones) { return { length: 0, ids: phones.ids, stress: phones.stress, mask: phones.ids.map((id) => (this.phoneIds.has(id) ? 1 : 0)) }; }
  *pieces(sentence, voice, speed) { for (const p of super.pieces(sentence, voice, speed)) { p.text ??= sentence; yield p; } }
  plan(text) { return [...this.stream(text)].map(({ audio, text, phonemes }) => ({ ids: audio.ids, stress: audio.stress, mask: audio.mask, text, phonemes })); }
}
