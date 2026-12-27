// Runs the page's installer (web/src/link.js) against a pretend ROM loader of every chip: detection, refusals, flash addresses, contents.   node tools/check_installer.mjs   (after web/build.mjs)
import { readFileSync } from "node:fs"; import { createHash } from "node:crypto";
const web = new URL("../web/", import.meta.url), { CHIPS } = await import(new URL("src/boards.js", web)), { install, WrongChip } = await import(new URL("src/link.js", web)), md5 = (b) => createHash("md5").update(b).digest("hex");
const MAGIC = { esp32: 0x00f01d83, esp32s2: 0x7c6 }, read32 = (a, i) => (a[i] | (a[i + 1] << 8) | (a[i + 2] << 16) | (a[i + 3] << 24)) >>> 0;
function rom(chip, { id = CHIPS[chip]?.id, usb = false, tiny = false, p4 = 0, deafAt = 0, damage = 0 } = {}) {
  const flash = new Uint8Array(4 << 20).fill(0x55), regs = new Map([[0x40001000, MAGIC[chip] ?? 0x1234], [0x5012d04c, p4]]), log = []; let ctl, inbox = [], at = 0, baud = 0, rate = 115200;
  const answer = (op, value, data, error = 0) => { const r = [1, op, 0, 0, ...new Uint8Array(new Uint32Array([value]).buffer), ...data, ...(tiny ? [error ? 1 : 0, error] : [error ? 1 : 0, error, 0, 0])], o = [0xc0]; for (const x of r) o.push(...(x === 0xc0 ? [0xdb, 0xdc] : x === 0xdb ? [0xdb, 0xdd] : [x])); o.push(0xc0); setTimeout(() => ctl?.enqueue(Uint8Array.from(o)), 0); };
  const run = (f) => {
    const op = f[1], d = f.slice(8); if (baud !== rate || rate === deafAt) return; if (op !== 3) log.push([op, d.length]);
    if (op === 0x0a) answer(op, regs.get(read32(d, 0)) ?? 0, []); else if (op === 0x09) { regs.set(read32(d, 0), read32(d, 4)); answer(op, 0, []); }
    else if (op === 0x14) MAGIC[chip] ? answer(op, 0, [], 5) : answer(op, 0, [...new Uint8Array(12), ...new Uint8Array(new Uint32Array([id, 0]).buffer)]);
    else if (op === 0x0f) { answer(op, 0, []); setTimeout(() => { rate = read32(d, 0); }, 5); }
    else if (op === 2) { at = read32(d, 12); flash.fill(0xff, at, at + read32(d, 0)); if (d.length !== (chip === "esp32" ? 16 : 20)) throw new Error(chip + ": FLASH_BEGIN com tamanho errado"); answer(op, 0, []); }
    else if (op === 3) { const b = d.slice(16); if (damage-- > 0 || b.reduce((c, x) => c ^ x, 0xef) !== f[4]) return answer(op, 0, [], 7); flash.set(b, at + read32(d, 4) * 1024); answer(op, 0, []); }
    else if (op === 0x13) answer(op, 0, new TextEncoder().encode(md5(flash.slice(read32(d, 0), read32(d, 0) + read32(d, 4))))); else answer(op, 0, []);
  };
  let sig = [false, false];
  return { flash, regs, log, port: { getInfo: () => (usb ? { usbVendorId: 0x303a, usbProductId: usb } : { usbVendorId: 0x10c4 }), async open(o) { baud = o.baudRate; this.readable = new ReadableStream({ start: (c) => { ctl = c; }, cancel: () => { ctl = null; this.readable = null; } });
    this.writable = new WritableStream({ write: (b) => { for (const x of b) { if (x !== 0xc0) { inbox.push(x); continue; } if (inbox.length) { const f = []; for (let i = 0; i < inbox.length; i++) f.push(inbox[i] === 0xdb ? (inbox[++i] === 0xdc ? 0xc0 : 0xdb) : inbox[i]); inbox = []; run(f); } } } }); },
    async setSignals(s) { const n = [s.dataTerminalReady, s.requestToSend]; if (sig[1] && !n[1]) rate = 115200; sig = n; }, async close() { this.readable = this.writable = null; } } };
}
let bad = 0; const check = (name, ok, more = "") => { console.log(ok ? "ok  " : "FAIL", name, more); ok || bad++; };
const small = (chip) => [[CHIPS[chip].boot, 3000], [0x8000, 3072], [0x10000, 50000]].map(([offset, n], k) => { const bytes = Uint8Array.from({ length: n }, (_, i) => (i * 31 + k * 7 + (i >> 8)) & 255); return { offset, bytes, md5: md5(bytes) }; });
const written = async (name, chip, o, want = {}) => {
  const r = rom(chip, o), parts = small(chip); let seen; const e = await install(r.port, async (c, v) => { seen = [c, v]; return parts; }, () => {}).then(() => null, (x) => x);
  const same = parts.every((p) => p.bytes.every((x, i) => r.flash[p.offset + i] === x)), clean = r.flash.subarray(0, CHIPS[chip].boot).every((x) => x === 0x55); check(name, !e && same && clean && seen[0] === chip && (want.rev === undefined || want.rev === seen[1]) && (want.test?.(r) ?? true), e ? e.message : `bootloader em 0x${CHIPS[chip].boot.toString(16)}${want.rev === undefined ? "" : ", revisão " + seen[1]}`);
};
const refused = async (name, chip, o, words) => { const r = rom(chip, o); let asked = false; const e = await install(r.port, async () => { asked = true; return []; }, () => {}).then(() => null, (x) => x); check(name, e instanceof WrongChip && words.test(e.message) && !asked && r.flash.every((x) => x === 0x55), e?.message ?? "não recusou"); };
const p4 = (major, minor) => (((major >> 2) & 1) << 23) | ((major & 3) << 4) | minor;
await Promise.all([...Object.keys(CHIPS).filter((c) => c !== "esp32p4").map((c) => written(`${c} pela UART`, c)),
  ...Object.keys(CHIPS).filter((c) => CHIPS[c].wdt && c !== "esp32p4").map((c) => written(`${c} pela USB nativa`, c, { usb: 0x1001 }, { test: (r) => (r.regs.get(CHIPS[c].wdt[4]) >>> 0) === (CHIPS[c].wdt[6] >>> 0) && r.log.every(([op]) => op !== 0x0f) })),
  written("esp32p4 revisão 1.0", "esp32p4", { p4: p4(1, 0) }, { rev: 100, test: (r) => !r.regs.has(0x5011010c) }), written("esp32p4 revisão 3.1, liga a flash", "esp32p4", { p4: p4(3, 1) }, { rev: 301, test: (r) => r.regs.get(0x5011010c) === 1 }),
  written("esp32 com cabo ruim volta para 115200", "esp32", { deafAt: 921600 }), written("esp32c6 com dois blocos danificados", "esp32c6", { damage: 2 }),
  refused("ESP32-S2 na USB nativa", "esp32s2", { usb: 0x0002 }, /UART/), refused("ESP32-C2", "c2", { id: 12 }, /C2.*RAM/), refused("ESP8266", "esp8266", { tiny: true }, /ESP8266.*RAM/), refused("chip desconhecido", "novo", { id: 99 }, /não reconheci/)]);
process.exit(bad ? 1 : 0);
