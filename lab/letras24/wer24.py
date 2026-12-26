"""wer24.py AVAL_DIR: WER of each pair scored by avalia.py, next to size and DNSMOS, smallest first."""
import sys, os, io, re, contextlib, shutil, tempfile; sys.path.insert(0, os.path.expanduser("~/Projects/fun/open-tts-leaderboard")); from normalizer import eval_utils
D = sys.argv[1]; R = {}
for l in open(D + "/notas.tsv"): c = l.split(); R[c[0]] = c[1:]
def wer(f):
    t = tempfile.mkdtemp(); shutil.copy(f, t + "/minimax_pt.jsonl"); b = io.StringIO()
    with contextlib.redirect_stdout(b): eval_utils.score_results(t, language="pt")
    return float(re.findall(r"WER = ([\d.]+) %", b.getvalue())[0])
print(f"{'letras_vocoder':16s} {'param':>7s} |  WER F    M   media | DNSMOS F    M   media | agudos (8-10, 10-12 kHz) F, M")
for n, c in sorted(R.items(), key=lambda x: int(x[1][0])): f, m = (wer(f"{D}/{n}/{v}.jsonl") for v in ("F_s4", "M_sm4")); a, b = float(c[1]), float(c[2]); print(f"{n:16s} {int(c[0]):7d} | {f:5.2f} {m:5.2f}  {(f + m) / 2:5.2f} |  {a:.2f}  {b:.2f}  {(a + b) / 2:.2f}  | {' '.join(c[3:])}")
