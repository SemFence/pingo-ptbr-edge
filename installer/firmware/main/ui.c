#include <stdio.h>
#include <string.h>
#include "ui.h"
#include "font.h"
#define RGB(r, g, b) (uint16_t)(((r) >> 3) << 11 | ((g) >> 2) << 5 | (b) >> 3)
#define BG RGB(10, 21, 32)
#define PANEL RGB(20, 38, 58)
#define LINE RGB(44, 66, 92)
#define INK RGB(232, 236, 240)
#define MUTED RGB(154, 167, 182)
#define TEAL RGB(94, 214, 196)
#define AMBER RGB(255, 190, 84)
#define RED RGB(255, 110, 100)
#define SKY RGB(120, 180, 255)
typedef struct { uint16_t *p; int y0, h; } strip;

static void rect(strip *s, int x, int y, int w, int h, uint16_t c) {
    for (int j = y < s->y0 ? s->y0 : y; j < y + h && j < s->y0 + s->h; j++) for (int i = x < 0 ? 0 : x; i < x + w && i < UI_W; i++) s->p[(j - s->y0) * UI_W + i] = c;
}
static uint16_t mix(uint16_t b, uint16_t f, int a) {     /* a: 0..15 */
    int r = ((b >> 11) * (15 - a) + (f >> 11) * a) / 15, g = ((b >> 5 & 63) * (15 - a) + (f >> 5 & 63) * a) / 15, l = ((b & 31) * (15 - a) + (f & 31) * a) / 15;
    return (uint16_t)(r << 11 | g << 5 | l);
}
static int text(strip *s, int x, int y, const char *t, int n, int big, uint16_t c) {   /* n < 0: up to the end */
    const int w = big ? FONT_L_W : FONT_S_W, h = big ? FONT_L_H : FONT_S_H;
    for (; *t && n; t++, n--, x += w) {
        int k = (uint8_t)*t; k = k >= 160 ? k - 160 + 95 : k >= 32 && k < 127 ? k - 32 : '?' - 32;
        const uint8_t *g = big ? FONT_L[k] : FONT_S[k];
        for (int j = 0; j < h; j++) {
            int yy = y + j - s->y0; if (yy < 0 || yy >= s->h) continue;
            for (int i = 0; i < w; i++) {
                int o = j * w + i, a = o & 1 ? g[o >> 1] >> 4 : g[o >> 1] & 15; if (!a || x + i < 0 || x + i >= UI_W) continue;
                uint16_t *d = &s->p[yy * UI_W + x + i]; *d = mix(*d, c, a);
            }
        }
    }
    return x;
}
static void light(strip *s, int x, const char *t, int on, uint16_t c) {
    rect(s, x, 97, 74, 18, on ? c : PANEL); text(s, x + (74 - 8 * (int)strlen(t)) / 2, 98, t, -1, 0, on ? BG : MUTED);
}
static void comma(char *t) { for (; *t; t++) if (*t == '.') *t = ','; }

void ui_render(const ui_state *u, int y0, int h, uint16_t *buf) {
    static const char *NAMES[2][8] = { { "Iniciando", "Pronto", "Recebendo texto", "Lendo o texto", "Gerando a voz", "Enviando ao host", ("Conclu\xED" "do"), "Erro" }, { "Starting", "Ready", "Receiving text", "Reading the text", "Making the voice", "Sending to host", "Done", "Error" } };
    const int en = u->lang; const char *const *NAME = NAMES[en];
    static const uint16_t COLOR[] = { MUTED, TEAL, SKY, SKY, AMBER, SKY, TEAL, RED };
    strip st = { buf, y0, h }, *s = &st; char t[40];
    rect(s, 0, 0, UI_W, UI_H, BG); rect(s, 0, 0, UI_W, 19, PANEL);
    text(s, 6, 1, en ? "pingo edge  EN" : "pingo edge  PT", -1, 0, INK);
    const char *l = u->host ? "USB ok" : en ? "no host" : "sem host"; int lx = UI_W - 6 - 8 * (int)strlen(l);
    text(s, lx, 1, l, -1, 0, u->host ? TEAL : MUTED); rect(s, lx - 11, 6, 7, 7, u->host ? TEAL : LINE);
    text(s, 6, 21, NAME[u->stage], -1, 1, COLOR[u->stage]);
    if (u->parts > 1 && u->stage > UI_READY) { snprintf(t, sizeof t, "%u/%u", u->part + 1, u->parts); text(s, UI_W - 6 - 8 * (int)strlen(t), 26, t, -1, 0, MUTED); }
    /* the text being spoken: two lines of 28 characters, broken at spaces */
    const char *p = u->stage == UI_ERROR ? u->note : u->text;
    for (int line = 0; line < 2 && *p; line++) {
        int n = (int)strlen(p), k = n;
        if (n > 28) { k = 28; if (line == 0) { while (k > 12 && p[k] != ' ') k--; if (p[k] != ' ') k = 28; } else k = 27; }
        int x = text(s, 6, 47 + 17 * line, p, k, 0, INK); if (line == 1 && n > 28) text(s, x, 47 + 17 * line, "\xBB", 1, 0, MUTED);
        p += k; while (*p == ' ') p++;
    }
    int w = (int)((UI_W - 12) * u->done);
    rect(s, 6, 85, UI_W - 12, 6, PANEL); rect(s, 6, 85, w, 6, u->stage == UI_DONE ? TEAL : AMBER);
    light(s, 6, en ? "RECEIVE" : "RECEBE", u->rx, SKY); light(s, 83, en ? "SPEAK" : "GERA", u->gen, AMBER); light(s, 160, en ? "SEND" : "ENVIA", u->tx, TEAL);
    if (u->frames > 0) snprintf(t, sizeof t, "%.1f s", u->frames / 100.0); else snprintf(t, sizeof t, "24 kHz"); if (!en) comma(t);
    text(s, 6, 118, t, -1, 0, MUTED);
    if (u->xrt > 0) { snprintf(t, sizeof t, "%.2fx", (double)u->xrt); if (!en) comma(t); text(s, 98, 118, t, -1, 0, u->xrt >= 1 ? TEAL : AMBER); }
    if (u->tx) snprintf(t, sizeof t, "%d KB/s", u->tx_kbs); else snprintf(t, sizeof t, "RAM %dK", u->heap_kb);
    text(s, UI_W - 6 - 8 * (int)strlen(t), 118, t, -1, 0, MUTED);
    for (int i = 0; i < UI_W * h; i++) buf[i] = (uint16_t)(buf[i] << 8 | buf[i] >> 8);
}
