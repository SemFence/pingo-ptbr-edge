"""avalia_wavs.py TEXTS.txt DIR [DIR...]: transcribes ready wavs (sorted by name; one text per line) and scores DNSMOS -> DIR.jsonl. Even = F, odd = M"""
import json, os, sys, glob, numpy as np; A = sys.argv[1:]; H = r"C:\Users\voce\jobs\pingo-24k"; AQUI = os.path.dirname(os.path.abspath(__file__)); s = open(H + "/avalia.py", encoding="utf-8").read(); s = s[:s.index("for v in sys.argv[2]")].replace("os.path.dirname(os.path.abspath(__file__))", repr(H)).replace("exec(src) ", 'src = src.replace("<|pt|>", "<|en|>"); exec(src) '); assert "<|en|>" in s
sys.argv = ["x", "", ""]; exec(s); os.chdir(AQUI); import wave
txt = [l.rstrip("\n") for l in open(A[0], encoding="utf-8")]
for d in A[1:]:
    Y = []
    for f in sorted(glob.glob(d + "/*.wav")):
        with wave.open(f) as w: y = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
        Y.append(resample_poly(y * min(1, .99 / max(1e-6, np.abs(y).max())), 2, 3).astype(np.float32))
    assert len(Y) == len(txt), (len(Y), len(txt)); T = [t for i in range(0, len(Y), 10) for t in transcribe(Y[i:i + 10])]
    with ThreadPoolExecutor(4) as ex: M = np.array(list(ex.map(mos, Y[:60])))
    with open(d + ".jsonl", "w", encoding="utf-8") as f:
        for i, (y, h, t) in enumerate(zip(Y, T, txt)): f.write(json.dumps(dict(audio_filepath=str(i), duration=len(y) / 16000, time=1, text=t, pred_text=h, voz=i % 2), ensure_ascii=False) + "\n")
    print(f"{os.path.basename(d)} DNSMOS F {M[::2].mean():.3f} M {M[1::2].mean():.3f} | {sum(map(len, Y)) / 16000:.0f} s", flush=True)
