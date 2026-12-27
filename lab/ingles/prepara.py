"""tiny-voca (English, CC BY 4.0) -> packs for the vocoder and the acoustic model. Runs on the Mac (needs fargan_demo).
  python prepara.py [--limite N] [--jobs 6]   -> pacote/<split>/{meta.json,pcm24.s16,real.f16,hi.f16}, pacote/voz24_<split>.npz, pacote/simbolos.json
Token = phoneme + stress. Durations come in 256-sample frames (10.67 ms) and leave in 240-sample frames (10 ms)."""
import argparse, collections, glob, io, json, os, subprocess, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
import numpy as np, soundfile as sf, pyarrow.parquet as pq
from scipy.signal import resample_poly
H = os.path.dirname(os.path.abspath(__file__)); DUMP = os.path.expanduser("~/Projects/fun/pivo-ptbr/bin/fargan_demo"); EDGE = 5; VOZ = {"F2": 0, "M2": 1}
win = np.hanning(481)[:480].astype(np.float32); fq = np.fft.rfftfreq(512, 1 / 24000); B = [(fq >= a) & (fq < a + 1000) for a in (8000, 9000, 10000, 11000)]
def clip(raw):
    x, sr = sf.read(io.BytesIO(raw), dtype="float32"); assert sr == 24000 and x.ndim == 1
    with tempfile.TemporaryDirectory() as d:
        (np.clip(resample_poly(x, 2, 3), -1, 1) * 32767).round().astype("<i2").tofile(d + "/a"); subprocess.run([DUMP, "-features", d + "/a", d + "/b"], check=True, capture_output=True); f = np.fromfile(d + "/b", "<f4").reshape(-1, 20)
    n = len(f); s = (np.clip(x, -1, 1) * 32767).round().astype("<i2"); y = np.pad(s, (120, max(0, n * 240 - 120 - len(s))))[:n * 240]; z = np.pad(x, (240, max(0, n * 240 + 240 - len(x))))
    P = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(z, 480)[::240][:n] * win, 512)) ** 2; h = np.stack([np.log10(P[:, b].mean(1) + 1e-6) for b in B], 1); assert len(h) == n and len(y) == n * 240
    return f.astype("<f2"), h.astype("<f2"), y.astype("<i2")
def part(job):
    f, g, want = job; t = pq.ParquetFile(f).read_row_group(g, columns=["id", "audio"]); return [(i, *clip(a["bytes"])) for i, a in zip(t["id"].to_pylist(), t["audio"].to_pylist()) if i in want]
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--limite", type=int); ap.add_argument("--jobs", type=int, default=6); a = ap.parse_args(); O = H + "/pacote"; os.makedirs(O, exist_ok=True)
    an = {s: [json.loads(l) for l in open(f"{H}/dados/annotations/v4/{s}.jsonl")] for s in ("train", "validation", "test")}
    cnt = collections.Counter((p, k) for r in an["train"] for p, k in zip(r["symbols"].split(" "), r["stress"])); sym = ["<pad>"] + [f"{p}|{k}" for p, k in sorted(cnt)]; sid = {c: i for i, c in enumerate(sym)}; assert len(sym) < 256
    json.dump(dict(simbolos=sym, usos={f"{p}|{k}": n for (p, k), n in cnt.items()}), open(O + "/simbolos.json", "w"), ensure_ascii=False, indent=0); print("simbolos", len(sym), flush=True)
    with ProcessPoolExecutor(a.jobs) as ex:
        for s, d in (("validation", "val"), ("test", "test"), ("train", "train")):
            R = {r["id"]: r for r in an[s]}; fs = sorted(glob.glob(f"{H}/dados/data/{s}-*.parquet")) + (sorted(glob.glob(f"{H}/dados/batch2/data/train-*.parquet")) if s == "train" else []); jobs = [(f, g, set(R)) for f in fs for g in range(pq.ParquetFile(f).num_row_groups)]; jobs = jobs[:a.limite] if a.limite else jobs
            os.makedirs(f"{O}/{d}", exist_ok=True); meta, T, U, F, V, st, info, off, bad = [], [], [], [], [], [], [], 0, collections.Counter()
            with open(f"{O}/{d}/pcm24.s16", "wb") as fp, open(f"{O}/{d}/real.f16", "wb") as fr, open(f"{O}/{d}/hi.f16", "wb") as fh:
                for k, res in enumerate(ex.map(part, jobs)):
                    for i, f, h, y in res:
                        r = R[i]; n = len(f); fp.write(y.tobytes()); fr.write(f.tobytes()); fh.write(h.tobytes()); meta.append([i, VOZ[r["speaker"]], n]); o = off; off += n
                        c = np.minimum(np.rint(np.concatenate([[0], np.cumsum(r["durations"])]) * 256 / 240).astype(int), n); u = np.diff(c); q = [sid.get(f"{p}|{z}") for p, z in zip(r["symbols"].split(" "), r["stress"])]
                        if None in q: bad["simbolo novo"] += 1; continue
                        a0 = max(0, u[0] - EDGE); u[0] -= a0; u[-1] = min(u[-1], EDGE)
                        if u.max() > 200 or len(u) > 255: bad["longo"] += 1; continue
                        m = int(u.sum()); T.append(np.array(q, np.int16)); U.append(u.astype(np.int16)); F.append(np.concatenate([f, h], 1)[a0:a0 + m]); V.append(VOZ[r["speaker"]]); st.append(o + a0); info.append([i, VOZ[r["speaker"]], r["text"]]); assert len(F[-1]) == m
                    if k % 25 == 0: print(s, k + 1, "de", len(jobs), flush=True)
            json.dump(meta, open(f"{O}/{d}/meta.json", "w")); json.dump(info, open(f"{O}/voz_{s}.json", "w"), ensure_ascii=False)
            np.savez(f"{O}/voz24_{s}.npz", feats=np.concatenate(F), nf=np.array([len(f) for f in F]), l_tok=np.concatenate(T), l_dur=np.concatenate(U), l_n=np.array([len(t) for t in T]), voice=np.array(V), start=np.array(st)); print(s, len(meta), "clipes", len(T), "com texto", round(off / 360000, 2), "h", dict(bad), flush=True)
