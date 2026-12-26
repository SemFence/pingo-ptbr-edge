#pragma once
unsigned ac_fast_bytes(void);            /* memory the decoder weights take */
void ac_fast_move(void *mem);            /* copies them there; mem: 4-byte aligned, 32-bit access is enough */
