/* ./say "text" out.wav [voice 0|1] [speed]
 * ./say -l lines.txt outdir [voice, or -1 to alternate]     one WAV per line */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "pingo.h"

static int save(const int16_t *pcm, int n, void *file) { return fwrite(pcm, 2, n, file) == (size_t)n; }

static void put32(uint8_t *at, uint32_t v) {
    for (int i = 0; i < 4; i++) at[i] = (uint8_t)(v >> (8 * i));
}

static int wav(pingo_t *p, const char *text, const char *path, int voice, float speed) {
    uint8_t head[44] = {0};
    FILE *f = fopen(path, "wb");
    if (!f) return -9;
    fwrite(head, 1, sizeof head, f);
    const int n = pingo_say(p, text, voice, speed, save, f);
    const uint32_t bytes = n > 0 ? 2u * n : 0;
    memcpy(head, "RIFF", 4);
    put32(head + 4, bytes + 36);
    memcpy(head + 8, "WAVEfmt ", 8);
    put32(head + 16, 16);
    head[20] = 1; /* PCM */
    head[22] = 1; /* one channel */
    put32(head + 24, PINGO_HZ);
    put32(head + 28, 2 * PINGO_HZ);
    head[32] = 2;
    head[34] = 16;
    memcpy(head + 36, "data", 4);
    put32(head + 40, bytes);
    fseek(f, 0, SEEK_SET);
    fwrite(head, 1, sizeof head, f);
    fclose(f);
    return n;
}

int main(int argc, char **argv) {
    static pingo_t p;
    if (argc < 3) return fprintf(stderr, "usage: say \"text\" out.wav [voice] [speed]\n"), 1;
    if (!strcmp(argv[1], "-l")) {
        if (argc < 4) return fprintf(stderr, "usage: say -l lines.txt outdir [voice]\n"), 1;
        FILE *f = fopen(argv[2], "r");
        if (!f) return perror(argv[2]), 1;
        const int voice = argc > 4 ? atoi(argv[4]) : 0;
        char line[4096], path[1024];
        int i = 0;
        for (; fgets(line, sizeof line, f); i++) {
            line[strcspn(line, "\r\n")] = 0;
            snprintf(path, sizeof path, "%s/%02d.wav", argv[3], i);
            const int n = wav(&p, line, path, voice < 0 ? i % 2 : voice, 1.f);
            if (n <= 0) fprintf(stderr, "error %d: %s\n", n, line);
        }
        fclose(f);
        return 0;
    }
    const int n = wav(&p, argv[1], argv[2], argc > 3 ? atoi(argv[3]) : 0, argc > 4 ? atof(argv[4]) : 1.f);
    printf("%.2f s of speech, %.0f KiB of working memory\n", (double)n / PINGO_HZ, sizeof p / 1024.);
    return n <= 0;
}
