"""avalia_en.py AC VOC NAME [N]: N held-out sentences (test split), alternating voices, from their phonemes; Whisper large-v3-turbo transcripts + DNSMOS -> aval/NAME.jsonl, wavs in aval/NAME. AC = "real": the dataset's own audio (ceiling)."""
import json, os, re, sys, wave, numpy as np; A = sys.argv[1:]; H = r"C:\Users\voce\jobs\pingo-24k"; AQUI = os.path.dirname(os.path.abspath(__file__)); s = open(H + "/avalia.py", encoding="utf-8").read(); s = s[:s.index("for v in sys.argv[2]")].replace("os.path.dirname(os.path.abspath(__file__))", repr(H)).replace("exec(src) ", 'src = src.replace("<|pt|>", "<|en|>"); exec(src) '); assert "<|en|>" in s
sys.argv = ["x", "", ""]; exec(s); os.chdir(AQUI); N = int(A[3]) if len(A) > 3 else 100; z = np.load("voz24_test.npz"); info = json.load(open("voz_test.json", encoding="utf-8")); sym = json.load(open("simbolos.json", encoding="utf-8"))["simbolos"]; on = np.concatenate([[0], np.cumsum(z["l_n"])]); fon = np.array([x[0].isalpha() for x in sym]); fon[0] = False
meta = json.load(open("test/meta.json")); mo = np.concatenate([[0], np.cumsum([m[2] for m in meta])]); mi = {m[0]: i for i, m in enumerate(meta)}; sel, seen = [], set()
for i, (cid, v, t) in enumerate(info):
    if t not in seen and v == len(seen) % 2: seen.add(t); sel.append(i)
    if len(sel) == N: break
if A[0] == "real": pcm = np.memmap("test/pcm24.s16", "<i2", "r"); Y = [pcm[mo[mi[info[i][0]]] * 240:mo[mi[info[i][0]] + 1] * 240].astype(np.float32) / 32768 for i in sel]; size = 0
else:
    net, _ = acoustic(A[0]); voc = vocoder(A[1]); size = sum(p.numel() for p in net.parameters()) + hn.count(voc.net); Y = []; torch.manual_seed(0)
    with torch.no_grad():
        for i in sel:
            t = torch.from_numpy(z["l_tok"][on[i]:on[i + 1]].astype(np.int64)).to(dev)[None]; enc, ld = net.encode(t, t * 0, torch.tensor([info[i][1]], device=dev), torch.tensor([t.shape[1]], device=dev)); d = torch.expm1(ld[0].clamp(0, 5.3)).round().long(); ph = torch.from_numpy(fon[t[0].cpu().numpy()]).to(dev)
            d = torch.where(ph, d.clamp(1, 40), d.clamp(max=60)); d = d[None]; ex_, fm_ = expand(enc, d); pz, _ = phase_features(d); Y.append(voc(net.decode(ex_, pz, fm_) * net.f_std + net.f_mean)[0][0].cpu().numpy())
o = f"aval/{A[2]}"; os.makedirs(o, exist_ok=True)
for k in range(N):
    with wave.open(f"{o}/{k:02d}.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes((np.clip(Y[k] * min(1, .99 / np.abs(Y[k]).max()), -1, 1) * 32767).astype("<i2").tobytes())
Y = [resample_poly(y * min(1, .99 / max(1e-6, np.abs(y).max())), 2, 3).astype(np.float32) for y in Y]; T = [t for i in range(0, N, 10) for t in transcribe(Y[i:i + 10])]
with ThreadPoolExecutor(4) as ex: M = np.array(list(ex.map(mos, Y[:60])))
with open(o + ".jsonl", "w", encoding="utf-8") as f:
    for i, y, h in zip(sel, Y, T): f.write(json.dumps(dict(audio_filepath=info[i][0], duration=len(y) / 16000, time=1, text=info[i][2], pred_text=h, voz=info[i][1]), ensure_ascii=False) + "\n")
print(f"{A[2]} parametros {size} DNSMOS F {M[::2].mean():.3f} M {M[1::2].mean():.3f} | {sum(map(len, Y)) / 16000:.0f} s de fala", flush=True)
