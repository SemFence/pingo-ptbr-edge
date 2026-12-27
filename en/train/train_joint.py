"""Step 6. Reader and vocoder together: phonemes -> audio, judged by the sound.

    python train_joint.py data runs/reader/reader.pt runs/vocoder/last.pt runs/joint --stop 1000

The reader gets 24 more outputs, the "bridge": signals with no fixed meaning that go straight to the vocoder, so the two
can agree on whatever the 24 speech features leave out. The vocoder starts by ignoring them (zero weights).
The reader keeps its 4-bit weights and still has to match the real features and durations.

The schedule is for 24,000 steps, but the released model is the one at step 1,000: longer runs scored lower for the
female voice. --stop ends the run there without changing the schedule.
"""
import argparse
import copy
import json
import math
import os
import time

import torch
import torch.nn.functional as F

from data import Audio, Text
from losses import Judges, spectra, spectral_distance
from reader import FourBit, Reader, ReaderConfig, expand
from vocoder import FEATURES, HOP, Vocoder

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("data")
ap.add_argument("reader")
ap.add_argument("vocoder")
ap.add_argument("out")
ap.add_argument("--bridge", type=int, default=24)
ap.add_argument("--steps", type=int, default=24000)
ap.add_argument("--stop", type=int, default=10**9)
ap.add_argument("--batch", type=int, default=16)
ap.add_argument("--frames", type=int, default=48)
ap.add_argument("--lr", type=float, default=7e-4)
ap.add_argument("--reader-lr", type=float, default=3e-4)
ap.add_argument("--spectral-weight", type=float, default=16.0)
ap.add_argument("--feature-weight", type=float, default=2.0)
ap.add_argument("--fraction", type=float, default=1 / 2, help="part of the training clips kept in GPU memory")
ap.add_argument("--every", type=int, default=500)
a = ap.parse_args()

device, EDGE = "cuda", 4
torch.backends.cuda.matmul.allow_tf32 = True
torch.backends.cudnn.benchmark = True
torch.manual_seed(0)
os.makedirs(a.out, exist_ok=True)
last = f"{a.out}/last.pt"


def widen(state, key, dim, fill):
    """Room for the bridge signals in a weight that was trained without them."""
    shape = list(state[key].shape)
    shape[dim] = a.bridge
    state[key] = torch.cat([state[key], fill(shape).to(state[key])], dim)


audio, text = Audio(f"{a.data}/train", device, a.fraction), Text(f"{a.data}/train.npz")
c = torch.load(a.reader, map_location="cpu", weights_only=True)
widen(c["model"], "head.weight", 0, lambda shape: torch.randn(shape) * 0.1)
widen(c["model"], "f_mean", 0, torch.zeros)
widen(c["model"], "f_std", 0, torch.ones)
reader = Reader(ReaderConfig(**dict(c["config"], feature_dim=FEATURES + a.bridge)))
reader.load_state_dict(c["model"])
reader.to(device)

c = torch.load(a.vocoder, map_location=device, weights_only=True)
widen(c["average"], "inp.weight", 1, torch.zeros)
widen(c["average"], "mean", 0, torch.zeros)
widen(c["average"], "std", 0, torch.ones)
model = Vocoder(**dict(c["config"], bridge=a.bridge)).to(device)
model.net.load_state_dict(c["average"])
judges = Judges().to(device)
judges.load_state_dict(c["judges"])
opt = torch.optim.AdamW(
    [dict(params=model.net.parameters(), share=1.0), dict(params=reader.parameters(), share=a.reader_lr / a.lr)],
    a.lr, betas=(0.8, 0.99), weight_decay=1e-3,
)
opt_judges = torch.optim.AdamW(judges.parameters(), 3e-4, betas=(0.8, 0.99))
opt_judges.load_state_dict(c["opt_judges"])
average, reader_average, step = copy.deepcopy(model.net), copy.deepcopy(reader), 0
parts_to_save = dict(net=model.net, average=average, reader=reader, reader_average=reader_average, judges=judges, opt=opt, opt_judges=opt_judges)
if os.path.exists(last):
    c = torch.load(last, map_location=device, weights_only=True)
    for name, part in parts_to_save.items():
        part.load_state_dict(c[name])
    step = c["step"]

T = a.frames + 2 * EDGE
usable = ((text.frames > T) & (text.frames < 900) & (text.start + text.frames <= audio.frames)).nonzero()[:, 0]
weight = (text.frames[usable] - T).float()
importance = torch.full((FEATURES,), 0.3, device=device)
importance[18:20] = 2.0  # pitch and voicing
print(model.net.config, sum(p.numel() for m in (reader, model.net) for p in m.parameters()), "parameters", flush=True)


def cut(x):
    return x[:, EDGE * HOP : -EDGE * HOP]


def batch():
    """Reads whole sentences, then keeps T frames of each. Also returns the feature and duration losses."""
    clips = usable[torch.multinomial(weight, 4 * a.batch, replacement=True)]
    clips = clips[torch.argsort(text.frames[clips])]  # similar lengths together
    j = int(torch.randint(0, 4, (1,))) * a.batch
    clips = clips[j : j + a.batch]
    tokens, durations, voice, n = text.batch(clips)
    room = torch.minimum(text.frames[clips], durations.sum(1)) - T
    start = (torch.rand(len(clips)) * room).long().clamp(min=0)
    frames = ((text.start[clips] + start)[:, None] + torch.arange(T)).to(device)
    tokens, durations, voice, n, start = (x.to(device) for x in (tokens, durations, voice, n, start))
    encoded, log_dur = reader.encode(tokens, voice, n)
    made = reader.decode(*expand(encoded, durations))
    window = (start[:, None] + torch.arange(T, device=device))[..., None].expand(-1, -1, made.shape[-1])
    made = made.gather(1, window)
    target = (audio.features[frames].float() - reader.f_mean[:FEATURES]) / reader.f_std[:FEATURES]
    feature = (F.smooth_l1_loss(made[..., :FEATURES], target, reduction="none") * importance).mean()
    real = (torch.arange(tokens.shape[1], device=device)[None] < n[:, None]).float()
    duration = (((log_dur - torch.log1p(durations.float())) ** 2) * real).sum() / real.sum()
    return made * reader.f_std + reader.f_mean, audio.pitch[frames], audio.wave(frames), feature, duration


t0, first, sums = time.time(), step, {}
while step < min(a.steps, a.stop):
    pace = min(1, (step + 1) / 200) * (0.5 * (1 + math.cos(math.pi * step / a.steps)) * 0.95 + 0.05)
    for o, lr in ((opt, a.lr), (opt_judges, 3e-4)):
        for g in o.param_groups:
            g["lr"] = lr * g.get("share", 1.0) * pace
    with FourBit(reader):
        features, pitch, real, feature, duration = batch()
        made, real = cut(model(features, pitch)), cut(real)
        made_spec, real_spec = spectra(made), spectra(real)
        distance = spectral_distance(made_spec, real_spec)
        judged = judges.update(opt_judges, made, made_spec, real, real_spec)
        judges.requires_grad_(False)
        adversarial, matching = judges.judge(made, made_spec, real, real_spec)
        judges.requires_grad_(True)
        loss = a.spectral_weight * distance + a.feature_weight * feature + 0.1 * duration + adversarial + 2 * matching
        opt.zero_grad()
        loss.backward()
    norm = torch.nn.utils.clip_grad_norm_(model.net.parameters(), 20)
    torch.nn.utils.clip_grad_norm_(reader.parameters(), 5)
    if torch.isfinite(norm):
        opt.step()
    step += 1
    with torch.no_grad():
        for slow, fast in ((average, model.net), (reader_average, reader)):
            for p, q in zip(slow.parameters(), fast.parameters()):
                p.lerp_(q, 1 / min(1000, step + 1))
    parts = dict(spectral=distance, feature=feature, duration=duration, judges=judged, adversarial=adversarial, matching=matching)
    for k, v in parts.items():
        sums[k] = sums.get(k, 0) + v.detach()
    if step % a.every == 0 or step == min(a.steps, a.stop) or step - first == 50:
        n = (step - first - 1) % a.every + 1
        minutes = (time.time() - t0) / 60
        print(json.dumps(dict(step=step, **{k: round(float(v) / n, 3) for k, v in sums.items()}, minutes=round(minutes, 1))), flush=True)
        if step % a.every == 0:
            sums = {}
        state = {k: v.state_dict() for k, v in parts_to_save.items()}
        torch.save(dict(config=model.net.config, reader_config=reader.c.to_dict(), step=step, **state), last + ".tmp")
        os.replace(last + ".tmp", last)
