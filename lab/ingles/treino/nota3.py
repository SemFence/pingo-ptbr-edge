"""nota2.py READER.pt NAME=VOCODER.pt ...: the first 60 test sentences (from phonemes), UTMOS; writes aval/NAME"""
import json, os, sys, wave, numpy as np, torch; from nota_utmos import nota; from leve import build, q4; from model import phase_features, expand; from ist import novo
dev = "cuda"; torch.set_grad_enabled(False); 
def leitor(p):
    ck = torch.load(p, map_location="cpu", weights_only=True); net = build(ck["config"]); net.load_state_dict(ck["model"]); net.eval().to(dev)
    for q in net.parameters():
        if q.dim() > 1: q.data = q4(q)
    return net
z = np.load("voz24_test.npz"); info = json.load(open("voz_test.json", encoding="utf-8")); sym = json.load(open("simbolos.json", encoding="utf-8"))["simbolos"]; on = np.concatenate([[0], np.cumsum(z["l_n"])]); fon = torch.tensor([i > 0 and x[0].isalpha() for i, x in enumerate(sym)], device=dev); sel, seen = [], set()
for i, (cid, v, t) in enumerate(info):
    if t not in seen and v == len(seen) % 2: seen.add(t); sel.append(i)
    if len(sel) == int(os.environ.get("N", 60)): break
def feats(net):
    Fs = []
    for i in sel:
        t = torch.from_numpy(z["l_tok"][on[i]:on[i + 1]].astype(np.int64)).to(dev)[None]; enc, ld = net.encode(t, t * 0, torch.tensor([info[i][1]], device=dev), torch.tensor([t.shape[1]], device=dev)); d = torch.expm1(ld[0].clamp(0, 5.3)).round().long(); d = torch.where(fon[t[0]], d.clamp(1, 40), d.clamp(max=60))[None]; e, m = expand(enc, d); pz, _ = phase_features(d); Fs.append(net.decode(e, pz, m) * net.f_std + net.f_mean)
    return Fs
FB = feats(leitor(sys.argv[1]))
for a in sys.argv[2:]:
    n, p = a.split("="); p, *lt = p.split("@"); Fs = feats(leitor(lt[0])) if lt else FB; c = torch.load(p, map_location="cpu"); v = novo(c["cfg"]); v.net.load_state_dict(c["ema"]); v.eval().to(dev); [setattr(q, "data", q4(q)) for q in v.net.parameters() if q.dim() > 1 and "q4" in n]; torch.manual_seed(0); Y = [v(f)[0][0].cpu().numpy() for f in Fs]; Y = [y * min(1, .99 / np.abs(y).max()) for y in Y]; os.makedirs("aval/" + n, exist_ok=True)
    for k, y in enumerate(Y):
        with wave.open(f"aval/{n}/{k:02d}.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes((y * 32767).astype("<i2").tobytes())
    q = nota([(y, 24000) for y in Y]); print(n, f"passo {c.get('step')} UTMOS F {q[::2].mean():.3f} M {q[1::2].mean():.3f} | media {q.mean():.3f}", flush=True)
