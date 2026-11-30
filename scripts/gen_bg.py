"""Make any missing painted background for a story-engine series with NVIDIA's hosted FLUX (secret NVIDIA_API_KEY).
  python scripts/gen_bg.py <series>      reads series/<s>/story.json "backgrounds" {key: prompt} (+ "style_suffix"),
writes series/<s>/assets/bg/<key>.jpg for every key that has no image yet. A black (filtered) result is retried with a reworded prompt."""
import json, os, sys, base64, time, io, urllib.request, urllib.error
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = os.environ.get('NVIDIA_API_KEY', '')
DEADLINE = time.time() + 60 * float(os.environ.get('BG_MINUTES') or 25)   # never hold up a render for hours if the image API stalls
HDR = {'Authorization': 'Bearer ' + KEY, 'Accept': 'application/json'}

def gen(prompt, model='flux.1-schnell', w=768, h=1344):
    body = {'prompt': prompt, 'width': w, 'height': h, 'steps': 4}
    req = urllib.request.Request(f'https://ai.api.nvidia.com/v1/genai/black-forest-labs/{model}', data=json.dumps(body).encode(), headers=dict(HDR, **{'Content-Type': 'application/json'}))
    for attempt in range(3):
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
            if arts and arts[0].get('base64'): return base64.b64decode(arts[0]['base64'])
        except urllib.error.HTTPError as e:
            print('  http', e.code, e.read()[:200]); 
        except Exception as e:
            print('  error', e)
        time.sleep(5)
    return None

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
        if os.path.exists(out): continue
        if time.time() > DEADLINE: print('  out of time; skipping the rest'); break
        for prompt in (p + suf, 'a painted scene: ' + p + ', warm and cool light, detailed' + suf):
            print('generating', k, flush=True); data = gen(prompt)
            if data and not dark(data): open(out, 'wb').write(data); made += 1; break
            print('  empty or black result, retrying')
    print(f'{s}: {made} new background(s)')

if __name__ == '__main__':
    for s in sys.argv[1:]: main(s)
