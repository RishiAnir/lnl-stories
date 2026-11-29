"""Find the eyes and mouth on each bust portrait in a story's cast (vision model), for blinks and lip flaps in the engine.
  python scripts/face_points.py <series>
Adds "face": {"eyes": [[x0,y0,x1,y1],[...]], "mouth": [x0,y0,x1,y1]} (fractions of the image) to assets/cast/index.json
under each character's "_points" -> {label: face}. Needs NVIDIA_API_KEY."""
import base64, io, json, os, re, sys, urllib.request
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
M = 'nvidia/nemotron-3.5-super-vl-120b-a12b'

def ask(im, q):
    b = io.BytesIO(); bg = Image.new('RGB', im.size, (235, 235, 235)); bg.paste(im, mask=im.split()[3]); bg.save(b, 'JPEG', quality=85)
    body = {'model': M, 'max_tokens': 1500, 'temperature': 0.1, 'chat_template_kwargs': {'enable_thinking': False},
            'messages': [{'role': 'user', 'content': [{'type': 'text', 'text': q}, {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode()}}]}]}
    req = urllib.request.Request('https://integrate.api.nvidia.com/v1/chat/completions', data=json.dumps(body).encode(), headers={'Authorization': 'Bearer ' + os.environ['NVIDIA_API_KEY'], 'Content-Type': 'application/json'})
    m = json.load(urllib.request.urlopen(req, timeout=120))['choices'][0]['message']
    return m.get('content') or m.get('reasoning_content') or ''

def main(s):
    d = os.path.join(ROOT, 'series', s, 'assets', 'cast'); ip = os.path.join(d, 'index.json'); idx = json.load(open(ip))
    for who, labs in idx.items():
        pts = labs.setdefault('_points', {})
        for lab, fn in list(labs.items()):
            if lab.startswith('_') or lab in ('front', 'side', 'back', 'three_quarter') or lab in pts: continue
            im = Image.open(os.path.join(d, who, fn)).convert('RGBA'); W, H = im.size
            a = ask(im, f'This image is {W} pixels wide and {H} pixels tall. Give the bounding boxes, in pixels, of the left eye, the right eye and the mouth of the person. '
                        'Answer only JSON like {"left_eye":[x0,y0,x1,y1],"right_eye":[x0,y0,x1,y1],"mouth":[x0,y0,x1,y1]}.')
            print(who, lab, a[:200])
            try:
                j = json.loads(re.search(r'\{.*\}', a, re.S).group(0))
                f = lambda b: [round(b[0] / W, 4), round(b[1] / H, 4), round(b[2] / W, 4), round(b[3] / H, 4)]
                pts[lab] = {'eyes': [f(j['left_eye']), f(j['right_eye'])], 'mouth': f(j['mouth'])}
            except Exception as e:
                print('  no points:', e)
    json.dump(idx, open(ip, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1])
