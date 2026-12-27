/* Valores soltos (escalas, vetores) guardados em 16 bits: metade do espaço, erro relativo de até 0,05%. */
#pragma once
#include <stdint.h>
#ifdef PINGO_F32                       /* só para comparar nos testes */
typedef float meia;
static inline float mf(meia h) { return h; }
#else
typedef uint16_t meia;
static inline float mf(meia h) { union { uint32_t i; float f; } u; u.i = (uint32_t)(h & 0x7fff) << 13; u.f *= 5.192296858534828e33f; u.i |= (uint32_t)(h & 0x8000) << 16; return u.f; }
#endif
