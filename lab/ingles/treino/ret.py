"""ret.py: hn vocoder + a small network that retouches the finished sound below ~4 kHz. Per 10 ms: one 512-point FFT, the network sees the features and the spectrum (with phase), answers a complex gain and an addition per bin, one inverse FFT."""
import torch, torch.nn as nn, torch.nn.functional as F, hn
WIN, HOP, N = 480, 240, 512
class RET(hn.HN):
    def __init__(self, tipo="ret", rc=48, re=96, rblocks=2, bins=86, **cfg):
        super().__init__(**cfg); n = self.net; n.cfg = dict(n.cfg, tipo="ret", rc=rc, re=re, rblocks=rblocks, bins=bins); self.bins = bins
        n.rin = nn.Conv1d(24 + 3 * bins, rc, 1); n.rb = nn.ModuleList(nn.Sequential(nn.Conv1d(rc, rc, 5, padding=2, groups=rc), nn.Conv1d(rc, re, 1), nn.ReLU(), nn.Conv1d(re, rc, 1)) for _ in range(rblocks)); n.rout = nn.Conv1d(rc, 4 * bins, 1)
        nn.init.zeros_(n.rout.weight); nn.init.zeros_(n.rout.bias); self.register_buffer("w", torch.sin(torch.pi * (torch.arange(WIN) + .5) / WIN), persistent=False)
    def retoca(self, y, feats):
        n, b, B = self.net, self.bins, len(y); q = F.pad(y, (HOP, HOP)).unfold(1, WIN, HOP) * self.w; X = torch.fft.rfft(q.float(), N, dim=-1); L = X[..., :b]; a = L.abs() + 1e-3; g = a.log()
        f = (feats.transpose(1, 2) - n.mean) / n.std; f = (F.pad(f, (1, 0), mode="replicate") + F.pad(f, (0, 1), mode="replicate")) / 2
        x = n.rin(torch.cat([f, torch.cat([g / 2, L.real / a, L.imag / a], -1).transpose(1, 2)], 1))
        for k in n.rb: x = x + k(x)
        o = n.rout(F.relu(x)).transpose(1, 2).float().reshape(B, -1, 4, b); mr, mi, ar, ai = o.unbind(2); lev = L.abs().mean(-1, keepdim=True)
        D = torch.complex(L.real * mr - L.imag * mi + lev * ar, L.real * mi + L.imag * mr + lev * ai); d = torch.fft.irfft(F.pad(D, (0, N // 2 + 1 - b)), N, dim=-1)[..., :WIN] * self.w
        return y + F.fold(d.transpose(1, 2), (1, y.shape[1] + 2 * HOP), (1, WIN), stride=(1, HOP))[:, 0, 0, HOP:-HOP]
    def forward(self, feats, f0=None, draws=1): return [self.retoca(y, feats) for y in super().forward(feats, f0, draws)]
