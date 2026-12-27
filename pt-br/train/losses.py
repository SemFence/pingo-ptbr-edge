"""What the audio is judged by: a spectral distance and two families of discriminators."""
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.nn.utils.parametrizations import weight_norm

RESOLUTIONS = [(2048, 360, 1800), (1536, 240, 1200), (768, 120, 600), (384, 60, 300), (192, 30, 150)]  # fft, hop, window
JUDGED = [0, 2, 3]  # resolutions that also get a discriminator
PERIODS = (2, 3, 5, 7, 11)


def spectra(x):
    out = []
    for n, hop, win in RESOLUTIONS:
        w = torch.hann_window(win, device=x.device)
        out.append(torch.stft(x, n, hop, win, w, center=False, return_complex=True).abs() / w.sum() * 2)
    return out


def spectral_distance(made, real):
    """Linear distance (relative to the loudness) + log distance, averaged over the resolutions.

    An "energy distance" between two noise draws, common for noisy vocoders, was tried first. It rewards noisy output:
    replacing it with this plain distance gave the largest quality gain of the whole project.
    """
    total = 0
    for a, b in zip(made, real):
        total = total + (a - b).abs().mean() / (b.mean() + 1e-4)
        total = total + ((torch.log(a + 1e-4) - torch.log(b + 1e-4)).pow(2).mean(1) + 1e-6).sqrt().mean()
    return total / len(RESOLUTIONS)


class SpectrogramJudge(nn.Module):
    def __init__(self, c=32):
        super().__init__()
        shapes = [(1, (5, 7), (2, 1)), (c, (5, 3), (2, 1)), (c, (5, 3), (2, 2)), (c, (3, 3), (2, 1)), (c, (3, 3), (2, 2))]
        self.layers = nn.ModuleList(
            weight_norm(nn.Conv2d(i, c, k, s, (k[0] // 2, k[1] // 2))) for i, k, s in shapes
        )
        self.out = weight_norm(nn.Conv2d(c, 1, 3, 1, 1))

    def forward(self, spec):
        x, maps = (torch.log(spec + 1e-4) + 6)[:, None] / 3, []
        for layer in self.layers:
            x = F.leaky_relu(layer(x), 0.1)
            maps.append(x)
        return self.out(x), maps


class PeriodJudge(nn.Module):
    """Looks at the wave folded every `period` samples."""

    def __init__(self, period):
        super().__init__()
        self.period = period
        c = [1, 16, 64, 128, 256, 256]
        self.layers = nn.ModuleList(
            weight_norm(nn.Conv2d(a, b, (5, 1), (3 if i < 4 else 1, 1), (2, 0))) for i, (a, b) in enumerate(zip(c, c[1:]))
        )
        self.out = weight_norm(nn.Conv2d(256, 1, (3, 1), 1, (1, 0)))

    def forward(self, wave):
        x = F.pad(wave, (0, -wave.shape[1] % self.period))
        x, maps = x.reshape(len(x), 1, -1, self.period) * 4, []
        for layer in self.layers:
            x = F.leaky_relu(layer(x), 0.1)
            maps.append(x)
        return self.out(x), maps


class Judges(nn.Module):
    def __init__(self):
        super().__init__()
        self.all = nn.ModuleList([SpectrogramJudge() for _ in JUDGED] + [PeriodJudge(p) for p in PERIODS])

    def forward(self, wave, spec):
        n = len(JUDGED)
        return [self.all[i](spec[r]) for i, r in enumerate(JUDGED)] + [judge(wave) for judge in self.all[n:]]

    def update(self, optimizer, made, made_spec, real, real_spec):
        """One step of the judges (hinge loss); returns the loss."""
        r, m = self(real, real_spec), self(made.detach(), [s.detach() for s in made_spec])
        loss = sum(F.relu(1 - a[0]).mean() + F.relu(1 + b[0]).mean() for a, b in zip(r, m)) / len(self.all)
        optimizer.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(self.parameters(), 10)
        optimizer.step()
        return loss

    def judge(self, made, made_spec, real, real_spec):
        """Losses for the model: being taken for real, and feature matching. Call requires_grad_(False) first."""
        with torch.no_grad():
            r = self(real, real_spec)
        m = self(made, made_spec)
        adversarial = -sum(b[0].mean() for b in m) / len(self.all)
        matching = sum(
            (p - q).abs().mean() / (q.abs().mean() + 1e-4) for a, b in zip(m, r) for p, q in zip(a[1], b[1])
        ) / (5 * len(self.all))
        return adversarial, matching
