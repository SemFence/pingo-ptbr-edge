import { Board, FILTERS, WrongChip, install, nativeUsb, sleep } from "pingo/link";
import { BOARDS, CHIPS } from "pingo/boards";
import { plan, wavBytes } from "pingo/plan";
import { t, lang, setLang } from "pingo/i18n";
import { firmware } from "pingo/data";

const $ = (id) => document.getElementById(id), num = (v, d = 2) => v.toLocaleString(lang === "en" ? "en" : "pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d });
const STAGE = { encoder: "Lendo o texto", gerando: "Gerando a voz" };
const ERRORS = { no_memory: "A placa ficou sem RAM para esta frase. Divida o texto em frases menores.", too_long: "Frase longa demais para a placa.", busy: "A placa ainda está ocupada. Tente de novo.", bad_request: "A placa não entendeu o pedido.", cancelled: "Cancelado." };
const RATE = 24000; let port, board, info, job, context, busy = false;

const show = (id, message) => { $(id).textContent = message ? t(message) : ""; $(id).hidden = !message; };
const log = (line) => { const l = $("log"); l.textContent += line + "\n"; l.scrollTop = l.scrollHeight; };
const lit = (name, on) => document.querySelector(`[data-l=${name}]`).classList.toggle("lit", on);
function refresh() {
  const ready = Boolean(board && info), pick = $("model").value, other = ready && pick && pick !== info.board, old = ready && (other || info.version !== firmware.boards[info.board]?.version), usable = ready && info.proto === 2;
  $("model").disabled = busy || Boolean(job); $("model-note").textContent = (BOARDS[pick]?.notes ?? ["O chip é lido antes de gravar. Se a sua for a TTGO T-Display, escolha na lista para usar a tela dela."]).map((n) => t(n)).join(" ");
  $("board").classList.toggle("on", ready); $("connect").hidden = Boolean(board); $("connect").disabled = busy; $("connect").classList.toggle("main", !port); $("connect").textContent = t(port && !board ? "Outra porta" : "Conectar");
  $("install").hidden = !port; $("install").disabled = busy || Boolean(job); $("install").classList.toggle("main", Boolean(port) && (!ready || old)); $("install").textContent = t(!ready ? "Instalar firmware" : other ? "Instalar a versão escolhida" : old ? "Atualizar firmware" : "Reinstalar");
  $("speak").disabled = !usable || busy; $("speak").textContent = t(job ? "Parar" : "Gerar na placa"); $("lang").disabled = Boolean(job) || busy; $("outdated").hidden = !ready || usable;
}
let heading; const title = (name, detail) => { heading = [name, detail]; $("board-name").textContent = typeof name === "function" ? name() : t(name); $("board-info").textContent = typeof detail === "function" ? detail() : t(detail); };
const stage = (s) => { $("stage").textContent = t(s); };

const events = {
  hello(i) { info = i; },
  stage(s) {
    if (s.id !== job?.id) return; job.heard = true; log(JSON.stringify(s)); if (job.silent) return; const p = job.pieces[s.part]; $("stage").textContent = t(STAGE[s.stage]) + (job.pieces.length > 1 ? ` (${s.part + 1}/${job.pieces.length})` : "");
    if (!job.hold) $("now").textContent = p.text; lit("rx", false); if (s.stage === "gerando") lit("gen", true);
  },
  audio(id, seq, samples) {
    if (id !== job?.id) return; const p = job.pieces[job.part]; job.first ??= performance.now() - job.started; lit("tx", true);
    if (seq !== p.got) job.lost += seq - p.got;
    p.got = seq + 1; job.samples.push(samples); draw(samples); job.count += samples.length; feedPlayer(samples);
    const parts = job.pieces.length; $("progress").style.width = `${100 * (job.part + Math.min(0.97, p.got / (p.text.length * 7 / job.speed))) / parts}%`;   // about 7 frames per letter
  },
  end(e) {
    if (e.id !== job?.id) return; log(JSON.stringify(e)); if (job.silent) { job.quiet.push(e); if (job.quiet.length === job.pieces.length) finish(); else measure(job.quiet.length); return; }
    job.stats.push(e); lit("gen", false); job.part++;
    if (job.next < job.pieces.length) sendNext(); if (job.part === job.pieces.length) played();
  },
  error(e) { log(JSON.stringify(e)); if (job && e.id === job.id) { const cancelled = e.error === "cancelled"; stop(cancelled ? null : ERRORS[e.error] ?? e.error); if (cancelled) stage("Parado"); } },
  lost() { if (busy) return; board = info = null; port = null; stop(job ? "A placa foi desconectada." : null); title("Placa desconectada", "Ligue a placa na USB e conecte."); refresh(); },
};

async function hello(p, timeout) {                            // opens the port and asks the firmware who it is
  const b = new Board(p, events); await b.open(); const h = await b.hello(timeout);
  if (h?.fw === "pingo-ttgo") Object.assign(h, { board: "ttgo", chip: "esp32", mhz: 240, heap: h.heap ?? 0 }); else if (h?.fw !== "pingo-edge") { await b.close(); return false; }
  board = b; port = p; info = h; return true;
}
async function attach(patience = 0) {                         // patience: ms to wait for a board that is restarting. Through the USB inside the chip it leaves and comes back, sometimes as another port
  info = board = null; const until = performance.now() + patience, id = port.getInfo().usbVendorId;
  for (;;) {
    const ports = patience && nativeUsb(port) ? [port, ...(await navigator.serial.getPorts()).filter((p) => p !== port && p.getInfo().usbVendorId === id)] : [port];
    for (const p of ports) try { if (await hello(p, 2500)) break; } catch (error) { if (performance.now() >= until) throw error; }
    if (board || performance.now() >= until) break;
    await sleep(400);
  }
  if (!board) return false;
  if (BOARDS[info.board]) $("model").value = info.board;
const i = info; title(() => t("{a} conectada", i.board === "ttgo" ? "TTGO T-Display" : CHIPS[i.chip]?.name ?? t("Placa")), () => t("Firmware {a}, {b} MHz, {c} KB de RAM livre", i.version, i.mhz, Math.round(i.heap / 1024)) + (i.link === "usb" ? t(", pela USB do próprio chip") : "")); return true;
}
async function download(chip, revision) {                     // runs with the chip already identified: checks the choice, then fetches that board's firmware
  const pick = $("model").value;
  if (pick && BOARDS[pick].chip !== chip) { $("model").value = chip; throw new WrongChip(t("você escolheu {a}, mas a placa tem um {b}. Nada foi gravado. Já troquei a escolha: confira e clique em instalar de novo", CHIPS[BOARDS[pick].chip].name, CHIPS[chip].name), chip); }
  const name = pick || chip, id = chip === "esp32p4" && revision < 200 ? "esp32p4v1" : name;
  if (chip === "esp32p4" && revision >= 200 && revision < 301) throw new WrongChip(t("a revisão {a} do ESP32-P4 não é atendida por este firmware. Nada foi gravado", (revision / 100).toFixed(1)));
  return Promise.all(firmware.boards[id].parts.map(async ({ offset, file, size, md5, sha256 }) => {
    const reply = await fetch(`firmware/${firmware.boards[id].version}/${id}/${file}`).catch(() => null); if (!reply?.ok) throw new Error(t("não consegui baixar o firmware. Confira a internet e tente de novo"));
    const bytes = new Uint8Array(await reply.arrayBuffer()), hash = [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))].map((x) => x.toString(16).padStart(2, "0")).join("");
    if (bytes.length !== size || hash !== sha256) throw new Error(t("o firmware baixado veio incompleto. Tente de novo")); return { offset, md5, bytes };
  }));
}
async function guarded(work) {
  busy = true; show("board-error"); refresh();
  try { await work(); } catch (error) {
    console.error(error);
    if (error.name !== "NotFoundError") show("board-error", error.name === "InvalidStateError" || error.name === "NetworkError" ? "Não consegui abrir a porta. Feche outros programas que usam a placa e tente de novo." : t("Não deu certo: {a}.", error.message));
  }
  busy = false; refresh();
}
$("connect").onclick = () => guarded(async () => {
  if (!navigator.serial) throw new Error(t("este navegador não tem Web Serial. Use o Chrome ou o Edge no computador"));
  port = await navigator.serial.requestPort({ filters: FILTERS }); title("Conectando", "Procurando o firmware do Pingo na placa.");
  if (!await attach()) title("Placa sem o firmware do Pingo", "Instale agora. Isso substitui o programa que está nela.");
});
$("install").onclick = () => guarded(async () => {
  const bar = $("install-bar"); bar.hidden = false; title("Instalando", "Não desligue a placa.");
  try {
    if (board) { await board.close(); board = info = null; }
    await install(port, download, (phase, f) => { $("board-info").textContent = `${phase}, ${Math.round(100 * f)}%. ${t("Não desligue a placa.")}`; bar.firstChild.style.width = `${100 * f}%`; });
    await sleep(300); if (!await attach(8000)) throw new Error(t("gravei o firmware, mas a placa não respondeu. Aperte RESET nela e conecte de novo"));
  } catch (error) {
    if (error instanceof WrongChip) title(error.chip ? () => t("Placa com {a}", CHIPS[error.chip].name) : "Placa não atendida", "O programa que estava nela continua lá."); else title("Instalação incompleta", "Você pode tentar de novo sem risco para a placa.");
    throw error;
  } finally { bar.hidden = true; }
});

for (const [id, b] of Object.entries(BOARDS)) $("model").add(new Option(b.name, id));
$("model").onchange = refresh;

/* ---- language: of the voice and of the page ---- */
const SAMPLE = { pt: "Olá, eu sou a voz da SemFence. Estou falando de dentro de um ESP32.", en: "Hi, I am the voice of SemFence. I am speaking from inside an ESP32." };
const still = [...document.querySelectorAll("[data-t]")].map((e) => [e, e.innerHTML.trim().replace(/\s+/g, " ")]);
function language(l) {
  const untouched = Object.values(SAMPLE).includes($("text").value.trim()) || !$("text").value.trim(); setLang(l); $("lang").value = l; document.documentElement.lang = l === "en" ? "en" : "pt-BR"; document.title = t("Pingo edge no ESP32");
  for (const [e, html] of still) e.innerHTML = t(html);
  for (const o of $("model").options) o.textContent = t(BOARDS[o.value]?.name ?? "Detectar o chip sozinho"); if (untouched) $("text").value = SAMPLE[l]; $("speed").oninput(); if (heading) title(...heading); try { localStorage.setItem("lang", l); } catch {} refresh();
}

/* ---- speaking ---- */
$("speed").oninput = () => { $("speed-value").textContent = num(Number($("speed").value)); };
$("speak").onclick = async () => {
  if (job) { board.cancel(); return stop(null, "Parado"); }
  show("speak-error"); const pieces = plan($("text").value, Math.min(300, info.max_text)).map((text) => ({ text, got: 0 }));
  $("live").hidden = false; $("result").hidden = true; $("log").textContent = ""; $("progress").style.width = "0"; clearWave();
  if (!pieces.length) { stage("Pronto"); $("now").textContent = ""; return show("speak-error", "Escreva algo para a placa falar."); }
  context ??= new AudioContext({ sampleRate: RATE }); context.resume(); $("audio").pause();
  job = { id: 1 + Math.floor(Math.random() * 65000), pieces, part: 0, next: 0, lang: lang === "en" ? 1 : 0, voice: Number($("voice").value), speed: Number($("speed").value), started: performance.now(), samples: [], count: 0, stats: [], quiet: [], lost: 0, playAt: 0, queue: [], nodes: [] };
  stage("Enviando o texto"); $("now").textContent = pieces[0].text; lit("rx", true); refresh(); sendNext(); sendNext();
  const mine = job; setTimeout(() => { if (job === mine && !mine.heard) { board?.cancel(); stop("A placa não respondeu ao pedido. Tente de novo."); } }, 6000);
};
const request = (part, silent) => board.speak({ id: job.id, part, parts: job.pieces.length, voice: job.voice, speed: job.speed, lang: job.lang, silent, text: job.pieces[part].text }).catch((e) => stop(e.message));
function sendNext() { if (job.next < job.pieces.length) request(job.next++, false); }      // the board keeps one piece waiting, so there is no gap between sentences
function played() {                                            // the USB is slower than the chip: the same text once more, without sending the audio, gives the speed of the chip alone
  flushPlayer(); job.silent = true; stage("Medindo a velocidade"); $("progress").style.width = "100%"; measure(0);
}
const measure = (part) => request(part, true);
function feedPlayer(samples) {                                 // plays while receiving: 0.25 s of cushion, then chunk after chunk; a board slower than speech plays at the end
  job.queue.push(samples); if (job.hold || (!job.playAt && job.queue.length < 25)) return;
  if (!job.playAt && 240 / (performance.now() - job.started - job.first) < 0.95) { job.hold = true; $("now").textContent = t("Esta placa gera mais devagar que a fala. O som toca quando ficar pronto."); return; }
  if (job.queue.length < 5 && job.playAt) return; flushPlayer();
}
function flushPlayer() {
  const n = job.queue.reduce((s, q) => s + q.length, 0); if (!n) return;
  const b = context.createBuffer(1, n, RATE), d = b.getChannelData(0); let o = 0; for (const q of job.queue) for (const x of q) d[o++] = x / 32768;
  job.queue = []; const node = context.createBufferSource(); node.buffer = b; node.connect(context.destination);
  if (job.playAt && job.playAt < context.currentTime) job.gaps = (job.gaps ?? 0) + 1;
  job.playAt = Math.max(job.playAt, context.currentTime + 0.05); node.start(job.playAt); job.playAt += b.duration; job.nodes.push(node);
}
function finish() {
  const all = new Int16Array(job.count); let o = 0; for (const x of job.samples) { all.set(x, o); o += x.length; }
  const secs = job.count / RATE, sum = (list, k) => list.reduce((x, e) => x + e[k], 0), work = sum(job.quiet, "total_ms") / 1000;
  URL.revokeObjectURL($("audio").src); const url = URL.createObjectURL(new Blob([wavBytes(all, RATE)], { type: "audio/wav" })); $("audio").src = url; $("download").href = url;
  $("m-audio").textContent = `${num(secs)} s`; $("m-time").textContent = `${num(work)} s`; $("m-speed").textContent = `${num(secs / work)}×`; $("m-first").textContent = `${num(job.quiet[0].first_audio_ms, 0)} ms`;
  log(t("com o som passando pela USB: {a}×; quadros perdidos {b}; pausas no som {c}", num(secs / (sum(job.stats, "total_ms") / 1000)), job.lost, job.gaps ?? 0));
  $("result").hidden = false; stage("Concluído"); $("now").textContent = $("text").value.trim(); job = null; ["rx", "gen", "tx"].forEach((l) => lit(l, false)); refresh();
}
function stop(message, label) {
  if (job) for (const n of job.nodes) try { n.stop(); } catch {}
  job = null; ["rx", "gen", "tx"].forEach((l) => lit(l, false)); if (message) { show("speak-error", message); stage("Erro"); } else if (label) stage(label); refresh();
}

/* ---- waveform: one column per 10 ms frame, scrolling when it fills up ---- */
const wave = $("wave"), pen = wave.getContext("2d"); let column = 0;
function clearWave() { column = 0; pen.clearRect(0, 0, wave.width, wave.height); }
function draw(samples) {
  let peak = 0; for (const x of samples) peak = Math.max(peak, Math.abs(x)); const W = 3, h = Math.max(2, peak / 32768 * wave.height);
  if (column + W > wave.width) { const keep = pen.getImageData(W * 100, 0, wave.width - W * 100, wave.height); clearWave(); pen.putImageData(keep, 0, 0); column = wave.width - W * 100 - (wave.width % W); }
  pen.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--teal"); pen.fillRect(column, (wave.height - h) / 2, W - 1, h); column += W;
}
$("lang").onchange = () => language($("lang").value);
title("Placa desconectada", "Ligue a placa na USB e conecte."); let saved; try { saved = localStorage.getItem("lang"); } catch {}
const asked = new URLSearchParams(location.search).get("lang") ?? saved ?? (navigator.language.startsWith("pt") ? "pt" : "en"); language(asked === "en" ? "en" : "pt");
