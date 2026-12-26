"""treina3.py = treina2.py with the reader trained together: phonemes -> features -> audio, losses on the audio. --leitor READER.pt --junto STAGE2/last.pt (vocoder + discriminators)
(original header) treina2.py --out DIR --cfg '{"tipo":"ist","c":96,...}' --steps N: vocoder, first --so_rec steps with the spectral distance only, then + waveform (multi-period) and spectrogram discriminators.
Features: 20% real, the rest as the two readers predict them (e48, e96)."""
import argparse, copy, json, math, os, time, torch, torch.nn as nn, torch.nn.functional as F, numpy as np; from torch.nn.utils.parametrizations import weight_norm as wn; from ist import novo; from hn import count, HOP; from data import Pack; from leve import build, q4_on, q4_off; from model import expand, phase_features
ap = argparse.ArgumentParser(); A = ap.add_argument; A("--out"); A("--cfg"); A("--steps", type=int); A("--so_rec", type=int, default=0); A("--batch", type=int, default=16); A("--frames", type=int, default=48); A("--lr", type=float, default=1e-3); A("--leitor"); A("--q4voc", type=int, default=0, help="1: vocoder weights in 4 bits too"); A("--junto"); A("--lr_leitor", type=float, default=3e-4); A("--wf", type=float, default=1.); A("--rec", type=float, default=5.); A("--mem", type=float, default=.45); A("--every", type=int, default=1000); A("--minutes", type=float, default=1e9); a = ap.parse_args()
dev = "cuda"; torch.cuda.set_per_process_memory_fraction(a.mem); torch.backends.cuda.matmul.allow_tf32 = True; torch.backends.cudnn.benchmark = True; os.makedirs(a.out, exist_ok=True); torch.manual_seed(0); last = a.out + "/last.pt"
tr = Pack("train", dev); N = len(tr.real); P = []
z = np.load("voz24_train.npz"); ln, nf, st = (torch.from_numpy(z[k].astype(np.int64)) for k in ("l_n", "nf", "start")); on = torch.cat([torch.zeros(1).long(), ln.cumsum(0)]); tok, du = (torch.from_numpy(z[k].astype(np.int64)) for k in ("l_tok", "l_dur")); vz = torch.from_numpy(z["voice"].astype(np.int64)); ck = torch.load(a.leitor, map_location="cpu", weights_only=True); L = build(ck["config"]); L.load_state_dict(ck["model"]); L.to(dev)
RES = [(2048, 360, 1800), (1536, 240, 1200), (768, 120, 600), (384, 60, 300), (192, 30, 150)]; W = {w: torch.hann_window(w, device=dev) for _, _, w in RES}
def spec(x, r): n, h, w = r; return torch.stft(x, n, h, w, W[w], center=False, return_complex=True).abs() / W[w].sum() * 2
def dist(A, B, ref): return sum((x - y).abs().mean() / (z.mean() + 1e-4) + ((torch.log(x + 1e-4) - torch.log(y + 1e-4)).pow(2).mean(1) + 1e-6).sqrt().mean() for x, y, z in zip(A, B, ref)) / len(RES)
def energy(o, y): S = [[spec(x, r) for r in RES] for x in (*o, y)]; return dist(S[0], S[2], S[2]) + dist(S[1], S[2], S[2]) - dist(S[0], S[1], S[2]), S
class DS(nn.Module):
    def __init__(s, c=32):
        super().__init__(); ks = [(1, c, (5, 7), (2, 1)), (c, c, (5, 3), (2, 1)), (c, c, (5, 3), (2, 2)), (c, c, (3, 3), (2, 1)), (c, c, (3, 3), (2, 2))]; s.l = nn.ModuleList(wn(nn.Conv2d(i, o, k, q, (k[0] // 2, k[1] // 2))) for i, o, k, q in ks); s.o = wn(nn.Conv2d(c, 1, 3, 1, 1))
    def forward(s, x):
        x = (torch.log(x + 1e-4) + 6)[:, None] / 3; f = []
        for l in s.l: x = F.leaky_relu(l(x), .1); f.append(x)
        return s.o(x), f
class DP(nn.Module):
    def __init__(s, p):
        super().__init__(); s.p = p; c = [1, 16, 64, 128, 256, 256]; s.l = nn.ModuleList(wn(nn.Conv2d(i, o, (5, 1), (3 if k < 4 else 1, 1), (2, 0))) for k, (i, o) in enumerate(zip(c, c[1:]))); s.o = wn(nn.Conv2d(256, 1, (3, 1), 1, (1, 0)))
    def forward(s, x):
        x = F.pad(x, (0, -x.shape[1] % s.p)); x = x.reshape(len(x), 1, -1, s.p) * 4; f = []
        for l in s.l: x = F.leaky_relu(l(x), .1); f.append(x)
        return s.o(x), f
m = novo(json.load(open(a.cfg))).to(dev); sm = tr.real[::50].float(); m.net.mean.copy_(sm.mean(0)[:, None]); m.net.std.copy_(sm.std(0)[:, None]); R = [0, 2, 3]; ds = nn.ModuleList([DS() for _ in R] + [DP(p) for p in (2, 3, 5, 7, 11)]).to(dev); D = lambda x, S: [ds[i](S[r]) for i, r in enumerate(R)] + [d(x) for d in ds[3:]]
J = torch.load(a.junto, map_location=dev); m.net.load_state_dict(J["ema"]); ds.load_state_dict(J["ds"])
og = torch.optim.AdamW([dict(params=m.net.parameters(), r=1.), dict(params=[p for p in L.parameters()], r=a.lr_leitor / a.lr)],  a.lr, betas=(.8, .99), weight_decay=1e-3); od = torch.optim.AdamW(ds.parameters(), 3e-4, betas=(.8, .99)); od.load_state_dict(J["od"]); ema = copy.deepcopy(m.net); emaL = {k: v.clone() for k, v in L.state_dict().items()}; step = 0
if os.path.exists(last): c = torch.load(last, map_location=dev); m.net.load_state_dict(c["net"]); ema.load_state_dict(c["ema"]); og.load_state_dict(c["og"]); od.load_state_dict(c["od"]); ds.load_state_dict(c["ds"]); step = c["step"]; L.load_state_dict(c["L"]); emaL = c["emaL"]
C = 4; cut = lambda x: x[:, C * HOP:-C * HOP]; T = a.frames + 2 * C; ok = ((nf > T) & (nf < 900) & (st + nf <= N)).nonzero()[:, 0]; pw = (nf[ok] - T).float(); print(json.dumps(m.net.cfg), count(m.net), "parametros |", len(P), "previsoes |", round(N / 360000, 1), "h", flush=True); t0 = time.time(); s0 = step; acc = {}
def batch():
    c = ok[torch.multinomial(pw, 4 * a.batch, replacement=True)]; c = c[torch.argsort(nf[c])]; j = int(torch.randint(0, 4, (1,))) * a.batch; c = c[j:j + a.batch]; n = ln[c]; M = int(n.max()); t = torch.zeros(len(c), M, dtype=torch.long); u = t.clone()
    for r, i in enumerate(c.tolist()): t[r, :n[r]] = tok[on[i]:on[i + 1]]; u[r, :n[r]] = du[on[i]:on[i + 1]]
    k = torch.minimum(nf[c], u.sum(1)); s0_ = (torch.rand(len(c)) * (k - T)).long().clamp(min=0); i = (st[c] + s0_)[:, None] + torch.arange(T); i = i.to(dev); t, u, n = t.to(dev), u.to(dev), n.to(dev)
    enc, ld = L.encode(t, t * 0, vz[c].to(dev), n); e, fm = expand(enc, u); pz, _ = phase_features(u); z_ = L.decode(e, pz, fm); g = z_.gather(1, (s0_.to(dev)[:, None] + torch.arange(T, device=dev))[..., None].expand(-1, -1, 24)); keep = (torch.arange(M, device=dev)[None] < n[:, None]).float()
    alvo = (tr.real[i].float() - L.f_mean) / L.f_std; w = torch.full((24,), .3, device=dev); w[18:20] = 2.; lf = (F.smooth_l1_loss(g, alvo, reduction="none") * w).mean(); lt = (((ld - torch.log1p(u.float())) ** 2) * keep).sum() / keep.sum()
    return g * L.f_std + L.f_mean, tr.f0[i], tr.pcm[(i[:, :, None] * HOP + torch.arange(HOP, device=dev)).reshape(len(c), -1)].float() / 32768, lf, lt
while step < a.steps and time.time() - t0 < 60 * a.minutes:
    for g, l in ((og, a.lr), (od, 3e-4)):
        for q in g.param_groups: q["lr"] = l * q.get("r", 1.) * min(1, (step + 1) / 200) * (.5 * (1 + math.cos(math.pi * step / a.steps)) * .95 + .05)
    q4 = q4_on(L) + (q4_on(m.net) if a.q4voc else []); f, f0, y, lf, lt = batch(); o = [cut(x) for x in m(f, f0, 2)]; y = cut(y); rec, S = energy(o, y); loss = a.rec * rec + a.wf * lf + .1 * lt; rc = dict(rec=rec, feat=lf, dur=lt)
    if step >= a.so_rec:
        dr, df = D(y, S[2]), D(o[0].detach(), [s.detach() for s in S[0]]); dl = sum(F.relu(1 - r[0]).mean() + F.relu(1 + q[0]).mean() for r, q in zip(dr, df)) / len(ds); od.zero_grad(); dl.backward(); torch.nn.utils.clip_grad_norm_(ds.parameters(), 10); od.step(); ds.requires_grad_(False)
        with torch.no_grad(): dr = D(y, S[2])
        df = D(o[0], S[0]); adv = -sum(q[0].mean() for q in df) / len(ds); fm = sum((p - q).abs().mean() / (q.abs().mean() + 1e-4) for r, z in zip(df, dr) for p, q in zip(r[1], z[1])) / (5 * len(ds)); loss = loss + adv + 2 * fm; rc.update(d=dl, adv=adv, fm=fm); ds.requires_grad_(True)
    og.zero_grad(); loss.backward(); q4_off(q4); gn = torch.nn.utils.clip_grad_norm_(m.net.parameters(), 20.); torch.nn.utils.clip_grad_norm_(L.parameters(), 5.); 
    if torch.isfinite(gn): og.step()
    step += 1
    with torch.no_grad():
        for p, q in zip(ema.parameters(), m.net.parameters()): p.lerp_(q, 1 / min(1000, step + 1))
        for k, v in L.state_dict().items(): emaL[k].lerp_(v, 1 / min(1000, step + 1))
    for k, v in rc.items(): acc[k] = acc.get(k, 0) + v.detach()
    if step % a.every == 0 or step == a.steps or step - s0 == 50:
        n = (step - s0 - 1) % a.every + 1; print(json.dumps(dict(passo=step, **{k: round(float(v) / n, 3) for k, v in acc.items()}, its=round((step - s0) / (time.time() - t0), 1), min=round((time.time() - t0) / 60, 1))), flush=True); acc = {} if step % a.every == 0 else acc
        torch.save(dict(model=emaL, config=ck["config"], letters=ck["letters"], step=step), a.out + "/leitor.pt"); torch.save(dict(L=L.state_dict(), emaL=emaL, net=m.net.state_dict(), ema=ema.state_dict(), cfg=m.net.cfg, og=og.state_dict(), od=od.state_dict(), ds=ds.state_dict(), step=step), last + ".tmp"); os.replace(last + ".tmp", last)
torch.save(dict(ema=ema.state_dict(), cfg=m.net.cfg, step=step), a.out + "/final.pt"); print("FIM", step, flush=True)
