/* Loose numbers (scales, vectors) are stored as 16-bit half floats: half the space, relative error up to 0.05%. */
#pragma once
#include <stdint.h>
#ifdef PINGO_F32 /* 32-bit originals, only to compare in tests */
typedef float f16_t;
static inline float f16(f16_t h) { return h; }
#else
typedef uint16_t f16_t;
static inline float f16(f16_t h) {
    union { uint32_t i; float f; } u;
    u.i = (uint32_t)(h & 0x7fff) << 13;
    u.f *= 5.192296858534828e33f;
    u.i |= (uint32_t)(h & 0x8000) << 16;
    return u.f;
}
#endif
