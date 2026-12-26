"""Clipes na memória do dispositivo + f0 refinado pelo áudio (só para treinar: evita harmônicos desalinhados do alvo)."""
import json, os, math, numpy as np, torch
from hn import f0_of, HOP


class Pack:
    def __init__(self, d, dev):
        self.meta = json.load(open(f"{d}/meta.json")); n = np.array([m[2] for m in self.meta]); self.len = torch.tensor(n); self.off = torch.tensor(np.concatenate([[0], np.cumsum(n)[:-1]])); self.dev = dev
        rd = lambda f, t, s: torch.from_numpy(np.fromfile(f"{d}/{f}", t).reshape(s)).to(dev)
        self.real, self.pred = rd("real.f16", "<f2", (-1, 20)), rd("pred.f16", "<f2", (-1, 20)); self.pcm = rd("pcm.s16", "<i2", (-1,))
        assert len(self.pcm) == len(self.real) * HOP == int(n.sum()) * HOP, (len(self.pcm), len(self.real), n.sum())
        c = f"{d}/f0.f32"
        if not os.path.exists(c): self.refine().cpu().numpy().astype("<f4").tofile(c)
        self.f0 = torch.from_numpy(np.fromfile(c, "<f4")).to(dev)

    @torch.no_grad()
    def refine(self, chunk=2048, K=24):
        f0 = f0_of(self.real.float()); N = len(f0); sc = torch.linspace(0.95, 1.05, 41, device=self.dev); k = torch.arange(1, K + 1, device=self.dev).float(); w = torch.hann_window(640, device=self.dev); best = torch.ones(N, device=self.dev)
        for s in range(0, N, chunk):
            i = torch.arange(s, min(N, s + chunk), device=self.dev); t = (i * HOP + HOP // 2 - 320)[:, None] + torch.arange(640, device=self.dev)
            S = torch.log(torch.fft.rfft(self.pcm[t.clamp(0, len(self.pcm) - 1)].float() / 32768 * w, 4096).abs() + 1e-4)
            hz = f0[i][:, None, None] * sc[:, None] * k; ok = (f0[i][:, None] * k < 4000).float()[:, None]; p = (hz / 8000 * 2048).clamp(max=2047); lo = p.floor().long(); fr = p - lo
            v = S.gather(1, lo.reshape(len(i), -1)).reshape(p.shape) * (1 - fr) + S.gather(1, (lo + 1).reshape(len(i), -1)).reshape(p.shape) * fr
            best[i] = sc[((v * ok).sum(-1) / ok.sum(-1) - 0.5 * (sc - 1).abs()).argmax(1)]
        best = torch.where(self.real[:, 19].float() > 0.0, best, torch.ones_like(best)); m = torch.stack([best.roll(1), best, best.roll(-1)]).median(0).values
        print(f"f0 refinado: ajuste mediano {(m - 1).abs().median() * 100:.2f}% | 90% dos quadros até {torch.quantile((m[::97] - 1).abs().float(), .9) * 100:.2f}%", flush=True)
        return f0 * m

    def batch(self, B, T, p_pred=0.0, gen=None):
        ok = (self.len > T).nonzero()[:, 0]; c = ok[torch.multinomial((self.len[ok] - T).float(), B, replacement=True, generator=gen)]
        st = self.off[c] + (torch.rand(B, generator=gen) * (self.len[c] - T)).long(); i = (st[:, None] + torch.arange(T)).to(self.dev)
        f = self.real[i].float()
        if p_pred: u = (torch.rand(B, generator=gen) < p_pred).to(self.dev)[:, None, None]; f = torch.where(u, self.pred[i].float(), f)
        return f, self.f0[i], (self.pcm[(i[:, :, None] * HOP + torch.arange(HOP, device=self.dev)).reshape(B, -1)].float() / 32768)

    def clip(self, k, which="real"): o, n = int(self.off[k]), int(self.len[k]); return getattr(self, which)[o:o + n].float(), self.f0[o:o + n], self.pcm[o * HOP:(o + n) * HOP].float() / 32768
