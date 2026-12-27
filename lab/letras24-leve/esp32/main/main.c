/* Pingo 24 leve on a real ESP32: first the clock (no output while speaking), then the same speech sent as 16-bit PCM so the computer can compare it. */
#include <stdio.h>
#include <stdlib.h>
#include "esp_heap_caps.h"
#include "esp_rom_crc.h"
#include "esp_timer.h"
#include "driver/uart_vfs.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "pingo.h"
static const char *const T[] = { "Boa noite! O jantar está pronto e a mesa já está posta.", "O João trouxe dois quilos de feijão, cebola e pimentão.", "São 14h30 e está 25% mais frio." };
#define NT ((int)(sizeof T / sizeof *T))
static int64_t t_enc, t_dec, t0, t_first; static uint32_t crc;
int __real_ac_encode(ac_enc_ws *, const uint8_t *, int, int, float *, float *, long *);
int __wrap_ac_encode(ac_enc_ws *w, const uint8_t *k, int v, int L, float *e, float *d, long *m) { int64_t a = esp_timer_get_time(); int r = __real_ac_encode(w, k, v, L, e, d, m); t_enc += esp_timer_get_time() - a; return r; }
void __real_ac_dec_frame(ac_dec_state *, const float *, const float *, int, float *);
void __wrap_ac_dec_frame(ac_dec_state *s, const float *e, const float *h, int k, float *o) { int64_t a = esp_timer_get_time(); __real_ac_dec_frame(s, e, h, k, o); t_dec += esp_timer_get_time() - a; }
static int clocked(const int16_t *s, int n, void *u) { (void)u; if (!t_first) t_first = esp_timer_get_time() - t0; crc = esp_rom_crc32_le(crc, (const uint8_t *)s, n * 2); return 1; }
static int send(const int16_t *s, int n, void *u) { (void)u; fwrite(s, 2, n, stdout); return 1; }
static void run(void *arg) {
    pingo_t *p = malloc(sizeof *p); vTaskDelay(pdMS_TO_TICKS(1500));
    printf("\nINICIO pingo_t %u bytes, livre depois %u, maior bloco %u\n", (unsigned)sizeof *p, (unsigned)heap_caps_get_free_size(MALLOC_CAP_8BIT), (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_8BIT));
    if (!p) { puts("SEM MEMORIA"); vTaskDelete(NULL); }
    for (int v = 0; v < 2; v++) for (int i = 0; i < NT; i++) {
        t_enc = t_dec = t_first = 0; crc = 0; t0 = esp_timer_get_time(); int n = pingo_falar(p, T[i], v, 1.f, clocked, NULL); int64_t t = esp_timer_get_time() - t0;
        printf("TEMPO voz %d frase %d amostras %d total_us %lld leitura_us %lld decodificador_us %lld primeiro_us %lld crc %08lx\n", v, i, n, t, t_enc, t_dec, t_first, (unsigned long)crc); vTaskDelay(20);
    }
    printf("PILHA livre %u de 16384\n", (unsigned)uxTaskGetStackHighWaterMark(NULL));
    for (int v = 0; v < 2; v++) for (int i = 0; i < NT; i++) { printf("PCM %d %d\n", v, i); int n = pingo_falar(p, T[i], v, 1.f, send, NULL); printf("\nFIMPCM %d\n", n); }
    puts("ACABOU"); fflush(stdout); vTaskDelete(NULL);
}
void app_main(void) { uart_vfs_dev_port_set_tx_line_endings(0, ESP_LINE_ENDINGS_LF); setvbuf(stdout, NULL, _IOFBF, 1024); xTaskCreatePinnedToCore(run, "pingo", 16384, NULL, 5, NULL, 1); }
