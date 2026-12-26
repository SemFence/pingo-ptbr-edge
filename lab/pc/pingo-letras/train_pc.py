import sys, os, pickle, random, time, math, json, torch, torch.nn as nn, torch.nn.functional as F
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from model import Config, AttnBlock, ConvBlock, RMSNorm
S, name, steps = sys.argv[1], sys.argv[2], int(sys.argv[3]); dev = "cuda" if torch.cuda.is_available() else "mps"; torch.manual_seed(1); random.seed(1); P = pickle.load(open(S + "/prep.pkl", "rb")); D, chunks, letters = P["data"], P["chunks"], P["letters"]
class Sep(nn.Module):                                   # depthwise conv + two pointwise layers
    def __init__(s, w, ff, k=9): super().__init__(); s.n = RMSNorm(w); s.dw = nn.Conv1d(w, w, k, padding=k // 2, groups=w, bias=False); s.up = nn.Linear(w, ff, bias=False); s.down = nn.Linear(ff, w, bias=False)
    def forward(s, x, keep): h = s.dw((s.n(x) * keep).transpose(1, 2)).transpose(1, 2); return x + s.down(F.silu(s.up(h)))
class Net(nn.Module):
    def __init__(s, kind):
        super().__init__(); c = Config(width=64, ff=128); s.w = w = 64 if kind == "atual" else int(kind[1:].split("x")[0]); s.emb = nn.Embedding(len(letters), w, padding_idx=0); s.norm = RMSNorm(w); s.head = nn.Linear(w, len(chunks))
        s.blocks = nn.ModuleList([AttnBlock(c) if i % 2 == 0 else ConvBlock(c, 2 ** (i // 2)) for i in range(6)] if kind == "atual" else [Sep(w, 2 * w) for _ in range(int(kind.split("x")[1]))])
    def forward(s, x, n):
        b, t = x.shape; keep = (torch.arange(t, device=x.device)[None] < n[:, None]).unsqueeze(-1).float(); h = s.emb(x) * keep; m = (keep.squeeze(-1) > 0)[:, None, None, :].expand(b, 1, t, t)
        for k in s.blocks: h = (k(h, m) if isinstance(k, AttnBlock) else k(h, keep)) * keep
        return s.head(s.norm(h))
net = Net(name).to(dev); size = sum(p.numel() for n, p in net.named_parameters() if not n.startswith("head"))
def batch(items):
    n = max(len(e[0]) for e in items); n = (n + 15) // 16 * 16; x = torch.zeros(len(items), n, dtype=torch.long); y = torch.zeros(len(items), n, dtype=torch.long)
    for i, e in enumerate(items): x[i, :len(e[0])] = torch.tensor(e[0]); y[i, :len(e[1])] = torch.tensor(e[1])
    return x.to(dev), y.to(dev), torch.tensor([len(e[0]) for e in items]).to(dev)
def evaluate(q=None):
    net.eval(); out = {}
    if q:                                                # weights rounded to q bits per row, as in the firmware
        keep = {n: p.data.clone() for n, p in net.named_parameters()}; top = 2 ** (q - 1) - 1
        for n, p in net.named_parameters():
            if p.dim() > 1 and not n.startswith("head"): s = p.data.abs().flatten(1).amax(1).clamp(min=1e-9).view(-1, *[1] * (p.dim() - 1)) / top; p.data = (p.data / s).round().clamp(-top, top) * s
    with torch.no_grad():
        for k in ("minimax", "texto_novo", "palavras_novas"):
            bad = badns = rules = tot = 0; ex = []; es = sorted(D[k], key=lambda e: len(e[0]))
            for i in range(0, len(es), 128):
                x, y, n = batch(es[i:i + 128]); p = net(x, n).argmax(-1).cpu().tolist()
                for e, q_ in zip(es[i:i + 128], p):
                    for a, b, w, ref, ru in e[2]:
                        got = " ".join(c for c in (chunks[j] for j in q_[a:b]) if c not in ("∅", "_")); tot += 1; rules += ru != ref; badns += got.replace("ˈ", "") != ref.replace("ˈ", "")
                        if got != ref: bad += 1; ex.append(f"{w}: {got} (dic: {ref})")
            out[k] = dict(palavras=tot, erro=round(100 * bad / tot, 2), erro_sem_tonica=round(100 * badns / tot, 2), so_regras=round(100 * rules / tot, 2)); out[k]["ex"] = ex
    if q:
        for n, p in net.named_parameters(): p.data = keep[n]
    net.train(); return out
base = D["train"] + D["train_lex"] * 3; L = [len(e[0]) for e in base]; W = (max(L) + 15) // 16 * 16
X = torch.zeros(len(base), W, dtype=torch.long); Y = torch.zeros(len(base), W, dtype=torch.long)      # whole training set lives on the GPU
for i, e in enumerate(base): X[i, :L[i]] = torch.tensor(e[0]); Y[i, :L[i]] = torch.tensor(e[1])
X, Y, LT = X.to(dev), Y.to(dev), torch.tensor(L).to(dev); train = list(range(len(base))); opt = torch.optim.AdamW(net.parameters(), lr=3e-3, weight_decay=0.01, betas=(0.9, 0.98)); t0 = time.time(); step = 0
while step < steps:
    random.shuffle(train)
    for i in range(0, len(train) - 6400, 6400):
        chunk = sorted(train[i:i + 6400], key=lambda e: L[e]); bs = [chunk[j:j + 64] for j in range(0, 6400, 64)]; random.shuffle(bs)
        for b in bs:
            for g in opt.param_groups: g["lr"] = 3e-3 * min(1, step / 300) * (0.5 + 0.5 * math.cos(math.pi * min(1, step / steps))) + 1e-5
            m = (max(L[e] for e in b) + 15) // 16 * 16; ix = torch.tensor(b).to(dev); x, y, n = X[ix, :m], Y[ix, :m], LT[ix]; loss = F.cross_entropy(net(x, n).flatten(0, 1), y.flatten(), ignore_index=0); opt.zero_grad(set_to_none=True); loss.backward(); nn.utils.clip_grad_norm_(net.parameters(), 1.0); opt.step(); step += 1
            if step % 2000 == 0: r = evaluate(); print(f"{name} passo {step} perda {loss.item():.4f} {time.time() - t0:.0f}s", {k: v["erro"] for k, v in r.items()}, flush=True)
            if step >= steps: break
        if step >= steps: break
r = evaluate(); r4 = evaluate(4); torch.save(net.state_dict(), f"{S}/{name}.pt"); json.dump(dict(nome=name, parametros=size, float=r, bits4=r4), open(f"{S}/{name}.json", "w", encoding="utf-8"), ensure_ascii=False)
print("FIM", name, size, {k: {a: b for a, b in v.items() if a != "ex"} for k, v in r.items()}, "4 bits:", {k: v["erro"] for k, v in r4.items()}, flush=True)
