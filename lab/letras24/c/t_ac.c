/* prints the features the C library gives for one sentence: t_ac "text" voice > feats.f32 */
#include <stdio.h>
#include <stdlib.h>
#include "pingo.c"
static int nada(const int16_t *s, int n, void *u) { (void)s; (void)n; (void)u; return 1; }
int main(int c, char **v) { static pingo_t p; (void)c; int n = pingo_falar(&p, v[1], atoi(v[2]), 1.f, nada, 0); fprintf(stderr, "%s | %d amostras\n", p.txt, n);
  int T = n / HN_HOP; ac_dec_init(&p.u.s.dec); p.u.s.i = p.u.s.k = p.u.s.t = 0; float x[HN_FEATS]; for (int i = 0; i < T; i++) { next_feats(&p, x); fwrite(x, 4, HN_FEATS, stdout); } return 0; }
