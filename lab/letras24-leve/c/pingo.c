#include <math.h>
#include <string.h>
#include "pingo.h"
#include "pingo_texto.h"
static int is_end(char c) { return c == '.' || c == '?' || c == '!'; }
static int is_word(char c) { return pingo_letra((uint8_t)c) >= 13 && c != '_'; }
/* the vocoder asks for the features, one 10 ms frame at a time */
static void next_feats(void *user, float *out) {
    pingo_t *p = user; int i = p->u.s.i; while (!p->dur[i]) i++;
    float d = (float)p->dur[i], fr = (p->u.s.k + 0.5f) / d, ph[4] = { 2 * fr - 1, sinf(3.14159265f * fr), cosf(3.14159265f * fr), logf(1.f + d) / logf(1.f + AC_CFG_MAX_TOKEN_FRAMES) };
    ac_dec_frame(&p->u.s.dec, p->enc + i * AC_W, ph, p->u.s.t++, out); if (++p->u.s.k == p->dur[i]) { p->u.s.k = 0; i++; } p->u.s.i = i;
}
/* speaks p->ids[0..L) */
static int piece(pingo_t *p, int L, int voz, float vel, pingo_audio audio, void *user) {
    ac_enc_ws ws; ac_enc_ws_bind(&ws, p->u.ws, L); if (ac_encode(&ws, p->ids, voz, L, p->enc, p->ld, NULL)) return -1;
    int T = ac_durations(p->ld, p->ids, L, vel, p->dur), out = 0, n; if (T <= 0) return 0;
    ac_dec_init(&p->u.s.dec); p->u.s.i = p->u.s.k = p->u.s.t = 0; hn_init(&p->u.s.voc, T, next_feats, p); float y[HN_HOP]; int16_t pcm[HN_HOP];
    while ((n = hn_next(&p->u.s.voc, y))) {
        for (int j = 0; j < n; j++) { float z = y[j] * 32767.f; pcm[j] = (int16_t)lrintf(z > 32767.f ? 32767.f : z < -32768.f ? -32768.f : z); }
        out += n; if (!audio(pcm, n, user)) return -2;
    }
    return out;
}
int pingo_falar(pingo_t *p, const char *utf8, int voz, float vel, pingo_audio audio, void *user) {
    int n = pingo_texto(utf8, p->txt, sizeof p->txt), total = 0; if (n < 0) return -1; const char *s = p->txt;
    while (*s) {                                            /* one sentence at a time; a long one breaks at the last comma or space that fits */
        int L = 1, words = 0, cut = 0, i = 0; p->ids[0] = 1; while (s[i] == ' ') i++;
        for (; s[i] && !is_end(s[i]); i++) {
            if (L >= AC_MAXTOK - 3) { if (cut) { L -= i - cut; i = cut; } break; }
            if (s[i] == ' ' || s[i] == ',' || s[i] == ';' || s[i] == ':') cut = i;
            words |= is_word(s[i]); p->ids[L++] = (uint8_t)pingo_letra((uint8_t)s[i]);
        }
        int end = s[i] && is_end(s[i]) ? (uint8_t)s[i] : s[i] ? ',' : '.'; while (L > 1 && (p->ids[L - 1] < 13 && p->ids[L - 1] != 4) && end != ',') { if (p->ids[L - 1] == pingo_letra('"')) break; L--; }
        p->ids[L++] = (uint8_t)pingo_letra((uint8_t)end); p->ids[L++] = 2; if (s[i]) i++; s += i;
        if (words) { int r = piece(p, L, voz, vel, audio, user); if (r < 0) return r; total += r; }
    }
    return total;
}
