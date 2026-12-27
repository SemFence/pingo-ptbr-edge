"""Step 5. Trains the vocoder: features -> audio.

    python train_vocoder.py data runs/vocoder

The first 2,000 steps use only the spectral distance; then the discriminators join. One clip in five has its real
features, the others come from the readers of step 4.
"""
import argparse
import copy
import json
import math
import os
import time

import torch

from data import Audio
from losses import Judges, spectra, spectral_distance
from vocoder import FEATURES, HOP, Vocoder

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("data")
ap.add_argument("out")
ap.add_argument("--channels", type=int, default=64)
ap.add_argument("--expand", type=int, default=128)
ap.add_argument("--blocks", type=int, default=4)
ap.add_argument("--steps", type=int, default=20000)
ap.add_argument("--warmup", type=int, default=2000, help="steps with the spectral distance only")
ap.add_argument("--batch", type=int, default=16)
ap.add_argument("--frames", type=int, default=48)
ap.add_argument("--lr", type=float, default=1e-3)
ap.add_argument("--spectral-weight", type=float, default=16.0)
ap.add_argument("--fraction", type=float, default=1 / 3, help="part of the training clips kept in GPU memory")
ap.add_argument("--every", type=int, default=500)
a = ap.parse_args()

device, EDGE = "cuda", 4  # EDGE: frames made at each side and not judged
torch.backends.cuda.matmul.allow_tf32 = True
torch.backends.cudnn.benchmark = True
torch.manual_seed(0)
os.makedirs(a.out, exist_ok=True)
last = f"{a.out}/last.pt"

audio = Audio(f"{a.data}/train", device, a.fraction)
predicted = [audio.read(f"predicted{w}.f16", "<f2", FEATURES) for w in (48, 96)]
model = Vocoder(c=a.channels, e=a.expand, blocks=a.blocks).to(device)
sample = audio.features[::50].float()
model.net.mean.copy_(sample.mean(0)[:, None])
model.net.std.copy_(sample.std(0)[:, None])
judges = Judges().to(device)
opt = torch.optim.AdamW(model.net.parameters(), a.lr, betas=(0.8, 0.99), weight_decay=1e-3)
opt_judges = torch.optim.AdamW(judges.parameters(), 3e-4, betas=(0.8, 0.99))
average, step = copy.deepcopy(model.net), 0  # a moving average of the weights is what gets released
if os.path.exists(last):
    c = torch.load(last, map_location=device, weights_only=True)
    for name, part in dict(net=model.net, average=average, judges=judges, opt=opt, opt_judges=opt_judges).items():
        part.load_state_dict(c[name])
    step = c["step"]

T = a.frames + 2 * EDGE
usable = torch.tensor([i for i, m in enumerate(audio.meta) if m[2] > T])
weight = (audio.len[usable] - T).float()
print(model.net.config, sum(p.numel() for p in model.net.parameters()), "parameters,", round(audio.frames / 360000, 1), "hours", flush=True)


def cut(x):
    return x[:, EDGE * HOP : -EDGE * HOP]


def batch():
    clips = usable[torch.multinomial(weight, a.batch, replacement=True)]
    start = audio.start[clips] + (torch.rand(a.batch) * (audio.len[clips] - T)).long()
    frames = (start[:, None] + torch.arange(T)).to(device)
    features = audio.features[frames].float()
    pick = torch.randint(0, 10, (a.batch,)).to(device)[:, None, None]  # 0, 1: real features
    for j, p in enumerate(predicted):
        features = torch.where((pick >= 2) & (pick % 2 == j), p[frames].float(), features)
    return features, audio.pitch[frames], audio.wave(frames)


t0, first, sums = time.time(), step, {}
while step < a.steps:
    pace = min(1, (step + 1) / 200) * (0.5 * (1 + math.cos(math.pi * step / a.steps)) * 0.95 + 0.05)
    for o, lr in ((opt, a.lr), (opt_judges, 3e-4)):
        for g in o.param_groups:
            g["lr"] = lr * pace
    features, pitch, real = batch()
    made, real = cut(model(features, pitch)), cut(real)
    made_spec, real_spec = spectra(made), spectra(real)
    distance = spectral_distance(made_spec, real_spec)
    loss, parts = a.spectral_weight * distance, dict(spectral=distance)
    if step >= a.warmup:
        parts["judges"] = judges.update(opt_judges, made, made_spec, real, real_spec)
        judges.requires_grad_(False)
        parts["adversarial"], parts["matching"] = judges.judge(made, made_spec, real, real_spec)
        judges.requires_grad_(True)
        loss = loss + parts["adversarial"] + 2 * parts["matching"]
    opt.zero_grad()
    loss.backward()
    if torch.isfinite(torch.nn.utils.clip_grad_norm_(model.net.parameters(), 20)):
        opt.step()
    step += 1
    with torch.no_grad():
        for p, q in zip(average.parameters(), model.net.parameters()):
            p.lerp_(q, 1 / min(1000, step + 1))
    for k, v in parts.items():
        sums[k] = sums.get(k, 0) + v.detach()
    if step % a.every == 0 or step == a.steps or step - first == 50:
        n = (step - first - 1) % a.every + 1
        minutes = (time.time() - t0) / 60
        print(json.dumps(dict(step=step, **{k: round(float(v) / n, 3) for k, v in sums.items()}, minutes=round(minutes, 1))), flush=True)
        if step % a.every == 0:
            sums = {}
        state = dict(net=model.net, average=average, judges=judges, opt=opt, opt_judges=opt_judges)
        torch.save(dict(config=model.net.config, step=step, **{k: v.state_dict() for k, v in state.items()}), last + ".tmp")
        os.replace(last + ".tmp", last)
