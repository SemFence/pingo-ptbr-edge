/* Pingo edge on ESP32-family boards, in Brazilian Portuguese and English. The page sends plain text over USB; the board reads it, speaks it and streams the 24 kHz PCM back.
 * On the TTGO T-Display V1 (PINGO_TTGO) it also shows on the 135x240 ST7789 screen what it is doing; other boards get no screen and none of its pins are touched.
 *   core 1: reading, vocoder and audio sending      core 0: acoustic decoder (a task of the engine), serial input, screen
 * On single-core chips everything shares the core. */
#include <stdio.h>
#include <string.h>
#include <math.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#if PINGO_TTGO
#include "driver/spi_master.h"
#include "driver/gpio.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_vendor.h"
#include "esp_lcd_panel_ops.h"
#endif
#include "esp_timer.h"
#include "esp_rom_crc.h"
#include "esp_heap_caps.h"
#include "esp_app_desc.h"
#include "esp_system.h"
#include "voice.h"
#include "proto.h"
#include "link.h"
#include "ui.h"

#define STRIP 17
#define LAST_CORE (portNUM_PROCESSORS - 1)
#define INTERNAL (MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT)
enum { LCD_MOSI = 19, LCD_SCLK = 18, LCD_CS = 5, LCD_DC = 16, LCD_RST = 23, LCD_BL = 4 };

static ui_state ui; static SemaphoreHandle_t ui_lock, tx_lock;
static QueueHandle_t reqs;
static volatile bool cancel; static volatile int64_t last_host, last_rx; static volatile uint32_t tx_bytes;
static void *mem; static const voice_t *const VOICES[] = { &voice_pt, &voice_en };
#if PINGO_WEIGHTS_IN_RAM
int8_t pingo_w16[PINGO_W16] __attribute__((aligned(4)));     /* the vocoder's weights of the language in use */
#endif
#define UI(...) do { xSemaphoreTake(ui_lock, portMAX_DELAY); __VA_ARGS__; xSemaphoreGive(ui_lock); } while (0)
static inline int64_t now(void) { return esp_timer_get_time(); }

/* ---- serial output ---- */
static void send(uint8_t *frame, uint8_t type, const void *payload, size_t len) {
    size_t n = proto_frame(frame, type, payload, len);
    xSemaphoreTake(tx_lock, portMAX_DELAY); link_write(frame, n); tx_bytes += n; xSemaphoreGive(tx_lock);
}
#define SEND_JSON(type, ...) do { uint8_t f_[420]; int n_ = snprintf((char *)f_ + 5, sizeof f_ - PROTO_OVERHEAD, __VA_ARGS__); send(f_, type, f_ + 5, n_); } while (0)
static int free_kb(void) { return heap_caps_get_free_size(INTERNAL) / 1024; }
static void hello(void) {
    SEND_JSON('H', "{\"fw\":\"pingo-edge\",\"proto\":2,\"langs\":[\"pt\",\"en\"],\"version\":\"%s\",\"board\":\"%s\",\"chip\":\"%s\",\"link\":\"%s\",\"weights\":\"%s\",\"mhz\":%d,\"max_text\":%d,\"heap\":%u,\"min_heap\":%u,\"largest\":%u,\"reset\":%d}", esp_app_get_description()->version,
              PINGO_BOARD, CONFIG_IDF_TARGET, link_name(), PINGO_WEIGHTS_IN_RAM ? "ram" : "flash", CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ, PROTO_MAXTEXT, (unsigned)heap_caps_get_free_size(INTERNAL),
              (unsigned)heap_caps_get_minimum_free_size(INTERNAL), (unsigned)heap_caps_get_largest_free_block(INTERNAL), (int)esp_reset_reason());
}
static void stage(const proto_req *r, int st, const char *name) {
    UI(ui.stage = st);
    SEND_JSON('T', "{\"id\":%u,\"part\":%u,\"stage\":\"%s\",\"heap\":%d}", r->id, r->part, name, free_kb());
}
static void fail(const proto_req *r, const char *code, const char *note) {
    UI(ui.stage = UI_ERROR; ui.gen = 0; snprintf(ui.note, sizeof ui.note, "%s", note)); SEND_JSON('R', "{\"id\":%u,\"part\":%u,\"error\":\"%s\"}", r ? r->id : 0, r ? r->part : 0, code);
}

/* ---- serial input (core 0) ---- */
static void rx_task(void *arg) {
    const int link = (int)(intptr_t)arg; static proto_rx *rxs[LINKS]; static proto_req *reqbuf[LINKS]; uint8_t b[128]; rxs[link] = heap_caps_calloc(1, sizeof(proto_rx), INTERNAL); reqbuf[link] = heap_caps_calloc(1, sizeof(proto_req), INTERNAL);
    #define rx (*rxs[link])
    #define req (*reqbuf[link])
    for (;;) {
        int n = link_read(link, b, sizeof b);
        for (int i = 0; i < n; i++) if (proto_feed(&rx, b[i])) {
            last_host = now(); link_use(link);
            if (rx.type == 'P') hello();
            else if (rx.type == 'X') cancel = true;
            else if (rx.type == 'S') {
                last_rx = now(); int e = proto_parse_req(rx.buf, rx.len, &req);
                if (e) { fail(NULL, "bad_request", ui.lang ? "Bad request" : "Pedido inv\xE1lido"); continue; }
                if (req.part == 0) cancel = false;
                if (xQueueSend(reqs, &req, 0) != pdTRUE) SEND_JSON('R', "{\"id\":%u,\"part\":%u,\"error\":\"busy\"}", req.id, req.part);
            }
        }
    }
    #undef rx
    #undef req
}

/* ---- synthesis ---- */
static void latin1(const char *u, char *o, int max) {                  /* for the screen */
    for (; *u && max > 1; u++) { uint8_t c = *u; if (c < 0x80) *o++ = c; else if (c == 0xC2 || c == 0xC3) *o++ = (char)((c & 3) << 6 | (*++u & 63)); else if (c >= 0xC0) *o++ = '-'; else continue; max--; }
    *o = 0;
}
static void speak(const proto_req *r) {
    static uint8_t pkt[4 + 240 * 2 + PROTO_OVERHEAD]; static int16_t pcm[240]; static int in_use = -1;
    const voice_t *v = VOICES[r->lang]; const bool silent = r->flags & PROTO_SILENT;
    UI(ui.part = r->part; ui.parts = r->parts; ui.frames = 0; ui.done = 0; ui.xrt = 0; ui.lang = r->lang; latin1(r->text, ui.text, sizeof ui.text));
    if (in_use != r->lang) { if (PINGO_WEIGHTS_IN_RAM && in_use >= 0) v->forget(); in_use = r->lang; }
    stage(r, UI_ENCODE, "encoder");
    const int64_t t0 = now(); int64_t wait_tx = 0, first = 0; uint32_t crc = 0; float ss = 0, peak = 0; int n, frames_out = 0, samples = 0;
    if (v->start(mem, r->text, r->voice, r->speed)) { fail(r, "too_long", ui.lang ? "Text too long" : "Texto longo demais"); return; }
    while (!cancel && (n = v->next(mem, pcm, 240)) > 0) {
        if (!first) { first = now(); int64_t a = now(); stage(r, UI_GEN, "gerando"); UI(ui.gen = 1); wait_tx += now() - a; }
        crc = esp_rom_crc32_le(crc, (const uint8_t *)pcm, n * 2); samples += n;
        for (int i = 0; i < n; i++) { float x = pcm[i], m = fabsf(x); if (m > peak) peak = m; ss += x * x; }
        if (!silent) {
            const int64_t b = now(); uint8_t *p = pkt + 5; p[0] = r->id; p[1] = r->id >> 8; p[2] = frames_out; p[3] = frames_out >> 8;
            memcpy(p + 4, pcm, n * 2); send(pkt, 'A', p, 4 + n * 2); wait_tx += now() - b;
        }
        frames_out++; ui.frames = frames_out; ui.done = v->done(mem); ui.xrt = samples / 24000.f / ((now() - t0) * 1e-6f);
    }
    const int64_t t2 = now(); UI(ui.gen = 0);
    if (cancel) { v->start(mem, "", 0, 1.f); UI(ui.stage = UI_READY); SEND_JSON('R', "{\"id\":%u,\"part\":%u,\"error\":\"cancelled\"}", r->id, r->part); return; }
    UI(ui.stage = UI_SEND; ui.done = 1);
    SEND_JSON('E', "{\"id\":%u,\"part\":%u,\"silent\":%d,\"frames\":%d,\"samples\":%d,\"total_ms\":%.1f,\"wait_usb_ms\":%.1f,\"first_audio_ms\":%.1f,\"rms\":%.0f,\"peak\":%.0f,\"crc\":\"%08lx\",\"heap_kb\":%d,\"stack_left\":%u}",
              r->id, r->part, silent, frames_out, samples, (t2 - t0) / 1e3, wait_tx / 1e3, first ? (first - t0) / 1e3 : 0., samples ? sqrt(ss / samples) : 0., (double)peak, (unsigned long)crc, free_kb(), (unsigned)uxTaskGetStackHighWaterMark(NULL));
    link_flush(); if (r->part + 1 >= r->parts) UI(ui.stage = UI_DONE);
}
static void synth_task(void *arg) { proto_req *r = heap_caps_malloc(sizeof *r, INTERNAL); for (;;) if (xQueueReceive(reqs, r, portMAX_DELAY) == pdTRUE && !cancel) speak(r); }

#if PINGO_TTGO
/* ---- screen (core 0, low priority): only the strips that changed go to the panel ---- */
static SemaphoreHandle_t lcd_done;
static bool lcd_cb(esp_lcd_panel_io_handle_t io, esp_lcd_panel_io_event_data_t *e, void *ctx) { BaseType_t w = pdFALSE; xSemaphoreGiveFromISR(lcd_done, &w); return w == pdTRUE; }
static void ui_task(void *arg) {
    static uint32_t seen[(UI_H + STRIP - 1) / STRIP]; static ui_state s; uint32_t last_tx = 0; int64_t last_t = now(), tx_seen = -10000000;
    lcd_done = xSemaphoreCreateBinary(); esp_lcd_panel_io_handle_t io; esp_lcd_panel_handle_t lcd; uint16_t *buf = heap_caps_malloc(UI_W * STRIP * 2, MALLOC_CAP_DMA);
    spi_bus_config_t bus = { .mosi_io_num = LCD_MOSI, .miso_io_num = -1, .sclk_io_num = LCD_SCLK, .quadwp_io_num = -1, .quadhd_io_num = -1, .max_transfer_sz = UI_W * STRIP * 2 };
    esp_lcd_panel_io_spi_config_t ioc = { .cs_gpio_num = LCD_CS, .dc_gpio_num = LCD_DC, .spi_mode = 0, .pclk_hz = 40 * 1000 * 1000, .trans_queue_depth = 2, .on_color_trans_done = lcd_cb, .lcd_cmd_bits = 8, .lcd_param_bits = 8 };
    esp_lcd_panel_dev_config_t pc = { .reset_gpio_num = LCD_RST, .rgb_ele_order = LCD_RGB_ELEMENT_ORDER_BGR, .bits_per_pixel = 16 };
    if (!buf || spi_bus_initialize(SPI2_HOST, &bus, SPI_DMA_CH_AUTO) || esp_lcd_new_panel_io_spi((esp_lcd_spi_bus_handle_t)SPI2_HOST, &ioc, &io) || esp_lcd_new_panel_st7789(io, &pc, &lcd)) vTaskDelete(NULL);
    esp_lcd_panel_reset(lcd); esp_lcd_panel_init(lcd); esp_lcd_panel_invert_color(lcd, true); esp_lcd_panel_swap_xy(lcd, true); esp_lcd_panel_mirror(lcd, true, false); esp_lcd_panel_set_gap(lcd, 40, 53);
    for (bool lit = false;; vTaskDelay(pdMS_TO_TICKS(120))) {
        int64_t t = now(); uint32_t b = tx_bytes;
        xSemaphoreTake(ui_lock, portMAX_DELAY);
        ui.host = t - last_host < 3000000 && last_host; ui.rx = t - last_rx < 400000 && last_rx; ui.heap_kb = free_kb();
        if (b - last_tx > 1000) tx_seen = t;
        ui.tx = t - tx_seen < 300000; ui.tx_kbs = (int)((b - last_tx) * 1000.0 / (t - last_t)); s = ui;
        xSemaphoreGive(ui_lock); last_tx = b; last_t = t;
        for (int i = 0, y0 = 0; y0 < UI_H; y0 += STRIP, i++) {
            int h = UI_H - y0 < STRIP ? UI_H - y0 : STRIP; ui_render(&s, y0, h, buf);
            uint32_t c = 2166136261u; for (int k = 0; k < UI_W * h; k++) c = (c ^ buf[k]) * 16777619u;
            if (c == seen[i] && lit) continue;
            seen[i] = c; esp_lcd_panel_draw_bitmap(lcd, 0, y0, UI_W, y0 + h, buf); xSemaphoreTake(lcd_done, portMAX_DELAY);
        }
        if (!lit) { esp_lcd_panel_disp_on_off(lcd, true); gpio_set_direction(LCD_BL, GPIO_MODE_OUTPUT); gpio_set_level(LCD_BL, 1); lit = true; }
    }
}
#endif

void app_main(void) {
#if PINGO_EMULATOR > 1
    heap_caps_malloc(PINGO_EMULATOR, INTERNAL);
#endif
    link_init(); ui_lock = xSemaphoreCreateMutex(); tx_lock = xSemaphoreCreateMutex();
    mem = heap_caps_calloc(1, voice_pt.size > voice_en.size ? voice_pt.size : voice_en.size, INTERNAL); reqs = xQueueCreate(2, sizeof(proto_req));
#if PINGO_TTGO
    xTaskCreatePinnedToCore(ui_task, "ui", 3584, NULL, 2, NULL, 0);
#endif
    xTaskCreatePinnedToCore(synth_task, "synth", 13312, NULL, 5, NULL, LAST_CORE); vTaskDelay(pdMS_TO_TICKS(300));
    UI(ui.stage = mem ? UI_READY : UI_ERROR); if (mem) for (int i = 0; i < LINKS; i++) xTaskCreatePinnedToCore(rx_task, "rx", 3072, (void *)(intptr_t)i, 10, NULL, 0);
    hello();
}
