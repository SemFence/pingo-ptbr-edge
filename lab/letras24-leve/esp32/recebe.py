"""Reads the TTGO: prints the times and saves the speech it sends (PORTA PASTA)."""
import os, re, sys, time, wave, serial
port, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
s = serial.Serial(); s.port, s.baudrate, s.timeout = port, 921600, 0.5; s.dtr = s.rts = False; s.open(); s.set_buffer_size(1 << 20) if hasattr(s, "set_buffer_size") else None
s.rts = True; time.sleep(0.1); s.reset_input_buffer(); s.rts = False
b, end = b"", time.time() + 110
while time.time() < end and b"ACABOU" not in b: b += s.read(max(1, s.in_waiting))
s.close(); open(out + "/bruto.bin", "wb").write(b)
i = b.find(b"INICIO"); txt = b[i:].split(b"\nPCM 0 0", 1)[0][:4000].decode("latin-1"); tot = [0, 0, 0, 0]
if i < 0: print("a placa nao respondeu:", b[-400:]); sys.exit(1)
for l in txt.splitlines():
    m = re.match(r"TEMPO voz (\d) frase (\d) amostras (-?\d+) total_us (\d+) leitura_us (\d+) decodificador_us (\d+) primeiro_us (\d+)", l)
    if not m: print(l); continue
    v, f, n, t, e, d, p = map(int, m.groups()); a = n / 24000; tot = [x + y for x, y in zip(tot, (a, t, e, d))]
    print(f"voz {v} frase {f}: {a:.2f} s de fala em {t/1e6:.2f} s = {a*1e6/t:.2f}x | leitura {e/1e6:.2f} decodificador {d/1e6:.2f} vocoder {(t-e-d)/1e6:.2f} s | primeiro som em {p/1e3:.0f} ms")
if tot[1]: print(f"TOTAL {tot[0]:.2f} s de fala em {tot[1]/1e6:.2f} s = {tot[0]*1e6/tot[1]:.2f}x o tempo real | por segundo de fala: leitura {tot[2]/tot[0]/1e3:.0f} ms, decodificador {tot[3]/tot[0]/1e3:.0f} ms, vocoder {(tot[1]-tot[2]-tot[3])/tot[0]/1e3:.0f} ms")
for m in re.finditer(rb"\nPCM (\d) (\d)\n(.*?)\nFIMPCM (-?\d+)(?=\n)", b, re.S):
    v, f, d, n = int(m[1]), int(m[2]), m[3], int(m[4]); ok = len(d) == 2 * n
    with wave.open(f"{out}/voz{v}_{f}.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(d[: len(d) // 2 * 2])
    print(f"audio voz {v} frase {f}: {len(d)//2} amostras" + ("" if ok else f", ESPERADAS {n}"))
