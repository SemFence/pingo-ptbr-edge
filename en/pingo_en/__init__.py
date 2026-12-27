"""Pingo English edge: a 203 thousand parameter text-to-speech model in plain C.

    from pingo_en import Pingo
    tts = Pingo()                                  # female voice; Pingo(voice="male")
    tts.save("Hello from a very small model.", "hello.wav")
    for chunk in tts.stream("Hello again."):       # 24 kHz, mono, as it is made
        ...

NumPy is optional: with it, audio comes as float32 arrays in -1..1; without it, as array('h') of 16-bit samples.
"""
import ctypes
import glob
import os
import wave
from array import array

try:
    import numpy as np
except ImportError:
    np = None

__version__ = "1.0.2"
SAMPLE_RATE = 24000
VOICES = {"female": 0, "male": 1}
_FIRST = 240  # samples in the first chunk: 10 ms, so sound starts as soon as possible


def _find_library():
    here = os.path.dirname(os.path.abspath(__file__))
    found = glob.glob(os.path.join(here, "_engine*.so")) + glob.glob(os.path.join(here, "..", "c", "libpingo.so"))
    if not found:
        raise ImportError("the C engine is not built: run `pip install .` or `make -C c`")
    return found[0]


class Pingo:
    """One speaker. Keeps its own state, so use one object per thread."""

    sample_rate = SAMPLE_RATE

    def __init__(self, voice="female", library=None):
        lib = self._lib = ctypes.CDLL(library or _find_library())
        lib.pingo_start.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_float]
        lib.pingo_next.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
        lib.en_open.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
        self.voice = VOICES.get(voice, voice)
        if self.voice not in (0, 1):
            raise ValueError('voice must be "female" or "male"')
        self._memory = ctypes.create_string_buffer(lib.pingo_size() + 64)
        self._state = (ctypes.addressof(self._memory) + 63) & ~63

    def _pull(self, text, speed, chunk):
        """16-bit samples, `chunk` at a time (the first chunk is always 10 ms)."""
        if self._lib.pingo_start(self._state, text.encode(), self.voice, speed):
            raise ValueError("text too long: 8191 bytes at most after numbers are written out")
        samples = array("h", bytes(2 * chunk))
        at, size = samples.buffer_info()[0], _FIRST
        while (n := self._lib.pingo_next(self._state, at, size)) > 0:
            yield samples, n
            size = chunk
        if n < 0:
            raise RuntimeError(f"the engine stopped with error {n}")

    def stream(self, text, speed=1.0, chunk=9600):
        """Yields audio while it is made. `chunk` is in samples, 240 or more."""
        if chunk < _FIRST:
            raise ValueError("chunk must be at least 240 samples")
        for samples, n in self._pull(text, speed, chunk):
            yield samples[:n] if np is None else np.frombuffer(samples, np.int16, n).astype(np.float32) * (1 / 32768)

    def synthesize(self, text, speed=1.0):
        """The whole text as one array."""
        chunks = list(self.stream(text, speed))
        if np is not None:
            return np.concatenate(chunks) if chunks else np.zeros(0, np.float32)
        out = array("h")
        for c in chunks:
            out.extend(c)
        return out

    def save(self, text, path, speed=1.0):
        """Speaks into a 16-bit WAV file; returns the seconds of speech."""
        total = 0
        with wave.open(path, "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(SAMPLE_RATE)
            for samples, n in self._pull(text, speed, 9600):
                f.writeframes(samples[:n].tobytes())
                total += n
        return total / SAMPLE_RATE

    def dictionary(self, path, own=True):
        """Opens a .dic file made by dictionary/make_dictionary.py, for every Pingo of this process.

        own=True: your words, looked up before the built-in ones. own=False: used in place of the built-in
        dictionary. path=None closes it. Returns how many words the file has.
        """
        data = open(path, "rb").read() if path else b""
        memory = ctypes.create_string_buffer(len(data) + 8)
        at = (ctypes.addressof(memory) + 7) & ~7
        ctypes.memmove(at, data, len(data))
        n = self._lib.en_open(0 if own else 1, at if data else None, len(data))
        _open_files[own] = memory  # the engine reads the file in place
        if n < 0:
            raise ValueError({-1: "not a Pingo dictionary", -2: "made for other reading rules: make it again"}.get(n, "damaged file"))
        return n


_open_files = {}
