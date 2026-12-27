/* Serial link between the page and the board. Frame: A5 5A | type | len (u16 LE) | payload | crc16-ccitt (type..payload, LE). Portable C. */
#pragma once
#include <stdint.h>
#include <stddef.h>
#define PROTO_MAX 700                    /* largest payload */
#define PROTO_OVERHEAD 7
#define PROTO_MAXTOK 128
#define PROTO_MAXTEXT 200
typedef struct { int st, len, n; uint8_t type; uint16_t crc; uint8_t buf[PROTO_MAX]; } proto_rx;
typedef struct {                         /* 'S': one piece of text to speak */
    uint16_t id, part, parts; uint8_t voice; float speed; int L;
    uint8_t tok[PROTO_MAXTOK], stress[PROTO_MAXTOK], mask[PROTO_MAXTOK]; char text[PROTO_MAXTEXT + 1];   /* Latin-1, only for the screen */
} proto_req;
int proto_feed(proto_rx *rx, uint8_t b);                                              /* 1 when rx->type/buf/len hold a valid frame */
size_t proto_frame(uint8_t *out, uint8_t type, const void *payload, size_t len);      /* out needs len + PROTO_OVERHEAD bytes; payload may already sit at out+5 */
int proto_parse_req(const uint8_t *p, int len, proto_req *r);                         /* 0 = ok */
