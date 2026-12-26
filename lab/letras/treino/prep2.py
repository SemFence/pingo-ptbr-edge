"""Letters for the voice data: aligns letters to phones, turns phone durations into letter durations, packs everything."""
import json, math, random, collections, pickle, sys
from pathlib import Path
import numpy as np
S, PREP = Path(sys.argv[1]), Path.home() / "Projects/fun/pivo-ptbr/data/prep"; random.seed(7)
src = (S / "prep.py").read_text(); a, b = src.index("MAXC = 3"), src.index("print(\"palavras\""); rows = [json.loads(l) for l in open(S / "data2.jsonl")]
isw = lambda it: it[0] != " " and it[0][0].isalpha(); pairs = {(w, p): tuple(p.split()) for r in rows for w, p in r["s"] if isw((w, p))}
ns = dict(pairs=pairs, math=math, collections=collections); exec(src[a:b], ns); al, t = ns["al"], ns["t"]; print("palavras", len(pairs), "sem alinhamento", ns["bad"])
cnt = collections.Counter()
for (l, c), n in t.items(): cnt[" ".join(c) or "∅"] += n
chunks = ["_"] + [c for c, n in cnt.most_common() if n >= 3]; cid = {c: i for i, c in enumerate(chunks)}
letters = ["<pad>", "^", "$", " "] + sorted({ch for r in rows for it in r["s"] for ch in it[0]} - {" "}); lid = {c: i for i, c in enumerate(letters)}; print("letras", len(letters), "".join(letters[4:]), "classes", len(chunks))
freq = collections.Counter(w for r in rows if r["set"] != "lexico" for w, p in r["s"] if isw((w, p))); lex = [r["s"][0][0] for r in rows if r["set"] == "lexico"]; held = set(random.sample([w for w in lex if freq[w] <= 1 and len(w) > 3], 2000))
def enc(items):                                        # letter ids, sound class per letter, phones per letter, word spans
    x, y, n, spans = [1], [0], [1], []
    for w, p in items:
        if not isw((w, p)): x.append(lid[w]); y.append(0); n.append(1); continue
        g = al.get((w, p))
        if g is None: return None
        s0 = len(x)
        for l, c in zip(w, g): k = " ".join(c) or "∅"; x.append(lid[l]); y.append(cid.get(k, 0)); n.append(len(c))
        spans.append((s0, len(x), w, p))
    return x + [2], y + [0], n + [1], spans
text, voz, bad = collections.defaultdict(list), {}, collections.Counter(); tx = [r for r in rows if r["set"] == "texto"]; random.shuffle(tx); tests = {id(r) for r in tx[:1500]}; singles = []
for r in rows:
    ws = {it[0] for it in r["s"]}; hit = bool(ws & held); st = r["set"]
    if st == "lexico": (text["palavras_novas"].append(enc(r["s"])) if hit else singles.append(r["s"][0])); continue
    e = enc(r["s"])
    if "voz" in r:
        voz[r["voz"]] = (e, r["ids"], r["stress"])
        if e is None: bad["sem alinhamento"] += 1; continue
    if e is None or len(e[0]) > 260: continue
    key = "minimax" if st == "minimax" else "texto_novo" if id(r) in tests or st in ("fala_test", "fala_validation") else "train"
    if key == "train" and hit: continue
    text[key].append(e)
random.shuffle(singles); j = lambda ws: [x for w in ws for x in ([" ", "<sp>"], w)][1:]; text["train_lex"] = [e for i in range(0, len(singles), 6) if (e := enc(j(singles[i:i + 6])))]; text["palavras_novas"] = [e for e in text["palavras_novas"] if e]
EDGE = 5
for split in ("train", "validation", "test"):
    F, L, P, meta = [], [], [], []; off = 0; zero = tot = 0
    for l in open(PREP / f"{split}.jsonl"):
        r = json.loads(l); v = voz.get(r["text_id"])
        if v is None or v[0] is None: bad["pulada"] += 1; continue
        z = np.load(PREP / split / f"{r['id']}.npz"); (x, y, n, _), ids, stress = v; tok, dur, f = z["tokens"], z["durations"].astype(int).copy(), z["features"]
        if len(ids) != len(tok) or (np.asarray(ids) != tok).any() or sum(n) != len(tok): bad[f"{split}: fonemas diferentes"] += 1; continue
        a0 = max(0, dur[0] - EDGE); dur[0] -= a0; b0 = max(0, dur[-1] - EDGE); dur[-1] -= b0; f = f[a0:len(f) - b0]
        c = np.concatenate([[0], np.cumsum(dur)]); k = np.concatenate([[0], np.cumsum(n)]); ld = c[k[1:]] - c[k[:-1]]
        if ld.max() > 200 or ld.sum() != len(f): bad[f"{split}: duracao"] += 1; continue
        zero += int((ld == 0).sum()); tot += len(ld); F.append(f.astype(np.float16)); L.append((np.asarray(x, np.int16), np.asarray(y, np.int16), ld.astype(np.int16))); P.append((tok.astype(np.int16), z["stress"].astype(np.int16), dur.astype(np.int16)))
        meta.append((r["id"], int(z["voice"]), r["text"]))
    fl = lambda T, i: np.concatenate([q[i] for q in T])
    np.savez(S / f"voz_{split}.npz", feats=np.concatenate(F), nf=np.array([len(f) for f in F]), l_tok=fl(L, 0), l_cls=fl(L, 1), l_dur=fl(L, 2), l_n=np.array([len(q[0]) for q in L]), p_tok=fl(P, 0), p_st=fl(P, 1), p_dur=fl(P, 2), p_n=np.array([len(q[0]) for q in P]), voice=np.array([m[1] for m in meta]))
    json.dump(meta, open(S / f"voz_{split}.json", "w"), ensure_ascii=False); print(split, len(F), "clipes", sum(map(len, F)), "quadros", f"letras mudas {100 * zero / tot:.1f}%", flush=True)
print(dict(bad)); print({k: len(v) for k, v in text.items()}); pickle.dump(dict(data=dict(text), chunks=chunks, letters=letters), open(S / "prep2.pkl", "wb"))
