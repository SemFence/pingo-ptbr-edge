"""Reorders the vocoder weights so the ESP32 can read them straight from flash.

    python to_flash.py weights/hn_weights.h weights/esp32/hn_weights.h

The ESP32 inner loop (dot8 in esp32/c/mac16.h) opens four 8-bit weights with one shift and two masks, which
gives them back in the order 0 2 1 3. This script stores every group of four in that order.
Whether the weights stay in flash or are copied to RAM is still chosen when compiling (PINGO_WEIGHTS_IN_RAM).
"""
import re
import sys

source = open(sys.argv[1]).read()
assert "HN_ORDER8" not in source, "already converted"
moved = 0


def reorder(match):
    global moved
    name = match[1]
    if re.fullmatch(r"b\d+_dw", name):  # depthwise rows are short and always copied
        return match[0]
    q = match[2].split(",")
    assert len(q) % 4 == 0
    moved += len(q)
    rows = ",".join(",".join((q[i], q[i + 2], q[i + 1], q[i + 3])) for i in range(0, len(q), 4))
    return f"static const int8_t hn_{name}_w[] __attribute__((aligned(4))) = {{{rows}}};"


out = re.sub(r"static const int8_t hn_(\w+)_w\[\] = \{([^}]*)\};", reorder, source)
mark = "#pragma once\n#define HN_ORDER8 1      /* rows in the order of dot8: can be read straight from flash */"
open(sys.argv[2], "w").write(out.replace("#pragma once", mark, 1))
print(moved, "weights can be read straight from flash")
