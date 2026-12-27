"""utmos_dir.py DIR...: UTMOS of the first 60 wavs of each folder (even = F, odd = M)"""
import sys, glob, soundfile as sf; from nota_utmos import nota
for d in sys.argv[1:]: q = nota([sf.read(f, dtype="float32") for f in sorted(glob.glob(d + "/*.wav"))[:60]]); print(d, f"UTMOS F {q[::2].mean():.3f} M {q[1::2].mean():.3f}", flush=True)
