"""Biblioteca em C contra o PyTorch: durações, features e harmônicos, frase por frase.  python confere.py PASTA_DE_RASCUNHO"""
import os, subprocess, sys, numpy as np, torch
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); W = sys.argv[1]; sys.path[:0] = [R + "/letras/treino", R + "/vocoder-hn"]
from leve import build, q4; from model import phase_features, expand; from hn import HN, f0_of
def int8(t): f = t.flatten(1); s = f.abs().amax(1).clamp(min=1e-9) / 127; return ((f / s[:, None]).round().clamp(-127, 127) * s[:, None]).view_as(t)
a = torch.load(R + "/letras/pesos/voz_simples48.pt", map_location="cpu", weights_only=True); A = build(a["config"]); A.load_state_dict(a["model"]); A.eval()
for p in A.parameters():
    if p.dim() > 1: p.data = q4(p)
h = torch.load(R + "/vocoder-hn/pesos/hn16_aprovado_passo6000.pt", map_location="cpu", weights_only=True); H = HN(**h["cfg"]); H.net.load_state_dict({k: int8(v) if k.endswith("weight") and v.dim() > 1 else v for k, v in h["ema"].items()}); H.eval()
T = ["O trem parte cedo da estação velha.", "Choveu muito ontem, mas hoje o céu está limpo.", "Você já pensou em aprender a tocar violão?", "São 14h30 e está 25% mais frio."]
for bits in ("16", "32"):
    subprocess.run(["cc", "-O2", "-DHN_TEST"] + (["-DPINGO_F32"] if bits == "32" else []) + ["-o", W + "/despeja" + bits, "despeja.c", "../c/pingo_texto.c", "../c/acoustic.c", "../c/hn.c", "-lm"], cwd=os.path.dirname(os.path.abspath(__file__)), check=True)
    for i, t in enumerate(T):
        v = i % 2; o = subprocess.run([W + "/despeja" + bits, t, str(v), W + "/x"], capture_output=True, encoding="latin-1"); assert o.returncode == 0, o
        ids = np.fromfile(W + "/x.ids", "u1").astype(int); d = np.fromfile(W + "/x.dur", "<i4"); ld = np.fromfile(W + "/x.ld", "<f4"); F = np.fromfile(W + "/x.feats", "<f4").reshape(-1, 20); y = np.fromfile(W + "/x.harm", "<f4")
        with torch.no_grad():
            enc, l = A.encode(torch.tensor(ids[None]), torch.zeros(1, len(ids), dtype=torch.long), torch.tensor([v]), torch.tensor([len(ids)])); D = torch.tensor(d[None]).long(); e, m = expand(enc, D); pz, _ = phase_features(D); f = A.decode(e, pz, m)[0].numpy(); g = f * A.f_std.numpy() + A.f_mean.numpy()
            x = torch.from_numpy(F)[None]; hh, n, gg, mm = H.net(x); f0 = f0_of(x); z = H.syn.harmonic(hh, f0, H.syn.phase_track(f0), H.net.phase)[0].numpy()
        print(f"{bits} bits, voz {v}: duração prevista difere {np.abs(ld - l[0].numpy()).max():.5f} | features diferem {np.sqrt((((F - g) / A.f_std.numpy()) ** 2).mean()):.5f} desvio | harmônicos {10 * np.log10(((y - z) ** 2).sum() / (z ** 2).sum()):.1f} dB | {o.stdout.strip()}")
