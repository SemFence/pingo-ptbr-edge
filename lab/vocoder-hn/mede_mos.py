"""DNSMOS (1 a 5): voz, fundo, geral e p808.  python mede_mos.py ROTULO=GLOB ..."""
import glob, sys, numpy as np, soundfile as sf
from concurrent.futures import ThreadPoolExecutor
from speechmos import dnsmos


def one(p): x, sr = sf.read(p); assert sr == 16000; r = dnsmos.run(np.clip(x * 0.6 / np.abs(x).max(), -1, 1), 16000); return [r[k] for k in ("sig_mos", "bak_mos", "ovrl_mos", "p808_mos")]


print(f"{'DNSMOS':26s}  n | voz   fundo geral        p808")
with ThreadPoolExecutor(6) as ex:
    for g in sys.argv[1:]:
        n, q = g.split("=", 1); r = np.array(list(ex.map(one, sorted(glob.glob(q))))); m = r.mean(0); e = r.std(0) / len(r) ** .5; print(f"{n:26s} {len(r):3d} | {m[0]:.2f}  {m[1]:.2f}  {m[2]:.2f}+-{e[2]:.2f}  {m[3]:.2f}+-{e[3]:.2f}", flush=True)
