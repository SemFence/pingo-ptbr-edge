#include <string.h>
#include "proto.h"
static uint16_t crc16(uint16_t c, uint8_t b) { c ^= (uint16_t)b << 8; for (int i = 0; i < 8; i++) c = c & 0x8000 ? (uint16_t)(c << 1) ^ 0x1021 : (uint16_t)(c << 1); return c; }

int proto_feed(proto_rx *r, uint8_t b) {
    switch (r->st) {
    case 0: r->st = b == 0xA5; return 0;
    case 1: r->st = b == 0x5A ? 2 : b == 0xA5; return 0;
    case 2: r->type = b; r->crc = crc16(0xFFFF, b); r->st = 3; return 0;
    case 3: r->len = b; r->crc = crc16(r->crc, b); r->st = 4; return 0;
    case 4: r->len |= b << 8; r->crc = crc16(r->crc, b); r->n = 0; r->st = r->len > PROTO_MAX ? 0 : r->len ? 5 : 6; return 0;
    case 5: r->buf[r->n++] = b; r->crc = crc16(r->crc, b); if (r->n == r->len) r->st = 6; return 0;
    case 6: r->st = b == (r->crc & 0xFF) ? 7 : 0; return 0;
    default: r->st = 0; return b == r->crc >> 8;
    }
}
size_t proto_frame(uint8_t *o, uint8_t type, const void *p, size_t len) {
    if (p && p != o + 5) memmove(o + 5, p, len);
    o[0] = 0xA5; o[1] = 0x5A; o[2] = type; o[3] = len & 0xFF; o[4] = len >> 8; uint16_t c = 0xFFFF;
    for (size_t i = 2; i < len + 5; i++) c = crc16(c, o[i]);
    o[len + 5] = c & 0xFF; o[len + 6] = c >> 8; return len + PROTO_OVERHEAD;
}
/* id u16 | part u16 | parts u16 | voice u8 | speed*100 u8 | L u8 | L tokens u8 | L flags u8 (bit 0 stress, bit 1 phone) | text (Latin-1, rest of the payload) */
int proto_parse_req(const uint8_t *p, int len, proto_req *r) {
    if (len < 9) return 1;
    r->id = p[0] | p[1] << 8; r->part = p[2] | p[3] << 8; r->parts = p[4] | p[5] << 8; r->voice = p[6]; r->speed = p[7] / 100.f; r->L = p[8];
    if (r->L < 1 || r->L > PROTO_MAXTOK || len < 9 + 2 * r->L || r->voice > 1 || p[7] < 50 || p[7] > 200) return 2;
    for (int i = 0; i < r->L; i++) { r->tok[i] = p[9 + i]; r->stress[i] = p[9 + r->L + i] & 1; r->mask[i] = p[9 + r->L + i] >> 1 & 1; if (r->tok[i] > 127) return 3; }
    int t = len - 9 - 2 * r->L; if (t > PROTO_MAXTEXT) t = PROTO_MAXTEXT;
    memcpy(r->text, p + 9 + 2 * r->L, t); r->text[t] = 0; return 0;
}
