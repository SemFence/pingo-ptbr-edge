/* Serial link between the page and the board. Frame: A5 5A | type | len (u16 LE) | payload | crc16-ccitt (type..payload, LE). Portable C. */
#pragma once
#include <stdint.h>
#include <stddef.h>
#define PROTO_MAX 700                    /* largest payload */
#define PROTO_OVERHEAD 7
#define PROTO_HEAD 10
#define PROTO_MAXTEXT (PROTO_MAX - PROTO_HEAD)
#define PROTO_SILENT 1                   /* flag: speak without sending the audio, to measure the speed of the chip alone */
typedef struct { int st, len, n; uint8_t type; uint16_t crc; uint8_t buf[PROTO_MAX]; } proto_rx;
typedef struct {                         /* 'S': one piece of text to speak */
    uint16_t id, part, parts; uint8_t voice, lang, flags; float speed; char text[PROTO_MAXTEXT + 1];     /* lang 0: Portuguese, 1: English; UTF-8 */
} proto_req;
int proto_feed(proto_rx *rx, uint8_t b);                                              /* 1 when rx->type/buf/len hold a valid frame */
size_t proto_frame(uint8_t *out, uint8_t type, const void *payload, size_t len);      /* out needs len + PROTO_OVERHEAD bytes; payload may already sit at out+5 */
int proto_parse_req(const uint8_t *p, int len, proto_req *r);                         /* 0 = ok */
