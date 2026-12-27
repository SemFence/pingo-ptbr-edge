"""The reader: phonemes -> 24 speech features (and 24 free "bridge" signals) every 10 ms.

The layout follows what PiVo-1.4M (empero-ai, Apache-2.0) describes in its technical report and ONNX graphs, written
again from scratch and made about ten times smaller:
  * text encoder: 6 separable convolutions (depthwise k=9, then a small feed-forward), no attention;
  * duration predictor: 2 depthwise-separable convolutions -> log(1 + frames) of each phoneme;
  * 4 signals per frame say where we are inside the phoneme;
  * decoder: 2 causal attention blocks that look back 64 frames, so audio can be streamed.
"""
import math
from dataclasses import asdict, dataclass

import torch
import torch.nn as nn
import torch.nn.functional as F

MAX_TOKEN_FRAMES = 200


@dataclass
class ReaderConfig:
    vocab: int = 130
    width: int = 48
    ff: int = 96
    text_layers: int = 6
    dur_width: int = 64
    feature_dim: int = 24
    voices: int = 2
    heads: int = 4
    kv_heads: int = 2
    decoder_layers: int = 2
    window: int = 64

    to_dict = asdict


class RMSNorm(nn.Module):
    def __init__(self, n, eps=1e-6):
        super().__init__()
        self.weight, self.eps = nn.Parameter(torch.ones(n)), eps

    def forward(self, x):
        return x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + self.eps) * self.weight


class TextBlock(nn.Module):
    """Depthwise convolution over the phonemes, then up, SiLU, down."""

    def __init__(self, width, ff, kernel=9):
        super().__init__()
        self.n = RMSNorm(width)
        self.dw = nn.Conv1d(width, width, kernel, padding=kernel // 2, groups=width, bias=False)
        self.up = nn.Linear(width, ff, bias=False)
        self.down = nn.Linear(ff, width, bias=False)

    def forward(self, x, keep):
        h = self.dw((self.n(x) * keep).transpose(1, 2)).transpose(1, 2)
        return x + self.down(F.silu(self.up(h)))


class DurationPredictor(nn.Module):
    def __init__(self, c):
        super().__init__()
        w = c.dur_width
        self.in_proj = nn.Linear(c.width, w)
        self.dw = nn.ModuleList([nn.Conv1d(w, w, 3, padding=1, groups=w) for _ in range(2)])
        self.pw = nn.ModuleList([nn.Conv1d(w, w, 1) for _ in range(2)])
        self.norms = nn.ModuleList([RMSNorm(w) for _ in range(2)])
        self.out = nn.Linear(w, 1)

    def forward(self, x, keep):
        h = F.silu(self.in_proj(x)) * keep
        for dw, pw, norm in zip(self.dw, self.pw, self.norms):
            h = (h + F.silu(pw(dw((norm(h) * keep).transpose(1, 2))).transpose(1, 2))) * keep
        return self.out(h).squeeze(-1)


def rope(x, pos):
    """Rotary positions. x: (B, heads, T, D)."""
    d = x.shape[-1] // 2
    inv = 1.0 / (10000 ** (torch.arange(d, device=x.device, dtype=torch.float32) / d))
    angle = pos.float()[:, None] * inv[None]
    cos, sin = angle.cos().to(x.dtype), angle.sin().to(x.dtype)
    a, b = x[..., :d], x[..., d:]
    return torch.cat((a * cos - b * sin, a * sin + b * cos), -1)


class Attention(nn.Module):
    """Causal attention over the last `window` frames, computed in blocks so memory grows with T and not T * T."""

    def __init__(self, c, use_rope):
        super().__init__()
        self.h, self.kv, self.hd, self.window, self.use_rope = c.heads, c.kv_heads, c.width // c.heads, c.window, use_rope
        self.q = nn.Linear(c.width, c.heads * self.hd, bias=False)
        self.k = nn.Linear(c.width, c.kv_heads * self.hd, bias=False)
        self.v = nn.Linear(c.width, c.kv_heads * self.hd, bias=False)
        self.o = nn.Linear(c.heads * self.hd, c.width, bias=False)

    def forward(self, x, mask):
        w = self.window
        b, t, _ = x.shape
        n = (t + w - 1) // w
        full = n * w
        split = lambda layer, heads: layer(x).view(b, t, heads, self.hd).transpose(1, 2)
        q, k, v = split(self.q, self.h), split(self.k, self.kv), split(self.v, self.kv)
        if self.use_rope:
            pos = torch.arange(t, device=x.device)
            q, k = rope(q, pos), rope(k, pos)
        k, v = (y.repeat_interleave(self.h // self.kv, 1) for y in (k, v))
        q = F.pad(q, (0, 0, 0, full - t)).view(b, self.h, n, w, self.hd)
        k, v = (F.pad(y, (0, 0, w, full - t)).unfold(2, 2 * w, w).transpose(-1, -2) for y in (k, v))
        i = torch.arange(w, device=x.device)[:, None]
        j = torch.arange(2 * w, device=x.device)[None] - w
        valid = F.pad(mask, (w, full - t)).unfold(1, 2 * w, w)[:, None, :, None]
        allowed = ((j <= i) & (j > i - w) & valid) | (j == i)  # the diagonal is always open: no row without a target
        y = F.scaled_dot_product_attention(q, k, v, attn_mask=allowed)
        return self.o(y.reshape(b, self.h, full, self.hd)[:, :, :t].transpose(1, 2).reshape(b, t, -1))


class GatedFFN(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.gate = nn.Linear(c.width, c.ff, bias=False)
        self.up = nn.Linear(c.width, c.ff, bias=False)
        self.down = nn.Linear(c.ff, c.width, bias=False)

    def forward(self, x):
        return self.down(F.silu(self.gate(x)) * self.up(x))


class DecoderBlock(nn.Module):
    def __init__(self, c, use_rope):
        super().__init__()
        self.norm1, self.norm2 = RMSNorm(c.width), RMSNorm(c.width)
        self.attention, self.ffn = Attention(c, use_rope), GatedFFN(c)

    def forward(self, x, mask):
        x = x + self.attention(self.norm1(x), mask)
        return x + self.ffn(self.norm2(x))


def expand(encoded, durations):
    """Repeats the encoding of each phoneme for its duration and adds the position signals.

    Returns the frames (B, F, width), the position signals (B, F, 4) and the mask of real frames (B, F).
    """
    total = durations.sum(1)
    ends = torch.cumsum(durations, 1)
    frames = torch.arange(int(total.max()), device=durations.device)
    index = (frames[None, :, None] >= ends[:, None, :]).sum(-1).clamp(max=durations.shape[1] - 1)
    mask = frames[None] < total[:, None]
    count = durations.gather(1, index).clamp(min=1).float()
    start = (ends - durations).gather(1, index).float()
    x = (frames[None].float() - start + 0.5) / count
    length = torch.log1p(count) / math.log1p(MAX_TOKEN_FRAMES)
    place = torch.stack((2 * x - 1, torch.sin(math.pi * x), torch.cos(math.pi * x), length), -1)
    out = encoded.gather(1, index.unsqueeze(-1).expand(-1, -1, encoded.shape[-1]))
    return out * mask.unsqueeze(-1), place * mask.unsqueeze(-1), mask


class Reader(nn.Module):
    def __init__(self, c: ReaderConfig):
        super().__init__()
        self.c = c
        self.tokens = nn.Embedding(c.vocab, c.width, padding_idx=0)
        self.voices = nn.Embedding(c.voices, c.width)
        self.stress = nn.Embedding(2, c.width)  # stress is part of the phoneme symbol now: only row 0 is used
        self.text_blocks = nn.ModuleList([TextBlock(c.width, c.ff) for _ in range(c.text_layers)])
        self.text_norm = RMSNorm(c.width)
        self.durations = DurationPredictor(c)
        self.phase = nn.Linear(4, c.width, bias=False)
        self.decoder = nn.ModuleList([DecoderBlock(c, use_rope=i == 0) for i in range(c.decoder_layers)])
        self.feature_norm = RMSNorm(c.width)
        self.head = nn.Linear(c.width, c.feature_dim, bias=False)
        self.register_buffer("f_mean", torch.zeros(c.feature_dim))  # the head predicts normalized features
        self.register_buffer("f_std", torch.ones(c.feature_dim))

    def encode(self, tokens, voice, lengths):
        """-> encoded phonemes (B, L, width) and log(1 + frames) of each one (B, L)."""
        keep = (torch.arange(tokens.shape[1], device=tokens.device)[None] < lengths[:, None]).unsqueeze(-1).float()
        x = (self.tokens(tokens) + self.stress.weight[0] + self.voices(voice)[:, None]) * keep
        for block in self.text_blocks:
            x = block(x, keep) * keep
        x = self.text_norm(x) * keep
        return x, self.durations(x, keep)

    def decode(self, expanded, place, mask):
        """-> normalized features (B, F, feature_dim)."""
        keep = mask.unsqueeze(-1).to(expanded.dtype)
        x = (expanded + self.phase(place)) * keep
        for block in self.decoder:
            x = block(x, mask) * keep
        return self.head(self.feature_norm(x))

    def forward(self, tokens, voice, lengths, durations):
        encoded, log_dur = self.encode(tokens, voice, lengths)
        frames, place, mask = expand(encoded, durations)
        return self.decode(frames, place, mask), log_dur, mask


def to_4bit(w):
    """Rounds each row to 15 levels, -7..7 times one scale."""
    flat = w.detach().flatten(1)
    scale = (flat.abs().amax(1).clamp(min=1e-9) / 7).view(-1, *[1] * (w.dim() - 1))
    return (w.detach() / scale).round().clamp(-7, 7) * scale


class FourBit:
    """Quantization-aware training: 4-bit weights for forward and backward, float weights for the update.

        with FourBit(model, active=True):
            loss = ...; loss.backward()
        optimizer.step()
    """

    def __init__(self, model, active=True):
        self.params = [p for p in model.parameters() if p.dim() > 1] if active else []

    def __enter__(self):
        self.kept = [p.data for p in self.params]
        for p in self.params:
            p.data = to_4bit(p)

    def __exit__(self, *_):
        for p, data in zip(self.params, self.kept):
            p.data = data


def load_reader(checkpoint):
    c = torch.load(checkpoint, map_location="cpu", weights_only=True)
    net = Reader(ReaderConfig(**c["config"]))
    net.load_state_dict(c["model"])
    return net
