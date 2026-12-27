#include <math.h>
#include <string.h>
#include "hn.h"
#define PI 3.14159265358979f
#define NF 256                                  /* noise FFT */
#define ST (HN_HOP / 4)                         /* noise step */
#ifndef HN_GAUSS                                /* unit-variance random number; uniform is enough, each sample adds hundreds of them */
#define HN_GAUSS(s) ((s)->rnd = (s)->rnd * 1664525u + 1013904223u, (float)(int32_t)(s)->rnd * (1.7320508f / 2147483648.f))
#endif
static float TW[HN_FFT / 2 + 1][2], WIN[HN_HOP], HW[HN_FFT / 2 + 1], NW[NF / 2 + 1]; static uint8_t HI[HN_FFT / 2 + 1], NI[NF / 2 + 1]; static int ready;
static float mel(float f) { return 2595.f * log10f(1.f + f / 700.f); }
static void bands(int nb, int bins, float top, uint8_t *lo, float *w) { for (int i = 0; i < bins; i++) { float p = mel(i * (HN_RATE / 2.f) / (bins - 1)) / mel(top) * (nb - 1); if (p > nb - 1) p = nb - 1; int l = (int)p; if (l > nb - 2) l = nb - 2; lo[i] = (uint8_t)l; w[i] = p - l; } }
static void tables(void) {
    for (int i = 0; i <= HN_FFT / 2; i++) { TW[i][0] = cosf(2 * PI * i / HN_FFT); TW[i][1] = sinf(2 * PI * i / HN_FFT); }
    for (int i = 0; i < HN_HOP; i++) WIN[i] = 0.5f - 0.5f * cosf(2 * PI * i / HN_HOP);
    bands(HN_HARM, HN_FFT / 2 + 1, 8000.f, HI, HW); bands(HN_NOISE, NF / 2 + 1, HN_RATE / 2.f, NI, NW); ready = 1;
}
/* complex FFT in place, n a power of 2; dir = -1 forward, +1 inverse (not scaled) */
static void cfft(float *x, int n, float dir) {
    for (int i = 1, j = 0; i < n; i++) { int b = n >> 1; for (; j & b; b >>= 1) j ^= b; j ^= b; if (i < j) { float a = x[2 * i], c = x[2 * i + 1]; x[2 * i] = x[2 * j]; x[2 * i + 1] = x[2 * j + 1]; x[2 * j] = a; x[2 * j + 1] = c; } }
    for (int len = 2; len <= n; len <<= 1) { const int h = len / 2, t = HN_FFT / len;
        for (int k = 0; k < h; k++) { const float wr = TW[k * t][0], wi = dir * TW[k * t][1];
            for (int i = k; i < n; i += len) { float *a = x + 2 * i, *b = a + len, br = b[0] * wr - b[1] * wi, bi = b[0] * wi + b[1] * wr; b[0] = a[0] - br; b[1] = a[1] - bi; a[0] += br; a[1] += bi; } } }
}
/* spectrum (n/2+1 complex) -> n real samples, scaled by 1/n; in place */
static void irfft(float *x, int n) {
    const int h = n / 2, t = HN_FFT / n; float d = x[0], e = x[n]; x[0] = d + e; x[1] = d - e;
    for (int k = 1; k <= h / 2; k++) { float *a = x + 2 * k, *b = x + 2 * (h - k), er = a[0] + b[0], ei = a[1] - b[1], dr = a[0] - b[0], di = a[1] + b[1], c = TW[k * t][0], s = TW[k * t][1], or_ = dr * c - di * s, oi = dr * s + di * c;
        a[0] = er - oi; a[1] = ei + or_; b[0] = er + oi; b[1] = -ei + or_; }
    cfft(x, h, 1.f); const float g = 1.f / n; for (int i = 0; i < n; i++) x[i] *= g;
}
/* n real samples -> spectrum; in place */
static void rfft(float *x, int n) {
    const int h = n / 2, t = HN_FFT / n; cfft(x, h, -1.f); float d = x[0], e = x[1]; x[0] = d + e; x[1] = 0; x[n] = d - e; x[n + 1] = 0;
    for (int k = 1; k <= h / 2; k++) { float *a = x + 2 * k, *b = x + 2 * (h - k), er = a[0] + b[0], ei = a[1] - b[1], or_ = a[1] + b[1], oi = b[0] - a[0], c = TW[k * t][0], s = -TW[k * t][1], pr = or_ * c - oi * s, pi = or_ * s + oi * c;
        a[0] = .5f * (er + pr); a[1] = .5f * (ei + pi); b[0] = .5f * (er - pr); b[1] = .5f * (pi - ei); }
}
static float dot(const int8_t *w, const float *x, int n) { float a = 0; for (int i = 0; i < n; i++) a += w[i] * x[i]; return a; }
/* output of layer l at frame t; pulls what it needs from the layer below. Frames outside the sentence are zero. */
static void layer(hn_state *s, int l, int t, float *y) {
    const int K = l ? HN_KERNEL : 3, P = K / 2, W = l ? HN_C : HN_FEATS; float *ring = l ? s->r[l - 1][0] : s->r0[0];
    while (s->in[l] <= t + P) { int i = s->in[l]++; float *x = ring + (i % K) * W;
        if (i >= s->T) memset(x, 0, W * sizeof *x);
        else if (l) layer(s, l - 1, i, x);
        else { s->get(s->user, x); float p = x[18]; p = p < -1.49f ? -1.49f : p > 1.5f ? 1.5f : p; s->f0[i & 15] = 62.5f * exp2f(p + 1.5f); for (int j = 0; j < W; j++) x[j] = (x[j] - mf(hn_mean[j])) * mf(hn_istd[j]); } }
    if (!l) { for (int c = 0; c < HN_C; c++) { float a = 0; for (int k = 0; k < 3; k++) a += dot(hn_inp_w + (c * 3 + k) * W, ring + ((t + k + 2) % 3) * W, W); y[c] = a * mf(hn_inp_s[c]) + mf(hn_inp_b[c]); } s->macs += HN_C * 3 * W; return; }
    const hn_block *b = &HN_B[l - 1]; float d[HN_C] = { 0 }, u[HN_E]; const float *x0 = ring + (t % K) * W;
    for (int k = 0; k < K; k++) { const float *x = ring + ((t + k + K - P) % K) * W; for (int c = 0; c < W; c++) d[c] += b->dw[c * K + k] * x[c]; }
    for (int c = 0; c < W; c++) d[c] = d[c] * mf(b->dw_s[c]) + mf(b->dw_b[c]);
    for (int e = 0; e < HN_E; e++) { float a = dot(b->up + e * W, d, W) * mf(b->up_s[e]) + mf(b->up_b[e]); u[e] = a > 0 ? a : 0; }
    for (int c = 0; c < W; c++) y[c] = x0[c] + mf(b->scale[c]) * (dot(b->down + c * HN_E, u, HN_E) * mf(b->down_s[c]) + mf(b->down_b[c]));
    s->macs += W * K + 2 * W * HN_E;
}
static float clip(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
/* envelopes of frame t (kept for t-1, t, t+1) */
static float *env(hn_state *s, int t) {
    while (s->env_n <= t) { float x[HN_C], *o = s->env[s->env_n % 3]; layer(s, HN_BLOCKS, s->env_n++, x); for (int c = 0; c < HN_C; c++) if (x[c] < 0) x[c] = 0;
        for (int i = 0; i < HN_NOUT; i++) { float v = dot(hn_out_w + i * HN_C, x, HN_C) * mf(hn_out_s[i]) + mf(hn_out_b[i]); o[i] = i < HN_HARM ? clip(3 * v - 5, -14, 3) : i < HN_HARM + HN_NOISE ? clip(3 * v - 6, -14, 3) : i < HN_NOUT - 1 ? clip(v, -3, 3) : 1.f / (1.f + expf(-v)); } s->macs += HN_NOUT * HN_C; }
    return s->env[t % 3];
}
/* cos of an angle in turns, from the FFT table */
static inline float cosc(float c) { c -= floorf(c + .5f); float p = (c < 0 ? -c : c) * HN_FFT; int i = (int)p; if (i > HN_FFT / 2 - 1) i = HN_FFT / 2 - 1; return TW[i][0] + (TW[i + 1][0] - TW[i][0]) * (p - i); }
/* e^x, relative error below 1e-4 */
static inline float fexp(float x) { float t = x * 1.44269504f; int i = (int)floorf(t); float f = t - i; union { int32_t i; float f; } u; u.i = (int32_t)((uint32_t)(i + 127) << 23); return u.f * (1.f + f * (0.69315168f + f * (0.24015361f + f * (0.05582631f + f * (0.00898934f + f * 0.00187757f))))); }
/* one period of the voice at the centre of frame t: all pitch harmonics (envelope + its minimum phase), summed by one inverse FFT */
static void period(hn_state *s, int t, float *y) {
    const float *e = env(s, t), f0 = s->f0[t & 15]; float ln[HN_FFT / 2 + 1], X[HN_FFT + 2], *x = s->fft; const int M = HN_FFT / 2;
    for (int i = 0; i <= M; i++) { ln[i] = e[HI[i]] + HW[i] * (e[HI[i] + 1] - e[HI[i]]); x[2 * i] = ln[i]; x[2 * i + 1] = 0; }
    irfft(x, HN_FFT); for (int i = 1; i < M; i++) x[i] *= 2; memset(x + M + 1, 0, (M + 1) * sizeof *x); rfft(x, HN_FFT); memset(X, 0, sizeof X);
    for (int k = 0; k < HN_PARTIALS; k++) { float hz = f0 * (k + 1), p = hz * (M / (HN_RATE / 2.f)); if (hz >= 8000.f) break; int l = (int)p; float w = p - l, a = fexp(ln[l] + w * (ln[l + 1] - ln[l])) * (HN_FFT / 2);
        if (hz > 7500.f) a *= (8000.f - hz) * (1 / 500.f);
        float c = (x[2 * l + 1] + w * (x[2 * l + 3] - x[2 * l + 1]) + mf(hn_phase[k])) * (.5f / PI); X[2 * k + 2] = a * cosc(c); X[2 * k + 3] = a * cosc(c - .25f); }
    irfft(X, HN_FFT); y[0] = X[HN_FFT - 1]; memcpy(y + 1, X, HN_FFT * sizeof *y); y[HN_FFT + 1] = X[0]; y[HN_FFT + 2] = X[1];      /* guard points for the interpolation */
}
static void noise_step(hn_state *s, int q) {                              /* 10 ms of shaped noise, one every 2.5 ms */
    int t = (q + 2) / 4 - 1; float w = (q + .5f) / 4 - .5f - t; int a = t < 0 ? 0 : t, b = t + 1 < s->T ? t + 1 : s->T - 1; const float *eb = env(s, b) + HN_HARM, *ea = env(s, a) + HN_HARM, g = env(s, q / 4)[HN_HARM + HN_NOISE + q % 4]; float n[HN_NOISE], *x = s->fft;
    for (int i = 0; i < HN_NOISE; i++) n[i] = ea[i] + w * (eb[i] - ea[i]) + g;
    for (int i = 0; i <= NF / 2; i++) { float v = fexp(n[NI[i]] + NW[i] * (n[NI[i] + 1] - n[NI[i]])); x[2 * i] = v * HN_GAUSS(s); x[2 * i + 1] = v * HN_GAUSS(s); }
    irfft(x, NF); for (int i = 0; i < HN_HOP; i++) if (q * ST + i >= (HN_HOP - ST) / 2) s->ola[(q * ST + i) & 511] += x[i] * WIN[i] * 8.f;   /* nothing before the first sample */
}
void hn_init(hn_state *s, int T, hn_feats get, void *user) { if (!ready) tables(); memset(s, 0, sizeof *s); s->T = T; s->get = get; s->user = user; s->rnd = 1; }
int hn_next(hn_state *s, float *out) {                                    /* from the centre of frame i-1 to the centre of frame i */
    const int T = s->T, i = s->seg; if (T <= 0 || i > T) return 0; s->seg++;
    float *A = s->tab[(i + 1) & 1], *B = s->tab[i & 1]; if (i < T) period(s, i, B); if (i == 0) A = B; if (i == T) B = A;
    const float fa = s->f0[(i ? i - 1 : 0) & 15], fb = s->f0[(i < T ? i : T - 1) & 15]; int n = 0;
    for (int half = i == 0; half < (i == T ? 1 : 2); half++) {
        const int fr = i - 1 + half, j0 = fr * HN_HOP + (half ? 0 : HN_HOP / 2); int last = (j0 + HN_HOP / 2 - 1 + (HN_HOP - ST) / 2) / ST; if (last > 4 * T - 1) last = 4 * T - 1; while (s->step <= last) noise_step(s, s->step++);
        const float m = env(s, fr)[HN_NOUT - 1], mg = 1.f / sqrtf(1.f + m * m / 2);
        for (int p = 0; p < HN_HOP / 2; p++) {
            const float r = (half * (HN_HOP / 2) + p + .5f) * (1.f / HN_HOP); s->cyc += (fa + (fb - fa) * r) * (1.f / HN_RATE); if (s->cyc >= 1.f) s->cyc -= 1.f;
            const float q = s->cyc * HN_FFT; const int k = (int)q; const float x = q - k, *a = A + k, *b = B + k, u = x * (x - 1), v = (x + 1) * (x - 2);
            const float w0 = u * (x - 2) * (-1 / 6.f), w1 = v * (x - 1) * .5f, w2 = v * x * -.5f, w3 = u * (x + 1) * (1 / 6.f);      /* cubic through 4 points */
            const float ha = w0 * a[0] + w1 * a[1] + w2 * a[2] + w3 * a[3], hb = w0 * b[0] + w1 * b[1] + w2 * b[2] + w3 * b[3];
            float *o = &s->ola[(j0 + p + (HN_HOP - ST) / 2) & 511]; out[n++] = ha + (hb - ha) * r + *o * (1 + m * cosc(s->cyc)) * mg; *o = 0;
        }
    }
    return n;
}
