"""pred24.f16: the 24 features as the letter model (4-bit weights) predicts them, with the real durations; frames outside the letters stay real.
  python pred24.py CKPT"""
import json, sys, numpy as np, torch; from leve import build, q4; from model import phase_features, expand
ck = torch.load(sys.argv[1], map_location="cpu", weights_only=True); dev = "cuda"; torch.cuda.set_per_process_memory_fraction(0.25); net = build(ck["config"]); net.load_state_dict(ck["model"]); net.eval().to(dev)
for p in net.parameters():
    if p.dim() > 1: p.data = q4(p)
with torch.no_grad():
    for s, d in (("validation", "val"), ("train", "train")):
        z = np.load(f"voz24_{s}.npz"); n, nf, st, vo = z["l_n"].astype(int), z["nf"].astype(int), z["start"], z["voice"].astype(int); on = np.concatenate([[0], np.cumsum(n)[:-1]]); tok, dur = z["l_tok"], z["l_dur"]
        full = np.concatenate([np.fromfile(f"{d}/real.f16", "<f2").reshape(-1, 20), np.fromfile(f"{d}/hi.f16", "<f2").reshape(-1, 4)], 1); real = full.copy(); used = 0
        for ids in np.array_split(np.argsort(nf), max(1, len(nf) // 48)):
            L, B = n[ids].max(), len(ids); t = torch.zeros(B, L, dtype=torch.long); u = torch.zeros(B, L, dtype=torch.long)
            for r, i in enumerate(ids): t[r, :n[i]] = torch.from_numpy(tok[on[i]:on[i] + n[i]].astype(np.int64)); u[r, :n[i]] = torch.from_numpy(dur[on[i]:on[i] + n[i]].astype(np.int64))
            t, u = t.to(dev), u.to(dev); enc, _ = net.encode(t, t * 0, torch.from_numpy(vo[ids]).to(dev), torch.from_numpy(n[ids]).to(dev)); e, m = expand(enc, u); pz, _ = phase_features(u); y = (net.decode(e, pz, m) * net.f_std + net.f_mean).float().cpu().numpy()
            for r, i in enumerate(ids): k = min(nf[i], int(u[r].sum())); full[st[i]:st[i] + k] = y[r, :k]; used += k
        full.astype("<f2").tofile(f"{d}/{sys.argv[2] if len(sys.argv) > 2 else chr(112)+"red24"}.f16"); e = np.abs(full.astype(np.float32) - real.astype(np.float32))[:2000000]; print(s, f"{100 * used / len(full):.1f}% dos quadros previstos | erro medio cepstro {e[:, :18].mean():.3f} agudos {e[:, 20:].mean():.3f} pitch {e[:, 18].mean():.3f}", flush=True)
