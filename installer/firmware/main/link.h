/* Where the page talks to the board: UART0 (boards with a USB-serial chip) and, on the chips that have it, the USB port inside the ESP itself.
 * Both listen all the time; answers go to the one the last valid frame came from. */
#pragma once
#include <stddef.h>
#include <stdint.h>
#include "soc/soc_caps.h"
#if SOC_USB_SERIAL_JTAG_SUPPORTED && !defined(PINGO_EMULATOR)
#define LINKS 2
#else
#define LINKS 1
#endif
void link_init(void);
int link_read(int link, uint8_t *buf, size_t max);      /* waits for at least one byte */
void link_use(int link);                                /* the page is on this one */
void link_write(const uint8_t *p, size_t n);
void link_flush(void);
const char *link_name(void);
