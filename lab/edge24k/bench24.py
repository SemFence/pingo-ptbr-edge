import json, os, sys, time, resource
import numpy as np, torch
torch.set_num_threads(1)
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "chotu-tts", "src"))
from synth24 import load, composite, VOICES
from quant import quantize_module
import torch.nn as nn
ck, pv = sys.argv[1], (sys.argv[2] if sys.argv[2] != "none" else None)
pred, voc, zl, _ = load(ck, pv, "cpu")
sp = quantize_module(pred, 4, 16 if len(sys.argv) > 3 and sys.argv[3] == "g16" else 32); sv = quantize_module(voc, 4, 16 if len(sys.argv) > 3 and sys.argv[3] == "g16" else 32)
print(f"weights {(sp+sv)/1024:.0f} KiB")
macs = {"p": 0, "v": 0}; cur = ["p"]
def hook(m, i, o):
    if isinstance(m, nn.Linear): macs[cur[0]] += o.numel() // o.shape[-1] * m.in_features * m.out_features
    elif isinstance(m, nn.Conv1d): macs[cur[0]] += o.shape[-1] * m.out_channels * (m.in_channels // m.groups) * m.kernel_size[0]
    elif isinstance(m, nn.Embedding): pass
for m in list(pred.modules()) + list(voc.modules()):
    if isinstance(m, (nn.Linear, nn.Conv1d)): m.register_forward_hook(hook)
items = json.load(open(os.path.join(HERE, "sentences.json"), encoding="utf-8"))
tp = tv = 0.0; audio = 0.0
with torch.inference_mode():
    for rep in range(2):
        for item in items:
            for p in item["pieces"]:
                ids = torch.tensor([composite(p["ids"], p["stress"])]); spk = torch.tensor([0])
                t0 = time.perf_counter(); cur[0] = "p"
                enc, ld = pred.encode_phonemes(ids, spk)
                d = torch.clamp(torch.round(torch.exp(torch.clamp(ld[0], 0, 4.5))), min=1).long()
                ee, pos = pred.build_expansion_single(enc, d)
                lf0, voi, mcep, bap, lat, en = pred.decode_frames(ee, pos, spk)
                t1 = time.perf_counter(); cur[0] = "v"
                if zl: lat = torch.zeros_like(lat)
                w = voc(lf0, voi, mcep, bap, lat, en, pred.get_dec_spk(spk)); t2 = time.perf_counter()
                if rep == 1: tp += t1 - t0; tv += t2 - t1; audio += w.shape[-1] / 24000
                if rep == 0: pass
print(f"audio {audio:.1f}s | predictor {tp:.2f}s  vocoder {tv:.2f}s | RTF(1 core, fp32 PyTorch) {(tp+tv)/audio:.3f} (pred {tp/audio:.3f}, voc {tv/audio:.3f})")
n = sum(len(i["pieces"]) for i in items)
print(f"MACs per second of audio (conv/linear only): predictor+decoder+vocoder total {(macs['p']+macs['v'])/2/audio/1e6:.0f} M | pred {macs['p']/2/audio/1e6:.0f} M | voc {macs['v']/2/audio/1e6:.0f} M")
print("peak RSS MB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024 if sys.platform == "darwin" else 1024))
