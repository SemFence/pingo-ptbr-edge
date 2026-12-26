"""Transcribes WAV files with Whisper and prints the word error rate against the reference text.
  python asr_check.py --texts texts.json --dirs dirA dirB ...      texts.json: [[name, text], ...]; files are <name>_<voice>*.wav
"""
import argparse, glob, json, os, re, sys, unicodedata
import numpy as np, soundfile as sf, torch
os.environ.setdefault("HF_HOME", r"C:\Users\voce\AI\models\huggingface")
from transformers import pipeline

def norm(s):
    s = unicodedata.normalize("NFC", s.lower()); s = re.sub(r"[^\w\s]", " ", s); return s.split()

def wer(ref, hyp):
    r, h = norm(ref), norm(hyp); d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        p, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            c = d[j]; d[j] = min(d[j] + 1, d[j - 1] + 1, p + (r[i - 1] != h[j - 1])); p = c
    return d[len(h)], len(r)

ap = argparse.ArgumentParser(); ap.add_argument("--texts", required=True); ap.add_argument("--dirs", nargs="+", required=True); ap.add_argument("--quiet", action="store_true")
a = ap.parse_args()
texts = dict(json.load(open(a.texts, encoding="utf-8")))
asr = pipeline("automatic-speech-recognition", model="openai/whisper-large-v3-turbo", torch_dtype=torch.float16, device="cuda")
for d in a.dirs:
    errs = words = 0
    for f in sorted(glob.glob(os.path.join(d, "*.wav"))):
        name = os.path.basename(f)
        key = next((k for k in texts if name.startswith(k + "_") or name.startswith(k + ".")), None)
        if key is None: continue
        wav, sr = sf.read(f, dtype="float32")
        hyp = asr({"array": wav, "sampling_rate": sr}, generate_kwargs={"language": "portuguese", "task": "transcribe"})["text"].strip()
        e, n = wer(texts[key], hyp); errs += e; words += n
        if not a.quiet: print(f"  {name}: WER {e}/{n} | {hyp}")
    print(f"== {d}: WER {errs}/{words} = {100 * errs / max(words, 1):.1f}%", flush=True)
