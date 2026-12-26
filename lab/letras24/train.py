"""Treina o vocoder hn.
  etapa 1 (--gan 0): distância de energia espectral (dois sorteios de ruído por exemplo), features reais
  etapa 2 (--gan 1): + discriminadores de espectrograma; metade das features é a PREVISTA pelo acústico do edge
python train.py --data DADOS --out SAIDA --steps N [--gan 1 --init ckpt --pred 0.5]"""
import argparse, copy, json, math, os, time, torch, torch.nn as nn, torch.nn.functional as F
from torch.nn.utils.parametrizations import weight_norm
from hn import HN, count, HOP
from data import Pack

ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); ap.add_argument("--val"); ap.add_argument("--out", required=True); ap.add_argument("--steps", type=int, default=20000); ap.add_argument("--batch", type=int, default=32)
ap.add_argument("--frames", type=int, default=80); ap.add_argument("--lr", type=float, default=2e-3); ap.add_argument("--gan", type=int, default=0); ap.add_argument("--pred", type=float, default=0.0); ap.add_argument("--init"); ap.add_argument("--rec", type=float, default=2.0)
ap.add_argument("--mem", type=float, default=0.6); ap.add_argument("--device", default="cuda"); ap.add_argument("--c", type=int, default=48); ap.add_argument("--minutes", type=float, default=1e9); ap.add_argument("--every", type=int, default=1000); a = ap.parse_args()
dev = a.device; torch.cuda.set_per_process_memory_fraction(a.mem) if dev == "cuda" else None; os.makedirs(a.out, exist_ok=True); torch.manual_seed(0); last = f"{a.out}/last.pt"
tr = Pack(a.data, dev); va = Pack(a.val, dev) if a.val else tr
RES = [(2048, 360, 1800), (1536, 240, 1200), (768, 120, 600), (384, 60, 300), (192, 30, 150)]; WIN = {w: torch.hann_window(w, device=dev) for _, _, w in RES}


def spec(x, r): n, h, w = r; return torch.stft(x, n, h, w, WIN[w], center=False, return_complex=True).abs() / WIN[w].sum() * 2


def dist(A, B, ref):
    """Por resolução: L1 da magnitude (relativo ao alvo) + norma L2 do log por quadro; as duas são distâncias de tipo negativo."""
    return sum((x - y).abs().mean() / (z.mean() + 1e-4) + ((torch.log(x + 1e-4) - torch.log(y + 1e-4)).pow(2).mean(1) + 1e-6).sqrt().mean() for x, y, z in zip(A, B, ref)) / len(RES)


def energy(o, y):
    S = [[spec(x, r) for r in RES] for x in (*o, y)]; return 2 * 0.5 * (dist(S[0], S[2], S[2]) + dist(S[1], S[2], S[2])) - dist(S[0], S[1], S[2]), S


class Disc(nn.Module):
    def __init__(self, r, c=32):
        super().__init__(); self.r = r; ks = [(1, c, (5, 7), (2, 1)), (c, c, (5, 3), (2, 1)), (c, c, (5, 3), (2, 2)), (c, c, (3, 3), (2, 1)), (c, c, (3, 3), (2, 2))]
        self.l = nn.ModuleList(weight_norm(nn.Conv2d(i, o, k, s, (k[0] // 2, k[1] // 2))) for i, o, k, s in ks); self.o = weight_norm(nn.Conv2d(c, 1, 3, 1, 1))

    def forward(self, s):
        x = (torch.log(s + 1e-4) + 6)[:, None] / 3; fm = []
        for l in self.l: x = F.leaky_relu(l(x), 0.1); fm.append(x)
        return self.o(x), fm


m = HN(c=a.c, e=2 * a.c).to(dev); sm = tr.real[::50].float(); m.net.mean.copy_(sm.mean(0)[:, None]); m.net.std.copy_(sm.std(0)[:, None])
DR = [0, 2, 3]; ds = nn.ModuleList(Disc(r) for r in DR).to(dev)
og = torch.optim.AdamW(m.net.parameters(), a.lr, betas=(0.8, 0.99), weight_decay=1e-3); od = torch.optim.AdamW(ds.parameters(), 2e-4 if a.gan else 1e-9, betas=(0.8, 0.99)); step = 0
if a.init: m.net.load_state_dict(torch.load(a.init, map_location=dev)["ema"])
ema = copy.deepcopy(m.net)
if os.path.exists(last): c = torch.load(last, map_location=dev); m.net.load_state_dict(c["net"]); ema.load_state_dict(c["ema"]); og.load_state_dict(c["og"]); od.load_state_dict(c["od"]); ds.load_state_dict(c["ds"]); step = c["step"]; print("retomado no passo", step, flush=True)
lr = lambda s: a.lr * min(1, (s + 1) / 200) * (0.5 * (1 + math.cos(math.pi * min(1, s / a.steps))) * 0.95 + 0.05); C = 8; cut = lambda x: x[:, C * HOP:-C * HOP]
print(count(m.net), "parâmetros |", len(tr.meta), "clipes |", round(len(tr.real) / 360000, 2), "h | gan", a.gan, "| previstas", a.pred, flush=True)


@torch.no_grad()
def validate():
    g = torch.Generator().manual_seed(1); w = HN(**m.net.cfg).to(dev); w.net.load_state_dict(ema.state_dict()); torch.manual_seed(1); r = []
    for p in (0.0, 1.0): v = [energy([cut(x) for x in w(f, f0, 2)], cut(y))[0].item() for f, f0, y in (va.batch(32, a.frames + 2 * C, p, g) for _ in range(8))]; r.append(sum(v) / len(v))
    torch.manual_seed(step); return r


t0 = time.time(); s0 = step; acc = {}; log = open(f"{a.out}/log.jsonl", "a")
while step < a.steps and (time.time() - t0) / 60 < a.minutes:
    for q in og.param_groups: q["lr"] = lr(step)
    f, f0, y = tr.batch(a.batch, a.frames + 2 * C, a.pred); o = [cut(x) for x in m(f, f0, 2)]; y = cut(y); rec, S = energy(o, y); loss = rec; rc = {"rec": rec}
    if a.gan:
        dl = 0
        for d, r in zip(ds, DR): dr, df = d(S[2][r])[0], d(S[0][r].detach())[0]; dl = dl + F.relu(1 - dr).mean() + F.relu(1 + df).mean()
        od.zero_grad(); dl.backward(); torch.nn.utils.clip_grad_norm_(ds.parameters(), 10); od.step(); adv = fm = 0
        for d, r in zip(ds, DR):
            df, ff = d(S[0][r]); adv = adv - df.mean()
            with torch.no_grad(): _, fr = d(S[2][r])
            fm = fm + sum((p - q).abs().mean() / (q.abs().mean() + 1e-4) for p, q in zip(ff, fr)) / len(fr)
        loss = a.rec * rec + (adv + fm) / len(DR); rc.update(d=dl / len(DR), adv=adv / len(DR), fm=fm / len(DR))
    og.zero_grad(); loss.backward(); gn = torch.nn.utils.clip_grad_norm_(m.net.parameters(), 5.0)
    if torch.isfinite(gn): og.step()
    step += 1
    with torch.no_grad():
        for p, q in zip(ema.parameters(), m.net.parameters()): p.lerp_(q, 1 / min(1000, step + 1))
    for k, v in rc.items(): acc[k] = acc.get(k, 0) + v.detach()
    if step % a.every == 0 or step == a.steps or step - s0 in (50, 200):
        n = a.every if step % a.every == 0 else 1; vr, vp = validate(); rec_ = dict(passo=step, **{k: round(float(v) / max(1, (step - s0 - 1) % a.every + 1), 4) for k, v in acc.items()}, val_real=round(vr, 4), val_prev=round(vp, 4), its=round((step - s0) / (time.time() - t0), 1), min=round((time.time() - t0) / 60, 1))
        print(json.dumps(rec_), flush=True); log.write(json.dumps(rec_) + "\n"); log.flush()
        if step % a.every == 0 or step == a.steps: acc = {}
        ck = dict(net=m.net.state_dict(), ema=ema.state_dict(), cfg=m.net.cfg, og=og.state_dict(), od=od.state_dict(), ds=ds.state_dict(), step=step); torch.save(ck, last + ".tmp"); os.replace(last + ".tmp", last)
torch.save(dict(ema=ema.state_dict(), cfg=m.net.cfg, step=step), f"{a.out}/final.pt"); print("FIM", a.out, step, flush=True)
