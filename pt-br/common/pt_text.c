#include <stdint.h>
#include <string.h>
#include "pt_text.h"
/* Everything below is Latin-1: \xE1 = á, \xE3 = ã, \xE7 = ç, \xE9 = é, \xEA = ê, \xED = í, \xF3 = ó, \xFA = ú, \xE2 =
 * â, \xF4 = ô, \xF5 = õ */
typedef struct {
    char *p;
    int n, max;
} buf;
static void ch(buf *b, char c) {
    if (b->n < b->max) b->p[b->n] = c;
    b->n++;
}
static void put(buf *b, const char *s) {
    while (*s) ch(b, *s++);
}
static int digit(int c) { return c >= '0' && c <= '9'; }
static int upper(int c) { return (c >= 'A' && c <= 'Z') || (c >= 0xC0 && c <= 0xDE && c != 0xD7); }
static int low(int c) { return upper(c) ? c + 32 : c; }
static int letter(int c) {
    c = low(c);
    return (c >= 'a' && c <= 'z') || (c >= 0xDF && c != 0xF7 && c <= 0xFF);
}
static int vowel(int c) {
    c = low(c);
    return c && (strchr("aeiouy", c) || (c >= 0xE0 && c != 0xE7 && c != 0xF1));
}
/* item i of a '|' separated list */
static void item(buf *b, const char *l, int i) {
    while (i)
        if (*l++ == '|') i--;
    while (*l && *l != '|') ch(b, *l++);
}
static int find(const char *l, const char *w, int n) {
    for (int i = 0;; i++) {
        const char *e = l;
        while (*e && *e != '|') e++;
        if (e - l == n && !memcmp(l, w, n)) return i;
        if (!*e) return -1;
        l = e + 1;
    }
}

static const char UN[] = "zero|um|dois|tr\xEAs|quatro|cinco|seis|sete|oito|nove|dez|onze|doze|treze|quatorze|quinze|"
                         "dezesseis|dezessete|dezoito|dezenove";
static const char TEN[] = "||vinte|trinta|quarenta|cinquenta|sessenta|setenta|oitenta|noventa";
static const char HUN[] = "|cento|duzent|trezent|quatrocent|quinhent|seiscent|setecent|oitocent|novecent";
static const char MON[] = "janeiro|fevereiro|mar\xE7o|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro";
static const char O1[] = "|primeir|segund|terceir|quart|quint|sext|s\xE9tim|oitav|non",
                  O10[] = "|d\xE9"
                          "cim|vig\xE9sim|trig\xE9sim|quadrag\xE9sim|quinquag\xE9sim|sexag\xE9sim|septuag\xE9sim|"
                          "octog\xE9sim|nonag\xE9sim|cent\xE9sim";
static const char FEMN[] = "hora|horas|semana|semanas|vez|vezes|pessoa|pessoas|casa|casas|coisa|coisas|mulher|mulheres|"
                           "menina|meninas|cadeira|cadeiras|p\xE1gina|p\xE1ginas|parte|partes|crian\xE7"
                           "a|crian\xE7"
                           "as|fam\xEDlia|fam\xEDlias|aula|aulas";
static const char AB[] = "dr|dra|sr|sra|srta|prof|profa|av|tel|etc|obs|vc|vcs|pq|tb|tbm|blz|msg|obg|td|hj|q|\xF1";
static const char ABX[] =
    "doutor|doutora|senhor|senhora|senhorita|professor|professora|avenida|telefone|etc\xE9tera|observa\xE7\xE3o|"
    "voc\xEA|voc\xEAs|porque|tamb\xE9m|tamb\xE9m|beleza|mensagem|obrigado|tudo|hoje|que|n\xE3o";
static const char ASW[] = "onu|otan|nasa|fifa|unesco|unicef|pix|enem|sus|cep|detran|ibama|inmetro|sebrae|senai|sesc|"
                          "sesi|usp|unicamp|embrapa|anatel|anvisa|aneel|inpe|opep|ok";
static const char NAMES[] =
    "a|b\xEA|c\xEA|d\xEA|\xE9|\xE9"
    "fi|g\xEA|ag\xE1|i|jota|c\xE1|\xE9li|\xEAme|\xEAni|\xF3|p\xEA|qu\xEA|\xE9rri|\xE9sse|t\xEA|u|v\xEA|d\xE1"
    "blio|xis|\xEDpsilon|z\xEA";

static void b1000(buf *b, int n, int f) {
    if (n >= 100) {
        if (n == 100) {
            put(b, "cem");
            return;
        }
        item(b, HUN, n / 100);
        if (n >= 200) put(b, f ? "as" : "os");
        n %= 100;
        if (!n) return;
        put(b, " e ");
    }
    if (n >= 20) {
        item(b, TEN, n / 10);
        n %= 10;
        if (!n) return;
        put(b, " e ");
    }
    if (f && n == 1)
        put(b, "uma");
    else if (f && n == 2)
        put(b, "duas");
    else
        item(b, UN, n);
}
static void number(buf *b, uint64_t v, int f) {
    if (!v) {
        put(b, "zero");
        return;
    }
    static const uint32_t S[3] = {1000000000u, 1000000u, 1000u};
    int first = 1;
    for (int i = 0; i < 4; i++) {
        uint32_t g = i < 3 ? (uint32_t)(v / S[i]) : (uint32_t)v;
        if (i < 3) v %= S[i];
        if (!g) continue;
        int last = i == 3 || !v;
        if (!first) put(b, last && (g < 100 || g % 100 == 0) ? " e " : " ");
        first = 0;
        if (i < 2) {
            b1000(b, g, 0);
            put(b, i ? (g == 1 ? " milh\xE3o"
                               : " milh\xF5"
                                 "es")
                     : (g == 1 ? " bilh\xE3o"
                               : " bilh\xF5"
                                 "es"));
        } else if (i == 2) {
            if (g > 1) {
                b1000(b, g, f);
                ch(b, ' ');
            }
            put(b, "mil");
        } else
            b1000(b, g, f);
    }
}
static void digits(buf *b, const char *s, int n) {
    for (int i = 0; i < n; i++) {
        if (i) ch(b, ' ');
        item(b, UN, s[i] - '0');
    }
}
/* reads 1.234.567 or 1234567; returns the end and leaves the digits in d (at most 12, else n = -1: read one by one) */
static const char *whole(const char *s, uint64_t *v, int *n) {
    const char *e = s;
    int k = 0;
    while (digit(*e)) e++;
    if (e - s <= 3)
        while (e[0] == '.' && digit(e[1]) && digit(e[2]) && digit(e[3])) e += 4;
    *v = 0;
    for (const char *p = s; p < e; p++)
        if (*p != '.' && (*p != '0' || k)) {
            k++;
            if (k <= 12) *v = *v * 10 + (*p - '0');
        }
    *n = k;
    return e;
}
static void big(buf *b, const char *s, const char *e, uint64_t v, int n, int f) {
    if (n <= 12) {
        number(b, v, f);
        return;
    }
    int sp = 0, on = 0;
    for (; s < e; s++)
        if (*s != '.' && (*s != '0' || on)) {
            on = 1;
            if (sp) ch(b, ' ');
            sp = 1;
            item(b, UN, *s - '0');
        }
}
static void fraction(buf *b, const char *s, int n) {
    if (*s == '0' || n > 3)
        digits(b, s, n);
    else {
        int v = 0;
        while (n--) v = v * 10 + *s++ - '0';
        number(b, v, 0);
    }
}
static int run(const char *s) {
    int n = 0;
    while (digit(s[n])) n++;
    return n;
}

/* a number starting at s (money: after "R$"); returns where the text goes on */
static const char *num(buf *b, const char *s, int money) {
    uint64_t v;
    int n;
    const char *e = whole(s, &v, &n), *q;
    if (money) {
        int c = 0;
        if (*e == ',' && digit(e[1])) {
            c = (e[1] - '0') * 10;
            e += 2;
            if (digit(*e)) c += *e++ - '0';
        }
        const char *we = s;
        while (digit(*we) || (*we == '.' && digit(we[1]))) we++;
        if (v || !c) {
            big(b, s, we, v, n, 0);
            put(b, v == 1 ? " real" : " reais");
        }
        if (c) {
            if (v) put(b, " e ");
            number(b, c, 0);
            put(b, c == 1 ? " centavo" : " centavos");
        }
        return e;
    }
    int r = run(s), fr = *e == ',' ? run(e + 1) : 0;
    q = e + (fr ? fr + 1 : 0);
    while (*q == ' ') q++;
    if (*q == '%') {
        big(b, s, e, v, n, 0);
        if (fr) {
            put(b, " v\xEDrgula ");
            fraction(b, e + 1, fr);
        }
        put(b, " por cento");
        return q + 1;
    }
    if (r <= 2 && s[r] == '/') { /* 25/12, 25/12/2026 */
        int d = 0, m = 0, r2 = run(s + r + 1);
        for (int i = 0; i < r; i++) d = d * 10 + s[i] - '0';
        for (int i = 0; i < r2 && i < 3; i++) m = m * 10 + s[r + 1 + i] - '0';
        const char *p = s + r + 1 + r2;
        int r3 = *p == '/' ? run(p + 1) : 0, y = 0;
        if (r3 != 2 && r3 != 4) r3 = 0;
        const char *z = r3 ? p + 1 + r3 : p;
        if (r2 && r2 <= 2 && d >= 1 && d <= 31 && m >= 1 && m <= 12 && !letter((uint8_t)*z) && !digit(*z)) {
            if (d == 1)
                put(b, "primeiro");
            else
                number(b, d, 0);
            put(b, " de ");
            item(b, MON, m - 1);
            if (r3) {
                for (int i = 0; i < r3; i++) y = y * 10 + p[1 + i] - '0';
                put(b, " de ");
                number(b, y < 100 ? y + 2000 : y, 0);
            }
            return z;
        }
    }
    if (r <= 2 && (s[r] == 'h' || s[r] == ':')) { /* 14h, 14h30, 14:30 */
        int h = 0, m = 0, r2 = run(s + r + 1);
        for (int i = 0; i < r; i++) h = h * 10 + s[i] - '0';
        if (r2 == 2) m = (s[r + 1] - '0') * 10 + s[r + 2] - '0';
        if ((r2 == 0 || r2 == 2) && h <= 24 && m <= 59 && (s[r] == 'h' || r2)) {
            number(b, h, 1);
            put(b, h == 1 ? " hora" : " horas");
            if (m) {
                put(b, " e ");
                number(b, m, 0);
                put(b, m == 1 ? " minuto" : " minutos");
            }
            return s + r + 1 + r2;
        }
    }
    q = s + r;
    if (*q == ' ') q++;
    if ((uint8_t)*q == 0xBA || (uint8_t)*q == 0xAA) { /* 1º, 21ª */
        int o = 0;
        for (int i = 0; i < r && i < 4; i++) o = o * 10 + s[i] - '0';
        char g = (uint8_t)*q == 0xAA ? 'a' : 'o';
        if (o >= 1 && o <= 100) {
            if (o >= 10) {
                item(b, O10, o / 10);
                ch(b, g);
            }
            if (o % 10) {
                if (o >= 10) ch(b, ' ');
                item(b, O1, o % 10);
                ch(b, g);
            }
            return q + 1;
        }
    }
    if (fr) {
        big(b, s, e, v, n, 0);
        put(b, " v\xEDrgula ");
        fraction(b, e + 1, fr);
        return e + 1 + fr;
    }
    q = e;
    while (*q == ' ') q++;
    int k = 0;
    char w[12];
    while (q > e && letter((uint8_t)q[k]) && k < 11) {
        w[k] = q[k];
        k++;
    }
    big(b, s, e, v, n, k && !letter((uint8_t)q[k]) && find(FEMN, w, k) >= 0);
    return e;
}
static void spell(buf *b, const char *w, int n) {
    for (int i = 0; i < n; i++) {
        int c = low((uint8_t)w[i]);
        if (i) ch(b, '-');
        if (c >= 'a' && c <= 'z')
            item(b, NAMES, c - 'a');
        else
            ch(b, c);
    }
}
static void word(buf *b, const char *w, int n, int shout) {
    char l[24];
    int up = 0, vow = 0, cons = 0, worst = 0, pair = 0;
    for (int i = 0; i < n; i++) {
        int c = (uint8_t)w[i];
        if (i < 24) l[i] = low(c);
        up += upper(c);
        if (i && upper(c) && upper((uint8_t)w[i - 1])) pair = 1;
        if (vowel(c)) {
            vow++;
            cons = 0;
        } else if (++cons > worst)
            worst = cons;
    }
    int plural = n > 2 && up == n - 1 && w[n - 1] == 's', m = plural ? n - 1 : n;
    if (n <= 5) {
        int a = find(AB, l, n);
        if (a >= 0) {
            item(b, ABX, a);
            return;
        }
    }
    if (up == n && n >= 2 && !shout) { /* II -> segundo, XVIII -> dezoito (only I, V and X: CD, DVD... stay acronyms) */
        int v = 0, i = 0;
        for (; i < n; i++) {
            int q = w[i] == 'I'   ? 1
                    : w[i] == 'V' ? 5
                    : w[i] == 'X' ? 10
                                  : 0,
                z = i + 1 < n ? (w[i + 1] == 'V'   ? 5
                                 : w[i + 1] == 'X' ? 10
                                                   : 1)
                              : 0;
            if (!q) break;
            v += q < z ? -q : q;
        }
        if (i == n && v > 1 && v < 40) {
            if (v > 10)
                number(b, v, 0);
            else if (v == 10) {
                item(b, O10, 1);
                ch(b, 'o');
            } else {
                item(b, O1, v);
                ch(b, 'o');
            }
            return;
        }
    }
    if (!vow) {
        spell(b, w, m);
        if (plural) ch(b, 's');
        return;
    }
    if ((up == n || plural) && !shout && m >= 2 && m <= 5 && find(ASW, l, m) < 0 && (m <= 3 || worst > 2)) {
        spell(b, w, m);
        if (plural) ch(b, 's');
        return;
    }
    if (pair && up < n && !plural) { /* WebGPU -> web-gê-pê-u */
        for (int i = 0; i < n;) {
            int j = i;
            while (j < n && upper((uint8_t)w[j])) j++;
            int k = j - i;
            if (i) ch(b, '-');
            if (k >= 2) {
                if (j < n) k--;
                spell(b, w + i, k);
                i += k;
            } else {
                j = i + 1;
                while (j < n && !upper((uint8_t)w[j])) j++;
                for (; i < j; i++) ch(b, low((uint8_t)w[i]));
            }
        }
        return;
    }
    for (int i = 0; i < n; i++) ch(b, low((uint8_t)w[i]));
}
static void latin1(const char *u, buf *b) {
    const uint8_t *s = (const uint8_t *)u;
    while (*s) {
        unsigned c = *s++;
        int k = c >= 0xF0 ? 3 : c >= 0xE0 ? 2 : c >= 0xC0 ? 1 : 0;
        if (k) {
            c &= 0x3F >> k;
            while (k-- && (*s & 0xC0) == 0x80) c = c << 6 | (*s++ & 0x3F);
        }
        if (c >= 0x300 && c <= 0x327 && b->n && b->n <= b->max) { /* letter followed by a separate accent */
            uint8_t *p = (uint8_t *)&b->p[b->n - 1];
            static const char V[] = "aeiouAEIOU";
            static const uint8_t A[] = {0xE1, 0xE9, 0xED, 0xF3, 0xFA, 0xC1, 0xC9, 0xCD, 0xD3, 0xDA};
            const char *v = *p ? strchr(V, *p) : NULL;
            int o = *p == 'o' || *p == 'O';
            if (c == 0x327) {
                if (*p == 'c' || *p == 'C') *p = *p == 'c' ? 0xE7 : 0xC7;
            } else if (v && c == 0x303)
                *p = A[v - V] + 2;
            else if (v && c <= 0x302)
                *p = A[v - V] + (c == 0x301 ? 0 : c == 0x300 ? -1 : 1);
            (void)o;
            continue;
        }
        if (c == 0x2013 || c == 0x2014)
            c = '_';
        else if (c == 0x2026)
            c = '.';
        else if (c == 0x201C || c == 0x201D || c == 0xAB || c == 0xBB)
            c = '"';
        else if (c == 0x2018 || c == 0x2019)
            c = '\'';
        else if (c == 0x2010 || c == 0x2011)
            c = '-';
        else if (c == '_' || c > 0xFF || c < 0x20 || c == 0xA0)
            c = ' ';
        ch(b, (char)c);
    }
}
static int letter_id(unsigned char c) {
    static const char T[] =
        " !\"',-.:;?abcdefghijklmnopqrstuvwxyz\xE0\xE1\xE2\xE3\xE7\xE9\xEA\xED\xF3\xF4\xF5\xFA\xFC_";
    const char *p = c ? strchr(T, c) : NULL;
    return p ? (int)(p - T) + 3 : 0;
}
int pt_words(const char *utf8, char *out, int max) {
    static char raw[PT_MAX_TEXT];
    buf r = {raw, 0, sizeof raw - 2}, b = {out, 0, max - 1};
    latin1(utf8, &r);
    if (r.n > r.max) return -1;
    raw[r.n] = raw[r.n + 1] = 0;
    int shout = 1, space = 0;
    for (int i = 0; i < r.n; i++)
        if (letter((uint8_t)raw[i]) && !upper((uint8_t)raw[i])) shout = 0;
    for (const char *s = raw; *s;) {
        int c = (uint8_t)*s, prev = s > raw ? (uint8_t)s[-1] : ' ';
        if (c == ' ') {
            space = b.n > 0;
            s++;
            continue;
        }
        if (c == '(' || c == ')' || c == '[' || c == ']') c = ',';
        if (c == '-') c = '_';
        if (letter(c) || digit(c) || (c == 'R' && s[1] == '$')) {
            if ((space || (digit(prev) != digit(c) && s > raw && (letter(prev) || digit(prev)))) && b.n &&
                b.n <= b.max && !strchr("!\"',.:;?_", out[b.n - 1]))
                ch(&b, ' ');
            space = 0;
            if (c == 'R' && s[1] == '$') {
                const char *q = s + 2;
                while (*q == ' ') q++;
                if (digit(*q)) {
                    s = num(&b, q, 1);
                    continue;
                }
                s += 2;
                continue;
            }
            if (digit(c)) {
                s = num(&b, s, 0);
                continue;
            }
            int n = 0;
            while (letter((uint8_t)s[n]) || (n && s[n] == '-' && letter((uint8_t)s[n + 1]))) n++;
            for (int i = 0, j; i < n; i = j + 1) {
                for (j = i; j < n && s[j] != '-'; j++) {
                }
                if (i) ch(&b, '-');
                word(&b, s + i, j - i, shout);
                if (j == n && !i && s[n] == '.' && n <= 5) {
                    char l[8];
                    for (int k = 0; k < n; k++) l[k] = low((uint8_t)s[k]);
                    if (find(AB, l, n) >= 0) s++;
                }
            }
            s += n;
            continue;
        }
        if (strchr("!\"',.:;?_", c) && !(b.n && b.n <= b.max && out[b.n - 1] == c)) {
            if (c != ',' && b.n && b.n <= b.max && out[b.n - 1] == ',') b.n--;
            if (c != ',' || b.n) ch(&b, c);
        }
        s++;
    }
    if (b.n > b.max) return -1;
    out[b.n] = 0;
    return b.n;
}

int pt_is_letter(int id) { return id >= 13 && id < 52; } /* not a space, a mark or the em dash */
static int ends(char c) { return c == '.' || c == '?' || c == '!'; }
int pt_letters(const char **ps, uint8_t *ids, int max) {
    const char *s = *ps;
    while (*s) { /* one sentence at a time; a long one breaks at the last comma or space that fits */
        int L = 1, words = 0, cut = 0, i = 0;
        ids[0] = 1;
        while (s[i] == ' ') i++;
        for (; s[i] && !ends(s[i]); i++) {
            if (L >= max - 3) {
                if (cut) {
                    L -= i - cut;
                    i = cut;
                }
                break;
            }
            if (s[i] == ' ' || s[i] == ',' || s[i] == ';' || s[i] == ':') cut = i;
            const int id = letter_id((uint8_t)s[i]);
            words |= id >= 13 && s[i] != '_';
            ids[L++] = (uint8_t)id;
        }
        const char end = s[i] && ends(s[i]) ? s[i] : s[i] ? ',' : '.';
        while (L > 1 && ids[L - 1] < 13 && ids[L - 1] != 4 && end != ',' && ids[L - 1] != letter_id('"')) L--;
        ids[L++] = (uint8_t)letter_id((uint8_t)end);
        ids[L++] = 2;
        s += i + (s[i] != 0);
        if (words) {
            *ps = s;
            return L;
        }
    }
    *ps = s;
    return 0;
}
