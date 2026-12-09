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
            if os.path.basename(dp) == 'geo': continue   # map outlines: only the countries a story's map needs are copied (geo_for)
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
            geo_for(d, br['plan'])
    return p

def geo_for(d, plan):
    """Copy the outlines a plan's map cards need (the country, its neighbours, its regions) into the series."""
    cards = [sh['card'] for sh in plan.get('shots', []) if (sh.get('card') or {}).get('kind') == 'map']
    if not cards: return
    C = json.load(open(os.path.join(ENG, 'assets', 'geo', 'countries.json'))); R = json.load(open(os.path.join(ENG, 'assets', 'geo', 'regions.json')))
    bb = lambda r: (min(x for x, _ in r), min(y for _, y in r), max(x for x, _ in r), max(y for _, y in r))
    keepC, keepR = {}, {}
    for cd in cards:
        iso = cd.get('country'); lon, lat = cd.get('lon', 0), cd.get('lat', 0)
        if iso in C: lon, lat = (lambda b: ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2))(bb(max(C[iso]['rings'], key=len)))
        for k, g in C.items():
            b = bb(g['rings'][0])
            if k == iso or (b[2] > lon - 60 and b[0] < lon + 60 and b[3] > lat - 45 and b[1] < lat + 45): keepC[k] = g
        for k, g in R.items():
            if k.startswith(f'{iso}-'): keepR[k] = g
    os.makedirs(os.path.join(d, 'assets', 'geo'), exist_ok=True)
    json.dump(keepC, open(os.path.join(d, 'assets', 'geo', 'countries.json'), 'w'), separators=(',', ':'))
    json.dump(keepR, open(os.path.join(d, 'assets', 'geo', 'regions.json'), 'w'), separators=(',', ':'))

if __name__ == '__main__':
    s = sys.argv[1]
    print(part(s, int(sys.argv[2])) if len(sys.argv) > 2 else series(s))
