"""WAV de 24 kHz dos clipes de meta.json -> pcm.s16 a 16 kHz, alinhado às features (atraso de 80 amostras do extrator).
  python pack_pcm.py PASTA PASTA_DOS_WAVS [threads]"""
import json, sys, wave, numpy as np, torch
from concurrent.futures import ThreadPoolExecutor
D, W = sys.argv[1], sys.argv[2]; torch.set_num_threads(1)
N = 10 * 3; t = np.arange(-N, N + 1); h = np.sinc(t / 3 * 0.97) * np.kaiser(2 * N + 1, 5.0); h = torch.tensor(h / h.sum() * 2, dtype=torch.float32)[None, None]   # x2, corta em 7,8 kHz, /3


def one(m):
    i, _, n = m
    with wave.open(f"{W}/{i}.wav") as f: assert f.getframerate() == 24000 and f.getnchannels() == 1; x = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(np.float32)
    u = np.zeros(2 * len(x), np.float32); u[::2] = x
    y = torch.nn.functional.conv1d(torch.from_numpy(u)[None, None], h, stride=3, padding=N)[0, 0].numpy()
    y = np.pad(y, (80, max(0, n * 160 - 80 - len(y))))[:n * 160]
    return np.clip(np.rint(y), -32768, 32767).astype("<i2").tobytes()


meta = json.load(open(f"{D}/meta.json"))
with ThreadPoolExecutor(int(sys.argv[3]) if len(sys.argv) > 3 else 4) as ex, open(f"{D}/pcm.s16", "wb") as o:
    for k, b in enumerate(ex.map(one, meta)):
        o.write(b)
        if k % 2000 == 0: print(k, len(meta), flush=True)
print("pronto", D)
