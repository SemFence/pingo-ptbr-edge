/* The vocoder of vocoder_fast.c in integers, for chips without floating point in hardware. Same weights and same int8 activations; what was float between them is Q12 or Q15 here,
 * and tanh, sigmoid and exp come from tables. Only the gain and the pitch period (once per 2.5 and 10 ms) stay float. */
#include "fx.h"
#ifdef KERNEL_NOFPU
#include <string.h>
#include "fargan_xs.h"
int16_t fx_tanh_t[258], fx_exp_t[354];
void fx_init(void) {
    for (int i = 0; i < 258; i++) fx_tanh_t[i] = (int16_t)(tanhf(i / 32.f) * 32767.f + 0.5f);
    for (int i = 0; i < 354; i++) fx_exp_t[i] = (int16_t)(expf(-i / 32.f) * 32767.f + 0.5f);
}
typedef struct { int32_t exc[256]; int32_t h1[XS_H1], h2[XS_H2], h3[XS_H3]; int8_t dense1[3][XS_D1], fwc[XS_FIN]; int primed; } __attribute__((may_alias)) fx_state;     /* exc in Q22, h in Q15; lives inside xs_state */
_Static_assert(sizeof(fx_state) <= sizeof(xs_state), "state");

static inline int8_t q8(int32_t x) { return (int8_t)((x * 127 + 16384) >> 15); }                        /* Q15 in [-1, 1] */
static inline int8_t clip8(int32_t x) { return (int8_t)(x > 127 ? 127 : x < -127 ? -127 : x); }
/* y[i] = scale[i] / 127 * sum_j w[i][j] * xq[j], in Q12 */
static void mv8(const int8_t *w, const float *s, int rows, int cols, const int8_t *xq, int32_t *y) {
    static int16_t x16[KERNEL_MAXCOLS + 4]; int32_t sum = 0;
    for (int j = 0; j < cols; j++) { x16[j] = xq[j]; sum += xq[j]; }
    sum *= 128;
    for (int i = 0; i < rows; i++, w += cols) {
        const uint32_t u = fx_bits(s[i]); const int32_t m = fx_mulh((int32_t)(((u & 0x7FFFFF) | 0x800000) << 7), 33818640) << 6;     /* mantissa * 128 / 127 */
        int sh = 139 - 12 - (int)(u >> 23); if (sh > 31) sh = 31;
        y[i] = (fx_mulh((dot8(w, x16, cols >> 2) - sum) << 8, m) + (1 << sh >> 1)) >> sh;
    }
}
#define MV8(name, xq, y) mv8(xs_##name##_w, xs_##name##_s, XS_##name##_ROWS, XS_##name##_COLS, xq, y)
void xs_init(xs_state *st) { memset(st, 0, sizeof *st); if (!fx_exp_t[0]) fx_init(); }

static int period_of(float f18) {
    float p = f18 < -10.f ? -10.f : (f18 > 10.f ? 10.f : f18); int v = iround(256.f / exp2f(p + 1.5f)); return v < 32 ? 32 : (v > 255 ? 255 : v);
}
static void dense1_frame(const float *f, int per, int8_t *out) {                                          /* raw input: 14 bits, scaled to its largest value */
    float in[XS_NF + XS_PE]; int16_t x[XS_NF + XS_PE + 4]; const int8_t *e = xs_pembed_w + (per - 32) * XS_pembed_COLS; const int n = XS_NF + XS_PE; int32_t sum = 0;
    memcpy(in, f, XS_NF * sizeof(float)); for (int i = 0; i < XS_PE; i++) in[XS_NF + i] = (float)e[i] * xs_pembed_s[per - 32];
    const int q = 12 - fx_exponent(in, n); for (int i = 0; i < n; i++) { x[i] = (int16_t)fx_of(in[i], q); sum += x[i]; }
    for (int i = 0; i < XS_D1; i++) out[i] = q8(fx_tanh(fx_scale((dot8(xs_fdense1_w + i * n, x, n >> 2) - sum * 128) >> 2, xs_fdense1_s[i], 14 - q)));
}
/* x (Q15) -> x * sigmoid(W x) */
static void glu8(const int8_t *w, const float *s, int n, int32_t *x, int8_t *xq) {
    int32_t g[64]; mv8(w, s, n, n, xq, g); for (int i = 0; i < n; i++) { x[i] = x[i] * fx_sigm(g[i]) >> 15; xq[i] = q8(x[i]); }
}
static void gru8(const int8_t *wi, const float *si, const int8_t *wh, const float *sh, int nin, int nh, const int8_t *xq, int32_t *h) {
    static int32_t gi[3 * XS_H1], gh[3 * XS_H1]; int8_t hq[XS_H1];
    for (int i = 0; i < nh; i++) hq[i] = q8(h[i]);
    mv8(wi, si, 3 * nh, nin, xq, gi); mv8(wh, sh, 3 * nh, nh, hq, gh);
    for (int i = 0; i < nh; i++) {
        const int32_t r = fx_sigm(gi[i] + gh[i]), z = fx_sigm(gi[nh + i] + gh[nh + i]), c = fx_tanh(gi[2 * nh + i] + ((r >> 2) * gh[2 * nh + i] >> 13));
        h[i] = ((32768 - z) * c + z * h[i] + 16384) >> 15;
    }
}
#define GRU(k, nin, in, h) gru8(xs_gru##k##_ih_w, xs_gru##k##_ih_s, xs_gru##k##_hh_w, xs_gru##k##_hh_s, nin, XS_H##k, in, h)

void xs_frame(xs_state *xst, const float *feats, float *out) {
    fx_state *st = (fx_state *)xst;
    if (!st->primed) { for (int j = 0; j < 2; j++) dense1_frame(feats + (2 + j) * XS_NF, period_of(feats[(2 + j) * XS_NF + 18]), st->dense1[j + 1]); st->primed = 1; }
    memmove(st->dense1[0], st->dense1[1], 2 * XS_D1); dense1_frame(feats + 4 * XS_NF, period_of(feats[4 * XS_NF + 18]), st->dense1[2]);
    int32_t t[4 * XS_C]; int8_t c2q[XS_D2], condq[4 * XS_C]; const int period = period_of(feats[3 * XS_NF + 18]);
    MV8(fconv1, (const int8_t *)st->dense1, t); for (int i = 0; i < XS_D2; i++) c2q[i] = q8(fx_tanh(t[i]));
    MV8(fdense2, c2q, t); for (int i = 0; i < 4 * XS_C; i++) condq[i] = q8(fx_tanh(t[i]));

    for (int k = 0; k < XS_NSUB; k++) {
        const int8_t *csq = condq + k * XS_C; int32_t g; MV8(cond_gain, csq, &g);
        const float gain = expf(fx_to(g, 12) + xs_cond_gain_b[0]), ig = 127.f / (1e-5f + gain); int8_t predq[XS_SUB + 4], prevq[XS_SUB];
        for (int r = 0; r < XS_SUB + 4; r++) {
            int idx = 256 - period + r - 2; if (idx >= 256) idx -= period; if (idx < 0) idx = 0;
            predq[r] = clip8(fx_scale(st->exc[idx], ig, -22));
        }
        for (int r = 0; r < XS_SUB; r++) prevq[r] = clip8(fx_scale(st->exc[256 - XS_SUB + r], ig, -22));
        const int8_t *fpq = predq + 2; int8_t x[2 * XS_FIN], *now = x + XS_FIN, fwq[XS_F], pfq[4][XS_SUB]; int32_t fw[XS_F], pg[4];
        memcpy(x, st->fwc, XS_FIN); memcpy(now, csq, XS_C); memcpy(now + XS_C, predq, XS_SUB + 4); memcpy(now + XS_C + XS_SUB + 4, prevq, XS_SUB); memcpy(st->fwc, now, XS_FIN);
        MV8(fwc0, x, fw); for (int i = 0; i < XS_F; i++) { fw[i] = fx_tanh(fw[i]); fwq[i] = q8(fw[i]); }
        glu8(xs_fwc0_glu_w, xs_fwc0_glu_s, XS_F, fw, fwq); MV8(gain_out, fwq, pg);
        for (int j = 0; j < 4; j++) { const int32_t p = fx_sigm(pg[j] + fx_of(xs_gain_out_b[j], 12)); for (int i = 0; i < XS_SUB; i++) pfq[j][i] = (int8_t)((p * fpq[i] + 16384) >> 15); }
        /* three GRUs with GLU */
        int8_t in[XS_H1 + 2 * XS_SUB], o1q[XS_H1], o2q[XS_H2], o3q[XS_H3]; int32_t o[XS_H1];
        memcpy(in, fwq, XS_F); memcpy(in + XS_F, pfq[0], XS_SUB); memcpy(in + XS_F + XS_SUB, prevq, XS_SUB); GRU(1, XS_F + 2 * XS_SUB, in, st->h1);
        for (int i = 0; i < XS_H1; i++) { o[i] = st->h1[i]; o1q[i] = q8(o[i]); }
        glu8(xs_gru1_glu_w, xs_gru1_glu_s, XS_H1, o, o1q);
        memcpy(in, o1q, XS_H1); memcpy(in + XS_H1, pfq[1], XS_SUB); memcpy(in + XS_H1 + XS_SUB, prevq, XS_SUB); GRU(2, XS_H1 + 2 * XS_SUB, in, st->h2);
        for (int i = 0; i < XS_H2; i++) { o[i] = st->h2[i]; o2q[i] = q8(o[i]); }
        glu8(xs_gru2_glu_w, xs_gru2_glu_s, XS_H2, o, o2q);
        memcpy(in, o2q, XS_H2); memcpy(in + XS_H2, pfq[2], XS_SUB); memcpy(in + XS_H2 + XS_SUB, prevq, XS_SUB); GRU(3, XS_H2 + 2 * XS_SUB, in, st->h3);
        for (int i = 0; i < XS_H3; i++) { o[i] = st->h3[i]; o3q[i] = q8(o[i]); }
        glu8(xs_gru3_glu_w, xs_gru3_glu_s, XS_H3, o, o3q);
        /* skip */
        int8_t skq[XS_H1 + XS_H2 + XS_H3 + XS_F + 2 * XS_SUB], soq[XS_S], *p = skq; int32_t so[XS_S], sig[XS_SUB];
        memcpy(p, o1q, XS_H1); p += XS_H1; memcpy(p, o2q, XS_H2); p += XS_H2; memcpy(p, o3q, XS_H3); p += XS_H3; memcpy(p, fwq, XS_F); p += XS_F; memcpy(p, pfq[3], XS_SUB); p += XS_SUB; memcpy(p, prevq, XS_SUB);
        MV8(skip_dense, skq, so); for (int i = 0; i < XS_S; i++) { so[i] = fx_tanh(so[i]); soq[i] = q8(so[i]); }
        glu8(xs_skip_glu_w, xs_skip_glu_s, XS_S, so, soq); MV8(sig_out, soq, sig);
        memmove(st->exc, st->exc + XS_SUB, (256 - XS_SUB) * sizeof *st->exc);
        for (int i = 0; i < XS_SUB; i++) {
            int32_t v = fx_scale(fx_tanh(sig[i]) << 6, gain, 1); const int32_t top = (1 << 23) - 1; v = v > top ? top : v < -top ? -top : v;
            st->exc[256 - XS_SUB + i] = v; out[k * XS_SUB + i] = fx_to(v, 22);
        }
    }
}
#endif
