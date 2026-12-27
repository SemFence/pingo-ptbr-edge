#include <math.h>
#include <string.h>
#include "pingo.h"
#include "pt_text.h"
/* the vocoder asks for the features, one 10 ms frame at a time */
static void next_feats(void *user, float *out) {
    pingo_t *p = user;
    int i = p->u.s.i;
    while (!p->dur[i]) i++;
    float d = (float)p->dur[i], fr = (p->u.s.k + 0.5f) / d,
          ph[4] = {2 * fr - 1, sinf(3.14159265f * fr), cosf(3.14159265f * fr),
                   logf(1.f + d) / logf(1.f + AC_CFG_MAX_TOKEN_FRAMES)};
    ac_dec_frame(&p->u.s.dec, p->enc + i * AC_W, ph, p->u.s.t++, out);
    if (++p->u.s.k == p->dur[i]) {
        p->u.s.k = 0;
        i++;
    }
    p->u.s.i = i;
}
/* reads p->ids[0..L) and gets ready to speak it; returns the number of frames */
static int prepare(pingo_t *p, int L) {
    ac_enc_ws ws;
    ac_enc_ws_bind(&ws, p->u.ws, L);
    if (ac_encode(&ws, p->ids, p->voice, L, p->enc, p->ld, NULL)) return -1;
    int T = ac_durations(p->ld, p->ids, L, p->speed, p->dur);
    if (T <= 0) return 0;
    ac_dec_init(&p->u.s.dec);
    p->u.s.i = p->u.s.k = p->u.s.t = 0;
    hn_init(&p->u.s.voc, T, next_feats, p);
    return T;
}
#ifndef PINGO_IDS_ONLY
int pingo_start(pingo_t *p, const char *utf8, int voice, float speed) {
    p->active = 0;
    p->voice = voice;
    p->speed = speed;
    p->rest = p->txt;
    return pt_words(utf8, p->txt, sizeof p->txt) < 0 ? -1 : 0;
}
#endif
int pingo_next(pingo_t *p, int16_t *pcm, int max) {
    int n = 0;
    float y[HN_HOP];
    while (n + HN_HOP <= max) {
        if (!p->active) {
            int L = 0, T;
#ifndef PINGO_IDS_ONLY
            if (p->rest) L = pt_letters(&p->rest, p->ids, AC_MAXTOK);
#endif
            if (!L) break;
            if ((T = prepare(p, L)) < 0) return -1;
            if (!T) continue;
            p->active = 1;
        }
        int m = hn_next(&p->u.s.voc, y);
        if (!m) {
            p->active = 0;
            continue;
        }
        for (int j = 0; j < m; j++) {
            float z = y[j] * 32767.f;
            pcm[n + j] = (int16_t)lrintf(z > 32767.f ? 32767.f : z < -32768.f ? -32768.f : z);
        }
        n += m;
    }
    return n;
}
static int speak(pingo_t *p, pingo_audio audio, void *user) {
    int16_t b[HN_HOP];
    int n, t = 0;
    while ((n = pingo_next(p, b, HN_HOP)) > 0) {
        t += n;
        if (!audio(b, n, user)) return -2;
    }
    return n < 0 ? n : t;
}
#ifndef PINGO_IDS_ONLY
int pingo_say(pingo_t *p, const char *utf8, int voice, float speed, pingo_audio audio, void *user) {
    return pingo_start(p, utf8, voice, speed) ? -1 : speak(p, audio, user);
}
#endif
int pingo_say_ids(pingo_t *p, const uint8_t *ids, int n, int voice, float speed, pingo_audio audio, void *user) {
    if (n > AC_MAXTOK) return -1;
    memcpy(p->ids, ids, n);
    p->voice = voice;
    p->speed = speed;
    p->rest = 0;
    int T = prepare(p, n);
    if (T <= 0) return T;
    p->active = 1;
    return speak(p, audio, user);
}
int pingo_size(void) { return sizeof(pingo_t); }
