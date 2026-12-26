"""t_ac.py LETTERS.pt: features of the C library against PyTorch for one sentence (4-bit weights)."""
import re, shutil, subprocess, sys, tempfile, numpy as np, torch; from leve import build, q4; from model import phase_features, expand
d = tempfile.mkdtemp(); [shutil.copy("c/" + f, d) for f in ("pingo.c", "pingo.h", "pingo_texto.c", "pingo_texto.h", "acoustic.c", "acoustic.h", "hn.c", "hn.h", "hn_weights.h", "t_ac.c")]
print(subprocess.run([sys.executable, "export_c.py", sys.argv[1], d + "/ac_weights.h"], capture_output=True, text=True, check=True).stdout.strip()); subprocess.run(["cc", "-O2", "-Wall", "-Wextra", "-o", d + "/t"] + [f"{d}/{f}.c" for f in ("t_ac", "pingo_texto", "acoustic", "hn")] + ["-lm"], check=True)
f = np.frombuffer(subprocess.run([d + "/t", "eu gosto muito do seu gosto por musica.", "1"], capture_output=True, check=True).stdout, "<f4").reshape(-1, 24)
ck = torch.load(sys.argv[1], map_location="cpu", weights_only=True); net = build(ck["config"]); net.load_state_dict(ck["model"]); net.eval(); L = {c: i for i, c in enumerate(ck["letters"])}
for p in net.parameters():
    if p.dim() > 1: p.data = q4(p)
s = "eu gosto muito do seu gosto por musica."; t = torch.tensor([[1] + [L[c] for c in s] + [2]]); ph = torch.tensor([False] + [c.isalpha() for c in s] + [False])
with torch.no_grad(): enc, ld = net.encode(t, t * 0, torch.tensor([1]), torch.tensor([t.shape[1]])); u = torch.expm1(ld[0].clamp(0, 5.3)).round().long(); u = torch.where(ph, u.clamp(0, 26), u.clamp(max=200)); u[1].clamp_(max=17); e, m = expand(enc, u[None]); pz, _ = phase_features(u[None]); y = (net.decode(e, pz, m)[0] * net.f_std + net.f_mean).numpy()
print("quadros", f.shape[0], y.shape[0], "| maior diferença", np.abs(f[:len(y)] - y[:len(f)]).max() if len(f) == len(y) else "durações diferentes")
