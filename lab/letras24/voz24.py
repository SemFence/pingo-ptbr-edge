"""Acoustic model straight from letters. Same recipe as pingo/train.py; data stay on the GPU. Text-only batches teach pronunciation (that head is dropped)."""
import argparse, json, math, pickle, random, time, os, sys, numpy as np, torch, torch.nn as nn, torch.nn.functional as F
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from leve import build
p = argparse.ArgumentParser(); p.add_argument("nome"); p.add_argument("--modo", default="letras"); p.add_argument("--width", type=int, default=64); p.add_argument("--steps", type=int, default=40000); p.add_argument("--aux", type=float, default=0.0); p.add_argument("--batch", type=int, default=16); p.add_argument("--lr", type=float, default=3e-4); p.add_argument("--layers", type=int, default=6); p.add_argument("--enc", default="atual"); p.add_argument("--ff", type=int); p.add_argument("--dur", type=int, default=64, help="width of the duration predictor"); p.add_argument("--q4", type=int, default=0, help="steps at the end with 4-bit weights"); p.add_argument("--init"); p.add_argument("--pre", type=int, default=0, help="text-only steps before the voice"); p.add_argument("--seed", type=int, default=42); a = p.parse_args()
dev = "cuda" if torch.cuda.is_available() else "mps"; torch.cuda.set_per_process_memory_fraction(0.29) if dev == "cuda" else None; random.seed(a.seed); torch.manual_seed(a.seed); P = pickle.load(open("../pingo-letras/prep2.pkl", "rb")); txt, chunks, letters = P["data"], P["chunks"], P["letters"]; k = "l" if a.modo == "letras" else "p"
def load(split):
    z = np.load(f"voz24_{split}.npz"); n = torch.from_numpy(z[k + "_n"]).long(); nf = torch.from_numpy(z["nf"]).long(); T = lambda x: torch.from_numpy(z[x]).to(dev)
    st = T("p_st") if k == "p" else torch.zeros(len(z["l_tok"]), dtype=torch.int16, device=dev)
    return dict(tok=T(k + "_tok"), st=st, cls=T("l_cls") if k == "l" else None, dur=T(k + "_dur"), f=T("feats"), n=n.tolist(), nf=nf.tolist(), on=torch.cat([torch.zeros(1).long(), n.cumsum(0)]), of=torch.cat([torch.zeros(1).long(), nf.cumsum(0)]), voice=torch.from_numpy(z["voice"]).long())
def gather(flat, off, ln, size): i = off[:, None] + torch.arange(size, device=dev)[None]; m = torch.arange(size, device=dev)[None] < ln[:, None]; return flat[i.clamp(max=len(flat) - 1)], m
def get(D, ids):
    ix = torch.tensor(ids); n = torch.tensor([D["n"][i] for i in ids]); nf = torch.tensor([D["nf"][i] for i in ids]); on, of, vo = D["on"][ix].to(dev), D["of"][ix].to(dev), D["voice"][ix].to(dev); Lm, Fm = int(n.max()), int(nf.max()); n, nf = n.to(dev), nf.to(dev)
    t, m = gather(D["tok"], on, n, Lm); r = lambda x: gather(x, on, n, Lm)[0].long() * m; f, fm = gather(D["f"], of, nf, Fm); return t.long() * m, r(D["st"]), vo, n, r(D["dur"]), f.float() * fm[..., None], r(D["cls"]) if D["cls"] is not None else None
def order(D, size, shuffle):
    idx = list(range(len(D["n"])));
    if shuffle: random.shuffle(idx)
    out = []
    for i in range(0, len(idx), size * 50): c = sorted(idx[i:i + size * 50], key=lambda e: D["nf"][e]); out += [c[j:j + size] for j in range(0, len(c), size)]
    if shuffle: random.shuffle(out)
    return out
tr, va = load("train"), load("validation"); cfg = dict(width=a.width, ff=a.ff or 2 * a.width, vocab=len(letters) if k == "l" else 128, text_layers=a.layers, enc=a.enc, feature_dim=24, dur_width=a.dur); net = build(cfg).to(dev); s = tr["f"][torch.randperm(len(tr["f"]), device=dev)[:1000000]].float(); net.f_mean.copy_(s.mean(0)); net.f_std.copy_(s.std(0) + 1e-3)
head = nn.Linear(a.width, len(chunks)).to(dev); size = sum(q.numel() for q in net.parameters()); print(f"{a.nome}: {len(tr['n'])} clipes, {size} parametros", flush=True)
from leve import q4_on, q4_off
if a.init: d0 = torch.load(a.init, map_location=dev, weights_only=True); net.load_state_dict(d0["model"]); head.load_state_dict(d0["head"])
params = list(net.parameters()) + (list(head.parameters()) if a.aux else []); opt = torch.optim.AdamW(params, lr=a.lr, betas=(0.9, 0.98), weight_decay=0.01, fused=dev == "cuda")
if a.aux:
    base = txt["train"] + txt["train_lex"] * 3; TL = [len(e[0]) for e in base]; W = max(TL); TX = torch.zeros(len(base), W, dtype=torch.uint8); TY = torch.zeros(len(base), W, dtype=torch.uint8)
    for i, e in enumerate(base): TX[i, :TL[i]] = torch.tensor(e[0], dtype=torch.uint8); TY[i, :TL[i]] = torch.tensor(e[1], dtype=torch.uint8)
    TX, TY = TX.to(dev), TY.to(dev)
def textgen(size=48):
    while True:
        o = random.sample(range(len(base)), len(base))
        for i in range(0, len(o), size * 50):
            c = sorted(o[i:i + size * 50], key=lambda e: TL[e]); bs = [c[j:j + size] for j in range(0, len(c), size)]; random.shuffle(bs); yield from bs
def losses(b):
    tok, st, vo, n, dur, f, cls = b; z, ld, fm = net(tok, st, vo, n, dur); m = fm.unsqueeze(-1).float(); lf = (F.smooth_l1_loss(z, (f[:, :z.shape[1]] - net.f_mean) / net.f_std, reduction="none") * m).sum() / (m.sum() * 24)
    tm = (torch.arange(tok.shape[1], device=dev)[None] < n[:, None]).float(); return lf, (((ld - torch.log1p(dur.float())) ** 2) * tm).sum() / tm.sum()
def pron(key):
    es = sorted(txt[key], key=lambda e: len(e[0])); bad = tot = 0
    for i in range(0, len(es), 128):
        c = es[i:i + 128]; m = max(len(e[0]) for e in c); x = torch.zeros(len(c), m, dtype=torch.long)
        for r, e in enumerate(c): x[r, :len(e[0])] = torch.tensor(e[0])
        x = x.to(dev); q = head(net.encode(x, x * 0, x[:, 0] * 0, torch.tensor([len(e[0]) for e in c], device=dev))[0]).argmax(-1).cpu().tolist()
        for e, g in zip(c, q):
            for u, v, w, ref in e[3]: tot += 1; bad += " ".join(t for t in (chunks[j] for j in g[u:v]) if t not in ("∅", "_")) != ref
    return round(100 * bad / tot, 2)
if a.pre:                                             # learns to read before learning to speak
    o2 = torch.optim.AdamW(params, lr=3e-3, betas=(0.9, 0.98), weight_decay=0.01, fused=dev == "cuda"); t0 = time.time(); tg = textgen(64)
    for s2 in range(1, a.pre + 1):
        for g in o2.param_groups: g["lr"] = 3e-3 * min(1, s2 / 300) * (0.5 + 0.5 * math.cos(math.pi * s2 / a.pre)) + 1e-5
        i = next(tg); m = max(TL[e] for e in i); ix = torch.tensor(i, device=dev); x = TX[ix, :m].long(); h = net.encode(x, x * 0, torch.randint(0, 2, (len(i),), device=dev), torch.tensor([TL[e] for e in i], device=dev))[0]
        loss = F.cross_entropy(head(h).flatten(0, 1), TY[ix, :m].long().flatten(), ignore_index=0); o2.zero_grad(set_to_none=True); loss.backward(); nn.utils.clip_grad_norm_(params, 1.0); o2.step()
        if s2 % 5000 == 0 or s2 == a.pre:
            with torch.no_grad(): print(f"{a.nome} leitura {s2} {s2 / (time.time() - t0):.0f} it/s", {c: pron(c) for c in ("minimax", "texto_novo", "palavras_novas")}, flush=True)
val = order(va, 16, False); step, best, t0, tg = 0, 9, time.time(), textgen() if a.aux else None
while step < a.steps:
    for ids in order(tr, a.batch, True):
        lr = a.lr * min(1, (step + 1) / 200) * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * min(1, step / a.steps))))
        for g in opt.param_groups: g["lr"] = lr
        if a.q4 and step == a.steps - a.q4: best = 9
        q4 = q4_on(net) if step >= a.steps - a.q4 else None
        lf, ld = losses(get(tr, ids)); loss = lf + 0.1 * ld
        if a.aux:
            i = next(tg); m = max(TL[e] for e in i); ix = torch.tensor(i, device=dev); x = TX[ix, :m].long(); y = TY[ix, :m].long(); h = net.encode(x, x * 0, torch.randint(0, 2, (len(i),), device=dev), torch.tensor([TL[e] for e in i], device=dev))[0]; loss = loss + a.aux * F.cross_entropy(head(h).flatten(0, 1), y.flatten(), ignore_index=0)
        opt.zero_grad(set_to_none=True); loss.backward(); q4_off(q4); nn.utils.clip_grad_norm_(params, 1.0); opt.step(); step += 1
        if step in (200, 600): print(step, f"{step / (time.time() - t0):.1f} it/s", f"pico {torch.cuda.max_memory_allocated() / 2**20:.0f} MB, reservado {torch.cuda.memory_reserved() / 2**20:.0f} MB", flush=True)
        if step % 2000 == 0 or step == a.steps:
            net.eval(); q4 = q4_on(net) if step >= a.steps - a.q4 else None
            with torch.no_grad(): q = [torch.stack(losses(get(va, v))) for v in val]; lf, ld = torch.stack(q).mean(0).tolist(); pr = {c: pron(c) for c in ("minimax", "texto_novo", "palavras_novas")} if a.aux else ""
            q4_off(q4); net.train(); v = lf + 0.1 * ld; print(f"{a.nome} passo {step} feat {lf:.4f} dur {ld:.4f} total {v:.4f} {step / (time.time() - t0):.0f} it/s", pr, flush=True); d = dict(model=net.state_dict(), head=head.state_dict(), config=cfg, step=step, val=v, letters=letters if k == "l" else None, modo=a.modo); torch.save(d, f"voz_{a.nome}.last.pt")
            if v < best: best = v; torch.save(d, f"voz_{a.nome}.pt")
        if step >= a.steps: break
print("FIM", a.nome, size, "melhor", round(best, 4), flush=True)
