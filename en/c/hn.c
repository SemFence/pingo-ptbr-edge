#include "vec.h"
#include "hn.h"
#define PI 3.14159265358979f
#define NF 256
#define ST (HN_HOP / 4)
#define M (HN_FFT / 2)
#define C8 UP8(HN_C)
#define E8 UP8(HN_E)
static struct {
    mat16 inp, up[HN_BLOCKS], down[HN_BLOCKS], out;
    float mean[HN_FEATS], istd[HN_FEATS], ib[C8], dw[HN_BLOCKS][HN_KERNEL][C8], db[HN_BLOCKS][C8], ub[HN_BLOCKS][E8],
        nb[HN_BLOCKS][C8], ob[UP8(HN_NOUT)], ph[HN_PARTIALS + 8];
} W;
static float COS[M + 2], WIN[HN_HOP], HW[M + 1], NW[NF / 2 + 1];
static int HI[M + 1], NI[NF / 2 + 1];
static int ready;
/* ---- FFT: Stockham radix 4, real and imaginary parts apart, inverse direction (e^{+i}), n = 128 or 256 ---- */
typedef struct {
    int n, t;
    float w[4][3][2][64];
    float c[256], s[256];
} plan;
static plan P128, P256;
static void plan_make(plan *p, int n) {
    p->n = n;
    int l = 0;
    for (int m = n; m >= 4; m /= 4, l++)
        for (int k = 0; k < m / 4; k++)
            for (int j = 0; j < 3; j++) {
                double a = 2 * M_PI * k * (j + 1) / m;
                p->w[l][j][0][k] = (float)cos(a);
                p->w[l][j][1][k] = (float)sin(a);
            }
    for (int k = 0; k < n; k++) {
        p->c[k] = (float)cos(M_PI * k / n);
        p->s[k] = (float)sin(M_PI * k / n);
    }
}
#define FLY(ar, ai, br, bi, cr, ci, dr, di, S1, S2, S3, W1R, W1I, W2R, W2I, W3R, W3I)                                  \
    do {                                                                                                               \
        const float pr = ar + cr, pi = ai + ci, mr = ar - cr, mi = ai - ci, qr = br + dr, qi = bi + di, jr = di - bi,  \
                    ji = br - dr;                                                                                      \
        S1##0r = pr + qr;                                                                                              \
        S1##0i = pi + qi;                                                                                              \
        const float x1r = mr + jr, x1i = mi + ji, x2r = pr - qr, x2i = pi - qi, x3r = mr - jr, x3i = mi - ji;          \
        S1##1r = x1r * W1R - x1i * W1I;                                                                                \
        S1##1i = x1r * W1I + x1i * W1R;                                                                                \
        S1##2r = x2r * W2R - x2i * W2I;                                                                                \
        S1##2i = x2r * W2I + x2i * W2R;                                                                                \
        S1##3r = x3r * W3R - x3i * W3I;                                                                                \
        S1##3i = x3r * W3I + x3i * W3R;                                                                                \
    } while (0)
static inline
    __attribute__((always_inline)) void pass(const float *restrict xr, const float *restrict xi, float *restrict yr,
                                             float *restrict yi, int n, int s, const float w[3][2][64]) {
    const int q = n / 4;
    if (s == 1) {
        for (int p = 0; p < q; p++) {
            float o0r, o0i, o1r, o1i, o2r, o2i, o3r, o3i;
            FLY(xr[p], xi[p], xr[p + q], xi[p + q], xr[p + 2 * q], xi[p + 2 * q], xr[p + 3 * q], xi[p + 3 * q], o, , ,
                w[0][0][p], w[0][1][p], w[1][0][p], w[1][1][p], w[2][0][p], w[2][1][p]);
            yr[4 * p] = o0r;
            yr[4 * p + 1] = o1r;
            yr[4 * p + 2] = o2r;
            yr[4 * p + 3] = o3r;
            yi[4 * p] = o0i;
            yi[4 * p + 1] = o1i;
            yi[4 * p + 2] = o2i;
            yi[4 * p + 3] = o3i;
        }
        return;
    }
    for (int p = 0; p < q; p++) {
        const float *ar = xr + s * p, *ai = xi + s * p;
        float *br = yr + 4 * s * p, *bi = yi + 4 * s * p;
        const float a = w[0][0][p], b = w[0][1][p], c = w[1][0][p], d = w[1][1][p], e = w[2][0][p], f = w[2][1][p];
        const int h = s * q;
        for (int i = 0; i < s; i++) {
            float o0r, o0i, o1r, o1i, o2r, o2i, o3r, o3i;
            FLY(ar[i], ai[i], ar[i + h], ai[i + h], ar[i + 2 * h], ai[i + 2 * h], ar[i + 3 * h], ai[i + 3 * h], o, , ,
                a, b, c, d, e, f);
            br[i] = o0r;
            br[i + s] = o1r;
            br[i + 2 * s] = o2r;
            br[i + 3 * s] = o3r;
            bi[i] = o0i;
            bi[i + s] = o1i;
            bi[i + 2 * s] = o2i;
            bi[i + 3 * s] = o3i;
        }
    }
}
/* in: xr, xi (destroyed); out: yr, yi */
static void fft128(float *xr, float *xi, float *yr, float *yi) {
    const plan *p = &P128;
    pass(xr, xi, yr, yi, 128, 1, p->w[0]);
    pass(yr, yi, xr, xi, 32, 4, p->w[1]);
    pass(xr, xi, yr, yi, 8, 16, p->w[2]);
    for (int i = 0; i < 64; i++) {
        float a = yr[i], b = yr[i + 64], c = yi[i], d = yi[i + 64];
        yr[i] = a + b;
        yr[i + 64] = a - b;
        yi[i] = c + d;
        yi[i + 64] = c - d;
    }
}
static void fft256(float *xr, float *xi, float *yr, float *yi) {
    const plan *p = &P256;
    float zr[256] __attribute__((aligned(32))), zi[256] __attribute__((aligned(32)));
    pass(xr, xi, zr, zi, 256, 1, p->w[0]);
    pass(zr, zi, xr, xi, 64, 4, p->w[1]);
    pass(xr, xi, zr, zi, 16, 16, p->w[2]);
    pass(zr, zi, yr, yi, 4, 64, p->w[3]);
}
/* half spectrum (h+1 bins) -> 2h real samples, not scaled: even samples in yr, odd ones in yi */
#define IRFFT(NAME, h, P, F)                                                                                           \
    static void NAME(const float *restrict Xr, const float *restrict Xi, float *yr, float *yi) {                       \
        float zr[h] __attribute__((aligned(32))), zi[h] __attribute__((aligned(32)));                                  \
        for (int k = 0; k < h; k++) {                                                                                  \
            const float er = Xr[k] + Xr[h - k], ei = Xi[k] - Xi[h - k], dr = Xr[k] - Xr[h - k],                        \
                        di = Xi[k] + Xi[h - k], c = P.c[k], s = P.s[k];                                                \
            zr[k] = er - (dr * s + di * c);                                                                            \
            zi[k] = ei + dr * c - di * s;                                                                              \
        }                                                                                                              \
        F(zr, zi, yr, yi);                                                                                             \
    }
IRFFT(irfft256, 128, P128, fft128)
IRFFT(irfft512, 256, P256, fft256)
/* ---- set-up ---- */
static float mel(float f) { return 2595.f * log10f(1.f + f / 700.f); }
static void bands(int nb, int bins, float top, int *lo, float *w) {
    for (int i = 0; i < bins; i++) {
        float p = mel(i * (HN_RATE / 2.f) / (bins - 1)) / mel(top) * (nb - 1);
        if (p > nb - 1) p = nb - 1;
        int l = (int)p;
        if (l > nb - 2) l = nb - 2;
        lo[i] = l;
        w[i] = p - l;
    }
}
void hn_open(void) {
    if (ready) return;
    for (int i = 0; i <= M + 1; i++) COS[i] = cosf(2 * PI * i / HN_FFT);
    for (int i = 0; i < HN_HOP; i++) WIN[i] = 8.f / NF * (0.5f - 0.5f * cosf(2 * PI * i / HN_HOP));
    bands(HN_HARM, M + 1, 8000.f, HI, HW);
    bands(HN_NOISE, NF / 2 + 1, HN_RATE / 2.f, NI, NW);
    plan_make(&P128, 128);
    plan_make(&P256, 256);
    for (int i = 0; i < HN_FEATS; i++) {
        W.mean[i] = f16(hn_mean[i]);
        W.istd[i] = f16(hn_istd[i]);
    }
    mat t;
    MAT(t, HN_C, 3 * HN_FEATS, hn_inp_w[(r * 3 + c / HN_FEATS) * HN_FEATS + c % HN_FEATS] * f16(hn_inp_s[r]));
    encolhe(&W.inp, &t);
    MAT(t, HN_NOUT, HN_C, hn_out_w[r * HN_C + c] * f16(hn_out_s[r]));
    encolhe(&W.out, &t);
    for (int i = 0; i < HN_C; i++) W.ib[i] = f16(hn_inp_b[i]);
    for (int i = 0; i < HN_NOUT; i++) W.ob[i] = f16(hn_out_b[i]);
    for (int i = 0; i < HN_PARTIALS; i++) W.ph[i] = f16(hn_phase[i]);
    for (int l = 0; l < HN_BLOCKS; l++) {
        const hn_block *b = &HN_B[l];
        MAT(t, HN_E, HN_C, b->up[r * HN_C + c] * f16(b->up_s[r]));
        encolhe(&W.up[l], &t);
        MAT(t, HN_C, HN_E, b->down[r * HN_E + c] * f16(b->down_s[r]) * f16(b->scale[r]));
        encolhe(&W.down[l], &t);
        for (int c = 0; c < HN_C; c++) {
            for (int k = 0; k < HN_KERNEL; k++) W.dw[l][k][c] = b->dw[c * HN_KERNEL + k] * f16(b->dw_s[c]);
            W.db[l][c] = f16(b->dw_b[c]);
            W.nb[l][c] = f16(b->down_b[c]) * f16(b->scale[c]);
        }
        for (int e = 0; e < HN_E; e++) W.ub[l][e] = f16(b->up_b[e]);
    }
    ready = 1;
}
/* ---- network: each layer pulls the frames it needs from the one below ---- */
static void layer(hn_state *s, int l, int t, float *y) {
    const int K = l ? HN_KERNEL : 3, H = K / 2;
    while (s->in[l] <= t + H) {
        const int i = s->in[l]++;
        float *x = l ? s->r[l - 1][i % K] : s->r0[i % K];
        if (i >= s->T)
            memset(x, 0, (l ? HN_C : HN_FEATS) * sizeof *x);
        else if (l)
            layer(s, l - 1, i, x);
        else {
            float g[HN_FEATS + 8];
            s->get(s->user, g);
            float p = g[18];
            p = p < -1.49f ? -1.49f : p > 1.5f ? 1.5f : p;
            s->f0[i & 15] = 62.5f * exp2f(p + 1.5f);
            for (int j = 0; j < HN_FEATS; j++) x[j] = (g[j] - W.mean[j]) * W.istd[j];
        }
    }
    if (!l) {
        float x[3 * HN_FEATS], o[C8];
        for (int k = 0; k < 3; k++) memcpy(x + k * HN_FEATS, s->r0[(t + k + 2) % 3], HN_FEATS * sizeof *x);
        mul0(&W.inp, x, o);
        for (int c = 0; c < HN_C; c++) y[c] = o[c] + W.ib[c];
        return;
    }
    l--;
    float d[C8], u[E8], o[C8];
    const float *x0 = s->r[l][t % K];
    for (int c = 0; c < HN_C; c++) d[c] = W.db[l][c];
    for (int k = 0; k < K; k++) {
        const float *x = s->r[l][(t + k + K - H) % K], *w = W.dw[l][k];
        for (int c = 0; c < HN_C; c++) d[c] += w[c] * x[c];
    }
    mul0(&W.up[l], d, u);
    for (int e = 0; e < HN_E; e++) {
        float a = u[e] + W.ub[l][e];
        u[e] = a > 0 ? a : 0;
    }
    mul0(&W.down[l], u, o);
    for (int c = 0; c < HN_C; c++) y[c] = x0[c] + o[c] + W.nb[l][c];
}
static inline float clip(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static float *env(hn_state *s, int t) {
    while (s->env_n <= t) {
        float x[C8], *o = s->env[s->env_n % 3];
        layer(s, HN_BLOCKS, s->env_n++, x);
        for (int c = 0; c < HN_C; c++) x[c] = x[c] > 0 ? x[c] : 0;
        mul0(&W.out, x, o);
        for (int i = 0; i < HN_NOUT; i++) o[i] += W.ob[i];
        for (int i = 0; i < HN_HARM; i++) o[i] = clip(3 * o[i] - 5, -14, 3);
        for (int i = HN_HARM; i < HN_HARM + HN_NOISE; i++) o[i] = clip(3 * o[i] - 6, -14, 3);
        for (int i = HN_HARM + HN_NOISE; i < HN_NOUT - 1; i++) o[i] = clip(o[i], -3, 3);
        o[HN_NOUT - 1] = 1.f / (1.f + expf(-o[HN_NOUT - 1]));
    }
    return s->env[t % 3];
}
/* cos(2 pi c), error below 1e-5, no table, so loops of it become vectors */
static inline float cosc(float c) {
    c -= floorf(c + .5f);
    float a = fabsf(c) - .25f, x = a * (2 * PI), z = x * x;
    return -x * (1.f + z * (-1.6666654611e-1f + z * (8.3321608736e-3f + z * (-1.9515295891e-4f))));
}
static void period(hn_state *s, int t, float *y) {
    const float *e = env(s, t), f0 = s->f0[t & 15];
    float ln[M + 8], zero[M + 1], a[M], b[M], X[M + 8], Y[M + 8];
    for (int i = 0; i <= M; i++) {
        ln[i] = e[HI[i]] + HW[i] * (e[HI[i] + 1] - e[HI[i]]);
        zero[i] = 0;
    }
    irfft512(ln, zero, a, b); /* cepstrum c[2i] = a[i], c[2i+1] = b[i]; keep the causal half, twice */
    const float g = 2.f / HN_FFT;
    for (int i = 0; i < M / 2; i++) {
        a[i] *= g;
        b[i] *= g;
    }
    a[0] *= .5f;
    for (int i = M / 2; i < M; i++) a[i] = b[i] = 0;
    a[M / 2] = 0;
    /* imaginary part of its forward transform: the same inverse FFT on the conjugate, then split into even and odd
     * halves */
    float zr[M], zi[M], im[M + 8];
    for (int i = 0; i < M; i++) b[i] = -b[i];
    fft256(a, b, zr, zi); /* conj(Z) = zr + i zi */
    im[0] = im[M] = 0;
    for (int k = 1; k < M; k++) {
        const float Zr = zr[k], Zi = -zi[k], Yr = zr[M - k], Yi = -zi[M - k], ei = Zi - Yi, or_ = Zi + Yi, oi = Yr - Zr;
        im[k] = .5f * (ei + oi * P256.c[k] - or_ * P256.s[k]);
    }
    int K = (int)(8000.f / f0);
    if (K * f0 >= 8000.f) K--;
    if (K > HN_PARTIALS) K = HN_PARTIALS;
    memset(X, 0, sizeof X);
    memset(Y, 0, sizeof Y);
    for (int k = 0; k < K; k++) {
        const float hz = f0 * (k + 1), p = hz * (M / (HN_RATE / 2.f));
        const int l = (int)p;
        const float w = p - l, top = (8000.f - hz) * (1 / 500.f),
                    amp = fexp(ln[l] + w * (ln[l + 1] - ln[l])) * .5f * (top < 1.f ? top : 1.f),
                    c = (im[l] + w * (im[l + 1] - im[l]) + W.ph[k]) * (.5f / PI);
        X[k + 1] = amp * cosc(c);
        Y[k + 1] = amp * cosc(c - .25f);
    }
    irfft512(X, Y, a, b);
    for (int i = 0; i < M; i++) {
        y[2 * i + 1] = a[i];
        y[2 * i + 2] = b[i];
    }
    y[0] = y[HN_FFT];
    y[HN_FFT + 1] = y[1];
    y[HN_FFT + 2] = y[2];
}
static uint32_t RA[8], RC[8];
static void noise_step(hn_state *s, int q) {
    enum { B = NF / 2 + 1 };
    const int t = (q + 2) / 4 - 1;
    const float w = (q + .5f) / 4 - .5f - t;
    const int a = t < 0 ? 0 : t, b = t + 1 < s->T ? t + 1 : s->T - 1;
    const float *eb = env(s, b) + HN_HARM, *ea = env(s, a) + HN_HARM, g = env(s, q / 4)[HN_HARM + HN_NOISE + q % 4];
    float n[HN_NOISE];
    if (!RA[0]) {
        uint32_t A = 1, C = 0;
        for (int i = 0; i < 8; i++) {
            A *= 1664525u;
            C = C * 1664525u + 1013904223u;
            RA[i] = A;
            RC[i] = C;
        }
    }
    for (int i = 0; i < HN_NOISE; i++) n[i] = ea[i] + w * (eb[i] - ea[i]) + g;
    float r[2 * B + 8], X[B], Y[B], re[NF / 2], im[NF / 2];
    uint32_t c = s->rnd;
    for (int i = 0; i < 2 * B; i += 8) {
        uint32_t v[8];
        for (int j = 0; j < 8; j++) v[j] = c * RA[j] + RC[j];
        for (int j = 0; j < 8; j++) r[i + j] = (float)(int32_t)v[j] * (1.7320508f / 2147483648.f);
        if (i + 8 >= 2 * B)
            c = v[2 * B - i - 1];
        else
            c = v[7];
    }
    s->rnd = c;
    for (int i = 0; i < B; i++) {
        const float v = fexp(n[NI[i]] + NW[i] * (n[NI[i] + 1] - n[NI[i]]));
        X[i] = v * r[2 * i];
        Y[i] = v * r[2 * i + 1];
    }
    irfft256(X, Y, re, im);
    float z[HN_HOP];
    for (int i = 0; i < HN_HOP / 2; i++) {
        z[2 * i] = re[i] * WIN[2 * i];
        z[2 * i + 1] = im[i] * WIN[2 * i + 1];
    }
    const int p = (q * ST) & 511, skip = q * ST < (HN_HOP - ST) / 2 ? (HN_HOP - ST) / 2 - q * ST : 0,
              m = 512 - p < HN_HOP ? 512 - p : HN_HOP;
    for (int i = skip; i < m; i++) s->ola[p + i] += z[i];
    for (int i = m > skip ? m : skip; i < HN_HOP; i++) s->ola[(p + i) & 511] += z[i];
}
void hn_init(hn_state *s, int T, hn_feats get, void *user) {
    hn_open();
    memset(s, 0, sizeof *s);
    s->T = T;
    s->get = get;
    s->user = user;
    s->rnd = 1;
}
int hn_next(hn_state *s, float *out) {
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
        const float m = env(s, fr)[HN_NOUT - 1], mg = 1.f / sqrtf(1.f + m * m / 2), r0 = half * .5f + .5f / HN_HOP,
                    dr = 1.f / HN_HOP, f1 = fa / HN_RATE, f2 = (fb - fa) / HN_RATE, cy = s->cyc;
        float N[HN_HOP / 2];
        for (int p = 0; p < HN_HOP / 2; p++) {
            float *o = &s->ola[(j0 + p + (HN_HOP - ST) / 2) & 511];
            N[p] = *o;
            *o = 0;
        }
        for (int p = 0; p < HN_HOP / 2; p++) { /* the phase after p+1 samples has a closed form */
            const float r = r0 + p * dr, k1 = p + 1, c0 = cy + k1 * (f1 + f2 * r0) + f2 * dr * .5f * k1 * p,
                        c = c0 - floorf(c0), q = c * HN_FFT;
            int k = (int)q;
            k = k > HN_FFT - 1 ? HN_FFT - 1 : k;
            const float x = q - k, u = x * (x - 1), v = (x + 1) * (x - 2);
            const float w0 = u * (x - 2) * (-1 / 6.f), w1 = v * (x - 1) * .5f, w2 = v * x * -.5f,
                        w3 = u * (x + 1) * (1 / 6.f);
            const float ha = w0 * A[k] + w1 * A[k + 1] + w2 * A[k + 2] + w3 * A[k + 3],
                        hb = w0 * B[k] + w1 * B[k + 1] + w2 * B[k + 2] + w3 * B[k + 3];
            out[n + p] = ha + (hb - ha) * r + N[p] * (1 + m * cosc(c)) * mg;
        }
        {
            const float k1 = HN_HOP / 2, c0 = cy + k1 * (f1 + f2 * r0) + f2 * dr * .5f * k1 * (k1 - 1);
            s->cyc = c0 - floorf(c0);
        }
        n += HN_HOP / 2;
    }
    return n;
}
