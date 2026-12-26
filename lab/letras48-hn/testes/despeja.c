/* despeja "texto" voz PREFIXO: grava letras, durações, features e a parte dos harmônicos de UMA frase curta, para confere.py */
#include <stdio.h>
#include <stdlib.h>
#include "../c/pingo.c"
static FILE *ff, *fh; static hn_state voc2;
static int nada(const int16_t *s, int n, void *u) { (void)s; (void)n; (void)u; return 1; }
static void put(const char *p, const char *e, const void *d, size_t n) { char b[999]; snprintf(b, sizeof b, "%s%s", p, e); FILE *f = fopen(b, "wb"); fwrite(d, 1, n, f); fclose(f); }
int main(int c, char **v) {
    static pingo_t p; (void)c; int voz = atoi(v[2]), n = pingo_falar(&p, v[1], voz, 1.f, nada, 0), L = AC_MAXTOK; while (L > 1 && p.ids[L - 1] != 2) L--;
    static ac_dec_state dec; static float enc[AC_MAXTOK * AC_W], ws_[AC_MAXTOK * 3 * AC_M], ld[AC_MAXTOK]; static int dur[AC_MAXTOK]; ac_enc_ws ws; ac_enc_ws_bind(&ws, ws_, L);
    ac_encode(&ws, p.ids, voz, L, enc, ld, NULL); int T = ac_durations(ld, p.ids, L, 1.f, dur), t = 0; char b[999]; float f[20], y[HN_HOP]; hn_mute_noise = 1;
    snprintf(b, sizeof b, "%s.feats", v[3]); ff = fopen(b, "wb"); snprintf(b, sizeof b, "%s.harm", v[3]); fh = fopen(b, "wb"); ac_dec_init(&dec); hn_init(&voc2, 1); int m;
    for (int i = 0; i < L; i++) for (int k = 0; k < dur[i]; k++) { float d = dur[i], fr = (k + .5f) / d, ph[4] = { 2 * fr - 1, sinf(3.14159265f * fr), cosf(3.14159265f * fr), logf(1.f + d) / logf(1.f + AC_CFG_MAX_TOKEN_FRAMES) };
        ac_dec_frame(&dec, enc + i * AC_W, ph, t++, f); fwrite(f, 4, 20, ff); m = hn_push(&voc2, f, y); fwrite(y, 4, m, fh); }
    while ((m = hn_push(&voc2, NULL, y)) > 0) fwrite(y, 4, m, fh);
    fclose(ff); fclose(fh); put(v[3], ".ids", p.ids, L); put(v[3], ".dur", dur, L * sizeof(int)); put(v[3], ".ld", ld, L * 4); printf("%s | %d letras, %d quadros\n", p.txt, L, T); return n != T * 160;
}
