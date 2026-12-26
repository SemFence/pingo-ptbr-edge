"""voz_<split>.npz (20 features) + hi.f16 -> voz24_<split>.npz (24 features); checks that the frames are the same ones."""
import json, numpy as np, sys
for s, d in (("validation", "val"), ("test", "test"), ("train", "train")):
    m = json.load(open(f"../pingo-hn/{d}/meta.json")); n = [x[2] for x in m]; off = dict(zip([x[0] for x in m], np.concatenate([[0], np.cumsum(n)[:-1]]))); real = np.memmap(f"../pingo-hn/{d}/real.f16", "<f2", "r").reshape(-1, 20); hi = np.fromfile(f"{d}/hi.f16", "<f2").reshape(-1, 4)
    z = np.load(f"voz_{s}.npz"); q = np.load(f"starts_{s}.npz"); st = np.array([off[i] for i in q["id"]]) + q["a0"]; ix = np.concatenate([np.arange(a, a + k) for a, k in zip(st, z["nf"])]); f = z["feats"]
    e = np.abs(real[ix[::50]].astype(np.float32) - f[::50].astype(np.float32)).max(); assert e < 1e-3, e
    np.savez(f"voz24_{s}.npz", **{k: z[k] for k in z.files if k != "feats"}, feats=np.concatenate([f, hi[ix]], 1), start=st); print(s, len(st), "clipes, diferenca maxima", e, flush=True)
