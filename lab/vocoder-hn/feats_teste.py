"""Features das 200 frases de teste (MiniMax pt), já divididas em pedaços: acústico do edge em tudo, acústico original nas 12 primeiras de cada voz.
  python feats_teste.py PEDACOS.i32 SAIDA.npz"""
import sys, numpy as np
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R / "release/edge/python"), str(R / "pingo")]
import mlx.core as mx; mx.set_default_device(mx.cpu)
import pingo_mlx as big
from pingo_edge.acoustic_mlx_edge import AcousticMLX
orig, edge = big.load(str(R / "weights/w64"))[0], AcousticMLX(); d = np.fromfile(sys.argv[1], "<i4"); k = 0; cnt = [0, 0]; out = {}
while k < len(d):
    n, v = int(d[k]), int(d[k + 1]); k += 2; name = f"{('F_s4', 'M_sm4')[v]}_{cnt[v]:03d}"
    for j in range(n):
        L = int(d[k]); ids, st, mk = d[k + 1:k + 1 + L].tolist(), d[k + 1 + L:k + 1 + 2 * L].tolist(), d[k + 1 + 2 * L:k + 1 + 3 * L].astype(bool); k += 1 + 3 * L
        out[f"edge/{name}/{j}"] = np.asarray(edge.features(ids, st, v, 1.0, mk)[0], np.float32)
        if cnt[v] < 12 and j == 0: out[f"original/{name}/0"] = np.asarray(big.acoustic_features(orig, ids, st, v, 1.0, mk)[0], np.float32)
    cnt[v] += 1
np.savez(sys.argv[2], **out); print(cnt, len(out), "trechos", round(sum(len(x) for k, x in out.items() if k[0] == "e") / 100), "s")
