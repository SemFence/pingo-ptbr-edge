"""Naturalness by UTMOS22 strong (https://github.com/tarepan/SpeechMOS), one file at a time.

    python utmos.py DIR [DIR ...]          needs torch, torchaudio, soundfile and internet on the first run

Prints the mean of each folder. The second number puts 0.3 s of silence at both ends of every file first: the score
depends on the silence around the speech, so compare systems with the same silence.
"""
import glob
import sys

import numpy as np
import soundfile as sf
import torch

net = torch.hub.load("tarepan/SpeechMOS:v1.2.0", "utmos22_strong", trust_repo=True).eval()


def same_edges(x, rate, seconds=0.3):
    hop, k = rate // 100, int(seconds * rate)
    n = len(x) // hop
    loud = np.sqrt((x[: n * hop].reshape(-1, hop) ** 2).mean(1))
    speech = np.flatnonzero(loud > 0.01 * loud.max())
    i, j = speech[0] * hop, (speech[-1] + 1) * hop
    return np.pad(x[max(0, i - k) : j + k], (max(0, k - i), max(0, j + k - len(x)))).astype(np.float32)


def score(x, rate):
    with torch.no_grad():
        return net(torch.from_numpy(np.ascontiguousarray(x))[None], rate).item()


for folder in sys.argv[1:]:
    audio = [sf.read(f, dtype="float32") for f in sorted(glob.glob(f"{folder}/*.wav"))]
    plain, edges = ([score(f(x, r), r) for x, r in audio] for f in (lambda x, r: x, same_edges))
    print(f"{folder}: {len(audio)} files, UTMOS {np.mean(plain):.3f}, with equal edges {np.mean(edges):.3f}")
