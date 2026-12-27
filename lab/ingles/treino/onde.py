"""onde.py: where naturalness is lost. 60 test sentences, UTMOS, with parts of the chain replaced by the real recording"""
import json, numpy as np, torch, os; from nota_utmos import nota; from leve import build, q4; from model import phase_features, expand; from ist import novo
dev = "cuda"; torch.set_grad_enabled(False); z = np.load("voz24_test.npz"); info = json.load(open("voz_test.json", encoding="utf-8")); on = np.concatenate([[0], np.cumsum(z["l_n"])]); FE = np.concatenate([np.fromfile("test/real.f16", "<f2").reshape(-1, 20), np.fromfile("test/hi.f16", "<f2").reshape(-1, 4)], 1)      # z["start"] points here (z["feats"] is trimmed: cumsum of nf)
pcm = np.memmap("test/pcm24.s16", "<i2", "r"); sel, seen = [], set()
for i, (c, v, t) in enumerate(info):
    if t not in seen and v == len(seen) % 2: seen.add(t); sel.append(i)
    if len(sel) == 60: break
def leitor(p):
    ck = torch.load(p, map_location="cpu", weights_only=True); n = build(ck["config"]); n.load_state_dict(ck["model"]); n.eval().to(dev)
    for q in n.parameters():
        if q.dim() > 1: q.data = q4(q)
    return n
def voc(p): c = torch.load(p, map_location="cpu"); v = novo(c["cfg"]); v.net.load_state_dict(c["ema"]); return v.eval().to(dev)
def feats(net):                                         # with the real durations: frame by frame comparable with the recording
    o = []
    for i in sel: t = torch.from_numpy(z["l_tok"][on[i]:on[i + 1]].astype(np.int64)).to(dev)[None]; u = torch.from_numpy(z["l_dur"][on[i]:on[i + 1]].astype(np.int64)).to(dev)[None]; enc, _ = net.encode(t, t * 0, torch.tensor([info[i][1]], device=dev), torch.tensor([t.shape[1]], device=dev)); e, m = expand(enc, u); pz, _ = phase_features(u); o.append(net.decode(e, pz, m) * net.f_std + net.f_mean)
    return o
real = [torch.from_numpy(FE[z["start"][i]:z["start"][i] + z["nf"][i]].astype(np.float32)).to(dev)[None] for i in sel]
def ver(n, Y): q = nota([(y * min(1, .99 / np.abs(y).max()), 24000) for y in Y]); print(f"{n:46s} UTMOS F {q[::2].mean():.3f} M {q[1::2].mean():.3f}", flush=True)
def som(v, F): torch.manual_seed(0); return [v(f)[0][0].cpu().numpy() for f in F]
ver("gravacao", [pcm[z["start"][i] * 240:(z["start"][i] + z["nf"][i]) * 240].astype(np.float32) / 32768 for i in sel])
for n in ("v2_h40", "v2_h80", "v2_hn"): ver("features reais + vocoder " + n, som(voc(n + "/last.pt"), real))
G = feats(leitor("j40L/leitor.pt")); V = voc("j40L/last.pt"); H = voc("v2_hn/last.pt"); L = [min(a.shape[1], b.shape[1]) for a, b in zip(G, real)]; G = [g[:, :l] for g, l in zip(G, L)]; R = [r[:, :l] for r, l in zip(real, L)]
def mix(a, b, c): return [torch.cat([y[..., k:k + 1] if k in c else x[..., k:k + 1] for k in range(24)], -1) for x, y in zip(a, b)]
B = [k for k in range(24) if k not in (18, 19)]
ver("leitor j40L, duracao real + voc j40L", som(V, G)); ver("  + tom real", som(V, mix(G, R, [18, 19]))); ver("  + timbre real, tom do leitor", som(V, mix(G, R, B)))
E = feats(leitor("voz_e96.pt")); E = [g[:, :l] for g, l in zip(E, L)]; ver("leitor e96 + voc v2_hn", som(H, E)); ver("leitor e96 + voc v2_h40", som(voc("v2_h40/last.pt"), E))
for n, a in (("j40L", G), ("e96", E)): d = torch.cat([x - y for x, y in zip(a, R)], 1)[0]; s = torch.cat(R, 1)[0].std(0); q = torch.cat(a, 1)[0].std(0) / s; print(n, "erro/desvio por feature", (d.pow(2).mean(0).sqrt() / s).cpu().double().numpy().round(2).tolist(), "variacao relativa", q.cpu().double().numpy().round(2).tolist())
