"""Synthesizes the sentences of sentences.json (pingo tokens) with the 24 kHz model.

  python synth24.py --ckpt CKPT --sentences sentences.json --out DIR [--voice F_s4|M_sm4] [--pretrained-vocoder chotu.pt]

CKPT: stage-3 checkpoint (predictor + vocoder) or a stage-1/2 checkpoint (predictor only; then give --pretrained-vocoder and the latent is zeroed).
"""
import argparse, json, os, sys
import numpy as np
import soundfile as sf
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "chotu-tts", "src"))
from chotu_tts.cli.models import ChotuV03Predictor, ChotuV03Vocoder  # noqa: E402

V, SPACE = 55, 3
VOICES = {"F_s4": 0, "M_sm4": 1}


def composite(tokens, stress):
    ids, flag = [], 0
    for t, s in zip(tokens, stress):
        if t == 0:
            continue
        if t == SPACE:
            flag = 1
            continue
        ids.append(t + V * min(int(s), 1) + 2 * V * flag); flag = 0
    return ids


def load(ckpt, pretrained_vocoder, device):
    ck = torch.load(ckpt, map_location="cpu", weights_only=False)
    pred = ChotuV03Predictor(ck.get("predictor_config") or ck.get("model_config"))
    pred.load_state_dict(ck.get("predictor_state_dict") or ck["model_state_dict"])
    voc, zero_lat = None, False
    if ck.get("vocoder_state_dict"):
        voc = ChotuV03Vocoder(ck.get("vocoder_config") or {}); voc.load_state_dict(ck["vocoder_state_dict"])
    elif pretrained_vocoder:
        pk = torch.load(pretrained_vocoder, map_location="cpu", weights_only=False)
        voc = ChotuV03Vocoder(pk["vocoder_config"]); voc.load_state_dict(pk["vocoder_state_dict"]); zero_lat = True
    return pred.to(device).eval(), (voc.to(device).eval() if voc else None), zero_lat, ck.get("step")


@torch.inference_mode()
def speak(pred, voc, zero_lat, pieces, voice, device, dur_scale=1.0):
    waves, feats = [], []
    for ids in pieces:
        ids_t = torch.tensor([ids], dtype=torch.long, device=device)
        spk = torch.tensor([VOICES[voice]], device=device)
        enc, log_dur = pred.encode_phonemes(ids_t, spk)
        durs = torch.clamp(torch.round(torch.exp(torch.clamp(log_dur[0], 0.0, 4.5)) / dur_scale), min=1.0).long()
        exp_enc, pos = pred.build_expansion_single(enc, durs)
        lf0, voi, mcep, bap, lat, energy = pred.decode_frames(exp_enc, pos, spk)
        if zero_lat:
            lat = torch.zeros_like(lat)
        feats.append((lf0, voi, mcep, bap, lat, energy))
        if voc is not None:
            wav = voc(lf0, voi, mcep, bap, lat, energy, pred.get_dec_spk(spk))
            waves.append(wav[0].cpu().numpy())
    return waves, int(sum(f[0].shape[1] for f in feats))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True); ap.add_argument("--sentences", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--voice", default="F_s4"); ap.add_argument("--pretrained-vocoder", default=None); ap.add_argument("--device", default="cuda")
    ap.add_argument("--tag", default="")
    ap.add_argument("--qp", type=int, default=16); ap.add_argument("--qv", type=int, default=16); ap.add_argument("--group", type=int, default=0)
    a = ap.parse_args()
    dev = a.device if torch.cuda.is_available() or a.device == "cpu" else "cpu"
    pred, voc, zero_lat, step = load(a.ckpt, a.pretrained_vocoder, dev)
    from quant import quantize_module
    sp = quantize_module(pred, a.qp, a.group); sv = quantize_module(voc, a.qv, a.group) if voc else 0
    print(f"SIZE predictor {sp/1024:.0f} KiB + vocoder {sv/1024:.0f} KiB = {(sp+sv)/1024:.0f} KiB (bits {a.qp}/{a.qv}, group {a.group})", flush=True)
    print("step", step, "params predictor", sum(p.numel() for p in pred.parameters()),
          "vocoder", sum(p.numel() for p in voc.parameters()) if voc else 0, flush=True)
    os.makedirs(a.out, exist_ok=True)
    for item in json.load(open(a.sentences, encoding="utf-8")):
        pieces = [composite(p["ids"], p["stress"]) for p in item["pieces"]]
        waves, frames = speak(pred, voc, zero_lat, pieces, a.voice, dev)
        wav = np.concatenate(waves); peak = float(np.abs(wav).max())
        if peak > 0.99:
            wav = wav * (0.99 / peak)
        path = os.path.join(a.out, f"{item['name']}_{a.voice}{a.tag}.wav")
        sf.write(path, wav, 24000, subtype="PCM_16")
        print(item["name"], f"{len(wav) / 24000:.2f}s", frames, "frames", flush=True)


if __name__ == "__main__":
    main()
