"""Speaks a few sentences on a connected board, in both languages, and checks what comes back.
python tools/board_test.py PORT [OUTDIR]      (needs pyserial, which comes with ESP-IDF; saves the board's audio in OUTDIR)"""
import json, os, struct, sys, time, wave, zlib
import serial
TEXTS = {0: ["Olá, eu sou a voz da SemFence. Estou falando de dentro de um ESP32.", "Sua consulta é no dia 14/03 às 15h45, e o valor total é de R$ 1.280,50, já com 19% de imposto."],
         1: ["Hi, I am the voice of SemFence. I am speaking from inside an ESP32.", "Your appointment is on March 14 at 3:45 p.m., and the total is $1,280.50, including 19% tax."]}

def crc(b):
    c = 0xFFFF
    for x in b:
        c ^= x << 8
        for _ in range(8): c = (c << 1 ^ 0x1021 if c & 0x8000 else c << 1) & 0xFFFF
    return c
class Link:
    """read(n, timeout) and write(bytes) come from the serial port or from the emulator's socket"""
    def __init__(self, read, write): self.read, self.write, self.buf, self.bad = read, write, b"", 0
    def send(self, t, p=b""): h = t.encode() + struct.pack("<H", len(p)) + p; self.write(b"\xa5\x5a" + h + struct.pack("<H", crc(h)))
    def recv(self, timeout):
        end = time.time() + timeout
        while True:
            i = self.buf.find(b"\xa5\x5a")
            if i >= 0 and len(self.buf) >= i + 5:
                n = struct.unpack("<H", self.buf[i + 3:i + 5])[0]
                if n > 700: self.buf = self.buf[i + 2:]; continue
                if len(self.buf) >= i + 7 + n:
                    f = self.buf[i + 2:i + 5 + n]
                    if crc(f) == struct.unpack("<H", self.buf[i + 5 + n:i + 7 + n])[0]: self.buf = self.buf[i + 7 + n:]; return chr(f[0]), f[3:]
                    self.bad += 1; self.buf = self.buf[i + 2:]; continue
            left = end - time.time()
            if left <= 0: return None, b""
            self.buf += self.read(left)
    def hello(self, patience=10):
        end = time.time() + patience
        while time.time() < end:
            self.send("P"); t, p = self.recv(0.5)
            if t == "H": return json.loads(p)
    def speak(self, text, lang, voice=0, silent=False, timeout=30, ident=1):
        self.send("S", struct.pack("<HHHBBBB", ident, 0, 1, voice, 100, lang, int(silent)) + text.encode()); pcm = b""; seq = 0
        while True:
            t, p = self.recv(timeout)
            if t is None: raise SystemExit("the board stopped answering")
            if t == "A": assert struct.unpack("<HH", p[:4]) == (ident, seq & 0xFFFF), "lost audio"; seq += 1; pcm += p[4:]
            elif t == "R": raise SystemExit("error from the board: " + p.decode())
            elif t == "E": e = json.loads(p); assert silent or (len(pcm) == 2 * e["samples"] and "%08x" % zlib.crc32(pcm) == e["crc"]), "damaged audio"; return e, pcm
def check(link, out=None):
    print(link.hello())
    for lang, texts in TEXTS.items():
        for i, text in enumerate(texts):
            for voice in (0, 1):
                e, pcm = link.speak(text, lang, voice); q, _ = link.speak(text, lang, voice, silent=True); secs = e["samples"] / 24000
                assert q["crc"] == e["crc"], "the silent run spoke something else"
                print(f"{'pt en'.split()[lang]} voice {voice} text {i}: {secs:.2f} s of speech, {secs / (q['total_ms'] / 1e3):.2f}x real time on the chip, {secs / (e['total_ms'] / 1e3):.2f}x with the audio through USB, first sound {q['first_audio_ms']:.0f} ms, {e['heap_kb']} KB free, stack left {e['stack_left']}")
                if out:
                    os.makedirs(out, exist_ok=True)
                    with wave.open(f"{out}/{'pt en'.split()[lang]}_{voice}_{i}.wav", "wb") as w: w.setparams((1, 2, 24000, 0, "NONE", "")); w.writeframes(pcm)
    print("damaged frames:", link.bad)
if __name__ == "__main__":
    s = serial.Serial(timeout=0.05); s.port, s.baudrate, s.dtr, s.rts = sys.argv[1], 921600, False, False; s.open()
    s.rts = True; time.sleep(0.1); s.rts = False; time.sleep(1)
    check(Link(lambda left: s.read(max(1, s.in_waiting)), s.write), sys.argv[2] if len(sys.argv) > 2 else None)
