/* the reader (letters -> speech features) with its weights opened to floats at start-up, for computers. Same functions, same
 * results. */
#pragma once
#include "ac_weights.h"
#ifndef AC_MAXTOK
#define AC_MAXTOK 256
#endif
#define AC_LETTER_LIMIT 26.f       /* most frames of 10 ms for one letter */
#define AC_FIRST_LETTER_LIMIT 17.f /* and for the first one of a sentence */
#define AC_W AC_CFG_WIDTH
#define AC_HD (AC_CFG_WIDTH / AC_CFG_HEADS)
#define AC_KVW (AC_CFG_KV_HEADS * AC_HD)
#define AC_WIN AC_CFG_WINDOW
#define AC_M (((AC_W > AC_CFG_DUR_WIDTH ? AC_W : AC_CFG_DUR_WIDTH) + 7) & ~7)
typedef struct {
    float (*x)[AC_M], (*t)[AC_M], (*r)[AC_M];
    int cap;
} ac_enc_ws;
static inline void ac_enc_ws_bind(ac_enc_ws *ws, void *mem, int L) {
    float (*p)[AC_M] = (float (*)[AC_M])mem;
    ws->x = p;
    ws->t = p + L;
    ws->r = p + 2L * L;
    ws->cap = L;
}
typedef struct {
    float k[AC_CFG_DECODER_LAYERS][AC_KVW][AC_WIN], v[AC_CFG_DECODER_LAYERS][AC_KVW][AC_WIN];
    double c[AC_HD / 2], s[AC_HD / 2];
} ac_dec_state;     /* one row per value, one column per frame of the window */
void ac_open(void); /* opens the weights; called by itself on first use */
int ac_encode(ac_enc_ws *ws, const uint8_t *tok, int voice, int L, float *enc, float *logdur, long *macs);
int ac_durations(const float *logdur, const uint8_t *tok, int L, float speed, int *dur);
void ac_dec_init(ac_dec_state *st);
void ac_dec_frame(ac_dec_state *st, const float *enc_row, const float *phase, int pos, float *out);
