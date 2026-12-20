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
CARDS = {'phone', 'text', 'radio', 'page', 'checkout', 'legend', 'map', 'file'}
# legends: everything is drawn in code (engine/assets/sets.js, monster.js); keep these in step with SETS there
PLACES = ['river_bank', 'lake_dock', 'forest_path', 'country_road', 'village_street', 'farmhouse', 'cabin', 'suburban_house', 'field', 'shrine', 'beach', 'cave_mouth',
          'bedroom', 'living_room', 'kitchen', 'hallway', 'cabin_interior', 'tatami_room', 'car_interior']
CLOSEUPS = {'grab', 'window_eyes', 'footprints', 'door_handle'}
BODIES = {'gaunt', 'hulk', 'woman', 'crawler'}
HEADS = {'beak', 'skull', 'grin', 'longhair', 'hat', 'mask'}
EXTRAS = {'shell', 'dish', 'hair', 'antlers', 'horns', 'tail', 'dress', 'fur', 'slit', 'spider'}
_GEO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine', 'assets', 'geo')
def _geo(name):
    try: return set(json.load(open(os.path.join(_GEO, name))))
    except Exception: return set()
COUNTRIES, REGIONS = _geo('countries.json'), _geo('regions.json')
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


LEGEND_PLAN_SCHEMA = '''"plan": {
    "label": "A LEGEND FROM <COUNTRY OR PEOPLE>",
    "shots": [{"line": "l00", "at": "<optional: a word of that line the cut lands on>", "bg": "<background key>" OR "insert": "<insert key>",
               "cam": {"z0": 1.05, "z1": 1.15, "fx": 540, "fy": 960},
               "cast": [{"who": "<person id>", "size": "close|medium|wide|far", "x": 540, "pose": "stand|sit|walk|phone|hold|point|reach|cover|knock",
                         "expr": "neutral|worried|scared|shocked|sad|crying|angry|smile|stern|suspicious", "at": "<word: when the fear hits>", "mark": "!|?",
                         "look": [0, 0], "talk": "quote", "hold": "<prop>", "back": false, "walk": [x0, x1]},
                        {"who": "<the legend's id>", "size": "far|wide|medium|close", "x": 760, "rise": true, "reach": "in", "walk": [x0, x1], "flip": false}],
               "card": {"kind": "map", "country": "<ISO3 code, e.g. JPN, USA, GBR>", "region": "<optional, e.g. USA-MN>", "lat": 39.3, "lon": 141.5, "label": "<town>", "title": "<country or state>"}
                    OR {"kind": "legend", "name": "<legend>", "origin": "<people or country>", "level": 0.85, "facts": ["<3 to 6 words>", "<3 to 6 words>"], "monster": "<legend id>", "bg": "<background key>"}
                    OR {"kind": "phone|text|page", "...": "..."},
               "flashback": {"date": "<PLACE, YEAR, e.g. TONO, 1889>"}, "pov": "monster|water",
               "fx": ["rain|snow|flicker|lightning|dark"], "sfx": [{"type": "sting|thud|whoosh|knock|creak|scrape|step|breath|rustle", "at": "<word>"}],
               "tense": true, "shake": {"at": "<word>"}, "chip": {"time": "3:00", "ampm": "AM", "line": "<LEGEND> · <PLACE>"}}],
    "end": {"title": "THE END", "hook": "Which legend should we tell next?", "sub": "Comment below"},
    "reveal": "<id of the twist line>"
  }'''

LEGEND_RULEBOOK = '''SHOT PLAN RULES (the animation is drawn straight from your plan; the checker rejects plans that break a HARD rule):
- The look: soft night scenes drawn in code, simple round-faced people, and the legend as a real monster. Use only the story's background and insert keys.
- HARD: every line, including the cold open l00, has at least one shot. Shots are in line order. A line over about 12 words gets two shots (cut on a word with "at").
- HARD: the first shot (l00) shows the place with a "chip" ("<LEGEND> · <PLACE>"); later time jumps get a chip with the new time.
- HARD: line l01 (the legend's name) carries the "legend" card. The line that names the real place carries a "map" card (ISO3 country, the town's lat and lon).
- HARD: the old story or the lore (what happened long ago, a past victim) is told in "flashback" shots: two to five shots in a row, each with the same "flashback": {"date": "<PLACE, YEAR>"}.
  The elder's "Long ago..." lore is always a flashback. Inside a flashback mix a wide shot, a "pov": "monster" shot (seen through its eyes as it watches; "water" if it hides in water) and an insert of the attack.
- The legend's monster: "far" or "wide" while it is only a sign (at the treeline, in the water: "rise": true; in a doorway), "medium" when it comes for you,
  "close" only on the big reveal or the twist, with "reach": "in". Never on screen on every line: it is scarier when it appears in three to six shots.
- Fear: when something frightening happens, "you" gets "expr": "scared" (or "shocked") with "at" the word it hits and "mark": "!" on the first sign; "?" when you hear something odd.
- HARD: whoever speaks a quote in the line and is in the shot has "talk": "quote".
- HARD: someone walking has "pose": "walk" and "walk": [startX, endX]; nobody slides.
- HARD: no two shots in a row with the same background, the same cast and the same sizes. Alternate wide (place), medium (two people talking), close (one face reacting), insert (a thing).
- Sizes: "close" = one face; "medium" = waist up, two people at x 300 and 770; "wide" = full body in the place; "far" = small in the distance.
- Cameras always move a little (z0 to z1, about 0.1 apart). Push in on tension; pull out on reveals of a place.
- Sounds: an sfx on every physical sound the narration names, "at" the word that names it. "sting" on reveals. "tense": true when something is wrong.
- The twist line is "reveal"; its shot shows the monster.'''


def plan_rules_for(story):
    if story.get('format') == 'legend' or any(v.get('monster') for v in story.get('cast', {}).values()):
        cast = ', '.join(f'{k} ({"THE LEGEND, a monster" if v.get("monster") else json.dumps(v)})' for k, v in story.get('cast', {}).items())
        bgs = '\n'.join(f'  {k}: {json.dumps(v)}' for k, v in story.get('backgrounds', {}).items())
        ins = '\n'.join(f'  {k}: {json.dumps(v)}' for k, v in story.get('inserts', {}).items())
        return f'{LEGEND_RULEBOOK}\n\nCAST IDS: {cast}\nBACKGROUND KEYS:\n{bgs}\nINSERT KEYS (close-ups):\n{ins}'
    return _plan_rules_for(story)


def _plan_rules_for(story):
    cast = ', '.join(f'{k} ({json.dumps(v)})' for k, v in story.get('cast', {}).items())
    bgs = '\n'.join(f'  {k}: {v[:140]}' for k, v in story.get('backgrounds', {}).items())
    return f'{RULEBOOK}\n\nCAST IDS: {cast}\nBACKGROUND KEYS:\n{bgs}'


def _norm(s): return re.sub(r"[^a-z0-9']", '', s.lower())


NEXT_SIZE = {'medium': 'close', 'close': 'medium', 'wide': 'medium', 'far': 'wide'}


def vary(shots):
    """Fix back-to-back shots that would look identical: tighten or loosen the framing, or push the camera. Returns how many it changed."""
    sig = lambda s: (s.get('bg'), s.get('insert'), tuple((m.get('who'), m.get('size')) for m in s.get('cast') or []), json.dumps(s.get('card'), sort_keys=True), json.dumps(s.get('cam'), sort_keys=True), s.get('pov'))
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
    legend = story.get('format') == 'legend' or any(v.get('monster') for v in story.get('cast', {}).values())
    if legend:
        mon = {k for k, v in story['cast'].items() if v.get('monster')}
        cards = [s_.get('card') or {} for s_ in shots]
        if not any(c.get('kind') in ('legend', 'file') for c in cards): probs.append('line l01 (the legend\'s name) needs the "legend" card.')
        maps = [c for c in cards if c.get('kind') == 'map']
        if not maps: probs.append('the line that names the real place needs a "map" card.')
        for c in maps:
            if COUNTRIES and c.get('country') not in COUNTRIES: probs.append(f'map card: "{c.get("country")}" is not an ISO3 country code (JPN, USA, GBR, MEX, ...).')
            if c.get('region') and REGIONS and c['region'] not in REGIONS: c.pop('region')
            if not all(isinstance(c.get(k), (int, float)) for k in ('lat', 'lon')): probs.append('map card needs numeric "lat" and "lon" of the town.')
        fb = [s_ for s_ in shots if s_.get('flashback')]
        if len(fb) < 2: probs.append('tell the old story or a past victim in two to five "flashback" shots in a row.')
        for s_ in shots:
            if s_.get('pov') and s_['pov'] not in ('monster', 'water'): s_['pov'] = 'monster'
            for m in s_.get('cast') or []:
                if m.get('mark') and m['mark'] not in ('!', '?'): m.pop('mark')
        seen = sum(1 for s_ in shots if any(m.get('who') in mon for m in s_.get('cast') or []))
        if seen > max(8, len(shots) // 3): probs.append(f'the legend is on screen in {seen} shots; keep it to its key moments (three to eight shots).')
        if not seen: probs.append('the legend never appears; show it at least on the reveal.')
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
        if legend and s.get('insert') and s['insert'] in story.get('inserts', {}) and s.get('cast'): s.pop('cast')
        if s.get('card') and s['card'].get('kind') not in CARDS: probs.append(f'{tag}: unknown card kind "{s["card"].get("kind")}".')
        for m in s.get('cast') or []:
            who = m.get('who')
            if who not in cast: probs.append(f'{tag}: cast "{who}" is not in the story (cast ids: {sorted(cast)}).'); continue
            if (story['cast'].get(who) or {}).get('monster'):
                if m.get('size', 'wide') not in SIZES: m['size'] = 'wide'
                continue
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
                shown = any((s.get('insert') and (wd in s['insert'] or wd in json.dumps(allbg.get(s['insert'], '')).lower())) or any(m.get('hold') == prop or m.get('pose') == prop for m in s.get('cast') or []) or
                            (s.get('card') and (s['card'].get('kind') == prop or (prop in ('logbook', 'book') and s['card'].get('kind') in ('page', 'checkout')) or (prop == 'card' and s['card'].get('kind') == 'checkout')))
                            for s in ss)
                if not shown and prop in ('phone', 'radio', 'logbook', 'card'):
                    probs.append(f'line {L["id"]} names the {wd}; show it (held, an insert, or a {"phone/text" if prop == "phone" else "radio" if prop == "radio" else "page/checkout"} card).')
    for a, c in zip(shots, shots[1:]):
        sig = lambda s: (s.get('bg'), s.get('insert'), tuple((m.get('who'), m.get('size')) for m in s.get('cast') or []), json.dumps(s.get('card'), sort_keys=True), json.dumps(s.get('cam'), sort_keys=True), s.get('pov'))
        if sig(a) == sig(c) and a.get('line') != c.get('line'): probs.append(f'shots for {a.get("line")} and {c.get("line")} look the same; change the size, angle, cast or background.')
    end = plan.get('end') or {}
    if (end.get('title') or '').upper() != ((b.get('end_card') or {}).get('title') or '').upper():
        probs.append('plan.end.title must match end_card.title.')
    if not plan.get('reveal'): probs.append('plan.reveal must name the cliffhanger line.')
    return probs[:40]
