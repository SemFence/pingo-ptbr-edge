#include "vec.h"
#include "acoustic.h"
#include "pt_text.h"
#if AC_WBITS == 4
static inline float aw(const uint8_t *p, long i) {
    uint8_t b = p[i >> 1];
    return (float)((i & 1) ? (int8_t)b >> 4 : (int8_t)(b << 4) >> 4);
}
#else
static inline float aw(const int8_t *p, long i) { return (float)p[i]; }
#endif
#define FF AC_CFG_FF
#define DW AC_CFG_DUR_WIDTH
typedef struct {
    float n[AC_M], dw[16][AC_M];
    int K;
    mat up, down;
} sep_t;
typedef struct {
    float n1[AC_M], n2[AC_M];
    mat q, k, v, o, gate, up, down;
} attn_t;
static struct {
    sep_t enc[AC_CFG_TEXT_LAYERS];
    attn_t dec[AC_CFG_DECODER_LAYERS];
    mat din, dout, pw[2], head, phase;
    float ddw[2][3][DW], ddb[2][DW], pwb[2][DW], dn[2][DW], dinb[DW], doutb, tn[AC_M], fn[AC_M],
        fm[UP8(AC_CFG_FEATURE_DIM)], fs[UP8(AC_CFG_FEATURE_DIM)], (*emb)[AC_M];
    double inv[AC_HD / 2];
} N;
static int opened;
static void vec(float *d, const f16_t *s, int n) {
    for (int i = 0; i < n; i++) d[i] = f16(s[i]);
}
#define OPEN(dst, n)                                                                                                   \
    MAT(dst, AC_##n##_ROWS, AC_##n##_COLS, aw(ac_##n##_w, (long)r *AC_##n##_COLS + c) * f16(ac_##n##_s[r]))
#define ONE(p)                                                                                                         \
    {                                                                                                                  \
        sep_t *b = &N.enc[l++];                                                                                        \
        vec(b->n, ac_##p##_n_weight, AC_W);                                                                            \
        b->K = AC_##p##_dw_weight_COLS;                                                                                \
        for (int i = 0; i < AC_W; i++)                                                                                 \
            for (int k = 0; k < b->K; k++)                                                                             \
                b->dw[k][i] = aw(ac_##p##_dw_weight_w, (long)i * b->K + k) * f16(ac_##p##_dw_weight_s[i]);             \
        OPEN(b->up, p##_up_weight);                                                                                    \
        OPEN(b->down, p##_down_weight);                                                                                \
    }                                                                                                                  \
    (void)0
#define DECL(p, i)                                                                                                     \
    {                                                                                                                  \
        attn_t *b = &N.dec[i];                                                                                         \
        vec(b->n1, ac_##p##_norm1_weight, AC_W);                                                                       \
        vec(b->n2, ac_##p##_norm2_weight, AC_W);                                                                       \
        OPEN(b->q, p##_attention_q_weight);                                                                            \
        OPEN(b->k, p##_attention_k_weight);                                                                            \
        OPEN(b->v, p##_attention_v_weight);                                                                            \
        OPEN(b->o, p##_attention_o_weight);                                                                            \
        OPEN(b->gate, p##_ffn_gate_weight);                                                                            \
        OPEN(b->up, p##_ffn_up_weight);                                                                                \
        OPEN(b->down, p##_ffn_down_weight);                                                                            \
    }
#define DDW(i)                                                                                                         \
    for (int c = 0; c < DW; c++)                                                                                       \
        for (int k = 0; k < 3; k++)                                                                                    \
            N.ddw[i][k][c] =                                                                                           \
                aw(ac_durations_dw_##i##_weight_w, (long)c * 3 + k) * f16(ac_durations_dw_##i##_weight_s[c]);          \
    vec(N.ddb[i], ac_durations_dw_##i##_bias, DW);                                                                     \
    vec(N.pwb[i], ac_durations_pw_##i##_bias, DW);                                                                     \
    vec(N.dn[i], ac_durations_norms_##i##_weight, DW);                                                                 \
    OPEN(N.pw[i], durations_pw_##i##_weight);
void ac_open(void) {
    if (opened) return;
    int l = 0;
    ONE(text_blocks_0);
    ONE(text_blocks_1);
    ONE(text_blocks_2);
    ONE(text_blocks_3);
    ONE(text_blocks_4);
    ONE(text_blocks_5);
    DECL(decoder_0, 0) DECL(decoder_1, 1) DDW(0) DDW(1) OPEN(N.din, durations_in_proj_weight);
    OPEN(N.dout, durations_out_weight);
    OPEN(N.head, head_weight);
    OPEN(N.phase, phase_weight);
    vec(N.dinb, ac_durations_in_proj_bias, DW);
    N.doutb = f16(ac_durations_out_bias[0]);
    vec(N.tn, ac_text_norm_weight, AC_W);
    vec(N.fn, ac_feature_norm_weight, AC_W);
    vec(N.fm, ac_f_mean, AC_CFG_FEATURE_DIM);
    vec(N.fs, ac_f_std, AC_CFG_FEATURE_DIM);
    const int V = (int)(sizeof ac_tokens_weight_s / sizeof *ac_tokens_weight_s);
    N.emb = (float (*)[AC_M])mat_alloc((size_t)V * AC_M);
    for (int t = 0; t < V; t++)
        for (int i = 0; i < AC_W; i++)
            N.emb[t][i] = aw(ac_tokens_weight_w, (long)t * AC_W + i) * f16(ac_tokens_weight_s[t]);
    for (int i = 0; i < AC_HD / 2; i++) N.inv[i] = pow(10000., -(double)i / (AC_HD / 2));
    opened = 1;
}
static inline void norm(const float *x, const float *w, float *y, int n) {
    float ss = 0;
    for (int i = 0; i < n; i++) ss += x[i] * x[i];
    const float r = 1.f / sqrtf(ss / n + 1e-6f);
    for (int i = 0; i < n; i++) y[i] = x[i] * r * w[i];
}
int ac_encode(ac_enc_ws *ws, const uint8_t *tok, int voice, int L, float *enc, float *logdur, long *macs) {
    (void)macs;
    if (L > ws->cap || L > AC_MAXTOK) return 1;
    ac_open();
    float vo[AC_W];
    vec(vo, ac_voices + voice * AC_W, AC_W);
    float (*x)[AC_M] = ws->x, (*z)[AC_M] = ws->t, (*res)[AC_M] = ws->r;
    for (int t = 0; t < L; t++)
        for (int i = 0; i < AC_W; i++) x[t][i] = N.emb[tok[t]][i] + vo[i];
    for (int l = 0; l < AC_CFG_TEXT_LAYERS; l++) {
        const sep_t *b = &N.enc[l];
        const int K = b->K;
        for (int t = 0; t < L; t++) norm(x[t], b->n, z[t], AC_W);
        for (int t = 0; t < L; t++) {
            float y[AC_M] = {0}, u[UP8(FF)], d[AC_M];
            const int a = t - K / 2 < 0 ? K / 2 - t : 0, e = t + K - K / 2 > L ? L - t + K / 2 : K;
            for (int k = a; k < e; k++) {
                const float *w = b->dw[k], *s = z[t + k - K / 2];
                for (int i = 0; i < AC_W; i++) y[i] += w[i] * s[i];
            }
            mul(&b->up, y, u);
            for (int i = 0; i < FF; i++) u[i] = silu(u[i]);
            mul(&b->down, u, d);
            for (int i = 0; i < AC_W; i++) x[t][i] += d[i];
        }
    }
    for (int t = 0; t < L; t++) {
        float o[AC_M];
        norm(x[t], N.tn, o, AC_W);
        memcpy(enc + t * AC_W, o, AC_W * sizeof *o);
        mul(&N.din, o, x[t]);
        for (int i = 0; i < DW; i++) x[t][i] = silu(x[t][i] + N.dinb[i]);
    }
    for (int l = 0; l < 2; l++) {
        for (int t = 0; t < L; t++) norm(x[t], N.dn[l], z[t], DW);
        for (int t = 0; t < L; t++) {
            float d[UP8(DW)];
            for (int i = 0; i < DW; i++) d[i] = N.ddb[l][i] + N.ddw[l][1][i] * z[t][i];
            if (t)
                for (int i = 0; i < DW; i++) d[i] += N.ddw[l][0][i] * z[t - 1][i];
            if (t + 1 < L)
                for (int i = 0; i < DW; i++) d[i] += N.ddw[l][2][i] * z[t + 1][i];
            mul(&N.pw[l], d, res[t]);
            for (int i = 0; i < DW; i++) res[t][i] = silu(res[t][i] + N.pwb[l][i]);
        }
        for (int t = 0; t < L; t++)
            for (int i = 0; i < DW; i++) x[t][i] += res[t][i];
    }
    for (int t = 0; t < L; t++) {
        float o[8];
        mul(&N.dout, x[t], o);
        logdur[t] = o[0] + N.doutb;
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
    ac_open();
    memset(st, 0, sizeof *st);
    for (int i = 0; i < AC_HD / 2; i++) st->c[i] = 1;
}
static inline void rope(float *x, int heads, const float *c, const float *s) {
    const int d = AC_HD / 2;
    for (int h = 0; h < heads; h++, x += AC_HD)
        for (int i = 0; i < d; i++) {
            float a = x[i], b = x[d + i];
            x[i] = a * c[i] - b * s[i];
            x[d + i] = a * s[i] + b * c[i];
        }
}
void ac_dec_frame(ac_dec_state *st, const float *er, const float *phase, int pos, float *out) {
    float x[AC_M], tmp[UP8(FF)], c[AC_HD / 2], s[AC_HD / 2];
    mul(&N.phase, phase, tmp);
    for (int i = 0; i < AC_W; i++) x[i] = er[i] + tmp[i];
    for (int i = 0; i < AC_HD / 2; i++) {
        c[i] = (float)cos(pos * N.inv[i]);
        s[i] = (float)sin(pos * N.inv[i]);
    }
    const int col = pos % AC_WIN, n = pos + 1 < AC_WIN ? pos + 1 : AC_WIN, n8 = UP8(n),
              rep = AC_CFG_HEADS / AC_CFG_KV_HEADS;
    for (int l = 0; l < AC_CFG_DECODER_LAYERS; l++) {
        const attn_t *b = &N.dec[l];
        float xn[AC_M], q[AC_M], ctx[AC_M], k[UP8(AC_KVW)], v[UP8(AC_KVW)], g[UP8(FF)], u[UP8(FF)];
        norm(x, b->n1, xn, AC_W);
        mul(&b->q, xn, q);
        mul(&b->k, xn, k);
        mul(&b->v, xn, v);
        if (!l) {
            rope(q, AC_CFG_HEADS, c, s);
            rope(k, AC_CFG_KV_HEADS, c, s);
        }
        for (int i = 0; i < AC_KVW; i++) {
            st->k[l][i][col] = k[i];
            st->v[l][i][col] = v[i];
        }
        for (int h = 0; h < AC_CFG_HEADS; h++) {
            const float (*Kk)[AC_WIN] = (const float (*)[AC_WIN])st->k[l] + h / rep * AC_HD,
                        (*V)[AC_WIN] = (const float (*)[AC_WIN])st->v[l] + h / rep * AC_HD;
            float sc[AC_WIN] = {0}, mx = -1e30f, z = 0;
            for (int i = 0; i < AC_HD; i++) {
                const float a = q[h * AC_HD + i] * AC_ISQ;
                for (int t = 0; t < n8; t++) sc[t] += a * Kk[i][t];
            }
            for (int t = n; t < n8; t++) sc[t] = -1e30f;
            for (int t = 0; t < n8; t++) mx = sc[t] > mx ? sc[t] : mx;
            for (int t = 0; t < n8; t++) sc[t] = fexp(sc[t] - mx);
            for (int t = n; t < n8; t++) sc[t] = 0;
            for (int t = 0; t < n8; t++) z += sc[t];
            z = 1 / z;
            for (int i = 0; i < AC_HD; i++) {
                float a = 0;
                for (int t = 0; t < n8; t++) a += sc[t] * V[i][t];
                ctx[h * AC_HD + i] = a * z;
            }
        }
        mul(&b->o, ctx, tmp);
        for (int i = 0; i < AC_W; i++) x[i] += tmp[i];
        norm(x, b->n2, xn, AC_W);
        mul(&b->gate, xn, g);
        mul(&b->up, xn, u);
        for (int i = 0; i < FF; i++) g[i] = silu(g[i]) * u[i];
        mul(&b->down, g, tmp);
        for (int i = 0; i < AC_W; i++) x[i] += tmp[i];
    }
    float xn[AC_M], f[UP8(AC_CFG_FEATURE_DIM)];
    norm(x, N.fn, xn, AC_W);
    mul(&N.head, xn, f);
    for (int i = 0; i < AC_CFG_FEATURE_DIM; i++) out[i] = f[i] * N.fs[i] + N.fm[i];
}
