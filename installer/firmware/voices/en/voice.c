#include <string.h>
#include "voice.h"
#include "pingo.h"
void hn_forget(void);
static int start(void *p, const char *text, int voice, float speed) { return pingo_start(p, text, voice, speed); }
static int next(void *p, int16_t *pcm, int max) { return pingo_next(p, pcm, max); }
static float done(const void *q) {
    const pingo_t *p = q;
    const int all = (int)strlen(p->txt);
    return p->rest && all ? (float)(p->rest - p->txt) / (float)all : 0.f;
}
const voice_t VOICE = {start, next, done, hn_forget, sizeof(pingo_t)};
