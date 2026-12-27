"""Builds the 24 kHz training set for the Chotu-style model from the semfence/ptbr-synthetic-speech parquet files.

For each clip: decode the 24 kHz audio, extract the 80 Hz features (chotu-tts data/features.py), convert the token durations of the
pingo alignment (10 ms frames) to 80 Hz frames and write one .npz per clip plus a manifest.

  python prep_features.py --parquet DIR --pack align_pack.pkl --out OUT --workers 10

Token ids: composite id = tok + 55 * stress + 110 * word_boundary_before, space tokens are dropped (they carry no duration).
"""
import argparse, glob, json, math, os, pickle, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "chotu-tts", "data"))
from features import HOP_80HZ, compute_log_energy_80hz, extract_80hz_features, n_frames_80hz  # noqa: E402

V = 55                  # pingo symbols
SPACE = 3
VOICES = {"F_s4": 0, "M_sm4": 1}


def composite_ids(tokens, stress):
    """tokens/stress (full pingo sequence) -> (kept indices, composite ids). Spaces are dropped and flag the next kept token."""
    keep, ids, flag = [], [], 0
    for i, (t, s) in enumerate(zip(tokens.tolist(), stress.tolist())):
        if t == 0:
            continue
        if t == SPACE:
            flag = 1
            continue
        ids.append(t + V * min(int(s), 1) + 2 * V * flag)
        keep.append(i); flag = 0
    return np.array(keep, dtype=np.int64), np.array(ids, dtype=np.int64)


def durations_80hz(dur10, keep, t10, t80):
    """Boundaries of the kept tokens in 80 Hz frames (strictly increasing, last == t80)."""
    e = np.cumsum(dur10.astype(np.float64))[keep]
    b = np.rint(e * (t80 / max(t10, 1))).astype(np.int64)
    n = len(b)
    if n > t80:
        raise ValueError("more tokens than frames")
    for i in range(n):
        lo = (b[i - 1] + 1) if i else 1
        if b[i] < lo:
            b[i] = lo
    b[-1] = t80
    for i in range(n - 2, -1, -1):
        if b[i] > b[i + 1] - 1:
            b[i] = b[i + 1] - 1
    d = np.diff(np.concatenate([[0], b]))
    assert d.min() >= 1 and d.sum() == t80
    return d


def work(task):
    cid, wav, meta, out = task
    try:
        t80 = n_frames_80hz(len(wav))
        keep, ids = composite_ids(meta["tokens"], meta["stress"])
        durs = durations_80hz(meta["dur10"], keep, meta["T10"], t80)
        feats = extract_80hz_features(wav, t80)
        le = compute_log_energy_80hz(wav, t80)
        for k, a in list(feats.items()) + [("energy", le)]:
            if a.shape[0] != t80 or not np.all(np.isfinite(a)):
                raise ValueError(f"bad {k}")
        wp = os.path.join(out, "wavs", cid + ".wav")
        sf.write(wp, wav, 24000, subtype="PCM_16")
        np.savez(os.path.join(out, "feats", cid + ".npz"), ids=ids, spk_id=np.int64(meta["voice"]), durs=durs,
                 mcep=feats["mcep"], bap=feats["bap"], log_f0=feats["log_f0"], voicing=feats["voicing"], energy=le)
        return cid, t80, float(le.sum()), float((le ** 2).sum()), None
    except Exception as e:  # noqa: BLE001
        return cid, 0, 0.0, 0.0, repr(e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parquet", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=10); ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    import pyarrow.parquet as pq
    pack = pickle.load(open(a.pack, "rb"))
    os.makedirs(os.path.join(a.out, "wavs"), exist_ok=True); os.makedirs(os.path.join(a.out, "feats"), exist_ok=True)
    files = sorted(glob.glob(os.path.join(a.parquet, "**", "*.parquet"), recursive=True))
    print(len(files), "parquet files", flush=True)

    def tasks():
        n = 0
        for f in files:
            pf = pq.ParquetFile(f)
            for rg in range(pf.num_row_groups):
                tb = pf.read_row_group(rg, columns=["id", "text", "audio"]).to_pylist()
                for r in tb:
                    cid = r["id"]
                    if cid not in pack:
                        continue
                    wav, sr = sf.read(__import__("io").BytesIO(r["audio"]["bytes"]), dtype="float32")
                    if wav.ndim > 1:
                        wav = wav.mean(-1)
                    assert sr == 24000, sr
                    meta = dict(pack[cid]); meta["text"] = r["text"]
                    yield cid, wav, meta, a.out
                    n += 1
                    if a.limit and n >= a.limit:
                        return

    t0 = time.time(); rows = []; s1 = s2 = 0.0; nfr = 0; bad = 0
    texts = {}; done = [0]

    def collect(res):
        nonlocal s1, s2, nfr, bad
        cid, t80, e1, e2, err = res
        done[0] += 1
        if err:
            bad += 1; print("FAIL", cid, err, flush=True); return
        m = pack[cid]
        rows.append(dict(id=cid, text=texts.pop(cid), audio_path=os.path.join(a.out, "wavs", cid + ".wav"),
                         feat_path=os.path.join(a.out, "feats", cid + ".npz"), spk_id=m["voice"], split=m["split"], n_frames=t80))
        if m["split"] == "train" or a.limit:
            s1 += e1; s2 += e2; nfr += t80
        if done[0] % 500 == 0:
            print(done[0], f"{time.time() - t0:.0f}s", flush=True)

    from collections import deque
    with ProcessPoolExecutor(a.workers) as ex:
        pending = deque()                      # bounded window: the waveforms are big, do not queue them all
        for t in tasks():
            texts[t[0]] = t[2]["text"]
            pending.append(ex.submit(work, t))
            if len(pending) >= a.workers * 3:
                collect(pending.popleft().result())
        while pending:
            collect(pending.popleft().result())
    mean = s1 / nfr; std = math.sqrt(max(s2 / nfr - mean * mean, 1e-8))
    print(f"energy mean {mean:.4f} std {std:.4f} | clips {len(rows)} bad {bad}", flush=True)
    for r in rows:   # second pass: z-score the energy
        z = dict(np.load(r["feat_path"]))
        z["energy"] = ((z["energy"] - mean) / std).astype(np.float32)
        np.savez(r["feat_path"], **z)
    for split in ("train", "validation", "test"):
        with open(os.path.join(a.out, f"manifest_{split}.jsonl"), "w", encoding="utf-8") as f:
            for r in rows:
                if r["split"] == split:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
    json.dump(dict(energy_mean=mean, energy_std=std, clips=len(rows)), open(os.path.join(a.out, "meta.json"), "w"))
    print("done", f"{time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
