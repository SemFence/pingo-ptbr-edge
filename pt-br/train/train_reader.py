"""Step 3. Trains a reader alone: letters -> the 24 features and the durations.

    python train_reader.py data runs/reader                                      # the one that is released
    python train_reader.py data runs/helper48 --steps 14000 --four-bit 3000      # two helpers for step 4
    python train_reader.py data runs/helper64 --width 64 --steps 14000 --four-bit 3000

There is no dictionary, so the reader learns to read first: --reading steps in which it only says which sound each letter
makes, from written sentences and a word list. The same exercise goes on, with weight 0.5, while it learns to speak.
The layer that names the sounds is thrown away at the end.

The last --four-bit steps run with 4-bit weights (quantization-aware training).
"""
import argparse
import math
import os
import random
import time

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from data import Text
from reader import FourBit, Reader, ReaderConfig

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("data")
ap.add_argument("out")
ap.add_argument("--width", type=int, default=48)
ap.add_argument("--steps", type=int, default=40000)
ap.add_argument("--four-bit", type=int, default=8000)
ap.add_argument("--reading", type=int, default=20000, help="steps of reading before the voice")
ap.add_argument("--reading-weight", type=float, default=0.5)
ap.add_argument("--batch", type=int, default=64)
ap.add_argument("--lr", type=float, default=1e-3)
ap.add_argument("--seed", type=int, default=42)
ap.add_argument("--init", help="start from this reader.pt")
a = ap.parse_args()

device = "cuda"
random.seed(a.seed)
torch.manual_seed(a.seed)
os.makedirs(a.out, exist_ok=True)


class Split(Text):
    def __init__(self, path):
        super().__init__(path)
        for name in ("tokens", "durations", "features", "token_at", "frame_at", "voice"):
            setattr(self, name, getattr(self, name).to(device))
        self.n, self.f = self.lengths.tolist(), self.frames.tolist()

    def padded(self, flat, at, lengths):
        size = torch.arange(int(lengths.max()), device=device)[None]
        return flat[(at[:, None] + size).clamp(max=len(flat) - 1)], size < lengths[:, None]

    def get(self, clips):
        i = torch.tensor(clips, device=device)
        n = torch.tensor([self.n[c] for c in clips], device=device)
        f = torch.tensor([self.f[c] for c in clips], device=device)
        tokens, mask = self.padded(self.tokens, self.token_at[i], n)
        durations, _ = self.padded(self.durations, self.token_at[i], n)
        features, fmask = self.padded(self.features, self.frame_at[i], f)
        return tokens * mask, self.voice[i], n, durations * mask, features.float() * fmask[..., None]

    def batches(self, size, shuffle):
        """Clips of similar length together."""
        order = list(range(len(self.n)))
        if shuffle:
            random.shuffle(order)
        out = []
        for i in range(0, len(order), size * 50):
            part = sorted(order[i : i + size * 50], key=lambda c: self.f[c])
            out += [part[j : j + size] for j in range(0, len(part), size)]
        if shuffle:
            random.shuffle(out)
        return out


class Reading:
    """Sentences as letters, and the sound of each letter. 0: nothing to say about it (spaces and marks)."""

    def __init__(self, path):
        z = np.load(path)
        get = lambda k: torch.from_numpy(z[k].astype(np.int64)).to(device)
        self.letters, self.sounds, lengths = get("letters"), get("sounds"), get("lengths")
        self.at, self.n, self.count = torch.cat([lengths.new_zeros(1), lengths.cumsum(0)]), lengths.tolist(), int(z["sound_count"])

    def batches(self, size):
        while True:
            order = random.sample(range(len(self.n)), len(self.n))
            for i in range(0, len(order), size * 50):
                part = sorted(order[i : i + size * 50], key=lambda c: self.n[c])
                groups = [part[j : j + size] for j in range(0, len(part), size)]
                random.shuffle(groups)
                yield from groups

    def loss(self, clips):
        i = torch.tensor(clips, device=device)
        n = self.at[i + 1] - self.at[i]
        size = torch.arange(int(n.max()), device=device)[None]
        where, mask = (self.at[i][:, None] + size).clamp(max=len(self.letters) - 1), size < n[:, None]
        voice = torch.randint(0, 2, (len(clips),), device=device)
        encoded, _ = net.encode(self.letters[where] * mask, voice, n)
        return F.cross_entropy(sound(encoded).flatten(0, 1), (self.sounds[where] * mask).flatten(), ignore_index=0)


def losses(batch):
    tokens, voice, n, durations, features = batch
    made, log_dur, mask = net(tokens, voice, n, durations)
    m = mask.unsqueeze(-1).float()
    target = (features[:, : made.shape[1]] - net.f_mean) / net.f_std
    feature = (F.smooth_l1_loss(made, target, reduction="none") * m).sum() / (m.sum() * 24)
    real = (torch.arange(tokens.shape[1], device=device)[None] < n[:, None]).float()
    duration = (((log_dur - torch.log1p(durations.float())) ** 2) * real).sum() / real.sum()
    return feature, duration


train, val = Split(f"{a.data}/train.npz"), Split(f"{a.data}/validation.npz")
net = Reader(ReaderConfig(width=a.width, ff=2 * a.width)).to(device)
sample = train.features[torch.randperm(len(train.features), device=device)[:1000000]].float()
net.f_mean.copy_(sample.mean(0))
net.f_std.copy_(sample.std(0) + 1e-3)
reading = Reading(f"{a.data}/reading.npz")
sound = nn.Linear(a.width, reading.count).to(device)
if a.init:
    net.load_state_dict(torch.load(a.init, map_location=device, weights_only=True)["model"])
print(len(train.n), "clips,", sum(p.numel() for p in net.parameters()), "parameters", flush=True)
parameters = [*net.parameters(), *sound.parameters()]
optimizer = torch.optim.AdamW(parameters, lr=3e-3, betas=(0.9, 0.98), weight_decay=0.01, fused=True)
groups, t0 = reading.batches(64), time.time()
for step in range(1, a.reading + 1):
    for g in optimizer.param_groups:
        g["lr"] = 3e-3 * min(1, step / 300) * (0.5 + 0.5 * math.cos(math.pi * step / a.reading)) + 1e-5
    loss = reading.loss(next(groups))
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    nn.utils.clip_grad_norm_(parameters, 1.0)
    optimizer.step()
    if step % 1000 == 0 or step == a.reading:
        print(f"reading {step} loss {loss:.4f} {step / (time.time() - t0):.0f} it/s", flush=True)
optimizer = torch.optim.AdamW(parameters, lr=a.lr, betas=(0.9, 0.98), weight_decay=0.01, fused=True)
val_batches, groups = val.batches(16, False), reading.batches(48)
step, best, t0 = 0, 9.0, time.time()
while step < a.steps:
    for clips in train.batches(a.batch, True):
        lr = a.lr * min(1, (step + 1) / 200) * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * step / a.steps)))
        for g in optimizer.param_groups:
            g["lr"] = lr
        if step == a.steps - a.four_bit:
            best = 9.0  # from here on, only 4-bit scores count
        with FourBit(net, step >= a.steps - a.four_bit):
            feature, duration = losses(train.get(clips))
            optimizer.zero_grad(set_to_none=True)
            (feature + 0.1 * duration + a.reading_weight * reading.loss(next(groups))).backward()
        nn.utils.clip_grad_norm_(parameters, 1.0)
        optimizer.step()
        step += 1
        if step in (1, 10, 50) or step % 500 == 0:
            print(f"step {step} feature {feature:.4f} duration {duration:.4f} {step / (time.time() - t0):.0f} it/s", flush=True)
        if step % 2000 == 0 or step == a.steps:
            with torch.no_grad(), FourBit(net, step >= a.steps - a.four_bit):
                feature, duration = torch.tensor([[x.item() for x in losses(val.get(c))] for c in val_batches]).mean(0).tolist()
            score = feature + 0.1 * duration
            print(f"validation {step}: feature {feature:.4f} duration {duration:.4f} total {score:.4f}", flush=True)
            if score < best:
                best = score
                torch.save(dict(model=net.state_dict(), config=net.c.to_dict(), step=step), f"{a.out}/reader.pt")
        if step >= a.steps:
            break
print("done, best", round(best, 4))
