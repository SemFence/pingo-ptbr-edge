/* pingo in Brazilian Portuguese, for the ESP32: text in, 24 kHz speech out. No files, no malloc after the first call.
 *   static pingo_t p;                     // or from PSRAM
 *   pingo_say(&p, "São 14h30 e está 25% mais frio.", 0, 1.0f, my_audio_callback, NULL);
 */
#pragma once
#include <stdint.h>
#include "acoustic.h"
#include "hn.h"
#if AC_CFG_FEATURE_DIM != HN_FEATS
#error "ac_weights.h and hn_weights.h are not from the same version"
#endif
#define PINGO_HZ 24000
#define PINGO_FEMALE 0
#define PINGO_MALE 1
/* called with up to 240 samples (10 ms) at a time; return 0 to stop */
typedef int (*pingo_audio)(const int16_t *pcm, int n, void *user);
#ifndef PINGO_TXT
#define PINGO_TXT 1024
#endif
typedef struct {
    char txt[PINGO_TXT];
    uint8_t ids[AC_MAXTOK];
    int dur[AC_MAXTOK];
    float ld[AC_MAXTOK], enc[AC_MAXTOK * AC_W];
    union {
        float ws[AC_MAXTOK * 3 * AC_M];
        struct {
            ac_dec_state dec;
            hn_state voc;
            int i, k, t, fi, fn;
            volatile int taken;
            float f[AC_BLOCK][HN_FEATS];
        } s;
    } u; /* reading and speaking never overlap */
    const char *rest;
    int voice, active, frames;
    float speed;
} pingo_t;
/* the same, pulled: start, then ask for audio until it returns 0 (negative: error). max >= 240; the first call with 240
 * gives the first sound soonest */
int pingo_start(pingo_t *p, const char *utf8, int voice, float speed);
int pingo_next(pingo_t *p, int16_t *pcm, int max);
int pingo_size(void); /* sizeof(pingo_t), for bindings */
/* speaks letter ids directly (start and end marks included), for tests */
int pingo_say_ids(pingo_t *p, const uint8_t *ids, int n, int voice, float speed, pingo_audio audio, void *user);
/* returns the number of samples spoken, or a negative number on error (-1: text too long) */
int pingo_say(pingo_t *p, const char *utf8, int voice, float speed, pingo_audio audio, void *user);
