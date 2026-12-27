"""Troca os vetores float de um cabeçalho de pesos por meia precisão.  python para_meia.py ENTRADA.h SAIDA.h
Com PINGO_F32 definido, o cabeçalho gerado volta a usar os valores originais de 32 bits (para comparar)."""
import re, sys, numpy as np
s = open(sys.argv[1]).read(); n = 0; worst = 0


def f(m):
    global n, worst; v = np.array([float(x.rstrip("f")) for x in m[2].split(",")], "f4"); h = v.astype("<f2"); assert np.isfinite(h).all(), m[1]
    big = np.abs(v) > 1e-6; e = np.abs(h[big].astype("f8") / v[big] - 1).max(initial=0); worst = max(worst, e); n += len(v)
    if e > 6e-4: print("atenção: erro de", f"{e:.2%}", "em", m[1])
    return f"#ifdef PINGO_F32\nstatic const meia {m[1]}[] = {{{m[2]}}};\n#else\nstatic const meia {m[1]}[] = {{{','.join(map(str, h.view('<u2').tolist()))}}};\n#endif"


s = re.sub(r"static const float (\w+)\[\d*\] = \{([^}]*)\};", f, s).replace("#include <stdint.h>", '#include <stdint.h>\n#include "meia.h"', 1).replace("const float *", "const meia *")
assert "static const float" not in s; open(sys.argv[2], "w").write(s); print(f"{n} valores, {n * 4 / 1024:.1f} -> {n * 2 / 1024:.1f} KiB, maior erro {worst:.3%}")
