"""Loads the locally cached CTranslate2 whisper-large-v3-turbo into transformers (no download)."""
import struct, glob, json, os, numpy as np, torch
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'whisper', '')
DT = {0: np.float32, 1: np.int8, 2: np.int16, 3: np.int32, 4: np.float16}
def read():
    f = open(D + "model.bin", "rb"); u = lambda fmt: struct.unpack("<" + fmt, f.read(struct.calcsize("<" + fmt)))[0]
    s = lambda: f.read(u("H")).rstrip(b"\0").decode()
    ver = u("I"); name = s(); rev = u("I"); n = u("I"); out = {}
    for _ in range(n):
        k = s(); dims = [u("I") for _ in range(u("B"))]; dt = u("B"); nb = u("I"); out[k] = np.frombuffer(f.read(nb), DT[dt]).reshape(dims)
    for _ in range(u("I")): a = s(); out[a] = out[s()]
    return ver, name, rev, out
if __name__ == "__main__":
    ver, name, rev, w = read(); print(ver, name, rev, len(w))
    for k, v in w.items():
        if "layer_" not in k or "layer_0/" in k: print(k, v.shape, v.dtype)
    print(json.dumps(json.load(open(D + "preprocessor_config.json")))[:400])
