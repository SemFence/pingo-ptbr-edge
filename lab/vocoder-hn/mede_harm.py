"""Relação harmônico/ruído nos trechos de pitch estável (dB, maior = mais limpo).  python mede_harm.py ROTULO=GLOB ..."""
import glob, sys, warnings; warnings.filterwarnings("ignore")
import numpy as np, soundfile as sf, librosa
from concurrent.futures import ProcessPoolExecutor
B = ((0, 2000), (2000, 4000), (4000, 7600))


def one(p):
    y, sr = sf.read(p, dtype="float32"); assert sr == 16000; L = np.abs(librosa.stft(y, n_fft=1024)) ** 2; f = np.linspace(0, 8000, 513); lt = L.mean(1); hi = 10 * np.log10(lt[(f >= 4000) & (f < 7600)].sum() / lt[f < 4000].sum())
    f0, vo, pr = librosa.pyin(y, fmin=65, fmax=420, sr=16000, frame_length=1024, hop_length=160); w = np.hanning(1024); H = [[], [], []]; b = 16000 / 8192
    for i in range(3, len(f0) - 3):
        if not vo[i] or pr[i] < 0.5 or np.isnan(f0[i - 3:i + 4]).any() or abs(f0[i + 3] / f0[i - 3] - 1) > 0.03: continue
        s = y[max(0, i * 160 - 512):i * 160 + 512]
        if len(s) < 1024: continue
        S = 10 * np.log10(np.abs(np.fft.rfft(s * w, 8192)) ** 2 + 1e-12); c = np.arange(f0[i] * 0.98, f0[i] * 1.02, 0.25); k = np.arange(1, 13); z = c[np.argmax([S[np.round(k * g / b).astype(int)].mean() for g in c])]
        for j, (a, e) in enumerate(B):
            k = np.arange(max(1, int(np.ceil(a / z))), int(e / z)); pk = [S[int((n - .2) * z / b):int((n + .2) * z / b) + 1].max() for n in k]; va = [S[int((n + .4) * z / b):int((n + .6) * z / b) + 1].mean() for n in k]
            if len(k): H[j].append(np.mean(np.array(pk) - va))
    return [np.mean(h) if h else np.nan for h in H] + [hi]


if __name__ == "__main__":
    jobs = [(g.split("=")[0], p) for g in sys.argv[1:] for p in sorted(glob.glob(g.split("=", 1)[1]))]
    with ProcessPoolExecutor(6) as ex: R = list(ex.map(one, [p for _, p in jobs]))
    print(f"{'harm/ruído (dB)':26s}  n | 0-2k  2-4k  4-7,6k | agudos")
    for g in dict.fromkeys(j[0] for j in jobs): m = np.nanmean(np.array([r for r, j in zip(R, jobs) if j[0] == g]), 0); print(f"{g:26s} {sum(j[0] == g for j in jobs):2d} | {m[0]:4.1f}  {m[1]:4.1f}  {m[2]:4.1f}   | {m[3]:.1f}")
