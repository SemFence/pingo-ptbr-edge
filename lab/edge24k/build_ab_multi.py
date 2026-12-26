import base64, json, os, subprocess, sys, html, tempfile
out = sys.argv[1]; cols = [a.split("=", 1) for a in sys.argv[2:]]  # label=dir
texts = json.load(open("ab_texts.json", encoding="utf-8"))
def b64(p):
    with tempfile.NamedTemporaryFile(suffix=".m4a") as t:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", p, "-c:a", "aac", "-b:a", "96k", t.name], check=True)
        return base64.b64encode(open(t.name, "rb").read()).decode()
rows = []
for voice in ("F_s4", "M_sm4"):
    rows.append(f"<h2>Voz {voice}</h2>")
    for name, text in texts:
        cells = "".join(f"<div><b>{html.escape(l)}</b><audio controls preload=none src='data:audio/mp4;base64,{b64(os.path.join(d, f'{name}_{voice}.wav'))}'></audio></div>" for l, d in cols)
        rows.append(f"<div class=r><p>{html.escape(text)}</p><div class=c>{cells}</div></div>")
open(out, "w", encoding="utf-8").write("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>pingo 24 kHz quantizado</title><style>body{font:15px system-ui;max-width:1100px;margin:24px auto;padding:0 12px}.r{border:1px solid #ccc;border-radius:8px;padding:10px;margin:10px 0}.c{display:flex;gap:12px;flex-wrap:wrap}.c>div{flex:1;min-width:210px}audio{width:100%}p{margin:0 0 8px}</style><h1>pingo edge 24 kHz: tamanhos quantizados</h1>" + "".join(rows))
print(os.path.getsize(out) // 1024, "KB")
