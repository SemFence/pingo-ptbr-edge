"""C vocoder against PyTorch, sample by sample, with the same 8-bit weights and random numbers.  python t_hn.py [VOCODER.pt]"""
import shutil, subprocess, sys, tempfile, numpy as np, torch; import os; R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, R + "/letras24"); os.chdir(R + "/letras24"); L = R + "/letras24-leve/"; import hn
torch.manual_seed(3); d = tempfile.mkdtemp(); m = hn.HN(**(torch.load(sys.argv[1], map_location="cpu")["cfg"] if len(sys.argv) > 1 else {}))
if len(sys.argv) > 1: c = torch.load(sys.argv[1], map_location="cpu"); m.net.load_state_dict(c["ema"])
else: m.net.phase.data.normal_(); [p.data.add_(torch.randn_like(p) * 0.1 * p.std()) for p in m.net.parameters() if p.dim() > 1]; m.net.out.weight.data *= 6
torch.save(dict(ema=m.net.state_dict(), cfg=m.net.cfg, step=0), d + "/m.pt"); print(subprocess.run([sys.executable, "export_hn.py", d + "/m.pt", d + "/hn_weights.h"], capture_output=True, text=True, check=True).stdout.strip())
with torch.no_grad():
    for n, p in m.net.named_parameters():
        if p.dim() > 2: s = p.flatten(1).abs().amax(1).clamp(min=1e-9)[:, None, None] / 127; p.copy_((p / s).round() * s)
[shutil.copy(p, d) for p in (L + "c/hn.c", L + "c/hn.h", L + "c/meia.h", "c/t_hn.c")]; subprocess.run([sys.executable, L + "para_meia.py", d + "/hn_weights.h", d + "/hn_weights.h"], check=True)                       # away from c/hn_weights.h, which would win over the weights under test
subprocess.run(["cc", "-O2", "-Wall", "-Wextra", "-DPINGO_F32", "-o", d + "/t", d + "/t_hn.c", "-lm"], check=True)
for T in (1, 2, 5, 137):
    f = torch.randn(1, T, hn.FEATS) * 0.7; f[..., 18] = torch.linspace(-0.9, 0.6, T) if T > 1 else 0.; r = torch.randn(1, T * 4, 129, 2); g = torch.randn; torch.randn = lambda *a, **k: r
    y = m(f)[0][0].detach().numpy(); torch.randn = g; f.numpy().astype("<f4").tofile(d + "/f"); r.numpy().astype("<f4").tofile(d + "/r"); print("  ", subprocess.run([d + "/t", d + "/f", str(T), d + "/r", d + "/o"], capture_output=True, text=True, check=True).stdout.strip()); z = np.fromfile(d + "/o", "<f4"); assert len(z) == len(y), (len(z), len(y)); e = np.abs(z - y); print(f"T={T}: maior diferença {e.max():.2e}, sinal até {np.abs(y).max():.2f}, relação sinal/diferença {10 * np.log10((y ** 2).sum() / (e ** 2).sum()):.0f} dB")
