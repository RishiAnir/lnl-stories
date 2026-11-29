"""List NVIDIA's hosted models and find which ones accept an image (prints a table). Needs NVIDIA_API_KEY."""
import base64, io, json, os, urllib.request
from PIL import Image
K = os.environ['NVIDIA_API_KEY']
ids = [m['id'] for m in json.load(urllib.request.urlopen(urllib.request.Request('https://integrate.api.nvidia.com/v1/models', headers={'Authorization': 'Bearer ' + K}), timeout=60))['data']]
print(len(ids), 'models'); print(ids)
im = Image.new('RGB', (64, 64), (200, 30, 30)); b = io.BytesIO(); im.save(b, 'JPEG'); b64 = base64.b64encode(b.getvalue()).decode()
cand = [i for i in ids if any(k in i.lower() for k in ('vl', 'vision', 'multimodal', 'llama-4', 'gemma-3', 'pixtral', 'mistral-medium', 'mistral-small', 'kimi', 'phi-4', 'omni', 'neva', 'fuyu', 'paligemma', 'deplot', 'kosmos', 'cosmos', 'qwen'))]
for m in cand:
    for fmt in ('openai', 'img'):
        content = [{'type': 'text', 'text': 'What color is this image? One word.'}, {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + b64}}] if fmt == 'openai' else f'What color is this image? One word. <img src="data:image/jpeg;base64,{b64}" />'
        try:
            req = urllib.request.Request('https://integrate.api.nvidia.com/v1/chat/completions', data=json.dumps({'model': m, 'max_tokens': 10, 'messages': [{'role': 'user', 'content': content}]}).encode(), headers={'Authorization': 'Bearer ' + K, 'Content-Type': 'application/json'})
            a = json.load(urllib.request.urlopen(req, timeout=40))['choices'][0]['message']['content']
            print('OK ', fmt, m, repr(a[:30])); break
        except Exception as e:
            print('no ', fmt, m, str(e)[:60])
