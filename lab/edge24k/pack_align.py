"""Packs token/stress/duration/voice of the pingo prep data into one pickle (id -> arrays), without the 16 kHz features."""
import glob, os, pickle, sys, numpy as np
src = sys.argv[1]; out = sys.argv[2]
pack = {}
for split in ("train", "validation", "test"):
    for f in sorted(glob.glob(os.path.join(src, split, "*.npz"))):
        d = np.load(f)
        pack[os.path.basename(f)[:-4]] = dict(split=split, tokens=d["tokens"].astype(np.int16), stress=d["stress"].astype(np.int8),
                                              dur10=d["durations"].astype(np.int16), voice=int(d["voice"]), T10=int(d["features"].shape[0]))
pickle.dump(pack, open(out, "wb"))
print(len(pack), {s: sum(1 for v in pack.values() if v["split"] == s) for s in ("train", "validation", "test")})
