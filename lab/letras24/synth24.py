"""synth24.py ACOUSTIC.pt VOCODER.pt OUT [--hn DIR] [--set data2.jsonl]: reads the 100 MiniMax sentences (4-bit acoustic weights) with the hn vocoder; writes wavs + manifest for score.py.
--hn is the folder of hn.py (../vocoder-hn for the 16 kHz one). The sentences come from data2.jsonl of the letters experiment."""
import argparse, importlib.util, json, os, wave, numpy as np, torch
from pathlib import Path
from leve import build, q4
from model import phase_features, expand
H = Path(__file__).resolve().parent; ap = argparse.ArgumentParser(); ap.add_argument("ac"); ap.add_argument("voc"); ap.add_argument("out"); ap.add_argument("--hn", default=str(H)); ap.add_argument("--data", required=True); ap.add_argument("--texts", required=True); ap.add_argument("--vbits", type=int, default=0, help="round the vocoder weights to this many bits per row"); a = ap.parse_args()
sp = importlib.util.spec_from_file_location("hn_mod", Path(a.hn) / "hn.py"); hn = importlib.util.module_from_spec(sp); sp.loader.exec_module(hn); torch.set_num_threads(4); torch.manual_seed(0)
ck = torch.load(a.ac, map_location="cpu", weights_only=True); net = build(ck["config"]); net.load_state_dict(ck["model"]); net.eval(); LID = {c: i for i, c in enumerate(ck["letters"])}
for p in net.parameters():
    if p.dim() > 1: p.data = q4(p)
cv = torch.load(a.voc, map_location="cpu"); voc = hn.HN(**cv["cfg"]); voc.net.load_state_dict(cv["ema"]); voc.eval()
if a.vbits:
    for p in voc.net.parameters():
        if p.dim() > 1 and p.numel() > p.shape[0]: k = 2 ** (a.vbits - 1) - 1; t = p.data.flatten(1).abs().amax(1).clamp(min=1e-9).view(-1, 1, 1) / k; p.data = (p.data / t).round().clamp(-k, k) * t
texts = {r["id"]: r["text"] for r in json.load(open(a.texts))}; rows = [json.loads(l) for l in open(a.data) if '"set":"minimax"' in l]; assert len(rows) == len(texts)
def pieces(items):
    cur = []
    for it in items:
        if not cur and it[0] == " ": continue
        cur.append(it)
        if it[0] in ".?!…": yield cur; cur = []
    if any(w[0].isalpha() for w, _ in cur): yield (cur[:-1] if cur[-1][0] in ",;:—" else cur) + [(".", ".")]
@torch.no_grad()
def feats(items, voice):
    t, ph = [1], [False]
    for w, _ in items: t += [LID[c] for c in w]; ph += [w[0].isalpha()] * len(w)
    t.append(2); ph.append(False); n = len(t); x = torch.tensor([t]); enc, ld = net.encode(x, x * 0, torch.tensor([voice]), torch.tensor([n])); d = torch.expm1(ld[0].clamp(0, 5.3)).round().long(); ph = torch.tensor(ph)
    d = torch.where(ph, d.clamp(0, 26), d.clamp(max=200)); d[int(ph.int().argmax())].clamp_(max=17); d = d[None]; e, m = expand(enc, d); pz, _ = phase_features(d); return net.decode(e, pz, m) * net.f_std + net.f_mean
man, tot, out = [], 0, Path(a.out).resolve()
with torch.no_grad():
    for vi, v in enumerate(("F_s4", "M_sm4")):
        (out / "wav" / v).mkdir(parents=True, exist_ok=True)
        for k, r in zip(texts, rows):
            y = np.concatenate([voc(feats(p, vi))[0][0].numpy() for p in pieces(r["s"]) if any(w[0].isalpha() for w, _ in p)]); y = y * min(1, .99 / max(1e-6, np.abs(y).max())); f = out / "wav" / v / f"{k}.wav"; tot += len(y)
            with wave.open(str(f), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(hn.RATE); w.writeframes((y * 32767).round().astype("<i2").tobytes())
            man.append(dict(voice=v, id=k, text=texts[k], wav=str(f)))
json.dump(man, open(out / "manifest.json", "w"), ensure_ascii=False); print(out.name, "acustico", sum(p.numel() for p in net.parameters()), "vocoder", hn.count(voc.net), f"{tot / hn.RATE:.0f} s de audio a {hn.RATE} Hz")
