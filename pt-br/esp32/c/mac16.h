/* sum of products of 16-bit integers. a and b on 4-byte boundaries, n a multiple of 4; up to 4 bytes after the end may
 * be read (not used). */
#pragma once
#include <stdint.h>
#include <math.h>
#if defined(__XTENSA__)
#include <xtensa/config/core-isa.h>
#endif
#if defined(__XTENSA__) && XCHAL_HAVE_MAC16 &&                                                                         \
    XCHAL_HAVE_LOOPS /* ESP32 and ESP32-S3: multiply, add and load in one cycle */
static inline int32_t dot16(const int16_t *a, const int16_t *b, int n) {
    int32_t r;
    n >>= 2;
    __asm__ volatile("movi %[r], 0\n wsr.acclo %[r]\n wsr.acchi %[r]\n addi %[a], %[a], -4\n addi %[b], %[b], -4\n "
                     "ldinc m0, %[a]\n ldinc m2, %[b]\n"
                     "loopnez %[n], 1f\n mula.dd.ll.ldinc m1, %[a], m0, m2\n mula.dd.hh.ldinc m3, %[b], m0, m2\n "
                     "mula.dd.ll.ldinc m0, %[a], m1, m3\n mula.dd.hh.ldinc m2, %[b], m1, m3\n1:\n"
                     "rsr.acclo %[r]\n"
                     : [r] "=&a"(r), [a] "+a"(a), [b] "+a"(b), [n] "+a"(n)
                     :
                     : "memory", "acc");
    return r;
}
#else
static inline int32_t dot16(const int16_t *a, const int16_t *b, int n) {
    int32_t r = 0;
    for (int i = 0; i < n; i++) r += a[i] * b[i];
    return r;
}
#endif
/* the same with 8-bit weights a, each group of four stored as 0 2 1 3: one word opens into two pairs with a shift and
 * two masks. The weights enter 256 times larger and the 40-bit accumulator gives the exact sum back. */
#if defined(__XTENSA__) && XCHAL_HAVE_MAC16 && XCHAL_HAVE_LOOPS
static inline int32_t dot8(const int8_t *a, const int16_t *b, int n) {
    int32_t r, t, w;
    n >>= 2;
    __asm__ volatile("movi %[r], 0\n wsr.acclo %[r]\n wsr.acchi %[r]\n addi %[b], %[b], -4\n ldinc m0, %[b]\n"
                     "loopnez %[n], 1f\n l32i %[w], %[a], 0\n addi %[a], %[a], 4\n slli %[t], %[w], 8\n and %[w], "
                     "%[w], %[k]\n and %[t], %[t], %[k]\n"
                     "mula.da.ll.ldinc m1, %[b], m0, %[t]\n mula.da.hh m0, %[t]\n mula.da.ll.ldinc m0, %[b], m1, "
                     "%[w]\n mula.da.hh m1, %[w]\n1:\n"
                     "rsr.acclo %[t]\n rsr.acchi %[w]\n"
                     : [r] "=&a"(r), [t] "=&a"(t), [w] "=&a"(w), [a] "+a"(a), [b] "+a"(b), [n] "+a"(n)
                     : [k] "a"(0xFF00FF00)
                     : "memory", "acc");
    return (int32_t)((uint32_t)w << 24 | (uint32_t)t >> 8);
}
#else
static inline int32_t dot8(const int8_t *a, const int16_t *b, int n) {
    int32_t r = 0;
    for (int i = 0; i < n; i += 4) r += a[i] * b[i] + a[i + 2] * b[i + 1] + a[i + 1] * b[i + 2] + a[i + 3] * b[i + 3];
    return r;
}
#endif
/* n floats -> integers up to +-top; returns the size of one step */
static inline float quant(const float *x, int16_t *o, int n, float top) {
    float m = 1e-9f;
    for (int i = 0; i < n; i++) {
        const float a = fabsf(x[i]);
        if (a > m) m = a;
    }
    const float g = top / m;
    for (int i = 0; i < n; i++) o[i] = (int16_t)((int)(x[i] * g + 32768.5f) - 32768);
    return m / top;
}
