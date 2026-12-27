#include <math.h>
#include <string.h>
#include "pingo.h"
#include "pt_text.h"
/* the next block of 10 ms frames of features; returns how many */
static int decode(pingo_t *p, float (*out)[HN_FEATS]) {
    const float *row[AC_BLOCK];
    float ph[AC_BLOCK][4];
    int B = p->frames - p->u.s.t, i = p->u.s.i;
    if (B > AC_BLOCK) B = AC_BLOCK;
    for (int b = 0; b < B; b++) {
        while (!p->dur[i]) i++;
        const float d = (float)p->dur[i], fr = (p->u.s.k + 0.5f) / d;
        row[b] = p->enc + i * AC_W;
        ph[b][0] = 2 * fr - 1;
        ph[b][1] = sinf(3.14159265f * fr);
        ph[b][2] = cosf(3.14159265f * fr);
        ph[b][3] = logf(1.f + d) / logf(1.f + AC_CFG_MAX_TOKEN_FRAMES);
        if (++p->u.s.k == p->dur[i]) {
            p->u.s.k = 0;
            i++;
        }
    }
    ac_dec_block(&p->u.s.dec, B, row, ph, p->u.s.t, out);
    p->u.s.t += B;
    p->u.s.i = i;
    return B;
}
#ifdef PINGO_TWO_CORES
/* ESP32 with two cores: a task on core 0 decodes the features while the caller makes the sound */
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
static QueueHandle_t queue;
static TaskHandle_t reader;
static void reader_task(void *u) {
    (void)u;
    for (;;) {
        uint32_t v;
        xTaskNotifyWait(0, 0, &v, portMAX_DELAY);
        pingo_t *p = (pingo_t *)v;
        for (int n = p->frames; n > 0;) {
            const int B = decode(p, p->u.s.f);
            n -= B;
            for (int b = 0; b < B; b++) xQueueSend(queue, p->u.s.f[b], portMAX_DELAY);
        }
    }
}
static void next_feats(void *user, float *out) {
    pingo_t *p = user;
    xQueueReceive(queue, out, portMAX_DELAY);
    p->u.s.taken++;
}
static void start_reader(pingo_t *p, int T) {
    if (!queue) {
        queue = xQueueCreate(AC_BLOCK, sizeof(float) * HN_FEATS);
        xTaskCreatePinnedToCore(reader_task, "pingo_le", 5120, NULL, 5, &reader, 0);
    }
    (void)T;
    p->u.s.taken = 0;
    xTaskNotify(reader, (uint32_t)p, eSetValueWithOverwrite);
}
static void release(pingo_t *p) {
    float f[HN_FEATS];
    if (p->active)
        while (p->u.s.taken < p->frames) next_feats(p, f);
    p->active = 0;
} /* stopped half-way: let the reader finish */
#else
static void next_feats(void *user, float *out) {
    pingo_t *p = user;
    if (p->u.s.fi == p->u.s.fn) {
        p->u.s.fn = decode(p, p->u.s.f);
        p->u.s.fi = 0;
    }
    memcpy(out, p->u.s.f[p->u.s.fi++], sizeof p->u.s.f[0]);
}
static void start_reader(pingo_t *p, int T) {
    (void)p;
    (void)T;
}
static void release(pingo_t *p) { p->active = 0; }
#endif
/* reads p->ids[0..L) and gets ready to speak it; returns the number of frames */
static int prepare(pingo_t *p, int L) {
    ac_enc_ws ws;
    ac_enc_ws_bind(&ws, p->u.ws, AC_MAXTOK);
    if (ac_encode(&ws, p->ids, p->voice, L, p->enc, p->ld)) return -1;
    int T = ac_durations(p->ld, p->ids, L, p->speed, p->dur);
    if (T <= 0) return 0;
    ac_dec_init(&p->u.s.dec);
    p->u.s.i = p->u.s.k = p->u.s.t = p->u.s.fi = p->u.s.fn = 0;
    p->frames = T;
    hn_init(&p->u.s.voc, T, next_feats, p);
    start_reader(p, T);
    return T;
}
#ifndef PINGO_IDS_ONLY
int pingo_start(pingo_t *p, const char *utf8, int voice, float speed) {
    release(p);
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
            release(p);
            continue;
        }
        for (int j = 0; j < m; j++) {
            float z = y[j] * 32767.f;
            z = z > 32767.f ? 32767.f : z < -32768.f ? -32768.f : z;
            pcm[n + j] = (int16_t)((int)(z + 32768.5f) - 32768);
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
