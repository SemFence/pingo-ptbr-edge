// The chips the firmware is built for and what the installer needs to know about each one (from esptool 4.x).
// boot: flash offset of the bootloader. wdt: registers of the two watchdogs that stay on when the chip is flashed through its native USB: [protect, config, key, swd protect, swd config, swd key, swd bit]
const lp = (base, conf = 0x1c, protect = 0x20, unlock = 0x18) => [base + unlock, base, 0x50d83aa1, base + protect, base + conf, 0x50d83aa1, 1 << 18];
export const CHIPS = {
  esp32: { name: "ESP32", id: 0, magic: 0x00f01d83, boot: 0x1000 },
  esp32s2: { name: "ESP32-S2", id: 2, magic: 0x000007c6, boot: 0x1000 },
  esp32s3: { name: "ESP32-S3", id: 9, boot: 0, wdt: [0x600080b0, 0x60008098, 0x50d83aa1, 0x600080b8, 0x600080b4, 0x8f1d312a, 1 << 31] },
  esp32c3: { name: "ESP32-C3", id: 5, boot: 0, wdt: [0x600080a8, 0x60008090, 0x50d83aa1, 0x600080b0, 0x600080ac, 0x8f1d312a, 1 << 31] },
  esp32c5: { name: "ESP32-C5", id: 23, boot: 0x2000, wdt: lp(0x600b1c00) },
  esp32c6: { name: "ESP32-C6", id: 13, boot: 0, wdt: lp(0x600b1c00) },
  esp32c61: { name: "ESP32-C61", id: 20, boot: 0, wdt: lp(0x600b1c00) },
  esp32h2: { name: "ESP32-H2", id: 16, boot: 0, wdt: lp(0x600b1c00, 0x20, 0x24, 0x1c) },
  esp32p4: { name: "ESP32-P4", id: 18, boot: 0x2000, wdt: lp(0x50116000) },
};
export const TOO_SMALL = { 12: "ESP32-C2" };
// What people pick on the page. Only what was really checked is said here.
const EMULATED = "Funcionou no emulador da Espressif. Ainda não testamos numa placa de verdade.", BUILT = "Compilado para este chip, mas ainda não testado em nenhuma placa.", SLOW = "Este chip deve gerar mais devagar que a fala; o som toca quando fica pronto.";
export const BOARDS = {
  ttgo: { chip: "esp32", name: "TTGO T-Display V1 (ESP32 com tela)", notes: ["Testada na placa: gera perto de 4 vezes mais rápido que a fala e mostra o andamento na tela."] },
  esp32: { chip: "esp32", name: "ESP32 comum", notes: ["O mesmo chip da TTGO, sem usar tela.", BUILT] },
  esp32s3: { chip: "esp32s3", name: "ESP32-S3", notes: [EMULATED] },
  esp32s2: { chip: "esp32s2", name: "ESP32-S2", notes: [BUILT, SLOW, "Precisa da porta UART: a USB nativa deste chip não serve."] },
  esp32c3: { chip: "esp32c3", name: "ESP32-C3", notes: [EMULATED, SLOW] },
  esp32c5: { chip: "esp32c5", name: "ESP32-C5", notes: [BUILT, SLOW] },
  esp32c6: { chip: "esp32c6", name: "ESP32-C6", notes: [BUILT, SLOW] },
  esp32c61: { chip: "esp32c61", name: "ESP32-C61", notes: [BUILT, SLOW] },
  esp32h2: { chip: "esp32h2", name: "ESP32-H2", notes: [BUILT, SLOW] },
  esp32p4: { chip: "esp32p4", name: "ESP32-P4", notes: [BUILT] },
};
