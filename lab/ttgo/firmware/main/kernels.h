/* Matrix * vector kernels. ESP32 and ESP32-S3 have the MAC16 instructions; every other chip (and the host, for checking) uses the C version with the same integer result.
 * Rows must be a multiple of 4 (8-bit weights) or 8 (4-bit) columns and 4-byte aligned; weights are read 32 bits at a time, so they may live in IRAM. */
#pragma once
#include <stdint.h>
#include <math.h>
#define KERNEL_MAXCOLS 328
#ifdef ESP_PLATFORM
#include "esp_attr.h"
#define KFN IRAM_ATTR __attribute__((noinline))
#else
#define KFN
#endif
#ifdef __XTENSA__
#include "xtensa/config/core-isa.h"
#endif
#if defined(__XTENSA__) && XCHAL_HAVE_MAC16
#define KERNEL_MAC16 1
#endif
#if defined(__XTENSA__) && XCHAL_HAVE_FP
static inline int iround(float x) { int r; __asm__("round.s %0, %1, 0" : "=a"(r) : "f"(x)); return r; }
#elif defined(__XTENSA__) || defined(__riscv) && !defined(__riscv_flen) || defined(KERNEL_TEST_NOFPU)
#define KERNEL_NOFPU 1                   /* no floating point in hardware: round by moving the bits (|x| < 2^22 is all we need) */
static inline int iround(float x) {
    union { float f; uint32_t u; } v = { x }; int sh = 150 - (int)(v.u >> 23 & 255); if (sh > 24) return 0;
    int m = (int)((v.u & 0x7FFFFF) | 0x800000); m = (m + (1 << sh >> 1)) >> sh; return v.u >> 31 ? -m : m;
}
#else
static inline int iround(float x) { return (int)lrintf(x); }
#endif
extern int32_t (*dot8)(const int8_t *w, const int16_t *x, int n4);     /* sum (w + 128) * x over 4*n4 columns */
extern int32_t (*dot4)(const uint8_t *w, const int16_t *x, int n8);    /* sum (w + 8) * x over 8*n8 columns, two weights per byte, low nibble first */
const char *kernel_init(void);           /* tries the MAC16 version against the C one and picks it if they agree; returns the name of the one in use */
