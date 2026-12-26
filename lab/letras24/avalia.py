"""avalia.py "l48,l40" "36,18" [--espera]: on the PC, reads the 100 test sentences per voice with every letters x vocoder pair, transcribes them with
Whisper large-v3-turbo (loaded once) and scores DNSMOS. Writes aval/<pair>/{F_s4,M_sm4}.jsonl and one line in aval/notas.tsv. The WER is computed by wer24.py."""
import glob, importlib, json, os, sys, time, numpy as np, torch; from concurrent.futures import ThreadPoolExecutor; from scipy.signal import resample_poly
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, H + "/ferramentas"]; os.chdir(H); TESTE = os.environ.get("TESTE"); dev = "cpu" if TESTE else "cuda"; torch.cuda.set_per_process_memory_fraction(0.27) if not TESTE else None      # TESTE=1: 5 sentences on the CPU
import hn; from leve import build, q4; from model import phase_features, expand; import ct2whisper; from transformers import WhisperConfig, WhisperForConditionalGeneration, WhisperFeatureExtractor; from tokenizers import Tokenizer
src = open("ferramentas/score.py", encoding="utf-8").read(); src = src[:src.index("rows = json.load(")].replace('run = sys.argv[1]; dev = "mps"', f'dev = "{dev}"').replace("soundfile as sf", "soundfile as sf_"); src = src.replace("[sf.read(p, dtype=\"float32\")[0] for p in wavs]", "wavs"); src = src.replace(".half()", "") if TESTE else src; exec(src)      # same loader and decoding as the Mac scorer
from speechmos import dnsmos
def pieces(items):
    cur = []
    for it in items:
        if not cur and it[0] == " ": continue
        cur.append(it)
        if it[0] in ".?!…": yield cur; cur = []
    if any(w[0].isalpha() for w, _ in cur): yield (cur[:-1] if cur[-1][0] in ",;:—" else cur) + [(".", ".")]
texts = {r["id"]: r["text"] for r in json.load(open("ferramentas/textos.json", encoding="utf-8"))}; rows = [json.loads(l) for l in open("ferramentas/data2.jsonl", encoding="utf-8") if '"set":"minimax"' in l]; assert len(rows) == len(texts)
if TESTE: rows = rows[:5]
@torch.no_grad()
def feats(net, LID, items, voice):
    t, ph = [1], [False]
    for w, _ in items: t += [LID[c] for c in w]; ph += [w[0].isalpha()] * len(w)
    t.append(2); ph.append(False); x = torch.tensor([t], device=dev); enc, ld = net.encode(x, x * 0, torch.tensor([voice], device=dev), torch.tensor([len(t)], device=dev)); d = torch.expm1(ld[0].clamp(0, 5.3)).round().long(); ph = torch.tensor(ph, device=dev)
    d = torch.where(ph, d.clamp(0, 26), d.clamp(max=200)); d[int(ph.int().argmax())].clamp_(max=17); d = d[None]; e, m = expand(enc, d); pz, _ = phase_features(d); return net.decode(e, pz, m) * net.f_std + net.f_mean
def acoustic(p):
    ck = torch.load(p, map_location="cpu", weights_only=True); net = build(ck["config"]); net.load_state_dict(ck["model"]); net.eval().to(dev)
    for q in net.parameters():
        if q.dim() > 1: q.data = q4(q)
    return net, {c: i for i, c in enumerate(ck["letters"])}
def vocoder(p): c = torch.load(p, map_location="cpu"); v = hn.HN(**c["cfg"]); v.net.load_state_dict(c["ema"]); return v.eval().to(dev)
def mos(y): return dnsmos.run(np.clip(y * 0.6 / np.abs(y).max(), -1, 1), 16000)["ovrl_mos"]
def high(ys):                                          # dB of 8-10 and 10-12 kHz relative to 0-4 kHz
    P = sum((np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(np.pad(y, (0, 960)), 960)[::480] * np.hanning(960))) ** 2).mean(0) / 1 for y in ys); f = np.fft.rfftfreq(960, 1 / 24000); b = lambda a, c: P[(f >= a) & (f < c)].sum(); return [10 * np.log10(b(a, a + 2000) / b(0, 4000)) for a in (8000, 10000)]
os.makedirs("aval", exist_ok=True); find = lambda pats: next((g for p in pats for g in [p] if os.path.exists(g)), None)
AC = lambda a: find([f"voz_{a}.pt"]); VO = lambda v: find([f"voc_{v}.pt"])
for v in sys.argv[2].split(","):
    for a in sys.argv[1].split(","):
        n = f"{a}_{v}"; o = f"{'teste' if TESTE else 'aval'}/{n}"
        if os.path.exists(o + "/M_sm4.jsonl"): continue
        if not (AC(a) and VO(v)): print("falta", n, flush=True); continue
        t0 = time.time(); torch.manual_seed(0); net, LID = acoustic(AC(a)); voc = vocoder(VO(v)); size = sum(p.numel() for p in net.parameters()) + hn.count(voc.net); os.makedirs(o, exist_ok=True); M, B = [], []
        for vi, vo in enumerate(("F_s4", "M_sm4")):
            with torch.no_grad(): Y = [torch.cat([voc(feats(net, LID, p, vi))[0][0] for p in pieces(r["s"]) if any(w[0].isalpha() for w, _ in p)]).cpu().numpy() for r in rows]
            B.append(high(Y[::5])); Y = [resample_poly(y * min(1, .99 / max(1e-6, np.abs(y).max())), 2, 3).astype(np.float32) for y in Y]; T = []
            for i in range(0, len(Y), 10): T += transcribe(Y[i:i + 10])
            with ThreadPoolExecutor(3) as ex: M.append(np.array(list(ex.map(mos, [y for i, y in enumerate(Y) if i % 5 in (0, 2)]))))
            with open(f"{o}/{vo}.tmp", "w", encoding="utf-8") as f:
                for (k, t), y, h in zip(texts.items(), Y, T): f.write(json.dumps({"audio_filepath": k, "duration": len(y) / 16000, "time": 1, "text": t, "pred_text": h}, ensure_ascii=False) + "\n")
            os.replace(f"{o}/{vo}.tmp", f"{o}/{vo}.jsonl")
        line = f"{n}\t{size}\t" + "\t".join(f"{m.mean():.3f}" for m in M) + "\t" + "\t".join(f"{x:.1f}" for b in B for x in b); TESTE or open("aval/notas.tsv", "a").write(line + "\n"); print(line, f"{time.time() - t0:.0f} s", flush=True)
