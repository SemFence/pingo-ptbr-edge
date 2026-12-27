"""Gera áudio com o vocoder hn.  python synth.py CKPT FEATS_TESTE.npz SAIDA [--real PASTA]
  SAIDA/x/<acústico>+NOME/<voz>_<n>.wav (1º pedaço, 24 frases) e SAIDA/wer/NOME (frases inteiras + manifest.json, para o Whisper)"""
import argparse, glob, json, os, numpy as np, soundfile as sf, torch
from hn import HN, count
ap = argparse.ArgumentParser(); ap.add_argument("ckpt"); ap.add_argument("feats"); ap.add_argument("out"); ap.add_argument("--nome", default="hn"); ap.add_argument("--real"); ap.add_argument("--manifest"); a = ap.parse_args()
c = torch.load(a.ckpt, map_location="cpu"); m = HN(**c["cfg"]); m.net.load_state_dict(c["ema"]); m.eval(); torch.manual_seed(0); print(count(m.net), "parâmetros, passo", c["step"])


@torch.no_grad()
def voc(f): return m(torch.from_numpy(np.asarray(f, np.float32))[None])[0][0].numpy()


def save(p, y): os.makedirs(os.path.dirname(p), exist_ok=True); sf.write(p, np.clip(y, -.999, .999), 16000, subtype="PCM_16")


z = np.load(a.feats); full = {}
for k in z.files:
    ac, n, j = k.split("/"); y = voc(z[k])
    if j == "0" and int(n[-3:]) < 12: save(f"{a.out}/x/{ac}+{a.nome}/{n}.wav", y)
    if ac == "edge": full.setdefault(n, []).append(y)
if a.real:
    for f in sorted(glob.glob(f"{a.real}/*.f32")): save(f"{a.out}/x/real+{a.nome}/{os.path.basename(f)[:-4]}.wav", voc(np.fromfile(f, "<f4").reshape(-1, 36)[:, :20]))
if a.manifest:
    man = json.load(open(a.manifest)); D = os.path.abspath(f"{a.out}/wer/{a.nome}")
    for r in man:
        y = np.concatenate(full[f"{r['voice']}_{r['id']}"]); r["wav"] = f"{D}/wav/{r['voice']}/{r['id']}.wav"; save(r["wav"], y * min(1, 0.99 / max(1e-6, np.abs(y).max())))
    json.dump(man, open(f"{D}/manifest.json", "w")); print(len(man), "frases em", D)
