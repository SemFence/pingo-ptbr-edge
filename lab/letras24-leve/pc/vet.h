/* small vector helpers for the PC engine (GCC/Clang vector types: AVX2, SSE or NEON, whatever -march gives) */
#pragma once
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef float v8 __attribute__((vector_size(32)));
typedef float v8u __attribute__((vector_size(32), aligned(4)));
#define UP8(n) (((n) + 7) & ~7)
/* a matrix kept as bands of up to 6x8 rows, column after column, so one multiply-add fills a whole register */
typedef struct { int rows, cols; float *w; } mat;
static inline float *mat_alloc(size_t n) { void *p = NULL; if (posix_memalign(&p, 64, n * sizeof(float))) abort(); memset(p, 0, n * sizeof(float)); return p; }
static inline int band(int left) { return left >= 48 ? 6 : left >= 32 ? 4 : left > 16 ? 3 : left > 8 ? 2 : 1; }
/* get(ctx, row, col) gives the weight already scaled */
#define MAT(dst, R, C, EXPR) do { mat *m_ = &(dst); m_->rows = (R); m_->cols = (C); m_->w = mat_alloc((size_t)UP8(R) * (C)); float *o_ = m_->w; \
    for (int r0 = 0; r0 < (R);) { int nb = band((R) - r0); for (int c = 0; c < (C); c++) for (int q = 0; q < nb * 8; q++, o_++) { int r = r0 + q; *o_ = r < (R) ? (float)(EXPR) : 0.f; } r0 += nb * 8; } } while (0)
#define KER(R) static inline const float *ker##R(const float *w, const float *x, float *y, int n) { v8 a[R]; memset(a, 0, sizeof a); \
    for (int j = 0; j < n; j++, w += 8 * R) { const float b = x[j]; _Pragma("GCC unroll 8") for (int r = 0; r < R; r++) a[r] += b * *(const v8u *)(w + 8 * r); } \
    _Pragma("GCC unroll 8") for (int r = 0; r < R; r++) *(v8u *)(y + 8 * r) = a[r]; return w; }
KER(1) KER(2) KER(3) KER(4) KER(6)
/* y = M x; y needs room for rows rounded up to 8 */
static inline void mul(const mat *m, const float *x, float *y) {
    const float *w = m->w; for (int r = 0; r < m->rows;) { int b = band(m->rows - r); switch (b) { case 6: w = ker6(w, x, y + r, m->cols); break; case 4: w = ker4(w, x, y + r, m->cols); break; case 3: w = ker3(w, x, y + r, m->cols); break; case 2: w = ker2(w, x, y + r, m->cols); break; default: w = ker1(w, x, y + r, m->cols); } r += b * 8; }
}
/* e^x, relative error below 1e-4; the compiler turns loops of it into vectors */
static inline float fexp(float x) { x = x < -87.f ? -87.f : x > 87.f ? 87.f : x; float t = x * 1.44269504f, k = floorf(t), f = t - k; union { int32_t i; float f; } u; u.i = ((int32_t)k + 127) * (1 << 23); return u.f * (1.f + f * (0.69315168f + f * (0.24015361f + f * (0.05582631f + f * (0.00898934f + f * 0.00187757f))))); }
static inline float silu(float x) { return x / (1.f + fexp(-x)); }
