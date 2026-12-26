"""Player shared by the listening pages. Works in three kinds of viewer: scripts off (plain <audio> players, voice switch in CSS), scripts on but data: audio
blocked (blob: URL), and all <audio> blocked (Web Audio). If nothing works the page says so instead of staying silent."""
import re
CSS = """
.c{display:flex;align-items:center;gap:12px;margin:0 0 6px}.c b{flex:0 0 38%;font-size:.92rem;font-weight:600}.c audio{flex:1;min-width:0;height:36px}main:has(#vm:checked) .f,main:not(:has(#vm:checked)) .m{display:none}
html:not(.js) .g{display:block!important}.js .c{display:contents}.js main:has(#vm:checked) .f,.js main:not(:has(#vm:checked)) .m{display:none}#erro{color:var(--a);font-weight:600}#erro:empty{display:none}
"""
JS = """<script>document.documentElement.classList.add("js");const a=new Audio(),erro=document.querySelector("#erro");let on,ctx,node,url;
const off=()=>{a.pause();if(node){node.onended=null;try{node.stop()}catch(e){}node=null}on&&on.classList.remove("on");on=null};a.onended=off;
const bytes=s=>Uint8Array.from(atob(s.slice(s.indexOf(",")+1)),c=>c.charCodeAt(0));
async function tocar(b){const d=bytes(b.dataset.a);url&&URL.revokeObjectURL(url);url=URL.createObjectURL(new Blob([d],{type:"audio/mpeg"}));a.src=url;
try{await a.play();return}catch(e){if(on!==b)return}
ctx=ctx||new AudioContext();await ctx.resume();const n=ctx.createBufferSource();n.buffer=await ctx.decodeAudioData(d.buffer);if(on!==b)return;n.connect(ctx.destination);n.onended=off;node=n;n.start()}
document.querySelectorAll(".c").forEach(c=>{const p=c.querySelector("audio"),b=document.createElement("button");b.dataset.a=p.getAttribute("src");b.append(c.querySelector("b"));p.removeAttribute("src");c.replaceChildren(b);
b.onclick=()=>{const s=b===on;off();erro.textContent="";if(s)return;on=b;b.classList.add("on");tocar(b).catch(e=>{off();erro.textContent="Este visualizador não deixa tocar som. Abra o arquivo no Chrome ou no Safari."})}});
document.querySelectorAll("[name=v]").forEach(r=>r.onchange=off)</script>"""
def cells(vs): return "".join(f'<div class="c {k}"><b>{n}</b><audio controls preload="none" src="data:audio/mpeg;base64,{x[i]}"></audio></div>' for n, *x in vs for i, k in enumerate("fm"))      # vs = [(name, female, male), ...] in base64
def convert(s):                                         # old page (buttons with data-0/data-1) -> this player
    s = re.sub(r'<button data-0="([^"]*)" data-1="([^"]*)"><b>(.*?)</b></button>', lambda m: cells([(m[3], m[1], m[2])]), s); s = s.replace("</style>", CSS + "</style>", 1); return finish(s[:s.rindex("<script>")] + "</html>")
def finish(s):
    s = s.replace('<input type="radio" name="v" value="0" checked>', '<input type="radio" name="v" id="vf" checked>').replace('<input type="radio" name="v" value="1">', '<input type="radio" name="v" id="vm">'); i = s.index('<div class="v">'); j = s.index("</div>", i) + 6
    return s[:j] + '<p id="erro" role="status"></p>' + s[j:].replace("</html>", JS + "</html>")
if __name__ == "__main__":
    import sys, pathlib
    for f in sys.argv[1:]: p = pathlib.Path(f); s = p.read_text(encoding="utf-8"); assert "data-0=" in s, f; p.write_text(convert(s), encoding="utf-8"); print(f)
