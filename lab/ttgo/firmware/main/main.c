/* pingo-ptbr edge on ESP32-family boards. The page sends phonemes over USB; the board speaks them with the published C runtime and streams the PCM back.
 * On the TTGO T-Display V1 (PINGO_TTGO) it also shows on the 135x240 ST7789 screen what it is doing; other boards get no screen and none of its pins are touched.
 *   core 1: encoder, vocoder and audio sending      core 0: acoustic decoder (one 10 ms frame at a time), serial input, screen
 * On single-core chips everything shares the core; the queue between the two halves works the same way. */
#include <stdio.h>
#include <string.h>
#include <math.h>
#include "kernels.h"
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
#include "esp_heap_caps.h"
#include "esp_app_desc.h"
#include "esp_system.h"
#include "acoustic.h"
#include "acoustic_fast.h"
#include "fargan_xs.h"
#include "proto.h"
#include "link.h"
#include "ui.h"

#define STRIP 17
#define LAST_CORE (portNUM_PROCESSORS - 1)
#define INTERNAL (MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT)
enum { LCD_MOSI = 19, LCD_SCLK = 18, LCD_CS = 5, LCD_DC = 16, LCD_RST = 23, LCD_BL = 4 };

static ui_state ui; static SemaphoreHandle_t ui_lock, tx_lock, ac_done;
static QueueHandle_t reqs, frames;
static TaskHandle_t ac_task_h;
static volatile bool cancel; static volatile int64_t last_host, last_rx; static volatile uint32_t tx_bytes;
static int max_tokens; static const char *kernel;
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
    SEND_JSON('H', "{\"fw\":\"pingo-edge\",\"version\":\"%s\",\"board\":\"%s\",\"chip\":\"%s\",\"link\":\"%s\",\"kernel\":\"%s\",\"mhz\":%d,\"max_tokens\":%d,\"heap\":%u,\"min_heap\":%u,\"largest\":%u,\"reset\":%d}", esp_app_get_description()->version,
              PINGO_BOARD, CONFIG_IDF_TARGET, link_name(), kernel, CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ, max_tokens, (unsigned)heap_caps_get_free_size(INTERNAL),
              (unsigned)heap_caps_get_minimum_free_size(INTERNAL), (unsigned)heap_caps_get_largest_free_block(INTERNAL), (int)esp_reset_reason());
}
static void stage(const proto_req *r, int st, const char *name, int total) {
    UI(ui.stage = st; ui.frames_total = total);
    SEND_JSON('T', "{\"id\":%u,\"part\":%u,\"stage\":\"%s\",\"frames\":%d,\"heap\":%d}", r->id, r->part, name, total, free_kb());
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
                if (e) { fail(NULL, "bad_request", "Pedido inv\xE1lido"); continue; }
                if (req.part == 0) cancel = false;
                if (xQueueSend(reqs, &req, 0) != pdTRUE) SEND_JSON('R', "{\"id\":%u,\"part\":%u,\"error\":\"busy\"}", req.id, req.part);
            }
        }
    }
    #undef rx
    #undef req
}

/* ---- synthesis ---- */
static struct { const float *enc; const int *dur; int L; ac_dec_state *ds; int64_t busy; } job;    /* handed to the acoustic decoder on core 0 */

static void ac_task(void *arg) {
    float out[XS_NF];
    for (;;) {
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY); int64_t busy = 0; int t = 0;
        for (int i = 0; i < job.L; i++) for (int k = 0; k < job.dur[i]; k++, t++) {
            if (!cancel) {
                int64_t a = now(); const int d = job.dur[i];
                float fr = ((float)k + 0.5f) / (float)d, ph[4] = { 2 * fr - 1, sinf(3.14159265f * fr), cosf(3.14159265f * fr), logf(1.f + d) / logf(1.f + AC_CFG_MAX_TOKEN_FRAMES) };
                ac_dec_frame(job.ds, job.enc + i * AC_W, ph, t, out); busy += now() - a;
            }
            xQueueSend(frames, out, portMAX_DELAY);
        }
        job.busy = busy; xSemaphoreGive(ac_done);
    }
}

static void speak(const proto_req *r) {
    typedef struct { int tok[AC_MAXTOK], st[AC_MAXTOK], mask[AC_MAXTOK], dur[AC_MAXTOK]; float ld[AC_MAXTOK]; xs_state vs; uint8_t pkt[4 + XS_FRAME * 2 + PROTO_OVERHEAD]; } work;
    static work *w; if (!w) w = heap_caps_calloc(1, sizeof *w, INTERNAL); int *tok = w->tok, *st = w->st, *mask = w->mask, *dur = w->dur; float *ld = w->ld; uint8_t *pkt = w->pkt;     /* allocated once, at start-up */
    if (!r) return;
    const int L = r->L; int64_t t0 = now();
    UI(ui.part = r->part; ui.parts = r->parts; ui.frames = 0; ui.frames_total = 0; ui.xrt = 0; strcpy(ui.text, r->text));
    stage(r, UI_ENCODE, "encoder", 0);
    if (L > max_tokens) { fail(r, "too_long", "Frase longa demais"); return; }
    for (int i = 0; i < L; i++) { tok[i] = r->tok[i]; st[i] = r->stress[i]; mask[i] = r->mask[i]; }
    ac_enc_ws ws; void *wm = heap_caps_malloc(ac_enc_ws_bytes(L), INTERNAL); float *enc = heap_caps_malloc(sizeof(float) * L * AC_W, INTERNAL);
    if (!wm || !enc) { free(wm); free(enc); fail(r, "no_memory", "Sem RAM para esta frase"); return; }
    ac_enc_ws_bind(&ws, wm, L); ac_encode(&ws, tok, st, r->voice, L, enc, ld, NULL); int low = free_kb(); free(wm);
    const int T = ac_durations(ld, tok, mask, L, r->speed, dur); int64_t t1 = now();
    ac_dec_state *ds = heap_caps_malloc(sizeof *ds, INTERNAL);
    if (!ds || T < 2) { free(ds); free(enc); fail(r, "no_memory", "Sem RAM para esta frase"); return; }
    ac_dec_init(ds); xs_init(&w->vs); job.enc = enc; job.dur = dur; job.L = L; job.ds = ds;
    stage(r, UI_GEN, "gerando", T); UI(ui.gen = 1); xTaskNotifyGive(ac_task_h);
    float hist[5 * XS_NF], f[XS_NF], ex[XS_FRAME], y = 0.f, peak = 0.f; float ss = 0.f; int64_t voc = 0, wait_ac = 0, wait_tx = 0, first = 0;
    for (int n = -1; n < T; n++) {                 /* the vocoder runs one frame behind the acoustic model; the last frame is repeated */
        if (n < T - 1) { int64_t a = now(); xQueueReceive(frames, f, portMAX_DELAY); wait_ac += now() - a; }
        if (cancel) continue;
        if (n < 0) { for (int j = 0; j < 5; j++) memcpy(hist + j * XS_NF, f, sizeof f); continue; }
        memmove(hist, hist + XS_NF, 4 * XS_NF * sizeof(float)); memcpy(hist + 4 * XS_NF, f, sizeof f);
        int64_t a = now(); xs_frame(&w->vs, hist, ex);
        uint8_t *p = pkt + 5; p[0] = r->id; p[1] = r->id >> 8; p[2] = n; p[3] = n >> 8;
        for (int i = 0; i < XS_FRAME; i++) {
            y = ex[i] + 0.85f * y; float v = y * 32767.f, m = fabsf(v); if (m > peak) peak = m; v = v > 32767.f ? 32767.f : v < -32768.f ? -32768.f : v; int s = (int)lrintf(v);
            p[4 + 2 * i] = s & 0xFF; p[5 + 2 * i] = s >> 8 & 0xFF; ss += (float)s * (float)s;
        }
        int64_t b = now(); voc += b - a; send(pkt, 'A', p, 4 + 2 * XS_FRAME); wait_tx += now() - b; if (!first) first = now();
        ui.frames = n + 1; ui.xrt = (n + 1) * 0.01f / ((now() - t0) * 1e-6f);
    }
    int64_t t2 = now(); xSemaphoreTake(ac_done, portMAX_DELAY); free(ds); free(enc); UI(ui.gen = 0);
    if (cancel) { UI(ui.stage = UI_READY); SEND_JSON('R', "{\"id\":%u,\"part\":%u,\"error\":\"cancelled\"}", r->id, r->part); return; }
    UI(ui.stage = UI_SEND);
    SEND_JSON('E', "{\"id\":%u,\"part\":%u,\"tokens\":%d,\"frames\":%d,\"total_ms\":%.1f,\"encoder_ms\":%.1f,\"acoustic_ms\":%.1f,\"vocoder_ms\":%.1f,\"wait_acoustic_ms\":%.1f,\"wait_usb_ms\":%.1f,\"first_audio_ms\":%.1f,\"rms\":%.0f,\"peak\":%.0f,\"heap_low_kb\":%d,\"stack_left\":[%u,%u]}",
              r->id, r->part, L, T, (t2 - t0) / 1e3, (t1 - t0) / 1e3, job.busy / 1e3, voc / 1e3, wait_ac / 1e3, wait_tx / 1e3, (first - t0) / 1e3, sqrt(ss / ((double)T * XS_FRAME)), (double)peak, low,
              (unsigned)uxTaskGetStackHighWaterMark(NULL), (unsigned)uxTaskGetStackHighWaterMark(ac_task_h));
    link_flush(); if (r->part + 1 >= r->parts) UI(ui.stage = UI_DONE);
}
static void synth_task(void *arg) { proto_req *r = heap_caps_malloc(sizeof *r, INTERNAL); speak(NULL); for (;;) if (xQueueReceive(reqs, r, portMAX_DELAY) == pdTRUE && !cancel) speak(r); }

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
    kernel = kernel_init(); link_init(); ui_lock = xSemaphoreCreateMutex(); tx_lock = xSemaphoreCreateMutex(); ac_done = xSemaphoreCreateBinary();
    reqs = xQueueCreate(2, sizeof(proto_req)); frames = xQueueCreate(8, XS_NF * sizeof(float));
#if PINGO_TTGO
    xTaskCreatePinnedToCore(ui_task, "ui", 3584, NULL, 2, NULL, 0);
#endif
    xTaskCreatePinnedToCore(ac_task, "acoustic", 7168, NULL, 4, &ac_task_h, 0); xTaskCreatePinnedToCore(synth_task, "synth", 13312, NULL, 5, NULL, LAST_CORE); vTaskDelay(pdMS_TO_TICKS(300));
    /* the decoder reads its weights 100 times per second: spare instruction RAM if the chip lets us use it, else ordinary RAM if plenty is left, else they stay in flash */
    void *fast = heap_caps_malloc(ac_fast_bytes(), MALLOC_CAP_32BIT | MALLOC_CAP_EXEC); if (!fast && heap_caps_get_free_size(INTERNAL) > ac_fast_bytes() + 180 * 1024) fast = heap_caps_malloc(ac_fast_bytes(), INTERNAL);
    if (fast) ac_fast_move(fast);
    for (max_tokens = PROTO_MAXTOK; max_tokens > 32; max_tokens -= 8) {      /* longest sentence whose encoder (and then the decoder state) really fits in this board's RAM */
        void *a = heap_caps_malloc(ac_enc_ws_bytes(max_tokens), INTERNAL), *b = heap_caps_malloc(sizeof(float) * max_tokens * AC_W + 4096, INTERNAL); free(a);
        void *c = a && b ? heap_caps_malloc(sizeof(ac_dec_state) + 4096, INTERNAL) : NULL; free(b); free(c); if (c) break;
    }
    UI(ui.stage = UI_READY); for (int i = 0; i < LINKS; i++) xTaskCreatePinnedToCore(rx_task, "rx", 3072, (void *)(intptr_t)i, 10, NULL, 0);
    hello();
}
