"""Runs a compiled board in Espressif's QEMU, sends the reference sentence through its serial port and checks the audio against the published model.
tools/build_all.sh ttgo esp32 esp32s3-emu esp32c3 && tools/qemu_test.py ttgo esp32 esp32s3-emu esp32c3 [--count]
QEMU gets the MAC16 instructions wrong, so there the ESP32 and S3 fall back to the C kernels by themselves ("kernel c")     --count: also counts instructions per second of audio (a guide to speed, not a measurement)"""
import array, binascii, importlib.util, json, math, os, re, socket, struct, subprocess, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); FW = HERE + "/../firmware"; IDF = os.environ.get("IDF_PATH", os.path.expanduser("~/esp/esp-idf"))
CHIP = {"ttgo": "esp32"}; BOOT = {"esp32": 0x1000}
src = open(HERE + "/../../release/edge/esp32/pingo_bench/main/test_sentence.h").read()
tok, st, mask = ([int(x) for x in re.search(n + r"\[TS_L\] = \{([^}]*)\}", src).group(1).split(",")] for n in ("ts_tok", "ts_stress", "ts_mask"))

def crc(b):
    c = 0xFFFF
    for x in b:
        c ^= x << 8
        for _ in range(8): c = (c << 1 ^ 0x1021 if c & 0x8000 else c << 1) & 0xFFFF
    return c
class Link:
    def __init__(self, s): self.s, self.buf, self.bad = s, b"", 0
    def send(self, t, p=b""): h = t.encode() + struct.pack("<H", len(p)) + p; self.s.sendall(b"\xa5\x5a" + h + struct.pack("<H", crc(h)))
    def recv(self, t):
        end = time.time() + t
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
            self.s.settimeout(left)
            try: d = self.s.recv(65536)
            except socket.timeout: return None, b""
            if not d: return None, b""
            self.buf += d
def efuse(chip):       # ESP-IDF's own default eFuse image for the emulated chip
    text = open(IDF + "/tools/idf_py_actions/qemu_ext.py").read()
    m = re.search(r"QemuTarget\(\s*'%s',.*?unhexlify\((.*?)\)," % chip, text, re.S); return binascii.unhexlify("".join(re.findall(r"'([0-9a-fA-F]+)'", m.group(1))))
def run(board, count):
    chip = CHIP.get(board, board.split("-")[0]); out = f"{FW}/build/{board}"; tmp = tempfile.mkdtemp(); img = tmp + "/flash.bin"; flash = bytearray(b"\xff" * (4 << 20))
    for off, f in ((BOOT.get(chip, 0), "bootloader/bootloader.bin"), (0x8000, "partition_table/partition-table.bin"), (0x10000, "pingo_edge.bin")): b = open(f"{out}/{f}", "rb").read(); flash[off:off + len(b)] = b
    open(img, "wb").write(flash); sock = tmp + "/s"
    cmd = ["qemu-system-riscv32" if chip == "esp32c3" else "qemu-system-xtensa", "-M", chip, "-nographic", "-monitor", "none", "-drive", f"file={img},if=mtd,format=raw", "-serial", f"unix:{sock},server=on,wait=on"]
    open(tmp + "/ef", "wb").write(efuse(chip)); cmd += ["-drive", f"file={tmp}/ef,if=none,format=raw,id=efuse", "-global", f"driver=nvram.{chip}.efuse,property=drive,value=efuse"]
    cmd += ["-global", f"driver=timer.{chip}.timg,property=wdt_disable,value=true"]
    if count: cmd += ["-icount", "shift=0"]
    if chip == "esp32s3": cmd += ["-m", "32M"]
    log = open(tmp + "/log", "wb"); q = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
    try:
        s = socket.socket(socket.AF_UNIX)
        for _ in range(100):
            try: s.connect(sock); break
            except OSError: time.sleep(0.1)
        l = Link(s); hello = None; end = time.time() + 40
        while not hello and time.time() < end: t, p = l.recv(1); hello = json.loads(p) if t == "H" else None; t or l.send("P")
        if not hello: return board, None, "no answer: " + open(tmp + "/log", errors="replace").read()[-300:] + repr(l.buf[-200:])
        pcm = {}; l.send("S", struct.pack("<HHHBBB", 1, 0, 1, 0, 100, len(tok)) + bytes(tok) + bytes(a | b << 1 for a, b in zip(st, mask)) + "Olá, eu sou a voz da SemFence.".encode("latin-1"))
        while True:
            t, p = l.recv(240 if count else 60)
            if t == "A": pcm[struct.unpack("<H", p[2:4])[0]] = p[4:]
            elif t in ("E", "R", None) or t == "H" and pcm: break
        if t != "E": return board, hello, f"stopped with {t} {p.decode(errors='replace')} after {len(pcm)} frames"
        e = json.loads(p); a = array.array("h", b"".join(pcm[k] for k in sorted(pcm))); longest = None
        if not count:      # the longest sentence the board says it takes must really fit
            n = hello["max_tokens"]; T, S, M = ([v[i % len(v)] for i in range(n)] for v in (tok, st, mask)); got = 0
            l.send("S", struct.pack("<HHHBBB", 2, 0, 1, 0, 100, n) + bytes(T) + bytes(a | b << 1 for a, b in zip(S, M)) + b"longa")
            while True:
                t, p = l.recv(60)
                if t == "A": got += 1
                elif t in ("E", "R", None) or t == "H" and got: break
            j = json.loads(p) if t in ("E", "R") else {}; longest = f"{n} tokens: {got} frames, {j['heap_low_kb']} KB left" if t == "E" and got == j["frames"] else f"FAILED {t} {j}"
        return board, hello, dict(e, got=len(a), order=sorted(pcm) == list(range(e["frames"])), bad=l.bad, pcm=a, longest=longest)
    finally: q.kill(); q.wait()
def rms(v): return math.sqrt(sum(x * x for x in v) / max(1, len(v)))
if __name__ == "__main__":
    count = "--count" in sys.argv; boards = [a for a in sys.argv[1:] if a[0] != "-"]; E = HERE + "/../../release/edge/c"; T = tempfile.mkdtemp(); fail = []
    subprocess.run(["cc", "-O2", "-DXS_FAST_MATH", "-DAC_MAXTOK=256", "-I" + E, "-o", T + "/ref", *(f"{E}/{f}.c" for f in ("pingo_main", "acoustic", "fargan_xs_q8")), "-lm"], check=True)
    subprocess.run([T + "/ref", E + "/ac_test_in.i32", T + "/ref.s16"], check=True, stdout=subprocess.DEVNULL); ref = array.array("h", open(T + "/ref.s16", "rb").read()); res = {}
    ths = [threading.Thread(target=lambda b=b: res.__setitem__(b, run(b, count))) for b in boards]; [t.start() for t in ths]; [t.join() for t in ths]
    for b in boards:
        _, h, r = res[b]
        if not isinstance(r, dict): print(f"FAIL {b}: {r} | {h}"); fail.append(b); continue
        n = min(4800, r["got"]); early = 100 * rms([x - y for x, y in zip(r["pcm"][:n], ref)]) / rms(ref[:n]); ok = r["got"] == len(ref) and r["order"] and not r["bad"] and abs(r["rms"] / rms(ref) - 1) < 0.03 and "FAILED" not in str(r["longest"])
        extra = f" | {r['total_ms'] / (r['frames'] / 100) :.0f} M instructions per second of audio (encoder {r['encoder_ms']:.0f}, acoustic {r['acoustic_ms']:.0f}, vocoder {r['vocoder_ms']:.0f} M in all)" if count else ""
        print(f"{'ok  ' if ok else 'FAIL'} {b}: {h['chip']} {h['mhz']} MHz, kernel {h['kernel']}, max_tokens {h['max_tokens']}, heap {h['heap'] // 1024} KB (lowest {r['heap_low_kb']}), {r['frames']} frames, rms {r['rms']} (published {rms(ref):.0f}), first 0.3 s differ {early:.2f}%, stacks left {r['stack_left']}, longest sentence {r['longest']}{extra}"); ok or fail.append(b)
        w = os.environ.get("WAV_DIR"); w and open(f"{w}/{b}.s16", "wb").write(r["pcm"].tobytes())
    sys.exit(bool(fail))
