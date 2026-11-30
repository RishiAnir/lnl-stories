"""Story engine mix: voice + an ambience bed (story.json) + the score + foley, all placed from events.json.
Same rules as Part 1: voice at -16 LUFS, beds and effects at least 12 dB under it, hard silence before the end-card hit.
LIB must point at the Lemo-Opuscar library (for core/audio/sfx.py). Writes out/mix.wav (48 kHz stereo) and stems."""
import os, sys, json
import numpy as np, soundfile as sf, soxr
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get('LIB', os.path.expanduser('~/lemo-opuscar')), 'core', 'audio'))
import sfx
from sfx import SR, t_, bp, lp, hp, noise, norm, brown, env_exp, compress, limit
from scipy.signal import fftconvolve, lfilter

E = json.load(open(os.path.join(HERE, 'events.json'), encoding='utf-8'))
DUR = E['dur']; EV = E['ev']
N = int(DUR * SR) + SR
rng = np.random.default_rng(418)
T = np.arange(N) / SR
def at(typ, k=0): return [e for e in EV if e['type'] == typ][k]['t']
def ts(typ): return [e['t'] for e in EV if e['type'] == typ]
def cut(name): return [e for e in EV if e['type'] == 'cut' and e['name'] == name][0]['t']
def envelope(points):
    p = sorted(points); return np.interp(T, [a for a, _ in p], [g for _, g in p])
def place(buf, x, t, g=1.0, pan=0.0):
    i = int(round(t * SR))
    if i >= len(buf): return
    x = x[: len(buf) - i]
    if x.ndim == 1: x = np.stack([x * np.sqrt(0.5 * (1 - pan)), x * np.sqrt(0.5 * (1 + pan))], 1)
    buf[i:i + len(x)] += x * g

def ats(typ): return [e['t'] for e in EV if e['type'] == typ]
def opt(typ, d=None): v = ats(typ); return v[0] if v else d
silT, hitT = at('silence'), at('hit')
revT = opt('reveal', silT)

# ---------------- voice ----------------
vo = np.zeros((N, 2)); vmask = np.zeros(N)
ve = [e for e in EV if e['type'] == 'vo'][0]
x, sr = sf.read(os.path.join(HERE, ve['file']), dtype='float32')
if x.ndim > 1: x = x.mean(1)
x = soxr.resample(x, sr, SR).astype(np.float64)
x = hp(x, 70); x = compress(norm(x, 0.9), thr=0.22, ratio=3.0)
x = limit(limit(x, ceil=0.42, look=0.003), ceil=0.42, look=0.001)
place(vo, x, ve['t'], 1.0)
for e in [e for e in EV if e['type'] == 'line']: vmask[int(e['t'] * SR): int(e['t1'] * SR)] = 1
ir = noise(0.35) * env_exp(0.35, 0.07); ir = lp(ir, 5000); ir /= np.abs(ir).sum() / 6
room = np.stack([fftconvolve(vo[:, 0], ir)[:N], fftconvolve(vo[:, 1], ir[::-1])[:N]], 1)
vo = vo + room * 0.06
if 'reveal' in [e['type'] for e in EV]:   # the cliffhanger line: a little louder, a long dark tail
    tail_ir = noise(1.8) * env_exp(1.8, 0.55); tail_ir = lp(tail_ir, 2500); tail_ir /= np.abs(tail_ir).sum() / 4
    rv = vo * (T >= revT - 0.02)[:, None]; vo = vo * (1 + 0.25 * (T >= revT - 0.02))[:, None]
    vo += np.stack([fftconvolve(rv[:, 0], tail_ir)[:N], fftconvolve(rv[:, 1], tail_ir[::-1])[:N]], 1) * 0.22
k = int(0.18 * SR); sm = np.convolve(vmask, np.ones(k) / k, 'same')
duck = 1 - 0.55 * np.clip(sm, 0, 1)

# ---------------- music: the original score (music/score.py): music box over a string pad; 'tense' spans add a heartbeat;
# everything drops out before the reveal. Ducked under the voice.
sys.path.insert(0, os.path.join(HERE, '..', 'music'))
from score import score, intensity
tense = [(e['t'], e['t1']) for e in EV if e['type'] == 'tense']
_story = os.path.join(HERE, '..', 'story.json')
MUSIC = json.load(open(_story, encoding='utf-8')).get('music', 'musicbox') if os.path.exists(_story) else 'musicbox'
sc = score(DUR + 1, SR, tense=tense, out=[revT] if 'reveal' in [e['type'] for e in EV] else [silT], style=MUSIC, seed=int(''.join(c for c in os.path.basename(HERE) if c.isdigit()) or 0))
sc = np.pad(sc, ((0, max(0, N - len(sc))), (0, 0)))[:N]
sc /= (np.abs(sc).max() or 1)
music = sc * 0.5 * (0.45 + 0.55 * duck)[:, None]
# after the intro (the recap line plus a breath) the music settles about 6 dB lower so it sits under the story without wearing on you;
# ('tense' spans are already louder in the score itself: the heartbeat and the held note)
_l = [e for e in EV if e['type'] == 'line']
introT = (_l[0]['t1'] + 1.0) if _l else 6.0
lvl = np.interp(T, [0, introT, introT + 2.5], [1.0, 1.0, 0.5])
lvl = np.maximum(lvl, 0.5 + 0.4 * intensity(T, tense, DUR))   # tense scenes bring the music back up instead of sitting at the settled level

for d_, l_ in zip(ats('dark'), ats('light') + [DUR + 1]):
    music *= envelope([(0, 1), (d_ - 0.02, 1), (d_ + 0.02, 0), (l_ + 0.6, 0), (l_ + 2.0, 1), (DUR + 2, 1)])[:, None]

# ---------------- ambience: from story.json "ambience" (train | rain | wind | room | street | forest | none); 'dark' events cut the hum ----------------
AMB = json.load(open(os.path.join(HERE, '..', 'story.json'), encoding='utf-8')).get('ambience', 'room') if os.path.exists(os.path.join(HERE, '..', 'story.json')) else 'train'
hum = np.sin(2 * np.pi * 120 * T) * 0.006
darkT = ats('dark'); lightT = ats('light')
if darkT:
    hum *= envelope([(0, 1)] + sum([[(d - 0.01, 1), (d + 0.02, 0)] for d in darkT], []) + sum([[(l - 0.01, 0), (l + 0.05, 1)] for l in lightT], []) + [(DUR + 1, 1)])
if AMB == 'train':
    rum = lp(brown(N / SR), 160) ; rum = norm(rum, 1) * 0.16 * (0.85 + 0.15 * np.sin(2 * np.pi * T / 3.1))
    clk = np.zeros(N); tt = 0.3
    while tt < DUR:
        for d_ in (0, 0.13):
            i = int((tt + d_) * SR); n_ = int(0.09 * SR)
            if i + n_ < N: clk[i:i + n_] += bp(noise(0.09), 180, 1400) * np.exp(-np.arange(n_) / SR / 0.025) * (0.5 if d_ else 0.7)
        tt += 1.18
    amb = rum + clk * 0.5 + hum
elif AMB == 'rain':
    amb = norm(bp(noise(N / SR), 800, 9000), 1) * 0.07 * (0.8 + 0.2 * np.sin(2 * np.pi * T / 7.3)) + norm(lp(brown(N / SR), 200), 1) * 0.05
elif AMB == 'wind':
    amb = norm(bp(brown(N / SR), 150, 1200), 1) * 0.12 * (0.6 + 0.4 * np.sin(2 * np.pi * T / 9.1) ** 2)
elif AMB == 'street':
    amb = norm(lp(brown(N / SR), 300), 1) * 0.09 + norm(bp(noise(N / SR), 300, 2500), 1) * 0.015
elif AMB == 'forest':
    amb = norm(bp(brown(N / SR), 200, 2500), 1) * 0.05 * (0.7 + 0.3 * np.sin(2 * np.pi * T / 11)) 
    for c0 in np.arange(2.0, DUR, 6.7):   # a far cricket now and then
        i = int(c0 * SR); n_ = int(0.6 * SR); tt_ = np.arange(n_) / SR
        if i + n_ < N: amb[i:i + n_] += np.sin(2 * np.pi * 4300 * tt_) * (np.sin(2 * np.pi * 30 * tt_) > 0) * 0.01 * np.exp(-tt_ / 0.3)
elif AMB == 'none':
    amb = np.zeros(N)
else:   # room: a quiet room tone and the fridge/fluorescent hum
    amb = norm(lp(brown(N / SR), 250), 1) * 0.04 + hum * 1.5
amb *= envelope([(0, 0), (0.3, 1), (revT - 0.7, 1), (revT - 0.35, 0.25), (silT - 0.02, 0.25), (silT, 0)])
amb_st = np.stack([amb, np.roll(amb, 700)], 1) * (0.6 + 0.4 * duck)[:, None]

# ---------------- foley ----------------
fx = np.zeros((N, 2))
def punch(near=0):   # a conductor's ticket punch: the lever squeezing (a dry metal "chk"), the die snapping through card, a short ring of steel
    d = 0.5; tt_ = t_(d)
    squeeze = bp(noise(d), 900, 3200) * np.exp(-tt_ / 0.012) * 0.7
    snap_t = tt_ - 0.045; snap = bp(noise(d), 2500, 11000) * np.exp(-np.clip(snap_t, 0, None) / 0.006) * (snap_t >= 0) * 1.1
    ring = sum(np.sin(2 * np.pi * f * snap_t) * a for f, a in ((2140, 0.35), (3460, 0.25), (5230, 0.15))) * np.exp(-np.clip(snap_t, 0, None) / 0.07) * (snap_t >= 0)
    body = np.sin(2 * np.pi * 180 * snap_t) * np.exp(-np.clip(snap_t, 0, None) / 0.03) * (snap_t >= 0) * (0.15 + 0.35 * near)   # closer: you hear the body of the tool
    x_ = squeeze + snap + ring + body
    wet = 0.5 - 0.2 * near   # far ones sit in the car's echo, the last one is dry, right at your ear
    ir_ = noise(0.6) * env_exp(0.6, 0.12); ir_ = lp(ir_, 4000); ir_ /= np.abs(ir_).sum() / 3
    return x_ * (1 - wet) + fftconvolve(x_, ir_)[:len(x_)] * wet
def step(g=1.0):   # a heavy shoe on the car's ribbed floor: heel thump, then a scuff
    d = 0.4; tt_ = t_(d); return np.sin(2 * np.pi * 85 * tt_) * np.exp(-tt_ / 0.05) * 0.8 + lp(noise(d), 900) * np.exp(-tt_ / 0.03) * 0.5 + bp(noise(d), 1500, 5000) * np.exp(-np.clip(tt_ - 0.06, 0, None) / 0.05) * (tt_ > 0.06) * 0.12
def breath(d=1.6):   # a slow exhale right beside you
    tt_ = t_(d); e_ = np.sin(np.pi * np.clip(tt_ / d, 0, 1)) ** 2; return bp(noise(d), 400, 2600) * e_ * 0.35
def rustle(d=0.7):   # many newspapers at once
    tt_ = t_(d); return bp(noise(d), 1500, 7000) * (0.4 + 0.6 * np.abs(np.sin(2 * np.pi * 9 * tt_))) * np.exp(-tt_ / 0.35) * 0.6
def chime():   # the doors' two-tone chime
    d = 1.4; tt_ = t_(d); a = np.sin(2 * np.pi * 784 * tt_) * np.exp(-tt_ / 0.5) * (tt_ < 0.55); b = np.sin(2 * np.pi * 622 * (tt_ - 0.55)) * np.exp(-(tt_ - 0.55) / 0.6) * (tt_ >= 0.55)
    return (a + b) * 0.5
def brakes():   # a long metal squeal as the train slows
    d = 2.2; tt_ = t_(d); f = 2400 - 400 * tt_; return np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.25 * np.clip(tt_ / 0.3, 0, 1) * np.exp(-tt_ / 1.4) + bp(noise(d), 300, 1200) * 0.15 * np.exp(-tt_ / 1.2)
def boom():
    d = 2.8; tt_ = t_(d); f = 46 * np.exp(-tt_ / 1.2) + 28
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt_ / 0.9) * np.clip(tt_ / 0.015, 0, 1) + lp(noise(d), 120) * np.exp(-tt_ / 0.4) * 0.5
def hit():
    d = 3.2; tt_ = t_(d); f = 52 * np.exp(-tt_ / 1.5) + 30
    x_ = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt_ / 1.1) + 0.35 * np.sin(4 * np.pi * np.cumsum(f) / SR) * np.exp(-tt_ / 0.6)
    return (x_ + lp(noise(d), 180) * np.exp(-tt_ / 0.15) * 0.6) * 0.9
for e_ in [e for e in EV if e['type'] == 'punch']: place(fx, punch(e_.get('near', 0) / 2), e_['t'], 0.8 * e_.get('g', 1), e_.get('pan', 0))   # closer each time: louder, drier, further right (your ear)
for e_ in [e for e in EV if e['type'] == 'step']: place(fx, step(), e_['t'], 0.45 * e_.get('g', 1), e_.get('pan', 0))
for e_ in [e for e in EV if e['type'] == 'breath']: place(fx, breath(), e_['t'], 0.5 * e_.get('g', 1), e_.get('pan', 0))
def ringtone(d):   # a plain phone ringtone: a three-note marimba figure, twice, then a gap; repeats
    out = np.zeros(int(d * SR)); t0 = 0.0
    while t0 < d:
        for k, (f, off) in enumerate([(1319, 0), (1568, 0.12), (1976, 0.24), (1319, 0.48), (1568, 0.6), (1976, 0.72)]):
            i = int((t0 + off) * SR); n_ = int(0.18 * SR); tt_ = np.arange(n_) / SR
            if i + n_ < len(out): out[i:i + n_] += (np.sin(2 * np.pi * f * tt_) + 0.3 * np.sin(4 * np.pi * f * tt_)) * np.exp(-tt_ / 0.06)
        t0 += 2.0
    return out * 0.5
for e_ in [e for e in EV if e['type'] == 'ring']:
    r_ = ringtone(e_.get('t1', e_['t'] + 4.0) - e_['t'])
    if e_.get('far'): r_ = lp(r_, 1400) * 0.45                     # through a door, a car away
    r_ *= np.clip(np.arange(len(r_)) / SR / 0.02, 0, 1) * np.clip((len(r_) / SR - np.arange(len(r_)) / SR) / 0.03, 0, 1)
    place(fx, r_, e_['t'], 0.5, -0.2 if e_.get('far') else 0.15)
def buzz(d):   # the phone vibrating in your pocket: low pulses
    tt_ = t_(d); return np.sin(2 * np.pi * 165 * tt_) * (np.floor(tt_ * 1.4) % 2 == 0) * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 22 * tt_))) * 0.35
for e_ in [e for e in EV if e['type'] == 'buzz']: place(fx, lp(buzz(e_.get('t1', e_['t'] + 1.6) - e_['t']), 900), e_['t'], 0.4)
def sting(d=2.4):   # a thin high shimmer
    tt_ = t_(d); return sum(np.sin(2 * np.pi * f * tt_) for f in (1760, 2637, 3520)) / 3 * np.clip(tt_ / 0.3, 0, 1) * np.exp(-tt_ / 0.8) * 0.25
for c_ in ats('sting'): place(fx, sting(), c_, 0.35)
for e_ in [e for e in EV if e['type'] == 'rustle']: place(fx, rustle(), e_['t'], 0.5 * e_.get('g', 1))
for c_ in ats('chime'): place(fx, chime(), c_, 0.4)
for c_ in ats('brakes'): place(fx, brakes(), c_, 0.4)
for c_ in ats('whoosh'): place(fx, sfx.whoosh(0.35, 0.8), c_, 0.45)
for c_ in ats('boom'): place(fx, boom(), c_, 0.7)
def thud():   # a dull low thump (a kick, a footstep from a whole car at once)
    d = 0.5; tt_ = t_(d); return (np.sin(2 * np.pi * 70 * tt_) * np.exp(-tt_ / 0.08) + lp(noise(d), 300) * np.exp(-tt_ / 0.05) * 0.6) * 0.9
for c_ in ats('thud'): place(fx, thud(), c_, 0.6)
def knock():   # a knuckle on wood: a sharp tap and a hollow body
    d = 0.35; tt_ = t_(d); return (bp(noise(d), 300, 2500) * np.exp(-tt_ / 0.012) * 1.2 + np.sin(2 * np.pi * 140 * tt_) * np.exp(-tt_ / 0.05) * 0.8) * 0.8
def creak(d=0.75, seed=0):   # an old wooden step taking weight: stick-slip ticks (speeding up, then slowing) ringing through the board's resonances, over a soft heel thud
    r_ = np.random.default_rng(seed + 11); n = int(d * SR); x_ = np.zeros(n); tt_ = np.arange(n) / SR
    t0 = 0.05
    while t0 < d - 0.05:
        k = t0 / d; rate = 35 + 90 * np.sin(np.pi * k) + r_.uniform(-12, 12)
        i = int(t0 * SR); x_[i] += r_.uniform(0.6, 1.0); t0 += 1 / rate
    y_ = np.zeros(n)
    for f, q, g in ((310, 18, 1.0), (640, 22, 0.6), (1180, 26, 0.35)):
        w = 2 * np.pi * f / SR; rr_ = np.exp(-w / (2 * q))
        y_ += lfilter([1 - rr_], [1, -2 * rr_ * np.cos(w), rr_ * rr_], x_) * g
    y_ *= np.sin(np.pi * np.clip(tt_ / d, 0, 1)) ** 0.7
    th = np.sin(2 * np.pi * 75 * tt_) * np.exp(-tt_ / 0.06) * 0.5 + lp(noise(d), 400) * np.exp(-tt_ / 0.03) * 0.3
    return y_ / (np.abs(y_).max() + 1e-9) * 0.35 + th * 0.6
def clank():   # a metal flap swinging shut
    d = 0.8; tt_ = t_(d); return sum(np.sin(2 * np.pi * f * tt_) * a for f, a in ((620, 0.5), (1430, 0.3), (2710, 0.2))) * np.exp(-tt_ / 0.12) + bp(noise(d), 1000, 6000) * np.exp(-tt_ / 0.01) * 0.6
def beep():
    d = 0.16; tt_ = t_(d); return np.sin(2 * np.pi * 1900 * tt_) * np.clip((d - tt_) / 0.02, 0, 1) * 0.35
def static(d=1.2):   # radio hiss with a squelch tail
    tt_ = t_(d); return bp(noise(d), 800, 6000) * (0.5 + 0.5 * np.abs(np.sin(2 * np.pi * 3.1 * tt_))) * np.exp(-tt_ / (d * 0.6)) * 0.35
def scrape():   # a chair leg dragged on stone
    d = 0.7; tt_ = t_(d); return bp(noise(d), 300, 1800) * (0.5 + 0.5 * np.sin(2 * np.pi * 40 * tt_)) * np.sin(np.pi * tt_ / d) * 0.5
for e_ in [e for e in EV if e['type'] == 'knock']: place(fx, knock(), e_['t'], 0.7 * e_.get('g', 1), e_.get('pan', 0))
for k_, e_ in enumerate([e for e in EV if e['type'] == 'creak']): place(fx, creak(seed=k_), e_['t'], 0.6 * e_.get('g', 1), e_.get('pan', -0.2))
for e_ in [e for e in EV if e['type'] == 'clank']: place(fx, clank(), e_['t'], 0.5 * e_.get('g', 1), e_.get('pan', 0))
for e_ in [e for e in EV if e['type'] == 'beep']: place(fx, beep(), e_['t'], 0.4 * e_.get('g', 1))
for e_ in [e for e in EV if e['type'] == 'static']: place(fx, static(e_.get('t1', e_['t'] + 1.2) - e_['t']), e_['t'], 0.4 * e_.get('g', 1))
for e_ in [e for e in EV if e['type'] == 'scrape']: place(fx, scrape(), e_['t'], 0.5 * e_.get('g', 1), e_.get('pan', 0))
# ---------------- the end-card jingle: an unresolved music-box sting for cliffhangers, a slow closing cadence for the final part ----------------
from score import musicbox, felt, midi, reverb
def jingle(final):
    d = 4.6; Nj = int(d * SR); J = np.zeros((Nj, 2))
    def put_(x, t0, g=1.0, pan=0.0):
        i = int(t0 * SR); x = x[: Nj - i]
        J[i:i + len(x), 0] += x * g * np.sqrt(0.5 * (1 - pan)); J[i:i + len(x), 1] += x * g * np.sqrt(0.5 * (1 + pan))
    tt_ = np.arange(Nj) / SR
    if not final:   # cliffhanger: a falling minor phrase that stops on the tritone, a detuned bell, a breath of reversed air
        for k_, (t0, n) in enumerate([(0.0, 81), (0.28, 77), (0.56, 74), (0.84, 73), (1.4, 68)]):
            put_(musicbox(midi(n), SR, d=2.6, vel=0.9), t0, 1.0, 0.3 * np.sin(k_))
            put_(musicbox(midi(n) * 1.012, SR, d=2.6, vel=0.35), t0 + 0.02, 1.0, -0.3)
        sw = lp(noise(1.2), 2500) * np.linspace(0, 1, int(1.2 * SR)) ** 3 * 0.25
        put_(sw, 0.2, 1.0)
        bell = sum(np.sin(2 * np.pi * f * tt_) * a for f, a in ((midi(44), 0.6), (midi(44) * 2.76, 0.25), (midi(44) * 5.4, 0.12))) * np.exp(-np.clip(tt_ - 1.4, 0, None) / 1.4) * (tt_ >= 1.4)
        J += np.stack([bell, bell], 1) * 0.25
    else:           # final part: a slow minor cadence that resolves low, then one deep bell and a music box note left hanging
        for t0, ch in [(0.0, [57, 60, 64]), (0.9, [53, 57, 60]), (1.8, [52, 56, 59]), (2.7, [45, 52, 57])]:
            for k_, n in enumerate(ch): put_(felt(midi(n), SR, 3.4, 0.7), t0 + 0.03 * k_, 0.9, 0.2 * (k_ - 1))
        put_(musicbox(midi(81), SR, d=2.4, vel=0.6), 3.3, 0.8, 0.3)
        bell = sum(np.sin(2 * np.pi * f * tt_) * a for f, a in ((midi(33), 0.7), (midi(33) * 2.0, 0.3), (midi(33) * 3.01, 0.15))) * np.exp(-np.clip(tt_ - 2.7, 0, None) / 1.8) * (tt_ >= 2.7)
        J += np.stack([bell, bell], 1) * 0.3
    J = reverb(J, SR, secs=3.0, mix=0.4)
    return J / (np.abs(J).max() or 1) * 0.6
_he = [e for e in EV if e['type'] == 'hit'][0]
place(fx, hit() * 0.6, hitT, 0.25)
place(fx, jingle(bool(_he.get('final'))), hitT + 0.15, 1.6)
gate = envelope([(0, 1), (silT - 0.02, 1), (silT, 0), (hitT - 0.01, 0), (hitT, 1)])

# ---------------- sum ----------------
def lufs(x, short=False):
    x = np.atleast_2d(x.T).T
    y = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, 0.73248077421585], x, axis=0)
    y = lfilter([1.0, -2.0, 1.0], [1, -1.99004745483398, 0.99007225036621], y, axis=0)
    blk, hop = (int(3 * SR), int(0.1 * SR)) if short else (int(0.4 * SR), int(0.1 * SR))
    ms = np.array([(y[i:i + blk] ** 2).mean(0).sum() for i in range(0, len(y) - blk, hop)])
    L = -0.691 + 10 * np.log10(ms + 1e-20)
    if short: return L.max()
    g = ms[L > -70]; g = g[-0.691 + 10 * np.log10(g + 1e-20) > -0.691 + 10 * np.log10(g.mean()) - 10]
    return -0.691 + 10 * np.log10(g.mean())
bed = (music + amb_st) * gate[:, None] * 0.7
fxg = fx * gate[:, None]
VO_LUFS = -16.0
vo *= 10 ** ((VO_LUFS - lufs(vo)) / 20)
for name, stem in (('bed', bed), ('fx', fxg)):
    over = max(lufs(stem) - (VO_LUFS - 14), lufs(stem, True) - (VO_LUFS - 12))
    if over > 0: stem *= 10 ** (-over / 20)
bed *= 10 ** (((VO_LUFS - 12.5) - lufs(bed, True)) / 20)
bed *= lvl[:, None]   # the after-intro dip (set above), applied after the level match so the match can't undo it
out = vo + bed + fxg
print(f'voice {lufs(vo):.1f} LUFS | bed {lufs(bed):.1f} (max 3 s {lufs(bed, True):.1f}) | fx {lufs(fxg):.1f} (max 3 s {lufs(fxg, True):.1f}) | mix {lufs(out):.1f} LUFS')
pk = np.abs(out).max(); print(f'peak {20 * np.log10(pk):.1f} dBFS')
if pk > 0.89: out *= 0.89 / pk
out = out[: int(DUR * SR)]
os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
sf.write(os.path.join(HERE, 'out', 'mix.wav'), out.astype(np.float32), SR)
for nm, st in (('vo', vo), ('bed', bed), ('fx', fxg)): sf.write(os.path.join(HERE, 'out', f'stem_{nm}.wav'), st[: int(DUR * SR)].astype(np.float32), SR)
print('mix', round(len(out) / SR, 2), 's ->', os.path.join(HERE, 'out', 'mix.wav'))
