"""Runs a compiled board in Espressif's QEMU, speaks to it through its serial port in both languages and compares the audio with the engine of this computer.
. ~/esp/esp-idf/export.sh; tools/build_all.sh esp32s3-emu esp32c3-emu && python tools/qemu_test.py esp32s3-emu esp32c3-emu
It says whether the firmware works, not how fast a real chip is. QEMU gets the MAC16 instructions of the ESP32 wrong, so the ESP32 itself is checked on a board (board_test.py)."""
import array, binascii, json, math, os, re, socket, subprocess, sys, tempfile, threading, time, wave
from board_test import TEXTS, Link
HERE = os.path.dirname(os.path.abspath(__file__)); FW = HERE + "/../firmware"; IDF = os.environ.get("IDF_PATH", os.path.expanduser("~/esp/esp-idf"))
BOOT = {"esp32": 0x1000}
def efuse(chip):       # ESP-IDF's own default eFuse image for the emulated chip
    text = open(IDF + "/tools/idf_py_actions/qemu_ext.py").read()
    m = re.search(r"QemuTarget\(\s*'%s',.*?unhexlify\((.*?)\)," % chip, text, re.S); return binascii.unhexlify("".join(re.findall(r"'([0-9a-fA-F]+)'", m.group(1))))
def run(board):
    chip = board.split("-")[0]; out = f"{FW}/build/{board}"; tmp = tempfile.mkdtemp(); img = tmp + "/flash.bin"; flash = bytearray(b"\xff" * (4 << 20))
    for off, f in ((BOOT.get(chip, 0), "bootloader/bootloader.bin"), (0x8000, "partition_table/partition-table.bin"), (0x10000, "pingo_edge.bin")): b = open(f"{out}/{f}", "rb").read(); flash[off:off + len(b)] = b
    open(img, "wb").write(flash); sock = tmp + "/s"
    cmd = ["qemu-system-riscv32" if chip == "esp32c3" else "qemu-system-xtensa", "-M", chip, "-nographic", "-monitor", "none", "-drive", f"file={img},if=mtd,format=raw", "-serial", f"unix:{sock},server=on,wait=on"]
    open(tmp + "/ef", "wb").write(efuse(chip)); cmd += ["-drive", f"file={tmp}/ef,if=none,format=raw,id=efuse", "-global", f"driver=nvram.{chip}.efuse,property=drive,value=efuse", "-global", f"driver=timer.{chip}.timg,property=wdt_disable,value=true"]
    if chip == "esp32s3": cmd += ["-m", "32M"]
    log = open(tmp + "/log", "wb"); q = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
    try:
        s = socket.socket(socket.AF_UNIX)
        for _ in range(100):
            try: s.connect(sock); break
            except OSError: time.sleep(0.1)
        def read(left):
            s.settimeout(max(left, 0.01))
            try: return s.recv(65536)
            except socket.timeout: return b""
        l = Link(read, s.sendall); hello = l.hello(40)
        if not hello: return None, "no answer: " + open(tmp + "/log", errors="replace").read()[-300:], 0
        return hello, {k: l.speak(TEXTS[k][0], k, voice, timeout=60) for k, voice in ((0, 0), (1, 1), (0, 0))}, l.bad       # Portuguese again at the end: the languages share memory
    except (SystemExit, AssertionError) as e: return None, repr(e), 0
    finally: q.kill(); q.wait()
def reference(lang, voice, T):
    c = f"{HERE}/../../{('pt-br', 'en')[lang]}/c"; subprocess.run(["make", "-s", "-C", c, "say"], check=True); subprocess.run([c + "/say", TEXTS[lang][0], T + "/r.wav", str(voice)], check=True, stdout=subprocess.DEVNULL)
    return array.array("h", wave.open(T + "/r.wav").readframes(1 << 30))
if __name__ == "__main__":
    boards = sys.argv[1:]; T = tempfile.mkdtemp(); ref = {0: reference(0, 0, T), 1: reference(1, 1, T)}; res = {}; fail = 0
    ths = [threading.Thread(target=lambda b=b: res.__setitem__(b, run(b))) for b in boards]; [t.start() for t in ths]; [t.join() for t in ths]
    for b in boards:
        hello, r, bad = res[b]
        if not hello: print("FAIL", b, r); fail = 1; continue
        for k, (e, pcm) in r.items():
            a, x = array.array("h", pcm), ref[k]; same = sum(p * q for p, q in zip(a, x)) / math.sqrt(sum(p * p for p in a) * sum(p * p for p in x) or 1); ok = len(a) == len(x) and same > 0.98 and not bad; fail |= not ok
            print("ok  " if ok else "FAIL", b, "pt en".split()[k], f"weights in {hello['weights']}, {len(a)} samples (computer {len(x)}), correlation {same:.4f}, {e['heap_kb']} KB free, stack left {e['stack_left']}")
    sys.exit(fail)
