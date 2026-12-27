"""Features por clipe: as REAIS (extraídas do áudio) e as PREVISTAS pelo acústico do edge (4 bits), com as durações do alinhamento.
  python pack_feats.py SPLIT SAIDA [--jobs 6] [--ids lista.txt]   -> SAIDA/meta.json, real.f16, pred.f16 (T,20)"""
import argparse, json, os, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; PREP = Path.home() / "Projects/fun/pivo-ptbr/data/prep"


def work(job):
    split, ids = job
    sys.path.insert(0, str(HERE.parent / "release/edge/python"))
    import mlx.core as mx; mx.set_default_device(mx.cpu)
    from pingo_edge.acoustic_mlx_edge import AcousticMLX; from pingo_edge import acoustic_mlx as A
    m = AcousticMLX().model; out = []
    for i in ids:
        z = np.load(PREP / split / f"{i}.npz"); f = z["features"]; d = z["durations"].astype(np.int64); v = int(z["voice"])
        enc, _ = m.encode(mx.array([z["tokens"].astype(np.int64).tolist()]), mx.array([z["stress"].astype(np.int64).tolist()]), mx.array([v]))
        idx, ph = A.phase_features(d, m.c["max_token_frames"])
        p = np.asarray(m.decode(enc[0][mx.array(idx)][None], mx.array(ph)[None])[0] * m.f_std + m.f_mean, np.float32)
        n = min(len(p), len(f)); out.append((i, v, f[:n].astype("<f2"), p[:n].astype("<f2")))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("split"); ap.add_argument("out"); ap.add_argument("--jobs", type=int, default=6); ap.add_argument("--ids"); a = ap.parse_args()
    ids = [json.loads(l)["id"] for l in open(PREP / f"{a.split}.jsonl")]
    if a.ids: want = set(open(a.ids).read().split()); ids = [i for i in ids if i in want]
    os.makedirs(a.out, exist_ok=True); parts = [(a.split, ids[k:k + 100]) for k in range(0, len(ids), 100)]; meta = []
    with ProcessPoolExecutor(a.jobs) as ex, open(f"{a.out}/real.f16", "wb") as r, open(f"{a.out}/pred.f16", "wb") as p:
        for part in ex.map(work, parts):
            for i, v, f, q in part: meta.append([i, v, len(f)]); r.write(f.tobytes()); p.write(q.tobytes())
    json.dump(meta, open(f"{a.out}/meta.json", "w")); print(a.split, len(meta), "clipes", round(sum(x[2] for x in meta) / 360000, 2), "h")
