"""Python binding: for chunk in Pingo("./libpingo_e96.so").stream(text): float32 chunks at 24 kHz"""
import ctypes
try: import numpy as np
except ImportError: np = None      # then the chunks are 16-bit arrays
class Pingo:
    HZ = 24000
    def __init__(self, lib, voz=0):
        L = self.L = ctypes.CDLL(lib); L.pingo_comeca.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_float]; L.pingo_proximo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]; L.pingo_tamanho.restype = ctypes.c_int
        self.p = ctypes.create_string_buffer(L.pingo_tamanho() + 64); self.a = (ctypes.addressof(self.p) + 63) & ~63; self.voz = voz
    def dictionary(self, path, own=False):          # a .dic file: instead of the built-in dictionary, or (own=True) words asked before it. Valid for the whole library. None: closes it
        d = open(path, "rb").read() if path else b""; b = ctypes.create_string_buffer(d, len(d) + 16); at = (ctypes.addressof(b) + 7) & ~7; ctypes.memmove(at, d, len(d)); self.L.en_abre.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
        n = self.L.en_abre(0 if own else 1, at if d else None, len(d)); self.dic = {**getattr(self, "dic", {}), own: b}
        if n < 0: raise ValueError({-1: "not a Pingo dictionary", -2: "made for other reading rules: make it again", -3: "damaged file"}[n])
        return n
    def stream(self, text, speed=1.0, chunk=9600):
        if self.L.pingo_comeca(self.a, text.encode(), self.voz, speed): raise ValueError("text too long")
        if np is None:
            from array import array; b = array('h', bytes(2 * chunk)); at = b.buffer_info()[0]; m = 240
            while (n := self.L.pingo_proximo(self.a, at, m)) > 0: yield b[:n]; m = chunk
            return
        b = np.empty(chunk, np.int16); at = b.ctypes.data; m = 240
        while (n := self.L.pingo_proximo(self.a, at, m)) > 0: yield b[:n].astype(np.float32) * (1 / 32768); m = chunk
