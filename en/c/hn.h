/* the hn vocoder for computers: speech features (48 floats per 10 ms) -> 24 kHz audio. A small network predicts envelopes and
 * fixed math makes the sound: pitch harmonics up to 8 kHz + shaped noise up to 12 kHz. Weights are opened to floats and the
 * FFTs use vectors; same results as ../esp32/c. */
#pragma once
#include "hn_weights.h"
#define HN_RATE 24000
#define HN_HOP 240
#define HN_PARTIALS 128
#define HN_FFT 512
#define HN_NOUT (HN_HARM + HN_NOISE + 5)
typedef void (*hn_feats)(void *user, float *feats);
typedef struct {
    int T, seg, step, env_n, in[HN_BLOCKS + 1];
    hn_feats get;
    void *user;
    float cyc;
    uint32_t rnd;
    float r0[3][(HN_FEATS + 7) & ~7], r[HN_BLOCKS][HN_KERNEL][(HN_C + 7) & ~7], f0[16], env[3][(HN_NOUT + 7) & ~7],
        ola[1024], tab[2][HN_FFT + 8];
} hn_state;
void hn_open(void);
void hn_init(hn_state *s, int T, hn_feats get, void *user);
int hn_next(hn_state *s, float *out);
