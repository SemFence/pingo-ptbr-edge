"""mede_lista.py lib.so [outdir]: same steps as small_tts_bench: warm-up, 3 runs of each text, medians of first audio and speed"""
import sys, time, statistics as st, wave, os; rss = lambda: int(open("/proc/self/statm").read().split()[1]) * 4096 / 1e6 if os.path.exists("/proc/self/statm") else 0
from pingo import Pingo, np; m0 = rss(); from mede_textos import T, W; t = Pingo(sys.argv[1]); m1 = rss()
for _ in t.stream(W): pass
F, R, A, D = [], [], [], 0
for k, s in T.items():
    f, r = [], []
    for _ in range(3):
        a = time.perf_counter(); first = None; c = []
        for x in t.stream(s):
            if first is None: first = time.perf_counter() - a
            c.append(x)
        e = time.perf_counter() - a; d = sum(map(len, c)) / t.HZ; f.append(first * 1e3); r.append(d / e)
    F.append(st.median(f)); R.append(st.median(r)); print(f"  {k}: {d:.2f} s, primeiro som {F[-1]:.3f} ms, {R[-1]:.0f}x")
    if len(sys.argv) > 2 and np:
        os.makedirs(sys.argv[2], exist_ok=True)
        for v in (0, 1):
            t.voz = v; y = np.concatenate(list(t.stream(s))); t.voz = 0
            with wave.open(f"{sys.argv[2]}/{k}_{'FM'[v]}.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes((y * 32767).astype("<i2").tobytes())
import resource; print(f"{os.path.basename(sys.argv[1])}: primeiro som {st.median(F):.3f} ms | {st.median(R):.0f}x | memoria do Python {m0:.1f} MB -> com o modelo {rss():.1f} MB (pico {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1000:.1f})")
