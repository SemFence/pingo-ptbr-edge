/* hn vocoder, 24 kHz: speech features (HN_FEATS floats per 10 ms) -> audio. A small network predicts envelopes; fixed math
 * makes the sound (pitch harmonics up to 8 kHz + shaped noise up to 12 kHz). Streaming, no malloc. It asks for features
 * 9 frames ahead at most. */
#pragma once
#include "hn_weights.h"
#define HN_RATE 24000
#define HN_HOP 240
#define HN_PARTIALS 128
#define HN_FFT 512
#define HN_NOUT (HN_HARM + HN_NOISE + 5)
typedef void (*hn_feats)(void *user,
                         float *feats); /* gives the next frame of HN_FEATS values; called T times in order */
typedef struct {
    int T, seg, step, env_n, in[HN_BLOCKS + 1];
    hn_feats get;
    void *user;
    float cyc;
    uint32_t rnd;
    float r0[3][HN_FEATS], r[HN_BLOCKS][HN_KERNEL][HN_C], f0[16], env[3][HN_NOUT], ola[512], fft[HN_FFT + 2],
        tab[2][HN_FFT + 3]; /* tab: one period of the voice at the two neighbouring frame centres */
} hn_state;
void hn_init(hn_state *s, int T, hn_feats get, void *user);
/* next stretch of audio, up to HN_HOP samples in -1..1; returns how many, 0 at the end */
int hn_next(hn_state *s, float *out);
