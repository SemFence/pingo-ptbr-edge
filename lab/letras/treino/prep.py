"""Aligns letters to the phones they make (hard EM) and writes id arrays."""
import json, math, random, collections, pickle, sys
S = sys.argv[1]; random.seed(7); rows = [json.loads(l) for l in open(S + "/data.jsonl")]; pairs = {}
for r in rows:
    for x in r["s"]:
        if "w" in x: pairs[(x["w"], x["p"])] = tuple(x["p"].split())
MAXC = 3; cost = lambda table, tot, l, c: -math.log((table.get((l, c), 0) + 1e-3) / (tot.get(l, 0) + 1))
def align(w, p, f):
    n, m = len(w), len(p); INF = 1e9; best = [[INF] * (m + 1) for _ in range(n + 1)]; back = [[0] * (m + 1) for _ in range(n + 1)]; best[0][0] = 0
    for i in range(n):
        for j in range(m + 1):
            if best[i][j] >= INF: continue
            for k in range(0, min(MAXC, m - j) + 1):
                v = best[i][j] + f(w[i], p[j:j + k])
                if v < best[i + 1][j + k]: best[i + 1][j + k] = v; back[i + 1][j + k] = k
    if best[n][m] >= INF: return None
    out, j = [], m
    for i in range(n, 0, -1): k = back[i][j]; out.append(p[j - k:j]); j -= k
    return out[::-1]
VOW = set("aáàâãeéêiíoóôõuúüy"); bare = lambda c: c.replace("ˈ", "")
def f0(l, c):
    base = [3, 0, 3, 7][len(c)]
    for q in c: base += 0 if (l in VOW) == (bare(q)[0] in "aɐeɛioɔuĩõũẽ") else 2.5
    return base
f = f0
for it in range(6):
    t, tot, bad = collections.Counter(), collections.Counter(), 0; al = {}
    for (w, ps), p in pairs.items():
        a = align(w, p, f)
        if a is None: bad += 1; continue
        al[(w, ps)] = a
        for l, c in zip(w, a): t[(l, c)] += 1; tot[l] += 1
    f = lambda l, c, t=t, tot=tot: cost(t, tot, l, c)
print("palavras", len(pairs), "sem alinhamento", bad, "pares letra-som", len(t))
chunks = ["_"] + [c for c, _ in collections.Counter({" ".join(k[1]) or "∅": 0 for k in t}).items()]; cnt = collections.Counter()
for (l, c), n in t.items(): cnt[" ".join(c) or "∅"] += n
chunks = ["_"] + [c for c, n in cnt.most_common() if n >= 3]; cid = {c: i for i, c in enumerate(chunks)}; print("sons por letra (classes)", len(chunks))
letters = ["<pad>", "^", "$", " "] + sorted({ch for w, _ in pairs for ch in w} | {x["c"] for r in rows for x in r["s"] if "c" in x}); lid = {c: i for i, c in enumerate(letters)}; print("letras", len(letters), "".join(letters[4:]))
freq = collections.Counter(x["w"] for r in rows if r["set"] != "lexico" for x in r["s"] if "w" in x); lex = [r["s"][0]["w"] for r in rows if r["set"] == "lexico"]; held = set(random.sample([w for w in lex if freq[w] <= 1 and len(w) > 3], 2000))
def enc(items):
    x, y, spans = [1], [0], []
    for i, it in enumerate(items):
        if "c" in it: x.append(lid[it["c"]]); y.append(0); continue
        if len(x) > 1: x.append(3); y.append(0)
        a = al.get((it["w"], it["p"]));
        if a is None: return None
        s = len(x)
        for l, c in zip(it["w"], a):
            c = " ".join(c) or "∅"
            if c not in cid: return None
            x.append(lid[l]); y.append(cid[c])
        spans.append((s, len(x), it["w"], it["p"], it["r"]))
    return x + [2], y + [0], spans
data = collections.defaultdict(list); drop = 0; tx = [r for r in rows if r["set"] == "texto"]; random.shuffle(tx); test_ids = {id(r) for r in tx[:1500]}; singles = []
for r in rows:
    ws = {x["w"] for x in r["s"] if "w" in x}; isheld = bool(ws & held); st = r["set"]
    if st == "lexico": (data["palavras_novas"].append(enc(r["s"])) if isheld else singles.append(r["s"][0])); continue
    key = "minimax" if st == "minimax" else "texto_novo" if id(r) in test_ids or st in ("fala_test", "fala_validation") else "train"
    if key == "train" and isheld: drop += 1; continue
    e = enc(r["s"])
    if e and len(e[0]) <= 260: data[key].append(e)
random.shuffle(singles); data["train_lex"] = [e for i in range(0, len(singles), 6) if (e := enc(singles[i:i + 6]))]; data["palavras_novas"] = [e for e in data["palavras_novas"] if e]
print({k: len(v) for k, v in data.items()}, "frases retiradas do treino por conter palavra reservada:", drop); pickle.dump(dict(data=dict(data), chunks=chunks, letters=letters), open(S + "/prep.pkl", "wb"))
for w in ("exame", "táxi", "chuva", "quente", "gosto", "tranquilo", "pneu"):
    for (a, b), v in al.items():
        if a == w: print(w, " | ".join(f"{l}:{'+'.join(c) or '-'}" for l, c in zip(w, v)))
