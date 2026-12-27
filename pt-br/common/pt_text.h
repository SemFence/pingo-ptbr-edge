/* Plain Portuguese text (UTF-8) -> the letters the model reads. No dictionary, no malloc, no files. */
#pragma once
#include <stdint.h>
#ifndef PT_MAX_TEXT
#define PT_MAX_TEXT 8192 /* longest text, in characters */
#endif
/* writes numbers, R$, %, dates, hours, ordinals, abbreviations and acronyms out in words. out: Latin-1, lower case, '_'
 * for the em dash. Returns the length, or -1 if it does not fit */
int pt_words(const char *utf8, char *out, int max);
/* one sentence of that output -> letter ids (with start and end marks). *s moves past what was read. Returns the
 * count, 0 at the end */
int pt_letters(const char **s, uint8_t *ids, int max);
int pt_is_letter(int id); /* 1: a letter, 0: silence or punctuation */
