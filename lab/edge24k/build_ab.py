"""Builds a self-contained HTML page: original edge (16 kHz) vs 24 kHz Chotu-based model, same sentences, both voices.
  python build_ab.py NEW_DIR OUT.html ORIG_DIR [label]"""
import base64, json, os, subprocess, sys, html, tempfile
new_dir, out, orig_dir = sys.argv[1:4]; label = sys.argv[4] if len(sys.argv) > 4 else "edge 24 kHz (base Chotu)"
texts = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ab_texts.json"), encoding="utf-8"))
def b64(p):
    with tempfile.NamedTemporaryFile(suffix=".m4a") as t:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", p, "-c:a", "aac", "-b:a", "96k", t.name], check=True)
        return base64.b64encode(open(t.name, "rb").read()).decode()
rows = []
for voice in ("F_s4", "M_sm4"):
    rows.append(f"<h2>Voz {voice}</h2>")
    for name, text in texts:
        o, n = os.path.join(orig_dir, f"{name}_{voice}.wav"), os.path.join(new_dir, f"{name}_{voice}.wav")
        rows.append(f"<div class=r><p>{html.escape(text)}</p><div class=c><div><b>edge original (16 kHz)</b><audio controls preload=none src='data:audio/mp4;base64,{b64(o)}'></audio></div>"
                    f"<div><b>{html.escape(label)} (24 kHz)</b><audio controls preload=none src='data:audio/mp4;base64,{b64(n)}'></audio></div></div></div>")
open(out, "w", encoding="utf-8").write("""<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>pingo edge: original vs 24 kHz</title>
<style>body{font:15px system-ui;max-width:900px;margin:24px auto;padding:0 12px}.r{border:1px solid #ccc;border-radius:8px;padding:10px;margin:10px 0}.c{display:flex;gap:12px;flex-wrap:wrap}.c>div{flex:1;min-width:260px}audio{width:100%}p{margin:0 0 8px}</style>
<h1>pingo edge: original × 24 kHz (base Chotu)</h1><p>Mesmas frases, mesmas duas vozes. Esquerda: edge original (acústico 4-bit + vocoder xxs, 16 kHz). Direita: acústico no estilo Chotu treinado nos mesmos dados a 24 kHz + vocoder Chotu.</p>"""
 + "".join(rows))
print(out, os.path.getsize(out) // 1024, "KB")
