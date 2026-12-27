/* Benchmark on a real ESP32: first the clock (no output while speaking), then the same speech sent as 16-bit PCM so
 * the computer can compare it. */
#include <stdio.h>
#include <stdlib.h>
#include "esp_heap_caps.h"
#include "esp_rom_crc.h"
#include "esp_timer.h"
#include "driver/uart_vfs.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "pingo.h"
static const char *const T[] = {
    "Olá, estou pronto quando você quiser.",
    "O tempo em Curitiba está firme hoje, então é uma boa tarde para uma longa caminhada com o cachorro.",
    "Sua consulta é no dia 14/03 às 15h45, e o valor total é de R$ 1.280,50, já com 19% de imposto."};
#define NT ((int)(sizeof T / sizeof *T))
static int64_t t_enc, t_dec, t0, t_first;
static uint32_t crc;
int __real_ac_encode(ac_enc_ws *, const uint8_t *, int, int, float *, float *);
int __wrap_ac_encode(ac_enc_ws *w, const uint8_t *k, int v, int L, float *e, float *d) {
    int64_t a = esp_timer_get_time();
    int r = __real_ac_encode(w, k, v, L, e, d);
    t_enc += esp_timer_get_time() - a;
    return r;
}
void __real_ac_dec_block(ac_dec_state *, int, const float *const *, const float (*)[4], int,
                         float (*)[AC_CFG_FEATURE_DIM]);
void __wrap_ac_dec_block(ac_dec_state *s, int B, const float *const *r, const float (*h)[4], int k,
                         float (*o)[AC_CFG_FEATURE_DIM]) {
    int64_t a = esp_timer_get_time();
    __real_ac_dec_block(s, B, r, h, k, o);
    t_dec += esp_timer_get_time() - a;
}
static int clocked(const int16_t *s, int n, void *u) {
    (void)u;
    if (!t_first) t_first = esp_timer_get_time() - t0;
    crc = esp_rom_crc32_le(crc, (const uint8_t *)s, n * 2);
    return 1;
}
static int send(const int16_t *s, int n, void *u) {
    (void)u;
    fwrite(s, 2, n, stdout);
    return 1;
}
static void run(void *arg) {
    pingo_t *p = calloc(1, sizeof *p);
    vTaskDelay(pdMS_TO_TICKS(1500));
    printf("\nSTART pingo_t %u bytes, free after it %u, largest block %u\n", (unsigned)sizeof *p,
           (unsigned)heap_caps_get_free_size(MALLOC_CAP_8BIT),
           (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_8BIT));
    if (!p) {
        puts("OUT OF MEMORY");
        vTaskDelete(NULL);
    }
    for (int v = 0; v < 2; v++)
        for (int i = 0; i < NT; i++) {
            t_enc = t_dec = t_first = 0;
            crc = 0;
            t0 = esp_timer_get_time();
            int n = pingo_say(p, T[i], v, 1.f, clocked, NULL);
            int64_t t = esp_timer_get_time() - t0;
            printf("TIME voice %d text %d samples %d total_us %lld reader_us %lld decoder_us %lld "
                   "first_us %lld crc %08lx\n",
                   v, i, n, t, t_enc, t_dec, t_first, (unsigned long)crc);
            vTaskDelay(20);
        }
    printf("STACK free %u of 16384\n", (unsigned)uxTaskGetStackHighWaterMark(NULL));
    for (int v = 0; v < 2; v++)
        for (int i = 0; i < NT; i++) {
            printf("PCM %d %d\n", v, i);
            int n = pingo_say(p, T[i], v, 1.f, send, NULL);
            printf("\nENDPCM %d\n", n);
        }
    puts("DONE");
    fflush(stdout);
    vTaskDelete(NULL);
}
void app_main(void) {
    uart_vfs_dev_port_set_tx_line_endings(0, ESP_LINE_ENDINGS_LF);
    setvbuf(stdout, NULL, _IOFBF, 1024);
    xTaskCreatePinnedToCore(run, "pingo", 16384, NULL, 5, NULL, 1);
}
