"""iSTFT vocoder, 24 kHz: 24 features + phase of the first harmonics + a little noise -> magnitude and phase of 257 bins per 10 ms frame -> inverse FFT,
50% overlap (480-sample Hann). Same interface as hn.HN."""
import math, torch, torch.nn as nn, torch.nn.functional as F
from hn import Block, f0_of, FEATS, HOP, RATE
NFFT, WIN, BINS = 512, 480, 257
class Net(nn.Module):
    def __init__(self, c=96, e=192, blocks=3, k=5, harm=12, noise=8):
        super().__init__(); self.cfg = dict(c=c, e=e, blocks=blocks, k=k, harm=harm, noise=noise, tipo="ist"); self.harm, self.noise = harm, noise
        self.register_buffer("mean", torch.zeros(FEATS, 1)); self.register_buffer("std", torch.ones(FEATS, 1))
        self.inp = nn.Conv1d(FEATS + 2 * harm + noise, c, 3, padding=1); self.blocks = nn.ModuleList(Block(c, e, k) for _ in range(blocks)); self.out = nn.Conv1d(c, 2 * BINS, 1); self.out.weight.data *= .3; nn.init.zeros_(self.out.bias)
    def forward(self, feats, cyc, z):
        a = 2 * math.pi * cyc[:, None] * torch.arange(1, self.harm + 1, device=cyc.device)[:, None]; x = torch.cat([(feats.transpose(1, 2) - self.mean) / self.std, torch.cos(a), torch.sin(a), z], 1); x = self.inp(x)
        for b in self.blocks: x = b(x)
        m, p = self.out(F.relu(x)).transpose(1, 2).chunk(2, -1); return (3 * m - 3).clamp(-14, 5), 3 * p
class IST(nn.Module):
    def __init__(self, tipo="ist", **cfg): super().__init__(); self.net = Net(**cfg); self.register_buffer("win", torch.hann_window(WIN), persistent=False)
    def fase(self, f0):                                 # cycles at the frame centres
        d = (f0[:, 1:] + f0[:, :-1]) * .5 * HOP / RATE; c = torch.cumsum(F.pad(d, (1, 0)).double(), 1); return (c - c.floor()).float()
    def forward(self, feats, f0=None, draws=1):
        f0 = f0_of(feats) if f0 is None else f0; cyc = self.fase(f0); B, T = f0.shape; o = []
        for _ in range(draws):
            m, p = self.net(feats, cyc, torch.randn(B, self.net.noise, T, device=f0.device)); s = torch.polar(torch.exp(m.float()), p.float()); x = torch.fft.irfft(s, NFFT, dim=-1)[..., :WIN] * self.win * 8
            y = F.fold(x.transpose(1, 2), (1, (T - 1) * HOP + WIN), (1, WIN), stride=(1, HOP))[:, 0, 0]; o.append(y[:, HOP // 2:HOP // 2 + T * HOP])
        return o
def novo(cfg):
    cfg = dict(cfg); 
    if cfg.get("tipo") == "ist": return IST(**cfg)
    if cfg.get("tipo") == "ret": import ret; return ret.RET(**cfg)
    import hn; cfg.pop("tipo", None); return hn.HN(**cfg)
