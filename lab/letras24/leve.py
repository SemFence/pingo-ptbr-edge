"""Acoustic model with a choice of text encoder: "atual" (attention + conv, as published) or "sep" (separable convs only). 4-bit helpers for training."""
import types, torch, torch.nn as nn, torch.nn.functional as F
from model import Acoustic, Config, RMSNorm, ConvBlock, rope
class Sep(ConvBlock):                                   # ConvBlock subclass so Acoustic.encode calls it with (x, keep)
    def __init__(s, w, ff, k=9): nn.Module.__init__(s); s.n = RMSNorm(w); s.dw = nn.Conv1d(w, w, k, padding=k // 2, groups=w, bias=False); s.up = nn.Linear(w, ff, bias=False); s.down = nn.Linear(ff, w, bias=False)
    def forward(s, x, keep): h = s.dw((s.n(x) * keep).transpose(1, 2)).transpose(1, 2); return x + s.down(F.silu(s.up(h)))
def window_attn(s, x, fmask, w):
    """Same result as causal attention over the last w frames, computed in blocks of w (memory grows with T, not T*T)."""
    b, t, _ = x.shape; n = (t + w - 1) // w; T = n * w; pos = torch.arange(t, device=x.device); f = lambda l, h: l(x).view(b, t, h, s.hd).transpose(1, 2); q, k, v = f(s.q, s.h), f(s.k, s.kv), f(s.v, s.kv)
    if s.use_rope: q, k = rope(q, pos), rope(k, pos)
    r = s.h // s.kv; k, v = k.repeat_interleave(r, 1), v.repeat_interleave(r, 1); q = F.pad(q, (0, 0, 0, T - t)).view(b, s.h, n, w, s.hd)
    g = lambda y: F.pad(y, (0, 0, w, T - t)).unfold(2, 2 * w, w).transpose(-1, -2); k, v = g(k), g(v); i = torch.arange(w, device=x.device); j = torch.arange(2 * w, device=x.device) - w; near = (j[None] <= i[:, None]) & (j[None] > i[:, None] - w)
    ok = F.pad(fmask, (w, T - t)).unfold(1, 2 * w, w)[:, None, :, None]; m = (near & ok) | (j[None] == i[:, None]); y = F.scaled_dot_product_attention(q, k, v, attn_mask=m); return s.o(y.reshape(b, s.h, T, s.hd)[:, :, :t].transpose(1, 2).reshape(b, t, -1))
def fast_decode(net, expanded, phase, fmask):
    x = expanded + net.phase(phase); f = fmask.unsqueeze(-1).to(x.dtype); x = x * f
    for b in net.decoder: x = x + window_attn(b.attention, b.norm1(x), fmask, net.c.window); x = (x + b.ffn(b.norm2(x))) * f
    return net.head(net.feature_norm(x))
def build(cfg):
    c = dict(cfg); enc = c.pop("enc", "atual"); net = Acoustic(Config(**c))
    if enc == "sep": net.text_blocks = nn.ModuleList([Sep(c["width"], c["ff"]) for _ in range(c["text_layers"])])
    net.slow_decode = net.decode; net.decode = types.MethodType(fast_decode, net)
    return net
def q4(w): f = w.detach().flatten(1); s = (f.abs().amax(1).clamp(min=1e-9) / 7).view(-1, *[1] * (w.dim() - 1)); return (w.detach() / s).round().clamp(-7, 7) * s
def q4_on(net):                                         # weights become 4-bit for forward/backward; q4_off restores the float copy (straight-through)
    keep = [(p, p.data) for p in net.parameters() if p.dim() > 1]
    for p, d in keep: p.data = q4(p)
    return keep
def q4_off(keep):
    for p, d in keep or []: p.data = d
