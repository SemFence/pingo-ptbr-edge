#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/resource.h>
#include "pingo.h"
static const char *T[5] = { "Hi, I'm ready when you are.", "The weather in Munich looks clear today, so it is a good afternoon for a long walk with the dog.",
 "Before we start the review, let me summarize the main points from yesterday's meeting. The team agreed to move the release by one week, because the new speech model still needs more testing on slower devices. After that, we will collect feedback from early users and decide which features stay in the final version.",
 "Your appointment is on March 14th at 3:45 p.m., and the total cost is $1,280.50, including 19% VAT.", "Do you want me to book the table for eight people, or should I wait until you check with your friends?" };
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e3 + t.tv_nsec / 1e6; }
static double t0, first; static int16_t buf[24000 * 40]; static int nb;
static int cb(const int16_t *s, int n, void *u) { (void)u; if (first < 0) first = now() - t0; memcpy(buf + nb, s, n * 2); nb += n; return 1; }
static int cmp(const void *a, const void *b) { double x = *(double *)a - *(double *)b; return (x > 0) - (x < 0); }
#ifdef __APPLE__
#define MAC 1
#else
#define MAC 0
#endif
int main(int c, char **v) { static pingo_t p; int voz = atoi(v[1]); double F[15], R[15], C = 0, A = 0; pingo_falar(&p, "This is a short warm up sentence, so the first real run is not slow.", voz, 1, cb, 0);
    for (int i = 0; i < 5; i++) { double r[3], f[3]; for (int k = 0; k < 3; k++) { nb = 0; first = -1; t0 = now(); pingo_falar(&p, T[i], voz, 1, cb, 0); r[k] = (now() - t0) / (nb / 24.); f[k] = first; } qsort(r, 3, 8, cmp); qsort(f, 3, 8, cmp); R[i] = r[1]; F[i] = f[1]; A += nb / 24.; C += r[1] * (nb / 24.);
        char o[256]; sprintf(o, "%s/%d_%d.pcm", v[2], voz, i); FILE *h = fopen(o, "wb"); fwrite(buf, 2, nb, h); fclose(h); printf("  texto %d: %.2f s de fala, primeiro som %.3f ms, %.0fx\n", i, nb / 24000., F[i], 1 / R[i]); }
    qsort(R, 5, 8, cmp); qsort(F, 5, 8, cmp); struct rusage u; getrusage(RUSAGE_SELF, &u); printf("voz %d | primeiro som: mediana %.2f ms, pior %.2f ms | velocidade %.0fx | memoria %.1f MB\n", voz, F[2], F[4], A / C, u.ru_maxrss / (sizeof(long) == 8 && MAC ? 1048576. : 1024.)); (void)c; }
