/* pingo acoustic model in plain C: per-row quantized weights (flash/const, 4 or 8 bits), float activations. No malloc.
 * Letters (ids of pingo_letra, voice) -> durations -> 24-float features per 10 ms frame, one frame at a time
 * (streaming). */
#pragma once
#include "ac_weights.h"

#ifndef AC_MAXTOK
#define AC_MAXTOK 96 /* letters read at a time; RAM grows with it (about 0.95 KiB each at width 48) */
#endif
#define AC_LETTER_LIMIT 26.f       /* most frames of 10 ms for one letter */
#define AC_FIRST_LETTER_LIMIT 17.f /* and for the first one of a sentence */
#define AC_W AC_CFG_WIDTH
#define AC_HD (AC_CFG_WIDTH / AC_CFG_HEADS)
#define AC_KVW (AC_CFG_KV_HEADS * AC_HD)
#define AC_WIN AC_CFG_WINDOW

#define AC_M (AC_W > AC_CFG_DUR_WIDTH ? AC_W : AC_CFG_DUR_WIDTH)
typedef struct {
    float (*x)[AC_M], (*t)[AC_M], (*r)[AC_M];
    int cap;
} ac_enc_ws; /* encoder workspace: one block of ac_enc_ws_bytes(L) bytes */
static inline unsigned long ac_enc_ws_bytes(int L) { return sizeof(float) * (unsigned long)L * 3 * AC_M; }
static inline void ac_enc_ws_bind(ac_enc_ws *ws, void *mem, int L) {
    float (*p)[AC_M] = (float (*)[AC_M])mem;
    ws->x = p;
    ws->t = p + L;
    ws->r = p + 2L * L;
    ws->cap = L;
}

#ifndef AC_BLOCK
#define AC_BLOCK 10 /* frames made at a time: the vocoder needs 10 before the first sound anyway */
#endif
typedef struct { /* streaming decoder: sliding attention window, in 16-bit integers with one scale per frame */
    int16_t k[AC_CFG_DECODER_LAYERS][AC_CFG_KV_HEADS][AC_WIN][AC_HD] __attribute__((aligned(4))),
        v[AC_CFG_DECODER_LAYERS][AC_KVW][AC_WIN], q[AC_BLOCK * (AC_CFG_FF > AC_W ? AC_CFG_FF : AC_W) + 2];
    float ks[AC_CFG_DECODER_LAYERS][AC_WIN], vs[AC_CFG_DECODER_LAYERS][AC_WIN], rot[AC_HD / 2][2], step[AC_BLOCK],
        x[AC_BLOCK][AC_W], a[AC_BLOCK * AC_CFG_FF], b[AC_BLOCK * AC_CFG_FF];
} ac_dec_state;

/* enc: output (L x AC_W), after text_norm; logdur: log1p(duration) per token. Returns 0 on success. */
int ac_encode(ac_enc_ws *ws, const uint8_t *tok, int voice, int L, float *enc, float *logdur);
/* durations in frames; silent letters get 0. Returns the total number of frames. */
int ac_durations(const float *logdur, const uint8_t *tok, int L, float speed, int *dur);
void ac_dec_init(ac_dec_state *st);
/* the next B frames (up to AC_BLOCK). rows[b] = enc[token of frame b], phase[b] = 4 floats, pos = index of the first
 * one in the sentence. out = 24 de-normalized features each. */
void ac_dec_block(ac_dec_state *st, int B, const float *const *rows, const float (*phase)[4], int pos,
                  float (*out)[AC_CFG_FEATURE_DIM]);
