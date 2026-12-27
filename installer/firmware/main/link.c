#include "link.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/uart.h"
#include "soc/uart_pins.h"
#if LINKS > 1
#include "driver/usb_serial_jtag.h"
#endif
#define PORT UART_NUM_0
#define BAUD 921600
static volatile int active = -1;                        /* -1: nobody has talked to us yet */

void link_init(void) {
    uart_config_t uc = { .baud_rate = BAUD, .data_bits = UART_DATA_8_BITS, .parity = UART_PARITY_DISABLE, .stop_bits = UART_STOP_BITS_1, .flow_ctrl = UART_HW_FLOWCTRL_DISABLE, .source_clk = UART_SCLK_DEFAULT };
    uart_driver_install(PORT, 1024, 4096, 0, NULL, 0); uart_param_config(PORT, &uc);
    uart_set_pin(PORT, U0TXD_GPIO_NUM, U0RXD_GPIO_NUM, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE);    /* with the console off, ESP-IDF leaves the pins unconnected */
#if LINKS > 1
    usb_serial_jtag_driver_config_t jc = { .tx_buffer_size = 4096, .rx_buffer_size = 1024 }; usb_serial_jtag_driver_install(&jc);
#endif
}
int link_read(int link, uint8_t *buf, size_t max) {
#if LINKS > 1
    if (link == 1) return usb_serial_jtag_read_bytes(buf, max, portMAX_DELAY);
#endif
    int n = uart_read_bytes(PORT, buf, 1, portMAX_DELAY); if (n < 1) return 0;
    size_t more = 0; uart_get_buffered_data_len(PORT, &more); if (more > max - 1) more = max - 1;
    if (more) n += uart_read_bytes(PORT, buf + 1, more, 0);
    return n;
}
void link_use(int link) { active = link; }
void link_write(const uint8_t *p, size_t n) {
    if (active != 1) uart_write_bytes(PORT, p, n);
#if LINKS > 1
    if (active) for (int tries = 0; n && tries < 20 && usb_serial_jtag_is_connected(); tries++) { int w = usb_serial_jtag_write_bytes(p, n, pdMS_TO_TICKS(100)); if (w > 0) { p += w; n -= w; tries = 0; } }
#endif
}
void link_flush(void) {
#if LINKS > 1
    if (active == 1) { usb_serial_jtag_wait_tx_done(pdMS_TO_TICKS(500)); return; }
#endif
    uart_wait_tx_done(PORT, pdMS_TO_TICKS(500));
}
const char *link_name(void) { return active == 1 ? "usb" : "uart"; }
