"""Vocoder harmônico + ruído em 24 kHz: 24 features por quadro de 10 ms (20 do Opus + energia em 8-9, 9-10, 10-11 e 11-12 kHz) -> áudio.
Cópia adaptada de ../vocoder-hn/hn.py. Harmônicos só até 8 kHz; acima disso, só ruído modulado pelo pitch.

A rede (convoluções, sem recorrência) só prevê ENVELOPES por quadro; o som sai de uma síntese fixa:
  - harmônicos de f0 (f0 vem da própria feature de pitch), com fase mínima calculada do envelope + um desvio fixo por harmônico;
  - ruído branco moldado por bandas, em passos de 2,5 ms, modulado no ritmo do pitch.
O quadro n da saída cobre as amostras [240n, 240n+240), o mesmo alinhamento do vocoder FARGAN atual."""
import math
import torch
import torch.nn as nn
import torch.nn.functional as F

RATE, HOP, SUB, NFFT, FEATS, HTOP = 24000, 240, 4, 512, 24, 8000
STEP = HOP // SUB                      # 60 amostras: passo do ruído
NOISE_WIN, NOISE_FFT = 240, 256


def mel(f): return 2595 * math.log10(1 + f / 700)


def band_matrix(bands, bins, top=RATE / 2):
    """(bins, bands): interpolação linear, em mel, de `bands` pontos para `bins` frequências de 0 a `top`; acima, repete o último ponto."""
    c = torch.linspace(0, mel(top), bands); x = torch.tensor([mel(i * RATE / 2 / (bins - 1)) for i in range(bins)])
    p = (x / c[-1] * (bands - 1)).clamp(0, bands - 1); lo = p.floor().long().clamp(max=bands - 2); w = p - lo
    m = torch.zeros(bins, bands); i = torch.arange(bins); m[i, lo] = 1 - w; m[i, lo + 1] = w
    return m


def f0_of(feats): return 16000 / 256 * 2 ** (feats[..., 18].clamp(-1.49, 1.5) + 1.5)          # 62,5 a 500 Hz, como no FARGAN


class Block(nn.Module):
    def __init__(self, c, e, k):
        super().__init__()
        self.dw = nn.Conv1d(c, c, k, padding=k // 2, groups=c); self.up = nn.Conv1d(c, e, 1); self.down = nn.Conv1d(e, c, 1)
        self.scale = nn.Parameter(torch.full((c, 1), 0.1))

    def forward(self, x): return x + self.scale * self.down(F.relu(self.up(self.dw(x))))


class Net(nn.Module):
    """(B,20,T) -> envelopes. Só Conv1d e ReLU, para caber fácil em int8."""
    def __init__(self, c=48, e=96, blocks=3, k=5, harm=32, noise=32, phase=0, hsub=1, htop=HTOP):
        super().__init__()
        self.cfg = dict(c=c, e=e, blocks=blocks, k=k, harm=harm, noise=noise); self.harm, self.noise, self.np, self.hsub = harm, noise, phase, hsub      # phase: points of the phase the network adds; hsub: harmonic envelopes per frame
        if phase or hsub > 1 or htop != HTOP: self.cfg.update(phase=phase, hsub=hsub, htop=htop)
        self.register_buffer("mean", torch.zeros(FEATS, 1)); self.register_buffer("std", torch.ones(FEATS, 1))
        self.inp = nn.Conv1d(FEATS, c, 3, padding=1); self.blocks = nn.ModuleList(Block(c, e, k) for _ in range(blocks))
        self.out = nn.Conv1d(c, (harm + phase) * hsub + noise + SUB + 1, 1)
        nn.init.zeros_(self.out.bias); self.out.weight.data *= 0.1
        self.phase = nn.Parameter(torch.zeros(128))                                           # desvio fixo por harmônico

    def forward(self, feats):
        x = self.inp(F.pad((feats.transpose(1, 2) - self.mean) / self.std, (0, 0)))
        for b in self.blocks: x = b(x)
        o = self.out(F.relu(x)).transpose(1, 2)
        h, n, g, m, *f = o.split([self.harm * self.hsub, self.noise, SUB, 1] + [self.np * self.hsub] * (self.np > 0), -1); B, T = h.shape[:2]; h = h.reshape(B, T * self.hsub, self.harm); f = 2 * f[0].reshape(B, T * self.hsub, self.np) if f else None
        return (3 * h - 5).clamp(-14, 3), (3 * n - 6).clamp(-14, 3), g.clamp(-3, 3), torch.sigmoid(m), f


class Synth(nn.Module):
    """Parte fixa (sem pesos)."""
    def __init__(self, harm=32, noise=32, partials=128, phase=0, hsub=1, htop=None):
        super().__init__(); self.htop = htop or HTOP; self.hsub = hsub; H = HOP // hsub
        self.K = partials; phase and self.register_buffer("mf", band_matrix(phase, NFFT // 2 + 1, self.htop)); self.register_buffer("rampa", (torch.arange(H) + 0.5) / H, persistent=False)
        self.register_buffer("mh", band_matrix(harm, NFFT // 2 + 1, self.htop)); self.register_buffer("mn", band_matrix(noise, NOISE_FFT // 2 + 1))
        fold = torch.zeros(NFFT); fold[0] = 1; fold[1:NFFT // 2] = 2; fold[NFFT // 2] = 1; self.register_buffer("fold", fold)
        self.register_buffer("k", torch.arange(1, partials + 1).float()); self.register_buffer("ramp", (torch.arange(HOP) + 0.5) / HOP)
        self.register_buffer("win", torch.hann_window(NOISE_WIN))

    def phase_track(self, f0):
        """f0 (B,T) nos centros dos quadros -> fase (B, T*160), em ciclos."""
        p = F.pad(f0[:, None], (1, 1), mode="replicate"); a, b = p[..., :-1], p[..., 1:]       # T+1 segmentos entre centros
        s = (a[..., None] * (1 - self.ramp) + b[..., None] * self.ramp).reshape(f0.shape[0], -1)[:, HOP // 2:-(HOP // 2)]
        c = torch.cumsum(s.double() if s.device.type != "mps" else s, -1) / RATE
        return (c - c.floor()).float()

    def harmonic(self, h, f0, cyc, offset, fase=None):
        """Soma de senoides: coeficientes complexos por quadro, interpolados linearmente entre os centros."""
        B, T, _ = h.shape; H = HOP // self.hsub; f0 = f0 if self.hsub == 1 else F.interpolate(f0[:, None], scale_factor=self.hsub, mode="linear", align_corners=False)[:, 0]; env = h @ self.mh.T                                                 # ln|H| em 257 bins
        cep = torch.fft.irfft(env, NFFT, dim=-1); Hm = torch.fft.rfft(cep * self.fold, dim=-1).imag
        if fase is not None: Hm = Hm + fase @ self.mf.T  # fase mínima
        hz = f0[..., None] * self.k; pos = (hz / (RATE / 2) * (NFFT // 2)).clamp(max=NFFT // 2 - 1e-3); lo = pos.floor().long(); w = pos - lo
        at = lambda y: y.gather(-1, lo) * (1 - w) + y.gather(-1, lo + 1) * w
        amp = torch.exp(at(env)) * ((self.htop - hz) / 500).clamp(0, 1); th = at(Hm) + offset[:self.K]
        re, im = amp * torch.cos(th), amp * torch.sin(th)
        ext = lambda y: torch.cat([y[:, :1], y, y[:, -1:]], 1)
        re, im = ext(re), ext(im)                                                               # T+2 centros
        pc = F.pad(cyc, (H // 2, H // 2)).reshape(B * (T + 1), H, 1); arg = 2 * math.pi * ((pc * self.k) % 1.0)
        cos, sin = torch.cos(arg), torch.sin(arg)
        seg = lambda i, r: (torch.bmm(cos, re[:, i:i + T + 1].reshape(-1, self.K, 1)) - torch.bmm(sin, im[:, i:i + T + 1].reshape(-1, self.K, 1)))[..., 0] * r
        return (seg(0, 1 - self.rampa) + seg(1, self.rampa)).reshape(B, -1)[:, H // 2:-(H // 2)]

    def noise(self, n, g, m, cyc, gen=None):
        B, T, _ = n.shape; S = T * SUB
        up = F.interpolate(n.transpose(1, 2), scale_factor=SUB, mode="linear", align_corners=False).transpose(1, 2)
        a = torch.exp((up + g.reshape(B, S, 1)) @ self.mn.T)                                    # (B,S,129)
        r = torch.randn(B, S, a.shape[-1], 2, device=n.device, generator=gen)
        x = torch.fft.irfft(torch.complex(a * r[..., 0], a * r[..., 1]), NOISE_FFT, dim=-1)[..., :NOISE_WIN] * self.win * 8
        y = F.fold(x.transpose(1, 2), (1, (S - 1) * STEP + NOISE_WIN), (1, NOISE_WIN), stride=(1, STEP))[:, 0, 0]
        y = y[:, (NOISE_WIN - STEP) // 2:][:, :T * HOP]
        mod = m.expand(-1, -1, HOP).reshape(B, -1)
        return y * (1 + mod * torch.cos(2 * math.pi * cyc)) / torch.sqrt(1 + mod ** 2 / 2)

    def forward(self, env, f0, offset, draws=1):
        h, n, g, m, *f = env; cyc = self.phase_track(f0); har = self.harmonic(h, f0, cyc, offset, f[0] if f else None)
        return [har + self.noise(n, g, m, cyc) for _ in range(draws)]


class HN(nn.Module):
    def __init__(self, **cfg):
        super().__init__(); self.net = Net(**cfg); self.syn = Synth(self.net.harm, self.net.noise, phase=self.net.np, hsub=self.net.hsub, htop=cfg.get("htop"))

    def forward(self, feats, f0=None, draws=1):
        return self.syn(self.net(feats), f0_of(feats) if f0 is None else f0, self.net.phase, draws)


def count(net): return sum(p.numel() for p in net.parameters())


if __name__ == "__main__":
    m = HN(); x = torch.randn(2, 50, FEATS); y = m(x, draws=2); print(count(m.net), "parâmetros |", round(count(m.net) * 100 / 1e6, 2), "MMAC/s na rede |", [tuple(i.shape) for i in y])
    y[0].pow(2).mean().backward(); print("gradiente ok:", all(p.grad is not None and p.grad.isfinite().all() for p in m.net.parameters()))
