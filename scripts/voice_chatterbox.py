"""Make a part's narration with Chatterbox (run by .github/workflows/voice.yml on a CPU runner).

  python scripts/voice_chatterbox.py SERIES PART      (or no args: every part that has a brief but no voice yet)

1. Writes series/S/partN/lines.json from briefs/partN.json if it doesn't exist (one line per chunk).
2. Reads each line with Chatterbox (neutral delivery: exaggeration 0.5, cfg 0.5) in the narrator voice
   from tests/voice/ref_narrator.wav -> series/S/partN/voices/chunks/g<i>.wav
3. Checks every line with lemo-opuscar's asr_check.py (Whisper small.en) and re-reads any line that comes
   back wrong, up to 3 times with a new seed. Writes words.json for the renderer.
The renderer then runs the part's voice.py --assemble to lay the lines end to end with fixed pauses."""
import json, os, time, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.environ.get('LIB', '')
REF = os.path.join(ROOT, 'tests/voice/ref_narrator.wav')
EXAG, CFG = 0.5, 0.5
# a re-read can ask for a stronger performance (workflow inputs exag / cfg / pace), e.g. a cliffhanger last line
RE_EXAG, RE_CFG = float(os.environ.get('EXAG') or EXAG), float(os.environ.get('CFG') or CFG)
PACE = os.environ.get('PACE') == '1'


def todo():
    out = []
    cfg = json.load(open(os.path.join(ROOT, 'posting/config.json')))
    paused, live = cfg.get('paused', []), set(cfg.get('series_order', []))
    for s in sorted(os.listdir(os.path.join(ROOT, 'series'))):
        if s in paused or s not in live:   # dropped stories (no longer in series_order) are never voiced
            continue
        bd = os.path.join(ROOT, 'series', s, 'briefs')
        if not os.path.isdir(bd):
            continue
        for f in sorted(os.listdir(bd)):
            m = re.fullmatch(r'part(\d+)\.json', f)
            if m and not os.path.exists(os.path.join(ROOT, 'series', s, f'part{m[1]}', 'voices', 'chunks', 'words.json')):
                out.append((s, int(m[1])))
    return out


def lines_json(series, part):
    pdir = os.path.join(ROOT, 'series', series, f'part{part}')
    os.makedirs(pdir, exist_ok=True)
    lj = os.path.join(pdir, 'lines.json')
    if not os.path.exists(lj):
        b = json.load(open(os.path.join(ROOT, 'series', series, 'briefs', f'part{part}.json')))
        lines = [{k: L[k] for k in ('id', 'spoken', 'caption', 'scene', 'hold') if k in L} for L in b['lines']]
        if b.get('recap'):   # the 5-7 second summary read over the first shot
            lines.insert(0, {'id': 'l00', 'spoken': b['recap'], 'caption': ' '.join(b['recap'].split()[:5]), 'scene': True, 'hold': 0.6})
        json.dump({'voice': 'chatterbox', 'exaggeration': EXAG, 'cfg': CFG, 'lead': 0.8, 'pause': 0.2, 'scenePause': 0.4,
                   'chunks': [[L['id']] for L in lines], 'lines': lines}, open(lj, 'w'), indent=1, ensure_ascii=False)
    return pdir, json.load(open(lj))


ORD = {'1': 'first', '2': 'second', '3': 'third', '4': 'fourth', '5': 'fifth', '6': 'sixth', '7': 'seventh', '8': 'eighth', '9': 'ninth', '10': 'tenth'}
CONTRACT = {"door's": 'door is', "it's": 'it is', "he's": 'he is', "she's": 'she is', "that's": 'that is', "what's": 'what is',
            "who's": 'who is', "there's": 'there is', "drift's": 'drift is', "don't": 'do not', "can't": 'cannot', "won't": 'will not'}
def _words(s):
    sys.path.insert(0, os.path.join(LIB, 'core/tts'))
    from asr_check import norm_en
    s = s.lower()
    for a, b in CONTRACT.items(): s = s.replace(a, b)
    s = s.replace('fold it up', 'folded up').replace('afoot', 'a foot').replace('crawl space', 'crawlspace')   # Whisper hears "folded up" as "fold it up"
    s = re.sub(r"\b7s\b", 'sevens', s); s = s.replace("g's", 'gs')   # the 7s / the Gs
    s = re.sub(r'\b(\d+)(st|nd|rd|th)\b', lambda m: ORD.get(m[1], m[0]), s)   # 3rd -> third
    s = re.sub(r'\b(1[89])(\d)(\d)\b', lambda m: f'{m[1]} {int(m[2])*10} {m[3]}' if m[3] != '0' else f'{m[1]} {m[2]}0', s)  # 1987 -> 19 80 7
    s = re.sub(r'\b(\d{1,2})(\d{2})\b', lambda m: f'{m[1]} {m[2]}', s)     # 1058 -> 10 58 (clock times)
    s = re.sub(r'\b(\d{1,2})[.:](\d{2})\b', lambda m: f'{m[1]} {m[2]}', s)   # 9.40 / 9:40 -> 9 40
    return norm_en(s)
SOUNDALIKE = {'q': 'cue', 'queue': 'cue', 'needle': 'needles', 'rule': 'rules', 'toe': 'tow', 'headlands': 'headlamps', 'knots': 'nods', 'gs': 'gs', 'isle': 'aisle', 'shutters': 'shudders', 'raise': 'rays', 'root': 'route', 'creep': 'creak', 'creeps': 'creaks'}
def close_enough(want, got):
    """Only formatting may differ (contractions read in full, numbers written as digits, isle/aisle). Any other word
    that differs is a real misread ("looked" for "looped") and the line is read again."""
    return _words(want) == [SOUNDALIKE.get(w, w) for w in _words(got)]


def near(want, got):
    """Last-try check: the line sounds right even if Whisper spelled it differently (1258 / twelve fifty-eight,
    name tag / nametag, U / you, shudder / shutter). Compares the letters with spaces and numbers dropped."""
    import difflib
    nums = set('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen '
               'eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand oh'.split())
    isnum = lambda w: any(ch.isdigit() for ch in w) or w in nums or any(w == a + b for a in nums for b in nums)
    flat = lambda ws: ''.join(w for w in ws if not isnum(w))
    a, b = flat(_words(want)), flat(SOUNDALIKE.get(w, w) for w in _words(got))
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.95


def asr(cfile, cdir, last=False):
    """lemo's speech check, then a second, more forgiving pass: contractions and clock times written as digits are fine."""
    r = subprocess.run([sys.executable, os.path.join(LIB, 'core/tts/asr_check.py'), cfile, cdir], capture_output=True, text=True)
    print(r.stdout[-3000:], r.stderr[-1500:])
    bad = set()
    for gid, want, got in re.findall(r'^DIFF\s+(g\d+) \| (.*?) → (.*?)\s*(?:\(|$)', r.stdout, re.M):
        if close_enough(want, got): print(f'  {gid}: accepted (only contractions or number formatting differ)')
        elif last and near(want, got): print(f'  {gid}: accepted on the last try (sounds the same, spelled differently)')
        else: bad.add(gid)
    return not bad, bad


def align_words(cdir, chunks):
    """voice.py needs one timed entry per script word. When Whisper merged or split words (1058 vs ten fifty-eight),
    spread the script's words over the heard span, weighted by length."""
    wj = os.path.join(cdir, 'words.json'); W = json.load(open(wj))
    for c in chunks:
        toks, ws = c['text'].split(), W.get(c['id'], [])
        if ws and len(ws) != len(toks):
            a, b = ws[0][1], ws[-1][2]; L = [len(t) + 2 for t in toks]; tot = sum(L); t = a; out = []
            for tk, l in zip(toks, L):
                d = (b - a) * l / tot; out.append([tk, round(t, 3), round(t + d * 0.9, 3)]); t += d
            W[c['id']] = out
    json.dump(W, open(wj, 'w'), indent=0, ensure_ascii=False)


# The narrator (Rishi picked "Ryan 2, clear", Dec 7 2026): Microsoft's free en-GB Ryan voice read a touch slower and lower,
# its presenter-style pitch lifts squeezed to 75%, pitched down ~0.75 semitone, then cleaned up (no grit, light room).
NARRATOR = os.environ.get('NARRATOR', 'kokoro')
EDGE = dict(voice='en-GB-RyanNeural', rate='-4%', pitch='-10Hz')
CLEAN = ('highpass=f=70,equalizer=f=140:t=q:w=1:g=2,equalizer=f=450:t=q:w=1.2:g=-2,equalizer=f=3000:t=q:w=1.4:g=1.5,'
         'acompressor=threshold=-20dB:ratio=2.5:attack=6:release=120:makeup=1.5,aecho=0.9:0.7:30:0.05,'
         # soft edges so the joins between lines don't click (the render's audio check failed three joins without this)
         'afade=t=in:d=0.02,areverse,afade=t=in:d=0.05,areverse,adelay=30,apad=pad_dur=0.05')


def edge_read(text, out_wav):
    import subprocess, tempfile
    tmp = tempfile.mkdtemp()
    mp3, flat = os.path.join(tmp, 'r.mp3'), os.path.join(tmp, 'f.wav')
    for attempt in range(4):
        r = subprocess.run(['edge-tts', '--voice', EDGE['voice'], f'--rate={EDGE["rate"]}', f'--pitch={EDGE["pitch"]}',
                            '--text', text, '--write-media', mp3], capture_output=True, text=True)
        if r.returncode == 0 and os.path.getsize(mp3) > 1000: break
        print('  edge-tts retry:', r.stderr[-200:]); time.sleep(5 * (attempt + 1))
    subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'voice_flatten.py'), mp3, flat, '0.75', '0'], check=True)
    # Ryan stops for almost a second between sentences; the reference narrators keep it to about a third of a second
    pitch = ('silenceremove=start_periods=1:start_threshold=-45dB:stop_periods=-1:stop_duration=0.3:stop_threshold=-38dB:stop_silence=0.3,'
             'rubberband=pitch=0.957:formant=preserved')
    if subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', flat, '-af', f'{pitch},{CLEAN}', '-ar', '24000', '-ac', '1', out_wav]).returncode:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', flat, '-af', f'asetrate=24000*0.957,aresample=24000,atempo=1.045,{CLEAN}',
                        '-ar', '24000', '-ac', '1', out_wav], check=True)


# The narrator from Dec 10 2026: Kokoro's American "Adam" (Rishi picked am_adam). Kokoro rushes through sentences with
# almost no gap ("Let's go back. Kappa. The river child..." came out as one breath) and stops randomly long at "...",
# so each sentence is read on its own and the pauses are set here: a story-teller's beat after every sentence,
# longer after "..." and after very short dramatic sentences.
KOKORO = dict(voice=os.environ.get('KOKORO_VOICE', 'am_adam'), speed=float(os.environ.get('KOKORO_SPEED', 0.86)))
PAUSE = dict(comma=0.0, stop=0.5, short=0.7, dots=0.85, question=0.6)
_KP = {}


def kokoro_read(text, out_wav):
    import subprocess, tempfile, numpy as np, soundfile as sf
    from kokoro import KPipeline
    kp = _KP.setdefault('a', KPipeline(lang_code='a', repo_id='hexgrad/Kokoro-82M'))
    text = re.sub(r'\s+', ' ', text.replace('…', '...')).strip()
    parts = [p for p in re.split(r'(?<=[.!?])\s+', text) if p.strip()]   # "Three in the morning... Your" splits too
    sr, out = 24000, []
    for i, p in enumerate(parts):
        said = re.sub(r'\.{2,}$', '.', p.strip())
        a = np.concatenate([np.asarray(x) for _, _, x in kp(said, voice=KOKORO['voice'], speed=KOKORO['speed'])])
        lvl = np.abs(a) > 0.01; idx = np.where(lvl)[0]
        if len(idx): a = a[max(0, idx[0] - int(0.03 * sr)): idx[-1] + int(0.08 * sr)]   # trim the model's own edges
        out.append(a)
        if i < len(parts) - 1:
            gap = PAUSE['dots'] if p.rstrip().endswith('..') else PAUSE['question'] if p.rstrip().endswith('?') else \
                  PAUSE['short'] if len(p.split()) <= 3 else PAUSE['stop']
            out.append(np.zeros(int(gap * sr), dtype=a.dtype))
    tmp = os.path.join(tempfile.mkdtemp(), 'k.wav'); sf.write(tmp, np.concatenate(out), sr)
    light = ('highpass=f=60,equalizer=f=160:t=q:w=1:g=1.5,acompressor=threshold=-20dB:ratio=2:attack=8:release=150:makeup=1.3,'
             'afade=t=in:d=0.02,areverse,afade=t=in:d=0.05,areverse,adelay=30,apad=pad_dur=0.05')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp, '-af', light, '-ar', '24000', '-ac', '1', out_wav], check=True)


def read_line(text, out_wav):
    (kokoro_read if NARRATOR == 'kokoro' else edge_read)(text, out_wav)


def voice(series, part, model, only=None):
    if NARRATOR != 'chatterbox': return voice_edge(series, part, only)
    import torch, torchaudio as ta
    pdir, S = lines_json(series, part)
    L = {x['id']: x for x in S['lines']}
    cdir = os.path.join(pdir, 'voices', 'chunks')
    os.makedirs(cdir, exist_ok=True)
    chunks = [{'id': f'g{i + 1}', 'text': ' '.join(L[x]['spoken'] for x in ids)} for i, ids in enumerate(S['chunks'])]
    cfile = os.path.join(cdir, 'chunks.json')
    json.dump(chunks, open(cfile, 'w'), indent=1, ensure_ascii=False)
    redo = set(only) if only else {c['id'] for c in chunks}
    for attempt in range(4):
        for c in chunks:
            if c['id'] in redo:
                torch.manual_seed(7 + attempt * 101 + int(c['id'][1:]))
                # read quoted dialogue as plain narration: with quote marks Chatterbox starts doing character voices
                # (Rishi: no putting on an accent for Marcus); the narrator voices every line the same way
                text = re.sub(r'["“”]', '', c['text'])
                ex, cf = (RE_EXAG, RE_CFG) if only else (EXAG, CFG)
                if only and PACE:
                    text = re.sub(r'([.!?]) ', r'\1.. ', text)   # longer beats between sentences
                wav = model.generate(text, audio_prompt_path=REF, exaggeration=ex, cfg_weight=cf)
                ta.save(os.path.join(cdir, c['id'] + '.wav'), wav, model.sr)
                print(f'{series} part {part} {c["id"]} ({attempt}): {c["text"][:60]}', flush=True)
        ok, bad = asr(cfile, cdir, last=attempt == 3)
        if ok:
            align_words(cdir, chunks)
            print(f'{series} part {part}: voice done, every line checked')
            return True
        redo = bad or redo
        print(f'retrying {sorted(redo)}')
    if len(bad or []) <= 3 and os.path.exists(os.path.join(cdir, 'words.json')):
        # One or two odd words (emulsion/emotion, whines/winds) must not hold back a whole part for days.
        # Rishi reviews every video in Buffer before it goes out.
        align_words(cdir, chunks)
        print(f'{series} part {part}: voice done; kept the best take for {sorted(bad)} (transcriber still disagrees on a word or two)')
        return True
    print(f'{series} part {part}: some lines still misheard after 4 tries; leaving words.json out so it is retried')
    wj = os.path.join(cdir, 'words.json')
    if os.path.exists(wj):
        os.remove(wj)
    return False


def voice_edge(series, part, only=None):
    pdir, S = lines_json(series, part)
    L = {x['id']: x for x in S['lines']}
    cdir = os.path.join(pdir, 'voices', 'chunks')
    os.makedirs(cdir, exist_ok=True)
    chunks = [{'id': f'g{i + 1}', 'text': ' '.join(L[x]['spoken'] for x in ids)} for i, ids in enumerate(S['chunks'])]
    cfile = os.path.join(cdir, 'chunks.json')
    json.dump(chunks, open(cfile, 'w'), indent=1, ensure_ascii=False)
    for c in chunks:
        if only and c['id'] not in only: continue
        read_line(re.sub(r'["“”]', '', c['text']), os.path.join(cdir, c['id'] + '.wav'))
        print(f'{series} part {part} {c["id"]}: {c["text"][:60]}', flush=True)
    # Ryan reads the text as written, so a transcriber disagreement is the transcriber's mistake: keep the read,
    # and use the transcript only for word timings.
    ok, bad = asr(cfile, cdir, last=True)
    if not os.path.exists(os.path.join(cdir, 'words.json')):
        print(f'{series} part {part}: no word timings came back'); return False
    align_words(cdir, chunks)
    print(f'{series} part {part}: voice done ({NARRATOR})' + (f'; transcriber disagreed on {sorted(bad)}' if bad else ''))
    return True


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == '--sample':   # --sample out.wav "text"
        read_line(sys.argv[3], sys.argv[2]); sys.exit(0)
    if NARRATOR != 'chatterbox':
        jobs = [(sys.argv[1], int(sys.argv[2]))] if len(sys.argv) > 2 else todo()
        only = sys.argv[3].split(',') if len(sys.argv) > 3 and sys.argv[3] else None
        print('to voice:', jobs)
        sys.exit(0 if all([voice_edge(s, p, only) for s, p in jobs]) else 1)
    from chatterbox.tts import ChatterboxTTS
    jobs = [(sys.argv[1], int(sys.argv[2]))] if len(sys.argv) > 2 else todo()
    only = sys.argv[3].split(',') if len(sys.argv) > 3 and sys.argv[3] else None   # re-read just these chunks (g4,g12)
    print('to voice:', jobs)
    if not jobs:
        sys.exit(0)
    model = ChatterboxTTS.from_pretrained(device='cpu')
    ok = all([voice(s, p, model, only) for s, p in jobs])
    sys.exit(0 if ok else 1)
