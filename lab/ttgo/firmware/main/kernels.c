#include "kernels.h"
/* weights are taken 4 (or 8) at a time in one 32-bit read; the bias (w + 128, w + 8) falls out of the xor, as in the MAC16 version */
static KFN int32_t dot8_c(const int8_t *w, const int16_t *x, int n4) {
    const uint32_t *p = (const uint32_t *)w; uint32_t a = 0;
    for (; n4 > 0; n4--, x += 4) {
        const uint32_t v = *p++ ^ 0x80808080u;
        a += (v & 255) * (uint32_t)x[0]; a += (v >> 8 & 255) * (uint32_t)x[1]; a += (v >> 16 & 255) * (uint32_t)x[2]; a += (v >> 24) * (uint32_t)x[3];
    }
    return (int32_t)a;
}
static KFN int32_t dot4_c(const uint8_t *w, const int16_t *x, int n8) {
    const uint32_t *p = (const uint32_t *)w; uint32_t a = 0;
    for (; n8 > 0; n8--, x += 8) {
        const uint32_t v = *p++ ^ 0x88888888u;
        a += (v & 15) * (uint32_t)x[0]; a += (v >> 4 & 15) * (uint32_t)x[1]; a += (v >> 8 & 15) * (uint32_t)x[2]; a += (v >> 12 & 15) * (uint32_t)x[3];
        a += (v >> 16 & 15) * (uint32_t)x[4]; a += (v >> 20 & 15) * (uint32_t)x[5]; a += (v >> 24 & 15) * (uint32_t)x[6]; a += (v >> 28) * (uint32_t)x[7];
    }
    return (int32_t)a;
}
int32_t (*dot8)(const int8_t *, const int16_t *, int) = dot8_c; int32_t (*dot4)(const uint8_t *, const int16_t *, int) = dot4_c;
#ifdef KERNEL_MAC16
/* x must be readable 8 bytes past its end: the last iteration already loads the next words */
static KFN int32_t dot8_mac16(const int8_t *w, const int16_t *x, int n4) {
    int32_t r, a, b, v; const char *px = (const char *)x - 4;
    __asm__ volatile(
        "movi %[a], 0\n wsr.acclo %[a]\n wsr.acchi %[a]\n ldinc m0, %[px]\n ldinc m1, %[px]\n"
        "loopnez %[n], 1f\n"
        "l32i %[v], %[w], 0\n addi %[w], %[w], 4\n xor %[v], %[v], %[k]\n and %[a], %[v], %[m]\n srli %[v], %[v], 8\n"
        "mula.da.ll m0, %[a]\n and %[b], %[v], %[m]\n"
        "mula.da.hl.ldinc m0, %[px], m0, %[b]\n mula.da.lh m1, %[a]\n mula.da.hh.ldinc m1, %[px], m1, %[b]\n"
        "1:\n rsr.acclo %[r]\n"
        : [r] "=&a"(r), [a] "=&a"(a), [b] "=&a"(b), [v] "=&a"(v), [px] "+&a"(px), [w] "+&a"(w) : [n] "a"(n4), [k] "a"(0x80808080), [m] "a"(0x00FF00FF) : "memory");
    return r;
}
static KFN int32_t dot4_mac16(const uint8_t *w, const int16_t *x, int n8) {
    int32_t r, a, b, c, v; const char *px = (const char *)x - 4;
    __asm__ volatile(
        "movi %[a], 0\n wsr.acclo %[a]\n wsr.acchi %[a]\n ldinc m0, %[px]\n ldinc m1, %[px]\n"
        "loopnez %[n], 1f\n"
        "l32i %[v], %[w], 0\n addi %[w], %[w], 4\n xor %[v], %[v], %[k]\n and %[a], %[v], %[m]\n srli %[v], %[v], 4\n and %[b], %[v], %[m]\n srli %[v], %[v], 4\n"
        "mula.da.ll m0, %[a]\n mula.da.hl.ldinc m0, %[px], m0, %[b]\n and %[c], %[v], %[m]\n srli %[v], %[v], 4\n mula.da.ll m1, %[c]\n and %[v], %[v], %[m]\n"
        "mula.da.hl.ldinc m1, %[px], m1, %[v]\n mula.da.lh m0, %[a]\n mula.da.hh.ldinc m0, %[px], m0, %[b]\n mula.da.lh m1, %[c]\n mula.da.hh.ldinc m1, %[px], m1, %[v]\n"
        "1:\n rsr.acclo %[r]\n"
        : [r] "=&a"(r), [a] "=&a"(a), [b] "=&a"(b), [c] "=&a"(c), [v] "=&a"(v), [px] "+&a"(px), [w] "+&a"(w) : [n] "a"(n8), [k] "a"(0x88888888), [m] "a"(0x000F000F) : "memory");
    return r;
}
const char *kernel_init(void) {
    static uint32_t w[41]; static int16_t buf[336]; int16_t *x = buf + 2; uint32_t r = 1;
    for (int round = 0; round < 8; round++) {
        for (int i = 0; i < 41; i++) { r = r * 1664525u + 1013904223u; w[i] = r ^ r >> 15; }
        for (int i = 0; i < 332; i++) { r = r * 1664525u + 1013904223u; x[i] = (int16_t)(((int32_t)r >> 16) * 32000 >> 15); }
        for (int n = 1; n <= 40; n += round + 1) if (dot8_mac16((int8_t *)w, x, n) != dot8_c((int8_t *)w, x, n) || dot4_mac16((uint8_t *)w, x, n) != dot4_c((uint8_t *)w, x, n)) return "c";
    }
    dot8 = dot8_mac16; dot4 = dot4_mac16; return "mac16";
}
#else
const char *kernel_init(void) { return "c"; }
#endif
