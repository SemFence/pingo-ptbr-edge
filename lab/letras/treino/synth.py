"""synth.py CKPT OUT [q4]: reads the 100 MiniMax sentences with a letter or phone checkpoint and writes wavs + manifest for score.py"""
import json, sys, subprocess, re, wave, numpy as np, torch
from pathlib import Path
from leve import build, q4
from model import frame_index, phase_features, expand
ck = torch.load(sys.argv[1], map_location="cpu", weights_only=True); out = Path(sys.argv[2]).resolve(); net = build(ck["config"]); net.load_state_dict(ck["model"]); net.eval(); lt = ck.get("letters")
if "q4" in sys.argv:
    for p in net.parameters():
        if p.dim() > 1: p.data = q4(p)
PH = re.findall(r'"([^"]+)"', (Path.home() / "Projects/fun/pingo-ptbr/release/edge/web/public/assets/dizione/symbols.js").read_text().split("export const PHONES = [")[1].split("];")[0]); SY = {c: i for i, c in enumerate(["<pad>", "<bos>", "<eos>", "<sp>", "<unk>", ",", ".", "?", "!", ";", ":", '"', "'", "(", ")", "—", "…"] + PH)}
if lt: LID = {c: i for i, c in enumerate(lt)}
texts = {r["id"]: r["text"] for r in json.load(open("RASCUNHO/wer/edge/manifest.json"))}; rows = [json.loads(l) for l in open("data2.jsonl") if '"set":"minimax"' in l]; assert len(rows) == len(texts)
def pieces(items):
    cur = []
    for it in items:
        if not cur and it[0] == " ": continue
        cur.append(it)
        if it[0] in ".?!…": yield cur; cur = []
    if any(w[0].isalpha() for w, _ in cur): yield (cur[:-1] if cur[-1][0] in ",;:—" else cur) + [(".", ".")]
def ids(items):
    t, s, ph = [1], [0], [False]
    for w, p in items:
        if lt: t += [LID[c] for c in w]; s += [0] * len(w); ph += [w[0].isalpha()] * len(w)
        else:
            for q in p.split(): t.append(SY[q.replace("ˈ", "")]); s.append(int(q[0] == "ˈ")); ph.append(w[0].isalpha())
    return t + [2], s + [0], ph + [False]
@torch.no_grad()
def feats(items, voice):
    t, s, ph = ids(items); n = len(t); enc, ld = net.encode(torch.tensor([t]), torch.tensor([s]), torch.tensor([voice]), torch.tensor([n])); d = torch.expm1(ld[0].clamp(0, 5.3)).round().long(); ph = torch.tensor(ph)
    d = torch.where(ph, d.clamp(0 if lt else 1, 20 if not lt else 26), d.clamp(max=200)); d[int(ph.int().argmax())].clamp_(max=17); d = d[None]; e, m = expand(enc, d); pz, _ = phase_features(d); return (net.decode(e, pz, m)[0] * net.f_std + net.f_mean).numpy().astype(np.float32)
man, files = [], []
for vi, v in enumerate(("F_s4", "M_sm4")):
    (out / "wav" / v).mkdir(parents=True, exist_ok=True)
    for i, (k, r) in enumerate(zip(texts, rows)):
        ps = [p for p in pieces(r["s"]) if any(w[0].isalpha() for w, _ in p)]; fs = []
        for j, p in enumerate(ps): f = out / "wav" / v / f"{k}_{j}.f32"; feats(p, vi).tofile(f); fs.append(f); files.append(str(f))
        man.append(dict(voice=v, id=k, text=texts[k], wav=str(out / "wav" / v / f"{k}.wav"), fs=fs))
subprocess.run(["./voc"], input="\n".join(files) + "\n", text=True, check=True); tot = 0
for m in man:
    a = np.concatenate([np.fromfile(str(f) + ".s16", np.int16) for f in m["fs"]]); tot += len(a); [(f.unlink(), Path(str(f) + ".s16").unlink()) for f in m.pop("fs")]
    with wave.open(m["wav"], "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(a.tobytes())
json.dump(man, open(out / "manifest.json", "w"), ensure_ascii=False); print(out.name, "parametros", sum(p.numel() for p in net.parameters()), "passo", ck["step"], "val", round(ck["val"], 4), f"{tot / 16000:.0f} s de audio")
