#include <stdio.h>
#include <string.h>
#include "pingo_texto.h"
int main(void) { static char l[8192], o[4096]; while (fgets(l, sizeof l, stdin)) { l[strcspn(l, "\n")] = 0; int n = pingo_texto(l, o, sizeof o); if (n < 0) { puts("ERRO"); continue; } for (int i = 0; i < n; i++) { unsigned c = (unsigned char)o[i]; if (c == '_') fputs("—", stdout); else if (c < 128) putchar(c); else { putchar(0xC0 | c >> 6); putchar(0x80 | (c & 63)); } if (!pingo_letra(c)) fputs("<?>", stdout); } putchar('\n'); } }
