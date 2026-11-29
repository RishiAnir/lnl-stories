"""Draw every character of a story once, in the story's art style, and cut them out for the engine (needs NVIDIA_API_KEY).
  python scripts/cast_sheets.py <series> [who ...]
For each cast member with a "look" (a text description) in story.json:
  1. an expression sheet (six head-and-shoulders portraits) and a body sheet (front / three quarter / side walking / back),
     drawn by FLUX on a plain light background, so the face stays the same across the drawings of one sheet
  2. every figure on a sheet is cut out (scripts/cutouts.py)
  3. a vision model labels each cutout (neutral, talking, scared ... / front, side, back), so layout order doesn't matter
Writes series/<s>/assets/cast/<who>/<label>.png and series/<s>/assets/cast/index.json {who: {label: file}}.
Labels already present are kept; run again to fill gaps."""
import base64, io, json, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_bg import gen
from cutouts import cutouts
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FACES = ['neutral', 'scared', 'sad', 'angry']   # blinks and talking are painted over these by the engine
BODY = ['front', 'three_quarter', 'side', 'back']
VISION = []
WORKING = None
def vision_models():
    if VISION: return VISION
    try:
        req = urllib.request.Request('https://integrate.api.nvidia.com/v1/models', headers={'Authorization': 'Bearer ' + os.environ['NVIDIA_API_KEY']})
        ids = [m['id'] for m in json.load(urllib.request.urlopen(req, timeout=60))['data']]
    except Exception as e:
        print('model list failed', e); ids = []
    print('all models:', ids)
    pref = ['vl', 'vision', 'multimodal', 'llama-4', 'gemma-3', 'pixtral', 'mistral-medium', 'mistral-small-3', 'kimi', 'phi-4', 'omni', 'cosmos']
    for p_ in pref: VISION.extend(i for i in ids if p_ in i and i not in VISION)
    print('vision models:', VISION[:6])
    return VISION


def _b64(img):
    im = img.convert('RGBA'); bgd = Image.new('RGB', im.size, (235, 235, 235)); bgd.paste(im, mask=im.split()[3])
    bgd.thumbnail((320, 320)); buf = io.BytesIO(); bgd.save(buf, 'JPEG', quality=80)
    return base64.b64encode(buf.getvalue()).decode()


def ask(img, question, ref=None):
    b64 = _b64(img)
    imgs = ([{'type': 'image_url', 'image_url': {'url': f'data:image/jpeg;base64,{_b64(ref)}'}}] if ref is not None else []) + [{'type': 'image_url', 'image_url': {'url': f'data:image/jpeg;base64,{b64}'}}]
    global WORKING
    for model in ([WORKING] if WORKING else ['nvidia/nemotron-3.5-super-vl-120b-a12b', 'nvidia/nemotron-3-nano-omni-30b-a3b-reasoning', 'moonshotai/kimi-k3.1-pro']):
        try:
            body = {'model': model, 'max_tokens': 1500, 'temperature': 0.2, 'chat_template_kwargs': {'enable_thinking': False},
                    'messages': [{'role': 'user', 'content': [{'type': 'text', 'text': question}] + imgs}]}
            req = urllib.request.Request('https://integrate.api.nvidia.com/v1/chat/completions', data=json.dumps(body).encode(),
                                         headers={'Authorization': 'Bearer ' + os.environ['NVIDIA_API_KEY'], 'Content-Type': 'application/json', 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=90) as r:
                msg = json.load(r)['choices'][0]['message']; a = (msg.get('content') or msg.get('reasoning_content') or '').strip().lower().split('\n')[-1]
                if not WORKING: print('   using vision model', model)
                WORKING = model; return a
        except Exception as e:
            print('   vision', model, 'failed:', str(e)[:160]); time.sleep(3)
    return ''


def pick(answer, labels):
    a = answer.replace(' ', '_').replace('-', '_')
    for l in sorted(labels, key=len, reverse=True):
        if l in a: return l
    if 'closed' in a: return 'eyes_closed'
    if 'fright' in a or 'terrif' in a or 'afraid' in a or 'fear' in a: return 'scared'
    return None


def main(series, only=None):
    d = os.path.join(ROOT, 'series', series); st = json.load(open(os.path.join(d, 'story.json')))
    style = st.get('char_style', 'graphic novel comic book art, thick black ink outlines, heavy black spot shadows across the face and clothes, ink hatching, flat muted colors')
    out = os.path.join(d, 'assets', 'cast'); os.makedirs(out, exist_ok=True)
    ip = os.path.join(out, 'index.json'); index = json.load(open(ip)) if os.path.exists(ip) else {}
    for who, spec in st['cast'].items():
        if only and who not in only: continue
        look = spec.get('look')
        if not look: print(f'{who}: no "look", skipped'); continue
        have = index.setdefault(who, {})
        os.makedirs(os.path.join(out, who), exist_ok=True)
        jobs = [('faces_placeholder', [], '', 0, 0), ('faces', FACES, f'character expression sheet of one character, {look}, four separate large bust portraits facing the viewer, each showing the head, neck, shoulders and chest down to the middle of the chest, in two rows of two with wide empty space between them: '
                                  'calm neutral face with mouth closed, terrified with wide eyes, sad with teary eyes and mouth closed, angry frowning with mouth closed. '
                                  f'The same face, hair and clothes in every portrait. Plain flat white background, nothing else in the picture, {style}', 1344, 896),
                ('body', BODY, f'character turnaround sheet of one character, {look}, four separate full body views side by side with wide empty space between them: '
                               'front view standing, three quarter view standing, side view walking to the right, back view. '
                               f'The same character, face, hair and clothes in every view. Plain flat white background, no floor, no shadows, nothing else in the picture, {style}', 1344, 768)]
        jobs = [jobs[2], jobs[1]]   # body first: its front view is the reference every portrait is checked against
        for name, labels, prompt, w, h in jobs:
            if all(l in have for l in labels): continue
            ref = Image.open(os.path.join(out, who, have['front'])) if name == 'faces' and 'front' in have else None
            for attempt in range(6 if name == 'faces' else 3):
                print(f'{who}: drawing the {name} sheet (attempt {attempt + 1})')
                data = gen(prompt, w=w, h=h)
                if not data: continue
                sheet = os.path.join(out, who, f'_{name}_sheet{attempt}.jpg'); open(sheet, 'wb').write(data)
                SW, SH = Image.open(sheet).size
                for k, (img, box) in enumerate(cutouts(sheet)):
                    bw, bh = box[2] - box[0], box[3] - box[1]
                    if box[0] < 4 or box[1] < 4 or box[2] > SW - 4 or box[3] > SH - 4:
                        print(f'   cutout {k}: touches the edge, skipped'); continue
                    if name == 'body' and bh < 1.7 * bw:
                        print(f'   cutout {k}: too wide for one standing figure, skipped'); continue
                    if name == 'faces' and not (1.05 * bw < bh < 2.2 * bw):
                        print(f'   cutout {k}: wrong shape for a portrait, skipped'); continue
                    q = ('This is a cutout from a character sheet. Answer with exactly one word from this list that best describes the face: '
                         + ', '.join(labels) + ". If there is no face, answer none. Then a second word: one if it shows exactly one person, many if more than one person. Then a third word: bust if the shoulders and chest are visible, head if only the head and neck are shown.") if name == 'faces' else \
                        ('This is a cutout from a character turnaround sheet. Answer with exactly one word from this list for the view of the body: '
                         + ', '.join(labels) + ". If it is not a full body, answer none. Then add a second word: one if it shows exactly one complete person from head to feet, many if it shows more than one person, partial if any part is cut off.")
                    if ref is not None: q = 'The first image is the reference character. ' + q.replace('This is a cutout', 'The second image is a cutout') + ' Then a fourth word: same if the second image is clearly the same character as the reference (same face, hair, glasses and clothes) and faces the viewer, different otherwise.'
                    ans = ask(img, q, ref); lab = pick(ans, labels)
                    if ref is not None and 'same' not in ans: lab = None
                    if 'many' in ans or 'partial' in ans or (name == 'faces' and 'bust' not in ans): lab = None
                    print(f'   cutout {k}: {lab}  ({ans[:40]!r})')
                    if lab and lab not in have:
                        fn = f'{lab}.png'; img.save(os.path.join(out, who, fn)); have[lab] = fn
                if all(l in have for l in labels): break
        json.dump(index, open(ip, 'w'), indent=1)
        print(f'{who}: {sorted(have)}')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:] or None)
