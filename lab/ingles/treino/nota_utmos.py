"""nota_utmos.py: UTMOS22 strong, one file at a time, like small_tts_bench. nota(list of (audio, rate)) -> scores"""
import sys, numpy as np, torch; U = r"C:\Users\voce\jobs\utmos"; sys.path.insert(0, U + r"\codigo\SpeechMOS-1.2.0"); from speechmos.utmos22.strong.model import UTMOS22Strong
dev = "cuda"; net = UTMOS22Strong(); net.load_state_dict(torch.load(U + r"\utmos22_strong_step7459_v1.pt", map_location="cpu", weights_only=True)); net.eval().to(dev)
@torch.no_grad()
def nota(ys): return np.array([net(torch.from_numpy(np.ascontiguousarray(y, np.float32)).to(dev)[None], sr).item() for y, sr in ys])
if __name__ == "__main__":
    import glob, json, soundfile as sf; L = r"C:\Users\voce\jobs\pingo-lista\wer_pt"; T = r"C:\Users\voce\jobs\pingo-en\treino\test"
    for p in ("cinco", "w"):
        for b in ("esp", "pc"):
            for v in "01": n = nota([sf.read(f, dtype="float32") for f in sorted(glob.glob(f"{L}/{p}/{b}/{v}/*.wav"))]); print(p, b, "voz", v, f"{n.mean():.3f}", n.round(2)[:5], flush=True)
    m = json.load(open(T + "/meta.json")); o = np.concatenate([[0], np.cumsum([x[2] for x in m])]); pcm = np.memmap(T + "/pcm24.s16", "<i2", "r")
    for v in (0, 1): n = nota([(pcm[o[i] * 240:o[i + 1] * 240].astype(np.float32) / 32768, 24000) for i in [i for i, x in enumerate(m) if x[1] == v][:60]]); print("dataset ingles original voz", v, f"{n.mean():.3f}", flush=True)
