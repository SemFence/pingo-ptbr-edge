"""nota_dados.py: UTMOS of 200 training recordings per voice, bandwidth and background noise"""
import json, numpy as np; from nota_utmos import nota
m = json.load(open("train/meta.json")); o = np.concatenate([[0], np.cumsum([x[2] for x in m])]); pcm = np.memmap("train/pcm24.s16", "<i2", "r"); r = np.random.default_rng(0)
for v in (0, 1):
    I = [i for i, x in enumerate(m) if x[1] == v]; h = sum(m[i][2] for i in I) / 360000; J = r.choice([i for i in I if 200 < m[i][2] < 1500], 200, replace=False); X = [pcm[o[i] * 240:o[i + 1] * 240].astype(np.float32) / 32768 for i in J]; q = nota([(x, 24000) for x in X])
    e = [10 * np.log10(np.square(x[:len(x) // 480 * 480].reshape(-1, 480)).mean(1) + 1e-12) for x in X]; f = [np.percentile(a, 3) - np.percentile(a, 95) for a in e]; S = np.mean([np.abs(np.fft.rfft(x[len(x) // 2 - 12000:len(x) // 2 + 12000] * np.hanning(24000))) ** 2 for x in X if len(x) > 24000], 0); b = lambda a, c: 10 * np.log10(S[a:c].mean() / S[200:4000].mean())
    print("voz", "FM"[v], f"{len(I)} clipes {h:.1f} h | UTMOS media {q.mean():.2f} mediana {np.median(q):.2f} p10 {np.percentile(q, 10):.2f} | abaixo de 4,18: {100 * (q < 4.18).mean():.0f}% abaixo de 4: {100 * (q < 4).mean():.0f}% | fundo {np.median(f):.0f} dB | 8-10 kHz {b(8000, 10000):.0f} dB, 10-12 kHz {b(10000, 12000):.0f} dB")
