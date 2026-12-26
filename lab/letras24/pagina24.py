"""pagina24.py DIR OUT.html [VERSIONS.json]: listening page; VERSIONS.json = {"titulo", "nota", "versoes": [[dir, name, note], ...]}. DIR/<version>/<voice 0|1>/<sentence>.wav, sentences in ../letras/treino/frases.txt"""
import tocador, base64, html, json, subprocess, sys, pathlib; from concurrent.futures import ThreadPoolExecutor
H = pathlib.Path(__file__).resolve().parent; D = pathlib.Path(sys.argv[1]); T = (H / "../letras/treino/frases.txt").read_text().strip().split("\n")
C = [("pub", "Publicado", "16 kHz, 380 mil parâmetros, precisa do dicionário"), ("l64", "Letras 64", "16 kHz, 304 mil, sem dicionário"), ("l24", "Letras 64 em 24 kHz", "231 mil, sem dicionário, vocoder novo")]; TIT, NOTA = "Pingo em 24 kHz", 'Toque para ouvir a mesma frase em cada versão, de preferência com fone. Repare no "s", no "ch" e se a voz ainda parece de telefone.'
if len(sys.argv) > 3: V = json.loads(pathlib.Path(sys.argv[3]).read_text()); C, TIT, NOTA = V["versoes"], V["titulo"], V["nota"]
def au(j): d, v, i = j; return base64.b64encode(subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(D / d / str(v) / f"{i:03d}.wav"), "-af", "loudnorm=I=-18:TP=-2,aresample=24000", "-c:a", "libmp3lame", "-b:a", "96k", "-cutoff", "12000", "-f", "mp3", "-"], capture_output=True, check=True).stdout).decode()
J = [(d, v, i) for i in range(len(T)) for d, _, _ in C for v in (0, 1)]
with ThreadPoolExecutor(6) as ex: A = dict(zip(J, ex.map(au, J)))
rows = "".join(f'<section><p>{html.escape(t)}</p><div class="g">' + "".join(tocador.cells([(n, A[d, 0, i], A[d, 1, i])]) for d, n, _ in C) + "</div></section>" for i, t in enumerate(T))
s = (H / "../letras/escuta.html").read_text(); css = s[s.index("<style>"):s.index("</style>") + 8].replace("repeat(4,1fr)", f"repeat({len(C)},1fr)").replace(".g{grid-template-columns:1fr 1fr}", ".g{grid-template-columns:1fr}")
pathlib.Path(sys.argv[2]).write_text(tocador.finish(f'''<!DOCTYPE html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{TIT}</title>{css}
<main><h1>{TIT}</h1><p class="s">{NOTA}</p><dl>{"".join(f"<dt>{n}</dt><dd>{d}</dd>" for _, n, d in C)}</dl><div class="v"><label><input type="radio" name="v" value="0" checked> Voz feminina</label><label><input type="radio" name="v" value="1"> Voz masculina</label></div>{rows}</main>
</html>'''))
print(sys.argv[2], f"{pathlib.Path(sys.argv[2]).stat().st_size / 1e6:.1f} MB")
