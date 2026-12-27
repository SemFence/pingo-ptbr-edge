#include <math.h>
#include <string.h>
#include "hn.h"
#include "mac16.h"
#define PI 3.14159265358979f
#define NF 256          /* noise FFT */
#define ST (HN_HOP / 4) /* noise step */
#ifndef HN_GAUSS        /* unit-variance random number; uniform is enough, each sample adds hundreds of them */
#define HN_GAUSS(s)                                                                                                    \
    ((s)->rnd = (s)->rnd * 1664525u + 1013904223u, (float)(int32_t)(s)->rnd * (1.7320508f / 2147483648.f))
#endif
#define LG (HN_FFT / 2 * 8000 / (HN_RATE / 2) + 2) /* bins that the harmonics reach, up to 8 kHz */
#define NIN (3 * HN_FEATS)
#if (HN_C | HN_E | HN_HARM | HN_FEATS) & 3
#error "the integer rows need sizes that are multiples of 4"
#endif
static float TW[HN_FFT / 2 + 1][2], WIN[HN_HOP], HW[HN_FFT / 2 + 1], NW[NF / 2 + 1], ph_step, ph_top;
static uint8_t HI[HN_FFT / 2 + 1], NI[NF / 2 + 1], REV[HN_FFT / 2];
static int ready;
static int16_t PH[LG][HN_HARM] __attribute__((aligned(4))); /* phase of each bin for each band */
#define NW16 (HN_C * NIN + HN_BLOCKS * 2 * HN_C * HN_E + HN_NOUT * HN_C)
/* PINGO_WEIGHTS_IN_RAM: 0 reads the vocoder's weights straight from flash (saves RAM), 1 copies them to RAM (faster).
 * The sound is the same. */
#ifndef PINGO_WEIGHTS_IN_RAM
#ifdef ESP_PLATFORM
#define PINGO_WEIGHTS_IN_RAM 0
#else
#define PINGO_WEIGHTS_IN_RAM 1
#endif
#endif
#ifndef HN_ORDER8 /* weights exported in the plain order: they have to be copied */
#define HN_ORDER8 0
#endif
#if !PINGO_WEIGHTS_IN_RAM && !HN_ORDER8
#error "these weights cannot be read from flash: run para_flash.py on hn_weights.h, or set PINGO_WEIGHTS_IN_RAM=1"
#endif
#if !PINGO_WEIGHTS_IN_RAM
#undef HN_W8
#define HN_W8 1
#endif
#ifndef HN_W8
#define HN_W8                                                                                                          \
    (NW16 > 40000) /* large networks keep one byte per weight in RAM and open each row when it is used; small ones     \
                      keep two bytes, faster */
#endif
#if HN_W8
typedef int8_t wt;
#if PINGO_WEIGHTS_IN_RAM
static wt W16[NW16 + 4] __attribute__((aligned(4)));
#endif
#define row dot8
#else
typedef int16_t wt;
static wt W16[NW16 + 2] __attribute__((aligned(4)));
#define row dot16
#endif
static float mel(float f) { return 2595.f * log10f(1.f + f / 700.f); }
static void bands(int nb, int bins, float top, uint8_t *lo, float *w) {
    for (int i = 0; i < bins; i++) {
        float p = mel(i * (HN_RATE / 2.f) / (bins - 1)) / mel(top) * (nb - 1);
        if (p > nb - 1) p = nb - 1;
        int l = (int)p;
        if (l > nb - 2) l = nb - 2;
        lo[i] = (uint8_t)l;
        w[i] = p - l;
    }
}
/* complex FFT in place, n = 128 or 256; dir = -1 forward, +1 inverse (not scaled). Two radix-2 steps at a time */
static void cfft(float *x, int n, float dir) {
    const int sh = n == HN_FFT / 2 ? 0 : 1;
    for (int i = 0; i < n; i++) {
        const int j = REV[i] >> sh;
        if (i < j) {
            float *p = x + 2 * i, *q = x + 2 * j, a = p[0], c = p[1];
            p[0] = q[0];
            p[1] = q[1];
            q[0] = a;
            q[1] = c;
        }
    }
    int h = 1;
    if (sh) {
        for (float *a = x, *e = x + 2 * n; a < e; a += 4) {
            const float p = a[0], q = a[1], u = a[2], v = a[3];
            a[0] = p + u;
            a[1] = q + v;
            a[2] = p - u;
            a[3] = q - v;
        }
        h = 2;
    } else {
        for (float *a = x, *e = x + 2 * n; a < e; a += 8) {
            const float r0 = a[0] + a[2], i0 = a[1] + a[3], r1 = a[0] - a[2], i1 = a[1] - a[3], r2 = a[4] + a[6],
                        i2 = a[5] + a[7], r3 = dir * (a[4] - a[6]), i3 = dir * (a[5] - a[7]);
            a[0] = r0 + r2;
            a[1] = i0 + i2;
            a[4] = r0 - r2;
            a[5] = i0 - i2;
            a[2] = r1 - i3;
            a[3] = i1 + r3;
            a[6] = r1 + i3;
            a[7] = i1 - r3;
        }
        h = 4;
    }
    for (; h < n; h *= 4) {
        const int t = HN_FFT / (4 * h);
        for (float *g = x; g < x + 2 * n; g += 8 * h) {
            float *a = g, *b = g + 2 * h, *c = g + 4 * h, *d = g + 6 * h;
            const float *w = TW[0], *v = TW[0];
            for (int k = 0; k < h; k++, w += 2 * t, v += 4 * t, a += 2, b += 2, c += 2, d += 2) {
                const float vr = v[0], vi = dir * v[1], wr = w[0], wi = dir * w[1], br = b[0] * vr - b[1] * vi,
                            bi = b[0] * vi + b[1] * vr, dr = d[0] * vr - d[1] * vi, di = d[0] * vi + d[1] * vr;
                const float r0 = a[0] + br, i0 = a[1] + bi, r1 = a[0] - br, i1 = a[1] - bi, r2 = c[0] + dr,
                            i2 = c[1] + di, r3 = c[0] - dr, i3 = c[1] - di;
                const float pr = r2 * wr - i2 * wi, pi = r2 * wi + i2 * wr, qr = dir * (r3 * wr - i3 * wi),
                            qi = dir * (r3 * wi + i3 * wr);
                a[0] = r0 + pr;
                a[1] = i0 + pi;
                c[0] = r0 - pr;
                c[1] = i0 - pi;
                b[0] = r1 - qi;
                b[1] = i1 + qr;
                d[0] = r1 + qi;
                d[1] = i1 - qr;
            }
        }
    }
}
/* spectrum (n/2+1 complex) -> n real samples, times n; in place */
static void irfft(float *x, int n) {
    const int h = n / 2, t = HN_FFT / n;
    float d = x[0], e = x[n];
    x[0] = d + e;
    x[1] = d - e;
    for (int k = 1; k <= h / 2; k++) {
        float *a = x + 2 * k, *b = x + 2 * (h - k), er = a[0] + b[0], ei = a[1] - b[1], dr = a[0] - b[0],
              di = a[1] + b[1], c = TW[k * t][0], s = TW[k * t][1], or_ = dr * c - di * s, oi = dr * s + di * c;
        a[0] = er - oi;
        a[1] = ei + or_;
        b[0] = er + oi;
        b[1] = -ei + or_;
    }
    cfft(x, h, 1.f);
}
/* n real samples -> spectrum; in place. Only used to make the phase table */
static void rfft(float *x, int n) {
    const int h = n / 2, t = HN_FFT / n;
    cfft(x, h, -1.f);
    float d = x[0], e = x[1];
    x[0] = d + e;
    x[1] = 0;
    x[n] = d - e;
    x[n + 1] = 0;
    for (int k = 1; k <= h / 2; k++) {
        float *a = x + 2 * k, *b = x + 2 * (h - k), er = a[0] + b[0], ei = a[1] - b[1], or_ = a[1] + b[1],
              oi = b[0] - a[0], c = TW[k * t][0], s = -TW[k * t][1], pr = or_ * c - oi * s, pi = or_ * s + oi * c;
        a[0] = .5f * (er + pr);
        a[1] = .5f * (ei + pi);
        b[0] = .5f * (er - pr);
        b[1] = .5f * (pi - ei);
    }
}
/* the minimum phase that goes with the envelope of one band alone; the phase of a whole envelope is their weighted sum
 */
static void band_phase(int b, float *x) {
    const int M = HN_FFT / 2;
    for (int i = 0; i <= M; i++) {
        x[2 * i] = (HI[i] == b ? 1 - HW[i] : HI[i] + 1 == b ? HW[i] : 0) * (1.f / HN_FFT);
        x[2 * i + 1] = 0;
    }
    irfft(x, HN_FFT);
    for (int i = 1; i < M; i++) x[i] *= 2;
    memset(x + M + 1, 0, (M + 1) * sizeof *x);
    rfft(x, HN_FFT);
}
#if PINGO_WEIGHTS_IN_RAM
static wt *unpack(wt *o, const int8_t *w, int n) {
#if HN_W8 != HN_ORDER8
    for (int i = 0; i < n; i += 4) {
        o[i] = w[i];
        o[i + 2] = w[i + 1];
        o[i + 1] = w[i + 2];
        o[i + 3] = w[i + 3];
    } /* between the plain order and the one of dot8; the same swap goes both ways */
#else
    for (int i = 0; i < n; i++) o[i] = w[i];
#endif
    return o + n;
}
#endif
static void tables(float *x) { /* x: HN_FFT + 2 floats to work in */
    for (int i = 0; i <= HN_FFT / 2; i++) {
        TW[i][0] = cosf(2 * PI * i / HN_FFT);
        TW[i][1] = sinf(2 * PI * i / HN_FFT);
    }
    for (int i = 1; i < HN_FFT / 2; i++) REV[i] = (uint8_t)(REV[i >> 1] >> 1 | (i & 1 ? HN_FFT / 4 : 0));
    for (int i = 0; i < HN_HOP; i++) WIN[i] = (0.5f - 0.5f * cosf(2 * PI * i / HN_HOP)) * (8.f / NF);
    bands(HN_HARM, HN_FFT / 2 + 1, 8000.f, HI, HW);
    bands(HN_NOISE, NF / 2 + 1, HN_RATE / 2.f, NI, NW);
    float m = 0;
    for (int b = 0; b < HN_HARM; b++) {
        band_phase(b, x);
        for (int l = 0; l < LG; l++) {
            const float a = fabsf(x[2 * l + 1]);
            if (a > m) m = a;
        }
    }
    ph_step = m / 32000.f;
    for (int b = 0; b < HN_HARM; b++) {
        band_phase(b, x);
        for (int l = 0; l < LG; l++) PH[l][b] = (int16_t)lrintf(x[2 * l + 1] / ph_step);
    }
    long big = 1;
    for (int l = 0; l < LG; l++) {
        long a = 0;
        for (int b = 0; b < HN_HARM; b++) a += PH[l][b] < 0 ? -PH[l][b] : PH[l][b];
        if (a > big) big = a;
    }
    ph_top = 2.1e9f / big;
    if (ph_top > 32000.f) ph_top = 32000.f; /* a row of products always fits 32 bits */
#if PINGO_WEIGHTS_IN_RAM
    wt *o = unpack(W16, hn_inp_w, HN_C * NIN);
    for (int l = 0; l < HN_BLOCKS; l++) {
        o = unpack(o, HN_B[l].up, HN_C * HN_E);
        o = unpack(o, HN_B[l].down, HN_C * HN_E);
    }
    unpack(o, hn_out_w, HN_NOUT * HN_C);
#endif
    ready = 1;
}
#if !PINGO_WEIGHTS_IN_RAM
#define P_INP hn_inp_w
#define P_UP(l) HN_B[l].up
#define P_DOWN(l) HN_B[l].down
#define P_OUT hn_out_w
#else
#define P_INP W16
#define P_UP(l) (W16 + HN_C * NIN + (l) * 2 * HN_C * HN_E)
#define P_DOWN(l) (P_UP(l) + HN_C * HN_E)
#define P_OUT (W16 + HN_C * NIN + HN_BLOCKS * 2 * HN_C * HN_E)
#endif
#define TOP 32000.f
/* output of layer l at frame t; pulls what it needs from the layer below. Frames outside the sentence are zero. */
static void layer(hn_state *s, int l, int t, float *y) {
    const int K = l ? HN_KERNEL : 3, P = K / 2, W = l ? HN_C : HN_FEATS;
    float *ring = l ? s->r[l - 1][0] : s->r0[0];
    while (s->in[l] <= t + P) {
        int i = s->in[l]++;
        float *x = ring + (i % K) * W;
        if (i >= s->T)
            memset(x, 0, W * sizeof *x);
        else if (l)
            layer(s, l - 1, i, x);
        else {
            s->get(s->user, x);
            float p = x[18];
            p = p < -1.49f ? -1.49f : p > 1.5f ? 1.5f : p;
            s->f0[i & 15] = 62.5f * exp2f(p + 1.5f);
            for (int j = 0; j < W; j++) x[j] = (x[j] - f16(hn_mean[j])) * f16(hn_istd[j]);
        }
    }
    int16_t q[NIN > HN_E ? NIN + 2 : HN_E + 2] __attribute__((aligned(4)));
    if (!l) {
        float f[NIN];
        for (int k = 0; k < 3; k++) memcpy(f + k * W, ring + ((t + k + 2) % 3) * W, W * sizeof *f);
        const float g = quant(f, q, NIN, TOP);
        for (int c = 0; c < HN_C; c++)
            y[c] = (float)row(P_INP + c * NIN, q, NIN) * (g * f16(hn_inp_s[c])) + f16(hn_inp_b[c]);
        return;
    }
    const hn_block *b = &HN_B[l - 1];
    const wt *up = P_UP(l - 1), *down = P_DOWN(l - 1);
    float d[HN_C], u[HN_E];
    const float *x0 = ring + (t % K) * W, *x[HN_KERNEL];
    for (int k = 0; k < K; k++) x[k] = ring + ((t + k + K - P) % K) * W;
    for (int c = 0; c < W; c++) {
        float a = 0;
        for (int k = 0; k < K; k++) a += b->dw[c * K + k] * x[k][c];
        d[c] = a * f16(b->dw_s[c]) + f16(b->dw_b[c]);
    }
    float g = quant(d, q, W, TOP);
    for (int e = 0; e < HN_E; e++) {
        float a = (float)row(up + e * W, q, W) * (g * f16(b->up_s[e])) + f16(b->up_b[e]);
        u[e] = a > 0 ? a : 0;
    }
    g = quant(u, q, HN_E, TOP);
    for (int c = 0; c < W; c++)
        y[c] = x0[c] +
               f16(b->scale[c]) * ((float)row(down + c * HN_E, q, HN_E) * (g * f16(b->down_s[c])) + f16(b->down_b[c]));
}
static float clip(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
/* envelopes of frame t (kept for t-1, t, t+1) */
static float *env(hn_state *s, int t) {
    while (s->env_n <= t) {
        float x[HN_C], *o = s->env[s->env_n % 3];
        layer(s, HN_BLOCKS, s->env_n++, x);
        for (int c = 0; c < HN_C; c++)
            if (x[c] < 0) x[c] = 0;
        int16_t q[HN_C + 2] __attribute__((aligned(4)));
        const wt *w = P_OUT;
        const float g = quant(x, q, HN_C, TOP);
        for (int i = 0; i < HN_NOUT; i++) {
            float v = (float)row(w + i * HN_C, q, HN_C) * (g * f16(hn_out_s[i])) + f16(hn_out_b[i]);
            o[i] = i < HN_HARM              ? clip(3 * v - 5, -14, 3)
                   : i < HN_HARM + HN_NOISE ? clip(3 * v - 6, -14, 3)
                   : i < HN_NOUT - 1        ? clip(v, -3, 3)
                                            : 1.f / (1.f + expf(-v));
        }
    }
    return s->env[t % 3];
}
/* cos of an angle in turns, 0 to 1, from the FFT table */
static inline float cos01(float c) {
    float p = (c > .5f ? 1.f - c : c) * HN_FFT;
    int i = (int)p;
    return TW[i][0] + (TW[i + 1 > HN_FFT / 2 ? i : i + 1][0] - TW[i][0]) * (p - i);
}
static inline float turn(float c) {
    c -= (int)c;
    return c < 0 ? c + 1.f : c;
} /* any angle -> 0 to 1 */
/* e^x, relative error below 1e-4 */
static inline float fexp(float x) {
    float t = x * 1.44269504f + 127.f;
    int i = (int)t;
    float f = t - i;
    union {
        int32_t i;
        float f;
    } u;
    u.i = i << 23;
    return u.f *
           (1.f + f * (0.69315168f + f * (0.24015361f + f * (0.05582631f + f * (0.00898934f + f * 0.00187757f)))));
}
/* one period of the voice at the centre of frame t: all pitch harmonics (envelope + its minimum phase), summed by one
 * inverse FFT */
static void period(hn_state *s, int t, float *y) {
    const float *e = env(s, t), f0 = s->f0[t & 15], df = f0 * (HN_FFT / (float)HN_RATE);
    float *X = s->fft, c0[HN_HARM], mean = 0, pa = 0, pb = 0;
    int16_t q[HN_HARM + 2] __attribute__((aligned(4)));
    int at = -2;
    for (int i = 0; i < HN_HARM; i++) mean += e[i];
    for (int i = 0; i < HN_HARM; i++)
        c0[i] = e[i] - mean * (1.f / HN_HARM); /* the level does not change the phase; smaller numbers, finer steps */
    const float g = quant(c0, q, HN_HARM, ph_top) * ph_step;
    memset(X, 0, (HN_FFT + 2) * sizeof *X);
    for (int k = 0; k < HN_PARTIALS; k++) {
        const float hz = f0 * (k + 1), p = df * (k + 1);
        if (hz >= 8000.f) break;
        const int l = (int)p;
        const float w = p - l;
        if (l != at) {
            pa = l == at + 1 ? pb : (float)dot16(PH[l], q, HN_HARM) * g;
            pb = (float)dot16(PH[l + 1], q, HN_HARM) * g;
            at = l;
        }
        const float *a0 = e + HI[l], *a1 = e + HI[l + 1], la = a0[0] + HW[l] * (a0[1] - a0[0]),
                    lb = a1[0] + HW[l + 1] * (a1[1] - a1[0]);
        float a = fexp(la + w * (lb - la)) * .5f;
        if (hz > 7500.f) a *= (8000.f - hz) * (1 / 500.f);
        const float c = turn((pa + w * (pb - pa) + f16(hn_phase[k])) * (.5f / PI));
        X[2 * k + 2] = a * cos01(c);
        X[2 * k + 3] = a * cos01(c < .25f ? c + .75f : c - .25f);
    }
    irfft(X, HN_FFT);
    y[0] = X[HN_FFT - 1];
    memcpy(y + 1, X, HN_FFT * sizeof *y);
    y[HN_FFT + 1] = X[0];
    y[HN_FFT + 2] = X[1]; /* guard points for the interpolation */
}
static void noise_step(hn_state *s, int q) { /* 10 ms of shaped noise, one every 2.5 ms */
    int t = (q + 2) / 4 - 1;
    float w = (q + .5f) / 4 - .5f - t;
    int a = t < 0 ? 0 : t, b = t + 1 < s->T ? t + 1 : s->T - 1;
    const float *eb = env(s, b) + HN_HARM, *ea = env(s, a) + HN_HARM, g = env(s, q / 4)[HN_HARM + HN_NOISE + q % 4];
    float n[HN_NOISE], *x = s->fft;
    for (int i = 0; i < HN_NOISE; i++) n[i] = ea[i] + w * (eb[i] - ea[i]) + g;
    for (int i = 0; i <= NF / 2; i++) {
        const float *m = n + NI[i], v = fexp(m[0] + NW[i] * (m[1] - m[0]));
        x[2 * i] = v * HN_GAUSS(s);
        x[2 * i + 1] = v * HN_GAUSS(s);
    }
    irfft(x, NF);
    int i = (HN_HOP - ST) / 2 - q * ST;
    if (i < 0) i = 0; /* nothing before the first sample */
    while (i < HN_HOP) {
        const int at = (q * ST + i) & 511;
        int m = HN_HOP - i;
        if (m > 512 - at) m = 512 - at;
        float *o = s->ola + at;
        const float *v = x + i, *z = WIN + i;
        for (int j = 0; j < m; j++) o[j] += v[j] * z[j];
        i += m;
    }
}
void hn_init(hn_state *s, int T, hn_feats get, void *user) {
    if (!ready) tables(s->fft);
    memset(s, 0, sizeof *s);
    s->T = T;
    s->get = get;
    s->user = user;
    s->rnd = 1;
}
int hn_next(hn_state *s, float *out) { /* from the centre of frame i-1 to the centre of frame i */
    const int T = s->T, i = s->seg;
    if (T <= 0 || i > T) return 0;
    s->seg++;
    float *A = s->tab[(i + 1) & 1], *B = s->tab[i & 1];
    if (i < T) period(s, i, B);
    if (i == 0) A = B;
    if (i == T) B = A;
    const float fa = s->f0[(i ? i - 1 : 0) & 15], fb = s->f0[(i < T ? i : T - 1) & 15];
    int n = 0;
    for (int half = i == 0; half < (i == T ? 1 : 2); half++) {
        const int fr = i - 1 + half, j0 = fr * HN_HOP + (half ? 0 : HN_HOP / 2);
        int last = (j0 + HN_HOP / 2 - 1 + (HN_HOP - ST) / 2) / ST;
        if (last > 4 * T - 1) last = 4 * T - 1;
        while (s->step <= last) noise_step(s, s->step++);
        const float m = env(s, fr)[HN_NOUT - 1], mg = 1.f / sqrtf(1.f + m * m / 2);
        float cyc = s->cyc, r = (half * (HN_HOP / 2) + .5f) * (1.f / HN_HOP);
        const float df = (fb - fa) * (1.f / HN_RATE), f0 = fa * (1.f / HN_RATE), am = m * mg;
        for (int p = 0, at = (j0 + (HN_HOP - ST) / 2) & 511; p < HN_HOP / 2;
             p++, r += 1.f / HN_HOP, at = (at + 1) & 511) {
            cyc += f0 + df * r;
            if (cyc >= 1.f) cyc -= 1.f;
            const float q = cyc * HN_FFT;
            const int k = (int)q;
            const float x = q - k, *a = A + k, *b = B + k, u = x * (x - 1), v = (x + 1) * (x - 2);
            const float w0 = u * (x - 2) * (-1 / 6.f), w1 = v * (x - 1) * .5f, w2 = v * x * -.5f,
                        w3 = u * (x + 1) * (1 / 6.f); /* cubic through 4 points */
            const float ha = w0 * a[0] + w1 * a[1] + w2 * a[2] + w3 * a[3],
                        hb = w0 * b[0] + w1 * b[1] + w2 * b[2] + w3 * b[3];
            float *o = &s->ola[at];
            out[n++] = ha + (hb - ha) * r + *o * (mg + am * cos01(cyc));
            *o = 0;
        }
        s->cyc = cyc;
    }
    return n;
}
