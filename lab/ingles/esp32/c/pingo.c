#include <math.h>
#include <string.h>
#include "pingo.h"
#include "en_texto.h"
/* the next block of 10 ms frames of features; returns how many */
static int decode(pingo_t *p, float (*out)[HN_FEATS]) {
    const float *row[AC_BLOCO]; float ph[AC_BLOCO][4]; int B = p->falta - p->u.s.t, i = p->u.s.i; if (B > AC_BLOCO) B = AC_BLOCO;
    for (int b = 0; b < B; b++) { while (!p->dur[i]) i++; const float d = (float)p->dur[i], fr = (p->u.s.k + 0.5f) / d;
        row[b] = p->enc + i * AC_W; ph[b][0] = 2 * fr - 1; ph[b][1] = sinf(3.14159265f * fr); ph[b][2] = cosf(3.14159265f * fr); ph[b][3] = logf(1.f + d) / logf(1.f + AC_CFG_MAX_TOKEN_FRAMES);
        if (++p->u.s.k == p->dur[i]) { p->u.s.k = 0; i++; } }
    ac_dec_block(&p->u.s.dec, B, row, ph, p->u.s.t, out); p->u.s.t += B; p->u.s.i = i; return B;
}
#ifdef PINGO_DOIS_NUCLEOS
/* ESP32 with two cores: a task on core 0 decodes the features while the caller makes the sound */
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
static QueueHandle_t fila; static TaskHandle_t leitor;
static void le(void *u) { (void)u; for (;;) { uint32_t v; xTaskNotifyWait(0, 0, &v, portMAX_DELAY); pingo_t *p = (pingo_t *)v; for (int n = p->falta; n > 0;) { const int B = decode(p, p->u.s.f); n -= B; for (int b = 0; b < B; b++) xQueueSend(fila, p->u.s.f[b], portMAX_DELAY); } } }
static void next_feats(void *user, float *out) { pingo_t *p = user; xQueueReceive(fila, out, portMAX_DELAY); p->u.s.pego++; }
static void liga(pingo_t *p, int T) { if (!fila) { fila = xQueueCreate(AC_BLOCO, sizeof(float) * HN_FEATS); xTaskCreatePinnedToCore(le, "pingo_le", 5120, NULL, 5, &leitor, 0); } (void)T; p->u.s.pego = 0; xTaskNotify(leitor, (uint32_t)p, eSetValueWithOverwrite); }
static void solta(pingo_t *p) { float f[HN_FEATS]; if (p->vivo) while (p->u.s.pego < p->falta) next_feats(p, f); p->vivo = 0; }      /* stopped half-way: let the reader finish */
#else
static void next_feats(void *user, float *out) { pingo_t *p = user; if (p->u.s.fi == p->u.s.fn) { p->u.s.fn = decode(p, p->u.s.f); p->u.s.fi = 0; } memcpy(out, p->u.s.f[p->u.s.fi++], sizeof p->u.s.f[0]); }
static void liga(pingo_t *p, int T) { (void)p; (void)T; }
static void solta(pingo_t *p) { p->vivo = 0; }
#endif
/* reads p->ids[0..L) and gets ready to speak it; returns the number of frames */
static int prepara(pingo_t *p, int L) {
    ac_enc_ws ws; ac_enc_ws_bind(&ws, p->u.ws, AC_MAXTOK); if (ac_encode(&ws, p->ids, p->voz, L, p->enc, p->ld)) return -1;
    int T = ac_durations(p->ld, p->ids, L, p->vel, p->dur); if (T <= 0) return 0;
    ac_dec_init(&p->u.s.dec); p->u.s.i = p->u.s.k = p->u.s.t = p->u.s.fi = p->u.s.fn = 0; p->falta = T; hn_init(&p->u.s.voc, T, next_feats, p); liga(p, T); return T;
}
#ifndef PINGO_SO_SONS
int pingo_comeca(pingo_t *p, const char *utf8, int voz, float vel) { solta(p); p->voz = voz; p->vel = vel; p->resto = p->txt; return en_palavras(utf8, p->txt, sizeof p->txt) < 0 ? -1 : 0; }
#endif
int pingo_proximo(pingo_t *p, int16_t *pcm, int max) {
    int n = 0; float y[HN_HOP];
    while (n + HN_HOP <= max) {
        if (!p->vivo) { int L = 0, T;
#ifndef PINGO_SO_SONS
            if (p->resto) L = en_sons(&p->resto, p->ids, AC_MAXTOK);
#endif
            if (!L) break; if ((T = prepara(p, L)) < 0) return -1; if (!T) continue; p->vivo = 1; }
        int m = hn_next(&p->u.s.voc, y); if (!m) { solta(p); continue; }
        for (int j = 0; j < m; j++) { float z = y[j] * 32767.f; z = z > 32767.f ? 32767.f : z < -32768.f ? -32768.f : z; pcm[n + j] = (int16_t)((int)(z + 32768.5f) - 32768); }
        n += m;
    }
    return n;
}
static int fala(pingo_t *p, pingo_audio audio, void *user) { int16_t b[HN_HOP]; int n, t = 0; while ((n = pingo_proximo(p, b, HN_HOP)) > 0) { t += n; if (!audio(b, n, user)) return -2; } return n < 0 ? n : t; }
#ifndef PINGO_SO_SONS
int pingo_falar(pingo_t *p, const char *utf8, int voz, float vel, pingo_audio audio, void *user) { return pingo_comeca(p, utf8, voz, vel) ? -1 : fala(p, audio, user); }
#endif
int pingo_sons(pingo_t *p, const uint8_t *ids, int n, int voz, float vel, pingo_audio audio, void *user) { if (n > AC_MAXTOK) return -1; memcpy(p->ids, ids, n); p->voz = voz; p->vel = vel; p->resto = 0; int T = prepara(p, n); if (T <= 0) return T; p->vivo = 1; return fala(p, audio, user); }
int pingo_tamanho(void) { return sizeof(pingo_t); }
