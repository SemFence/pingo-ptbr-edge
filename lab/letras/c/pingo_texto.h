/* Plain Portuguese text (UTF-8) -> the letters the model reads. Numbers, R$, %, dates, hours, ordinals, abbreviations and acronyms are written out.
 * No dictionary, no malloc. out: Latin-1 letters, lower case; '_' stands for the em dash. Returns the length, or -1 if it does not fit. */
#pragma once
#include <stdint.h>
int pingo_texto(const char *utf8, char *out, int max);
/* one Latin-1 character of that output -> model id (0: not a letter the model knows) */
int pingo_letra(unsigned char c);
