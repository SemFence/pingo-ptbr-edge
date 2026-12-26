"""agudos.py NAME=GLOB ...: long-term energy of each band relative to 0-4 kHz (dB). Closer to the recordings is better."""
import glob, sys, wave, numpy as np
print(f"{'dB em relação a 0-4 kHz':28s}  n | 4-6k  6-8k  8-10k 10-12k")
for g in sys.argv[1:]:
    n, q = g.split("=", 1); fs = sorted(glob.glob(q)); acc = np.zeros(5)
    for p in fs:
        with wave.open(p) as w: sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
        N = sr // 25; F = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(np.pad(x, (0, N)), N)[::N // 2] * np.hanning(N))) ** 2; f = np.fft.rfftfreq(N, 1 / sr); e = F.mean(0) / F.mean(0)[f < 4000].sum()
        acc += [e[(f >= a) & (f < b)].sum() for a, b in ((0, 4000), (4000, 6000), (6000, 8000), (8000, 10000), (10000, 12001))]
    print(f"{n:28s} {len(fs):3d} | " + " ".join(f"{10 * np.log10(v / len(fs)):5.1f}" if v > 0 else "    -" for v in acc[1:]))
