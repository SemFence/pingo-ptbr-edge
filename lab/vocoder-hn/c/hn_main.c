/* hn_c FEATS.f32 SAIDA.f32 [modo]   modo: 0 tudo, 1 só harmônicos, 2 só ruído, 9 mede o tempo */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "hn.h"
int main(int c, char **v) {
    FILE *f = fopen(v[1], "rb"); fseek(f, 0, SEEK_END); long T = ftell(f) / 80; rewind(f); float *x = malloc(T * 80), *y = malloc((T + 2) * 640); if (fread(x, 80, T, f) != (size_t)T) return 1; fclose(f);
    int mode = c > 3 ? atoi(v[3]) : 0, reps = mode == 9 ? 20 : 1; long o = 0; static hn_state st;
#ifdef HN_TEST
    hn_mute_noise = mode == 1; hn_mute_harm = mode == 2;
#endif
    struct timespec a, b; clock_gettime(CLOCK_MONOTONIC, &a);
    for (int r = 0; r < reps; r++) { hn_init(&st, 1); o = 0; for (long t = 0; t < T; t++) o += hn_push(&st, x + 20 * t, y + o); int n; while ((n = hn_push(&st, NULL, y + o)) > 0) o += n; }
    clock_gettime(CLOCK_MONOTONIC, &b); double s = (b.tv_sec - a.tv_sec + 1e-9 * (b.tv_nsec - a.tv_nsec)) / reps;
    printf("%ld quadros, %ld amostras | %.4f s para %.2f s de audio = %.0fx tempo real | %.2f MMAC/s na rede | estado %zu bytes\n", T, o, s, T / 100., T / 100. / s, st.macs / (T / 100.) / 1e6, sizeof st);
    f = fopen(v[2], "wb"); fwrite(y, 4, o, f); fclose(f); return o != T * 160;
}
