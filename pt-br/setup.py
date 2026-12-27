import os
import platform

from setuptools import Extension, setup
from setuptools.command.build_ext import build_ext


class Build(build_ext):
    def get_export_symbols(self, ext):  # a plain C library opened with ctypes, not a Python module
        return []


# PINGO_ARCH: any -march value (default: this computer)
arch = os.environ.get("PINGO_ARCH", "native")
if platform.system() == "Darwin":  # some Pythons build for Intel and Apple chips at once, which "native" cannot do
    os.environ.setdefault("ARCHFLAGS", "-arch " + platform.machine())
setup(
    cmdclass={"build_ext": Build},
    ext_modules=[
        Extension(
            "pingo_ptbr._engine",
            ["c/pingo.c", "c/acoustic.c", "c/hn.c", "common/pt_text.c"],
            include_dirs=["c", "common", "weights"],
            extra_compile_args=["-std=gnu11", "-O3", f"-march={arch}", "-ffast-math"],
            extra_link_args=["-lm"],
        )
    ],
)
