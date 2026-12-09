"""Make any missing painted background for a story-engine series with NVIDIA's hosted FLUX (secret NVIDIA_API_KEY).
  python scripts/gen_bg.py <series>      reads series/<s>/story.json "backgrounds" {key: prompt} (+ "style_suffix"),
writes series/<s>/assets/bg/<key>.jpg for every key that has no image yet. A black (filtered) result is retried with a reworded prompt."""
import json, os, re, sys, base64, time, io, urllib.request, urllib.error
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = os.environ.get('NVIDIA_API_KEY', '')
DEADLINE = time.time() + 60 * float(os.environ.get('BG_MINUTES') or 45)   # never hold up a render for hours if the image API stalls
HDR = {'Authorization': 'Bearer ' + KEY, 'Accept': 'application/json'}

# tried in order; a model that times out is dropped for the rest of the run (NVIDIA's flux stalled for hours on 2026-11-30,
# and its stable-diffusion endpoints are gone). Pollinations is a free, keyless fallback.
MODELS = ['black-forest-labs/flux.1-schnell', 'black-forest-labs/flux.1-dev', 'pollinations']
DEAD = set()

def gen(prompt, w=768, h=1344):
    for model in MODELS:
        if model in DEAD or time.time() > DEADLINE: continue
        data = pollinations(prompt, w, h) if model == 'pollinations' else gen1(prompt, model, {'width': w, 'height': h, 'steps': 4 if 'schnell' in model else 30})
        if data: return data
    return None

def pollinations(prompt, w, h):
    import urllib.parse, random
    url = f'https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt[:1500])}?width={w}&height={h}&model=flux&nologo=true&seed={random.randint(1, 99999)}'
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'lnl-stories'}), timeout=180) as r:
                data = r.read()
            if len(data) > 20000: print('  made with pollinations'); return data
            print('  pollinations returned', len(data), 'bytes')
        except Exception as e:
            print('  error pollinations', e)
        time.sleep(10)
    return None

def gen1(prompt, model, extra):
    body = dict(extra, prompt=prompt)
    req = urllib.request.Request(f'https://ai.api.nvidia.com/v1/genai/{model}', data=json.dumps(body).encode(), headers=dict(HDR, **{'Content-Type': 'application/json'}))
    timeouts = 0
    for attempt in range(2):
        if time.time() > DEADLINE: return None
        resp = {}
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                if r.status == 202:
                    rid = r.headers.get('NVCF-REQID')
                    for _ in range(36):
                        time.sleep(5)
                        with urllib.request.urlopen(urllib.request.Request(f'https://api.nvcf.nvidia.com/v2/nvcf/pexec/status/{rid}', headers=HDR), timeout=60) as r2:
                            if r2.status == 200: resp = json.load(r2); break
                else: resp = json.load(r)
            arts = resp.get('artifacts') or []
            if arts and arts[0].get('base64'): print('  made with', model); return base64.b64decode(arts[0]['base64'])
            if resp.get('image'): print('  made with', model); return base64.b64decode(resp['image'])
        except urllib.error.HTTPError as e:
            print('  http', e.code, e.read()[:200]); 
        except Exception as e:
            print('  error', model, e)
            if 'timed out' in str(e):
                timeouts += 1
                if timeouts >= 1: DEAD.add(model); print('  dropping', model, 'for this run'); return None
        time.sleep(5)
    return None

def cloudinary(s, k, out):
    """A background made by hand in Cloudinary (public id lnl/bg/<series>/<key>) is used before generating one."""
    m = re.match(r'cloudinary://[^@]+@(\w+)', os.environ.get('CLOUDINARY_URL', ''))
    if not m: return False
    try:
        with urllib.request.urlopen(f'https://res.cloudinary.com/{m[1]}/image/upload/c_fill,w_768,h_1344/lnl/bg/{s}/{k}.jpg', timeout=60) as r:
            open(out, 'wb').write(r.read()); print('  from Cloudinary:', k); return True
    except Exception: return False

def dark(data):
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(data)).convert('L').resize((32, 32)); return sum(im.getdata()) / 1024 < 6
    except Exception: return False

def main(s):
    d = os.path.join(ROOT, 'series', s); st = json.load(open(os.path.join(d, 'story.json')))
    suf = st.get('style_suffix', ', moody cinematic digital painting, painterly illustration, soft volumetric light, vertical composition, empty scene, no people, no text')
    os.makedirs(os.path.join(d, 'assets', 'bg'), exist_ok=True)
    made = 0
    for k, p in {**st.get('backgrounds', {}), **st.get('inserts', {})}.items():
        out = os.path.join(d, 'assets', 'bg', f'{k}.jpg')
        if isinstance(p, dict) or os.path.exists(out): continue   # a code-drawn set needs no painting
        if cloudinary(s, k, out): made += 1; continue
        if time.time() > DEADLINE: print('  out of time; skipping the rest'); break
        for prompt in (p + suf, 'a painted scene: ' + p + ', warm and cool light, detailed' + suf):
            print('generating', k, flush=True); data = gen(prompt)
            if data and not dark(data): open(out, 'wb').write(data); made += 1; break
            print('  empty or black result, retrying')
    print(f'{s}: {made} new background(s)')

if __name__ == '__main__':
    for s in sys.argv[1:]: main(s)
