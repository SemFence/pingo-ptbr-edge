"""The training packs (see README.md in this folder), kept in GPU memory."""
import json
import os

import numpy as np
import torch

from vocoder import HOP


class Audio:
    """Features, refined pitch and waveform of one split, clip after clip."""

    def __init__(self, folder, device, fraction=1.0):
        self.meta = json.load(open(f"{folder}/meta.json"))
        self.meta = self.meta[: int(len(self.meta) * fraction)]  # a part of the clips, to fit the GPU
        frames = np.array([m[2] for m in self.meta])
        self.len, self.start = torch.tensor(frames), torch.tensor(np.concatenate([[0], np.cumsum(frames)[:-1]]))
        self.frames, self.device, self.folder = int(frames.sum()), device, folder
        self.features = torch.cat([self.read("real.f16", "<f2", 20), self.read("high.f16", "<f2", 4)], 1)
        self.pitch = self.read("pitch.f32", "<f4", 1)[:, 0]
        self.pcm = self.read("pcm24.s16", "<i2", HOP).reshape(-1)

    def read(self, name, kind, width):
        x = np.fromfile(os.path.join(self.folder, name), kind, count=self.frames * width)
        return torch.from_numpy(x.reshape(-1, width)).to(self.device)

    def wave(self, frames):
        """Audio of the frames (B, T) -> (B, T * HOP) in -1..1."""
        i = frames[:, :, None] * HOP + torch.arange(HOP, device=self.device)
        return self.pcm[i.reshape(len(frames), -1)].float() / 32768


class Text:
    """Letters and durations of one split, and where their audio starts in the pack."""

    def __init__(self, path):
        z = np.load(path)
        get = lambda k: torch.from_numpy(z[k].astype(np.int64))
        self.tokens, self.durations, self.voice, self.start = (get(k) for k in ("tokens", "durations", "voice", "start"))
        self.lengths, self.frames = get("lengths"), get("frames")
        self.token_at = torch.cat([torch.zeros(1).long(), self.lengths.cumsum(0)])
        self.frame_at = torch.cat([torch.zeros(1).long(), self.frames.cumsum(0)])
        self.features = torch.from_numpy(z["features"])

    def batch(self, clips):
        """-> padded letters and durations (B, L), voices, lengths."""
        n = self.lengths[clips]
        tokens = torch.zeros(len(clips), int(n.max()), dtype=torch.long)
        durations = tokens.clone()
        for row, i in enumerate(clips.tolist()):
            at = slice(self.token_at[i], self.token_at[i + 1])
            tokens[row, : n[row]], durations[row, : n[row]] = self.tokens[at], self.durations[at]
        return tokens, durations, self.voice[clips], n
