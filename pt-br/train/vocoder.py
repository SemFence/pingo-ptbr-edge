"""The vocoder: 24 speech features (and the bridge signals) every 10 ms -> 24 kHz audio.

A small convolutional network, with no recurrence, only predicts ENVELOPES. Fixed math makes the sound:
  * harmonics of the pitch up to 8 kHz, with the minimum phase of the envelope plus one learned offset per harmonic;
  * white noise shaped in bands every 2.5 ms, up to 12 kHz, pulsing with the pitch.
Frame n covers samples [240 n, 240 n + 240).
"""
import math

import torch
import torch.nn as nn
import torch.nn.functional as F

RATE, HOP, SUB, NFFT, FEATURES, HARMONIC_TOP = 24000, 240, 4, 512, 24, 8000
STEP = HOP // SUB  # 60 samples: one step of noise
NOISE_WIN, NOISE_FFT, PARTIALS = 240, 256, 128


def mel(f):
    return 2595 * math.log10(1 + f / 700)


def band_matrix(bands, bins, top=RATE / 2):
    """(bins, bands): from `bands` points evenly spaced in mel up to `top`, to `bins` frequencies up to 12 kHz."""
    last = mel(top)
    x = torch.tensor([mel(i * RATE / 2 / (bins - 1)) for i in range(bins)])
    p = (x / torch.linspace(0, last, bands)[-1] * (bands - 1)).clamp(0, bands - 1)
    low = p.floor().long().clamp(max=bands - 2)
    m, i = torch.zeros(bins, bands), torch.arange(bins)
    m[i, low], m[i, low + 1] = 1 - (p - low), p - low
    return m


def pitch_of(features):
    """Feature 18 -> Hz, 62.5 to 500, same scale as FARGAN."""
    return 16000 / 256 * 2 ** (features[..., 18].clamp(-1.49, 1.5) + 1.5)


class Block(nn.Module):
    def __init__(self, c, e, k):
        super().__init__()
        self.dw = nn.Conv1d(c, c, k, padding=k // 2, groups=c)
        self.up = nn.Conv1d(c, e, 1)
        self.down = nn.Conv1d(e, c, 1)
        self.scale = nn.Parameter(torch.full((c, 1), 0.1))

    def forward(self, x):
        return x + self.scale * self.down(F.relu(self.up(self.dw(x))))


class Envelopes(nn.Module):
    """The network. Only Conv1d and ReLU, so it fits 8-bit integers."""

    def __init__(self, c=64, e=128, blocks=4, k=5, harm=32, noise=32, bridge=0):
        super().__init__()
        self.config = dict(c=c, e=e, blocks=blocks, k=k, harm=harm, noise=noise, bridge=bridge)
        inputs = FEATURES + bridge
        self.register_buffer("mean", torch.zeros(inputs, 1))
        self.register_buffer("std", torch.ones(inputs, 1))
        self.inp = nn.Conv1d(inputs, c, 3, padding=1)
        self.blocks = nn.ModuleList(Block(c, e, k) for _ in range(blocks))
        self.out = nn.Conv1d(c, harm + noise + SUB + 1, 1)
        nn.init.zeros_(self.out.bias)
        self.out.weight.data *= 0.1
        self.phase = nn.Parameter(torch.zeros(PARTIALS))

    def forward(self, features):
        x = self.inp((features.transpose(1, 2) - self.mean) / self.std)
        for block in self.blocks:
            x = block(x)
        y = self.out(F.relu(x)).transpose(1, 2)
        harm, noise, gain, pulse = y.split([self.config["harm"], self.config["noise"], SUB, 1], -1)
        return (3 * harm - 5).clamp(-14, 3), (3 * noise - 6).clamp(-14, 3), gain.clamp(-3, 3), torch.sigmoid(pulse)


class Synth(nn.Module):
    """The fixed part: no weights."""

    def __init__(self, harm, noise):
        super().__init__()
        self.register_buffer("harm_bands", band_matrix(harm, NFFT // 2 + 1, HARMONIC_TOP))
        self.register_buffer("noise_bands", band_matrix(noise, NOISE_FFT // 2 + 1))
        fold = torch.zeros(NFFT)
        fold[0] = fold[NFFT // 2] = 1
        fold[1 : NFFT // 2] = 2
        self.register_buffer("fold", fold)
        self.register_buffer("k", torch.arange(1, PARTIALS + 1).float())
        self.register_buffer("ramp", (torch.arange(HOP) + 0.5) / HOP)
        self.register_buffer("win", torch.hann_window(NOISE_WIN))

    def cycles(self, f0):
        """Pitch at the frame centres (B, T) -> phase of every sample, in turns (B, T * HOP)."""
        p = F.pad(f0[:, None], (1, 1), mode="replicate")
        a, b = p[..., :-1], p[..., 1:]
        hz = (a[..., None] * (1 - self.ramp) + b[..., None] * self.ramp).reshape(f0.shape[0], -1)
        c = torch.cumsum(hz[:, HOP // 2 : -(HOP // 2)].double(), -1) / RATE
        return (c - c.floor()).float()

    def harmonic(self, harm, f0, cyc, offset):
        """Sum of sines whose complex amplitudes go in a straight line from one frame centre to the next."""
        B, T, _ = harm.shape
        env = harm @ self.harm_bands.T  # log amplitude in 257 bins
        min_phase = torch.fft.rfft(torch.fft.irfft(env, NFFT, dim=-1) * self.fold, dim=-1).imag
        hz = f0[..., None] * self.k
        pos = (hz / (RATE / 2) * (NFFT // 2)).clamp(max=NFFT // 2 - 1e-3)
        low = pos.floor().long()
        w = pos - low
        at = lambda y: y.gather(-1, low) * (1 - w) + y.gather(-1, low + 1) * w
        amp = torch.exp(at(env)) * ((HARMONIC_TOP - hz) / 500).clamp(0, 1)
        angle = at(min_phase) + offset
        extend = lambda y: torch.cat([y[:, :1], y, y[:, -1:]], 1)
        re, im = extend(amp * torch.cos(angle)), extend(amp * torch.sin(angle))
        turns = F.pad(cyc, (HOP // 2, HOP // 2)).reshape(B * (T + 1), HOP, 1)
        arg = 2 * math.pi * ((turns * self.k) % 1.0)
        cos, sin = torch.cos(arg), torch.sin(arg)

        def part(i, ramp):
            r, m = (y[:, i : i + T + 1].reshape(-1, PARTIALS, 1) for y in (re, im))
            return (torch.bmm(cos, r) - torch.bmm(sin, m))[..., 0] * ramp

        return (part(0, 1 - self.ramp) + part(1, self.ramp)).reshape(B, -1)[:, HOP // 2 : -(HOP // 2)]

    def noise(self, noise, gain, pulse, cyc):
        B, T, _ = noise.shape
        S = T * SUB
        env = F.interpolate(noise.transpose(1, 2), scale_factor=SUB, mode="linear", align_corners=False).transpose(1, 2)
        amp = torch.exp((env + gain.reshape(B, S, 1)) @ self.noise_bands.T)
        r = torch.randn(B, S, amp.shape[-1], 2, device=noise.device)
        x = torch.fft.irfft(torch.complex(amp * r[..., 0], amp * r[..., 1]), NOISE_FFT, dim=-1)[..., :NOISE_WIN]
        x = x * self.win * 8
        y = F.fold(x.transpose(1, 2), (1, (S - 1) * STEP + NOISE_WIN), (1, NOISE_WIN), stride=(1, STEP))[:, 0, 0]
        y = y[:, (NOISE_WIN - STEP) // 2 :][:, : T * HOP]
        m = pulse.expand(-1, -1, HOP).reshape(B, -1)
        return y * (1 + m * torch.cos(2 * math.pi * cyc)) / torch.sqrt(1 + m**2 / 2)

    def forward(self, envelopes, f0, offset):
        harm, noise, gain, pulse = envelopes
        cyc = self.cycles(f0)
        return self.harmonic(harm, f0, cyc, offset) + self.noise(noise, gain, pulse, cyc)


class Vocoder(nn.Module):
    def __init__(self, **config):
        super().__init__()
        self.net = Envelopes(**config)
        self.syn = Synth(self.net.config["harm"], self.net.config["noise"])

    def forward(self, features, f0=None):
        """features (B, T, 24 + bridge) -> audio (B, T * 240)."""
        return self.syn(self.net(features), pitch_of(features) if f0 is None else f0, self.net.phase)
