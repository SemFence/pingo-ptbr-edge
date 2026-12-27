"""python -m pingo_ptbr "text" out.wav [--voice male] [--speed 1.1]"""
import argparse
import time

from . import VOICES, Pingo


def main():
    ap = argparse.ArgumentParser(prog="pingo_ptbr", description="Brazilian Portuguese text to a 24 kHz WAV file")
    ap.add_argument("text")
    ap.add_argument("out")
    ap.add_argument("--voice", choices=VOICES, default="female")
    ap.add_argument("--speed", type=float, default=1.0)
    a = ap.parse_args()
    tts = Pingo(a.voice)
    t = time.perf_counter()
    seconds = tts.save(a.text, a.out, a.speed)
    t = time.perf_counter() - t
    print(f"{a.out}: {seconds:.2f} s of speech made in {1000 * t:.1f} ms ({seconds / t:.0f}x real time)")


if __name__ == "__main__":
    main()
