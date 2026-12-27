"""Clipes na memória do dispositivo + f0 refinado pelo áudio (só para treinar: evita harmônicos desalinhados do alvo)."""
import json, os, math, numpy as np, torch
from hn import f0_of, HOP


class Pack:
    def __init__(self, d, dev):
        self.meta = json.load(open(f"{d}/meta.json")); part = int(os.environ.get("PARTE", 1)); self.meta = self.meta[:len(self.meta) // part] if len(self.meta) > 2000 else self.meta      # PARTE=3: a third of the training clips, to fit several runs on the GPU
        n = np.array([m[2] for m in self.meta]); self.len = torch.tensor(n); self.off = torch.tensor(np.concatenate([[0], np.cumsum(n)[:-1]])); self.dev = dev
        N = int(n.sum()); rd = lambda f, t, s: torch.from_numpy(np.fromfile(f"{d}/{f}", t, count=N * (HOP if s == (-1,) else s[1])).reshape(s)).to(dev)
        self.real = torch.cat([rd("real.f16", "<f2", (-1, 20)), rd("hi.f16", "<f2", (-1, 4))], 1); self.pcm = rd("pcm24.s16", "<i2", (-1,))
        self.pred = rd("pred24.f16", "<f2", (-1, 24)) if os.path.exists(f"{d}/pred24.f16") else self.real
        assert len(self.pcm) == len(self.real) * HOP == int(n.sum()) * HOP, (len(self.pcm), len(self.real), n.sum())
        c = f"{d}/f0.f32"                    # o mesmo f0 refinado do treino de 16 kHz (mesmos quadros)
        self.f0 = torch.from_numpy(np.fromfile(c, "<f4", count=N)).to(dev)

    def batch(self, B, T, p_pred=0.0, gen=None):
        ok = (self.len > T).nonzero()[:, 0]; c = ok[torch.multinomial((self.len[ok] - T).float(), B, replacement=True, generator=gen)]
        st = self.off[c] + (torch.rand(B, generator=gen) * (self.len[c] - T)).long(); i = (st[:, None] + torch.arange(T)).to(self.dev)
        f = self.real[i].float()
        if p_pred: u = (torch.rand(B, generator=gen) < p_pred).to(self.dev)[:, None, None]; f = torch.where(u, self.pred[i].float(), f)
        return f, self.f0[i], (self.pcm[(i[:, :, None] * HOP + torch.arange(HOP, device=self.dev)).reshape(B, -1)].float() / 32768)

    def clip(self, k, which="real"): o, n = int(self.off[k]), int(self.len[k]); return getattr(self, which)[o:o + n].float(), self.f0[o:o + n], self.pcm[o * HOP:(o + n) * HOP].float() / 32768
