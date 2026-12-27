/* Plain English text (UTF-8) -> the phones the model reads. No malloc, no files. */
#pragma once
#include <stdint.h>
/* writes numbers, money, dates, hours, symbols and abbreviations out as words; returns the length, -1 if it does not fit */
int en_palavras(const char *utf8, char *out, int max);
/* one sentence of that output -> phone ids (with start and end marks). *s moves past what was read. Returns the count, 0 at the end */
int en_sons(const char **s, uint8_t *ids, int max);
int en_pronuncia(const char *word, int n, int verb, uint8_t *out);   /* one word, lower case */
int en_som(int id);                                                  /* 1: a phone, 0: silence or punctuation */
/* A dictionary in a file (.dic, made by ferramenta/faz_dicionario.py), already in memory or in mapped flash, at an address that is a multiple of 4. It is read in
 * place, so it must stay there. lugar 0: your own words, asked first; 1: used instead of the built-in dictionary. NULL closes it. Returns how many words it has, or
 * -1 not a dictionary, -2 made for other reading rules (make it again), -3 damaged. Do not call it while another task is speaking */
int en_abre(int lugar, const void *arquivo, uint32_t n);
/* The dictionary is optional. Compile with:
 *   (nothing)              rules + 57 thousand words that do not follow them
 *   -DEN_SEM_DICIONARIO    rules only: about 213 KiB less flash; for a dictionary in a file
 *   -DEN_DICIONARIO_PEQUENO the 7 thousand words that matter most (28 KiB)
 *   -DPINGO_SO_SONS        no text at all, only pingo_sons(): about 296 KiB less
 * Your own words: set this function. It gets a word in lower case, writes its phones (ids in SONS.md, 60 at most) and returns how many, or 0 if it does not
 * know the word. It is asked before the built-in dictionary. "word~" is the word as a verb and "^word" in capitals: answer 0 if you do not care. */
typedef int (*en_dicionario)(const char *word, uint8_t *phones);
extern en_dicionario en_meu_dicionario;
