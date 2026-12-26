#!/usr/bin/env python3
"""Turns a list of words into a dictionary file (.dic) for the English Pingo. Only needs Python 3.

    faz_dicionario.py palavras.txt -o meu.dic            your words, to use together with the main dictionary
    faz_dicionario.py cmudict.dict -o tudo.dic --sozinho a whole dictionary, to replace the main one (skips what the rules already read right)
    faz_dicionario.py --ver meu.dic gustavo obex         what the file says about these words

One word per line, then its sounds, separated by spaces. Two ways of writing the sounds, which may be mixed:
    gustavo  G UW0 S T AA1 V OW0        ARPAbet, as in CMUdict (0 no stress, 1 main, 2 secondary)
    gustavo  ɡ uː s t ɑː1 v oʊ          the sounds of SONS.md, with 1 or 2 after the stressed vowel
A word in CAPITALS with the sounds of SONS.md also answers when it is written in capitals (NASA). Lines that start with # or ;;; are ignored."""
import argparse, collections, heapq, json, os, re, struct, sys, unicodedata
H = os.path.dirname(os.path.abspath(__file__)); FIM, VER, RICE, VERSAO = 63, 62, 7, 1; MAXP, MAXS = 31, 39
# ---------------------------------------------------------------- the file
def hs(w, x):
    for c in w.encode(): x = (x ^ c) * 16777619 & 0xffffffff
    x ^= x >> 15; x = x * 0x85ebca6b & 0xffffffff; return x ^ x >> 13
H1, H2 = (lambda w: hs(w, 2166136261)), (lambda w: hs(w, 77) & 0xffff)       # words are not spelled out: bucket + 12-bit fingerprint
def soma(b, h=2166136261):
    for c in b: h = (h ^ c) * 16777619 & 0xffffffff
    return h
letras = lambda w: "".join(c for c in w if c.isalpha())
def ops(a, b):                                          # what to change in the rules' answer: [(sounds kept, op)], op = 2 * sound + (1: insert, 0: replace), 0: delete
    n, m = len(a), len(b); d = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1): d[i][j] = i + j if not i or not j else min(d[i - 1][j - 1] + (a[i - 1] != b[j - 1]), d[i - 1][j] + 1, d[i][j - 1] + 1)
    o, i, j = [], n, m
    while i or j:
        if i and j and a[i - 1] == b[j - 1] and d[i][j] == d[i - 1][j - 1]: o.append(-1); i -= 1; j -= 1
        elif i and j and d[i][j] == d[i - 1][j - 1] + 1: o.append(2 * b[j - 1]); i -= 1; j -= 1
        elif i and d[i][j] == d[i - 1][j] + 1: o.append(0); i -= 1
        else: o.append(2 * b[j - 1] + 1); j -= 1
    r, k = [], 0
    for x in o[::-1]:
        if x < 0: k += 1
        else: r.append((k, x)); k = 0
    return r
def huff(c):                                            # canonical, at most 15 bits
    c = dict(c)
    for s in (0, 1):
        if len(c) < 2: c.setdefault(s, 1)
    while True:
        h = [(n, i, (s,)) for i, (s, n) in enumerate(sorted(c.items()))]; heapq.heapify(h); L = collections.Counter(); u = len(h)
        while len(h) > 1:
            a, b = heapq.heappop(h), heapq.heappop(h)
            for s in a[2] + b[2]: L[s] += 1
            heapq.heappush(h, (a[0] + b[0], u, a[2] + b[2])); u += 1
        if max(L.values()) <= 15: break
        c = {s: n // 2 + 1 for s, n in c.items()}
    o = sorted(L, key=lambda s: (L[s], s)); C, v, l = {}, 0, 0
    for s in o: v <<= L[s] - l; l = L[s]; C[s] = (v, l); v += 1
    return o, [sum(L[s] == q for s in o) for q in range(16)], C
def monta(E, regra, conhecidas=None):
    """E {word: sound ids}, regra(word) -> ids. conhecidas: words that will be asked and must not be mistaken for one of E; without it every entry carries 16 more bits"""
    ks = sorted(E); NB = max(1, len(ks) // 16); lugar = lambda w: (H1(w) * NB >> 32, H1(w) & 4095); bal = [[] for _ in range(NB)]; dono = collections.defaultdict(list)
    for w in ks: dono[lugar(w)].append(w); bal[lugar(w)[0]].append(w)
    if conhecidas is None: ver = set(ks)
    else:
        ver = {w for v in dono.values() if len(v) > 1 for w in v}      # words that would be mistaken for a stored one: that entry carries 16 more bits
        choca = [w for w in conhecidas if w not in E and lugar(w) in dono]; ver |= {w for n in choca for w in dono[lugar(n)]}; print("com verificacao extra", len(ver), "| ainda confundidas", sum(any(H2(n) == H2(w) for w in dono[lugar(n)]) for n in choca))
    seq = []
    for v in bal:
        v.sort(key=lambda w: (lugar(w)[1], w)); q, ant = [(0, len(v))], 0
        for w in v: f = lugar(w)[1]; q += [(4, f - ant)] + ([(2, VER), (5, H2(w))] if w in ver else []) + [y for k, x in ops(regra(letras(w)), E[w]) for y in ((2, k), (3, x))] + [(2, FIM)]; ant = f
        seq.append(q)
    HF = [huff(collections.Counter(x for q in seq for t, x in q if t == z)) for z in (0, 2, 3)]; cod = {0: HF[0], 2: HF[1], 3: HF[2]}; blob, off = bytearray(), []
    for q in seq:
        off.append(len(blob)); v = nb = 0
        for t, x in q:
            if t == 4: c, l = ((1 << (x >> RICE)) - 1 << 1) << RICE | x & (1 << RICE) - 1, (x >> RICE) + 1 + RICE
            elif t == 5: c, l = x, 16
            else: c, l = cod[t][2][x]
            v = v << l | c; nb += l
        v <<= -nb % 8; blob += v.to_bytes((nb + 7) // 8, "big")
    PASSO = len(blob) // len(off); dif = [o - i * PASSO for i, o in enumerate(off)]; assert max(map(abs, dif)) < 32768; blob += b"\0\0\0\0"
    return dict(n=len(ks), passo=PASSO, blo=dif, pal=bytes(blob), hf=[(h[0], h[1]) for h in HF])
def arquivo(d, regras):                                 # 40 bytes of header, code lengths, code symbols, bucket places, words
    u16 = lambda v: struct.pack(f"<{len(v)}H", *v); c = struct.pack("<IIIHHHH", len(d["blo"]), d["passo"], d["n"], *(len(s) for s, _ in d["hf"]), 0) + b"".join(u16(n) for _, n in d["hf"]) + b"".join(u16(s) for s, _ in d["hf"]) + struct.pack(f"<{len(d['blo'])}h", *d["blo"]) + d["pal"]
    c += b"\0" * (-len(c) % 4); return b"PDIC" + struct.pack("<IIII", VERSAO, regras, 20 + len(c), soma(c)) + c
class Arquivo:                                          # the same steps as en_texto.c, to check what was written
    def __init__(s, b, regra, regras):
        if b[:4] != b"PDIC": raise SystemExit("nao e um dicionario do Pingo")
        v, r, n, c = struct.unpack_from("<IIII", b, 4)
        if v != VERSAO or r != regras: raise SystemExit("este arquivo foi feito para outra versao das regras de leitura: gere de novo")
        if n > len(b) or soma(b[20:n]) != c: raise SystemExit("arquivo estragado")
        s.nb, s.passo, s.n, *k = struct.unpack_from("<IIIHHH", b, 20); p = 40; s.hn = [struct.unpack_from("<16H", b, p + 32 * i) for i in range(3)]; p += 96; s.hs = []
        for q in k: s.hs.append(struct.unpack_from(f"<{q}H", b, p)); p += 2 * q
        s.blo = struct.unpack_from(f"<{s.nb}h", b, p); s.pal = b[p + 2 * s.nb:n]; s.regra = regra
    def bits(s, n):
        v = 0
        for _ in range(n): v = v << 1 | s.pal[s.b >> 3] >> 7 - (s.b & 7) & 1; s.b += 1
        return v
    def code(s, i):
        c = f = a = 0
        for l in range(1, 16):
            c |= s.bits(1); k = s.hn[i][l]
            if c - f < k: return s.hs[i][a + c - f]
            a += k; f = f + k << 1; c <<= 1
        return 0
    def __call__(s, w):
        h = H1(w); a = h * s.nb >> 32; s.b = 8 * (a * s.passo + s.blo[a]); f = 0
        for _ in range(s.code(0)):
            while s.bits(1): f += 1 << RICE
            f += s.bits(RICE); hit = f == h & 4095; k = s.code(1)
            if f > h & 4095: return None
            if k == VER: hit &= s.bits(16) == H2(w); k = s.code(1)
            b = s.regra(letras(w)) if hit else (); o = []; at = 0
            while k != FIM:
                x = s.code(2); o += b[at:at + k]; at += k
                if x > 1: o.append(x >> 1)
                at += not x & 1; k = s.code(1)
            if hit: return tuple(o) + tuple(b[at:])
        return None
# ---------------------------------------------------------------- the reading rules, from c/en_dados.h
class Regras:
    def __init__(s, cab):
        t = open(cab).read(); num = lambda n: int(re.search(rf"#define EN_{n} (\w+)", t)[1], 0); s.id = num("REGRAS"); s.c = {n: num(n) for n in ("T", "D", "I", "NG", "IH", "Z", "S")}
        for n in ("tipo", "surdo", "sib", "ac1", "ac2", "no", "no_f", "no_s", "ini", "no_som", "som_i", "som_b"): setattr(s, n, list(map(int, re.search(rf" en_{n}\[\] = \{{([^}}]*)\}}", t)[1].split(","))))
        s.memo = {}
    def __call__(s, w):
        if w in s.memo: return s.memo[w]
        o = []; n = len(w); no = s.no
        for i in range(n):
            at, best = 0, -1
            for k in range(8):
                j = i + (0, 1, -1, 2, -2, 3, -3, 4)[k]; c = 26 if j < 0 else 27 if j >= n else ord(w[j]) - 97
                while no[at] & 31 != c and not no[at] & 32: at += 1
                v = no[at]
                if v & 31 != c: break
                if v & 128: best = at
                if not v & 64: break
                g = s.no_f[at >> 5] + sum(x >> 6 & 1 for x in no[at & ~31:at]) + 1; at = s.ini[g >> 3]; g &= 7
                while g: g -= no[at] >> 5 & 1; at += 1
            if best >= 0:
                q = s.som_i[s.no_som[s.no_s[best >> 5] + sum(x >> 7 for x in no[best & ~31:best])]]
                while s.som_b[q]: o.append(s.som_b[q]); q += 1
        one = two = full = first = -1
        for i, x in enumerate(o):
            if s.tipo[x] & 2:
                a = s.tipo[x] >> 4; first = i if first < 0 else first
                if a == 1:
                    if one < 0: one = i
                    else: o[i] = s.ac2[x]
                if a == 2 and two < 0: two = i
                if not s.tipo[x] & 4 and full < 0: full = i
        if one < 0 <= first: j = two if two >= 0 else full if full >= 0 else first; o[j] = s.ac1[o[j]]
        s.memo[w] = tuple(o); return s.memo[w]
    def junta(s, p, k):                                 # adds -s, -ed, -ing
        e, c = p[-1], s.c
        if k == "G": return p + (c["I"], c["NG"])
        if k == "D": return p + ((c["IH"], c["D"]) if e in (c["T"], c["D"]) else (c["T"],) if s.surdo[e] or s.sib[e] == 2 else (c["D"],))
        return p + ((c["IH"], c["Z"]) if s.sib[e] else (c["S"],) if s.surdo[e] else (c["Z"],))
    def palavra(s, w, D):                               # what the program says for w when it only has D
        if w in D: return D[w]
        if "'" in w:
            a, b = w.split("'", 1); p = s.palavra(a, D) if a and b in ("s", "") else s.palavra(w.replace("'", ""), D); return s.junta(p, "S") if a and b == "s" and p else p
        for z, k in raizes(w):
            if z in D: return s.junta(D[z], k)
        if w.endswith("s") and len(w) > 4 and w[-2] not in "siu": p = s(w[:-1]); return s.junta(p, "S") if p else p
        return s(w)
def raizes(w):                                          # stem candidates: (stem, kind)
    if w.endswith("ies") and len(w) > 4: yield w[:-3] + "y", "S"
    if w.endswith("ing") and len(w) > 6: yield w[:-3], "G"; yield w[:-3] + "e", "G"
    if w.endswith("ed") and len(w) > 5: yield w[:-2], "D"; yield w[:-1], "D"
    if w.endswith("s") and not w.endswith("ss") and len(w) > 4: yield w[:-1], "S"
# ---------------------------------------------------------------- written sounds -> ids
VJ = {"AO", "AA", "EH", "IH", "UH", "AY", "AW"}; ORDEM = [(0, 0), (0, 1), (1, 1), (1, 2), (2, 2), (2, 3), (3, 3), (3, 4), (4, 5), (5, 7)]
def arpa(p):                                            # ARPAbet: sounds that the voice has as one symbol
    o = []
    for i, x in enumerate(p):
        a = x.rstrip("012"); v = i + 1 < len(p) and p[i + 1][-1].isdigit()
        if x == "R" and o and o[-1].rstrip("012") in VJ and not v: o[-1] = o[-1].rstrip("012") + "R" + o[-1][-1]
        elif x == "L" and o and o[-1] == "AH0" and not v: o[-1] = "AHL0"
        else: o.append(x); a == "ER" and v and o.append("R")
    return tuple(o)
class Sons:
    def __init__(s, j): s.sim = j["simbolos"]; s.id = {x: i for i, x in enumerate(s.sim)}; s.base = {x.split("|")[0] for x in s.sim if x[0].isalpha()}; s.cod = {x: chr(0x4E00 + i) for i, x in enumerate(j["cmu_sons"])}; s.T = j["cmu"]
    def fit(s, a, q): return next(s.id[f"{a}|{z}"] for z in (q, "2", "1", "0") if f"{a}|{z}" in s.id)
    def vogal(s, i): return s.sim[i][0] in "aɑæɐʌəɛɜɪiɔoʊuᵻeɚ"
    def acento(s, p):                                   # exactly one main stress when there is a vowel
        n = lambda i: s.sim[p[i]].split("|"); p = list(p); v = [i for i, x in enumerate(p) if s.vogal(x)]; one = [i for i in v if n(i)[1] == "1"]
        if v and not one: j = next((i for i in v if n(i)[1] == "2"), next((i for i in v if n(i)[0] not in ("ə", "ɚ", "ᵻ", "ɐ", "əl")), v[0])); p[j] = s.fit(n(j)[0], "1")
        for i in one[1:]: p[i] = s.fit(n(i)[0], "2")
        return tuple(p)
    def de_arpa(s, t):
        t = [x + "0" if x in ("AA", "AE", "AH", "AO", "AW", "AY", "EH", "ER", "EY", "IH", "IY", "OW", "OY", "UH", "UW") else x for x in t]; q = arpa(t); ruim = [x for x in q if x not in s.cod]
        if ruim: raise ValueError("som desconhecido: " + " ".join(ruim))
        w = "".join(s.cod[x] for x in q); x = "<" * 5 + w + ">" * 7; o = []
        for i in range(5, 5 + len(w)):
            for k in range(len(ORDEM) - 1, -1, -1):
                a, b = ORDEM[k]; r = s.T.get(f"{k}{x[i - a:i + b + 1]}")
                if r is not None: o += r; break
        return s.acento(o)
    def de_sons(s, t):
        o = []
        for x in t:
            a, q = (x[:-1], x[-1]) if x[-1] in "012" else (x, "0"); a = unicodedata.normalize("NFC", a).replace("g", "ɡ"); a = a if a in s.base else unicodedata.normalize("NFD", a)
            if a not in s.base: raise ValueError(f"som desconhecido: {x} (veja SONS.md)")
            o.append(s.fit(a, q))
        return s.acento(o)
def le(f, sons):
    E, ruins = {}, []
    for n, l in enumerate(open(f, encoding="utf-8-sig", errors="replace"), 1):
        l = l.split("#")[0].strip()
        if not l or l.startswith(";;;"): continue
        w, *t = l.split(); w0 = unicodedata.normalize("NFD", w.replace("’", "'")).encode("ascii", "ignore").decode(); w = w0.lower(); cmu = bool(t) and all(re.fullmatch("[A-Z]{1,2}[012]?", x) for x in t)
        if re.search(r"\(\d+\)$", w): continue          # CMUdict: other ways of saying the same word; the first one stays
        try:
            if not t: raise ValueError("faltam os sons")
            if not re.fullmatch(r"[a-z]+(?:'[a-z]+)*'?", w): raise ValueError("a palavra so pode ter letras e apostrofo")
            if len(w) > MAXP: raise ValueError(f"palavra com mais de {MAXP} letras")
            p = sons.de_arpa(t) if cmu else sons.de_sons(t)
            if not 0 < len(p) <= MAXS: raise ValueError(f"mais de {MAXS} sons")
        except ValueError as e: ruins.append(f"{f}:{n}: {w0}: {e}"); continue
        if not cmu and len(w0) > 1 and w0.isupper(): E["^" + w] = p
        E.setdefault(w, p) if cmu else E.__setitem__(w, p)
    return E, ruins
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("listas", nargs="*"); ap.add_argument("-o", "--saida"); ap.add_argument("--sozinho", action="store_true", help="vai no lugar do dicionario principal: deixa de fora o que as regras ja acertam"); ap.add_argument("--ver", metavar="ARQUIVO.dic"); ap.add_argument("--regras", default=H + "/../c/en_dados.h"); a = ap.parse_args()
    R = Regras(a.regras); sons = Sons(json.load(open(H + "/sons.json", encoding="utf-8"))); fala = lambda p: " ".join(x.split("|")[0] + x[-1].replace("0", "") for x in (sons.sim[i] for i in p))
    if a.ver:
        A = Arquivo(open(a.ver, "rb").read(), R, R.id); print(f"{A.n} palavras")
        for w in a.listas: p = A(w.lower()); print(w, "|", fala(p) if p else "nao esta no arquivo")
        return
    if not a.listas or not a.saida: ap.error("diga a lista de palavras e o arquivo de saida (-o)")
    E, ruins = {}, []
    for f in a.listas: e, r = le(f, sons); E.update(e); ruins += r
    for r in ruins[:20]: print(r, file=sys.stderr)
    if ruins: print(f"{len(ruins)} linhas recusadas", file=sys.stderr)
    if not E: raise SystemExit("nenhuma palavra para gravar")
    todas = len(E)
    if a.sozinho:
        D = {}; falta = sorted(E, key=lambda w: (len(w), w))
        while falta:                                    # keeps what would come out wrong; a stem that enters may change its inflections, so look again
            for w in falta:
                if w[0] == "^" or R.palavra(w, D) != E[w]: D[w] = E[w]
            falta = [w for w in E if w not in D and R.palavra(w, D) != E[w]]
        E = D
        if not E: raise SystemExit("as regras ja leem todas certo: nao precisa de arquivo")
    b = arquivo(monta(E, R), R.id); A = Arquivo(b, R, R.id); erradas = [w for w in E if A(w) != E[w]]
    if erradas: raise SystemExit(f"erro interno: {len(erradas)} palavras nao voltaram iguais, ex. {erradas[:5]}")
    open(a.saida, "wb").write(b); print(f"{a.saida}: {todas} palavras lidas, {len(E)} gravadas, {len(b) / 1024:.1f} KiB")
    if ruins: sys.exit(2)
if __name__ == "__main__": main()
