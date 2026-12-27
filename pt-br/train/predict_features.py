"""Step 4. The training features as a trained reader (4-bit weights) says them, with the real durations.

    python predict_features.py data runs/helper48/reader.pt predicted48
    python predict_features.py data runs/helper64/reader.pt predicted96

(The name "predicted96" is only a name: here the second helper has width 64.)
The vocoder learns mostly from these, so it gets used to the mistakes that a reader makes.
Writes data/train/<name>.f16; frames outside the text stay as they were.
"""
import sys

import numpy as np
import torch

from data import Text
from reader import FourBit, expand, load_reader

data, checkpoint, name = sys.argv[1:4]
device = "cuda"
net = load_reader(checkpoint).to(device).eval()
text = Text(f"{data}/train.npz")
folder = f"{data}/train"
full = np.concatenate([np.fromfile(f"{folder}/real.f16", "<f2").reshape(-1, 20), np.fromfile(f"{folder}/high.f16", "<f2").reshape(-1, 4)], 1)
order = np.argsort(text.frames.numpy())
with torch.no_grad(), FourBit(net):
    for clips in np.array_split(order, max(1, len(order) // 48)):
        tokens, durations, voice, n = (x.to(device) for x in text.batch(torch.from_numpy(clips)))
        encoded, _ = net.encode(tokens, voice, n)
        made = (net.decode(*expand(encoded, durations)) * net.f_std + net.f_mean).float().cpu().numpy()
        for row, i in enumerate(clips):
            k = min(int(text.frames[i]), int(durations[row].sum()))
            full[text.start[i] : text.start[i] + k] = made[row, :k]
full.astype("<f2").tofile(f"{folder}/{name}.f16")
print(f"{folder}/{name}.f16: {int(text.frames.sum()) / len(full):.1%} of the frames predicted")
