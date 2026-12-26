// Builds web/dist: index.html (page, phonemizer and dictionary in one file) and firmware/<version>/<board>/ (what the installer downloads): node web/build.mjs   (after tools/build_all.sh)
import { copyFileSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
const at = (p) => new URL(p, import.meta.url), read = (p) => readFileSync(at(p), "utf8"), EDGE = "../../release/edge/web/public/", OUT = "../firmware/build/";
const { BOARDS, CHIPS } = await import("./src/boards.js"), hex = (kind, b) => createHash(kind).update(b).digest("hex");
const about = (id) => JSON.parse(read(`${OUT}${id}/project_description.json`)), version = about("esp32").project_version;
// the last version checked on the real board, kept until the new one is checked there too (then delete the entry)
const RELEASED = { ttgo: "0.1.0" };
rmSync(at("dist"), { recursive: true, force: true }); const boards = {};
for (const id of [...Object.keys(BOARDS), "esp32p4v1"]) {
  const { chip } = BOARDS[id] ?? BOARDS.esp32p4, old = RELEASED[id], v = old ?? version, dir = `dist/firmware/${v}/${id}/`; if (!old && (about(id).project_version !== version || about(id).target !== chip)) throw new Error("recompile a placa " + id); mkdirSync(at(dir), { recursive: true });
  const parts = [[CHIPS[chip].boot, "bootloader/bootloader.bin", "bootloader.bin"], [0x8000, "partition_table/partition-table.bin", "partitions.bin"], [0x10000, "pingo_edge.bin", "app.bin"]].map(([offset, built, file]) => {
    const from = at(old ? `../firmware/released/${old}/${id}/${file}` : `${OUT}${id}/${built}`);
    const b = readFileSync(from); if (file !== "partitions.bin" && (b[0] !== 0xe9 || b.readUInt16LE(12) !== CHIPS[chip].id)) throw new Error(`${id}/${file} não é do chip ${chip}`);
    copyFileSync(from, at(dir + file)); return { offset, file, size: b.length, md5: hex("md5", b), sha256: hex("sha256", b) };
  }); boards[id] = { version: v, parts };
}
const names = { "./g2p.js": "pingo/g2p", "./normalize.js": "pingo/normalize", "./symbols.js": "pingo/symbols", "./assets/dizione/symbols.js": "pingo/symbols", "./tokens.js": "pingo/tokens", "./boards.js": "pingo/boards" };
const module = (p) => read(p).replace(/from "(\.[^"]+)"/g, (_, f) => { if (!names[f]) throw new Error("import desconhecido: " + f); return `from "${names[f]}"`; });
const modules = {
  "pingo/g2p": module(EDGE + "assets/dizione/g2p.js"), "pingo/normalize": module(EDGE + "assets/dizione/normalize.js"), "pingo/symbols": module(EDGE + "assets/dizione/symbols.js"), "pingo/dizione": module(EDGE + "assets/dizione/engine.js"),
  "pingo/tokens": module(EDGE + "tokens.js"), "pingo/engine": module(EDGE + "pingo.js"), "pingo/link": module("src/link.js"), "pingo/plan": module("src/plan.js"), "pingo/boards": module("src/boards.js"),
  "pingo/data": `export const firmware = ${JSON.stringify({ boards })};
export const lexicon = ${JSON.stringify(read(EDGE + "assets/dizione/data/lexicon.tsv"))};
export const openTable = ${read(EDGE + "assets/dizione/data/open_table.json")};`,
};
const map = JSON.stringify({ imports: Object.fromEntries(Object.entries(modules).map(([k, v]) => [k, "data:text/javascript;base64," + Buffer.from(v).toString("base64")])) });
const html = read("src/index.html").replace('<script type="module" src="app.js"></script>', () => `<script type="importmap">${map}</script>\n<script type="module">\n${read("src/app.js")}</script>`);
writeFileSync(at("dist/index.html"), html); console.log(`web/dist: página de ${(html.length / 1e6).toFixed(2)} MB, firmware ${version} para ${Object.keys(boards).length} placas`);
