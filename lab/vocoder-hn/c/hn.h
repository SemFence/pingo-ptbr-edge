/* Vocoder hn (harmônico + ruído) em C puro: 20 features por quadro de 10 ms -> 16 kHz. Pesos int8 por linha, contas em float.
 * Sem malloc e sem dependências além da libm. Uso:
 *   hn_init(&st, semente);
 *   para cada quadro:  n = hn_push(&st, feats20, saida);      -> 0, 80 ou 160 amostras em `saida`
 *   no fim:            while ((n = hn_push(&st, NULL, saida)) > 0) ...
 * O total é 160 amostras por quadro. O atraso interno é de 8 quadros (80 ms). */
#pragma once
#include <stdint.h>
#include "hn_weights.h"
#define HN_HOP 160
#define HN_TAB 512                         /* pontos da tabela de um período */
typedef struct { float h[HN_HARM], n[HN_NOISE], g[4], m, f0; } hn_env;
typedef struct {
    float fin[3][20];                      /* features normalizadas: n-1, n, n+1 */
    float blk[HN_BLOCKS][HN_K][HN_C];      /* entradas de cada bloco, em anel */
    float f0q[10];                         /* f0 dos quadros que ainda estão na rede */
    hn_env e[3];                           /* envelopes n-2, n-1, n */
    float tab[2][HN_TAB];                  /* um período da voz nos dois centros vizinhos */
    float ola[HN_HOP + 160];               /* sobreposição do ruído */
    float phase; uint32_t rng; int in, total, out_env, seg, cur;
    long macs;                             /* contador, só para medir */
} hn_state;
void hn_init(hn_state *st, uint32_t seed);
int hn_push(hn_state *st, const float *feats, float *out);
#ifdef HN_TEST
extern int hn_mute_noise, hn_mute_harm;
#endif
