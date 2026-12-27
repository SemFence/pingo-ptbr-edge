"""f0.f32 for each split: the extractor's pitch adjusted to the 24 kHz audio (same method as vocoder-hn/data.py)."""
import json, numpy as np, torch
from hn import f0_of, HOP
dev = "cuda" if torch.cuda.is_available() else "cpu"
with torch.no_grad():
    for d in ("val", "test", "train"):
        n = sum(m[2] for m in json.load(open(f"{d}/meta.json"))); real = torch.from_numpy(np.fromfile(f"{d}/real.f16", "<f2").reshape(-1, 20)).to(dev); pcm = torch.from_numpy(np.fromfile(f"{d}/pcm24.s16", "<i2")).to(dev); assert len(real) == n and len(pcm) == n * HOP
        f0 = f0_of(real.float()); sc = torch.linspace(.95, 1.05, 41, device=dev); k = torch.arange(1, 25, device=dev).float(); w = torch.hann_window(960, device=dev); best = torch.ones(n, device=dev)
        for s in range(0, n, 2048):
            i = torch.arange(s, min(n, s + 2048), device=dev); t = (i * HOP + HOP // 2 - 480)[:, None] + torch.arange(960, device=dev); S = torch.log(torch.fft.rfft(pcm[t.clamp(0, len(pcm) - 1)].float() / 32768 * w, 6144).abs() + 1e-4)
            hz = f0[i][:, None, None] * sc[:, None] * k; ok = (f0[i][:, None] * k < 4000).float()[:, None]; p = (hz / 12000 * 3072).clamp(max=3071); lo = p.floor().long(); fr = p - lo
            v = S.gather(1, lo.reshape(len(i), -1)).reshape(p.shape) * (1 - fr) + S.gather(1, (lo + 1).reshape(len(i), -1)).reshape(p.shape) * fr; best[i] = sc[((v * ok).sum(-1) / ok.sum(-1) - .5 * (sc - 1).abs()).argmax(1)]
        best = torch.where(real[:, 19].float() > 0, best, torch.ones_like(best)); m = torch.stack([best.roll(1), best, best.roll(-1)]).median(0).values; (f0 * m).cpu().numpy().astype("<f4").tofile(f"{d}/f0.f32"); print(d, n, f"ajuste mediano {(m - 1).abs().median() * 100:.2f}% | f0 mediano dos sonoros {f0[real[:, 19] > .3].median():.0f} Hz", flush=True)
