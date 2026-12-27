#include <math.h>
#include <string.h>
#define HN_IMPL
#include "hn.h"
#define PI2 6.28318530718f
#ifdef HN_TEST
int hn_mute_noise, hn_mute_harm;
#endif

/* ---------- tabelas fixas, calculadas uma vez ---------- */
#define NT 512
static float cost[NT + 1]; static int8_t hlo[HN_TAB / 2 + 1], nlo[129]; static float hfr[HN_TAB / 2 + 1], nfr[129], win[160]; static uint8_t rev[256]; static int ready;
static void bands(int nb, int bins, int8_t *lo, float *fr) {
    float top = 2595.f * log10f(1.f + 8000.f / 700.f);
    for (int i = 0; i < bins; i++) { float p = 2595.f * log10f(1.f + i * 8000.f / (bins - 1) / 700.f) / top * (nb - 1); if (p > nb - 1) p = nb - 1; int l = (int)p; if (l > nb - 2) l = nb - 2; lo[i] = (int8_t)l; fr[i] = p - l; }
}
static void tables(void) {
    if (ready) return;
    for (int i = 0; i <= NT; i++) cost[i] = cosf(PI2 * i / NT);
    for (int i = 0; i < 256; i++) { int r = 0; for (int b = 0; b < 8; b++) r |= ((i >> b) & 1) << (7 - b); rev[i] = (uint8_t)r; }
    for (int i = 0; i < 160; i++) win[i] = (0.5f - 0.5f * cosf(PI2 * i / 160)) * 8.f / 256.f;
    bands(HN_HARM, HN_TAB / 2 + 1, hlo, hfr); bands(HN_NOISE, 129, nlo, nfr); ready = 1;
}
static inline float cyc_cos(float c) { c -= floorf(c); float p = c * NT; int i = (int)p; return cost[i] + (cost[i + 1] - cost[i]) * (p - i); }
/* e^x por aproximação: erro relativo abaixo de 1e-4 */
static inline float fexp(float x) { float t = x * 1.44269504f; int i = (int)floorf(t); float f = t - i; union { int32_t i; float f; } u; u.i = (i + 127) << 23; return u.f * (1.f + f * (0.69315168f + f * (0.24015361f + f * (0.05582631f + f * (0.00898934f + f * 0.00187757f))))); }

/* ---------- FFT real, base 2 ---------- */
static void cfft(float *z, int n, int inv) {           /* n complexos (128 ou 256), no lugar */
    int sh = n == 256 ? 0 : 1, st = NT / 4;
    for (int i = 0; i < n; i++) { int j = rev[i] >> sh; if (j > i) { float a = z[2 * i], b = z[2 * i + 1]; z[2 * i] = z[2 * j]; z[2 * i + 1] = z[2 * j + 1]; z[2 * j] = a; z[2 * j + 1] = b; } }
    for (int i = 0; i < 2 * n; i += 4) { float a = z[i], b = z[i + 1], c = z[i + 2], d = z[i + 3]; z[i] = a + c; z[i + 1] = b + d; z[i + 2] = a - c; z[i + 3] = b - d; }
    for (int h = 2; h < n; h *= 2, st /= 2)
        for (int k = 0; k < h; k++) {
            float wr = cost[k * st], wi = cost[(k * st + NT / 4) & (NT - 1)]; if (inv) wi = -wi;      /* cos(a+90°) = -sin(a) */
            for (int i = k; i < n; i += 2 * h) { float *p = z + 2 * i, *q = p + 2 * h, r = q[0] * wr - q[1] * wi, s = q[0] * wi + q[1] * wr; q[0] = p[0] - r; q[1] = p[1] - s; p[0] += r; p[1] += s; }
        }
}
/* X: N/2+1 complexos (re,im) -> N reais, SEM o 1/N. Usa o próprio X. */
static void irfft(float *X, int N) {
    int n = N / 2, t = NT / N; float a = X[0], b = X[N]; X[0] = a + b; X[1] = a - b;
    for (int k = 1; k <= n / 2; k++) {
        float *p = X + 2 * k, *q = X + 2 * (n - k), er = p[0] + q[0], ei = p[1] - q[1], or_ = p[0] - q[0], oi = p[1] + q[1], c = cost[k * t], s = -cost[(k * t + NT / 4) & (NT - 1)];
        float r = or_ * c - oi * s, i = or_ * s + oi * c; p[0] = er - i; p[1] = ei + r; q[0] = er + i; q[1] = r - ei;
    }
    cfft(X, n, 1);
}
/* x: N reais -> N/2+1 complexos no mesmo vetor (precisa de N+2 posições) */
static void rfft(float *x, int N) {
    int n = N / 2, t = NT / N; cfft(x, n, 0); float a = x[0], b = x[1]; x[0] = a + b; x[1] = 0; x[N] = a - b; x[N + 1] = 0;
    for (int k = 1; k <= n / 2; k++) {
        float *p = x + 2 * k, *q = x + 2 * (n - k), er = .5f * (p[0] + q[0]), ei = .5f * (p[1] - q[1]), or_ = .5f * (p[1] + q[1]), oi = -.5f * (p[0] - q[0]), c = cost[k * t], s = cost[(k * t + NT / 4) & (NT - 1)];
        float r = or_ * c - oi * s, i = or_ * s + oi * c; p[0] = er + r; p[1] = ei + i; q[0] = er - r; q[1] = i - ei;
    }
}

/* ---------- rede ---------- */
static void mv(hn_state *st, const int8_t *w, const meia *s, const meia *b, int rows, int cols, const float *x, float *y) {
    for (int i = 0; i < rows; i++) { const int8_t *r = w + (long)i * cols; float a = 0.f; for (int j = 0; j < cols; j++) a += x[j] * (float)r[j]; y[i] = a * mf(s[i]) + mf(b[i]); }
    st->macs += (long)rows * cols;
}
static float f0_of(float v) { v = v < -1.49f ? -1.49f : (v > 1.5f ? 1.5f : v); return 62.5f * exp2f(v + 1.5f); }
static inline float clampf(float x, float a, float b) { return x < a ? a : (x > b ? b : x); }

/* Cada camada recebe o quadro i e devolve o i-atraso. Fora de [0,total) a entrada é zero, como no treino. */
static int net(hn_state *st, const float *f, hn_env *e) {
    int i = st->in++, T = st->total; float x[HN_C], y[HN_C > HN_OUT ? HN_C : HN_OUT], u[HN_E];
    memmove(st->fin[0], st->fin[1], 2 * sizeof st->fin[0]);
    if (f) { for (int k = 0; k < 20; k++) st->fin[2][k] = (f[k] - mf(hn_mean[k])) * mf(hn_istd[k]); st->f0q[i % 10] = f0_of(f[18]); } else memset(st->fin[2], 0, sizeof st->fin[2]);
    if (--i < 0) return 0;
    if (i < T) mv(st, hn_inp_w, hn_inp_s, hn_inp_b, HN_C, 60, st->fin[0], x); else memset(x, 0, sizeof x);
    for (int b = 0; b < HN_BLOCKS; b++) {
        const hn_block *B = &hn_blocks[b]; float (*R)[HN_C] = st->blk[b]; memcpy(R[i % HN_K], x, sizeof x);
        if ((i -= HN_K / 2) < 0) return 0;
        if (i >= T) { memset(x, 0, sizeof x); continue; }
        const float *r[HN_K]; for (int k = 0; k < HN_K; k++) r[k] = R[(i - HN_K / 2 + k + HN_K) % HN_K];
        for (int c = 0; c < HN_C; c++) { float a = 0; for (int k = 0; k < HN_K; k++) a += r[k][c] * (float)B->dw_w[c * HN_K + k]; y[c] = a * mf(B->dw_s[c]) + mf(B->dw_b[c]); }
        st->macs += HN_C * HN_K; mv(st, B->up_w, B->up_s, B->up_b, HN_E, HN_C, y, u); for (int c = 0; c < HN_E; c++) if (u[c] < 0) u[c] = 0;
        mv(st, B->down_w, B->down_s, B->down_b, HN_C, HN_E, u, y);                            /* a escala do bloco já está em down_s/down_b */
        for (int c = 0; c < HN_C; c++) x[c] = r[HN_K / 2][c] + y[c];
    }
    if (i >= T) return 0;
    for (int c = 0; c < HN_C; c++) if (x[c] < 0) x[c] = 0;
    mv(st, hn_out_w, hn_out_s, hn_out_b, HN_OUT, HN_C, x, y); const float *o = y;
    for (int k = 0; k < HN_HARM; k++) e->h[k] = clampf(3 * *o++ - 5, -14, 3);
    for (int k = 0; k < HN_NOISE; k++) e->n[k] = clampf(3 * *o++ - 6, -14, 3);
    for (int k = 0; k < 4; k++) e->g[k] = clampf(*o++, -3, 3);
    e->m = 1.f / (1.f + expf(-*o)); e->f0 = st->f0q[i % 10]; return 1;
}

/* ---------- síntese ---------- */
/* Um período da voz: soma dos harmônicos com fase mínima, por FFT inversa. */
static void period(const hn_env *e, float *t) {
    float env[HN_TAB / 2 + 1], ph[HN_TAB + 2]; int H = HN_TAB / 2;
    for (int i = 0; i <= H; i++) { int l = hlo[i]; env[i] = e->h[l] + (e->h[l + 1] - e->h[l]) * hfr[i]; ph[2 * i] = env[i]; ph[2 * i + 1] = 0; }
    irfft(ph, HN_TAB); float k0 = 1.f / HN_TAB; ph[0] *= k0; ph[H] *= k0; for (int i = 1; i < H; i++) { ph[i] *= 2 * k0; ph[H + i] = 0; }
    rfft(ph, HN_TAB);                                                                          /* parte imaginária = fase mínima */
    static float X[HN_TAB + 2]; memset(X, 0, sizeof X);
    for (int k = 1; k <= HN_PART; k++) {
        float hz = e->f0 * k; if (hz >= 7900.f) break;
        float p = hz * (H / 8000.f); int l = (int)p; float w = p - l, a = fexp(env[l] + (env[l + 1] - env[l]) * w), c = (ph[2 * l + 1] + (ph[2 * l + 3] - ph[2 * l + 1]) * w + mf(hn_phase[k - 1])) / PI2;
        if (hz > 7800.f) a *= (7900.f - hz) * .01f;
        X[2 * k] = .5f * a * cyc_cos(c); X[2 * k + 1] = .5f * a * cyc_cos(c - .25f);
    }
    irfft(X, HN_TAB); memcpy(t, X, HN_TAB * sizeof(float));
}
static inline float gauss(uint32_t *s) { *s = *s * 1664525u + 1013904223u; uint32_t a = *s; *s = *s * 1664525u + 1013904223u; uint32_t b = *s; return ((float)((a >> 8 & 0xfff) + (a >> 20)) + (float)((b >> 8 & 0xfff) + (b >> 20)) - 8190.f) * (1.f / 2364.8f); }

static void noise(hn_state *st, const hn_env *p, const hn_env *c, const hn_env *n) {           /* os 4 passos de 2,5 ms do quadro c */
    float X[258];
    for (int s = 0; s < 4; s++) {
        float pos = (s + .5f) * .25f - .5f; const hn_env *o = pos < 0 ? p : n; float w = fabsf(pos), b[HN_NOISE];
        for (int k = 0; k < HN_NOISE; k++) b[k] = c->n[k] + (o->n[k] - c->n[k]) * w + c->g[s];
        for (int i = 0; i <= 128; i++) { int l = nlo[i]; float a = fexp(b[l] + (b[l + 1] - b[l]) * nfr[i]); X[2 * i] = a * gauss(&st->rng); X[2 * i + 1] = a * gauss(&st->rng); }
        X[1] = X[257] = 0; irfft(X, 256); float *y = st->ola + 20 + 40 * s; for (int i = 0; i < 160; i++) y[i] += X[i] * win[i];
    }
}

static int emit(hn_state *st, float *out) {                                                   /* trecho entre os centros dos quadros e[0] e e[1] */
    const hn_env *a = &st->e[0], *b = &st->e[1]; const float *A = st->tab[st->cur ^ 1], *B = st->tab[st->cur]; int first = st->seg == 0, last = st->seg == st->total, i0 = first ? 80 : 0, i1 = last ? 80 : 160, o = 0; float ph = st->phase;
    float na = 1.f / sqrtf(1.f + .5f * a->m * a->m), nb = 1.f / sqrtf(1.f + .5f * b->m * b->m);
    for (int i = i0; i < i1; i++) {
        float r = (i + .5f) * (1.f / 160), f = a->f0 + (b->f0 - a->f0) * r; ph += f * (1.f / 16000); if (ph >= 1.f) ph -= 1.f;
        float p = ph * HN_TAB; int k = (int)p; float x = p - k; int k0 = (k - 1) & (HN_TAB - 1), k1 = k & (HN_TAB - 1), k2 = (k + 1) & (HN_TAB - 1), k3 = (k + 2) & (HN_TAB - 1);
        float w0 = -x * (x - 1) * (x - 2) * (1.f / 6), w1 = (x + 1) * (x - 1) * (x - 2) * .5f, w2 = -(x + 1) * x * (x - 2) * .5f, w3 = (x + 1) * x * (x - 1) * (1.f / 6);   /* Lagrange de 4 pontos */
        float h = (w0 * A[k0] + w1 * A[k1] + w2 * A[k2] + w3 * A[k3]) * (1 - r) + (w0 * B[k0] + w1 * B[k1] + w2 * B[k2] + w3 * B[k3]) * r;
        const hn_env *q = i < 80 ? a : b; float z = st->ola[i] * (1.f + q->m * cyc_cos(ph)) * (i < 80 ? na : nb);
#ifdef HN_TEST
        if (hn_mute_noise) z = 0; if (hn_mute_harm) h = 0;
#endif
        out[o++] = h + z;
    }
    st->phase = ph; st->seg++; return o;
}

static int segment(hn_state *st, float *out) {
    noise(st, &st->e[0], &st->e[1], &st->e[2]); int o = emit(st, out); memmove(st->ola, st->ola + 160, 160 * sizeof(float)); memset(st->ola + 160, 0, 160 * sizeof(float));
    st->e[0] = st->e[1]; st->e[1] = st->e[2]; st->cur ^= 1; period(&st->e[1], st->tab[st->cur]); return o;
}

void hn_init(hn_state *st, uint32_t seed) { tables(); memset(st, 0, sizeof *st); st->rng = seed; st->total = 0x7fffffff; }

int hn_push(hn_state *st, const float *f, float *out) {
    if (!f && st->total == 0x7fffffff) st->total = st->in;
    while (st->out_env < st->total) {
        if (!net(st, f, &st->e[2])) { if (f) return 0; continue; }
        if (st->out_env++) return segment(st, out);
        st->e[0] = st->e[1] = st->e[2]; period(&st->e[1], st->tab[0]); memcpy(st->tab[1], st->tab[0], sizeof st->tab[0]); if (f) return 0;
    }
    if (st->seg == st->total - 1) { st->e[2] = st->e[1]; return segment(st, out); }
    return st->total && st->seg == st->total ? emit(st, out) : 0;
}
