"""Text -> pingo tokens (same phonemization/respelling/sentence splitting as the edge). Run with the venv that has tiny_voca (pivo-ptbr/.venv-mlx)."""
import json, sys, os
sys.path.insert(0, os.path.expanduser("~/Projects/fun/pingo-ptbr/release/edge/python"))
from pingo_edge.pronunciation import joined, spoken
from tiny_voca.infer import finished, sentences, shorter
from tiny_voca.text import NothingToPronounce, phonemize

TEXTS = json.load(open(sys.argv[1], encoding="utf-8"))
out = []
for name, text in TEXTS:
    pieces = []
    def read(piece):
        try: ph = joined(phonemize(piece))
        except NothingToPronounce: return
        if len(ph.ids) <= 400:
            pieces.append(dict(ids=[int(i) for i in ph.ids], stress=[int(s) for s in ph.stress])); return
        for part in shorter(piece): read(part)
    for s in sentences(finished(spoken(text))): read(s)
    out.append(dict(name=name, text=text, pieces=pieces))
json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False)
print(len(out), "sentences,", sum(len(o["pieces"]) for o in out), "pieces")
