/* ./bench [voice]: speed, time to the first 10 ms of sound and memory on this computer, one thread */
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <time.h>
#include "pingo.h"

static const char *const TEXTS[] = {
    "The kettle is on, and the bread is almost ready.",
    "Turn left at the old mill, cross the bridge, and you will see the library on your right.",
    "The train leaves at 7:20 a.m. from platform 4, and the ticket costs $18.75.",
    "We planted three rows of tomatoes in the spring. By August there were so many that we gave most of them away, "
    "and the neighbors still ask when the next box is coming.",
    "Could you check whether the garage door is closed before you go to bed?",
};
enum { NTEXTS = sizeof TEXTS / sizeof *TEXTS, RUNS = 21 };

static double now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1e3 + t.tv_nsec / 1e6;
}

static int order(const void *a, const void *b) {
    const double x = *(const double *)a, y = *(const double *)b;
    return (x > y) - (x < y);
}

int main(int argc, char **argv) {
    static pingo_t p;
    static int16_t pcm[9600];
    const int voice = argc > 1 ? atoi(argv[1]) : 0;
    double all_time = 0, all_speech = 0, worst = 0;
    for (int i = -1; i < NTEXTS; i++) { /* -1: warm up */
        double first[RUNS], total[RUNS];
        long samples = 0;
        for (int r = 0; r < RUNS; r++) {
            const double t0 = now_ms();
            int n = pingo_start(&p, TEXTS[i < 0 ? 0 : i], voice, 1.f) ? -1 : pingo_next(&p, pcm, PINGO_HZ / 100);
            first[r] = now_ms() - t0;
            for (samples = 0; n > 0; n = pingo_next(&p, pcm, 9600)) samples += n;
            total[r] = now_ms() - t0;
            if (n < 0) return fprintf(stderr, "error %d\n", n), 1;
        }
        if (i < 0) continue;
        qsort(first, RUNS, sizeof *first, order);
        qsort(total, RUNS, sizeof *total, order);
        const double speech = samples * 1e3 / PINGO_HZ;
        printf("text %d: %5.2f s of speech, first sound %.2f ms, %.0fx real time\n", i, speech / 1e3, first[RUNS / 2],
               speech / total[RUNS / 2]);
        all_time += total[RUNS / 2], all_speech += speech;
        if (first[RUNS / 2] > worst) worst = first[RUNS / 2];
    }
    struct rusage u;
    getrusage(RUSAGE_SELF, &u);
#ifdef __APPLE__
    const double mb = u.ru_maxrss / 1048576.;
#else
    const double mb = u.ru_maxrss / 1024.;
#endif
    printf("all: %.0fx real time, first sound at most %.2f ms, peak memory %.1f MB\n", all_speech / all_time, worst, mb);
    return 0;
}
