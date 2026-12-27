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
#include "esp_partition.h"
#include "pingo.h"
#include "en_text.h"
static const char *const T[] = {
    "Hi, I'm ready when you are.",
    "The weather in Munich looks clear today, so it is a good afternoon for a long walk with the dog.",
    "Your appointment is on March 14th at 3:45 p.m., and the total cost is $1,280.50, including 19% VAT."};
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
/* the .dic files live in their own flash areas and are read in place: they can be changed without touching the program
 */
static void open_dictionary(int slot, const char *name) {
    const esp_partition_t *p = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_ANY, name);
    const void *m;
    esp_partition_mmap_handle_t h;
    if (!p) return;
    if (esp_partition_mmap(p, 0, p->size, ESP_PARTITION_MMAP_DATA, &m, &h) != ESP_OK) {
        printf("DIC %s: no room to open it\n", name);
        return;
    }
    int64_t a = esp_timer_get_time();
    int r = en_open(slot, m, p->size);
    printf("DIC %s: %d%s in %lld us\n", name, r,
           r >= 0    ? " words"
           : r == -1 ? " (empty: the built-in one stays)"
           : r == -2 ? " (made for other reading rules)"
                     : " (damaged)",
           esp_timer_get_time() - a);
    if (r < 0) esp_partition_munmap(h);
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
    open_dictionary(1, "dic");
    open_dictionary(0, "mine");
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
