#!/bin/bash
# Runs the reference sentence on this computer with the published runtime and with the ESP32 version (fast: C fallback of the kernels; fx: the integer version of the chips without floating point) and compares the audio.
set -e; cd "$(dirname "$0")/../firmware/main"; E=../../../release/edge/c; T=$(mktemp -d); F="-O2 -Wall -DXS_FAST_MATH -DAC_MAXTOK=256 -I. -I$E"
cc $F -o $T/ref $E/pingo_main.c $E/acoustic.c $E/fargan_xs_q8.c -lm; cc $F -g -fsanitize=address,undefined -o $T/fast $E/pingo_main.c acoustic_fast.c vocoder_fast.c kernels.c -lm
cc $F -DKERNEL_TEST_NOFPU -g -fsanitize=address,undefined -fno-sanitize=shift-base -o $T/fx $E/pingo_main.c acoustic_fast.c vocoder_fast.c vocoder_fx.c kernels.c -lm
for v in ref fast fx; do $T/$v $E/ac_test_in.i32 $T/$v.s16 | head -1; done
for v in fast fx; do echo -n "$v: "; python3 - $T/ref.s16 $T/$v.s16 <<'PY'
import array, math, sys
r, f = (array.array("h", open(p, "rb").read()) for p in sys.argv[1:]); rms = lambda v: math.sqrt(sum(x * x for x in v) / len(v))
print(f"samples {len(r)} {len(f)} | rms {rms(r):.0f} {rms(f):.0f} | difference in the first 0.3 s {100 * rms([a - b for a, b in zip(r[:4800], f)]) / rms(r[:4800]):.2f}%, whole {100 * rms([a - b for a, b in zip(r, f)]) / rms(r):.1f}%")
PY
done; rm -r $T
