"""para16.py RUN: RUN/manifest.json (24 kHz) -> RUN_16k with the same wavs at 16 kHz, for Whisper and DNSMOS (both only hear up to 8 kHz)."""
import json, os, subprocess, sys; from concurrent.futures import ThreadPoolExecutor; from pathlib import Path
r = Path(sys.argv[1]).resolve(); o = Path(str(r) + "_16k"); m = json.load(open(r / "manifest.json"))
def one(e): d = o / "wav" / e["voice"] / f"{e['id']}.wav"; d.parent.mkdir(parents=True, exist_ok=True); subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", e["wav"], "-ar", "16000", "-c:a", "pcm_s16le", str(d)], check=True); return dict(e, wav=str(d))
with ThreadPoolExecutor(6) as ex: m = list(ex.map(one, m))
json.dump(m, open(o / "manifest.json", "w"), ensure_ascii=False); print(len(m), "arquivos em", o)
