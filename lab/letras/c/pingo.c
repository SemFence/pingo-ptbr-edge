#include <math.h>
#include <string.h>
#include "pingo.h"
#include "pingo_texto.h"
static int is_end(char c) { return c == '.' || c == '?' || c == '!'; }
static int is_word(char c) { return pingo_letra((uint8_t)c) >= 13 && c != '_'; }
/* speaks p->ids[0..L); features go through a 5-frame window, so audio comes out frame by frame */
static int piece(pingo_t *p, int L, int voz, float vel, pingo_audio audio, void *user) {
    ac_enc_ws ws; ac_enc_ws_bind(&ws, p->u.ws, L); if (ac_encode(&ws, p->ids, voz, L, p->enc, p->ld, NULL)) return -1;
    int T = ac_durations(p->ld, p->ids, L, vel, p->dur), t = 0, out = 0; if (T <= 0) return 0;
    ac_dec_init(&p->u.s.dec); xs_init(&p->u.s.voc); float y = 0.f, ex[XS_FRAME]; int16_t pcm[XS_FRAME];
    /* window = frames n-3 .. n+1 of output frame n (first frame repeated 3x before, last one once after) */
    int i = 0, k = 0; while (i < L && !p->dur[i]) i++;
    for (int n = -1; n < T; n++) {
        memmove(p->u.s.feats[0], p->u.s.feats[1], 4 * sizeof p->u.s.feats[0]);
        if (t < T) {
            float d = (float)p->dur[i], fr = (k + 0.5f) / d, ph[4] = { 2 * fr - 1, sinf(3.14159265f * fr), cosf(3.14159265f * fr), logf(1.f + d) / logf(1.f + AC_CFG_MAX_TOKEN_FRAMES) };
            ac_dec_frame(&p->u.s.dec, p->enc + i * AC_W, ph, t++, p->u.s.feats[4]); if (++k == p->dur[i]) { k = 0; do i++; while (i < L && !p->dur[i]); }
            if (t == 1) for (int j = 0; j < 4; j++) memcpy(p->u.s.feats[j], p->u.s.feats[4], sizeof p->u.s.feats[0]);
        } else memcpy(p->u.s.feats[4], p->u.s.feats[3], sizeof p->u.s.feats[0]);
        if (n < 0) continue;
        xs_frame(&p->u.s.voc, p->u.s.feats[0], ex);
        for (int j = 0; j < XS_FRAME; j++) { y = ex[j] + 0.85f * y; float z = y * 32767.f; pcm[j] = (int16_t)lrintf(z > 32767.f ? 32767.f : z < -32768.f ? -32768.f : z); }
        out += XS_FRAME; if (!audio(pcm, XS_FRAME, user)) return -2;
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
