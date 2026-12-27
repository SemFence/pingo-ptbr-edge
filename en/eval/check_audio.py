"""Fails if the WAV files are noise, clipped or silent. Run it before believing any speed number.

    python check_audio.py DIR [DIR ...]
"""
import glob
import math
import sys
import wave
from array import array

bad = 0
for folder in sys.argv[1:]:
    files = sorted(glob.glob(f"{folder}/*.wav"))
    bad += not files
    for path in files:
        with wave.open(path) as f:
            x = array("h", f.readframes(f.getnframes()))
        n = max(1, len(x))
        loudness = math.sqrt(sum(v * v for v in x) / n) / 32768
        clipped = sum(abs(v) > 32700 for v in x) / n
        jumps = sum(abs(a - b) > 16384 for a, b in zip(x, x[1:])) / n
        ok = 0.02 < loudness < 0.3 and clipped < 0.001 and jumps < 0.001
        bad += not ok
        print(f"{path}: loudness {loudness:.3f} clipped {clipped:.4f} jumps {jumps:.4f}", "ok" if ok else "BAD")
sys.exit(bool(bad))
