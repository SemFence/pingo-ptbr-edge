"""Reads the benchmark from the board: prints the times and saves the speech it sends.

    python receive.py PORT OUTDIR        (needs pyserial, which comes with ESP-IDF)
"""
import os
import re
import sys
import time
import wave

import serial

port, out = sys.argv[1:3]
os.makedirs(out, exist_ok=True)
s = serial.Serial()
s.port, s.baudrate, s.timeout = port, 921600, 0.5
s.dtr = s.rts = False
s.open()
s.rts = True  # reset the board
time.sleep(0.1)
s.reset_input_buffer()
s.rts = False

data, end = b"", time.time() + 110
while time.time() < end and b"DONE" not in data:
    data += s.read(max(1, s.in_waiting))
s.close()

start = data.find(b"START")
if start < 0:
    sys.exit(f"the board did not answer: {data[-400:]}")
total = [0, 0, 0, 0]
for line in data[start:].split(b"\nPCM 0 0", 1)[0][:4000].decode("latin-1").splitlines():
    m = re.match(r"TIME voice (\d) text (\d) samples (-?\d+) total_us (\d+) reader_us (\d+) decoder_us (\d+) first_us (\d+)", line)
    if not m:
        print(line)
        continue
    voice, text, samples, t, reader, decoder, first = map(int, m.groups())
    speech = samples / 24000
    total = [a + b for a, b in zip(total, (speech, t, reader, decoder))]
    print(f"voice {voice} text {text}: {speech:.2f} s of speech in {t / 1e6:.2f} s = {speech * 1e6 / t:.2f}x | first sound {first / 1e3:.0f} ms")
if total[1]:
    print(f"TOTAL {total[0]:.2f} s of speech in {total[1] / 1e6:.2f} s = {total[0] * 1e6 / total[1]:.2f}x real time")

for m in re.finditer(rb"\nPCM (\d) (\d)\n(.*?)\nENDPCM (-?\d+)(?=\n)", data, re.S):
    voice, text, pcm, samples = int(m[1]), int(m[2]), m[3], int(m[4])
    with wave.open(f"{out}/voice{voice}_{text}.wav", "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(pcm[: len(pcm) // 2 * 2])
    print(f"audio voice {voice} text {text}: {len(pcm) // 2} samples" + ("" if len(pcm) == 2 * samples else f", EXPECTED {samples}"))
