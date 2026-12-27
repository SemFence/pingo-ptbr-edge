"""Step 2. Fits the extracted pitch to the 24 kHz audio, so the harmonics of the vocoder fall on those of the target.

    python refine_pitch.py data

For each frame, tries 41 pitches within 5% and keeps the one whose first 24 harmonics are strongest in the spectrum.
Writes data/<split>/pitch.f32. Only used in training: when speaking, the pitch comes from the reader.
"""
import sys

import numpy as np
import torch

from vocoder import HOP, pitch_of

device = "cuda" if torch.cuda.is_available() else "cpu"
with torch.no_grad():
    for split in ("validation", "test", "train"):
        folder = f"{sys.argv[1]}/{split}"
        real = torch.from_numpy(np.fromfile(f"{folder}/real.f16", "<f2").reshape(-1, 20)).to(device)
        pcm = torch.from_numpy(np.fromfile(f"{folder}/pcm24.s16", "<i2")).to(device)
        n = len(real)
        assert len(pcm) == n * HOP
        f0 = pitch_of(real.float())
        scales = torch.linspace(0.95, 1.05, 41, device=device)
        k = torch.arange(1, 25, device=device).float()
        window = torch.hann_window(960, device=device)
        best = torch.ones(n, device=device)
        for s in range(0, n, 2048):
            i = torch.arange(s, min(n, s + 2048), device=device)
            t = (i * HOP + HOP // 2 - 480)[:, None] + torch.arange(960, device=device)
            spec = torch.fft.rfft(pcm[t.clamp(0, len(pcm) - 1)].float() / 32768 * window, 6144).abs()
            spec = torch.log(spec + 1e-4)
            hz = f0[i][:, None, None] * scales[:, None] * k
            below = (f0[i][:, None] * k < 4000).float()[:, None]
            p = (hz / 12000 * 3072).clamp(max=3071)
            low = p.floor().long()
            at = lambda q: spec.gather(1, q.reshape(len(i), -1)).reshape(p.shape)
            v = at(low) * (1 - (p - low)) + at(low + 1) * (p - low)
            score = (v * below).sum(-1) / below.sum(-1) - 0.5 * (scales - 1).abs()
            best[i] = scales[score.argmax(1)]
        best = torch.where(real[:, 19].float() > 0, best, torch.ones_like(best))
        best = torch.stack([best.roll(1), best, best.roll(-1)]).median(0).values
        (f0 * best).cpu().numpy().astype("<f4").tofile(f"{folder}/pitch.f32")
        print(split, n, f"frames, median change {(best - 1).abs().median() * 100:.2f}%", flush=True)
