/* What the TTGO T-Display (240x135, landscape) shows. Portable C: draws the scene into any horizontal strip, so the host can render it to an image too. */
#pragma once
#include <stdint.h>
#define UI_W 240
#define UI_H 135
enum { UI_BOOT, UI_READY, UI_RECV, UI_ENCODE, UI_GEN, UI_SEND, UI_DONE, UI_ERROR };
typedef struct {
    uint8_t stage, lang, host, rx, gen, tx;       /* host: the page is talking to us; rx/gen/tx: lights */
    uint16_t part, parts; int frames;          /* 10 ms each */
    float done, xrt;                              /* seconds of audio per second of work (0 = not measured yet) */
    int heap_kb, tx_kbs; char text[201], note[31];    /* Latin-1 */
} ui_state;
void ui_render(const ui_state *s, int y0, int h, uint16_t *buf);    /* buf: UI_W * h pixels, RGB565 big-endian (ST7789 byte order) */
