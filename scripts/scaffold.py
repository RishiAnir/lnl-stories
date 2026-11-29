"""Set up a story-engine series or part.  python scripts/scaffold.py <series> [part]
Copies engine/ (film.js, index.html, assets, music) into series/<series>/ and engine/part/* into series/<series>/partN/,
then writes partN/plan.json from briefs/partN.json ("plan" key) if there is one. Existing files in the part are kept
(lines.json, voices, plan.json); the engine files are refreshed so every series runs the latest engine."""
import os, sys, json, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENG = os.path.join(ROOT, 'engine')

def series(s):
    d = os.path.join(ROOT, 'series', s)
    os.makedirs(d, exist_ok=True)
    for f in ('film.js', 'index.html'): shutil.copy(os.path.join(ENG, f), os.path.join(d, f))
    for sub in ('assets', 'music'):
        src = os.path.join(ENG, sub)
        for dp, _, fs in os.walk(src):
            out = os.path.join(d, sub, os.path.relpath(dp, src)); os.makedirs(out, exist_ok=True)
            for f in fs: shutil.copy(os.path.join(dp, f), os.path.join(out, f))
    os.makedirs(os.path.join(d, 'assets', 'bg'), exist_ok=True)
    return d

def part(s, n):
    d = series(s)
    p = os.path.join(d, f'part{n}'); os.makedirs(p, exist_ok=True)
    for f in os.listdir(os.path.join(ENG, 'part')): shutil.copy(os.path.join(ENG, 'part', f), os.path.join(p, f))
    b = os.path.join(d, 'briefs', f'part{n}.json')
    if os.path.exists(b):
        br = json.load(open(b))
        if br.get('plan'):
            json.dump(br['plan'], open(os.path.join(p, 'plan.json'), 'w'), indent=1, ensure_ascii=False)
    return p

if __name__ == '__main__':
    s = sys.argv[1]
    print(part(s, int(sys.argv[2])) if len(sys.argv) > 2 else series(s))
