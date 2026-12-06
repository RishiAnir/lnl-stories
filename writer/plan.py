"""Shot plans for story-engine series (series/<s>/story.json): the schema the writer fills in, the rulebook it follows,
and the checker that rejects a plan that would look wrong on screen. The engine (engine/film.js) draws exactly what the
plan says, so every visual rule lives here."""
import json, os, re

SIZES = {'close', 'medium', 'wide', 'far'}
POSES = {'stand', 'sit', 'walk', 'phone', 'radio', 'hold', 'point', 'handsup', 'reach', 'cover', 'knock'}
EXPRS = {'neutral', 'calm', 'worried', 'scared', 'shocked', 'sad', 'crying', 'angry', 'smile', 'stern', 'suspicious', 'creep'}
PROPS = {'phone', 'radio', 'book', 'card', 'lantern', 'flashlight', 'logbook', 'ticket', 'sheet', 'knit', 'punch'}
GRADES = {'night', 'warm', 'dusk', 'emergency', 'lantern', 'dawn', 'none'}
FX = {'rain', 'sleet', 'snow', 'flicker', 'lightning', 'blink', 'glowAt', 'dark', 'blackout'}
SFX = {'sting', 'thud', 'whoosh', 'clank', 'knock', 'creak', 'beep', 'static', 'scrape', 'step', 'breath', 'rustle', 'chime',
       'ring', 'buzz', 'boom', 'brakes', 'dark', 'light'}
CARDS = {'phone', 'text', 'radio', 'page', 'checkout', 'legend'}
# words in a line that mean a prop must be on screen (held, in an insert, or a card)
PROP_WORDS = {'phone': 'phone', 'radio': 'radio', 'logbook': 'logbook', 'lantern': 'lantern', 'flashlight': 'flashlight', 'book': 'book', 'card': 'card'}
FEAR = re.compile(r'\b(scream|shaking|shake|terrified|heart (?:is )?pounding|freeze|frozen|run|panic|whisper|grab)\w*', re.I)

PLAN_SCHEMA = '''"new_backgrounds": {"<key>": "<what the painted place looks like: setting, light, mood; no people, no text>"},
  "plan": {
    "shots": [{"line": "l00", "at": "<optional: a word of that line the cut lands on>", "bg": "<background key>" OR "insert": "<background key for a close-up of a thing>",
               "cam": {"z0": 1.05, "z1": 1.15, "fx": 540, "fy": 960},
               "grade": "night|warm|dusk|emergency|lantern|dawn",
               "cast": [{"who": "<cast id>", "size": "close|medium|wide|far", "x": 540, "pose": "stand|sit|walk|phone|radio|hold|point|handsup|reach|cover|knock",
                         "expr": "neutral|worried|scared|shocked|sad|crying|angry|smile|stern|suspicious|creep", "look": [0, 0], "talk": "quote", "hold": "<prop>", "back": false, "walk": [x0, x1]}],
               "card": {"kind": "phone|text|radio|page|checkout|legend", "...": "..."},
               "fx": ["rain|sleet|snow|flicker|lightning|dark", {"type": "blink", "x": 790, "y": 860, "at": "<word>", "off": "<word>"}],
               "sfx": [{"type": "sting|thud|whoosh|clank|knock|creak|beep|static|scrape|step|breath|rustle|chime|ring|buzz|boom", "at": "<word>"}],
               "tense": true, "shake": {"at": "<word>"}, "chip": {"time": "8:58", "ampm": "PM", "line": "PART 1 · TITLE"}}],
    "end": {"title": "<same as end_card.title>", "hook": "<same as end_card.hook>"},
    "reveal": "<id of the line with the cliffhanger>"
  }'''

RULEBOOK = '''SHOT PLAN RULES (the animation is drawn straight from your plan; the checker rejects plans that break a HARD rule):
- The look: painted backgrounds (one key per place, reused all part long) with simple round-faced characters standing in them. Use the story's existing background keys; add a new key in new_backgrounds only for a new place or a close-up of an important thing.
- HARD: every line, including the recap l00, has at least one shot. Shots are in line order. A line over about 12 words gets two shots (cut on a word with "at").
- HARD: the first shot (l00) shows the place, with "chip" (the time and "PART N · <part title>"). Use a chip again on any line that jumps in time.
- HARD: "who" is a cast id from the story; "bg"/"insert" is a background key; poses, expressions, props, cards, fx and sfx only from the lists.
- HARD: the expression matches the line. Fear, shaking, a scream, a knock, a voice from the dark: "scared" or "shocked". A lie or a secret: "suspicious" or "worried". Never "neutral" or "smile" on a frightening line.
- HARD: whoever speaks a quote in the line and is in the shot has "talk": "quote" (their mouth moves only while the quote is read).
- HARD: anything the line names that the viewer must see (a phone, a radio, a book, a card, a logbook, a lantern) is on screen in that line's shots: held ("hold"), shown in an "insert" close-up, or as a "card" (phone screen, text message, radio caller, handwritten page, library card).
- HARD: someone walking has "pose": "walk" and "walk": [startX, endX]; nobody slides.
- HARD: no two shots in a row with the same background, the same cast and the same sizes. Alternate wide (place), medium (two people talking), close (one face reacting), insert (a thing).
- Sizes: "close" = one face filling the frame (reactions, whispers); "medium" = waist up, two people at x 300 and 770; "wide" = full body in the place; "far" = a small figure in the distance.
- Cameras always move a little (z0 to z1, about 0.1 apart). Push in (z1 > z0) on tension; pull out on reveals of a place.
- Sounds: put an sfx on every physical sound the narration names (a knock, a clank, a creak, a beep, static), "at" the word that names it. "sting" on reveals. "tense": true on shots where something is wrong.
- The grade is the light: keep it the same within a scene; change it only when the light changes in the story (power cut = "emergency").
- The cliffhanger line is "reveal"; its shot pushes in slowly.'''


def plan_rules_for(story):
    cast = ', '.join(f'{k} ({json.dumps(v)})' for k, v in story.get('cast', {}).items())
    bgs = '\n'.join(f'  {k}: {v[:140]}' for k, v in story.get('backgrounds', {}).items())
    return f'{RULEBOOK}\n\nCAST IDS: {cast}\nBACKGROUND KEYS:\n{bgs}'


def _norm(s): return re.sub(r"[^a-z0-9']", '', s.lower())


NEXT_SIZE = {'medium': 'close', 'close': 'medium', 'wide': 'medium', 'far': 'wide'}


def vary(shots):
    """Fix back-to-back shots that would look identical: tighten or loosen the framing, or push the camera. Returns how many it changed."""
    sig = lambda s: (s.get('bg'), s.get('insert'), tuple((m.get('who'), m.get('size')) for m in s.get('cast') or []), json.dumps(s.get('card'), sort_keys=True), json.dumps(s.get('cam'), sort_keys=True))
    n = 0
    for a, c in zip(shots, shots[1:]):
        if sig(a) == sig(c) and a.get('line') != c.get('line'):
            cast = c.get('cast') or []
            if cast:
                cast[0]['size'] = NEXT_SIZE.get(cast[0].get('size', 'medium'), 'medium')
            else:
                c['cam'] = {'z0': 1.0, 'z1': 1.18} if (a.get('cam') or {}).get('z1', 1) <= 1.1 else {'z0': 1.15, 'z1': 1.0}
            n += 1
    return n


def show_props(b):
    """A line that names a phone, radio, logbook or card should show it: put it in the hand of whoever is in that line's first shot."""
    shots = (b.get('plan') or {}).get('shots') or []
    n = 0
    for L in b.get('lines') or []:
        low = L.get('spoken', '').lower()
        for wd in ('phone', 'radio', 'logbook', 'card'):
            if not re.search(rf'\b{wd}s?\b', low): continue
            ss = [x for x in shots if x.get('line') == L.get('id')]
            if any(x.get('insert') or x.get('card') or any(m.get('hold') == wd or m.get('pose') == wd for m in x.get('cast') or []) for x in ss): continue
            for x in ss:
                cast = [m for m in x.get('cast') or [] if not m.get('hold')]
                if cast:
                    me = next((m for m in cast if m.get('who') == 'you'), cast[0]); me['hold'] = wd; n += 1; break
    return n


def check_plan(b, story, part, total_parts):
    probs = []
    plan = b.get('plan') or {}
    shots = plan.get('shots') or []
    lines = [{'id': 'l00', 'spoken': b.get('recap', '')}] + (b.get('lines') or [])
    byid = {L['id']: L for L in lines}
    order = [L['id'] for L in lines]
    bgs = set(story.get('backgrounds', {})) | set(story.get('inserts', {})) | set((b.get('new_backgrounds') or {}).keys())
    cast = set(story.get('cast', {}))
    if any(L.get('id') == 'l00' for L in b.get('lines') or []):
        return ['lines must be numbered from l01: l00 is the recap, which goes in "recap", not in "lines".']
    if not shots: return ['plan.shots is empty: every line needs shots.']
    have = {s.get('line') for s in shots}
    for L in lines:
        if L['id'] not in have: probs.append(f'line {L["id"]} has no shot.')
    idx = [order.index(s['line']) if s.get('line') in order else -1 for s in shots]
    if any(i < 0 for i in idx): probs.append('a shot points at a line id that does not exist: ' + ', '.join(str(s.get('line')) for s, i in zip(shots, idx) if i < 0))
    if any(a > c for a, c in zip(idx, idx[1:])): probs.append('shots are out of line order.')
    if not shots[0].get('chip'): probs.append('the first shot needs a "chip" (time and "PART N · title").')
    for n, s in enumerate(shots, 1):
        tag = f'shot {n} ({s.get("line")})'
        L = byid.get(s.get('line'))
        if not L: continue
        sp = L['spoken']; words = [_norm(w) for w in sp.split()]
        key = s.get('insert') or s.get('bg')
        if not key: probs.append(f'{tag}: needs "bg" or "insert".')
        elif key not in bgs: probs.append(f'{tag}: background "{key}" is not a story key; add it to new_backgrounds or use one of {sorted(bgs)}.')
        if s.get('at') and not any(w.startswith(_norm(s['at'])) for w in words): probs.append(f'{tag}: "at" word "{s["at"]}" is not in the line.')
        if s.get('grade') and s['grade'] not in GRADES: probs.append(f'{tag}: unknown grade "{s["grade"]}".')
        for f in s.get('fx') or []:
            t = f if isinstance(f, str) else f.get('type')
            if t not in FX: probs.append(f'{tag}: unknown fx "{t}".')
        for f in s.get('sfx') or []:
            t = f if isinstance(f, str) else f.get('type')
            if t not in SFX: probs.append(f'{tag}: unknown sfx "{t}".')
            if isinstance(f, dict) and f.get('at') and not any(w.startswith(_norm(f['at'])) for w in words): probs.append(f'{tag}: sfx "at" word "{f["at"]}" is not in the line.')
        if s.get('card') and s['card'].get('kind') not in CARDS: probs.append(f'{tag}: unknown card kind "{s["card"].get("kind")}".')
        for m in s.get('cast') or []:
            who = m.get('who')
            if who not in cast: probs.append(f'{tag}: cast "{who}" is not in the story (cast ids: {sorted(cast)}).'); continue
            if m.get('size', 'medium') not in SIZES: probs.append(f'{tag}: size "{m.get("size")}" unknown.')
            if m.get('pose', 'stand') not in POSES: probs.append(f'{tag}: pose "{m.get("pose")}" unknown.')
            if m.get('expr', 'neutral') not in EXPRS: probs.append(f'{tag}: expression "{m.get("expr")}" unknown.')
            if m.get('hold') and m['hold'] not in PROPS: probs.append(f'{tag}: prop "{m["hold"]}" unknown.')
            if m.get('pose') == 'walk' and not isinstance(m.get('walk'), list): probs.append(f'{tag}: {who} walks but has no "walk": [startX, endX].')
            if FEAR.search(sp) and m.get('expr', 'neutral') in ('neutral', 'smile', 'calm') and who == 'you' and not m.get('back'):
                probs.append(f'{tag}: the line is frightening ("{sp[:60]}") but {who} looks {m.get("expr", "neutral")}.')
            name = (story['cast'].get(who) or {}).get('name', who)
            spoken_by = re.search(rf'\b({re.escape(name)}|she|he)\s+(says|asks|snaps|whispers|mutters|shouts|calls)\b', sp, re.I) if who != 'you' else re.search(r'\byou\s+(say|ask|snap|whisper|mutter|shout|radio|call)\b', sp, re.I)
            if '"' in sp and spoken_by and m.get('talk') not in ('quote', True) and m.get('size') in ('close', 'medium'):
                probs.append(f'{tag}: {who} speaks in this line but has no "talk": "quote".')
    # props named in a line must be on screen in that line's shots
    for L in lines[1:]:   # (the recap over the opening place shot is exempt)
        ss = [s for s in shots if s.get('line') == L['id']]
        low = L['spoken'].lower()
        for wd, prop in PROP_WORDS.items():
            if re.search(rf'\b{wd}s?\b', low):
                allbg = {**story.get('backgrounds', {}), **story.get('inserts', {}), **(b.get('new_backgrounds') or {})}
                shown = any((s.get('insert') and (wd in s['insert'] or wd in allbg.get(s['insert'], '').lower())) or any(m.get('hold') == prop or m.get('pose') == prop for m in s.get('cast') or []) or
                            (s.get('card') and (s['card'].get('kind') == prop or (prop in ('logbook', 'book') and s['card'].get('kind') in ('page', 'checkout')) or (prop == 'card' and s['card'].get('kind') == 'checkout')))
                            for s in ss)
                if not shown and prop in ('phone', 'radio', 'logbook', 'card'):
                    probs.append(f'line {L["id"]} names the {wd}; show it (held, an insert, or a {"phone/text" if prop == "phone" else "radio" if prop == "radio" else "page/checkout"} card).')
    for a, c in zip(shots, shots[1:]):
        sig = lambda s: (s.get('bg'), s.get('insert'), tuple((m.get('who'), m.get('size')) for m in s.get('cast') or []), json.dumps(s.get('card'), sort_keys=True), json.dumps(s.get('cam'), sort_keys=True))
        if sig(a) == sig(c) and a.get('line') != c.get('line'): probs.append(f'shots for {a.get("line")} and {c.get("line")} look the same; change the size, angle, cast or background.')
    end = plan.get('end') or {}
    if (end.get('title') or '').upper() != ((b.get('end_card') or {}).get('title') or '').upper():
        probs.append('plan.end.title must match end_card.title.')
    if not plan.get('reveal'): probs.append('plan.reveal must name the cliffhanger line.')
    return probs[:40]
