#include <math.h>
#include <string.h>
#include "acoustic.h"
#include "pt_text.h"
#include "mac16.h"

#if AC_WBITS == 4 /* 4-bit weights: two per byte; aw(p, idx) returns the weight at flat index idx */
typedef uint8_t ac_wt;
static inline float aw(const ac_wt *p, long idx) {
    uint8_t b = p[idx >> 1];
    return (float)((idx & 1) ? (int8_t)b >> 4 : (int8_t)(b << 4) >> 4);
}
#else
typedef int8_t ac_wt;
static inline float aw(const ac_wt *p, long idx) { return (float)p[idx]; }
#endif
typedef struct {
    const ac_wt *w;
    const f16_t *s;
    int rows, cols;
} lin_t;
#define L(n) {ac_##n##_w, ac_##n##_s, AC_##n##_ROWS, AC_##n##_COLS}
typedef struct {
    const f16_t *n1, *n2;
    lin_t q, k, v, o, gate, up, down;
} attn_t;
typedef struct {
    const f16_t *n;
    lin_t dw, up, down;
} sep_t;
#define ATTN(p)                                                                                                        \
    {ac_##p##_norm1_weight,     ac_##p##_norm2_weight,     L(p##_attention_q_weight),                                  \
     L(p##_attention_k_weight), L(p##_attention_v_weight), L(p##_attention_o_weight),                                  \
     L(p##_ffn_gate_weight),    L(p##_ffn_up_weight),      L(p##_ffn_down_weight)}
#define SEP(p) {ac_##p##_n_weight, L(p##_dw_weight), L(p##_up_weight), L(p##_down_weight)}
static const sep_t ENC[AC_CFG_TEXT_LAYERS] = {AC_ENC_LAYERS(SEP)};
static const attn_t DEC[AC_CFG_DECODER_LAYERS] = {ATTN(decoder_0), ATTN(decoder_1)};
static const lin_t DUR_IN = L(durations_in_proj_weight), DUR_OUT = L(durations_out_weight),
                   DUR_PW[2] = {L(durations_pw_0_weight), L(durations_pw_1_weight)},
                   DUR_DW[2] = {L(durations_dw_0_weight), L(durations_dw_1_weight)}, HEAD = L(head_weight),
                   PHASE = L(phase_weight);
static const f16_t *DUR_PW_B[2] = {ac_durations_pw_0_bias, ac_durations_pw_1_bias},
                   *DUR_DW_B[2] = {ac_durations_dw_0_bias, ac_durations_dw_1_bias},
                   *DUR_NORM[2] = {ac_durations_norms_0_weight, ac_durations_norms_1_weight};

/* ---- fast pieces: integer rows (mac16.h), a table for the sigmoid, a polynomial for e^x ---- */
#define MAXC (AC_CFG_FF > AC_M ? AC_CFG_FF : AC_M)
#if (AC_CFG_WIDTH | AC_CFG_FF | AC_CFG_DUR_WIDTH | (AC_CFG_WIDTH / AC_CFG_HEADS) | AC_CFG_WINDOW) & 3
#error "the integer rows need sizes that are multiples of 4"
#endif
#define SIG_N 384 /* sigmoid from -12 to 12, 1/16 apart, straight lines between: error below 5e-5 */
static float SIG[SIG_N + 2], ROT[AC_HD / 2][2];
static int ready;
#if AC_WBITS == 4
typedef uint32_t __attribute__((may_alias)) par;
static par DUO[256]; /* both weights of a byte as two 16-bit numbers */
#endif
static void tables(void) {
    for (int i = 0; i < SIG_N + 2; i++) SIG[i] = 1.f / (1.f + expf(12.f - i / 16.f));
    for (int i = 0; i < AC_HD / 2; i++) {
        const float a = powf(10000.f, -(float)i / (AC_HD / 2));
        ROT[i][0] = cosf(a);
        ROT[i][1] = sinf(a);
    }
#if AC_WBITS == 4
    for (int b = 0; b < 256; b++) {
        const uint8_t c = (uint8_t)b;
        const int16_t v[2] = {(int16_t)aw(&c, 0), (int16_t)aw(&c, 1)};
        memcpy(&DUO[b], v, 4);
    }
#endif
    ready = 1;
}
static inline float silu(float x) {
    float p = (x + 12.f) * 16.f;
    if (p <= 0.f) return 0.f;
    if (p >= SIG_N) return x;
    const int i = (int)p;
    return x * (SIG[i] + (p - i) * (SIG[i + 1] - SIG[i]));
}
/* e^x, relative error below 1e-4; x <= 0 here */
static inline float fexp(float x) {
    float t = x * 1.44269504f + 127.f;
    if (t < 1.f) return 0.f;
    const int i = (int)t;
    const float f = t - i;
    union {
        int32_t i;
        float f;
    } u;
    u.i = i << 23;
    return u.f *
           (1.f + f * (0.69315168f + f * (0.24015361f + f * (0.05582631f + f * (0.00898934f + f * 0.00187757f)))));
}
#define TOP (AC_WBITS == 4 ? 32000.f : 8000.f / (MAXC > 128 ? 2 : 1)) /* a row of products always fits 32 bits */
/* one matrix times B vectors: each row of weights is unpacked once for all of them. x: B rows of l->cols integers,
 * step: size of each row's unit */
static void mvb(const lin_t *l, const int16_t *x, const float *step, int B, float *y, int stride) {
    const int n = l->cols;
    int16_t w[MAXC + 2] __attribute__((aligned(4)));
    const ac_wt *p = l->w;
    for (int i = 0; i < l->rows; i++) {
#if AC_WBITS == 4
        par *o = (par *)(void *)w;
        for (int j = 0; j < n; j += 4) {
            const uint32_t a = DUO[p[0]], b = DUO[p[1]];
            o[0] = a;
            o[1] = b;
            p += 2;
            o += 2;
        }
#else
        for (int j = 0; j < n; j++) w[j] = p[j];
        p += n;
#endif
        const float s = f16(l->s[i]);
        for (int b = 0; b < B; b++) y[b * stride + i] = (float)dot16(w, x + b * n, n) * (s * step[b]);
    }
}
static void rmsnorm(const float *x, const f16_t *w, float *y, int n) {
    float ss = 0.f;
    for (int i = 0; i < n; i++) ss += x[i] * x[i];
    float r = 1.f / sqrtf(ss / n + 1e-6f);
    for (int i = 0; i < n; i++) y[i] = x[i] * r * f16(w[i]);
}
#define EB 16 /* letters per round in the reader */
int ac_encode(ac_enc_ws *ws, const uint8_t *tok, int voice, int Ln, float *enc, float *logdur) {
    if (Ln > ws->cap || Ln > AC_MAXTOK) return 1;
    if (!ready) tables();
    int16_t q[EB * MAXC + 2] __attribute__((aligned(4)));
    float st[EB];
    for (int t = 0; t < Ln; t++)
        for (int i = 0; i < AC_W; i++)
            ws->x[t][i] = aw(ac_tokens_weight_w, (long)tok[t] * AC_W + i) * f16(ac_tokens_weight_s[tok[t]]) +
                          f16(ac_voices[voice * AC_W + i]);
    for (int l = 0; l < AC_CFG_TEXT_LAYERS; l++) { /* x += down(silu(up(depthwise(norm(x))))) */
        const sep_t *b = &ENC[l];
        const int K = b->dw.cols;
        float *u = ws->r[0], dw[AC_W]; /* u: EB x MAXC, borrowed from the workspace */
        for (int t = 0; t < Ln; t++) rmsnorm(ws->x[t], b->n, ws->t[t], AC_W);
        for (int t0 = 0; t0 < Ln; t0 += EB) {
            const int B = Ln - t0 < EB ? Ln - t0 : EB;
            memset(u, 0, sizeof(float) * B * AC_W);
            for (int k = 0; k < K; k++) {
                for (int i = 0; i < AC_W; i++) dw[i] = aw(b->dw.w, (long)i * K + k) * f16(b->dw.s[i]);
                for (int j = 0; j < B; j++) {
                    const int s = t0 + j + k - K / 2;
                    if (s >= 0 && s < Ln) {
                        const float *v = ws->t[s];
                        float *o = u + j * AC_W;
                        for (int i = 0; i < AC_W; i++) o[i] += dw[i] * v[i];
                    }
                }
            }
            for (int j = 0; j < B; j++) st[j] = quant(u + j * AC_W, q + j * AC_W, AC_W, TOP);
            mvb(&b->up, q, st, B, u, AC_CFG_FF);
            for (int j = 0; j < B; j++) {
                float *v = u + j * AC_CFG_FF;
                for (int i = 0; i < AC_CFG_FF; i++) v[i] = silu(v[i]);
                st[j] = quant(v, q + j * AC_CFG_FF, AC_CFG_FF, TOP);
            }
            mvb(&b->down, q, st, B, u, AC_W);
            for (int j = 0; j < B; j++)
                for (int i = 0; i < AC_W; i++) ws->x[t0 + j][i] += u[j * AC_W + i];
        }
    }
    for (int t = 0; t < Ln; t++) rmsnorm(ws->x[t], ac_text_norm_weight, enc + t * AC_W, AC_W);
    /* duration predictor; the workspace is free again: x has already been copied to enc */
    enum { D = AC_CFG_DUR_WIDTH };
    float (*h)[AC_M] = ws->x, (*u)[AC_M] = ws->t, (*r)[AC_M] = ws->r;
    for (int t0 = 0; t0 < Ln; t0 += EB) {
        const int B = Ln - t0 < EB ? Ln - t0 : EB;
        for (int j = 0; j < B; j++) st[j] = quant(enc + (t0 + j) * AC_W, q + j * AC_W, AC_W, TOP);
        mvb(&DUR_IN, q, st, B, h[t0], AC_M);
        for (int j = 0; j < B; j++)
            for (int i = 0; i < D; i++) h[t0 + j][i] = silu(h[t0 + j][i] + f16(ac_durations_in_proj_bias[i]));
    }
    for (int l = 0; l < 2; l++) {
        for (int t = 0; t < Ln; t++) rmsnorm(h[t], DUR_NORM[l], u[t], D);
        for (int t0 = 0; t0 < Ln; t0 += EB) {
            const int B = Ln - t0 < EB ? Ln - t0 : EB;
            for (int j = 0; j < B; j++) {
                float dw[D];
                for (int c = 0; c < D; c++) {
                    float a = f16(DUR_DW_B[l][c]), sc = f16(DUR_DW[l].s[c]);
                    for (int k = 0; k < 3; k++) {
                        int s = t0 + j + k - 1;
                        if (s >= 0 && s < Ln) a += aw(DUR_DW[l].w, (long)c * 3 + k) * sc * u[s][c];
                    }
                    dw[c] = a;
                }
                st[j] = quant(dw, q + j * D, D, TOP);
            }
            mvb(&DUR_PW[l], q, st, B, r[t0], AC_M);
        }
        for (int t = 0; t < Ln; t++)
            for (int c = 0; c < D; c++)
                h[t][c] += silu(r[t][c] + f16(DUR_PW_B[l][c])); /* only now: the neighbours still needed u */
    }
    for (int t = 0; t < Ln; t++) {
        float o, s = quant(h[t], q, D, TOP);
        mvb(&DUR_OUT, q, &s, 1, &o, 1);
        logdur[t] = o + f16(ac_durations_out_bias[0]);
    }
    return 0;
}

int ac_durations(const float *logdur, const uint8_t *tok, int L, float speed, int *dur) {
    const float cap = logf(1.f + AC_CFG_MAX_TOKEN_FRAMES);
    int total = 0, first = 1; /* the first letter of a sentence may not be stretched as much */
    for (int i = 0; i < L; i++) {
        const float v = logdur[i] < 0.f ? 0.f : logdur[i] > cap ? cap : logdur[i];
        int d = (int)rintf(expm1f(v) / speed);
        if (pt_is_letter(tok[i])) {
            int lim = (int)rintf((first ? AC_FIRST_LETTER_LIMIT : AC_LETTER_LIMIT) / speed);
            if (lim < 1) lim = 1;
            if (d > lim) d = lim;
            first = 0;
        }
        if (d > AC_CFG_MAX_TOKEN_FRAMES) d = AC_CFG_MAX_TOKEN_FRAMES;
        dur[i] = tok[i] ? d : 0;
        total += dur[i];
    }
    return total;
}

void ac_dec_init(ac_dec_state *st) {
    if (!ready) tables();
    memset(st, 0, sizeof *st);
    for (int i = 0; i < AC_HD / 2; i++) st->rot[i][0] = 1.f;
}
static void rope(const float (*c)[2], float *x, int heads) { /* x: heads x AC_HD; halves [0,hd/2) and [hd/2,hd) */
    const int d = AC_HD / 2;
    for (int h = 0; h < heads; h++, x += AC_HD)
        for (int i = 0; i < d; i++) {
            const float a = x[i], b = x[d + i];
            x[i] = a * c[i][0] - b * c[i][1];
            x[d + i] = a * c[i][1] + b * c[i][0];
        }
}
/* attention of one frame over the n stored ones. The order of the frames in the ring does not matter: it is a weighted
 * sum over all of them */
#define KTOP 8191.f
static void attend(const ac_dec_state *st, int l, const float *q, int n, float *ctx) {
    int16_t qi[AC_HD + 2] __attribute__((aligned(4))), wi[AC_WIN + 2] __attribute__((aligned(4)));
    float sc[AC_WIN];
    const int n4 = (n + 3) & ~3;
    for (int h = 0; h < AC_CFG_HEADS; h++) {
        const int kv = h / (AC_CFG_HEADS / AC_CFG_KV_HEADS);
        const float qs = quant(q + h * AC_HD, qi, AC_HD, KTOP) * AC_ISQ;
        float mx = -1e30f, z = 0.f;
        for (int t = 0; t < n; t++) {
            const float a = (float)dot16(qi, st->k[l][kv][t], AC_HD) * (qs * st->ks[l][t]);
            sc[t] = a;
            if (a > mx) mx = a;
        }
        for (int t = 0; t < n; t++) {
            sc[t] = fexp(sc[t] - mx);
            z += sc[t];
        }
        float vm = 0.f;
        for (int t = 0; t < n; t++) {
            sc[t] *= st->vs[l][t];
            vm += sc[t];
        } /* the size of each frame's values goes into its weight */
        const float g = 32000.f / vm;
        for (int t = 0; t < n; t++) wi[t] = (int16_t)(sc[t] * g + .5f);
        for (int t = n; t < n4; t++) wi[t] = 0;
        const float s = vm / (32000.f * z);
        for (int i = 0; i < AC_HD; i++) ctx[h * AC_HD + i] = (float)dot16(wi, st->v[l][kv * AC_HD + i], n4) * s;
    }
}
void ac_dec_block(ac_dec_state *st, int B, const float *const *rows, const float (*phase)[4], int pos,
                  float (*out)[AC_CFG_FEATURE_DIM]) {
    float (*x)[AC_W] = st->x, *a = st->a, *b2 = st->b, *step = st->step;
    int16_t *q = st->q;
    for (int b = 0; b < B; b++) step[b] = quant(phase[b], q + b * 4, 4, TOP);
    mvb(&PHASE, q, step, B, x[0], AC_W);
    for (int b = 0; b < B; b++)
        for (int i = 0; i < AC_W; i++) x[b][i] += rows[b][i];
    for (int l = 0; l < AC_CFG_DECODER_LAYERS; l++) {
        const attn_t *d = &DEC[l];
        float *K = b2, *V = b2 + AC_BLOCK * AC_KVW;
        for (int b = 0; b < B; b++) {
            rmsnorm(x[b], d->n1, a, AC_W);
            step[b] = quant(a, q + b * AC_W, AC_W, TOP);
        }
        mvb(&d->q, q, step, B, a, AC_W);
        mvb(&d->k, q, step, B, K, AC_KVW);
        mvb(&d->v, q, step, B, V, AC_KVW);
        for (int b = 0; b < B; b++) {
            const int p = pos + b, r = p % AC_WIN;
            float ctx[AC_W], *k = K + b * AC_KVW;
            int16_t vi[AC_KVW];
            if (l == 0) {
                rope(st->rot, a + b * AC_W, AC_CFG_HEADS);
                rope(st->rot, k, AC_CFG_KV_HEADS);
                for (int i = 0; i < AC_HD / 2; i++) {
                    float *o = st->rot[i], c = o[0] * ROT[i][0] - o[1] * ROT[i][1];
                    o[1] = o[0] * ROT[i][1] + o[1] * ROT[i][0];
                    o[0] = c;
                }
            } /* the angle of the next frame */
            int16_t ki[AC_KVW];
            st->ks[l][r] = quant(k, ki, AC_KVW, KTOP);
            for (int h = 0; h < AC_CFG_KV_HEADS; h++) memcpy(st->k[l][h][r], ki + h * AC_HD, sizeof(int16_t) * AC_HD);
            st->vs[l][r] = quant(V + b * AC_KVW, vi, AC_KVW, 32000.f);
            for (int i = 0; i < AC_KVW; i++) st->v[l][i][r] = vi[i];
            attend(st, l, a + b * AC_W, p + 1 < AC_WIN ? p + 1 : AC_WIN, ctx);
            step[b] = quant(ctx, q + b * AC_W, AC_W, TOP);
        }
        mvb(&d->o, q, step, B, a, AC_W);
        for (int b = 0; b < B; b++)
            for (int i = 0; i < AC_W; i++) x[b][i] += a[b * AC_W + i];
        for (int b = 0; b < B; b++) {
            rmsnorm(x[b], d->n2, a, AC_W);
            step[b] = quant(a, q + b * AC_W, AC_W, TOP);
        } /* x += down(silu(gate(n2(x))) * up(n2(x))) */
        mvb(&d->gate, q, step, B, a, AC_CFG_FF);
        mvb(&d->up, q, step, B, b2, AC_CFG_FF);
        for (int b = 0; b < B; b++) {
            float *g = a + b * AC_CFG_FF;
            const float *u = b2 + b * AC_CFG_FF;
            for (int i = 0; i < AC_CFG_FF; i++) g[i] = silu(g[i]) * u[i];
            step[b] = quant(g, q + b * AC_CFG_FF, AC_CFG_FF, TOP);
        }
        mvb(&d->down, q, step, B, a, AC_W);
        for (int b = 0; b < B; b++)
            for (int i = 0; i < AC_W; i++) x[b][i] += a[b * AC_W + i];
    }
    for (int b = 0; b < B; b++) {
        rmsnorm(x[b], ac_feature_norm_weight, a, AC_W);
        step[b] = quant(a, q + b * AC_W, AC_W, TOP);
    }
    mvb(&HEAD, q, step, B, out[0], AC_CFG_FEATURE_DIM);
    for (int b = 0; b < B; b++)
        for (int i = 0; i < AC_CFG_FEATURE_DIM; i++) out[b][i] = out[b][i] * f16(ac_f_std[i]) + f16(ac_f_mean[i]);
}
