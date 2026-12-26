/* features (n x 20 float32 files listed on stdin) -> 16 kHz s16, with the published int8 vocoder */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "fargan_xs.h"
int main(void) { char p[1024]; while (fgets(p, sizeof p, stdin)) { p[strcspn(p, "\n")] = 0; FILE *f = fopen(p, "rb"); if (!f) return 1; fseek(f, 0, SEEK_END); long T = ftell(f) / 80; rewind(f); float *b = malloc((T + 4) * 80), *q = b + 60; if (fread(q, 80, T, f) != (size_t)T) return 2; fclose(f);
  for (int j = 0; j < 3; j++) memcpy(b + 20 * j, q, 80); memcpy(q + T * 20, q + (T - 1) * 20, 80); static xs_state s; xs_init(&s); float y = 0, e[XS_FRAME]; strcat(p, ".s16"); FILE *o = fopen(p, "wb");
  for (long i = 0; i < T; i++) { xs_frame(&s, b + 20 * i, e); for (int j = 0; j < XS_FRAME; j++) { y = e[j] + 0.85f * y; float z = y * 32767.f; short v = (short)lrintf(z > 32767 ? 32767 : z < -32768 ? -32768 : z); fwrite(&v, 2, 1, o); } } fclose(o); free(b); } return 0; }
