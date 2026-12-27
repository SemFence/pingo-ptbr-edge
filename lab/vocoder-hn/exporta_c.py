"""Pesos do vocoder hn -> c/hn_weights.h (int8 por linha).  python exporta_c.py pesos/ARQUIVO.pt c/hn_weights.h"""
import sys, numpy as np, torch
from hn import HN
c = torch.load(sys.argv[1], map_location="cpu"); m = HN(**c["cfg"]).net; m.load_state_dict(c["ema"]); g = c["cfg"]; out = []; size = 0


def arr(t, n, v, static=True):
    global size; v = np.asarray(v).reshape(-1); size += v.nbytes; out.append(f"static const {t} {n}[{len(v)}] = {{" + ",".join(str(int(x)) if t == "int8_t" else f"{float(x):.9g}f" if any(k in f"{float(x):.9g}" for k in ".e") else f"{float(x):.9g}.f" for x in v) + "};")


def q(n, w, b, scale=None):
    w = w.detach().numpy().reshape(w.shape[0], -1); s = np.maximum(np.abs(w).max(1), 1e-9) / 127; i = np.clip(np.rint(w / s[:, None]), -127, 127).astype(np.int8); k = 1 if scale is None else scale.detach().numpy().reshape(-1)
    arr("int8_t", n + "_w", i); arr("float", n + "_s", (s * k).astype(np.float32)); arr("float", n + "_b", (b.detach().numpy() * k).astype(np.float32))


out += ["/* Gerado por exporta_c.py. Pesos do vocoder hn, int8 por linha. */", "#pragma once", "#include <stdint.h>"] + [f"#define HN_{k} {v}" for k, v in dict(C=g["c"], E=g["e"], BLOCKS=g["blocks"], K=g["k"], HARM=g["harm"], NOISE=g["noise"], OUT=g["harm"] + g["noise"] + 5, PART=128).items()]
out.append("typedef struct { const int8_t *dw_w; const float *dw_s, *dw_b; const int8_t *up_w; const float *up_s, *up_b; const int8_t *down_w; const float *down_s, *down_b; } hn_block;\n#ifdef HN_IMPL")
arr("float", "hn_mean", m.mean.numpy()); arr("float", "hn_istd", (1 / m.std).numpy()); q("hn_inp", m.inp.weight.transpose(1, 2), m.inp.bias)
for k, b in enumerate(m.blocks): q(f"hn_b{k}_dw", b.dw.weight, b.dw.bias); q(f"hn_b{k}_up", b.up.weight, b.up.bias); q(f"hn_b{k}_down", b.down.weight, b.down.bias, b.scale)
q("hn_out", m.out.weight, m.out.bias); arr("float", "hn_phase", m.phase.detach().numpy())
out.append("static const hn_block hn_blocks[] = {" + ", ".join("{" + ", ".join(f"hn_b{k}_{l}_{t}" for l in ("dw", "up", "down") for t in "wsb") + "}" for k in range(g["blocks"])) + "};\n#endif")
open(sys.argv[2], "w").write("\n".join(out) + "\n"); print("pesos:", size, "bytes =", round(size / 1024, 1), "KiB")
