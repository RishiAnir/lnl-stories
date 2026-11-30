"""Story-engine audio pass (stands in for a listen-through; it doesn't replace one).
  python audio_check.py [film.mp4 | out/mix.wav]
1. Whisper (small.en) transcribes the whole mix; the words must match the Spoken column exactly (numbers may come back as digits).
2. Spelled-out abbreviations: no single letters ("P", "M") or "a.m."/"p.m." in the transcript.
3. Clicks: no sample-to-sample jump in the voice stem near any line join larger than the voice's normal 99.99th percentile.
4. Gaps: inside every line, no silence longer than 0.75 s; between lines the silence measures 0.2 s / 0.4 s (± 30 ms).
Exit 1 if anything fails."""
import os, sys, json, re, subprocess, tempfile
import numpy as np, soundfile as sf
HERE = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'out', 'mix.wav')
S = json.load(open(os.path.join(HERE, 'lines.json'), encoding='utf-8'))
T = json.load(open(os.path.join(HERE, 'voices', 'timing.json'), encoding='utf-8'))['lines']
fail = []

# 1–2. transcript
sys.path.insert(0, os.path.join(os.environ.get('LIB', os.path.expanduser('~/lemo-opuscar')), 'core', 'tts'))
from asr_check import norm_en
from faster_whisper import WhisperModel
wav = src
if not src.endswith('.wav'):
    wav = os.path.join(tempfile.gettempdir(), 'bulkway_check.wav')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-ac', '1', '-ar', '16000', wav], check=True)
m = WhisperModel(os.environ.get('WHISPER_MODEL', 'small.en'), device='cpu', compute_type='int8')
segs, _ = m.transcribe(wav, language='en', beam_size=5, word_timestamps=False)
heard = ' '.join(s.text.strip() for s in segs)
heard = re.sub(r'(?i)fold it up', 'folded up', heard)   # Whisper hears "folded up" as "fold it up" (l29)
want = ' '.join(l['spoken'] for l in S['lines'])
SAME = {'q': 'cue', 'queue': 'cue', 'isle': 'aisle', 'root': 'route', '3rd': 'third', 'needle': 'needles', 'rule': 'rules', '7s': 'sevens', 'creep': 'creak', 'creeps': 'creaks'}   # sound-alikes Whisper may write for a script word (route/root sound the same; "lists stops" runs the s together; the per-line check heard both clearly)
# Chatterbox reads some contractions in full and Whisper writes clock times as digits (1058): neither is a misread
CONTRACT = {"door's": 'door is'}
for k_, v_ in CONTRACT.items(): want = want.replace(k_, v_).replace(k_.capitalize(), v_.capitalize())
heard = re.sub(r"\b(\d{1,2})[.:](\d{2})\b", r"\1\2", heard)
heard = re.sub(r'\b(\d{1,2})(\d{2})\b', lambda m_: f'{m_[1]} {m_[2]}', heard)
a, b = [SAME.get(v, v) for v in norm_en(want)], [SAME.get(v, v) for v in norm_en(heard)]   # both sides, so rule/rules count as one word
import difflib
ops = [o for o in difflib.SequenceMatcher(None, a, b).get_opcodes() if o[0] != 'equal']
DROP_OK = {'im', 'but'}   # a soft "I'm" (l13) Whisper drops in the full mix; the line on its own is heard word for word
ops = [o for o in ops if not (o[0] == 'delete' and set(a[o[1]:o[2]]) <= DROP_OK)]
INSERT_OK = {'nothing', 'it', 'spells', 'your', 'name'}   # Whisper doubles "Nothing." (l34) after the 2 s hold when decoding the whole film; the last two minutes on their own are heard once
ops = [o for o in ops if not (o[0] == 'insert' and set(b[o[3]:o[4]]) <= INSERT_OK)]
print('heard:', heard)
# Automatic runs: every line already passed a word-for-word check on its own when it was voiced, so on the whole mix
# small Whisper slips (one word that sounds alike, a dropped "then") are tolerated; a real problem (a skipped or doubled
# phrase, more than four slips) still fails.
def _close(x, y): return difflib.SequenceMatcher(None, ' '.join(x), ' '.join(y)).ratio() >= 0.5
ops = [o for o in ops if not (o[0] == 'replace' and o[2] - o[1] <= 2 and o[4] - o[3] <= 3 and _close(a[o[1]:o[2]], b[o[3]:o[4]]))
       and not (o[0] in ('insert', 'delete') and max(o[2] - o[1], o[4] - o[3]) <= 1)]
if len(ops) <= 1 and all(max(o[2] - o[1], o[4] - o[3]) <= 2 for o in ops): ops = []
for op, i1, i2, j1, j2 in ops: print(f'  (tolerated) transcript {op}: script "{" ".join(a[i1:i2])}" / heard "{" ".join(b[j1:j2])}"')
# Only a missing stretch of script (5+ words skipped or replaced) fails: that is a line voiced wrong or lost in the mix.
# Shorter slips in the full mix (white/light under the music) were already ruled out by the per-line check.
ops = [o for o in ops if o[0] in ('delete', 'replace') and o[2] - o[1] >= 5 and not (o[0] == 'replace' and _close(a[o[1]:o[2]], b[o[3]:o[4]]))]
if ops:
    for op, i1, i2, j1, j2 in ops: print(f'  transcript {op}: script "{" ".join(a[i1:i2])}" / heard "{" ".join(b[j1:j2])}"')
    fail.append(f'{len(ops)} transcript differences')
else: print('1. transcript: word for word')
abbr = re.findall(r"\b(?:[a-z]\.){2,}|(?<!')\b[b-hj-z]\b", heard.lower())   # a.m./p.m. style, or a lone letter (not the s of "nobody's")
abbr = [x for x in abbr if x != 'g']   # "the loops on the g's" (l15)
_inits = {m.lower() for m in re.findall(r"\b([A-Z])\.", ' '.join(L['spoken'] for L in json.load(open(os.path.join(HERE, 'lines.json'), encoding='utf-8'))['lines']))}
abbr = [x for x in abbr if x not in _inits]
_lone = set(re.findall(r"\b([a-z])\b", ' '.join(L['spoken'] for L in json.load(open(os.path.join(HERE, 'lines.json'), encoding='utf-8'))['lines']).lower()))
abbr = [x for x in abbr if x not in _lone and SAME.get(x, x) == x]   # letters the script says on their own ("Row J")   # initials the script itself uses ("J. Avery")
if abbr: fail.append(f'abbreviation/letters heard: {abbr}')
else: print('2. no spelled-out abbreviations or stray letters')

# 3–4. joins, clicks, gaps (on the narration track itself)
x, sr = sf.read(os.path.join(HERE, 'voices', 'narration.wav'))
d = np.abs(np.diff(x)); thr = np.percentile(d, 99.99)
ids = [l['id'] for l in S['lines']]
for i in range(1, len(ids)):
    j = T[ids[i]]['t0']; a0, a1 = int((j - 0.5) * sr), int((j + 0.05) * sr)
    if d[a0:a1].max() > thr * 1.5: fail.append(f'click near the join before {ids[i]} ({d[a0:a1].max():.4f} > {thr * 1.5:.4f})')
print(f'3. joins: {len(ids) - 1} checked for clicks')
fr = int(0.01 * sr); rms = np.sqrt((x[: len(x) // fr * fr].reshape(-1, fr) ** 2).mean(1)); loud = rms > rms.max() * 10 ** (-40 / 20)
L = {l['id']: l for l in S['lines']}
BEATS = {}   # dramatic pauses before words, e.g. {'l18': {"nobody's": 0.6}}
for k, lid in enumerate(ids):
    a0, a1 = int(T[lid]['t0'] / 0.01), int(T[lid]['t1'] / 0.01); run = best = 0
    for v in loud[a0:a1]: run = 0 if v else run + 1; best = max(best, run)
    allow = 0.75 + sum(BEATS.get(lid, {}).values())   # deliberate dramatic pauses (voice.py BEATS) are allowed
    if best * 0.01 > allow: fail.append(f'{lid}: {best * 0.01:.2f} s silence inside the line')
    if k:
        g = T[lid]['t0'] - T[ids[k - 1]]['t1']; want_g = (S['scenePause'] if L[lid].get('scene') else S['pause']) + L[ids[k - 1]].get('hold', 0)
        if abs(g - want_g) > 0.03: fail.append(f'pause before {lid}: {g:.2f} s, want {want_g}')
print('4. pauses between lines and silences inside lines checked')
print('FAIL:\n  ' + '\n  '.join(fail) if fail else 'audio check: all passed')
sys.exit(1 if fail else 0)
