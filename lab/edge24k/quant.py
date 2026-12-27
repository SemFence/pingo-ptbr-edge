"""Fake quantization (per-output-row symmetric, optional groups) and size accounting."""
import torch

def fq(w, bits, group=0):
    if bits >= 16: return w
    shp = w.shape; m = w.reshape(shp[0], -1)
    if group and m.shape[1] % group == 0:
        m = m.reshape(-1, group)
    q = 2 ** (bits - 1) - 1
    s = m.abs().amax(1, keepdim=True).clamp_min(1e-8) / q
    return ((m / s).round().clamp(-q, q) * s).reshape(shp)

def quantize_module(mod, bits, group=0):
    """Replaces weights of all >=2-D parameters in-place; returns size in bytes (weights packed + fp16 scales + fp16 other params)."""
    size = 0
    with torch.no_grad():
        for n, p in mod.named_parameters():
            if p.ndim >= 2 and bits < 16:
                p.copy_(fq(p, bits, group))
                rows = p.shape[0] * (p[0].numel() // group if group and p[0].numel() % group == 0 else 1)
                size += p.numel() * bits / 8 + rows * 2
            else:
                size += p.numel() * 2
    return size
