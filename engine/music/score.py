"""Original score for DON'T MISS YOUR STOP: a slow music box over a soft string pad, in D minor.
score(dur, sr, tense=[(t0, t1)...], out=[t...]) -> stereo float array.
- music box: bell-like plucks (sine + inharmonic partials, fast attack, long decay), a little detuned, in a long reverb
- pad: Dm - Bb - Gm - A (the A major chord keeps it unresolved), slow swells
- tense spans add a low heartbeat pulse and a high held note; 'out' times cut everything to silence (cliffhangers)
Deterministic: the same inputs always make the same music."""
import numpy as np
from scipy.signal import fftconvolve, butter, sosfilt

def midi(n): return 440.0 * 2 ** ((n - 69) / 12)
BPM = 66; BEAT = 60 / BPM; BAR = 4 * BEAT
CHORDS = [[50, 53, 57], [46, 50, 53], [43, 46, 50], [45, 49, 52]]          # Dm, Bb, Gm, A
# melody: (beat offset in the 4-bar phrase, midi note); rests are gaps. Two phrases, A then A'.
MEL_A = [(0, 74), (1, 77), (1.5, 76), (2, 74), (3, 69), (4, 70), (5, 74), (6, 72), (6.5, 70), (8, 67), (9, 70), (10, 69), (10.5, 67), (12, 69), (13, 73), (14, 76)]
MEL_B = [(0, 74), (1, 77), (2, 81), (3, 79), (4, 77), (5, 74), (6, 74), (6.5, 72), (8, 70), (9, 67), (10, 65), (11, 67), (12, 69), (14, 73), (15, 69)]

def lp(x, f, sr, o=2): return sosfilt(butter(o, f, 'low', fs=sr, output='sos'), x)
def hp(x, f, sr, o=2): return sosfilt(butter(o, f, 'high', fs=sr, output='sos'), x)

def musicbox(f, sr, d=2.4, vel=1.0):
    t = np.arange(int(d * sr)) / sr
    env = np.exp(-t / 0.9) * np.clip(t / 0.003, 0, 1)
    x = np.sin(2 * np.pi * f * t) + 0.45 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t / 0.25) + 0.25 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t / 0.08)
    x += 0.5 * np.sin(2 * np.pi * f * 1.003 * t)   # slight detune: the old, slightly out-of-tune box
    return x * env * vel * 0.35

def pad(freqs, sr, d):
    t = np.arange(int(d * sr)) / sr
    x = np.zeros_like(t)
    for f in freqs:
        for k, a in ((1, 1), (2, 0.45), (3, 0.25), (4, 0.12)):
            for det in (-0.12, 0.12): x += a * np.sin(2 * np.pi * (f * k + det * k) * t + det * 10)
    env = np.clip(t / (d * 0.45), 0, 1) * np.clip((d - t) / (d * 0.35), 0, 1)
    return lp(x, 1400, sr) * env * 0.05

def reverb(x, sr, secs=3.2, mix=0.35, seed=5):
    r = np.random.default_rng(seed); n = int(secs * sr); t = np.arange(n) / sr
    ir = r.standard_normal((n, 2)) * np.exp(-t / (secs / 5))[:, None]; ir = np.stack([lp(ir[:, 0], 5000, sr), lp(ir[:, 1], 4200, sr)], 1); ir /= np.abs(ir).sum(0) / 8
    wet = np.stack([fftconvolve(x[:, 0], ir[:, 0])[:len(x)], fftconvolve(x[:, 1], ir[:, 1])[:len(x)]], 1)
    return x * (1 - mix) + wet * mix

def score(dur, sr, tense=(), out=(), start=0.4, style='musicbox', seed=0):
    if style == 'piano': return score_piano(dur, sr, tense, out, start, seed)
    if style == 'drone': return score_drone(dur, sr, tense, out, start, seed)
    N = int(dur * sr) + sr; L = np.zeros((N, 2)); T = np.arange(N) / sr
    def put(sig, t0, pan=0.0, g=1.0):
        i = int(t0 * sr)
        if i >= N: return
        s = sig[:N - i]; L[i:i + len(s), 0] += s * g * np.sqrt(0.5 * (1 - pan)); L[i:i + len(s), 1] += s * g * np.sqrt(0.5 * (1 + pan))
    # pad: one chord per bar
    b = seed; t0 = start
    while t0 < dur:
        put(pad([midi(n) for n in CHORDS[b % 4]], sr, BAR * 1.15), t0, 0.0, 1.0); t0 += BAR; b += 1
    # melody: phrase A, A', A, A' ... (enters after one bar of pad)
    ph = 0; t0 = start + BAR
    while t0 < dur:
        for beat, n in (MEL_A if ph % 2 == 0 else MEL_B):
            vel = 0.75 + 0.25 * ((beat * 7) % 3) / 2
            put(musicbox(midi(n), sr, vel=vel), t0 + beat * BEAT, pan=0.25 * np.sin(beat), g=1.0)
        t0 += 4 * BAR; ph += 1
    # tense spans: a low heartbeat (two soft thumps per beat-pair) and a high held D
    for a, z in tense:
        tt = a
        while tt < z:
            for o, g in ((0, 1), (0.22, 0.6)):
                n = int(0.25 * sr); s = np.sin(2 * np.pi * 48 * np.arange(n) / sr) * np.exp(-np.arange(n) / sr / 0.07) * 0.5 * g
                put(s, tt + o, 0, 1)
            tt += BEAT * 1.2
        n = int((z - a) * sr); tt_ = np.arange(n) / sr
        held = np.sin(2 * np.pi * midi(86) * tt_) * 0.03 * np.clip(tt_ / 1.5, 0, 1) * np.clip((z - a - tt_) / 0.5, 0, 1)
        put(held, a, 0.3)
    L += tension(N, sr, intensity(T, tense, dur), 50, BEAT, seed)
    L = reverb(L, sr)
    # silence before each cliffhanger: everything drops out 0.35 s before it and stays out
    g = np.ones(N)
    for o in out: g *= np.interp(T, [o - 0.7, o - 0.35], [1, 0])
    L *= g[:, None]
    L = hp(L.T, 60, sr).T
    return L[: int(dur * sr)]


# ---------------- intensity: the score swells under tense scenes and builds a little over the whole part ----------------
def intensity(T, tense, dur, rise=1.2, fall=2.0):
    """0..1 curve: ramps up into each tense span, holds, eases off after it; a slow build toward the end of the part underneath."""
    I = np.zeros(len(T))
    for a, z in tense:
        I = np.maximum(I, np.clip((T - (a - rise)) / rise, 0, 1) * np.clip(1 - (T - z) / fall, 0, 1))
        I = np.maximum(I, np.clip((T - a) / max(1.0, z - a), 0, 1) * 0.0)
    # inside a long tense span it keeps climbing
    for a, z in tense:
        m = (T >= a) & (T <= z); I[m] = np.minimum(1, I[m] * (0.75 + 0.25 * np.clip((T[m] - a) / 6, 0, 1)))
    build = np.clip(T / max(1, dur), 0, 1) ** 2 * 0.22
    return np.clip(np.maximum(I, build), 0, 1)

def _bow(f, sr, n, seed=0):   # a bowed string: a few detuned saw-ish voices, darker when quiet
    t = np.arange(n) / sr; r = np.random.default_rng(seed); x = np.zeros(n)
    for d in (-0.004, 0.0, 0.0045):
        ph = r.uniform(0, 6.28); vib = 0.0025 * np.sin(2 * np.pi * (5.1 + d * 100) * t + ph)
        for k in range(1, 7): x += np.sin(2 * np.pi * f * (1 + d) * k * t + ph * k + k * vib * 40) / k
    return x / 9

def tension(N, sr, I, root, beat, seed=0):
    """What the score adds as I rises: a low pulsing ostinato that speeds up, a tremolo string cluster on a minor second,
    and a thin high harmonic at the peak. Everything scales with I, so calm stretches stay as they were."""
    L = np.zeros((N, 2)); T = np.arange(N) / sr
    def put(sig, t0, pan=0.0, g=1.0):
        i = int(t0 * sr)
        if i >= N or i < 0 or g <= 0: return
        s_ = sig[:N - i]; L[i:i + len(s_), 0] += s_ * g * np.sqrt(0.5 * (1 - pan)); L[i:i + len(s_), 1] += s_ * g * np.sqrt(0.5 * (1 + pan))
    # ostinato: low staccato root / minor-second, quarter notes, eighths past 0.55, sixteenths past 0.85
    n_ = int(0.35 * sr); tn = np.arange(n_) / sr
    def note(m, v):
        f = midi(m); x = (np.sin(2 * np.pi * f * tn) + 0.45 * np.sin(4 * np.pi * f * tn) + 0.2 * np.sin(6 * np.pi * f * tn)) * np.exp(-tn / 0.12)
        return lp(x * np.clip(tn / 0.004, 0, 1), 1400, sr) * v
    pat = [0, 0, 1, 0, 0, 1, 0, 3]; t0 = 0.0; k = 0
    while t0 < N / sr:
        i_ = I[min(N - 1, int(t0 * sr))]
        step = beat if i_ < 0.55 else beat / 2 if i_ < 0.85 else beat / 4
        if i_ > 0.25: put(note(root + pat[k % 8], 0.9 if k % 4 == 0 else 0.6), t0, 0.15 * np.sin(k), 0.16 * (i_ - 0.25) / 0.75)
        t0 += step; k += 1
    # tremolo cluster: root+24, root+25, root+31 bowed, shaking at 7-9 Hz, louder and faster with I
    cl = sum(_bow(midi(root + d), sr, N, seed + d) for d in (24, 25, 31)) / 3
    rate = 6 + 4 * I; trem = 0.6 + 0.4 * np.sin(2 * np.pi * np.cumsum(rate) / sr)
    cl = lp(cl, 900 + 2600 * float(I.max()), sr) * trem * I ** 1.6 * 0.12
    L[:, 0] += cl; L[:, 1] += np.roll(cl, int(0.011 * sr))
    # a thin high harmonic that only shows at the peak
    hi = np.sin(2 * np.pi * midi(root + 48 + 1) * T) * 0.012 * np.clip((I - 0.7) / 0.3, 0, 1) ** 2
    L[:, 0] += hi; L[:, 1] += hi
    return L

# ---------------- other scores (story.json "music") ----------------
def _bus(dur, sr):
    N = int(dur * sr) + sr; L = np.zeros((N, 2))
    def put(sig, t0, pan=0.0, g=1.0):
        i = int(t0 * sr)
        if i >= N or i < 0: return
        s = sig[:N - i]; L[i:i + len(s), 0] += s * g * np.sqrt(0.5 * (1 - pan)); L[i:i + len(s), 1] += s * g * np.sqrt(0.5 * (1 + pan))
    return N, L, put

def _finish(L, sr, dur, out, verb=3.6, mix=0.4):
    N = len(L); T = np.arange(N) / sr
    L = reverb(L, sr, secs=verb, mix=mix)
    g = np.ones(N)
    for o in out: g *= np.interp(T, [o - 0.7, o - 0.35], [1, 0])
    L *= g[:, None]; L = hp(L.T, 50, sr).T
    return L[: int(dur * sr)]

def _heartbeat(put, sr, tense, beat):
    for a, z in tense:
        tt = a
        while tt < z:
            for o, g in ((0, 1), (0.22, 0.6)):
                n = int(0.25 * sr); put(np.sin(2 * np.pi * 46 * np.arange(n) / sr) * np.exp(-np.arange(n) / sr / 0.07) * 0.5 * g, tt + o)
            tt += beat * 1.2

def felt(f, sr, d=3.5, vel=1.0):   # a felt piano note: soft hammer, warm partials that die faster the higher they are
    t = np.arange(int(d * sr)) / sr
    x = sum((0.9 / k) * np.sin(2 * np.pi * f * k * (1 + 0.0004 * k * k) * t) * np.exp(-t * (0.7 + 0.9 * k)) for k in range(1, 7))
    x += 0.4 * np.sin(2 * np.pi * f * 1.0015 * t) * np.exp(-t * 0.8)
    x *= np.clip(t / 0.012, 0, 1)
    thump = np.random.default_rng(int(f)).standard_normal(len(t)) * np.exp(-t / 0.01) * 0.05
    return lp(x + thump, 2600, sr) * vel * 0.32

def score_piano(dur, sr, tense, out, start, seed=0):
    """Overdue at the Meridian: a slow felt piano in E minor over a low cello drone; a ticking clock under tense spans."""
    bpm = 58; beat = 60 / bpm; bar = 4 * beat
    chords = [[40, 52, 55, 59], [36, 48, 52, 55], [33, 45, 48, 52], [35, 47, 51, 54]]   # Em, C, Am, B
    arp = [(0, 1), (1, 2), (2, 3), (3, 2)]
    mel = {2: [(0, 71), (2, 74), (3, 72)], 3: [(0, 69), (2, 67)], 6: [(0, 71), (1.5, 72), (2, 74), (3, 76)], 7: [(0, 75), (2, 71)]}
    N, L, put = _bus(dur, sr)
    t = np.arange(N) / sr
    drone = sum(np.sin(2 * np.pi * midi(28) * k * t + k) / k for k in range(1, 5)) * 0.035 * (0.7 + 0.3 * np.sin(2 * np.pi * t / 11))
    L[:, 0] += lp(drone, 500, sr); L[:, 1] += lp(drone, 500, sr)
    b = 2 * seed; t0 = start
    while t0 < dur:
        ch = chords[b % 4]
        put(felt(midi(ch[0]), sr, 5, 0.8), t0, -0.2)
        for bt, i in arp: put(felt(midi(ch[i] + 12), sr, 3, 0.55), t0 + bt * beat + 0.02 * i, 0.25 * (i - 1.5))
        for bt, n in mel.get(b % 8, []): put(felt(midi(n), sr, 4, 0.75), t0 + bt * beat, 0.1)
        t0 += bar; b += 1
    for a, z in tense:   # a clock ticking, in time with the piano
        tt = a
        while tt < z:
            n = int(0.04 * sr); put(hp(np.random.default_rng(int(tt * 10)).standard_normal(n), 3000, sr) * np.exp(-np.arange(n) / sr / 0.004) * 0.12, tt, 0.4); tt += beat
    _heartbeat(put, sr, tense, beat)
    L += tension(N, sr, intensity(t, tense, dur), 40, beat, seed)
    return _finish(L, sr, dur, out, verb=3.8, mix=0.42)

def pluck(f, sr, d=3.0, bright=0.5, seed=1):   # Karplus-Strong: a steel string picked softly
    n = int(d * sr); p = max(2, int(sr / f)); r = np.random.default_rng(seed)
    buf = lp(r.uniform(-1, 1, p), 2000 + 6000 * bright, sr); out = np.zeros(n)
    for i in range(n):
        out[i] = buf[i % p]; buf[i % p] = 0.4985 * (buf[i % p] + buf[(i + 1) % p])
    return out * 0.4

def score_drone(dur, sr, tense, out, start, seed=0):
    """The Pine Ridge Lookout: a dark wind-like drone in D, a far-off steel guitar picking a few notes, a low swell under tension."""
    N, L, put = _bus(dur, sr)
    t = np.arange(N) / sr
    dr = np.zeros(N)
    for n_, a in ((38, 1), (45, 0.6), (50, 0.35), (53, 0.18)):
        f = midi(n_); dr += a * (np.sin(2 * np.pi * f * t + 0.3 * np.sin(2 * np.pi * 0.07 * t)) + 0.5 * np.sin(2 * np.pi * f * 1.004 * t))
    dr = lp(dr, 700, sr) * 0.03 * (0.55 + 0.45 * np.sin(2 * np.pi * t / 17 - 1.5) ** 2)
    L[:, 0] += dr; L[:, 1] += np.roll(dr, int(0.02 * sr))
    figure = [(0, 62), (1.4, 69), (2.6, 65), (5.0, 64), (6.1, 60), (8.6, 62), (9.4, 57)]
    t0 = start + 2.0; k = seed
    while t0 < dur:
        for off, n in figure: put(pluck(midi(n), sr, 3.2, 0.35, seed=k * 31 + n), t0 + off, 0.35 * np.sin(off + k), 0.9)
        t0 += 13.5; k += 1
    for a, z in tense:   # a slow low swell that rises through the tense span
        n = int((z - a) * sr); tt = np.arange(n) / sr
        sw = np.sin(2 * np.pi * midi(26) * tt) * np.clip(tt / max(1, z - a), 0, 1) ** 2 * 0.12 + np.sin(2 * np.pi * midi(75) * tt) * 0.012 * np.clip(tt / 2, 0, 1)
        put(sw * np.clip((z - a - tt) / 0.4, 0, 1), a)
    _heartbeat(put, sr, tense, 1.0)
    L += tension(N, sr, intensity(t, tense, dur), 38, 60 / 66, seed)
    return _finish(L, sr, dur, out, verb=4.5, mix=0.5)

if __name__ == '__main__':
    import soundfile as sf, sys
    sr = 48000; x = score(40, sr, tense=[(8, 12), (16, 28)], out=[38], style=sys.argv[2] if len(sys.argv) > 2 else 'musicbox')
    x /= np.abs(x).max() / 0.7
    sf.write(sys.argv[1] if len(sys.argv) > 1 else 'preview.wav', x.astype(np.float32), sr)
    print('preview written')
