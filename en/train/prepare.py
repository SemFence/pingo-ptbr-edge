"""Step 1. tiny-voca (English, CC BY 4.0) -> the packs used by the next steps.

    python prepare.py TINY_VOCA_DIR data --fargan-demo PATH/fargan_demo [--jobs 6]

TINY_VOCA_DIR is a download of https://huggingface.co/datasets/n4ze3m/tiny-voca. fargan_demo comes from Opus
(https://gitlab.xiph.org/xiph/opus, folder dnn, BSD-3-Clause) and extracts the first 20 features: 18 cepstral bands,
pitch and voicing. The other 4 are the energies of 8-9, 9-10, 10-11 and 11-12 kHz.

One token is a phoneme with its stress. Durations come in frames of 256 samples (10.67 ms) and leave in frames of 240.
Writes data/symbols.json, data/{train,validation,test}.npz and data/<split>/{meta.json,pcm24.s16,real.f16,high.f16}.
"""
import argparse
import collections
import glob
import io
import json
import os
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import numpy as np
import pyarrow.parquet as pq
import soundfile as sf
from scipy.signal import resample_poly

EDGE = 5  # frames of silence kept at each end of a clip
VOICES = {"F2": 0, "M2": 1}
WINDOW = np.hanning(481)[:480].astype(np.float32)
FREQS = np.fft.rfftfreq(512, 1 / 24000)
HIGH = [(FREQS >= a) & (FREQS < a + 1000) for a in (8000, 9000, 10000, 11000)]


def features(raw, fargan_demo):
    x, rate = sf.read(io.BytesIO(raw), dtype="float32")
    assert rate == 24000 and x.ndim == 1
    with tempfile.TemporaryDirectory() as d:
        (np.clip(resample_poly(x, 2, 3), -1, 1) * 32767).round().astype("<i2").tofile(d + "/pcm16")
        subprocess.run([fargan_demo, "-features", d + "/pcm16", d + "/out"], check=True, capture_output=True)
        low = np.fromfile(d + "/out", "<f4").reshape(-1, 20)
    n = len(low)
    pcm = (np.clip(x, -1, 1) * 32767).round().astype("<i2")
    pcm = np.pad(pcm, (120, max(0, n * 240 - 120 - len(pcm))))[: n * 240]
    z = np.pad(x, (240, max(0, n * 240 + 240 - len(x))))
    power = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(z, 480)[::240][:n] * WINDOW, 512)) ** 2
    high = np.stack([np.log10(power[:, b].mean(1) + 1e-6) for b in HIGH], 1)
    assert len(high) == n and len(pcm) == n * 240
    return low.astype("<f2"), high.astype("<f2"), pcm.astype("<i2")


def row_group(job, wanted, fargan_demo):
    path, group = job
    t = pq.ParquetFile(path).read_row_group(group, columns=["id", "audio"])
    rows = zip(t["id"].to_pylist(), t["audio"].to_pylist())
    return [(i, *features(a["bytes"], fargan_demo)) for i, a in rows if i in wanted]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("out")
    ap.add_argument("--fargan-demo", required=True)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--limit", type=int, help="only this many parts of each split, for a quick test")
    a = ap.parse_args()

    notes = {s: [json.loads(l) for l in open(f"{a.source}/annotations/v4/{s}.jsonl")] for s in ("train", "validation", "test")}
    seen = {(p, k) for r in notes["train"] for p, k in zip(r["symbols"].split(" "), r["stress"])}
    symbols = ["<pad>"] + [f"{p}|{k}" for p, k in sorted(seen)]
    ids = {s: i for i, s in enumerate(symbols)}
    os.makedirs(a.out, exist_ok=True)
    json.dump(symbols, open(f"{a.out}/symbols.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(len(symbols), "symbols", flush=True)

    with ProcessPoolExecutor(a.jobs) as pool:
        for split, rows in notes.items():
            rows = {r["id"]: r for r in rows}
            files = sorted(glob.glob(f"{a.source}/data/{split}-*.parquet"))
            if split == "train":
                files += sorted(glob.glob(f"{a.source}/batch2/data/train-*.parquet"))
            jobs = [(f, g) for f in files for g in range(pq.ParquetFile(f).num_row_groups)][: a.limit]
            folder = f"{a.out}/{split}"
            os.makedirs(folder, exist_ok=True)
            meta, offset, skipped = [], 0, collections.Counter()
            text = collections.defaultdict(list)
            work = partial(row_group, wanted=set(rows), fargan_demo=a.fargan_demo)
            with open(f"{folder}/pcm24.s16", "wb") as fp, open(f"{folder}/real.f16", "wb") as fl, open(f"{folder}/high.f16", "wb") as fh:
                for clips in pool.map(work, jobs):
                    for name, low, high, pcm in clips:
                        r, n, start = rows[name], len(low), offset
                        voice = VOICES[r["speaker"]]
                        fp.write(pcm.tobytes()), fl.write(low.tobytes()), fh.write(high.tobytes())
                        meta.append([name, voice, n])
                        offset += n
                        ends = np.concatenate([[0], np.cumsum(r["durations"])]) * 256 / 240
                        durations = np.diff(np.minimum(np.rint(ends).astype(int), n))
                        tokens = [ids.get(f"{p}|{k}") for p, k in zip(r["symbols"].split(" "), r["stress"])]
                        if None in tokens:
                            skipped["unknown symbol"] += 1
                            continue
                        cut = max(0, durations[0] - EDGE)
                        durations[0] -= cut
                        durations[-1] = min(durations[-1], EDGE)
                        if durations.max() > 200 or len(durations) > 255:
                            skipped["too long"] += 1
                            continue
                        total = int(durations.sum())
                        text["features"].append(np.concatenate([low, high], 1)[cut : cut + total])
                        text["tokens"].append(np.array(tokens, np.int16))
                        text["durations"].append(durations.astype(np.int16))
                        text["lengths"].append([len(tokens)])
                        text["frames"].append([total])
                        text["voice"].append([voice])
                        text["start"].append([start + cut])
            json.dump(meta, open(f"{folder}/meta.json", "w"))
            np.savez(f"{a.out}/{split}.npz", **{k: np.concatenate(v) for k, v in text.items()})
            print(split, len(meta), "clips,", round(offset / 360000, 2), "hours, without text:", dict(skipped), flush=True)


if __name__ == "__main__":
    main()
