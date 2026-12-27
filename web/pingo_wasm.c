/* The computer engine for the browser: one .wasm per language, no JavaScript glue. */
#include "pingo.h"
#include <emscripten.h>
static pingo_t p;
static char text[8192];
static int16_t pcm[240];
EMSCRIPTEN_KEEPALIVE char *pingo_text(void) { return text; }
EMSCRIPTEN_KEEPALIVE int16_t *pingo_pcm(void) { return pcm; }
EMSCRIPTEN_KEEPALIVE int pingo_begin(int voice, float speed) { return pingo_start(&p, text, voice, speed); }
EMSCRIPTEN_KEEPALIVE int pingo_more(void) { return pingo_next(&p, pcm, 240); }
