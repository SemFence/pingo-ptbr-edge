#include <math.h>
#include <string.h>
#include "pingo.h"
#include "en_texto.h"
/* the vocoder asks for the features, one 10 ms frame at a time */
static void next_feats(void *user, float *out) {
    pingo_t *p = user; int i = p->u.s.i; while (!p->dur[i]) i++;
    float d = (float)p->dur[i], fr = (p->u.s.k + 0.5f) / d, ph[4] = { 2 * fr - 1, sinf(3.14159265f * fr), cosf(3.14159265f * fr), logf(1.f + d) / logf(1.f + AC_CFG_MAX_TOKEN_FRAMES) };
    ac_dec_frame(&p->u.s.dec, p->enc + i * AC_W, ph, p->u.s.t++, out); if (++p->u.s.k == p->dur[i]) { p->u.s.k = 0; i++; } p->u.s.i = i;
}
/* reads p->ids[0..L) and gets ready to speak it; returns the number of frames */
static int prepara(pingo_t *p, int L) {
    ac_enc_ws ws; ac_enc_ws_bind(&ws, p->u.ws, L); if (ac_encode(&ws, p->ids, p->voz, L, p->enc, p->ld, NULL)) return -1;
    int T = ac_durations(p->ld, p->ids, L, p->vel, p->dur); if (T <= 0) return 0;
    ac_dec_init(&p->u.s.dec); p->u.s.i = p->u.s.k = p->u.s.t = 0; hn_init(&p->u.s.voc, T, next_feats, p); return T;
}
#ifndef PINGO_SO_SONS
int pingo_comeca(pingo_t *p, const char *utf8, int voz, float vel) { p->vivo = 0; p->voz = voz; p->vel = vel; p->resto = p->txt; return en_palavras(utf8, p->txt, sizeof p->txt) < 0 ? -1 : 0; }
#endif
int pingo_proximo(pingo_t *p, int16_t *pcm, int max) {
    int n = 0; float y[HN_HOP];
    while (n + HN_HOP <= max) {
        if (!p->vivo) { int L = 0, T;
#ifndef PINGO_SO_SONS
            if (p->resto) L = en_sons(&p->resto, p->ids, AC_MAXTOK);
#endif
            if (!L) break; if ((T = prepara(p, L)) < 0) return -1; if (!T) continue; p->vivo = 1; }
        int m = hn_next(&p->u.s.voc, y); if (!m) { p->vivo = 0; continue; }
        for (int j = 0; j < m; j++) { float z = y[j] * 32767.f; pcm[n + j] = (int16_t)lrintf(z > 32767.f ? 32767.f : z < -32768.f ? -32768.f : z); }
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
