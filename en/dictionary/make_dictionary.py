#!/usr/bin/env python3
"""Turns a list of words into a dictionary file (.dic) for Pingo English. Only needs Python 3.

    make_dictionary.py words.txt -o mine.dic                  your words, used together with the built-in dictionary
    make_dictionary.py cmudict.dict -o all.dic --standalone   a whole dictionary, to use in place of the built-in one
                                                              (leaves out what the reading rules already get right)
    make_dictionary.py --show mine.dic pingo nasa           what the file says about these words

One word per line, then its sounds, separated by spaces. Two ways of writing the sounds, which may be mixed:
    pingo  P IH1 NG G OW0        ARPAbet, as in CMUdict (0 no stress, 1 main, 2 secondary)
    pingo  p ɪ1 ŋ ɡ oʊ           the sounds of SOUNDS.md, with 1 or 2 after the stressed vowel
A word in CAPITALS written with the sounds of SOUNDS.md also answers when the text has it in capitals (NASA).
Lines that start with # or ;;; are ignored.

How the file works: words are not spelled out. A hash picks a bucket (about 16 words) and a 12-bit fingerprint picks the
word in it. Each entry only stores how to correct the answer of the reading rules, packed with canonical Huffman codes.
"""
import argparse, collections, heapq, json, os, re, struct, sys, unicodedata
H = os.path.dirname(os.path.abspath(__file__))
END, CHECK, RICE, VERSION = 63, 62, 7, 1  # file format, see common/en_text.c
MAX_LETTERS, MAX_SOUNDS = 31, 39


def hash32(w, x):
    for c in w.encode():
        x = (x ^ c) * 16777619 & 0xffffffff
    x ^= x >> 15
    x = x * 0x85ebca6b & 0xffffffff
    return x ^ x >> 13
H1, H2 = lambda w: hash32(w, 2166136261), lambda w: hash32(w, 77) & 65535

def checksum(b, h=2166136261):
    for c in b:
        h = (h ^ c) * 16777619 & 0xffffffff
    return h
letters = lambda w: ''.join((c for c in w if c.isalpha()))

def ops(a, b):
    """What to change in the rules' answer a to get b: [(sounds kept, op)]; op 0 deletes, 2 * sound replaces, + 1 inserts."""
    n, m = len(a), len(b)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            d[i][j] = i + j if not i or not j else min(d[i - 1][j - 1] + (a[i - 1] != b[j - 1]), d[i - 1][j] + 1, d[i][j - 1] + 1)
    o, i, j = [], n, m
    while i or j:
        if i and j and (a[i - 1] == b[j - 1]) and (d[i][j] == d[i - 1][j - 1]):
            o.append(-1)
            i -= 1
            j -= 1
        elif i and j and (d[i][j] == d[i - 1][j - 1] + 1):
            o.append(2 * b[j - 1])
            i -= 1
            j -= 1
        elif i and d[i][j] == d[i - 1][j] + 1:
            o.append(0)
            i -= 1
        else:
            o.append(2 * b[j - 1] + 1)
            j -= 1
    r, k = [], 0
    for x in o[::-1]:
        if x < 0:
            k += 1
        else:
            r.append((k, x))
            k = 0
    return r

def huff(c):
    """Canonical Huffman codes of at most 15 bits: symbols in order, how many of each length, symbol -> (code, length)."""
    c = dict(c)
    for s in (0, 1):
        if len(c) < 2:
            c.setdefault(s, 1)
    while True:
        h = [(n, i, (s,)) for i, (s, n) in enumerate(sorted(c.items()))]
        heapq.heapify(h)
        L = collections.Counter()
        u = len(h)
        while len(h) > 1:
            a, b = heapq.heappop(h), heapq.heappop(h)
            for s in a[2] + b[2]:
                L[s] += 1
            heapq.heappush(h, (a[0] + b[0], u, a[2] + b[2]))
            u += 1
        if max(L.values()) <= 15:
            break
        c = {s: n // 2 + 1 for s, n in c.items()}
    o = sorted(L, key=lambda s: (L[s], s))
    C, v, l = {}, 0, 0
    for s in o:
        v <<= L[s] - l
        l = L[s]
        C[s] = v, l
        v += 1
    return (o, [sum((L[s] == q for s in o)) for q in range(16)], C)

def build(E, rule, known=None):
    """E is {word: sound ids} and rule(letters) gives what the reading rules say.

    known: words that will be asked and must not be mistaken for one of E. Without it, every entry carries 16 check bits.
    """
    ks = sorted(E)
    NB = max(1, len(ks) // 16)
    slot = lambda w: (H1(w) * NB >> 32, H1(w) & 4095)
    buckets = [[] for _ in range(NB)]
    owner = collections.defaultdict(list)
    for w in ks:
        owner[slot(w)].append(w)
        buckets[slot(w)[0]].append(w)
    if known is None:
        check = set(ks)
    else:
        check = {w for v in owner.values() if len(v) > 1 for w in v}
        clashes = [w for w in known if w not in E and slot(w) in owner]
        check |= {w for n in clashes for w in owner[slot(n)]}
        print('entries with check bits', len(check), '| still mistaken', sum((any((H2(n) == H2(w) for w in owner[slot(n)])) for n in clashes)))
    seq = []
    for v in buckets:
        v.sort(key=lambda w: (slot(w)[1], w))
        q, before = ([(0, len(v))], 0)
        for w in v:
            f = slot(w)[1]
            q += [(4, f - before)] + ([(2, CHECK), (5, H2(w))] if w in check else []) + [y for k, x in ops(rule(letters(w)), E[w]) for y in ((2, k), (3, x))] + [(2, END)]
            before = f
        seq.append(q)
    HF = [huff(collections.Counter((x for q in seq for t, x in q if t == z))) for z in (0, 2, 3)]
    codes = {0: HF[0], 2: HF[1], 3: HF[2]}
    blob, off = bytearray(), []
    for q in seq:
        off.append(len(blob))
        v = nb = 0
        for t, x in q:
            if t == 4:
                c, l = ((1 << (x >> RICE)) - 1 << 1 << RICE | x & (1 << RICE) - 1, (x >> RICE) + 1 + RICE)
            elif t == 5:
                c, l = x, 16
            else:
                c, l = codes[t][2][x]
            v = v << l | c
            nb += l
        v <<= -nb % 8
        blob += v.to_bytes((nb + 7) // 8, 'big')
    STEP = len(blob) // len(off)
    offsets = [o - i * STEP for i, o in enumerate(off)]
    assert max(map(abs, offsets)) < 32768
    blob += b'\x00\x00\x00\x00'
    return dict(n=len(ks), step=STEP, block_at=offsets, entries=bytes(blob), hf=[(h[0], h[1]) for h in HF])

def to_bytes(d, rules_id):
    u16 = lambda v: struct.pack(f'<{len(v)}H', *v)
    c = struct.pack('<IIIHHHH', len(d['block_at']), d['step'], d['n'], *(len(s) for s, _ in d['hf']), 0) + b''.join((u16(n) for _, n in d['hf'])) + b''.join((u16(s) for s, _ in d['hf'])) + struct.pack(f"<{len(d['block_at'])}h", *d['block_at']) + d['entries']
    c += b'\x00' * (-len(c) % 4)
    return b'PDIC' + struct.pack('<IIII', VERSION, rules_id, 20 + len(c), checksum(c)) + c

class File:
    """Reads a file with the same steps as common/en_text.c, to check what was written."""

    def __init__(s, b, rule, rules_id):
        if b[:4] != b'PDIC':
            raise SystemExit('not a Pingo dictionary')
        v, r, n, c = struct.unpack_from('<IIII', b, 4)
        if v != VERSION or r != rules_id:
            raise SystemExit('this file was made for other reading rules: make it again')
        if n > len(b) or checksum(b[20:n]) != c:
            raise SystemExit('damaged file')
        s.nb, s.step, s.n, *k = struct.unpack_from('<IIIHHH', b, 20)
        p = 40
        s.hn = [struct.unpack_from('<16H', b, p + 32 * i) for i in range(3)]
        p += 96
        s.hs = []
        for q in k:
            s.hs.append(struct.unpack_from(f'<{q}H', b, p))
            p += 2 * q
        s.block_at = struct.unpack_from(f'<{s.nb}h', b, p)
        s.entries = b[p + 2 * s.nb:n]
        s.rule = rule

    def bits(s, n):
        v = 0
        for _ in range(n):
            v = v << 1 | s.entries[s.b >> 3] >> 7 - (s.b & 7) & 1
            s.b += 1
        return v

    def code(s, i):
        c = f = a = 0
        for l in range(1, 16):
            c |= s.bits(1)
            k = s.hn[i][l]
            if c - f < k:
                return s.hs[i][a + c - f]
            a += k
            f = f + k << 1
            c <<= 1
        return 0

    def __call__(s, w):
        h = H1(w)
        a = h * s.nb >> 32
        s.b = 8 * (a * s.step + s.block_at[a])
        f = 0
        for _ in range(s.code(0)):
            while s.bits(1):
                f += 1 << RICE
            f += s.bits(RICE)
            hit = f == h & 4095
            k = s.code(1)
            if f > h & 4095:
                return None
            if k == CHECK:
                hit &= s.bits(16) == H2(w)
                k = s.code(1)
            b = s.rule(letters(w)) if hit else ()
            o = []
            at = 0
            while k != END:
                x = s.code(2)
                o += b[at:at + k]
                at += k
                if x > 1:
                    o.append(x >> 1)
                at += not x & 1
                k = s.code(1)
            if hit:
                return tuple(o) + tuple(b[at:])
        return None

class Rules:
    """The letter-to-sound rules, read from the tables of common/en_data.h."""

    def __init__(s, header):
        t = open(header).read()
        num = lambda n: int(re.search(f'#define EN_{n} (\\w+)', t)[1], 0)
        s.id = num('RULES')
        s.c = {n: num(n) for n in ('T', 'D', 'I', 'NG', 'IH', 'Z', 'S')}
        for n in ('kind', 'unvoiced', 'sib', 'stress1', 'stress2', 'node', 'node_children', 'node_sounds', 'child_at', 'node_sound', 'sound_at', 'sound_ids'):
            setattr(s, n, list(map(int, re.search(f' en_{n}\\[\\] = \\{{([^}}]*)\\}}', t)[1].split(','))))
        s.memo = {}

    def __call__(s, w):
        if w in s.memo:
            return s.memo[w]
        o = []
        n = len(w)
        node = s.node
        for i in range(n):
            at, best = 0, -1
            for k in range(8):
                j = i + (0, 1, -1, 2, -2, 3, -3, 4)[k]
                c = 26 if j < 0 else 27 if j >= n else ord(w[j]) - 97
                while node[at] & 31 != c and (not node[at] & 32):
                    at += 1
                v = node[at]
                if v & 31 != c:
                    break
                if v & 128:
                    best = at
                if not v & 64:
                    break
                g = s.node_children[at >> 5] + sum((x >> 6 & 1 for x in node[at & ~31:at])) + 1
                at = s.child_at[g >> 3]
                g &= 7
                while g:
                    g -= node[at] >> 5 & 1
                    at += 1
            if best >= 0:
                q = s.sound_at[s.node_sound[s.node_sounds[best >> 5] + sum((x >> 7 for x in node[best & ~31:best]))]]
                while s.sound_ids[q]:
                    o.append(s.sound_ids[q])
                    q += 1
        one = two = full = first = -1
        for i, x in enumerate(o):
            if s.kind[x] & 2:
                a = s.kind[x] >> 4
                first = i if first < 0 else first
                if a == 1:
                    if one < 0:
                        one = i
                    else:
                        o[i] = s.stress2[x]
                if a == 2 and two < 0:
                    two = i
                if not s.kind[x] & 4 and full < 0:
                    full = i
        if one < 0 <= first:
            j = two if two >= 0 else full if full >= 0 else first
            o[j] = s.stress1[o[j]]
        s.memo[w] = tuple(o)
        return s.memo[w]

    def join(s, p, k):
        """Adds -s, -ed or -ing."""
        e, c = p[-1], s.c
        if k == 'G':
            return p + (c['I'], c['NG'])
        if k == 'D':
            return p + ((c['IH'], c['D']) if e in (c['T'], c['D']) else (c['T'],) if s.unvoiced[e] or s.sib[e] == 2 else (c['D'],))
        return p + ((c['IH'], c['Z']) if s.sib[e] else (c['S'],) if s.unvoiced[e] else (c['Z'],))

    def word(s, w, D):
        """What the engine says for w when it only has the entries D."""
        if w in D:
            return D[w]
        if "'" in w:
            a, b = w.split("'", 1)
            p = s.word(a, D) if a and b in ('s', '') else s.word(w.replace("'", ''), D)
            return s.join(p, 'S') if a and b == 's' and p else p
        for z, k in stems(w):
            if z in D:
                return s.join(D[z], k)
        if w.endswith('s') and len(w) > 4 and (w[-2] not in 'siu'):
            p = s(w[:-1])
            return s.join(p, 'S') if p else p
        return s(w)

def stems(w):
    """Words that w may come from: (stem, ending)."""
    if w.endswith('ies') and len(w) > 4:
        yield (w[:-3] + 'y', 'S')
    if w.endswith('ing') and len(w) > 6:
        yield (w[:-3], 'G')
        yield (w[:-3] + 'e', 'G')
    if w.endswith('ed') and len(w) > 5:
        yield (w[:-2], 'D')
        yield (w[:-1], 'D')
    if w.endswith('s') and (not w.endswith('ss')) and (len(w) > 4):
        yield (w[:-1], 'S')
VJ = {'AO', 'AA', 'EH', 'IH', 'UH', 'AY', 'AW'}
ORDER = [(0, 0), (0, 1), (1, 1), (1, 2), (2, 2), (2, 3), (3, 3), (3, 4), (4, 5), (5, 7)]

def arpa(p):
    """Joins the ARPAbet pairs that the voice has as one symbol (AO R, AH0 L...)."""
    o = []
    for i, x in enumerate(p):
        a = x.rstrip('012')
        v = i + 1 < len(p) and p[i + 1][-1].isdigit()
        if x == 'R' and o and (o[-1].rstrip('012') in VJ) and (not v):
            o[-1] = o[-1].rstrip('012') + 'R' + o[-1][-1]
        elif x == 'L' and o and (o[-1] == 'AH0') and (not v):
            o[-1] = 'AHL0'
        else:
            o.append(x)
            a == 'ER' and v and o.append('R')
    return tuple(o)

class Sounds:

    def __init__(s, j):
        s.symbols = j['symbols']
        s.id = {x: i for i, x in enumerate(s.symbols)}
        s.base = {x.split('|')[0] for x in s.symbols if x[0].isalpha()}
        s.codes = {x: chr(19968 + i) for i, x in enumerate(j['cmu_sounds'])}
        s.T = j['cmu']

    def fit(s, a, q):
        return next((s.id[f'{a}|{z}'] for z in (q, '2', '1', '0') if f'{a}|{z}' in s.id))

    def is_vowel(s, i):
        return s.symbols[i][0] in 'aɑæɐʌəɛɜɪiɔoʊuᵻeɚ'

    def fix_stress(s, p):
        """Exactly one main stress when there is a vowel."""
        n = lambda i: s.symbols[p[i]].split('|')
        p = list(p)
        v = [i for i, x in enumerate(p) if s.is_vowel(x)]
        one = [i for i in v if n(i)[1] == '1']
        if v and (not one):
            j = next((i for i in v if n(i)[1] == '2'), next((i for i in v if n(i)[0] not in ('ə', 'ɚ', 'ᵻ', 'ɐ', 'əl')), v[0]))
            p[j] = s.fit(n(j)[0], '1')
        for i in one[1:]:
            p[i] = s.fit(n(i)[0], '2')
        return tuple(p)

    def from_arpabet(s, t):
        t = [x + '0' if x in ('AA', 'AE', 'AH', 'AO', 'AW', 'AY', 'EH', 'ER', 'EY', 'IH', 'IY', 'OW', 'OY', 'UH', 'UW') else x for x in t]
        q = arpa(t)
        bad = [x for x in q if x not in s.codes]
        if bad:
            raise ValueError('unknown sound: ' + ' '.join(bad))
        w = ''.join((s.codes[x] for x in q))
        x = '<' * 5 + w + '>' * 7
        o = []
        for i in range(5, 5 + len(w)):
            for k in range(len(ORDER) - 1, -1, -1):
                a, b = ORDER[k]
                r = s.T.get(f'{k}{x[i - a:i + b + 1]}')
                if r is not None:
                    o += r
                    break
        return s.fix_stress(o)

    def from_sounds(s, t):
        o = []
        for x in t:
            a, q = (x[:-1], x[-1]) if x[-1] in '012' else (x, '0')
            a = unicodedata.normalize('NFC', a).replace('g', 'ɡ')
            a = a if a in s.base else unicodedata.normalize('NFD', a)
            if a not in s.base:
                raise ValueError(f'unknown sound: {x} (see SOUNDS.md)')
            o.append(s.fit(a, q))
        return s.fix_stress(o)

def read(f, sounds):
    E, bad = {}, []
    for n, l in enumerate(open(f, encoding='utf-8-sig', errors='replace'), 1):
        l = l.split('#')[0].strip()
        if not l or l.startswith(';;;'):
            continue
        w, *t = l.split()
        w0 = unicodedata.normalize('NFD', w.replace('’', "'")).encode('ascii', 'ignore').decode()
        w = w0.lower()
        cmu = bool(t) and all((re.fullmatch('[A-Z]{1,2}[012]?', x) for x in t))
        if re.search('\\(\\d+\\)$', w):
            continue  # CMUdict: other ways of saying the same word; the first one stays
        try:
            if not t:
                raise ValueError('no sounds')
            if not re.fullmatch("[a-z]+(?:'[a-z]+)*'?", w):
                raise ValueError('only letters and apostrophes')
            if len(w) > MAX_LETTERS:
                raise ValueError(f'more than {MAX_LETTERS} letters')
            p = sounds.from_arpabet(t) if cmu else sounds.from_sounds(t)
            if not 0 < len(p) <= MAX_SOUNDS:
                raise ValueError(f'more than {MAX_SOUNDS} sounds')
        except ValueError as e:
            bad.append(f'{f}:{n}: {w0}: {e}')
            continue
        if not cmu and len(w0) > 1 and w0.isupper():
            E['^' + w] = p
        E.setdefault(w, p) if cmu else E.__setitem__(w, p)
    return (E, bad)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('lists', nargs='*')
    ap.add_argument('-o', '--output')
    ap.add_argument('--standalone', action='store_true', help='to use in place of the built-in dictionary: leaves out what the rules already get right')
    ap.add_argument('--show', metavar='FILE.dic')
    ap.add_argument('--rules', default=H + '/../common/en_data.h')
    a = ap.parse_args()
    R = Rules(a.rules)
    sounds = Sounds(json.load(open(H + '/sounds.json', encoding='utf-8')))
    show = lambda p: ' '.join((x.split('|')[0] + x[-1].replace('0', '') for x in (sounds.symbols[i] for i in p)))
    if a.show:
        A = File(open(a.show, 'rb').read(), R, R.id)
        print(f'{A.n} words')
        for w in a.lists:
            p = A(w.lower())
            print(w, '|', show(p) if p else 'not in the file')
        return
    if not a.lists or not a.output:
        ap.error('give the word list and the output file (-o)')
    E, bad = {}, []
    for f in a.lists:
        e, r = read(f, sounds)
        E.update(e)
        bad += r
    for r in bad[:20]:
        print(r, file=sys.stderr)
    if bad:
        print(f'{len(bad)} lines refused', file=sys.stderr)
    if not E:
        raise SystemExit('no words to write')
    everything = len(E)
    if a.standalone:
        D = {}
        missing = sorted(E, key=lambda w: (len(w), w))
        while missing:  # a stem that enters may change its inflections, so look again
            for w in missing:
                if w[0] == '^' or R.word(w, D) != E[w]:
                    D[w] = E[w]
            missing = [w for w in E if w not in D and R.word(w, D) != E[w]]
        E = D
        if not E:
            raise SystemExit('the rules already read all of them right: no file needed')
    b = to_bytes(build(E, R), R.id)
    A = File(b, R, R.id)
    wrong = [w for w in E if A(w) != E[w]]
    if wrong:
        raise SystemExit(f'internal error: {len(wrong)} words did not come back the same, e.g. {wrong[:5]}')
    open(a.output, 'wb').write(b)
    print(f'{a.output}: {everything} words read, {len(E)} written, {len(b) / 1024:.1f} KiB')
    if bad:
        sys.exit(2)
if __name__ == '__main__':
    main()