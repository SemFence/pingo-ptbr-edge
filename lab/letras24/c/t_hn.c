/* parity test: t_hn FEATS.f32 T RAND.f32 OUT.f32 (random numbers in the order PyTorch drew them) */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
static float *RND; static long RI;
#define HN_GAUSS(s) (RND[RI++])
#include "hn.c"
static FILE *F; static void get(void *u, float *x) { (void)u; if (fread(x, 4, HN_FEATS, F) != HN_FEATS) abort(); }
int main(int c, char **v) { static hn_state s; int T = atoi(v[2]); (void)c; long N = (long)T * 4 * 129 * 2; RND = malloc(N * 4); FILE *r = fopen(v[3], "rb"); if (fread(RND, 4, N, r) != (size_t)N) return 1; F = fopen(v[1], "rb"); FILE *o = fopen(v[4], "wb"); float y[HN_HOP]; int n; long t = 0; hn_init(&s, T, get, 0); while ((n = hn_next(&s, y))) { fwrite(y, 4, n, o); t += n; } fclose(o); printf("%ld amostras, sorteios %ld de %ld, estado %.1f KiB, rede %.2f M contas/s\n", t, RI, N, sizeof s / 1024., s.macs / (T / 100.) / 1e6); return 0; }
