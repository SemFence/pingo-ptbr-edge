"""Whole C library against PyTorch on real sentences: same features path, compared by spectrum (the noise is random, so samples differ)."""
import sys, wave, numpy as np
def load(p):
    with wave.open(p) as w: return np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
def lt(x): N = 960; return 10 * np.log10((np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(np.pad(x, (0, N)), N)[::480] * np.hanning(N))) ** 2).mean(0) + 1e-9)
a, b = load(sys.argv[1]), load(sys.argv[2]); d = np.abs(lt(a) - lt(b)); print(f"duração {len(a) / 24000:.2f} s e {len(b) / 24000:.2f} s | espectro médio difere {d.mean():.2f} dB (máximo {d.max():.1f})")
