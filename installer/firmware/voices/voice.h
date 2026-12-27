/* What the firmware needs from a language. The memory (size bytes, zeroed once) is the same for all of them. */
#pragma once
#include <stdint.h>
typedef struct {
    int (*start)(void *mem, const char *utf8, int voice, float speed);
    int (*next)(void *mem, int16_t *pcm, int max); /* up to 240 samples, 0 at the end */
    float (*done)(const void *mem);                /* how much of the text was read, 0..1 */
    void (*forget)(void);                          /* before the first use after another language */
    int size;
} voice_t;
extern const voice_t voice_pt, voice_en;
