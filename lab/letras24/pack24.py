"""24 kHz audio aligned to the 10 ms features, plus 4 new features per frame: log energy at 8-9, 9-10, 10-11 and 11-12 kHz.
  python pack24.py SRC(pingo-hn split: meta.json, real.f16) WAVS OUT   -> OUT/pcm24.s16, hi.f16 (frames, 4)
Frame n is centred on sample 160n at 16 kHz (extractor delay of 80), that is 240n here; it covers [240n-120, 240n+120)."""
import json, os, sys, wave, numpy as np
from concurrent.futures import ThreadPoolExecutor
S, W, O = sys.argv[1:4]; os.makedirs(O, exist_ok=True); meta = json.load(open(f"{S}/meta.json")); win = np.hanning(481)[:480].astype(np.float32); f = np.fft.rfftfreq(512, 1 / 24000); B = [(f >= a) & (f < a + 1000) for a in (8000, 9000, 10000, 11000)]
def one(m):
    i, _, n = m
    with wave.open(f"{W}/{i}.wav") as w: assert w.getframerate() == 24000 and w.getnchannels() == 1 and w.getsampwidth() == 2; x = np.frombuffer(w.readframes(w.getnframes()), "<i2")
    y = np.pad(x, (120, max(0, n * 240 - 120 - len(x))))[:n * 240]; z = np.pad(x.astype(np.float32) / 32768, (240, max(0, n * 240 + 240 - len(x))))
    P = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(z, 480)[::240][:n] * win, 512)) ** 2; h = np.stack([np.log10(P[:, b].mean(1) + 1e-6) for b in B], 1); assert len(h) == n and len(y) == n * 240
    return y.astype("<i2").tobytes(), h.astype("<f2").tobytes()
with ThreadPoolExecutor(3) as ex, open(f"{O}/pcm24.s16", "wb") as a, open(f"{O}/hi.f16", "wb") as b:
    for k in range(0, len(meta), 500):                    # in blocks, so finished clips do not pile up in RAM
        for y, h in ex.map(one, meta[k:k + 500]): a.write(y); b.write(h)
        if k % 2500 == 0: print(k, len(meta), flush=True)
h = np.fromfile(f"{O}/hi.f16", "<f2").reshape(-1, 4).astype(np.float32); print("pronto", O, h.shape, "media", h.mean(0).round(2), "desvio", h.std(0).round(2))
