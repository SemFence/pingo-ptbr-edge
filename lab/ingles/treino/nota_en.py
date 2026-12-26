"""nota_en.py: English WER of aval/*.jsonl (Open TTS leaderboard normalizer), per voice, with the errors"""
import sys, os, io, re, json, glob, contextlib, tempfile; sys.path.insert(0, os.path.expanduser("~/Projects/fun/open-tts-leaderboard")); from normalizer import eval_utils
def wer(rows):
    t = tempfile.mkdtemp(); open(t + "/x_en.jsonl", "w").write("\n".join(json.dumps(r) for r in rows) + "\n"); b = io.StringIO()
    with contextlib.redirect_stdout(b): eval_utils.score_results(t, language="en")
    return float(re.findall(r"WER = ([\d.]+) %", b.getvalue())[0])
for f in sorted(glob.glob(os.path.dirname(os.path.abspath(__file__)) + "/../aval/*.jsonl")):
    R = [json.loads(l) for l in open(f)]; print(f"{os.path.basename(f)[:-6]:12s} WER F {wer([r for r in R if r['voz'] == 0]):.2f}  M {wer([r for r in R if r['voz'] == 1]):.2f}  todos {wer(R):.2f}"); bad = sorted(((wer([r]), r) for r in R), key=lambda x: -x[0])[:5]
    for w, r in bad:
        if w: print(f"   {w:5.1f}  {r['text'][:95]} => {r['pred_text'][:95]}")
