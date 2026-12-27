"""Builds the English pronunciation tables: words read in tiny-voca (train split) + misaki us_gold/us_silver (Apache-2.0) converted to the same phones,
and letter-to-sound contexts for everything else. Writes texto/tabelas.pkl. Words whose spoken form the contexts already give are not stored."""
import collections, json, math, pickle, re, sys, unicodedata, os
H = os.path.dirname(os.path.abspath(__file__)); G = os.path.expanduser("~/tts/kokoro/.venv/lib/python3.11/site-packages/misaki/data/"); SYM = json.load(open(H + "/../pacote/simbolos.json"))["simbolos"]; SID = {s: i for i, s in enumerate(SYM)}
VOW = set("aɑæɐʌəɛɜɪiɔoʊuᵻeɚ"); isv = lambda p: p[0] in VOW
def words(split, voice="F2"):                           # (word, phones, next starts with vowel, clean count) per sentence whose words line up
    for l in open(f"{H}/../dados/annotations/v4/{split}.jsonl"):
        r = json.loads(l)
        if not r["id"].endswith(voice): continue
        t = [w.lower() for w in re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)*", r["text"].replace("’", "'"))]; P, cur = [], []
        for a, b in list(zip(r["symbols"].split(" "), r["stress"]))[1:-1] + [("<sp>", 0)]:
            if a == "<sp>" or not a[0].isalpha():
                if cur: P.append(tuple(cur)); cur = []
            else: cur.append(f"{a}|{b}")
        if len(P) == len(t): yield [(w, p, i + 1 < len(P) and isv(P[i + 1][0])) for i, (w, p) in enumerate(zip(t, P))]
def split_r(p):                                         # undo the linking r: citation form
    if len(p) > 1 and p[-1] == "ɹ|0":
        a, s = p[-2].split("|")
        if a in ("ɚ", "ɜː", "aɪɚ"): return p[:-1]
        if a + "ɹ" in ("ɔːɹ", "ɑːɹ", "ʊɹ", "ɛɹ", "ɪɹ", "oːɹ"): return p[:-2] + (f"{a}ɹ|{s}",)
    return p
def em(pairs, maxc, prior, rounds=5, minc=0):                   # hard EM: source symbols -> chunks of target phones
    def align(w, p, f):
        n, m = len(w), len(p); INF = 1e9; best = [[INF] * (m + 1) for _ in range(n + 1)]; back = [[0] * (m + 1) for _ in range(n + 1)]; best[0][0] = 0
        for i in range(n):
            for j in range(m + 1):
                if best[i][j] >= INF: continue
                for k in range(minc, min(maxc, m - j) + 1):
                    v = best[i][j] + f(w[i], p[j:j + k])
                    if v < best[i + 1][j + k]: best[i + 1][j + k] = v; back[i + 1][j + k] = k
        if best[n][m] >= INF: return None
        o, j = [], m
        for i in range(n, 0, -1): k = back[i][j]; o.append(p[j - k:j]); j -= k
        return o[::-1]
    f = prior
    for r in range(rounds):
        t, tot, al = collections.Counter(), collections.Counter(), {}
        for w, p in pairs:
            a = align(w, p, f)
            if a is None: continue
            al[(w, p)] = a
            for l, c in zip(w, a): t[(l, tuple(x.split("|")[0] for x in c))] += 1; tot[l] += 1
        f = lambda l, c, t=t, tot=tot: -math.log((t.get((l, tuple(x.split("|")[0] for x in c)), 0) + 1e-3) / (tot.get(l, 0) + 1))
    return al
ORD = [(0, 0), (0, 1), (1, 1), (1, 2), (2, 2), (2, 3), (3, 3), (3, 4), (4, 5), (5, 7)]        # letters to the left and right, growing
def ctx(w, i, k): a, b = ORD[k]; x = "<" * 5 + "".join(w) + ">" * 7; i += 5; return (k, x[i - a:i + b + 1])
def train_ctx(al, least=1):                             # keeps a context only when it changes the answer of the shorter one
    C = collections.defaultdict(collections.Counter)
    for (w, _), a in al.items():
        for i, c in enumerate(a):
            for k in range(len(ORD)): C[ctx(w, i, k)][c] += 1
    T = {}
    for q in sorted(C, key=lambda q: q[0]):
        c, n = C[q].most_common(1)[0]; k, s = q; up = None
        if k and (sum(C[q].values()) < least): continue
        a, b = ORD[k]
        for j in range(k - 1, -1, -1):
            x, y = ORD[j]; r = (j, s[a - x:a + y + 1])
            if r in T: up = T[r]; break
        if c != up: T[q] = c
    return T
def use_ctx(T, w):
    o = []
    for i in range(len(w)):
        for k in range(len(ORD) - 1, -1, -1):
            r = T.get(ctx(w, i, k))
            if r is not None: o += r; break
    return tuple(o)
def stress(p):                                          # exactly one primary stress when there is a vowel
    v = [i for i, x in enumerate(p) if isv(x)]; one = [i for i in v if x_(p[i]) == "1"]; p = list(p)
    if v and not one: j = next((i for i in v if x_(p[i]) == "2"), next((i for i in v if p[i].split("|")[0] not in ("ə", "ɚ", "ᵻ", "ɐ", "əl")), v[0])); p[j] = fit(p[j].split("|")[0], "1")
    for i in one[1:]: p[i] = fit(p[i].split("|")[0], "2")
    return tuple(p)
x_ = lambda s: s.split("|")[1]
def fit(a, s): return next(f"{a}|{q}" for q in (s, "2", "1", "0") if f"{a}|{q}" in SID)
if __name__ == "__main__":
    cnt = collections.defaultdict(collections.Counter); flap = collections.Counter(); pair = collections.Counter(); tot = collections.Counter()
    for s in words("train"):
        for w, p, nv in s: cnt[w][split_r(p) if nv else p] += 1 if not (nv and p[-1] == "ɾ|0") else 0; flap[(w, nv, p[-1])] += 1
    base = {w: c.most_common(1)[0][0] for w, c in cnt.items() if c.most_common(1)[0][1] > 0 and "" not in c}
    # sentences written together: which pairs lose the space
    for l in open(f"{H}/../dados/annotations/v4/train.jsonl"):
        r = json.loads(l); pass
    g, sil = json.load(open(G + "us_gold.json")), json.load(open(G + "us_silver.json")); M, V, CAPS = {}, {}, {}
    plain = lambda w: unicodedata.normalize("NFD", w).encode("ascii", "ignore").decode()
    for src in (sil, g):
        for only_lower in (False, True):
            for w, p in src.items():
                q = plain(w).replace("’", "'"); d = p if isinstance(p, str) else p.get("DEFAULT")
                if not d or not re.fullmatch(r"[A-Za-z]+(?:'[A-Za-z]+)*'?", q) or (q == q.lower()) != only_lower: continue
                if q.isupper() and len(q) > 1: CAPS[q] = d; continue
                M[q.lower()] = d
                if not isinstance(p, str):
                    v = p.get("VERB")
                    if v and v != d: V[q.lower()] = v
    VM = "AIOWYQaæɑɐʌəᵊɛɜɪiɔoʊuᵻ"
    def mis(p):                                         # misaki string -> symbols, the stress mark goes to the next vowel
        o, s = [], ""
        for ch in p:
            if ch in "ˈˌ": s = ch; continue
            if ch in "AIOWYQaæɑɐʌəᵊɛɜɪiɔoʊuᵻ" and s: ch, s = ch + s, ""
            o.append(ch)
        J = ("Iəɹ", "Wəɹ", "əɹ", "ɜɹ", "ᵊl", "əl", "ᵊn", "ɪɹ", "ɛɹ", "ʊɹ", "ɔɹ", "ɑɹ", "iə"); q, i = [], 0       # sounds the dataset writes as one symbol
        while i < len(o):
            for j in J:
                if [x.strip("ˈˌ") for x in o[i:i + len(j)]] == list(j) and all(x[-1] not in "ˈˌ" for x in o[i + 1:i + len(j)]) and not ((j in ("əl", "iə") or j[-1] == "ɹ") and i + len(j) < len(o) and o[i + len(j)][0] in VM): q.append(j + o[i][1:]); i += len(j); break
            else: q.append(o[i]); i += 1
        return tuple(q)
    def pri(a, c):
        va = a[0] in VM; return [9, 0, 3, 7][len(c)] + sum(0 if va == isv(x) else 2.5 for x in c)
    common = sorted(w for w in base if w in M); hold = set(common[::10]); al = em([(mis(M[w]), base[w]) for w in common if w not in hold], 2, pri, 5, 1)
    def ctxkey(p): return tuple(p)
    # one private character per misaki symbol, so the same context code works
    U = sorted({s for p in list(M.values()) + list(CAPS.values()) + list(V.values()) for s in mis(p)}); code = {s: chr(0x4E00 + i) for i, s in enumerate(U)}; enc = lambda p: tuple(code[s] for s in mis(p))
    # a source sound may only become what it usually becomes in the recordings (5% of the times or more): rare pairs are words that the two sources say differently, not a rule
    pode = collections.defaultdict(collections.Counter); nu = lambda c: tuple(x.split("|")[0] for x in c); raiz = lambda s: s.strip("ˈˌ")
    for (w, _), a in al.items():
        for s, c in zip(w, a): pode[raiz(s)][nu(c)] += 1
    pode = {s: {c for c, n in t.items() if n >= .05 * sum(t.values())} for s, t in pode.items()}; print({s: [" ".join(c) for c in t] for s, t in pode.items()})
    TM = train_ctx({(tuple(code[s] for s in w), p): a for (w, p), a in al.items() if all(nu(c) in pode[raiz(s)] for s, c in zip(w, a))}, 2); conv = lambda p: stress_fix(use_ctx(TM, enc(p)))
    def stress_fix(p):                                  # a vowel that already holds its r does not get another one
        o = []
        for i, x in enumerate(p):
            a, q = x.split("|"); y = f"{a[:-1]}|{q}"
            o.append(y if a.endswith("ɹ") and len(a) > 1 and i + 1 < len(p) and p[i + 1] == "ɹ|0" and y in SID else x)
        return tuple(o)
    ok = sum(conv(M[w]) == base[w] for w in hold); ns = lambda p: [x.split("|")[0] for x in p]; ok2 = sum(ns(conv(M[w])) == ns(base[w]) for w in hold); print(f"conversao misaki -> dataset, palavras reservadas: {len(hold)} | iguais {100 * ok / len(hold):.1f}% | iguais sem olhar o acento {100 * ok2 / len(hold):.1f}%")
    print([(w, " ".join(base[w]), " ".join(conv(M[w]))) for w in sorted(hold) if ns(conv(M[w])) != ns(base[w])][:12])
    lex = {w: conv(p) for w, p in M.items()}; lex = {w: p for w, p in lex.items() if p}; lex.update({w: p for w, p in base.items() if len(p) or w in M}); verb = {w: conv(p) for w, p in V.items()}; caps = {w: conv(p) for w, p in CAPS.items()}
    BL = {}; prl = lambda l, c: [3, 0, 3, 7][len(c)] + sum(0 if (l in "aeiouy") == isv(x) else 2.5 for x in c)
    keys = sorted(w for w in lex if "'" not in w and 1 < len(w) < 24); ho = set(keys[::40]); aL = em([(w, lex[w]) for w in keys if w not in ho], 3, prl, 4); TL = train_ctx({(tuple(w), p): a for (w, p), a in aL.items()}, 2)
    pred = {w: stress(use_ctx(TL, w)) for w in ho}; print(f"letras -> som, {len(ho)} palavras fora: iguais {100 * sum(pred[w] == lex[w] for w in ho) / len(ho):.1f}% | sem acento {100 * sum(ns(pred[w]) == ns(lex[w]) for w in ho) / len(ho):.1f}% | contextos {len(TL)}")
    exc = {w: p for w, p in lex.items() if stress(use_ctx(TL, w)) != p}; print("palavras", len(lex), "guardadas", len(exc), "verbos", len(verb), "siglas", len(caps), "bytes ~", sum(len(w) + len(p) + 2 for w, p in exc.items()))
    pickle.dump(em([(w, lex[w]) for w in keys], 3, prl, 4), open(H + "/alinhado.pkl", "wb"))      # all words, for exporta.py
    pickle.dump(dict(lex=lex, exc=exc, verb=verb, caps=caps, TL=TL, ORD=ORD, flap=flap), open(H + "/tabelas.pkl", "wb"))
    print("flap", [(w, a[1], a[0]) for w in ("it", "at", "that", "out", "but", "what", "not", "get", "about", "went") for a in [(sum(n for (x, nv, e), n in flap.items() if x == w and nv and e == "ɾ|0"), sum(n for (x, nv, e), n in flap.items() if x == w and nv))]])
