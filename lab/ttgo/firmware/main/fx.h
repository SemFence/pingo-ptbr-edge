/* Fixed-point helpers for the chips without floating point in hardware (KERNEL_NOFPU): a simulated multiplication costs ~50 instructions, these cost 5 to 15.
 * Q12, Q15, Q22: integers that stand for value * 2^12, 2^15, 2^22. */
#pragma once
#include "kernels.h"
#ifdef KERNEL_NOFPU
extern int16_t fx_tanh_t[258], fx_exp_t[354];
void fx_init(void);                                                      /* fills the two tables; call once before anything else */
static inline uint32_t fx_bits(float x) { union { float f; uint32_t u; } v = { x }; return v.u; }
static inline int32_t fx_mulh(int32_t a, int32_t b) { return (int32_t)((int64_t)a * b >> 32); }
static inline int32_t fx_of(float x, int q) {                            /* round(x * 2^q), |result| up to 2^30 */
    const uint32_t u = fx_bits(x); const int sh = 150 - q - (int)(u >> 23 & 255); int32_t m = (int32_t)((u & 0x7FFFFF) | 0x800000);
    if (sh > 24) return 0;
    m = sh <= -7 ? 1 << 30 : sh <= 0 ? m << -sh : (m + (1 << (sh - 1))) >> sh; return u >> 31 ? -m : m;
}
static inline float fx_to(int32_t a, int q) { union { float f; uint32_t u; } v = { (float)a }; if (a) v.u -= (uint32_t)q << 23; return v.f; }      /* a * 2^-q */
static inline int fx_exponent(const float *x, int n) { uint32_t m = 0; for (int i = 0; i < n; i++) { uint32_t u = fx_bits(x[i]) & 0x7FFFFFFF; if (u > m) m = u; } return (int)(m >> 23) - 127; }   /* all |x| < 2^(this + 1) */
/* a * s * 2^q for |a| < 2^23 and a positive float s */
static inline int32_t fx_scale(int32_t a, float s, int q) {
    const uint32_t u = fx_bits(s); int sh = 133 - q - (int)(u >> 23); const int32_t h = fx_mulh(a << 8, (int32_t)(((u & 0x7FFFFF) | 0x800000) << 7));
    return sh > 31 ? 0 : sh <= 0 ? h << -sh : (h + (1 << (sh - 1))) >> sh;
}
static inline int32_t fx_tanh(int32_t x) {                               /* Q12 -> Q15, table with straight lines between points 1/32 apart: error below 1e-4 */
    const int32_t a = x < 0 ? -x : x; if (a >= 8 << 12) return x < 0 ? -32767 : 32767;
    const int i = a >> 7, v = fx_tanh_t[i] + ((fx_tanh_t[i + 1] - fx_tanh_t[i]) * (a & 127) >> 7); return x < 0 ? -v : v;
}
static inline int32_t fx_sigm(int32_t x) { return 16384 + (fx_tanh(x >> 1) >> 1); }      /* Q12 -> Q15 */
static inline int32_t fx_exp(int32_t x) {                                /* exp(-x) for x >= 0, Q12 -> Q15 */
    if (x >= 11 << 12) return 0;
    const int i = x >> 7; return fx_exp_t[i] + ((fx_exp_t[i + 1] - fx_exp_t[i]) * (x & 127) >> 7);
}
#endif
