"""Where each letter clip starts inside the full (untrimmed) feature arrays."""
import json, numpy as np, sys; from pathlib import Path
L = Path(sys.argv[1]); P = Path.home() / "Projects/fun/pivo-ptbr/data/prep"
for s in ("train", "validation", "test"):
    ids = [json.loads(l)["id"] for l in open(P / f"{s}.jsonl")]; a = {}
    for i in ids: d = np.load(P / s / f"{i}.npz"); a[i] = (max(0, int(d["durations"][0]) - 5), int(d["durations"].sum()))
    np.savez(L / f"starts_{s}.npz", id=np.array([m[0] for m in json.load(open(L / f"voz_{s}.json"))]), a0=np.array([a[m[0]][0] for m in json.load(open(L / f"voz_{s}.json"))])); print(s, len(ids))
