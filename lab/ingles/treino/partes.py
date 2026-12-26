"""partes.py: which part of the synthesis costs naturalness. The recording is split into harmonics (free complex amplitudes per frame) + residue; each part is then swapped by what the synthesizer can do"""
src = open("teto.py").read().split("diz(\"gravacao\"")[0]; exec(src)
K = 110; s = hn.Synth(48, 40, K).to(dev); cyc = s.phase_track(f0); k = torch.arange(1, K + 1, device=dev).float(); ramp = (torch.arange(240, device=dev) + .5) / 240
diz("gravacao", y)
def soma(re, im, c):                                    # harmonics with complex amplitudes at the frame centres
    e = lambda q: torch.cat([q[:, :1], q, q[:, -1:]], 1); re, im = e(re), e(im); pc = F.pad(c, (120, 120)).reshape(B * (T + 1), 240, 1); a = 2 * math.pi * ((pc * k) % 1.); C, S = torch.cos(a), torch.sin(a)
    seg = lambda i, r: (torch.bmm(C, re[:, i:i + T + 1].reshape(-1, K, 1)) - torch.bmm(S, im[:, i:i + T + 1].reshape(-1, K, 1)))[..., 0] * r
    return (seg(0, 1 - ramp) + seg(1, ramp)).reshape(B, -1)[:, 120:-120]
hz = f0[..., None] * k; ok = (hz < 11800).float()
lf = torch.zeros(B, T, device=dev, requires_grad=True); re = torch.zeros(B, T, K, device=dev, requires_grad=True); im = torch.zeros(B, T, K, device=dev, requires_grad=True); op = torch.optim.Adam([dict(params=[re, im], lr=.004), dict(params=[lf], lr=.0005)])
for i in range(900):
    c = s.phase_track(f0 * torch.exp(lf.clamp(-.05, .05))); x = soma(re * ok, im * ok, c); d = x - y; suave = ((re[:, 1:] - re[:, :-1]).pow(2) + (im[:, 1:] - im[:, :-1]).pow(2)).mean()
    L = d.pow(2).mean() / y.pow(2).mean() + sum((torch.stft(d, n, h, w, W[w], center=False, return_complex=True).abs() / W[w].sum() * 2).pow(2).mean() / S0 for (n, h, w), S0 in zip(RES[1:3], [spec(y, r).pow(2).mean() for r in RES[1:3]])) + 20 * suave
    op.zero_grad(); L.backward(); op.param_groups[0]["lr"] = .004 * (.5 * (1 + math.cos(math.pi * i / 900)) + .02); op.step()
with torch.no_grad():
    c = s.phase_track(f0 * torch.exp(lf.clamp(-.05, .05))); re, im = (re * ok).detach(), (im * ok).detach(); H = soma(re, im, c); R = y - H; print("harmonicos explicam %.1f dB" % (10 * math.log10(y.pow(2).sum() / R.pow(2).sum())))
    A_ = torch.sqrt(re ** 2 + im ** 2 + 1e-12); u = torch.randn(B, T, K, device=dev)
    # minimum phase from the measured amplitudes
    pos = torch.linspace(0, 12000, 257, device=dev)[None, None] / f0[..., None]; lo = (pos.floor().long() - 1).clamp(0, K - 2); w = (pos - 1 - lo).clamp(0, 1); la = torch.log(A_ + 1e-5); env = la.gather(-1, lo) * (1 - w) + la.gather(-1, lo + 1) * w; cep = torch.fft.irfft(env, 512, dim=-1); Hm = torch.fft.rfft(cep * s.fold, dim=-1).imag; q = (hz / 12000 * 256).clamp(max=255.99); l2 = q.floor().long(); ph = Hm.gather(-1, l2) * (1 - (q - l2)) + Hm.gather(-1, l2 + 1) * (q - l2)
    real = torch.atan2(im, re); rot = torch.atan2((A_ * torch.sin(real - ph)).sum((1,), keepdim=True), (A_ * torch.cos(real - ph)).sum((1,), keepdim=True))
mn = s.mn
def ruido(alvo, n=40, sub=4, passos=400):               # shaped noise with the spectrum of the residue
    global hn; sy = hn.Synth(48, n, K).to(dev); a = torch.full((B, T, n), -6., device=dev, requires_grad=True); g = torch.zeros(B, T, 4, device=dev, requires_grad=True); m = torch.zeros(B, T, 1, device=dev, requires_grad=True); o = torch.optim.Adam([a, g, m], .06); S = [spec(alvo, r) for r in RES]
    for i in range(passos): xs = [sy.noise(a.clamp(-14, 4), g.clamp(-3, 3), torch.sigmoid(m), c) for _ in range(2)]; X = [[spec(x, r) for r in RES] for x in xs]; L = dist(X[0], S, S) + dist(X[1], S, S) - dist(X[0], X[1], S); o.zero_grad(); L.backward(); o.param_groups[0]["lr"] = .06 * (.5 * (1 + math.cos(math.pi * i / passos)) + .02); o.step()
    return xs[0].detach()
N = ruido(R)
with torch.no_grad():
    P = soma(A_ * torch.cos(ph + rot), A_ * torch.sin(ph + rot), c); Z = soma(A_ * torch.cos(ph), A_ * torch.sin(ph), c)
    diz("so harmonicos medidos", H); diz("harmonicos medidos + ruido moldado", H + N); diz("fase minima + desvio fixo + residuo real", P + R); diz("fase minima + desvio fixo + ruido moldado", P + N); diz("fase minima pura + ruido moldado", Z + N)
    fr = lambda corte: (hz < corte).float()
    for corte in (1000, 2000, 4000): p2 = torch.where(hz < corte, real, ph + rot); diz(f"fase medida ate {corte} Hz, minima acima + ruido", soma(A_ * torch.cos(p2), A_ * torch.sin(p2), c) + N)
    # measured amplitude smoothed in bands (what a network has to say): 32 or 48 points in mel
    for b in (32, 48, 80):
        M = hn.band_matrix(b, 257, 12000).to(dev); G = torch.linalg.lstsq(M, env.reshape(-1, 257).T).solution.T.reshape(B, T, b) @ M.T; a2 = torch.exp(G.gather(-1, l2) * (1 - (q - l2)) + G.gather(-1, l2 + 1) * (q - l2)) * ok; diz(f"envelope em {b} pontos, fase medida + ruido", soma(a2 * torch.cos(real), a2 * torch.sin(real), c) + N)
