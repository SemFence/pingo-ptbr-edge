/* pingo: Portuguese text in, 16 kHz speech out. No dictionary, no files, no malloc after pingo_init.
 *   static pingo_t p;                     // or from PSRAM
 *   pingo_falar(&p, "São 14h30 e está 25% mais frio.", 0, 1.0f, my_audio_callback, NULL);
 */
#pragma once
#include <stdint.h>
#include "acoustic.h"
#include "hn.h"
#if AC_CFG_FEATURE_DIM != 20
#error "ac_weights.h and hn_weights.h are not from the same version"
#endif
#define PINGO_HZ 16000
#define PINGO_VOZ_FEMININA 0
#define PINGO_VOZ_MASCULINA 1
/* called with up to 160 samples (10 ms) at a time; return 0 to stop */
typedef int (*pingo_audio)(const int16_t *pcm, int n, void *user);
typedef struct {
    char txt[1024]; uint8_t ids[AC_MAXTOK]; int dur[AC_MAXTOK]; float ld[AC_MAXTOK], enc[AC_MAXTOK * AC_W];
    union { float ws[AC_MAXTOK * 3 * AC_M]; struct { ac_dec_state dec; hn_state voc; } s; } u;   /* reading and speaking never overlap */
} pingo_t;
/* returns the number of samples spoken, or a negative number on error (-1: text too long) */
int pingo_falar(pingo_t *p, const char *utf8, int voz, float velocidade, pingo_audio audio, void *user);
