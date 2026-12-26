// Web Serial transport, the board's binary protocol (firmware/main/proto.h) and the installer (the loader every ESP32 has in ROM).
import { CHIPS, TOO_SMALL } from "./boards.js";
export const BAUD = 921600;
export const FILTERS = [0x10c4, 0x1a86, 0x0403, 0x067b, 0x303a].map((usbVendorId) => ({ usbVendorId }));       // CP210x, CH340/CH9102, FTDI, Prolific and the USB inside the chip (Espressif)
export const nativeUsb = (port) => port.getInfo().usbVendorId === 0x303a;
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

class Line {                                                                          // an open serial port that hands over bytes
  constructor(port) { this.port = port; this.ondata = () => {}; this.onlost = () => {}; }
  async open(baudRate) {
    await this.port.open({ baudRate, bufferSize: 65536 });
    this.closing = false; this.writer = this.port.writable.getWriter(); this.loop = this.read();
  }
  async read() {
    while (this.port.readable && !this.closing) {
      this.reader = this.port.readable.getReader();
      try { for (;;) { const { value, done } = await this.reader.read(); if (done) break; this.ondata(value); } }
      catch (error) { if (error.name === "NetworkError") { this.lost = true; break; } }                         // framing errors only end this reader; an unplugged board ends the loop
      finally { this.reader.releaseLock(); }
    }
    if (this.lost && !this.closing) this.onlost();
  }
  write(bytes) { return this.writer.write(bytes); }
  signals(dtr, rts) { return this.port.setSignals({ dataTerminalReady: dtr, requestToSend: rts }); }
  async close() {
    this.closing = true;
    try { await this.reader?.cancel(); } catch {}
    await this.loop; try { this.writer.releaseLock(); } catch {}
    try { await this.port.close(); } catch {}
  }
}

const crc16 = (bytes) => { let c = 0xffff; for (const b of bytes) { c ^= b << 8; for (let i = 0; i < 8; i++) c = c & 0x8000 ? ((c << 1) ^ 0x1021) & 0xffff : (c << 1) & 0xffff; } return c; };
const text = new TextDecoder();
export const latin1 = (s) => Uint8Array.from(s.normalize("NFC").replace(/[“”]/g, '"').replace(/[‘’]/g, "'").replace(/[–—]/g, "-").replace(/…/g, "..."), (c) => (c.charCodeAt(0) < 256 ? c.charCodeAt(0) : 63));

export class Board {
  // events: hello(info), stage(json), audio(id, seq, Int16Array), end(json), error(json), lost()
  constructor(port, on) { this.port = port; this.on = on; }
  async open() {
    this.buf = new Uint8Array(0); this.line = new Line(this.port); this.line.ondata = (b) => this.feed(b); this.line.onlost = () => { clearInterval(this.beat); this.on.lost(); };
    await this.line.open(BAUD); await this.line.signals(false, false);
    this.beat = setInterval(() => this.send("P").catch(() => {}), 1000);              // tells the screen that the page is here
  }
  async close() { clearInterval(this.beat); await this.line.close(); }
  async reset() { await this.line.signals(false, true); await sleep(100); await this.line.signals(false, false); }
  send(type, payload = new Uint8Array(0)) {
    const f = new Uint8Array(payload.length + 7); f.set([0xa5, 0x5a, type.charCodeAt(0), payload.length & 255, payload.length >> 8]); f.set(payload, 5);
    const c = crc16(f.subarray(2, payload.length + 5)); f[payload.length + 5] = c & 255; f[payload.length + 6] = c >> 8; return this.line.write(f);
  }
  speak({ id, part, parts, voice, speed, ids, stress, mask, text }) {
    const t = latin1(text).subarray(0, 200), p = new Uint8Array(9 + 2 * ids.length + t.length), v = new DataView(p.buffer);
    v.setUint16(0, id, true); v.setUint16(2, part, true); v.setUint16(4, parts, true); p[6] = voice; p[7] = Math.round(speed * 100); p[8] = ids.length;
    ids.forEach((x, i) => { p[9 + i] = x; p[9 + ids.length + i] = stress[i] | (mask[i] << 1); }); p.set(t, 9 + 2 * ids.length); return this.send("S", p);
  }
  cancel() { return this.send("X"); }
  hello(timeout) {                                                                      // resolves with the board's description, or null when it does not run our firmware
    return new Promise((resolve) => {
      const ask = setInterval(() => this.send("P").catch(() => {}), 250), end = (v) => { clearInterval(ask); clearTimeout(stop); this.waiting = null; resolve(v); }, stop = setTimeout(() => end(null), timeout);
      this.waiting = end; this.send("P").catch(() => {});
    });
  }
  feed(chunk) {
    let b = new Uint8Array(this.buf.length + chunk.length), i = 0; b.set(this.buf); b.set(chunk, this.buf.length);
    for (;;) {
      while (i < b.length && !(b[i] === 0xa5 && (i + 1 === b.length || b[i + 1] === 0x5a))) i++;
      if (b.length - i < 7) break;
      const n = b[i + 3] | (b[i + 4] << 8); if (n > 700) { i += 2; continue; }
      if (b.length - i < n + 7) break;
      if (crc16(b.subarray(i + 2, i + n + 5)) !== (b[i + n + 5] | (b[i + n + 6] << 8))) { this.badFrames = (this.badFrames ?? 0) + 1; i += 2; continue; }
      this.frame(String.fromCharCode(b[i + 2]), b.slice(i + 5, i + 5 + n)); i += n + 7;
    }
    this.buf = b.slice(i);
  }
  frame(type, p) {
    if (type === "A") { this.on.audio(p[0] | (p[1] << 8), p[2] | (p[3] << 8), new Int16Array(p.buffer, 4)); return; }
    let j; try { j = JSON.parse(text.decode(p)); } catch { return; }
    if (type === "H") { this.waiting?.(j); this.on.hello(j); } else if (type === "T") this.on.stage(j); else if (type === "E") this.on.end(j); else if (type === "R") this.on.error(j);
  }
}

export class WrongChip extends Error { constructor(message, chip) { super(message); this.chip = chip; } }

// Writes the firmware with the loader in ROM. choose(chip, revision) runs once the chip is known and before anything is written: it returns [{ offset, bytes, md5 }] or throws. progress(phase, fraction)
export async function install(port, choose, progress) {
  const native = nativeUsb(port), jtag = native && port.getInfo().usbProductId === 0x1001;
  let line = new Line(port), buf = [], wake = () => {};
  const listen = () => { line.ondata = (b) => { for (const x of b) buf.push(x); wake(); }; };
  const u32 = (...v) => new Uint8Array(new Uint32Array(v).buffer);
  const packet = async (deadline) => {
    for (;;) {
      const a = buf.indexOf(0xc0), z = a < 0 ? -1 : buf.indexOf(0xc0, a + 1);
      if (z === a + 1 && a >= 0) { buf.splice(0, z); continue; }
      if (z > 0) {
        const raw = buf.slice(a + 1, z), out = []; buf.splice(0, z + 1);
        for (let i = 0; i < raw.length; i++) out.push(raw[i] === 0xdb ? (raw[++i] === 0xdc ? 0xc0 : 0xdb) : raw[i]);
        return out;
      }
      const left = deadline - performance.now(); if (left <= 0) throw new Error("a placa parou de responder durante a gravação");
      await new Promise((r) => { const t = setTimeout(r, left); wake = () => { clearTimeout(t); r(); }; });
    }
  };
  const command = async (op, data = [], { checksum = 0, timeout = 3000 } = {}) => {
    const head = [0, op, data.length & 255, data.length >> 8, checksum, 0, 0, 0], out = [0xc0];
    for (const x of head.concat(Array.from(data))) if (x === 0xc0) out.push(0xdb, 0xdc); else if (x === 0xdb) out.push(0xdb, 0xdd); else out.push(x);
    out.push(0xc0); await line.write(Uint8Array.from(out)); const deadline = performance.now() + timeout;
    for (;;) {
      const r = await packet(deadline); if (r.length < 10 || r[0] !== 1 || r[1] !== op) continue;
      if (r.length < 12) throw new WrongChip("esta placa tem um ESP8266, que não tem RAM suficiente para o modelo. Nada foi gravado");      // the only one with a 2-byte status
      if (r[r.length - 4]) throw new Error(`a placa recusou o comando 0x${op.toString(16)} (erro ${r[r.length - 3]})`);
      return { value: (r[4] | (r[5] << 8) | (r[6] << 16) | (r[7] << 24)) >>> 0, data: Uint8Array.from(r.slice(8, -4)) };
    }
  };
  const peek = async (reg) => (await command(0x0a, u32(reg))).value, poke = (reg, value, mask = 0xffffffff) => command(0x09, u32(reg, value, mask, 0));
  const enter = async (slow) => {                                                      // reset with the BOOT pin held
    if (jtag) {
      await line.signals(false, false); await sleep(100); await line.signals(true, false); await sleep(100);
      await line.signals(true, true); await line.signals(false, true); await sleep(100); await line.signals(false, false);
    } else { await line.signals(false, true); await sleep(100); await line.signals(true, false); await sleep(slow ? 450 : 50); await line.signals(false, false); }
    await sleep(100); buf = [];
  };
  const begin = async () => {                                                          // talks to the ROM loader at 115200
    const sync = Uint8Array.from([7, 7, 0x12, 0x20, ...Array(32).fill(0x55)]); await line.open(115200); listen();
    for (let a = 0; a < 6; a++) {
      await enter(a % 2);
      for (let k = 0; k < 5; k++) try { await command(0x08, sync, { timeout: 200 }); await sleep(200); buf = []; return; } catch (error) { if (error instanceof WrongChip) throw error; }
    }
    throw new Error("a placa não entrou no modo de gravação. Segure o botão BOOT, aperte e solte o RESET, solte o BOOT, conecte de novo e tente outra vez");
  };
  const identify = async () => {                                                       // the two oldest chips have a fixed number in ROM, the others say which one they are
    const magic = await peek(0x40001000), known = Object.keys(CHIPS).find((c) => CHIPS[c].magic === magic); if (known) return known;
    const { data } = await command(0x14), id = data.length >= 16 ? new DataView(data.buffer).getUint32(12, true) : -1;
    if (TOO_SMALL[id]) throw new WrongChip(`esta placa tem um ${TOO_SMALL[id]}, que não tem RAM suficiente para o modelo. Nada foi gravado`);
    return Object.keys(CHIPS).find((c) => CHIPS[c].id === id);
  };
  const powerFlash = async (revision) => {                                             // ESP32-P4 from revision 3.1 on starts with the flash chip off (esptool: power_on_flash)
    const PAD = 0x5011010c, ANA = 0x501151bc, LDO = 0x501151b8, DATE = 0x501153fc, set = async (r, bits) => poke(r, ((await peek(r)) | bits) >>> 0), clear = async (r, bits) => poke(r, ((await peek(r)) & ~bits) >>> 0);
    if (revision < 301) return;
    if (revision === 302 && ((await peek(0x5012d034)) & (1 << 16))) { await poke(DATE, 0); return; }
    await poke(PAD, 1); await sleep(10); await set(ANA, 1 << 27); await set(LDO, 1 << 7); await set(DATE, 3); await sleep(1);
    await clear(ANA, 1 << 27); await clear(LDO, 0xff << 23); await set(LDO, 0x80); await clear(LDO, 1 << 7); await sleep(3);
  };
  const faster = async (chip) => {                                                     // false if the board does not answer at the higher speed
    let rate = BAUD;
    if (chip === "esp32c5") {                                                          // its ROM may take the 48 MHz crystal for a 40 MHz one (or the opposite) and miscalculate the speed
      const expected = ((await peek(0x60096110)) >>> 24) & 127, real = (115200 * ((await peek(0x60000014)) & 0xfffff)) / 1e6 > 45 ? 48 : 40;
      if (expected === 40 || expected === 48) rate = Math.floor((BAUD * expected) / real);
    }
    await command(0x0f, u32(rate, 0)); await line.close(); await sleep(50); line = new Line(port); await line.open(BAUD); listen(); await sleep(50); buf = [];
    for (let i = 0; i < 3; i++) try { await command(0x0a, u32(0x40001000), { timeout: 400 }); return true; } catch {}
    return false;
  };
  progress("Entrando no modo de gravação", 0);
  try {
    await begin();
    const chip = await identify(); if (!chip) throw new WrongChip("não reconheci o chip desta placa. Nada foi gravado");
    const it = CHIPS[chip]; let revision = 0;
    if (chip === "esp32s2" && native) throw new WrongChip("esta é a porta USB nativa do ESP32-S2, e o firmware só fala pela porta UART. Ligue o cabo na outra porta, ou use um conversor USB-serial. Nada foi gravado", chip);
    if (jtag && it.wdt) {
      const [unlock, config, key, swdUnlock, swdConfig, swdKey, feed] = it.wdt;
      await poke(unlock, key); await poke(config, 0); await poke(unlock, 0); await poke(swdUnlock, swdKey); await poke(swdConfig, ((await peek(swdConfig)) | feed) >>> 0); await poke(swdUnlock, 0);
    }
    if (chip === "esp32p4") { const w = await peek(0x5012d04c); revision = ((((w >>> 23) & 1) << 2) | ((w >>> 4) & 3)) * 100 + (w & 15); }
    progress(`${it.name} encontrado, baixando o firmware`, 0); const parts = await choose(chip, revision);
    if (!native && !await faster(chip)) { await line.close(); line = new Line(port); await begin(); }      // a poor cable or adapter: start over and stay at 115200
    if (chip === "esp32p4") await powerFlash(revision);
    await command(0x0d, u32(0, 0)); await command(0x0b, u32(0, 0x400000, 0x10000, 0x1000, 0x100, 0xffff));
    const total = parts.reduce((s, p) => s + p.bytes.length, 0); let done = 0;
    for (const { offset, bytes, md5 } of parts) {
      const blocks = Math.ceil(bytes.length / 1024); progress("Apagando", done / total);
      await command(0x02, chip === "esp32" ? u32(bytes.length, blocks, 1024, offset) : u32(bytes.length, blocks, 1024, offset, 0), { timeout: 40000 });
      for (let i = 0; i < blocks; i++) {
        const block = new Uint8Array(1024).fill(0xff); block.set(bytes.subarray(i * 1024, (i + 1) * 1024));
        const data = new Uint8Array(16 + 1024); data.set(u32(1024, i, 0, 0)); data.set(block, 16);
        for (let left = 2; ; left--) try { await command(0x03, data, { checksum: block.reduce((c, x) => c ^ x, 0xef), timeout: 3000 }); break; } catch (error) { if (!left) throw error; buf = []; }      // a block damaged on the way is sent again
        progress("Gravando", (done + Math.min(bytes.length, (i + 1) * 1024)) / total);
      }
      const got = text.decode((await command(0x13, u32(offset, bytes.length, 0, 0), { timeout: 10000 })).data.slice(0, 32));
      if (got !== md5) throw new Error("a conferência da gravação falhou. Tente instalar de novo");
      done += bytes.length;
    }
    progress("Conferido, reiniciando a placa", 1);
    try {                                                                              // the native USB port may vanish right here: everything is already written
      if (chip === "esp32s3") await poke(0x6000812c, 0, 1);                            // else a board started with BOOT held would come back in this mode
      await line.signals(false, true); await sleep(native ? 200 : 100); await line.signals(false, false); if (native) await sleep(200);
    } catch {}
  } finally { await line.close(); }
}
