/* DIC=file.dic: dictionary; MEU=file.dic: own words. t_texto -w conf.tsv: checks words against the Python reference; t_texto < lines: prints words and phone ids */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "en_texto.h"
static void abre(int lugar, const char *nome) { FILE *f = nome ? fopen(nome, "rb") : NULL; if (!f) return; fseek(f, 0, SEEK_END); long n = ftell(f); rewind(f); void *p = malloc(n ? n : 1); n = fread(p, 1, n, f); fclose(f); int r = en_abre(lugar, p, n); fprintf(stderr, "%s: %d\n", nome, r); if (r < 0) free(p); }
int main(int c, char **v) { char l[8192], o[8192]; uint8_t id[256]; abre(1, getenv("DIC")); abre(0, getenv("MEU"));
  if (c > 2) { FILE *f = fopen(v[2], "r"); int ok = 0, n = 0; while (fgets(l, sizeof l, f)) { char *t = strchr(l, '\t'); *t++ = 0; t[strcspn(t, "\n")] = 0; int m = en_pronuncia(l, strlen(l), 0, id), k = 0; o[0] = 0; for (int i = 0; i < m; i++) k += snprintf(o + k, sizeof o - k, "%s%d", i ? " " : "", id[i]); n++; if (!strcmp(o, t)) ok++; else if (n - ok < 9) printf("%s | C %s | Py %s\n", l, o, t); } printf("%d de %d palavras iguais\n", ok, n); return ok != n; }
  while (fgets(l, sizeof l, stdin)) { l[strcspn(l, "\n")] = 0; int n = en_palavras(l, o, sizeof o); printf("%s\n", n < 0 ? "ERRO" : o); const char *s = o; int L; while ((L = en_sons(&s, id, 256))) { printf("#"); for (int i = 0; i < L; i++) printf(" %d", id[i]); printf("\n"); } } }
