"""Story writer for lnl-stories. Run daily by .github/workflows/write.yml (needs NVIDIA_API_KEY).

What it does, in order, at most one thing per run:
  1. Writes the next missing part brief of a series, keeping briefs at most AHEAD parts
     ahead of the renders: series/<s>/briefs/partN.json (data) + partN.md (for the animator).
  2. When every series is fully briefed and few parts are left to post, starts a new series:
     series/<new>/BIBLE.md + series.json, and appends it to posting/config.json series_order.
Every brief is checked against the series rules; on failure the model gets the problems and
tries again (up to 3 attempts). Nothing is written if all attempts fail.

Usage: python writer/write.py [--series S --part N] [--new-series] [--dry-run]
"""
import argparse, json, os, re, sys, time, urllib.request, urllib.error
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan as PLAN

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS = ['moonshotai/kimi-k3.1-pro', 'z-ai/glm-5.3-flash', 'nvidia/nemotron-3.5-super-vl-120b-a12b']   # Dec 20 2026: nemotron ultra answers 400 and mistral large is gone (410) on NVIDIA's free API
AHEAD = 2           # briefs written beyond the last rendered part
WORDS = (300, 480)  # spoken words per part of a serial (about 2 to 3 minutes with the quiet beats)
LEGEND_WORDS = (400, 560)  # one legend video: about 3 to 4 minutes at the reference narrator's pace (~140 words a minute with a beat after each sentence)


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding='utf-8').read()


def chat(messages, max_tokens=16000, models=None):
    """OpenAI-style chat on NVIDIA's API, streamed so long generations don't hit the idle timeout."""
    key = os.environ['NVIDIA_API_KEY']
    last = None
    for model in models or MODELS:
        for attempt in range(2):
            try:
                req = urllib.request.Request('https://integrate.api.nvidia.com/v1/chat/completions', method='POST',
                                             data=json.dumps({'model': model, 'messages': messages, 'max_tokens': max_tokens,
                                                              'temperature': 0.8, 'top_p': 0.95, 'stream': True,
                                                              # nemotron spent its whole budget thinking and returned nothing
                                                              **({'chat_template_kwargs': {'enable_thinking': False}} if 'nemotron' in model else {})}).encode(),
                                             headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {key}',
                                                      'Accept': 'text/event-stream'})
                parts, thinking = [], [0]
                t_end = time.time() + 600   # one reply may take at most 10 minutes, then try the next model
                with urllib.request.urlopen(req, timeout=180) as r:
                    for raw in r:
                        if time.time() > t_end:
                            raise TimeoutError('reply took over 10 minutes')
                        line = raw.decode('utf-8', 'replace').strip()
                        if not line.startswith('data:'):
                            continue
                        data = line[5:].strip()
                        if data == '[DONE]':
                            break
                        ch = json.loads(data).get('choices') or [{}]
                        delta = ch[0].get('delta', {})
                        parts.append(delta.get('content') or '')
                        if delta.get('reasoning_content') or delta.get('reasoning'):
                            thinking[0] += 1
                out = ''.join(parts)
                if not out.strip():
                    raise ValueError(f'empty reply ({thinking[0]} reasoning chunks; it may have used every token thinking)')
                print(f'  model: {model} ({len(out)} chars)')
                return out
            except Exception as e:
                last = e
                print(f'  {model} attempt {attempt + 1} failed: {type(e).__name__}: {e}')
                time.sleep(10)
    sys.exit(f'every model failed: {last}')


def extract_json(text):
    m = re.search(r'```(?:json)?\s*(\{.*\})\s*```', text, re.S)
    s = m.group(1) if m else text[text.find('{'):text.rfind('}') + 1]
    try:
        return json.loads(s)
    except json.JSONDecodeError as e:
        try:   # long replies often break one quote or comma (Nuckelavee failed 7 times on this); mend it rather than lose the script
            from json_repair import repair_json
            j = repair_json(s, return_objects=True)
            if isinstance(j, dict) and j: print(f'  mended broken JSON ({e.msg})'); return j
        except ImportError: pass
        raise


# ---------- part briefs ----------

BRIEF_SCHEMA = '''Return ONLY a JSON object, in a ```json block, with exactly these keys:
{
  "part": <number>,
  "title": "<2-4 word part title>",
  "days": "<when it happens, e.g. Days 1 to 3>",
  "recap": "<1 or 2 sentences, 10 to 24 words, read before line one: Part 1 sets up the premise, later parts sum up the story so far>",
  "summary": "<3-5 sentences: what happens, the problem, the fix, the cliffhanger>",
  "new_assets": [{"type": "character|set|card|lighting", "name": "<code name>", "description": "<what it looks like>"}],
  "numbers_on_screen": ["<each data number shown on screen, at most 2>"],
  "lines": [{"id": "l01", "scene": true, "spoken": "<what the voice reads>", "caption": "<1 to 8 words shown on screen, one or two **keyword** in double asterisks>", "hold": <optional seconds of silence after this line, 0.5 to 1.5, only on the two or three biggest beats>}],
  "shots": [{"n": 1, "line": "l01", "set": "<set name>", "lighting": "FULL|GEN|DARK|other", "frame": "<what is in frame>", "action": "<the one movement in the shot>", "card": "<UI card shown, or empty>", "sound": "<effect, or empty>"}],
  "end_card": {"title": "PART <next>", "hook": "<short question or line under it>"},
  "continuity_out": "<state of the story at the end: day and time, who knows what, supplies, injuries, anything later parts must keep>"
}'''

RULES = f'''How these stories hold viewers (study this; the checker enforces the HARD rules):
- THE FIRST LINE PULLS YOU IN. Part 1 may open quiet and ordinary with one eerie line of foreshadowing ("If only you knew how wrong you'd be."), then turn. Part 2 onward opens in the middle of the danger the last part ended on. Under 20 words.
- KEEP IT MOVING. Rishi wants tight pacing: lines follow each other without dead air. Use "hold" (0.5 to 1.5 seconds of silence after a line) only for the two or three biggest beats of the part (a reveal, the cliffhanger). No stop-start fragments read as narration ("On, off. On, off.", "One step. Then another.", "Calm. Close."); fold them into a full sentence.
- MAKE INTRODUCTIONS COUNT. When a new character appears, spend two or three lines on them: what you notice first, what they do, how they react to you. Never name a character before they introduce themselves or someone names them in the story; until then they are "the old woman", "the man in the red tracksuit". Don't bounce from one thing to the next.
- ESCALATE. A new reveal, threat or turn at least every three lines. Midway through, a twist that changes what the viewer thought was going on.
- PEOPLE TALK. Characters speak and text in short quoted lines ("Don't move." / "Who unlocked this?"). At least four lines contain quoted speech or a text message. Let dialogue carry the story instead of the narrator summarizing it. When two people speak in one line, name each speaker ("Marcus says", "Dana snaps"), because the listener can't see who is talking.
- KEEP THE MYSTERY FAIR. Spread suspicion across at least two people and don't hand the viewer the answer before the outline reveals it.
- CLEAN GRAMMAR. Present tense for what is happening, past tense for what already happened.
- SHORT AND SENSORY. Short sentences. Concrete physical details you can see, hear or feel (the hum stops, cold air on your neck, a key turning). No dramatic one-word lines that say nothing.
- A CLOCK IS RUNNING. Show time passing in the world (a phone lock screen, a wall clock, a day counter on a calendar) so there's urgency.
- OPEN WITH A HOOK, NOT A RECAP. "recap" is one short sentence (10 to 20 words) in second person that sums up the situation a new viewer drops into, not a list of what happened: "You're aboard a mysterious train you can't leave, and someone is calling you." Part 1: the premise. Don't repeat line one.
- PICK UP EXACTLY WHERE THE LAST PART ENDED. Line one continues the previous part's final moment as it happened (if the call was answered, it is still going), never a different version of it.
- REACT LIKE A REAL PERSON. After anything frightening or strange, "you" reacts the way a real person would: asks what that was, demands an answer, argues, shakes. Never move straight on to the next event as if nothing happened.
- END ON A TWIST AND A QUESTION. The last two lines reveal something new and leave a question the viewer needs answered. The end card names the next part, and its hook is the question this part's last lines leave (after a call from "Mom": "Is it really Mom?"), never a mystery this part didn't raise.
- NO FILLER ADVERBS. Cut "slowly", "carefully", "suddenly", "quietly" and the like; show it with the action.
- Second person: the viewer is "you". Survival detail appears only inside something a character is doing.
- HARD: the Spoken text has no digits and no abbreviations. Write every number and time as it is said ("two in the morning", "twenty-two", "a foot and a half", "three days"). Never "AM", "PM", "ft", "lb", "%".
- HARD: total Spoken words between {WORDS[0]} and {WORDS[1]}. 24 to 55 lines. Each Spoken line is one to three short sentences.
- HARD: the first line is under 20 words.
- HARD: at least four lines contain quoted dialogue or a text message (use straight double quotes in Spoken).
- HARD: every Caption is 1 to 6 words copied from its own Spoken line (the exact words, not a summary like "Dana distrusts stranger"), with one or two **keywords** in double asterisks. Digits are allowed in captions.
- HARD: at most two data numbers on screen in the whole part (list them in numbers_on_screen). Show amounts as pictures, not stat cards. Times appear on a clock or phone inside a shot.
- HARD: 24 to 60 shots, each tied to a line id, using an existing set or one listed in new_assets. A shot lasts 2 to 7 seconds. No two shots in a row with the same set and the same framing.
- "scene": true on a line that starts a new location or time jump.'''


LEGEND_EXAMPLE = rd('writer', 'examples', 'el_silbon.txt')
LEGEND_RULES = f'''Each video is ONE complete story (about three minutes) built on a REAL legend from folklore, told in the FIRST PERSON by someone it happened to.
Rishi's model is the El Silbón video below: it sounds like a person telling you what happened to them, it flows, and it is simple. Match its tone,
structure and sentence rhythm. Never copy its words, rules or objects.
---- MODEL (El Silbón) ----
{LEGEND_EXAMPLE}
---- END MODEL ----
What makes it work, and what every story must do:
- COLD OPEN ("recap", read first): the legend's one rule, stated so it sounds safe, then turned upside down. 12 to 26 words.
- Line one names the legend and where it comes from ("In Venezuela, they call him El Silbón. The Whistler."). That line carries the "legend" card.
- Line two puts "I" somewhere real and ordinary, with one friend or relative ("I'm spending the rainy season on my friend Mateo's ranch.").
- An elder or local gives THREE simple things or rules early (a whip, chilies, a dog). Every one of them pays off at the climax, in a new way.
- The lore is a short story told by that person ("Long ago, Abuelo says..."): where the legend came from and what it does, five to eight sentences,
  true to the real folklore. It is shown as a flashback.
- ONE rule drives the story, and the twist comes from that rule (loud means far, so softer means closer).
- Then the night: a small sign (the frogs go quiet), the sound, the rule tested, the thing seen in one plain, specific image ("His knees were higher than his hat.").
- One concrete number moment if the legend allows it ("A man has two hundred and six bones. I counted past three hundred.").
- The climax uses the three things. Then a calm aftermath (the morning), then a last twist that means it is not over.
- The LAST line echoes the cold open ("He sounds so far away."). No call to action in the narration; the end card asks for comments.
- FLOW: full, natural sentences that connect ("Then", "But", "So", "And"), mostly 6 to 14 words, with an occasional two- or three-word beat for effect.
  NEVER strings of noun fragments ("No skin. Raw muscle. Yellow veins.") or lists of times and places ("Northern Scotland. Orkney. November fourteenth.").
- SIMPLE: one place, two or three named people, one night. Plain everyday words; no dialect spellings, no brand names, no tech (no phones, no apps) unless the legend needs it.
- Past tense for the story, present tense only at the very end ("It's dark now.").
- Dialogue is short and natural, said by the elder or the friend, with "he said" / "she said".
- HARD: the Spoken text has no digits and no abbreviations. Write numbers as said ("two hundred and six", "three in the morning").
- HARD: total Spoken words between {LEGEND_WORDS[0]} and {LEGEND_WORDS[1]}. 35 to 80 lines; one or two sentences per line.
- HARD: at least three lines contain quoted dialogue (straight double quotes).
- HARD: the narrator never asks a question (questions make the voice lift like a presenter). Use "..." for a pause before the scary part
  ("If nobody hears... someone never wakes up."). Characters may ask questions inside quotes.
- HARD: every Caption is 1 to 6 words copied from its own Spoken line, with one or two **keywords** in double asterisks. Digits are allowed in captions.
- HARD: at most two data numbers on screen (numbers_on_screen).
- "scene": true on a line that starts a new location or time jump.
- The end card: "title": "THE END", "hook": "Which legend should we tell next?".
- PLAN: set "plan.label" to "A LEGEND FROM <COUNTRY OR PEOPLE>" and "plan.end" to
  {{"title": "THE END", "hook": "Which legend should we tell next?", "sub": "Comment below"}}.
  The legend is shown as a real monster: rarely at first (far, half hidden, rising from water), close only at the reveal and the twist.
  Tell the real history (where it was first recorded, a famous victim) as a short flashback with a date plate, including a shot through the monster's eyes.
  Use close-up inserts (a claw grabbing a wrist, eyes in a window, footprints, a door handle turning) at the scariest beats.'''


EDITOR = """You are the story editor. Rewrite the brief below to make it gripping, then return the full corrected JSON (same keys).
Check every line against this list and fix what fails:
1. Line one pulls the viewer in (for Part 2 onward: the most shocking fact, said plainly, under 20 words); characters are not named before they introduce themselves; new characters get a real introduction; big moments get a hold. Bad: "At a quarter to five you walk toward aisle twenty-two with Dana and Marcus." Good: "The man in aisle twenty-two is eating dog food straight out of the bag."
2. Dialogue sounds like real, scared, tired people. Short, specific, a little rude. Bad: "We can't trust a stowaway." Good: "He's been in here all night. Watching us."
3. Show the events, don't summarize them. Never skip a key event with "two days later". If time jumps, land on something happening ("Day three. The lights die mid-sentence.").
4. Every line adds something new: an action, a line of speech, a reveal, or a reaction. Cut or merge lines that repeat.
5. The ending is a twist plus a question, and it does not give the answer away. Don't show the obvious suspect doing the obvious thing in the last line.
6. Plain grammar. Narration is present tense ("Dana lifts the can"); things that happened earlier are past tense ("He was inside before she locked up"). Read every Spoken line aloud in your head: no broken word order, no stage directions inside Spoken.
8. When two people speak in one line, name who says each part: "He's been in here all night," Marcus says. "He's starving," Dana snaps. A listener only hears the voice, so an unnamed back-and-forth is confusing.
9. Keep the mystery fair: spread suspicion across at least two characters, and don't show a clue that answers the big question before the outline reveals it (for example, a suspect already holding the missing item).
7. Captions are 1 to 6 words copied from their own Spoken line, with one or two **keywords**.
10. After anything frightening, "you" reacts like a real person (asks what that was, argues, shakes) before the story moves on.
11. The end card hook is the question the last lines leave, nothing else. The recap is one short hook sentence about the situation (not a list of events) and doesn't repeat line one.
12. Cut filler adverbs (slowly, carefully, suddenly, quietly).
Keep all the HARD rules. Keep the shots matched to the lines (renumber shots and line ids if you add or cut lines)."""


LEGEND_EDITOR = """You are the story editor. Make this legend story read like the El Silbón model: a person calmly telling you what happened to them. Return the full corrected JSON (same keys).
1. The cold open states the legend's rule so it sounds safe, then turns it upside down. Line one names the legend (with the legend card). The last line echoes the cold open.
2. Rewrite any string of fragments into full, natural sentences that connect. Keep a short beat only where it lands a scare.
3. Keep it simple: one place, two or three people, one night, three things set up early that all pay off at the climax.
4. The twist comes from the legend's own rule. The ending is a calm morning, then one last sign that it is not over.
5. Everyday words only; no dialect spellings, nothing a voice could misread. No narrator commentary ("A chill runs down your spine").
Keep all the HARD rules, the legend card, and the shots matched to the lines (renumber if you add or cut lines)."""


# ---------- Script Doctor: a second model scores the script on separate questions, then weak scripts are rewritten ----------
# (idea from PurffleShorts, MIT: separate concrete questions give steadier scores than one overall rating)
DOCTOR = {
    'hook': (0.25, 'the cold open stops the scroll in two seconds: the legend\'s rule, then turned upside down'),
    'curiosity': (0.10, 'open loops that make the viewer need the next line'),
    'pacing': (0.15, 'flows like a person telling a story out loud: full connected sentences, no strings of fragments, no filler, every line moves the story'),
    'specificity': (0.10, 'concrete places, times, objects and sounds instead of vague statements'),
    'payoff': (0.15, 'the ending twist lands after a calm moment, and the last line echoes the cold open'),
    'lore': (0.15, 'the legend is told accurately: its name, origin, look and rules match the real folklore'),
    'rules': (0.10, 'the three things set up early all pay off at the climax, and the twist comes from the legend\'s own rule'),
}
DOCTOR_PASS = 75


def doctor(b, bible):
    """Score a legend script 0-100 with a different model from the writer; returns (score, notes)."""
    script = '\n'.join([f'[cold open] {b.get("recap", "")}'] + [L.get('spoken', '') for L in b.get('lines') or []])
    legend = bible.split('## Setting')[0][:3000]
    q = '\n'.join(f'- {k}: {d}' for k, (_, d) in DOCTOR.items())
    msg = (f'You are a strict editor of short horror narration for TikTok. Score this script 0 to 10 on each question, '
           f'then say in one short sentence per item what to fix (empty if it scores 9 or 10).\n\nQUESTIONS\n{q}\n\n'
           f'THE REAL LEGEND (for the lore question)\n{legend}\n\nSCRIPT\n{script}\n\n'
           'Return ONLY a ```json block: {"scores": {"hook": 0, ...}, "notes": {"hook": "...", ...}}')
    try:
        j = extract_json(chat([{'role': 'user', 'content': msg}], max_tokens=3000, models=list(reversed(MODELS))))
        sc = {k: max(0, min(10, int(j['scores'].get(k, 0)))) for k in DOCTOR}
        total = round(sum(DOCTOR[k][0] * v * 10 for k, v in sc.items()))
        return total, sc, {k: v for k, v in (j.get('notes') or {}).items() if v and sc.get(k, 10) < 9}
    except Exception as e:
        print(f'  script doctor failed ({e}); skipping the review'); return None, {}, {}


def prior_lines(series, part):
    out = []
    for n in range(1, part):
        bj = os.path.join(ROOT, 'series', series, 'briefs', f'part{n}.json')
        lj = os.path.join(ROOT, 'series', series, f'part{n}', 'lines.json')
        if os.path.exists(bj):
            b = json.load(open(bj))
            lines, cont = b['lines'], b.get('continuity_out', '')
        elif os.path.exists(lj):
            lines, cont = json.load(open(lj))['lines'], ''
        else:
            continue
        out.append(f'Part {n} narration:\n' + '\n'.join(L['spoken'] for L in lines) + (f'\nState at the end of part {n}: {cont}' if cont else ''))
    p1 = os.path.join(ROOT, 'series', series, 'briefs', 'part1.md')
    if os.path.exists(p1):
        out.insert(0, rd('series', series, 'briefs', 'part1.md'))
    return '\n\n'.join(out)


def bible_text(series):
    p = os.path.join(ROOT, 'series', series, 'BIBLE.md')
    return open(p, encoding='utf-8').read() if os.path.exists(p) else ''


def _n(x): return re.sub(r"[^a-z']", '', x.lower().replace('’', "'"))


def is_legend(series):
    p = os.path.join(ROOT, 'series', series, 'series.json')
    return os.path.exists(p) and json.load(open(p)).get('format') == 'legend'


def check_brief(b, series, part, total_parts):
    probs = []
    legend = is_legend(series)
    lines = b.get('lines') or []
    ids = {L.get('id') for L in lines}
    words = sum(len(L.get('spoken', '').split()) for L in lines)
    WL = LEGEND_WORDS if legend else WORDS
    if not WL[0] <= words <= WL[1]:
        probs.append(f'Spoken words total {words}; must be {WL[0]} to {WL[1]}.')
    lo, hi = (40, 90) if legend else (24, 55)
    if not lo <= len(lines) <= hi:
        probs.append(f'{len(lines)} lines; must be {lo} to {hi}.')
    if legend and lines:
        frag = [L['id'] for L in lines if len(re.findall(r'[.!]', L.get('spoken', ''))) >= 3 and max(len(x.split()) for x in re.split(r'[.!]', L['spoken'])) <= 4]
        if len(frag) > 2: probs.append(f'lines {", ".join(frag[:6])} are strings of fragments; write full, connected sentences like the model.')
        if 'comment' in lines[-1].get('spoken', '').lower(): probs.append('No call to action in the narration: the last line echoes the cold open; the end card asks for comments.')
        for L in [{'id': 'recap', 'spoken': b.get('recap', '')}] + lines:
            if '?' in re.sub(r'"[^"]*"', '', L.get('spoken', '')):
                probs.append(f'{L.get("id")}: the narrator asks a question ("{L["spoken"][:60]}"); say it as a statement, with "..." before the scary part.')
        if not any((x.get('card') or {}).get('kind') == 'legend' for x in (b.get('plan') or {}).get('shots') or []):
            probs.append('Line one (the line naming the legend) needs a shot with a "legend" card: {"kind": "legend", "name": ..., "origin": ..., "facts": ["ORIGIN: ...", "KNOWN FOR: ...", "SURVIVE BY: ..."]}.')
    rc = (b.get('recap') or '').split()
    if not 10 <= len(rc) <= 26:
        probs.append(f'recap is {len(rc)} words; must be one or two sentences, 10 to 24 words.')
    if lines and len(lines[0].get('spoken', '').split()) >= 20:
        probs.append('The first line (the hook) must be under 20 words.')
    talk = sum(1 for L in lines if re.search(r'"[^"]{2,}"', L.get('spoken', '')))
    names = set(re.findall(r'^- \*\*([A-Z][a-z]+)\*\*', bible_text(series), re.M)) - {'You'}
    for L in lines:
        sp = L.get('spoken', '')
        if len(re.findall(r'"[^"]{2,}"', sp)) >= 2:
            outside = re.sub(r'"[^"]*"', ' ', sp)
            if not (any(n in outside for n in names) or re.search(r'\b(says?|asks?|snaps?|whispers?|mutters?|shouts?|yells?|replies|reply|answers?|calls?|radios?)\b', outside)):
                probs.append(f'{L.get("id")}: two people speak but nobody is named ("{sp}"). Say who says each part.')
    if talk < (3 if legend else 4):
        probs.append(f'Only {talk} lines have quoted dialogue or texts; need at least {3 if legend else 4}. Let characters speak.')
    for L in lines:
        sp, cap = L.get('spoken', ''), L.get('caption', '')
        if re.search(r'\d', sp):
            probs.append(f'{L.get("id")}: Spoken has digits ("{sp}"). Write numbers as words.')
        if re.search(r'\b(AM|PM|A\.M\.|P\.M\.|ft|lb|lbs|sq|mph|ID)\b|%', sp):
            probs.append(f'{L.get("id")}: Spoken has an abbreviation ("{sp}"). Write it as it is said.')
        if '**' not in cap or cap.count('**') % 2:
            probs.append(f'{L.get("id")}: Caption needs one or two **keywords** ("{cap}").')
        cw = [w for w in re.findall(r"[a-z']+", cap.lower())]
        sw = set(re.findall(r"[a-z']+", sp.lower()))
        if len(cw) > 6:
            probs.append(f'{L.get("id")}: Caption is over 6 words ("{cap}").')
        if cw and sum(w in sw for w in cw) / len(cw) < 0.75:
            probs.append(f'{L.get("id")}: Caption "{cap}" must use the words of its Spoken line, not a summary.')
    holds = [L for L in lines if (L.get('hold') or 0) > 0]
    if any((L.get('hold') or 0) > 1.6 for L in lines): probs.append('A hold is longer than 1.5 seconds; keep the pacing tight (0.5 to 1.5).')
    if len(holds) > 4: probs.append(f'{len(holds)} lines have holds; use at most 3 or 4, on the biggest beats only.')
    for L in lines:
        if len(re.findall(r'(?:^|[.!?]\s)(\w+(?:,? \w+)?)[.!]', L.get('spoken', ''))) >= 3 and len(L.get('spoken', '').split()) < 14:
            probs.append(f'{L.get("id")}: reads as stop-start fragments ("{L.get("spoken")}"); write it as one or two full sentences.')
    if len(b.get('numbers_on_screen') or []) > 2:
        probs.append(f'numbers_on_screen has {len(b["numbers_on_screen"])}; at most 2.')
    shots = b.get('shots') or []
    story_p = os.path.join(ROOT, 'series', series, 'story.json')
    if os.path.exists(story_p):
        if PLAN.vary((b.get('plan') or {}).get('shots') or []): print('  varied back-to-back shots that looked the same')
        if PLAN.show_props(b): print('  put named props in hand')
        dropped = set()   # a prop the engine can't draw ("kelp", "none") is dropped rather than failing the whole script
        for sh in (b.get('plan') or {}).get('shots') or []:
            for c in sh.get('cast') or []:
                if c.get('prop') and c['prop'] not in PLAN.PROPS: dropped.add(c.pop('prop'))
        if dropped: print(f'  dropped props the engine cannot draw: {sorted(dropped)}')
        probs += PLAN.check_plan(b, json.load(open(story_p)), part, total_parts)
        shots = None
    if shots is not None and not 24 <= len(shots) <= 60:
        probs.append(f'{len(shots)} shots; must be 24 to 60.')
    for s in shots or []:
        if s.get('line') not in ids:
            probs.append(f'shot {s.get("n")} points at line "{s.get("line")}", which does not exist.')
    for a, c in zip(shots or [], (shots or [])[1:]):
        if a.get('set') == c.get('set') and a.get('frame') == c.get('frame'):
            probs.append(f'shots {a.get("n")} and {c.get("n")} repeat the same set and framing.')
    want = 'THE END' if part == total_parts else ('FINAL PART' if part + 1 == total_parts else f'PART {part + 1}')
    if (b.get('end_card') or {}).get('title', '').upper() != want:
        probs.append(f'end_card title must be "{want}".')
    if legend:
        if not re.search(r'\b(I|my|me)\b', ' '.join(L.get('spoken', '') for L in lines)): probs.append('Legend stories are told in the first person ("I").')
    elif not re.search(r'\byou\b', ' '.join(L.get('spoken', '') for L in lines), re.I):
        probs.append('Narration must be in second person ("you").')
    return probs


def brief_md(b, series, meta):
    L = [f'# {meta["title"]}, Part {b["part"]}: {b["title"]}', f'_{b["days"]}_', '',
         'Animator: follow `STYLE_LOCK.md` and reuse `assets/`. Build this part in `partN/` the same way as `part1/` '
         '(lines.json with chunks of 3 to 4 lines, film.js, mix.py, build.sh). Add any new assets below to the shared assets files and to STYLE_LOCK.md.',
         '', '## Summary', b['summary'], '']
    if b.get('new_assets'):
        L += ['## New assets'] + [f'- **{a["name"]}** ({a["type"]}): {a["description"]}' for a in b['new_assets']] + ['']
    L += ['## Numbers on screen', ', '.join(b.get('numbers_on_screen') or []) or 'none', '',
          '## Script', '| # | Spoken (voice reads this) | Caption |', '|---|---|---|']
    L += [f'| {x["id"]}{" (scene)" if x.get("scene") else ""} | {x["spoken"]} | {x["caption"]} |' for x in b['lines']]
    if b.get('shots'):
        L += ['', '## Shot list', '| # | Line | Set / lighting | Frame | Action | Card | Sound |', '|---|---|---|---|---|---|---|']
        L += [f'| {s["n"]} | {s["line"]} | {s["set"]} / {s["lighting"]} | {s["frame"]} | {s["action"]} | {s.get("card", "")} | {s.get("sound", "")} |' for s in b['shots']]
    elif b.get('plan'):
        L += ['', f'## Shot plan', f'{len(b["plan"]["shots"])} shots, drawn by the story engine from plan.json.']
    L += ['', '## End card', f'**{b["end_card"]["title"]}**: {b["end_card"]["hook"]}', '',
          '## Continuity at the end of this part', b.get('continuity_out', '')]
    return '\n'.join(L) + '\n'


def draw_missing_cast(series):
    """A graphic novel story needs every character drawn (a face and a body) before a part renders; redraw anyone the first pass missed."""
    d = os.path.join(ROOT, 'series', series)
    sp, ip = os.path.join(d, 'story.json'), os.path.join(d, 'assets', 'cast', 'index.json')
    if not os.path.exists(sp) or not os.path.exists(ip): return
    st, idx = json.load(open(sp)), json.load(open(ip))
    faces, body = {'neutral', 'scared', 'sad', 'angry'}, {'front', 'three_quarter', 'side', 'back'}
    gaps = [w for w, v in (st.get('cast') or {}).items() if v.get('look') and (not faces & set(idx.get(w, {})) or not body & set(idx.get(w, {})))]
    if gaps:
        import subprocess
        print('drawing cast the first pass missed:', gaps)
        subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'cast_sheets.py'), series, *gaps], check=False)
        subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'face_points.py'), series], check=False)


def write_part(series, part, dry):
    if not dry: draw_missing_cast(series)
    meta = json.load(open(os.path.join(ROOT, 'series', series, 'series.json')))
    bible = rd('series', series, 'BIBLE.md')
    style = rd('series', series, 'STYLE_LOCK.md') if os.path.exists(os.path.join(ROOT, 'series', series, 'STYLE_LOCK.md')) else ''
    story_p = os.path.join(ROOT, 'series', series, 'story.json')
    if meta.get('format') == 'legend' and os.path.exists(story_p) and json.load(open(story_p)).get('format') != 'legend' and not dry:
        print('old-style story design (painted backgrounds, shadow legend): redesigning for code-drawn sets and the monster rig')
        json.dump(design_soft(meta['title'], bible), open(story_p, 'w'), indent=1, ensure_ascii=False)
    if os.path.exists(story_p):   # story engine: the brief carries a shot plan instead of a shot list
        story = json.load(open(story_p))
        rules = re.sub(r'- HARD: 24 to 60 shots.*\n', '', RULES)
        schema = BRIEF_SCHEMA.replace('''  "shots": [{"n": 1, "line": "l01", "set": "<set name>", "lighting": "FULL|GEN|DARK|other", "frame": "<what is in frame>", "action": "<the one movement in the shot>", "card": "<UI card shown, or empty>", "sound": "<effect, or empty>"}],''', '  ' + PLAN.PLAN_SCHEMA + ',')
        style = PLAN.plan_rules_for(story)
        if meta.get('format') == 'legend':
            schema = BRIEF_SCHEMA.replace('''  "shots": [{"n": 1, "line": "l01", "set": "<set name>", "lighting": "FULL|GEN|DARK|other", "frame": "<what is in frame>", "action": "<the one movement in the shot>", "card": "<UI card shown, or empty>", "sound": "<effect, or empty>"}],''', '  ' + PLAN.LEGEND_PLAN_SCHEMA + ',')
            sys_msg = ('You write short animated horror stories based on real legends for a TikTok channel ("Stories from the Library"). '
                       'Each video is one complete story of about three minutes, told in the first person by someone it happened to, over soft animated scenes.\n\n'
                       + LEGEND_RULES + '\n\n' + schema)
        else: sys_msg = ('You write serialized animated horror and mystery stories for a TikTok channel ("Stories from the Library"). '
                   'Each story is three parts of about two and a half minutes, narrated in second person over drawn backgrounds with animated characters.\n\n'
                   + rules + '\n\n' + schema)
    else:
        sys_msg = ('You write serialized animated stories (survival, mystery and horror) for a TikTok channel ("Stories from the Library"). '
                   'Each story is three parts of about two and a half minutes, narrated in second person over flat vector cartoon shots.\n\n'
                   + RULES + '\n\n' + BRIEF_SCHEMA)
    user = (f'STORY BIBLE\n{bible}\n\nSTYLE LOCK (what the animator can draw; reuse these sets and characters)\n{style[:12000]}\n\n'
            f'WHAT HAPPENED SO FAR\n{prior_lines(series, part)}\n\n'
            + (f'Write the full story of "{meta["title"]}", following the bible.' if meta.get('format') == 'legend' else
               f'Write Part {part} of {meta["parts"]} of "{meta["title"]}", following the outline for Part {part}.'))
    msgs = [{'role': 'system', 'content': sys_msg}, {'role': 'user', 'content': user}]
    edited, reviews, best = False, 0, None
    for attempt in range(1, 8):
        print(f'writing {series} part {part}, attempt {attempt}')
        text = chat(msgs)
        try:
            b = extract_json(text)
            probs = check_brief(b, series, part, meta['parts'])
        except Exception as e:
            b, probs = None, [f'Your reply was not valid JSON ({e}). Return only the JSON object in a ```json block.']
        if not probs and not edited:
            print('  passed the checker; sending to the editor pass')
            edited = True
            msgs += [{'role': 'assistant', 'content': text},
                     {'role': 'user', 'content': LEGEND_EDITOR if meta.get('format') == 'legend' else EDITOR}]
            continue
        if not probs and meta.get('format') == 'legend' and reviews < 2:
            score, sc, notes = doctor(b, bible)
            if score is not None:
                reviews += 1
                print(f'  script doctor: {score}/100 {sc}')
                b['doctor'] = {'score': score, 'scores': sc}
                if best is None or score > best[0]: best = (score, b, text)
                if score < DOCTOR_PASS and reviews < 2:   # one rewrite; after a second review, keep the better of the two
                    msgs += [{'role': 'assistant', 'content': text},
                             {'role': 'user', 'content': f'A reviewer scored this script {score}/100 (it needs {DOCTOR_PASS}). Rewrite it to fix these, keeping every HARD rule, '
                                                         'and return the full corrected JSON:\n- ' + '\n- '.join(f'{k} ({sc[k]}/10): {v}' for k, v in notes.items())}]
                    continue
        if probs and best and reviews >= 1 and attempt == 7:   # the rewrite broke a rule on the last try: keep the best reviewed draft
            b, probs = best[1], []
        if not probs:
            if best and (b.get('doctor') or {}).get('score', 0) < best[0]: b = best[1]
            if dry:
                print(json.dumps(b, indent=2)[:3000]); return True
            d = os.path.join(ROOT, 'series', series, 'briefs')
            os.makedirs(d, exist_ok=True)
            json.dump(b, open(os.path.join(d, f'part{part}.json'), 'w'), indent=2, ensure_ascii=False)
            if os.path.exists(story_p) and b.get('new_backgrounds'):
                st = json.load(open(story_p))
                nb = b['new_backgrounds'] if meta.get('format') != 'legend' else {k: v for k, v in b['new_backgrounds'].items() if isinstance(v, dict) and v.get('set') in PLAN.PLACES}
                st.setdefault('backgrounds', {}).update(nb)
                json.dump(st, open(story_p, 'w'), indent=1, ensure_ascii=False)
            if os.path.exists(story_p):
                import subprocess; subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'scaffold.py'), series, str(part)], check=False)
            open(os.path.join(d, f'part{part}.md'), 'w', encoding='utf-8').write(brief_md(b, series, meta))
            print(f'wrote series/{series}/briefs/part{part}.md')
            return True
        print('  problems:\n   - ' + '\n   - '.join(probs))
        msgs += [{'role': 'assistant', 'content': text},
                 {'role': 'user', 'content': 'The checker found these problems. Fix all of them and return the full corrected JSON:\n- ' + '\n- '.join(probs)}]
    print('giving up after 7 attempts; nothing written')
    return False


# ---------- new series ----------

def new_series(cfg, dry):
    taken = []
    for s in cfg['series_order']:
        taken.append(json.load(open(os.path.join(ROOT, 'series', s, 'series.json')))['title'])
    example = rd('series', 'overdue', 'BIBLE.md')
    used = sorted({k for s in os.listdir(os.path.join(ROOT, 'series')) if os.path.exists(os.path.join(ROOT, 'series', s, 'story.json'))
                   for k in (json.load(open(os.path.join(ROOT, 'series', s, 'story.json'))).get('cast') or {}) if k != 'you'})
    sys_msg = ('You plan serialized animated horror stories for a TikTok channel ("Stories from the Library"). '
               'Each story is three parts of about two minutes, second person ("you"), drawn in a graphic novel style.')
    user = (f'Here is an example story bible (match its quality, structure and section headings):\n\n{example}\n\n'
            f'Stories already made: {", ".join(taken)}. Plan a NEW story in a different setting with a different kind of threat.\n'
            f'Character names already used (pick fresh first names): {", ".join(n.title() for n in used)}.\n'
            'Requirements: eerie, grounded horror with clear rules the viewer can follow (like the example: a place that keeps its own rules, '
            'something that copies voices, a schedule that must not be broken). An ordinary job or errand at night where something is wrong. '
            'The scary thing is shown, not just hinted, and it gets scarier each part; a reveal midway through each part and a cliffhanger at the end. '
            'One main location that can be drawn as 6 to 10 reusable places and close-ups. Two or three characters plus "you" (who is never named), '
            'each with a plain, specific outfit and look. Part 1 sets up the rule and ends on a hook, part 2 escalates and ends on a cliffhanger, '
            'part 3 resolves it with a final twist. No gore, no real brands, nothing from an existing film or game.\n\n'
            'Return a ```json block with {"slug": "<one lowercase word>", "title": "<story title>", '
            '"hashtags": "<4 hashtags>", "bible": "<the full markdown bible>"}')
    for attempt in range(1, 4):
        print(f'planning a new series, attempt {attempt}')
        try:
            j = extract_json(chat([{'role': 'system', 'content': sys_msg}, {'role': 'user', 'content': user}]))
            slug = re.sub(r'[^a-z]', '', j['slug'].lower())
            assert slug and slug not in cfg['series_order'] and '## Outline' in j['bible'] and '## Characters' in j['bible']
        except Exception as e:
            print(f'  rejected: {e}'); continue
        if dry:
            print(j['title']); print(j['bible'][:2000]); return True
        d = os.path.join(ROOT, 'series', slug)
        os.makedirs(os.path.join(d, 'briefs'), exist_ok=True)
        open(os.path.join(d, 'BIBLE.md'), 'w', encoding='utf-8').write(j['bible'].rstrip() + '\n')
        json.dump({'title': j['title'], 'parts': 3, 'hashtags': j['hashtags']}, open(os.path.join(d, 'series.json'), 'w'), indent=2)
        story = design_story(j['title'], j['bible'])
        json.dump(story, open(os.path.join(d, 'story.json'), 'w'), indent=1, ensure_ascii=False)
        import subprocess; subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'scaffold.py'), slug], check=False)
        for sc in ('cast_sheets.py', 'face_points.py'):   # draw the cast once, in the story's art style, before any part renders
            subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', sc), slug], check=False)
        cfg['series_order'].append(slug)
        json.dump(cfg, open(os.path.join(ROOT, 'posting/config.json'), 'w'), indent=2)
        print(f'new series: {slug} ({j["title"]})')
        return True
    return False


STORY_SCHEMA = '''Return ONLY a ```json block: {
  "ambience": "room|rain|wind|street|forest|train|none",
  "grade": "night|warm|dusk|lantern|dawn|none",
  "music": "musicbox (old, eerie, nostalgic) | piano (slow felt piano, lonely indoor places) | drone (dark ambient, outdoors and wilderness)",
  "cast": {"you": {"look": "<age, build, hair, every piece of clothing with its colour, shoes; one line>"},
           "<lowercase first name of each other character>": {"look": "<same>", "name": "<Name as said in the story>"}},
  "backgrounds": {"<short_key>": "<one place or close-up of a thing: setting, objects, light, mood; no people, no text, no signs>"}
}
Rules: every character in the bible's Characters list gets a cast entry. Looks are plain and specific (a man in his forties with a gray beard,
a yellow raincoat over a navy sweater, black rubber boots) with one strong colour each, never two people alike; no logos, no text on clothes.
8 to 12 backgrounds: the main places (wide views a person can stand in, eye level), plus close-ups of the important objects (a door, a phone on a table, a radio, a note).
Keys are lowercase with underscores, starting with a 2-letter prefix for the story.'''
DEFAULT_YOU = {'look': 'a young man around twenty with short dark hair, a dark green hoodie, black jeans, white sneakers'}
GN_BG = ', graphic novel comic art background, heavy black ink shadows, bold shapes, limited muted color palette, cinematic composition, empty scene, no people, no text, no lettering'


def design_story(title, bible):
    """story.json for the engine: drawn cast (looks for the cast sheets) and backgrounds, in the graphic novel style."""
    for attempt in range(1, 4):
        try:
            j = extract_json(chat([{'role': 'system', 'content': 'You are the art director for an animated TikTok horror series drawn as a graphic novel: heavy black ink shadows, muted colours.'},
                                   {'role': 'user', 'content': f'Story: {title}\n\n{bible}\n\n{STORY_SCHEMA}'}], max_tokens=6000))
            assert 'you' in j['cast'] and all(v.get('look') for v in j['cast'].values()) and 6 <= len(j['backgrounds']) <= 16
            break
        except Exception as e:
            print(f'  story design rejected: {e}'); j = None
    j = j or {'cast': {'you': DEFAULT_YOU}, 'backgrounds': {}}
    return {'title': title, 'ambience': j.get('ambience', 'room'), 'grade': j.get('grade', 'none'), 'music': (j.get('music') or 'piano').split()[0],
            'cast': j['cast'], 'backgrounds': j['backgrounds'], 'style_suffix': GN_BG}


# ---------- legends: one complete story each ----------

SOFT_SCHEMA = '''Return ONLY a ```json block: {
  "ambience": "room|rain|wind|street|forest|train|none",
  "grade": "night|warm|dusk|lantern|dawn|none",
  "music": "musicbox (old, eerie, nostalgic) | piano (slow felt piano, lonely indoor places) | drone (dark ambient, outdoors and wilderness)",
  "cast": {"you": {"skin": "#hex", "top": "#hex", "legs": "#hex", "shoe": "#hex", "hair": "short|bob|long|bald|curly|bun|messy|ponytail", "hairColor": "#hex", "acc": "glasses|beanie|scarf|cap|hood|headphones|none", "accColor": "#hex"},
           "<lowercase first name or role of each person>": {"name": "<as said in the story>", "...": "same keys", "tall": 1.0},
           "<the legend's id, e.g. wendigo>": {"monster": true, "name": "<legend name>", "body": "gaunt|hulk|woman|crawler", "head": "beak|skull|grin|longhair|hat|mask",
                                                "extras": ["<any of: shell, dish, hair, antlers, horns, tail, dress, fur, slit>"], "skin": "#hex (dark, desaturated)", "eyes": "#hex (pale or glowing)", "tall": <0.8 to 1.6>}},
  "backgrounds": {"<short_key>": {"set": "<a place from PLACES>", "time": "night|dusk|day", "region": "japan|west", "snow": false, "rain": false, "fog": false, "house": true, "trees": "pine|leafy"}},
  "inserts": {"<short_key>": {"set": "<a close-up from CLOSE-UPS>", "...": "its options"}}
}
PLACES (drawn in code; pick the closest match, the story's words do the rest): ''' + ', '.join(PLAN.PLACES) + '''
CLOSE-UPS: grab (a hand over water seized by a claw; options "skin": the monster's skin, "sleeve": the victim's top colour),
  window_eyes (pale eyes open in a dark window; "eyes": "#hex"), footprints (a trail leading into the dark; "snow": true for snow),
  door_handle (a handle turning by itself; "door": "#hex").
Rules: characters are simple round-headed figures, so give each person a plain look with one strong colour; never two people alike.
The legend is drawn by a monster rig: choose the body, head and extras that match how the folklore describes it
(Wendigo: gaunt + skull + antlers; Hachishakusama: woman + hat + dress, tall 1.6; Kappa: gaunt + beak + shell, dish, hair; Kuchisake-onna: woman + longhair + slit).
6 to 10 backgrounds: the main places of the story ("region": "japan" for Japan, else "west"; "time" and weather as in the story), and one empty view of where the legend is seen.
2 to 4 inserts. Keys are lowercase with underscores, starting with a 2-letter prefix for the story.'''


def used_legends(cfg):
    out = []
    for s in os.listdir(os.path.join(ROOT, 'series')):
        p = os.path.join(ROOT, 'series', s, 'series.json')
        if os.path.exists(p): out.append(json.load(open(p)).get('legend') or '')
    return [x for x in out if x]


def new_legend(cfg, dry):
    used = used_legends(cfg)
    sys_msg = ('You plan short animated horror stories for a TikTok channel ("Stories from the Library"). Each video is one complete '
               'three-minute story built on a REAL legend from folklore anywhere in the world, told in the first person ("I") by someone it happened to.')
    user = ('Pick a real legend with clear, well-documented rules (what it is, how it hunts, what keeps you safe), the kind people search for: '
            'e.g. Wendigo, Hachishakusama, Skinwalker, La Llorona, Kuchisake-onna, Banshee, Rake, Black-eyed children, Teke Teke, Aswang, Krampus, '
            'Mothman, Bloody Mary, Lady in White, Jersey Devil, Pontianak, Kappa, Domovoi, Baba Yaga, Nuckelavee, Ccoa.\n'
            f'Legends already told (pick a different one): {", ".join(used) or "none"}.\n'
            'Write a bible for one story:\n'
            '## Legend: name, where it comes from, what it looks like, what it wants, its real rules and how people survive it (true to the folklore).\n'
            '## Setting: one real, ordinary place where the narrator is staying, and one night (a friend\'s ranch in the Venezuelan plains in the rainy season).\n'
            '## Characters: the narrator "I" (never named; in the cast as "you") plus one or two people, one of them an elder who knows the legend; the legend itself.\n'
            '## Outline: the cold open (the legend\'s one rule, then turned upside down); the three things the elder keeps or rules he gives, each taken from the real lore; '
            'the elder\'s "long ago" origin story; the night: small sign, the sound, the rule tested, the legend seen; the climax where all three things are used; '
            'a calm morning; a last sign that it is not over; a last line that echoes the cold open.\n'
            'Model it on the El Silbón story: ' + LEGEND_EXAMPLE[:1200] + '\n'
            'No gore, no real brands.\n\n'
            'Return a ```json block with {"slug": "<one lowercase word>", "legend": "<legend name>", "title": "<the legend\'s name as the video title>", '
            '"hashtags": "<4 hashtags including the legend>", "bible": "<the full markdown bible>"}')
    for attempt in range(1, 4):
        print(f'planning a new legend, attempt {attempt}')
        try:
            j = extract_json(chat([{'role': 'system', 'content': sys_msg}, {'role': 'user', 'content': user}]))
            slug = re.sub(r'[^a-z]', '', j['slug'].lower())
            assert slug and not os.path.exists(os.path.join(ROOT, 'series', slug)), f'slug "{slug}" taken'
            assert j['legend'].lower() not in [u.lower() for u in used], f'{j["legend"]} already told'
            assert '## Outline' in j['bible'] and '## Legend' in j['bible']
        except Exception as e:
            print(f'  rejected: {e}'); continue
        if dry:
            print(j['title']); print(j['bible'][:2500]); return True
        d = os.path.join(ROOT, 'series', slug)
        os.makedirs(os.path.join(d, 'briefs'), exist_ok=True)
        open(os.path.join(d, 'BIBLE.md'), 'w', encoding='utf-8').write(j['bible'].rstrip() + '\n')
        json.dump({'title': j['title'], 'legend': j['legend'], 'parts': 1, 'format': 'legend', 'hashtags': j['hashtags']},
                  open(os.path.join(d, 'series.json'), 'w'), indent=2)
        json.dump(design_soft(j['title'], j['bible']), open(os.path.join(d, 'story.json'), 'w'), indent=1, ensure_ascii=False)
        import subprocess; subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'scaffold.py'), slug], check=False)
        cfg['series_order'].append(slug)
        json.dump(cfg, open(os.path.join(ROOT, 'posting/config.json'), 'w'), indent=2)
        print(f'new legend: {slug} ({j["legend"]})')
        return True
    return False


def check_design(j):
    """Problems with a story design: every background a drawable place, every insert a drawable close-up, the legend a valid monster."""
    probs = []
    if 'you' not in j.get('cast', {}): probs.append('cast needs "you".')
    mons = [k for k, v in j.get('cast', {}).items() if v.get('monster')]
    if len(mons) != 1: probs.append('exactly one cast member is the legend, with "monster": true.')
    for k in mons:
        m = j['cast'][k]
        if m.get('body') not in PLAN.BODIES: probs.append(f'{k}: body must be one of {sorted(PLAN.BODIES)}.')
        if m.get('head') not in PLAN.HEADS: probs.append(f'{k}: head must be one of {sorted(PLAN.HEADS)}.')
        m['extras'] = [x for x in m.get('extras') or [] if x in PLAN.EXTRAS]
    bg = j.get('backgrounds') or {}
    if not 5 <= len(bg) <= 12: probs.append('6 to 10 backgrounds.')
    for k, v in bg.items():
        if not isinstance(v, dict) or v.get('set') not in PLAN.PLACES: probs.append(f'background {k}: "set" must be one of PLACES.')
    for k, v in (j.get('inserts') or {}).items():
        if not isinstance(v, dict) or v.get('set') not in PLAN.CLOSEUPS: probs.append(f'insert {k}: "set" must be one of {sorted(PLAN.CLOSEUPS)}.')
    return probs


def design_soft(title, bible):
    """story.json for the engine: simple code-drawn characters (soft style), the legend as a monster rig, code-drawn places."""
    msgs = [{'role': 'system', 'content': 'You are the art director for an animated horror series: soft, simple night scenes drawn in code, round-headed characters, and a scary monster for each legend.'},
            {'role': 'user', 'content': f'Story: {title}\n\n{bible}\n\n{SOFT_SCHEMA}'}]
    j = None
    for attempt in range(1, 5):
        text = chat(msgs, max_tokens=6000)
        try:
            j = extract_json(text); probs = check_design(j)
        except Exception as e:
            j, probs = None, [f'not valid JSON ({e})']
        if not probs:
            for v in j['cast'].values(): v.pop('look', None); v.pop('shadow', None)
            break
        print('  story design problems: ' + '; '.join(probs))
        msgs += [{'role': 'assistant', 'content': text}, {'role': 'user', 'content': 'Fix these and return the full JSON:\n- ' + '\n- '.join(probs)}]
        j = None
    j = j or {'cast': {'you': {'top': '#4A5A3A', 'hair': 'messy'}}, 'backgrounds': {'xx_place': {'set': 'forest_path'}}, 'inserts': {}}
    return {'title': title, 'format': 'legend', 'ambience': j.get('ambience', 'room'), 'grade': j.get('grade', 'night'), 'music': (j.get('music') or 'drone').split()[0],
            'cast': j['cast'], 'backgrounds': j['backgrounds'], 'inserts': j.get('inserts') or {}}


# ---------- what to do today ----------

ACTIVE = 2   # stories in progress at once; the poster alternates between them


def plan(cfg):
    """Write the next part of whichever active story needs one (staying at most AHEAD briefs past its renders);
    start a new story when fewer than ACTIVE stories still have parts left to post."""
    posted = {(p['series'], p['part']) for p in json.load(open(os.path.join(ROOT, 'posting/state.json')))['posted']}
    active, todo = 0, []
    for s in cfg['series_order']:
        meta = json.load(open(os.path.join(ROOT, 'series', s, 'series.json')))
        if all((s, n) in posted for n in range(1, meta['parts'] + 1)):
            continue
        active += 1
        if s in cfg.get('paused', []):
            print(f'{s} is paused; skipping'); continue
        rendered = sum(os.path.exists(os.path.join(ROOT, 'renders', s, f'part{n}.mp4')) for n in range(1, meta['parts'] + 1))
        for n in range(1, meta['parts'] + 1):
            done = os.path.exists(os.path.join(ROOT, 'series', s, 'briefs', f'part{n}.json')) or \
                   os.path.exists(os.path.join(ROOT, 'series', s, f'part{n}', 'lines.json'))
            if not done:
                if n - rendered <= AHEAD: todo.append((n, s))
                break
    if active < ACTIVE:
        return ('new',)
    if todo:
        n, s = min(todo)
        return ('part', s, n)
    return ('wait',)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--series'); ap.add_argument('--part', type=int)
    ap.add_argument('--new-series', action='store_true'); ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    cfg = json.load(open(os.path.join(ROOT, 'posting/config.json')))
    if a.series and a.part:
        ok = write_part(a.series, a.part, a.dry_run)
    elif a.new_series:
        ok = new_legend(cfg, a.dry_run) if cfg.get('format') == 'legend' else new_series(cfg, a.dry_run)
    else:
        ok = True
        for _ in range(int(os.environ.get('WRITE_STEPS', 4))):   # several steps a run, so two stories stay stocked for two posts a night
            cfg = json.load(open(os.path.join(ROOT, 'posting/config.json')))
            step = plan(cfg)
            print('plan:', step)
            if step[0] == 'wait' or a.dry_run and _: break
            r = write_part(step[1], step[2], a.dry_run) if step[0] == 'part' else (new_legend(cfg, a.dry_run) if cfg.get('format') == 'legend' else new_series(cfg, a.dry_run))
            ok = ok and r
            if os.environ.get('SAVE_EACH') and not a.dry_run:   # push after every step so a long run never loses finished work
                import subprocess
                g = lambda *c: subprocess.run(['git', '-C', ROOT, *c], check=False)
                g('add', 'series', 'posting/config.json')
                if g('commit', '-qm', f'Writer: {step[0]} {" ".join(map(str, step[1:]))}').returncode == 0:
                    g('pull', '-q', '--rebase', '--autostash', 'origin', 'main'); g('push', '-q')
            if not r or a.dry_run: break
    sys.exit(0 if ok else 1)
