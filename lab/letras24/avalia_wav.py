"""avalia_wav.py DIR/<pair>/<voice 0|1>/NNN.wav ...: on the PC, same scoring as avalia.py for wavs made by the C library. Usage: avalia_wav.py DIR; writes DIR/<pair>/{F_s4,M_sm4}.jsonl and DIR/notas.tsv."""
import os, sys, glob; PASTA = os.path.abspath(sys.argv[1]); PARES = sorted(p for p in os.listdir(PASTA) if os.path.isdir(f"{PASTA}/{p}/0")); H = os.path.dirname(os.path.abspath(__file__)); src0 = open(H + "/avalia.py", encoding="utf-8").read(); sys.argv = ["avalia.py", "", ""]
exec(src0[:src0.index("for v in sys.argv[2]")]); import soundfile
for par in PARES:
    M, B = [], []
    for vi, vo in enumerate(("F_s4", "M_sm4")):
        Y = [soundfile.read(f"{PASTA}/{par}/{vi}/{i:03d}.wav", dtype="float32")[0] for i in range(len(texts))]; B.append(high(Y[::5])); Y = [resample_poly(y * min(1, .99 / max(1e-6, np.abs(y).max())), 2, 3).astype(np.float32) for y in Y]; T = []
        for i in range(0, len(Y), 10): T += transcribe(Y[i:i + 10])
        with ThreadPoolExecutor(3) as ex: M.append(np.array(list(ex.map(mos, [y for i, y in enumerate(Y) if i % 5 in (0, 2)]))))
        with open(f"{PASTA}/{par}/{vo}.jsonl", "w", encoding="utf-8") as f:
            for (k, t), y, h in zip(texts.items(), Y, T): f.write(json.dumps({"audio_filepath": k, "duration": len(y) / 16000, "time": 1, "text": t, "pred_text": h}, ensure_ascii=False) + "\n")
    open(PASTA + "/notas.tsv", "a").write(f"{par}\t0\t" + "\t".join(f"{m.mean():.3f}" for m in M) + "\t" + "\t".join(f"{x:.1f}" for b in B for x in b) + "\n"); print(par, flush=True)
