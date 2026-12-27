"""teto.py: the ceiling of the synthesis. For 12 test sentences the envelopes are fitted straight to the recording (no network), then UTMOS. Variants of the fixed part."""
import json, math, sys, numpy as np, torch, torch.nn.functional as F, hn; from nota_utmos import nota
dev = "cuda"; z = np.load("voz24_test.npz"); info = json.load(open("voz_test.json", encoding="utf-8")); f0a = np.fromfile("test/f0.f32", "<f4"); pcm = np.memmap("test/pcm24.s16", "<i2", "r"); A = np.concatenate([np.fromfile("test/real.f16", "<f2").reshape(-1, 20), np.fromfile("test/hi.f16", "<f2").reshape(-1, 4)], 1)
sel = [i for i in range(len(info)) if 250 < z["nf"][i] < 420]; sel = [i for i in sel if info[i][1] == 0][::9][:6] + [i for i in sel if info[i][1] == 1][::9][:6]; nf = [int(z["nf"][i]) for i in sel]; T = max(nf); B = len(sel); st = [int(z["start"][i]) for i in sel]
y = torch.zeros(B, T * 240, device=dev); f0 = torch.full((B, T), 120., device=dev); fe = torch.zeros(B, T, 24, device=dev)
for b, (s, n) in enumerate(zip(st, nf)): y[b, :n * 240] = torch.from_numpy(pcm[s * 240:(s + n) * 240].astype(np.float32) / 32768); f0[b, :n] = torch.from_numpy(f0a[s:s + n].copy()); fe[b, :n] = torch.from_numpy(A[s:s + n].astype(np.float32))
RES = [(2048, 360, 1800), (1536, 240, 1200), (768, 120, 600), (384, 60, 300), (192, 30, 150)]; W = {w: torch.hann_window(w, device=dev) for _, _, w in RES}
def spec(x, r): n, h, w = r; return torch.stft(x, n, h, w, W[w], center=False, return_complex=True).abs() / W[w].sum() * 2
def dist(A, B, ref): return sum((x - y).abs().mean() / (q.mean() + 1e-4) + ((torch.log(x + 1e-4) - torch.log(y + 1e-4)).pow(2).mean(1) + 1e-6).sqrt().mean() for x, y, q in zip(A, B, ref)) / len(RES)
def diz(n, o): q = nota([(o[b, :nf[b] * 240].cpu().numpy(), 24000) for b in range(B)]); print(f"{n:52s} UTMOS F {q[:6].mean():.3f} M {q[6:].mean():.3f}", flush=True)
diz("gravacao", y)
def ajusta(nome, harm=32, noise=32, htop=8000, fase=0, livre_f0=False, passos=700):
    hn.HTOP = htop; torch.manual_seed(0); s = hn.Synth(harm, noise, 128).to(dev); h = torch.full((B, T, harm), -5., device=dev, requires_grad=True); n = torch.full((B, T, noise), -6., device=dev, requires_grad=True); g = torch.zeros(B, T, 4, device=dev, requires_grad=True); m = torch.zeros(B, T, 1, device=dev, requires_grad=True); off = torch.zeros(128, device=dev, requires_grad=True); lf = torch.zeros(B, T, device=dev, requires_grad=livre_f0)
    P = [dict(params=[h, n, g, m], lr=.06), dict(params=[off], lr=.01)] + ([dict(params=[lf], lr=.002)] if livre_f0 else []); op = torch.optim.Adam(P); S = [spec(y, r) for r in RES]
    for k in range(passos):
        for q, l in zip(op.param_groups, (.06, .01, .002)): q["lr"] = l * (.5 * (1 + math.cos(math.pi * k / passos)) + .02)
        o = s((h.clamp(-14, 4), n.clamp(-14, 4), g.clamp(-3, 3), torch.sigmoid(m)), f0 * torch.exp(lf.clamp(-.1, .1)), off, 2); X = [[spec(x, r) for r in RES] for x in o]; L = dist(X[0], S, S) + dist(X[1], S, S) - dist(X[0], X[1], S); op.zero_grad(); L.backward(); op.step()
    with torch.no_grad(): diz(f"{nome} (perda {L.item():.3f})", o[0].detach())
if len(sys.argv) < 2 or sys.argv[1] == "a": ajusta("como hoje: 32+32 bandas, harmonicos ate 8 kHz"); ajusta("48+40 bandas", 48, 40); ajusta("harmonicos ate 12 kHz", 48, 40, 12000)
else: ajusta("80+64 bandas, 12 kHz", 80, 64, 12000); ajusta("80+64, 12 kHz, tom ajustado", 80, 64, 12000, livre_f0=True); ajusta("32+32, 8 kHz, tom ajustado", livre_f0=True)
with torch.no_grad():
    hn.HTOP = 8000
    for n in ("v2_h40", "v2_hn"): c = torch.load(n + "/last.pt", map_location="cpu"); v = hn.HN(**{k: q for k, q in c["cfg"].items() if k != "tipo"}); v.net.load_state_dict(c["ema"]); v.eval().to(dev); diz("rede " + n + ", tom da feature", v(fe)[0]); diz("rede " + n + ", tom refinado", v(fe, f0)[0])
