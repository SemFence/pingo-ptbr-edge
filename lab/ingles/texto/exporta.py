"""tabelas.pkl -> c/en_dados.h. Keeps only the words the C rules get wrong, using the same steps as en_texto.c (suffixes, then letter contexts)."""
import pickle, sys, os, json; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import monta, re, heapq, collections; from monta import use_ctx, stress, SYM, SID, isv, fit, ORD
sys.path.insert(0, H + "/../ferramenta"); import faz_dicionario as dic
ORD[:] = [(0, 0), (0, 1), (1, 1), (1, 2), (2, 2), (2, 3), (3, 3), (3, 4)]     # one more letter each step: a tree
D = pickle.load(open(H + "/tabelas.pkl", "rb")); lex = D["lex"]; TL = monta.train_ctx(pickle.load(open(H + "/alinhado.pkl", "rb")), 3); exc = {}; USED = set(re.findall(r"[a-z']+", " ".join(json.loads(l)["text"] for l in open(H + "/../dados/annotations/v4/train.jsonl")).lower()))
# words that tiny-voca never shows: a different weak vowel is noise of the conversion, not worth a line
WEAK = {"ɐ": "ə", "ɪ": "ə", "ᵻ": "ə", "ʌ": "ə", "i": "ə", "oːɹ": "ɔːɹ", "ɔː": "ɑː", "ɔ": "ɑː", "ɾ": "t", "ʔ": "t"}
clas = lambda p: tuple((WEAK.get(a, a) if q != "1" or a not in ("ʌ", "ɪ", "i") else a, q == "1") for a, q in (x.split("|") for x in p))
_R = {}
def regra(w):
    if w not in _R: _R[w] = stress(use_ctx(TL, w))
    return _R[w]
# CMUdict: words that misaki lacks. NOMES=lista keeps the names of people and places that the system word lists or nomes_eua.txt (common US names, from Faker, MIT) have, NOMES=tudo all 74 thousand, NOMES=0 none
NOMES = os.environ.get("NOMES", "lista"); CMU = pickle.load(open(H + "/nomes.pkl", "rb")) if NOMES != "0" else {}
if NOMES == "lista": L_ = {x.strip().lower() for f in ("propernames", "web2") for x in open("/usr/share/dict/" + f) if x[0].isupper()} | set(open(H + "/nomes_eua.txt").read().split()); CMU = {w: p for w, p in CMU.items() if w in L_ or (w.endswith("s") and w[:-1] in L_)}
print("nomes do CMUdict:", len(CMU)); lex.update({w: p for w, p in CMU.items() if w not in lex})
lex = {w: p for w, p in lex.items() if len(w) < 32 and len(p) < 40}
def suf(w):                                             # stem candidates: (stem, kind)
    if w.endswith("ies") and len(w) > 4: yield w[:-3] + "y", "S"
    if w.endswith("ing") and len(w) > 6: yield w[:-3], "G"; yield w[:-3] + "e", "G"
    if w.endswith("ed") and len(w) > 5: yield w[:-2], "D"; yield w[:-1], "D"
    if w.endswith("s") and not w.endswith("ss") and len(w) > 4: yield w[:-1], "S"
def join(p, k):
    e = p[-1].split("|")[0]
    if k == "G": return p + ("ɪ|0", "ŋ|0")
    if k == "D": return p + (("ᵻ|0", "d|0") if e in ("t", "d") else ("t|0",) if e in ("p", "k", "f", "s", "ʃ", "tʃ", "θ") else ("d|0",))
    return p + (("ᵻ|0", "z|0") if e in ("s", "z", "ʃ", "ʒ", "tʃ", "dʒ") else ("s|0",) if e in ("p", "t", "k", "f", "θ") else ("z|0",))
PLURAL = int(os.environ.get("PLURAL", 1))
def pron(w):
    if w in exc: return exc[w]
    if "'" in w:
        a, b = w.split("'", 1); return join(pron(a), "S") if b == "s" and a else pron(a) if not b and a else pron(w.replace("'", ""))
    for s, k in suf(w):
        if s in exc: return join(exc[s], k)
    if PLURAL and w.endswith("s") and len(w) > 4 and w[-2] not in "siu": return join(regra(w[:-1]), "S")      # not known: read the singular, then add the ending
    return regra(w)
def ruim(w): p, q = pron(w), lex[w]; return p != q if w in USED else clas(p) != clas(q)
for w in sorted(lex, key=lambda w: (len(w), w)):        # short words first, so stems are known before their inflections
    if w.replace("'", "") and ruim(w): exc[w] = lex[w]
bad = [w for w in lex if w.replace("'", "") and ruim(w)]
while bad: exc.update({w: lex[w] for w in bad}); bad = [w for w in lex if w.replace("'", "") and ruim(w)]
if __name__ == "__main__":
    E = {w: p for w, p in exc.items()}; E.update({w + "~": p for w, p in D["verb"].items()}); E.update({"^" + w.lower(): p for w, p in D["caps"].items() if len(p) < 40})
    J = lambda t: tuple(fit(x.strip("1"), "1" if "1" in x else "0") for x in t.split())
    com = {w for l in ("dados/annotations/v4/train.jsonl",) for w in __import__("re").findall(r"\b[a-z]{2,3}\b", " ".join(json.loads(x)["text"] for x in open(H + "/../" + l)))}
    E.update({"^" + w: lex[w] for w in com if w in lex and set(w) & set("aeiouy") and w not in ("us", "it", "ad", "id", "pc", "ai", "tv")}); E["^vat"] = lex["vat"]; E["^it"] = lex["it"]
    E.update({k: J(v) for k, v in {"^json": "dʒ eɪ1 s ə n", "json": "dʒ eɪ1 s ə n", "wi": "w aɪ1", "fi": "f aɪ1", "wifi": "w aɪ1 f aɪ", "^gif": "ɡ ɪ1 f", "^ram": "ɹ æ1 m", "cafe": "k æ f eɪ1", "miz": "m ɪ1 z", "beth": "b ɛ1 θ"}.items()})
    A = lambda t, n, v: f"static const {t} {n}[] = {{{','.join(map(str, v))}}};\n"
    def monta_dic(E):                                   # the same coder as ferramenta/faz_dicionario.py; also kept as a file
        d = dic.monta({w: tuple(SID[x] for x in p) for w, p in E.items()}, lambda w: tuple(SID[x] for x in regra(w)), {k for w in lex for k in (w, w + "~", "^" + w)} | {t for w in lex for t, _ in suf(w)}); feitos.append(d); print(d["n"], "palavras,", round((len(d["pal"]) + 2 * len(d["blo"])) / 1024, 1), "KiB")
        return f"#define EN_NPAL {d['n']}\n#define EN_NBLO {len(d['blo'])}\n#define EN_PASSO {d['passo']}\n" + A("int16_t", "en_blo", d["blo"]) + A("uint8_t", "en_pal", d["pal"]) + "".join(A("uint16_t", f"en_hs{i}", h[0]) + A("uint16_t", f"en_hn{i}", h[1]) for i, h in zip((0, 2, 3), d["hf"]))
    feitos = []
    grande = monta_dic(E)
    # the small dictionary: only what is needed to say right the words seen at least MIN times in the training texts of tiny-voca
    freq = collections.Counter(re.findall(r"[a-z']+", " ".join(json.loads(x)["text"].lower() for x in open(H + "/../dados/annotations/v4/train.jsonl"))))
    APARELHOS = "wifi wi fi json cafe bluetooth celsius fahrenheit humidity thermostat garage router firmware voltage sensor disconnected unlocked calibrating initializing"
    def pequeno(MIN):
        P = {k: p for k, p in E.items() if k[0] == "^"}; escreve = re.findall(r"[a-z']+", " ".join(re.findall(r'"([^"\\]*)"', open(H + "/../c/en_texto.c").read())).lower())      # capitals, and all that en_palavras can write
        for w in list(freq) + escreve + APARELHOS.split():
            if freq[w] < MIN and w in freq: continue
            for k in (w, w + "~", "^" + w):
                if k in E: P[k] = E[k]
            if w not in E:
                b = w.split("'")[0]; b in E and P.update({b: E[b]}); z = next((t for t, _ in suf(w) if t in E), None); z and P.update({z: E[z]})
        if os.environ.get("PEQ_NOMES", "1") == "1":                    # the most common first and last names, only where the rules get them wrong
            for w in open(H + "/nomes_comuns.txt").read().split():
                if w in E: P[w] = E[w]
        for w in open(H + "/frequentes.txt").read().split()[:int(os.environ.get("PEQ_FREQ", 99999))]:      # everyday words, by use (frequentes.txt)
            if w in E: P[w] = E[w]
        return monta_dic(P)
    for m in map(int, os.environ.get("TESTA", "").split()): open(f"{os.environ['SAI']}/peq{m}.h", "w").write(pequeno(m))
    peq = pequeno(int(os.environ.get("MIN", 1)))
    # contexts as a tree, nodes in breadth-first order: letter | last sibling 32 | has children 64 | has a sound 128
    ch = sorted({c for c in TL.values()}); ci = {c: i for i, c in enumerate(ch)}; assert len(ch) < 256; raiz = {}
    def caminho(k, s):
        x = ORD[k][0]; r, h = [s[x]], 0
        for a, b in ORD[1:k + 1]:
            if b > h: r.append(s[x + b]); h = b
            else: r.append(s[x - a])
        return r
    for (k, s), c in TL.items():
        n = raiz
        for q in caminho(k, s): n = n.setdefault(q, {})
        n["som"] = ci[c]
    no, som, fila, ini = [], [], collections.deque([raiz]), []; lt = lambda q: 26 if q == "<" else 27 if q == ">" else ord(q) - 97
    while fila:
        f = fila.popleft(); fs = sorted((q for q in f if q != "som"), key=lt); ini.append(len(no))
        for i, q in enumerate(fs):
            filho = any(z != "som" for z in f[q]); no.append(lt(q) | (i == len(fs) - 1) << 5 | filho << 6 | ("som" in f[q]) << 7)
            if "som" in f[q]: som.append(f[q]["som"])
            if filho: fila.append(f[q])
    assert len(no) < 65536; rf = [sum(1 for x in no[:0])]; rs = [0]
    for i in range(0, len(no), 32): rf.append(rf[-1] + sum(x >> 6 & 1 for x in no[i:i + 32])); rs.append(rs[-1] + sum(x >> 7 for x in no[i:i + 32]))
    no += [0] * 8; co, cb = [], bytearray()
    for c in ch: co.append(len(cb)); cb += bytes(SID[x] for x in c) + b"\0"
    base = [s.split("|")[0] for s in SYM]; alt = lambda i, q: next((SID[f"{base[i]}|{z}"] for z in (q, "2", "1", "0") if f"{base[i]}|{z}" in SID), i) if i else 0
    fl = [0] + [(1 if SYM[i][0].isalpha() else 0) | (2 if SYM[i][0].isalpha() and isv(SYM[i]) else 0) | (4 if base[i] in ("ə", "ɚ", "ᵻ", "ɐ", "əl") else 0) | (int(SYM[i][-1]) << 4) for i in range(1, len(SYM))]
    R = SID["ɹ|0"]; cut = [0] * len(SYM)                # linking r: what the vowel becomes when a vowel follows
    for i in range(1, len(SYM)):
        a, s = SYM[i].split("|")
        if a in ("ɚ", "ɜː", "aɪɚ"): cut[i] = i
        elif a in ("ɔːɹ", "ɑːɹ", "ʊɹ", "ɛɹ", "ɪɹ", "oːɹ") and f"{a[:-1]}|{s}" in SID: cut[i] = SID[f"{a[:-1]}|{s}"]
    nm = dict(a="eɪ", b="b iː", c="s iː", d="d iː", e="iː", f="ɛ f", g="dʒ iː", h="eɪ tʃ", i="aɪ", j="dʒ eɪ", k="k eɪ", l="ɛ l", m="ɛ m", n="ɛ n", o="oʊ", p="p iː", q="k j uː", r="ɑːɹ", s="ɛ s", t="t iː", u="j uː", v="v iː", w="d ʌ b əl j uː", x="ɛ k s", y="w aɪ", z="z iː"); L = bytearray(); lo = []
    for c in sorted(nm): lo.append(len(L)); f1 = [True]; L += bytes(SID[fit(x, "1" if isv(x) and not f1.pop() is None and not f1.append(None) else "0")] if isv(x) and f1[0] else SID[fit(x, "0")] for x in nm[c].split()) + b"\0"
    o = "/* generated by texto/exporta.py. Pronunciations: tiny-voca (CC BY 4.0, Muhammed Nazeem) and misaki (Apache-2.0, hexgrad) */\n#pragma once\n#include <stdint.h>\n"
    S = {"BOS": "<bos>|0", "EOS": "<eos>|0", "SP": "<sp>|0", "PONTO": ".|0", "VIRG": ",|0", "PERG": "?|0", "EXCL": "!|0", "PV": ";|0", "R": "ɹ|0", "T": "t|0", "FLAP": "ɾ|0", "Z": "z|0", "S": "s|0", "D": "d|0", "IH": "ᵻ|0", "I": "ɪ|0", "NG": "ŋ|0", "SCHWA": "ə|0", "U": "ʊ|0"}
    o += "".join(f"#define EN_{k} {SID[v]}\n" for k, v in S.items()) + f"#define EN_NSIM {len(SYM)}\n#if defined EN_DICIONARIO_PEQUENO\n{peq}#elif !defined EN_SEM_DICIONARIO\n{grande}#endif\n"
    voiceless = [SYM[i][:-2] in ("p", "t", "k", "f", "θ") for i in range(len(SYM))]; sib = [SYM[i][:-2] in ("s", "z", "ʃ", "ʒ", "tʃ", "dʒ") for i in range(len(SYM))]
    o += A("uint8_t", "en_tipo", fl) + A("uint8_t", "en_surdo", map(int, voiceless)) + A("uint8_t", "en_sib", [2 if s and SYM[i][:-2] in ("s", "ʃ", "tʃ") else int(s) for i, s in enumerate(sib)]) + A("uint8_t", "en_liga", cut) + A("uint8_t", "en_ac1", [alt(i, "1") for i in range(len(SYM))]) + A("uint8_t", "en_ac2", [alt(i, "2") for i in range(len(SYM))]) + A("uint8_t", "en_letra", L) + A("uint8_t", "en_letra_i", lo)
    o += A("uint8_t", "en_no", no) + A("uint16_t", "en_no_f", rf) + A("uint16_t", "en_no_s", rs) + A("uint16_t", "en_ini", ini[::8]) + A("uint8_t", "en_no_som", som) + A("uint16_t", "en_som_i", co) + A("uint8_t", "en_som_b", cb)
    regras_id = dic.soma(b"".join(bytes(v) for v in (no, som, cb)) + ("\n".join(SYM)).encode()); o = o.replace("#if defined EN_DICIONARIO_PEQUENO", f"#define EN_REGRAS {regras_id:#x}\n#if defined EN_DICIONARIO_PEQUENO", 1)      # a file is only good for the rules it was made for
    open(H + "/../c/en_dados.h", "w").write(o)
    os.makedirs(H + "/../dicionarios", exist_ok=True)
    for n, d in zip(("completo", "pequeno"), feitos[:1] + feitos[-1:]): open(f"{H}/../dicionarios/{n}.dic", "wb").write(dic.arquivo(d, regras_id))
    tam = dict(arvore=len(no), sons=len(som) + 2 * len(co) + len(cb), saltos=2 * (len(rf) + len(rs) + len(ini[::8])), tabelas=7 * len(SYM)); print("regras:", " ".join(f"{k} {v / 1024:.1f}" for k, v in tam.items()), f"| TOTAL {sum(tam.values()) / 1024:.1f} KiB, fora o dicionario")
    with open(H + "/confere.tsv", "w") as f:
        for w in sorted(lex)[::7]:
            if w.replace("'", ""): f.write(w + "\t" + " ".join(str(SID[x]) for x in E.get(w) or pron(w)) + "\n")
