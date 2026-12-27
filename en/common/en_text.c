#include <ctype.h>
#include <string.h>
#include <stdio.h>
#include "en_text.h"
#include "en_data.h"
int en_is_phone(int id) { return en_kind[id] & 1; }
#ifndef PINGO_IDS_ONLY
en_dictionary en_my_dictionary;
#define DIG(c) ((c) >= '0' && (c) <= '9')
#define LET(c) (isalpha((unsigned char)(c)) != 0)
/* ---------------------------------------------------------------- text -> words */
typedef struct {
    char *o;
    int n, max;
} buf;
static void put(buf *b, const char *s) {
    while (*s) {
        if (b->n < b->max - 1) b->o[b->n] = *s;
        b->n++;
        s++;
    }
}
static void word(buf *b, const char *s) {
    if (b->n && b->n < b->max && b->o[b->n - 1] != ' ') put(b, " ");
    put(b, s);
}
static const char *U[] = {"zero",     "one",     "two",     "three",     "four",     "five",    "six",
                          "seven",    "eight",   "nine",    "ten",       "eleven",   "twelve",  "thirteen",
                          "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"},
                  *D[] = {"", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"};
static const char *OU[] = {"zeroth",    "first",     "second",      "third",      "fourth",
                           "fifth",     "sixth",     "seventh",     "eighth",     "ninth",
                           "tenth",     "eleventh",  "twelfth",     "thirteenth", "fourteenth",
                           "fifteenth", "sixteenth", "seventeenth", "eighteenth", "nineteenth"},
                  *OD[] = {"",         "",         "twentieth",  "thirtieth", "fortieth",
                           "fiftieth", "sixtieth", "seventieth", "eightieth", "ninetieth"};
static const char *MONTHS[] = {"January", "February", "March",     "April",   "May",      "June",
                               "July",    "August",   "September", "October", "November", "December"};
static void num(buf *b, unsigned long long v, int ord) {
    static const struct {
        unsigned long long v;
        const char *n;
    } G[] = {{1000000000000ULL, "trillion"},
             {1000000000, "billion"},
             {1000000, "million"},
             {1000, "thousand"},
             {100, "hundred"}};
    for (int i = 0; i < 5; i++)
        if (v >= G[i].v) {
            num(b, v / G[i].v, 0);
            word(b, G[i].n);
            v %= G[i].v;
            if (!v) {
                if (ord) put(b, "th");
                return;
            }
        }
    if (v < 20) {
        word(b, ord ? OU[v] : U[v]);
        return;
    }
    if (v % 10) {
        word(b, D[v / 10]);
        word(b, ord ? OU[v % 10] : U[v % 10]);
    } else
        word(b, ord ? OD[v / 10] : D[v / 10]);
}
static void digits(buf *b, const char *s, int n) {
    for (int i = 0; i < n; i++)
        if (DIG(s[i])) word(b, U[s[i] - '0']);
}
static void year(buf *b, int y) {
    int a = y / 100, r = y % 100;
    if (y % 1000 < 10 || y < 1100 || y > 2099) {
        num(b, y, 0);
        return;
    }
    num(b, a, 0);
    if (!r)
        word(b, "hundred");
    else {
        if (r < 10) word(b, "oh");
        num(b, r, 0);
    }
}
static int ci(const char *s, const char *w) {
    int i = 0;
    for (; w[i]; i++)
        if (tolower((unsigned char)s[i]) != w[i]) return 0;
    return i;
}
static int whole(const char *s, const char *w) {
    int n = ci(s, w);
    return n && !LET(s[n]) && !DIG(s[n]) ? n : 0;
}
static int month_at(const char *s, int n) {
    for (int m = 0; m < 12; m++) {
        const char *q = MONTHS[m];
        int l = strlen(q);
        if (n == l && !strncmp(s, q, l)) return m + 1;
        if ((n == 3 || (n == 4 && m == 8)) && !strncmp(s, m == 8 && n == 4 ? "Sept" : q, n) && m != 4) return m + 1;
    }
    return 0;
}
static const struct {
    const char *a, *b;
} AB[] = {{"Mr.", "Mister"},
          {"Mrs.", "Missus"},
          {"Ms.", "Miz"},
          {"Dr.", "Doctor"},
          {"Prof.", "Professor"},
          {"St.", "Saint"},
          {"vs.", "versus"},
          {"etc.", "et cetera"},
          {"e.g.", "for example"},
          {"i.e.", "that is"},
          {"Jr.", "Junior"},
          {"Sr.", "Senior"},
          {"approx.", "approximately"},
          {"Inc.", "Incorporated"},
          {"Ltd.", "Limited"},
          {"Co.", "Company"},
          {"Ave.", "Avenue"},
          {"Blvd.", "Boulevard"},
          {"dept.", "department"},
          {"Gen.", "General"},
          {"Capt.", "Captain"},
          {"Lt.", "Lieutenant"},
          {"Sen.", "Senator"},
          {"Gov.", "Governor"},
          {"Rev.", "Reverend"},
          {"Mt.", "Mount"},
          {"w/o", "without"},
          {"w/", "with"}};
static const struct {
    const char *a, *one, *many;
} UN[] = {{"km/h", "kilometer per hour", "kilometers per hour"},
          {"mph", "mile per hour", "miles per hour"},
          {"kph", "kilometer per hour", "kilometers per hour"},
          {"km", "kilometer", "kilometers"},
          {"cm", "centimeter", "centimeters"},
          {"mm", "millimeter", "millimeters"},
          {"ms", "millisecond", "milliseconds"},
          {"kg", "kilogram", "kilograms"},
          {"mg", "milligram", "milligrams"},
          {"g", "gram", "grams"},
          {"m", "meter", "meters"},
          {"ml", "milliliter", "milliliters"},
          {"L", "liter", "liters"},
          {"lbs", "pound", "pounds"},
          {"lb", "pound", "pounds"},
          {"oz", "ounce", "ounces"},
          {"ft", "foot", "feet"},
          {"GHz", "gigahertz", "gigahertz"},
          {"MHz", "megahertz", "megahertz"},
          {"kHz", "kilohertz", "kilohertz"},
          {"Hz", "hertz", "hertz"},
          {"KB", "kilobyte", "kilobytes"},
          {"MB", "megabyte", "megabytes"},
          {"GB", "gigabyte", "gigabytes"},
          {"TB", "terabyte", "terabytes"},
          {"kW", "kilowatt", "kilowatts"},
          {"W", "watt", "watts"},
          {"V", "volt", "volts"},
          {"hrs", "hour", "hours"},
          {"hr", "hour", "hours"},
          {"min", "minute", "minutes"},
          {"sec", "second", "seconds"}};
static const char *mult(const char *s, int *n) { /* 2.5M, 3 million */
    static const char *W[] = {"thousand", "million", "billion", "trillion"};
    const char *q = s + (*s == ' ');
    for (int i = 0; i < 4; i++) {
        int k = whole(q, W[i]);
        if (k) {
            *n = q - s + k;
            return W[i];
        }
    }
    const char *p = "KMBT", *f = *s == 'k' ? p : *s ? strchr(p, *s) : 0;
    if (f && !LET(s[1]) && !DIG(s[1])) {
        *n = 1;
        return W[f - p];
    }
    return 0;
}
/* a number starts at s; returns how many characters were used */
static int number(buf *b, const char *s, int money, int month, int prev_year) {
    static const char *MO[] = {"", "dollar", "euro", "pound", "yen"}, *CE[] = {"", "cent", "cent", "pence", "sen"};
    char raw[24];
    int i = 0, n = 0, commas = 0;
    while (DIG(s[i]) || (s[i] == ',' && DIG(s[i + 1]) && DIG(s[i + 2]) && DIG(s[i + 3]) && !DIG(s[i + 4]) && n &&
                         n % 3 + 1 > 0 && (commas || n <= 3))) {
        if (s[i] == ',')
            commas++;
        else if (n < 18)
            raw[n++] = s[i];
        else {
            digits(b, s, i);
            return i;
        }
        i++;
    }
    if (n >= 0 && n < (int)sizeof raw) raw[n] = 0;
    unsigned long long v = 0;
    for (int k = 0; k < n; k++) v = v * 10 + (raw[k] - '0');
    int k, l;
    if (!money && !commas) {
        if (n == 3 && s[i] == '-' && DIG(s[i + 1]) && DIG(s[i + 2]) && DIG(s[i + 3]) &&
            (s[i + 4] == '-' || (DIG(s[i + 4]) && !DIG(s[i + 5])))) {
            digits(b, s, 3);
            put(b, ",");
            i++;
            while (DIG(s[i]) || (s[i] == '-' && DIG(s[i + 1]))) {
                if (s[i] == '-')
                    put(b, ",");
                else
                    digits(b, s + i, 1);
                i++;
            }
            return i;
        }                                                                                /* phone number */
        if (n <= 2 && s[i] == ':' && DIG(s[i + 1]) && DIG(s[i + 2]) && !DIG(s[i + 3])) { /* 3:45 p.m. */
            int mi = (s[i + 1] - '0') * 10 + s[i + 2] - '0';
            i += 3;
            num(b, v, 0);
            const char *q = s + i + (s[i] == ' ');
            int ap = (q[0] == 'a' || q[0] == 'A' || q[0] == 'p' || q[0] == 'P') &&
                     ((q[1] | 32) == 'm' ? !LET(q[2]) : q[1] == '.' && (q[2] | 32) == 'm');
            if (mi && mi < 10) word(b, "oh");
            if (mi)
                num(b, mi, 0);
            else if (!ap)
                word(b, v > 12 ? "hundred" : "o'clock");
            return i;
        }
        if (n <= 2 && s[i] == '/' && DIG(s[i + 1]) && v) { /* 12/18, 12/18/2026, 1/2 */
            int d = 0, j = i + 1;
            for (; DIG(s[j]); j++) d = d < 100000 ? d * 10 + s[j] - '0' : d;
            int y = 0, jy = j;
            if (s[j] == '/' && DIG(s[j + 1])) {
                jy++;
                for (; DIG(s[jy]); jy++) y = y < 100000 ? y * 10 + s[jy] - '0' : y;
            }
            if (v == 1 && d == 2 && !y) {
                word(b, "one half");
                return j;
            }
            if ((v == 1 || v == 3) && d == 4 && !y) {
                word(b, v == 1 ? "one quarter" : "three quarters");
                return j;
            }
            if (v <= 12 && d >= 1 && d <= 31 && j - i <= 3) {
                word(b, MONTHS[v - 1]);
                num(b, d, 1);
                if (y) {
                    put(b, ",");
                    year(b, y < 100 ? 2000 + y : y);
                }
                return jy;
            }
        }
        if ((l = whole(s + i, "st")) || (l = whole(s + i, "nd")) || (l = whole(s + i, "rd")) ||
            (l = whole(s + i, "th"))) {
            num(b, v, 1);
            return i + l;
        }
        if (month && n <= 2 && v >= 1 && v <= 31 && s[i] != ':' && s[i] != '%') {
            num(b, v, 1);
            return i;
        }
        if ((s[i] == 's' || (s[i] == '\'' && s[i + 1] == 's')) && !LET(s[i + 1 + (s[i] == '\'')]) && v % 10 == 0 &&
            (n == 4 || n == 2)) {
            if (n == 4 && v % 100 == 0) {
                num(b, v / 100, 0);
                word(b, "hundreds");
            } else {
                if (n == 4) num(b, v / 100, 0);
                if (v % 100 < 20)
                    word(b, v % 100 ? "tens" : "zeros");
                else {
                    word(b, D[v % 100 / 10]);
                    b->n--;
                    put(b, "ies");
                }
            }
            return i + 1 + (s[i] == '\'');
        }
        if (n > 1 && raw[0] == '0') {
            digits(b, s, n);
            return i;
        }
        if (n == 4 && v >= 1100 && v <= 2099 && (month || prev_year || v >= 1900) && s[i] != '%' &&
            !(s[i] == '.' && DIG(s[i + 1])) && !LET(s[i])) {
            year(b, v);
            return i;
        }
    }
    int fr = s[i] == '.' && DIG(s[i + 1]) ? i + 1 : 0, fe = fr;
    if (fr)
        while (DIG(s[fe])) fe++;
    const char *m = mult(s + (fr ? fe : i), &k);
    if (money && !m && fr && fe - fr == 2) {
        int c = (s[fr] - '0') * 10 + s[fr + 1] - '0';
        if (v || !c) {
            num(b, v, 0);
            word(b, MO[money]);
            if (v != 1 && money != 4) put(b, "s");
        }
        if (c) {
            if (v) word(b, "and");
            num(b, c, 0);
            word(b, CE[money]);
            if (c != 1 && money < 3) put(b, "s");
        }
        return fe;
    }
    if (!money && fr && s[fe] == '.' && DIG(s[fe + 1])) {
        num(b, v, 0);
        while (s[i] == '.' && DIG(s[i + 1])) {
            word(b, "point");
            int j = ++i;
            while (DIG(s[i])) i++;
            digits(b, s + j, i - j);
        }
        return i;
    } /* 2.0.1 */
    num(b, v, 0);
    if (fr) {
        word(b, "point");
        digits(b, s + fr, fe - fr);
        i = fe;
    }
    if (m) {
        word(b, m);
        i += k;
    }
    if (money) {
        word(b, MO[money]);
        if ((v != 1 || fr || m) && money != 4) put(b, "s");
        return i;
    }
    if (s[i] == '%') {
        word(b, "percent");
        return i + 1;
    }
    if ((unsigned char)s[i] == 0xC2 && (unsigned char)s[i + 1] == 0xB0) {
        word(b, v == 1 ? "degree" : "degrees");
        i += 2;
        if ((s[i] == 'F' || s[i] == 'C') && !LET(s[i + 1])) {
            word(b, s[i] == 'F' ? "Fahrenheit" : "Celsius");
            i++;
        }
        return i;
    }
    int sp = s[i] == ' ' && !m;
    for (unsigned u = 0; u < sizeof UN / sizeof *UN; u++) {
        l = strlen(UN[u].a);
        if (!strncmp(s + i + sp, UN[u].a, l) && !LET(s[i + sp + l]) && !DIG(s[i + sp + l]) &&
            !(sp && l == 1 && *UN[u].a != 'g')) {
            word(b, v == 1 && !fr ? UN[u].one : UN[u].many);
            return i + sp + l;
        }
    }
    if ((s[i] == '-' ||
         ((unsigned char)s[i] == 0xE2 && (unsigned char)s[i + 1] == 0x80 && (unsigned char)s[i + 2] == 0x93)) &&
        DIG(s[i + (s[i] == '-' ? 1 : 3)])) {
        word(b, "to");
        return i + (s[i] == '-' ? 1 : 3);
    }
    if (LET(s[i])) put(b, " ");
    return i;
}
int en_words(const char *s, char *out, int max) {
    buf b = {out, 0, max};
    int month = 0, yr = 0;
    const char *z = s;
    while (*s && b.n < max) {
        unsigned char c = *s;
        int l = 0, start = s == z || !(LET(s[-1]) || DIG(s[-1]));
        if (start) {
            for (unsigned i = 0; i < sizeof AB / sizeof *AB; i++)
                if (!strncmp(s, AB[i].a, l = strlen(AB[i].a)) && !(AB[i].a[l - 1] == '.' && LET(s[l]))) {
                    if (b.n && out[b.n - 1] != ' ') put(&b, " ");
                    put(&b, AB[i].b);
                    s += l;
                    month = 0;
                    if (!*s) put(&b, ".");
                    goto next;
                }
        }
        if (start && (c == 'a' || c == 'A' || c == 'p' || c == 'P') &&
            ((s[1] == '.' && (s[2] | 32) == 'm' && !LET(s[3])) || ((s[1] | 32) == 'm' && !LET(s[2]))) && s > z &&
            (DIG(s[-1]) || (s[-1] == ' ' && s - 1 > z && (DIG(s[-2]) || s[-2] == 'k')))) {
            word(&b, (c | 32) == 'a' ? "^a ^m" : "^p ^m");
            int dot = s[1] == '.';
            s += dot ? 3 + (s[3] == '.') : 2;
            if (dot && s[-1] == '.') {
                const char *q = s;
                while (*q == ' ' || *q == '"') q++;
                if (!*q || (q > s && isupper((unsigned char)*q))) put(&b, ".");
            }
            continue;
        }
        if (DIG(c)) {
            if (b.n && out[b.n - 1] != ' ') put(&b, " ");
            s += number(&b, s, 0, month, yr);
            month = 0;
            yr = 0;
            if (LET(*s)) put(&b, " ");
            continue;
        }
        if (LET(c)) {
            l = 0;
            while (LET(s[l]) || (s[l] == '\'' && LET(s[l + 1]))) l++;
            int dots = l == 1 && s[1] == '.' && LET(s[2]) && s[3] == '.'; /* U.S.A. */
            if (dots) {
                while (LET(s[0]) && s[1] == '.') {
                    char w[3] = {'^', (char)tolower((unsigned char)*s), 0};
                    word(&b, w);
                    s += 2;
                }
                {
                    const char *q = s;
                    while (*q == ' ') q++;
                    if (!*q) put(&b, ".");
                }
                continue;
            }
            if (l == 2 && whole(s, "no") && s[2] == '.' && (DIG(s[3]) || (s[3] == ' ' && DIG(s[4])))) {
                word(&b, "number");
                s += 3;
                month = 0;
                continue;
            }
            if (start && l < 4 && s[l] == '&' && isupper((unsigned char)s[l + 1])) {
                int u = 1;
                for (int i = 0; i < l; i++) u &= isupper((unsigned char)s[i]) != 0;
                if (u) {
                    for (int i = 0; i < l; i++) {
                        char w[3] = {'^', (char)tolower((unsigned char)s[i]), 0};
                        word(&b, w);
                    }
                    s += l;
                    month = 0;
                    continue;
                }
            } /* AT&T */
            int m = month_at(s, l);
            if (b.n && b.n < max && out[b.n - 1] != ' ' && s > z && DIG(s[-1])) put(&b, " ");
            for (int i = 0; i < l; i++) {
                char w[2] = {s[i], 0};
                if (!(m && l < 5 && i >= 0 && strlen(MONTHS[m - 1]) > (size_t)l)) put(&b, w);
            }
            if (m && strlen(MONTHS[m - 1]) > (size_t)l) {
                put(&b, MONTHS[m - 1]);
                if (s[l] == '.') l++;
            }
            yr = whole(s, "in") || whole(s, "since") || whole(s, "by") || whole(s, "of") || whole(s, "year") ||
                 whole(s, "from");
            if (l) month = m;
            s += l;
            goto next;
        }
        if (c == ' ' || c == '\t') {
            if (b.n && out[b.n - 1] != ' ') put(&b, " ");
            s++;
            continue;
        }
        if (c == '\n' || c == '\r') {
            if (b.n && !strchr(".?!,;", out[b.n - 1])) {
                while (b.n && out[b.n - 1] == ' ') b.n--;
                if (b.n && !strchr(".?!", out[b.n - 1])) put(&b, ".");
            }
            put(&b, " ");
            s++;
            continue;
        }
        {
            int cur = c == '$'                                      ? 1
                      : c == 0xE2 && !strncmp(s, "\xE2\x82\xAC", 3) ? 2
                      : c == 0xC2 && (unsigned char)s[1] == 0xA3    ? 3
                      : c == 0xC2 && (unsigned char)s[1] == 0xA5    ? 4
                                                                    : 0;
            l = cur == 1 ? 1 : cur == 2 ? 3 : 2;
            if (cur && DIG(s[l])) {
                if (b.n && out[b.n - 1] != ' ') put(&b, " ");
                s += l;
                s += number(&b, s, cur, 0, 0);
                month = 0;
                if (LET(*s)) put(&b, " ");
                continue;
            }
        }
        if (c == '\'' && b.n && LET(out[b.n - 1]) && LET(s[1]))
            put(&b, "'");
        else if (c == '#' && DIG(s[1]))
            word(&b, "number ");
        else if (c == '&')
            word(&b, "and ");
        else if (c == '+')
            word(&b, "plus ");
        else if (c == '=')
            word(&b, "equals ");
        else if (c == '%')
            word(&b, "percent ");
        else if (c == '@')
            word(&b, "at ");
        else if (c == '/')
            put(&b, start || !LET(s[1]) ? " " : " slash ");
        else if (c == '-' && start && DIG(s[1]))
            word(&b, "minus ");
        else if (c == '-' && s > z && s[-1] == ' ')
            put(&b, ", ");
        else if (c == '-' || c == '_' || c == '*')
            put(&b, " ");
        else if (c == '.' && s[1] == '.') {
            while (s[1] == '.') s++;
            put(&b, ".");
        } else if (c == '.' && LET(s[1]) && !start)
            word(&b, "dot ");
        else if (c == '.' || c == '?' || c == '!' || c == ',' || c == ';') {
            char w[2] = {c, 0};
            while (b.n && out[b.n - 1] == ' ') b.n--;
            put(&b, w);
        } else if (c == ':' || c == '(' || c == ')') {
            while (b.n && out[b.n - 1] == ' ') b.n--;
            if (b.n && !strchr(".?!,;", out[b.n - 1])) put(&b, ", ");
        } else if (c >= 0x80) {
            unsigned cp = c >= 0xF0   ? 0
                          : c >= 0xE0 ? (c & 15) << 12 | (s[1] & 63) << 6 | (s[1] ? s[2] & 63 : 0)
                                      : (c & 31) << 6 | (s[1] & 63);
            l = c >= 0xF0 ? 4 : c >= 0xE0 ? 3 : 2;
            for (int i = 1; i < l; i++)
                if (!s[i]) {
                    l = i;
                    break;
                }
            static const char T[] = "AAAAAAACEEEEIIIIDNOOOOO*OUUUUYTsaaaaaaaceeeeiiiidnooooo/ouuuuyty";
            if (cp >= 0xC0 && cp < 0x100) {
                char w[2] = {T[cp - 0xC0], 0};
                put(&b, w);
            } else if (cp == 0x2019 && s > z && LET(s[-1]) && LET(s[l]))
                put(&b, "'");
            else if (cp == 0x2014 || cp == 0x2013) {
                while (b.n && out[b.n - 1] == ' ') b.n--;
                put(&b, ", ");
            } else if (cp == 0x2026)
                put(&b, ".");
            else if (cp == 0xB0)
                word(&b, "degrees ");
            else if (cp == 0xA0)
                put(&b, " ");
            s += l;
            continue;
        }
        s++;
        continue;
    next:;
    }
    if (b.n >= max) return -1;
    out[b.n] = 0;
    return b.n;
}
/* ---------------------------------------------------------------- words -> phones */
static int rules(const char *w, int n, uint8_t *o);
/* bit reader and canonical Huffman codes */
typedef struct {
    const uint8_t *p;
    uint32_t b;
} bits;
static int code(bits *r, const uint16_t *sym, const uint16_t *n) {
    int c = 0, first = 0, at = 0;
    for (int l = 1; l < 16; l++) {
        c |= r->p[r->b >> 3] >> (7 - (r->b & 7)) & 1;
        r->b++;
        const int k = n[l];
        if (c - first < k) return sym[at + c - first];
        at += k;
        first = (first + k) << 1;
        c <<= 1;
    }
    return 0;
}
static int raw(bits *r, int n) {
    int v = 0;
    while (n--) {
        v = v << 1 | (r->p[r->b >> 3] >> (7 - (r->b & 7)) & 1);
        r->b++;
    }
    return v;
}
static uint32_t hash(const char *w, uint32_t x) {
    for (; *w; w++) x = (x ^ (uint8_t)*w) * 16777619u;
    x ^= x >> 15;
    x *= 0x85ebca6bu;
    return x ^ x >> 13;
}
typedef struct {
    const int16_t *block_at;
    const uint8_t *entries;
    const uint16_t *s0, *n0, *s2, *n2, *s3, *n3;
    uint32_t nblocks, block_step;
} dic;
#ifndef EN_NO_DICTIONARY
static const dic builtin = {en_block_at, en_entries, en_hs0, en_hn0,      en_hs2,
                            en_hn2,      en_hs3,     en_hn3, EN_N_BLOCKS, EN_BLOCK_STEP};
#endif
static dic opened[2]; /* files: 0 the user's own words, 1 instead of the built-in dictionary */
enum { END = 63, CHECK = 62, RICE = 7, MAXS = 60 };
static uint32_t u32(const uint8_t *p) { return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }
int en_open(int slot, const void *file, uint32_t n) {
    if (slot < 0 || slot > 1) return -1;
    memset(&opened[slot], 0, sizeof *opened);
    if (!file) return 0;
    const uint8_t *p = file;
    if (((uintptr_t)p & 3) || n < 140 || memcmp(p, "PDIC", 4)) return -1;
    const uint32_t t = u32(p + 12), nb = u32(p + 20);
    if (u32(p + 4) != 1 || u32(p + 8) != EN_RULES) return -2;
    if (t > n || t < 140 || (t & 3)) return -3;
    uint32_t h = 2166136261u;
    for (uint32_t i = 20; i < t; i++) h = (h ^ p[i]) * 16777619u;
    const uint16_t *q = (const uint16_t *)(p + 32), *a = (const uint16_t *)(p + 40);
    const uint32_t k = q[0] + q[1] + q[2];
    if (h != u32(p + 16) || !nb || nb > t / 2 || 136 + 2 * (k + nb) > t) return -3;
    const uint16_t *s = a + 48;
    opened[slot] = (dic){(const int16_t *)(s + k),
                         (const uint8_t *)(s + k + nb),
                         s,
                         a,
                         s + q[0],
                         a + 16,
                         s + q[0] + q[1],
                         a + 32,
                         nb,
                         u32(p + 24)};
    return (int)u32(p + 28);
}
/* words are not spelled out: a hash picks one of the buckets (about 16 words) and a 12-bit fingerprint, the word in it;
 * entries that a known word could be mistaken for carry 16 more bits. Each entry says what to fix in the rules' answer
 */
static int look(const dic *d, const char *w, uint8_t *o) {
    const uint32_t h = hash(w, 2166136261u), a = (uint32_t)((uint64_t)h * d->nblocks >> 32);
    const int fp = h & 4095;
    bits r = {d->entries + (long)a * (long)d->block_step + d->block_at[a], 0};
    int f = 0;
    for (int i = code(&r, d->s0, d->n0); i > 0; i--) {
        while (raw(&r, 1)) f += 1 << RICE;
        f += raw(&r, RICE);
        if (f > fp) return 0;
        int hit = f == fp, s = code(&r, d->s2, d->n2), m = 0, at = 0, len = 0;
        uint8_t b[96];
        if (s == CHECK) {
            if (raw(&r, 16) != (int)(hash(w, 77) & 0xffff)) hit = 0;
            s = code(&r, d->s2, d->n2);
        }
        if (hit) {
            char t[44];
            for (int y = 0; w[y] && len < 42; y++)
                if (w[y] >= 'a' && w[y] <= 'z') t[len++] = w[y];
            m = rules(t, len, b);
            len = 0;
        }
        for (; s != END; s = code(&r, d->s2, d->n2)) {
            const int op = code(&r, d->s3, d->n3);
            if (hit) {
                while (s-- && at < m && len < MAXS) o[len++] = b[at++];
                if (op > 1 && len < MAXS) o[len++] = op >> 1;
                if (!(op & 1)) at++;
            }
        }
        if (hit) {
            while (at < m && len < MAXS) o[len++] = b[at++];
            return len;
        }
    }
    return 0;
}
static int find(const char *w, uint8_t *o) {
    int n;
    if (en_my_dictionary && (n = en_my_dictionary(w, o)) > 0) return n;
    if (opened[0].entries && (n = look(&opened[0], w, o))) return n;
    if (opened[1].entries) return look(&opened[1], w, o);
#ifndef EN_NO_DICTIONARY
    return look(&builtin, w, o);
#else
    return 0;
#endif
}
static int copy(const uint8_t *p, uint8_t *o) {
    int n = 0;
    while (p[n]) {
        o[n] = p[n];
        n++;
    }
    return n;
}
static int join(uint8_t *o, int n, char k) {
    int e = o[n - 1], td = e == EN_T || e == EN_D;
    if (k == 'G') {
        o[n++] = EN_I;
        o[n++] = EN_NG;
        return n;
    }
    int soft = k == 'D' ? td : en_sib[e], hard = k == 'D' ? en_unvoiced[e] || (en_sib[e] && e != EN_Z) : en_unvoiced[e];
    if (soft) {
        o[n++] = EN_IH;
        o[n++] = k == 'D' ? EN_D : EN_Z;
        return n;
    }
    if (k == 'D' && en_sib[e]) hard = en_sib[e] == 2;
    o[n++] = k == 'D' ? (hard ? EN_T : EN_D) : hard ? EN_S : EN_Z;
    return n;
}
static inline int ones(const uint8_t *p, int n, int bit) {
    int c = 0;
    for (; n >= 8; n -= 8, p += 8) {
        uint64_t v;
        memcpy(&v, p, 8);
        c += (int)(((v >> bit & 0x0101010101010101ull) * 0x0101010101010101ull) >> 56);
    }
    while (n--) c += *p++ >> bit & 1;
    return c;
}
/* each letter walks down a tree of contexts (next letter, previous letter, next, ...); the deepest node with a sound
 * wins */
static int rules(const char *w, int n, uint8_t *o) {
    static const int8_t STEP[] = {0, 1, -1, 2, -2, 3, -3, 4};
    int m = 0;
    for (int i = 0; i < n && m < 60; i++) {
        int at = 0, best = -1;
        for (int k = 0; k < 8; k++) {
            const int j = i + STEP[k], c = j < 0 ? 26 : j >= n ? 27 : w[j] - 'a';
            while ((en_node[at] & 31) != c && !(en_node[at] & 32)) at++;
            const int v = en_node[at];
            if ((v & 31) != c) break;
            if (v & 128) best = at;
            if (!(v & 64)) break;
            int g = en_node_children[at >> 5] + ones(en_node + (at & ~31), at & 31, 6) + 1;
            at = en_child_at[g >> 3];
            for (g &= 7; g; at++) g -= en_node[at] >> 5 & 1;
        }
        if (best >= 0)
            m += copy(
                en_sound_ids +
                    en_sound_at[en_node_sound[en_node_sounds[best >> 5] + ones(en_node + (best & ~31), best & 31, 7)]],
                o + m);
    }
    int one = -1, two = -1, full = -1, first = -1;
    for (int i = 0; i < m; i++)
        if (en_kind[o[i]] & 2) {
            int s = en_kind[o[i]] >> 4;
            if (first < 0) first = i;
            if (s == 1) {
                if (one < 0)
                    one = i;
                else
                    o[i] = en_stress2[o[i]];
            }
            if (s == 2 && two < 0) two = i;
            if (!(en_kind[o[i]] & 4) && full < 0) full = i;
        }
    if (one < 0 && first >= 0) {
        int j = two >= 0 ? two : full >= 0 ? full : first;
        o[j] = en_stress1[o[j]];
    }
    return m;
}
int en_pronounce(const char *w0, int n, int verb, uint8_t *o) {
    char w[40];
    if (n > 34) n = 34;
    memcpy(w, w0, n);
    w[n] = 0;
    int f;
    if (verb) {
        w[n] = '~';
        w[n + 1] = 0;
        if ((f = find(w, o))) return f;
        w[n] = 0;
    }
    if ((f = find(w, o))) return f;
    char *q = strchr(w, '\'');
    if (q) {
        int a = q - w;
        if (a && !strcmp(q, "'s")) {
            int m = en_pronounce(w, a, 0, o);
            return m ? join(o, m, 'S') : 0;
        }
        if (a && !q[1]) return en_pronounce(w, a, 0, o);
        char x[40];
        int m = 0;
        for (int i = 0; i < n; i++)
            if (w[i] != '\'') x[m++] = w[i];
        return en_pronounce(x, m, 0, o);
    }
    char x[40];
    struct {
        int cut;
        const char *add;
        char k;
    } S[5];
    int c = 0;
#define END(e, l) (n > (l) && !strcmp(w + n - strlen(e), e))
    if (END("ies", 4)) {
        S[c].cut = 3;
        S[c].add = "y";
        S[c++].k = 'S';
    }
    if (END("ing", 6)) {
        S[c].cut = 3;
        S[c].add = "";
        S[c++].k = 'G';
        S[c].cut = 3;
        S[c].add = "e";
        S[c++].k = 'G';
    }
    if (END("ed", 5)) {
        S[c].cut = 2;
        S[c].add = "";
        S[c++].k = 'D';
        S[c].cut = 1;
        S[c].add = "";
        S[c++].k = 'D';
    }
    if (END("s", 4) && w[n - 2] != 's') {
        S[c].cut = 1;
        S[c].add = "";
        S[c++].k = 'S';
    }
    for (int i = 0; i < c; i++) {
        memcpy(x, w, n - S[i].cut);
        strcpy(x + n - S[i].cut, S[i].add);
        if ((f = find(x, o))) return join(o, f, S[i].k);
    }
    if (n > 4 && w[n - 1] == 's' && !strchr("siu", w[n - 2]))
        return join(o, rules(w, n - 1, o), 'S'); /* not known: read the singular, then add the ending */
    return rules(w, n, o);
}
static int is(const char *w, int n, const char *list) {
    const char *p = list;
    while (*p) {
        int l = strcspn(p, " ");
        if (l == n && !strncmp(p, w, n)) return 1;
        p += l + (p[l] == ' ');
    }
    return 0;
}
int en_phones(const char **ps, uint8_t *ids, int max) {
    const char *s = *ps;
    int L = 0, some = 0, cut = 0, verb = 0, prev_t = 0, prev_word = 0;
    const char *cut_s = s;
    char pw[4] = "";
    ids[L++] = EN_BOS;
    while (*s && strchr(" ,.;?!", *s)) s++;
    if (!*s) {
        *ps = s;
        return 0;
    }
    while (*s && !strchr(".?!", *s)) {
        if (*s == ' ') {
            s++;
            continue;
        }
        if (*s == ',' || *s == ';') {
            if (some && en_is_phone(ids[L - 1])) ids[L++] = *s == ',' ? EN_COMMA : EN_SEMICOLON;
            s++;
            cut = L;
            cut_s = s;
            prev_word = 0;
            verb = 0;
            continue;
        }
        if (!LET(*s) && *s != '^') {
            s++;
            continue;
        }
        char w[40];
        uint8_t o[96];
        int n = 0, up = 1, m = 0, l = 0, vow = 0;
        int let = *s == '^', pl = 0;
        if (let) s++;
        while (LET(s[l]) || (s[l] == '\'' && LET(s[l + 1]))) {
            if (n < 34) {
                w[n] = tolower((unsigned char)s[l]);
                if (strchr("aeiouy", w[n])) vow = 1;
                n++;
            }
            if (islower((unsigned char)s[l]) && !(s[l] == 's' && l && (!LET(s[l + 1])))) up = 0;
            l++;
        }
        w[n] = 0;
        s += l;
        if (!n) continue;
        if (up && n > 1 && w[n - 1] == 's' && s[-1] == 's') {
            pl = 1;
            n--;
            if (w[n - 1] == '\'') n--;
            w[n] = 0;
        } /* GPUs, IBM's */
        char cw[42];
        cw[0] = '^';
        strcpy(cw + 1, w);
        if (up && n > 1) m = find(cw, o);
        if (m)
            ;
        else if (let || (up && n > 1 && (n < 4 || !vow)) || (n == 1 && (pl || (strcmp(w, "a") && strcmp(w, "i"))))) {
            for (int i = 0; i < n && i < 8; i++)
                if (w[i] != '\'') m += copy(en_letter + en_letter_at[w[i] - 'a'], o + m);
        } else
            m = en_pronounce(w, n, verb, o);
        if (pl && m) m = join(o, m, 'S');
        if (!m) continue;
        int fv = en_kind[o[0]] & 2;
        if (prev_word && fv) { /* the previous word meets a vowel */
            uint8_t *e = ids + L - 1;
            if (!strcmp(pw, "the") && *e == EN_SCHWA)
                *e = EN_I;
            else if (!strcmp(pw, "to") && *e == EN_SCHWA)
                *e = EN_U;
            else if (prev_t && *e == EN_T)
                *e = EN_FLAP;
            else if (en_link[*e]) {
                *e = en_link[*e];
                ids[L++] = EN_R;
            }
        }
        if (L + m + 5 > max) {
            if (cut > 8) {
                L = cut;
                s = cut_s;
            } else
                s -= l;
            break;
        }
        if (prev_word) ids[L++] = EN_SP;
        memcpy(ids + L, o, m);
        L += m;
        some = 1;
        prev_word = 1;
        prev_t = is(w, n, "it at");
        verb = is(w, n,
                  "to i you we they will would can could should must may might let's don't didn't not cannot can't "
                  "won't i'll we'll you'll they'll");
        memcpy(pw, w, 3);
        pw[3] = 0;
        if (n > 3) pw[0] = 0;
    }
    if (!some) {
        while (*s && strchr(".?!", *s)) s++;
        *ps = s;
        return *s ? en_phones(ps, ids, max) : 0;
    }
    int end = *s && strchr(".?!", *s) ? *s : *s ? ',' : '.';
    if (!en_is_phone(ids[L - 1])) L--;
    ids[L++] = end == '?' ? EN_QUESTION : end == '!' ? EN_EXCL : end == ',' ? EN_COMMA : EN_PERIOD;
    ids[L++] = EN_EOS;
    while (*s && strchr(".?! ", *s)) s++;
    *ps = s;
    return L;
}
#endif
