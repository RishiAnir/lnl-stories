"""Calm a TTS read: squeeze its pitch range toward its centre (no presenter lifts), keep timing and timbre.
  python scripts/voice_flatten.py in.mp3 out.wav K SEMITONES   (K=1 leaves it alone, 0.75 = the narrator setting)"""
import sys, numpy as np, soundfile as sf, pyworld as pw, librosa
src, dst, k, semis = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
y, sr = librosa.load(src, sr=24000); y = y.astype(np.float64)
f0, t = pw.harvest(y, sr, f0_floor=60, f0_ceil=300, frame_period=5)
sp = pw.cheaptrick(y, f0, t, sr); ap = pw.d4c(y, f0, t, sr)
v = f0 > 0; lf = np.log(f0[v]); c = np.median(lf)
# smooth the contour a little, then pull every point toward the centre
from scipy.ndimage import uniform_filter1d
sm = uniform_filter1d(lf, 9)
nf = f0.copy(); nf[v] = np.exp(c + k * (sm - c) + (lf - sm) * 0.6 + semis * np.log(2) / 12)
out = pw.synthesize(nf, sp, ap, sr, frame_period=5)
sf.write(dst, (out / max(1e-6, np.abs(out).max()) * 0.9).astype(np.float32), sr)
