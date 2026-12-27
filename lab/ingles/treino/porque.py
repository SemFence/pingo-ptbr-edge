"""porque.py: what makes UTMOS low? original Portuguese speech, vocoder only (real features), acoustic + vocoder, gain, low-pass, noise part."""
import json, numpy as np, torch, glob, os, sys, warnings; warnings.filterwarnings("ignore"); from nota_utmos import nota; import soundfile as sf, hn; from scipy.signal import resample_poly
dev = "cuda"; J = r"C:\Users\voce\jobs"
def voc(p): c = torch.load(p, map_location="cpu"); v = hn.HN(**c["cfg"]); v.net.load_state_dict(c["ema"]); return v.eval().to(dev)
def pack(d, n=16):
    m = json.load(open(d + "/meta.json")); o = np.concatenate([[0], np.cumsum([x[2] for x in m])]); N = o[-1]; pcm = np.memmap(d + "/pcm24.s16", "<i2", "r"); f = np.concatenate([np.fromfile(d + "/real.f16", "<f2").reshape(-1, 20), np.fromfile(d + "/hi.f16", "<f2").reshape(-1, 4)], 1); pr = np.fromfile(d + "/pred24.f16", "<f2").reshape(-1, 24) if os.path.exists(d + "/pred24.f16") else None
    return [(x[1], pcm[a * 240:b * 240].astype(np.float32) / 32768, f[a:b].astype(np.float32), pr[a:b].astype(np.float32) if pr is not None else None) for x, a, b in zip(m, o, o[1:])][:4 * n]
def diz(nome, vs, ys): s = nota([(y, 24000) for y in ys]); vs = np.array(vs); print(f"{nome:44s} F {s[vs == 0].mean():.2f}  M {s[vs == 1].mean():.2f}", flush=True)
@torch.no_grad()
def fala(v, f): torch.manual_seed(0); return v(torch.from_numpy(f).to(dev)[None])[0][0].cpu().numpy()
pt = pack(J + r"\pingo-24k\val"); en = pack("test"); V = [x[0] for x in pt]; E = [x[0] for x in en]; norm = lambda y: y * .95 / max(1e-6, np.abs(y).max())
diz("pt original (dataset)", V, [x[1] for x in pt]); diz("pt original com metade do volume", V, [x[1] * .5 for x in pt])
for n, p in (("11 mil", "voc_11.pt"), ("36 mil", "voc_36.pt"), ("11 mil ajustado ingles (em treino)", "h24a/last.pt")):
    v = voc(p); a = [fala(v, x[2]) for x in pt]; diz(f"pt vocoder {n}, features reais", V, a); b = [fala(v, x[2]) for x in en]; diz(f"en vocoder {n}, features reais", E, b)
    if n == "11 mil": diz("  idem, volume normalizado", V, [norm(y) for y in a]); diz("  idem, pt acustico + vocoder", V, [fala(v, x[3]) for x in pt]); print("  pico/rms", np.mean([np.abs(y).max() for y in a]).round(2), np.mean([y.std() for y in a]).round(3), "original", np.mean([np.abs(x[1]).max() for x in pt]).round(2), np.mean([x[1].std() for x in pt]).round(3))
for d in sys.argv[1:]: ys = [sf.read(f, dtype="float32") for f in sorted(glob.glob(d + "/*.wav"))]; print(d, nota(ys).mean().round(2))
