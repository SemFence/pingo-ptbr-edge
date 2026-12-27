/* ./falar "texto" out.wav [voz] [velocidade]   (or: ./falar -l lines.txt outdir voz|-1 to alternate; ./falar -s ids.txt outdir: phone ids) */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "pingo.h"
static int save(const int16_t *s, int n, void *f) { return fwrite(s, 2, n, f) == (size_t)n; }
static uint8_t ids[256]; static int nid;
static int one(pingo_t *p, const char *t, const char *path, int voz, float vel) { FILE *f = fopen(path, "wb"); if (!f) return -9; uint8_t h[44] = "RIFF....WAVEfmt \20\0\0\0\1\0\1\0"; fwrite(h, 1, 44, f); int n = nid ? pingo_sons(p, ids, nid, voz, vel, save, f) : pingo_falar(p, t, voz, vel, save, f); uint32_t b = n > 0 ? n * 2 : 0, x; memcpy(h, "RIFF", 4); x = b + 36; memcpy(h + 4, &x, 4); x = PINGO_HZ; memcpy(h + 24, &x, 4); x = 2 * PINGO_HZ; memcpy(h + 28, &x, 4); h[32] = 2; h[34] = 16; memcpy(h + 36, "data", 4); memcpy(h + 40, &b, 4); fseek(f, 0, 0); fwrite(h, 1, 44, f); fclose(f); return n; }
int main(int c, char **v) { static pingo_t p; if (c < 3) return 1; if (!strcmp(v[1], "-l") || !strcmp(v[1], "-s")) { int so = v[1][1] == 's'; FILE *f = fopen(v[2], "r"); char l[4096], o[1024]; int i = 0; long tot = 0; while (fgets(l, sizeof l, f)) { l[strcspn(l, "\n")] = 0; snprintf(o, sizeof o, "%s/%02d.wav", v[3], i++); if (so) { nid = 0; char *q = l; long x; char *e; while ((x = strtol(q, &e, 10)), e != q) { if (nid < 256) ids[nid++] = x; q = e; } } int n = one(&p, l, o, c > 4 && atoi(v[4]) >= 0 ? atoi(v[4]) : (i - 1) % 2, 1.f); if (n <= 0) printf("ERRO %d: %s\n", n, l); else tot += n; } printf("%d frases, %.0f s\n", i, (double)tot / PINGO_HZ); return 0; }
  clock_t t = clock(); int n = one(&p, v[1], v[2], c > 3 ? atoi(v[3]) : 0, c > 4 ? atof(v[4]) : 1.f); double s = (double)(clock() - t) / CLOCKS_PER_SEC; printf("%.2f s de audio em %.3f s | RAM do pingo_t: %.1f KiB (letras por vez: %d)\n", (double)n / PINGO_HZ, s, sizeof p / 1024., AC_MAXTOK); return n <= 0; }
