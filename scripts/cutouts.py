"""Cut the figures out of a character sheet drawn on a plain light background.
cutouts(path) -> list of (PIL RGBA image, bbox) sorted left to right, top to bottom.
The background is found by flooding in from the edges over near-white pixels, so white inside a figure (eyes, a shirt)
stays opaque as long as it's enclosed by line art. Edges get a 1.5 px soft matte; specks and slivers are dropped."""
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

def cutouts(path, min_area=0.012, tol=28):
    im = Image.open(path).convert('RGB'); a = np.asarray(im).astype(int)
    bgc = np.median(np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]]), axis=0)
    near = (np.abs(a - bgc).max(2) < tol)
    lab, n = ndimage.label(near)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    bg = np.isin(lab, list(border))
    fg = ~bg
    fg = ndimage.binary_opening(fg, iterations=2); fg = ndimage.binary_fill_holes(fg)
    lab, n = ndimage.label(ndimage.binary_dilation(fg, iterations=3))   # join parts of one figure (separated hair strands, shoes)
    H, W = fg.shape; out = []
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        if sl is None: continue
        m = (lab[sl] == i) & fg[sl]
        if m.sum() < min_area * H * W: continue
        h, w = m.shape
        if h < 0.12 * H or w < 0.04 * W: continue
        alpha = Image.fromarray((m * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(1.2))
        crop = im.crop((sl[1].start, sl[0].start, sl[1].stop, sl[0].stop)).convert('RGBA'); crop.putalpha(alpha)
        out.append((crop, (sl[1].start, sl[0].start, sl[1].stop, sl[0].stop)))
    rows = sorted(out, key=lambda c: c[1][1])
    # group into rows by vertical overlap, then left to right
    res, cur, top = [], [], None
    for c in rows:
        if top is None or c[1][1] < top + 0.5 * (c[1][3] - c[1][1]): cur.append(c); top = top if top is not None else c[1][1]
        else: res += sorted(cur, key=lambda c: c[1][0]); cur, top = [c], c[1][1]
    res += sorted(cur, key=lambda c: c[1][0])
    return res

if __name__ == '__main__':
    import sys, os
    for p in sys.argv[2:]:
        for k, (c, b) in enumerate(cutouts(p)):
            c.save(os.path.join(sys.argv[1], f'{os.path.basename(p)[:-4]}_{k}.png')); print(p, k, b)
