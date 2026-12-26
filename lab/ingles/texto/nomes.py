"""CMUdict (BSD, Carnegie Mellon) -> the phones of the dataset, for words that misaki does not have, names above all. Writes texto/nomes.pkl {word: phones}.
Same method as monta.py: aligned on the words that tiny-voca reads, a sound may only become what it usually becomes there."""
import collections, os, pickle, re, sys; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import monta as m
C = {}
for l in open(H + "/../dados/cmudict/cmudict.dict", encoding="utf-8"):
    w, *p = l.split("#")[0].split()
    if re.fullmatch(r"[a-z]+(?:'[a-z]+)*", w): C.setdefault(w, p)
sys.path.insert(0, H + "/../ferramenta"); from faz_dicionario import arpa as junta
if __name__ == "__main__":
    cnt = collections.defaultdict(collections.Counter)
    for s in m.words("train"):
        for w, p, nv in s: cnt[w][m.split_r(p) if nv else p] += 1
    lex = pickle.load(open(H + "/tabelas.pkl", "rb"))["lex"]; base = {w: c.most_common(1)[0][0] for w, c in cnt.items()}; com = sorted(w for w in base if w in C and base[w]); hold = set(com[::10]); nu = lambda c: tuple(x.split("|")[0] for x in c); raiz = lambda s: s.rstrip("012")
    al = m.em([(junta(C[w]), base[w]) for w in com if w not in hold], 2, lambda a, c: [9, 0, 3, 7][len(c)] + sum(0 if a[-1].isdigit() == m.isv(x) else 2.5 for x in c), 5, 1)
    pode = collections.defaultdict(collections.Counter)
    for (w, _), a in al.items():
        for s, c in zip(w, a): pode[raiz(s)][nu(c)] += 1
    pode = {s: {c for c, n in t.items() if n >= .05 * sum(t.values())} for s, t in pode.items()}
    U = sorted({s for p in C.values() for s in junta(p)}); code = {s: chr(0x4E00 + i) for i, s in enumerate(U)}
    T = m.train_ctx({(tuple(code[s] for s in w), p): a for (w, p), a in al.items() if all(nu(c) in pode[raiz(s)] for s, c in zip(w, a))}, 2); conv = lambda w: m.stress(m.use_ctx(T, tuple(code[s] for s in junta(C[w]))))
    W = {"ɐ": "ə", "ɪ": "ə", "ᵻ": "ə", "ʌ": "ə", "i": "ə", "iː": "ə", "oːɹ": "ɔːɹ", "ɔː": "ɑː", "ɔ": "ɑː", "ɾ": "t", "ʔ": "t"}; fr = lambda p: [W.get(x, x) for x in nu(p)]
    import json; json.dump(dict(simbolos=m.SYM, cmu_sons=U, cmu={f"{k}{x}": [m.SID[z] for z in c] for (k, x), c in T.items()}), open(H + "/../ferramenta/sons.json", "w"), ensure_ascii=False, separators=(",", ":"))      # for faz_dicionario.py
    print("palavras reservadas", len(hold), "| iguais sem acento %.1f%%" % (100 * sum(nu(conv(w)) == nu(base[w]) for w in hold) / len(hold)), "| iguais fora vogais fracas %.1f%%" % (100 * sum(fr(conv(w)) == fr(base[w]) for w in hold) / len(hold)))
    print([(w, " ".join(nu(base[w])), " ".join(nu(conv(w)))) for w in sorted(hold) if fr(conv(w)) != fr(base[w])][:14])
    N = {w: conv(w) for w in C if w not in lex and len(w) < 32}; pickle.dump(N, open(H + "/nomes.pkl", "wb")); print(len(N), "palavras novas"); print([(w, " ".join(nu(N[w]))) for w in "jerry louise natasha toby reynolds sonya zena simon mohammed alvarez quixote thorndyke udo".split()])
