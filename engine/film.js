// STORY ENGINE: one film for every part of a series, driven by data.
//   ../story.json      title, cast (castFrom specs), backgrounds {key: prompt}, inserts {key: prompt}, ambience, grade
//   partN/plan.json    shots (one or more per line), chip, end card, reveal line
//   partN/lines.json   the narration lines (voice workflow);  partN/voices/timing.json  word times (voice.py --assemble)
// Painted backgrounds/inserts live in assets/bg/<key>.jpg (made by the gen-images step). Characters are the soft style
// (assets/soft.js), tinted toward each background's own colour so they sit in the painting.
import { W, H, clamp, lerp, seg, ss, eo, camera, blinkAt, vignette, rgba, glow, mix, hash } from './assets/kit.js';
import * as SO from './assets/soft.js';
import { drawSet } from './assets/sets.js';
import { drawMonster } from './assets/monster.js';
import * as LG from './assets/legend.js';
import { endCard, caption, TEXT, titleTop, timeChip, phoneScreen } from './assets/ui.js';

const LEAD = 0.5;
let TL, LINES, CAPS = {}, IDS = [];
const norm = s => s.toLowerCase().replace(/[^a-z0-9']/g, '');
const WEAK = new Set("a an the your my his her its our their this that these those of to in on at by for from into onto under over with without and but or nor so if as than then not no did does do is was were are be been am has have had will would can could should must just up out off down very".split(' '));
function build(timing, lines) {
  TL = {}; LINES = {}; IDS = lines.lines.map(l => l.id);
  for (const l of lines.lines) {
    LINES[l.id] = l;
    const T = timing.lines[l.id];
    TL[l.id] = { t0: LEAD + T.t0, t1: LEAD + T.t1, ws: T.words.map(([w, a, b]) => [w, LEAD + a, LEAD + b]) };
    const keys = new Set();
    for (const m of l.caption.matchAll(/\*\*(.+?)\*\*/g)) for (const k of m[1].split(/\s+/)) keys.add(norm(k));
    const raw = l.spoken.split(/\s+/).filter(Boolean);
    const groups = []; let g = [];
    raw.forEach((r, i) => {
      g.push(i);
      const ends = /[.,!?;:]["”]?$|["”]$/.test(r), next = raw[i + 1];
      const keyRun = next && keys.has(norm(r)) && keys.has(norm(next));
      // never leave a caption hanging on a small word ("HE DID NOT", "UP UNDER THE"): carry it into the next caption
      const weak = !ends && next && WEAK.has(norm(r))
        || !ends && g.length < 5 && next && /[.,!?;:]["”]?$/.test(next);   // or orphan one last word ("hand.") on its own
      if (g.length >= 4 && !weak || g.length >= 5 || !keyRun && !weak && (ends || g.length >= 3 || (g.length >= 2 && next && /^["“]/.test(next)))) { groups.push(g); g = []; }
    });
    if (g.length) groups.push(g);
    CAPS[l.id] = groups.map(gr => ({ a: gr[0], b: gr[gr.length - 1], words: gr.map(i => ({ w: raw[i].replace(/["“”]/g, '').replace(/[.,;:]+$/, ''), key: keys.has(norm(raw[i])) })) }));
  }
}
const W_ = (id, i) => TL[id].ws[Math.min(Math.max(0, i), TL[id].ws.length - 1)];
const w = (id, i) => W_(id, i)[1], L0 = id => TL[id].t0, L1 = id => TL[id].t1;
const wi = (id, str, from = 0) => { const tk = LINES[id].spoken.split(/\s+/).map(norm), n = norm(str); let k = tk.indexOf(n, from); if (k < 0) k = tk.findIndex((x, j) => j >= from && x.startsWith(n)); return k < 0 ? 0 : k; };
const ww = (id, str) => w(id, wi(id, str));
function capAt(t) {
  let cur = null;
  for (const id of IDS) {
    if (t < L0(id) - 0.05) break;
    for (const g of CAPS[id]) { const t0 = w(id, g.a) - 0.04; if (t >= t0) cur = { id, g, t0 }; }
  }
  if (!cur) return null;
  const nextIdx = IDS.indexOf(cur.id) + 1, end = nextIdx < IDS.length ? L0(IDS[nextIdx]) : L1(cur.id) + 0.6;
  if (t > end || t > L1(cur.id) + 1.2) return null;
  // each word knows whether it is being said now (lit) or already said
  const n = cur.g.words.length, ws = cur.g.words.map((wd, i) => { const a = w(cur.id, cur.g.a + i) - 0.03, b = i + 1 < n ? w(cur.id, cur.g.a + i + 1) - 0.03 : a + 0.45; return Object.assign({}, wd, { on: t >= a && t < b, said: t >= a }); });
  return { k: t - cur.t0, words: ws };
}
// is a quote being spoken in this line right now? (mouths move only then)
const quoteOn = (id, t) => { const sp = LINES[id].spoken; let k = 0, on = false; const tk = sp.split(/\s+/); for (let i = 0; i < tk.length; i++) { const q = (tk[i].match(/["“”]/g) || []).length; const open = on || /^["“]/.test(tk[i]); if (open && t >= w(id, i) - 0.05 && t <= W_(id, i)[2] + 0.12) return true; if (q % 2) on = !on; } return false; };
const talk = (t, on, rest = 'none') => on ? (Math.floor(t * 8) % 3 === 0 ? 'small' : 'o') : rest;

// ---------- images ----------
const IMG = {}, AVG = {};
// a background can be a code-drawn set (story.json "backgrounds": {"key": {"set": "river_bank", ...}}) instead of a painting
const setSpec = key => { const b = (STORY.backgrounds || {})[key] ?? (STORY.inserts || {})[key]; return b && typeof b === 'object' && b.set ? b : null; };
async function loadImg(key) {
  if (key in IMG) return IMG[key];
  const im = new Image(); im.src = new URL(`./assets/bg/${key}.jpg`, import.meta.url).href;
  try { await im.decode(); IMG[key] = im; const o = new OffscreenCanvas(1, 1).getContext('2d'); o.drawImage(im, 0, 0, 1, 1); const d = o.getImageData(0, 0, 1, 1).data; AVG[key] = '#' + [d[0], d[1], d[2]].map(v => v.toString(16).padStart(2, '0')).join(''); }
  catch (e) { IMG[key] = null; }
  return IMG[key];
}
// cover-fit an image, then a camera move: cam {z0, z1, fx, fy, x0, x1} (zoom from z0 to z1 across the shot, focus point, pan in px)
function drawImg(c, key, k, cam = {}, t = 0) {
  const im = IMG[key], spec = setSpec(key);
  const z = lerp(cam.z0 ?? cam.z ?? 1.04, cam.z1 ?? cam.z ?? 1.1, ss(k)), fx = cam.fx ?? 540, fy = cam.fy ?? 960, px = lerp(cam.x0 ?? 0, cam.x1 ?? 0, ss(k)), py = lerp(cam.y0 ?? 0, cam.y1 ?? 0, ss(k));
  c.save(); camera(c, z, fx, fy, px, py);
  if (spec) drawSet(c, Object.assign({}, spec, { _k: k }), t);
  else if (im) { const s = Math.max(W / im.width, H / im.height), iw = im.width * s, ih = im.height * s; c.drawImage(im, (W - iw) / 2, (H - ih) / 2, iw, ih); }
  else { const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#1E2436'); g.addColorStop(1, '#0B0E16'); c.fillStyle = g; c.fillRect(0, 0, W, H); }
  c.restore();
  return z;
}

// ---------- characters ----------
let CAST = {};
const MARKS = [];   // '!' / '?' pops over heads, drawn after the grade so they stay white
function drawMarks(c, t) {
  for (const mk of MARKS) {
    const k = clamp((t - mk.a) / 0.25); if (k <= 0) continue;
    const sc = eo(k) * (1 + 0.18 * Math.sin(k * Math.PI)), sz = Math.max(70, mk.r * 1.4);
    c.save(); c.translate(mk.x, mk.y); c.scale(sc, sc); c.font = `900 ${sz}px Inter`; c.textAlign = 'center'; c.textBaseline = 'alphabetic';
    c.lineJoin = 'round'; c.lineWidth = sz * 0.12; c.strokeStyle = '#101018'; c.strokeText(mk.ch, 0, 0); c.fillStyle = '#FFFFFF'; c.fillText(mk.ch, 0, 0); c.restore();
  }
  MARKS.length = 0;
}
const framed = (S, x, y, r, extra = {}) => { const s = r / (SO.SOFT.head * (S.headK || 1)), pose = Object.assign({ x, y: 0, s }, extra); pose.y = y - SO.faceOf(S, pose).y; return pose; };
const EXPR = {
  neutral: { brows: 0, mouth: 'none' }, calm: { brows: 0, mouth: 'none' },
  worried: { brows: -0.6, mouth: 'small' }, scared: { brows: -0.9, mouth: 'o' }, shocked: { brows: -0.4, mouth: 'o', blink: 0 },
  sad: { brows: -1.1, mouth: 'sad' }, crying: { brows: -1.1, mouth: 'sob', tears: 1 }, angry: { brows: 1, mouth: 'small' },
  smile: { brows: 0, mouth: 'meek' }, stern: { brows: 0.5, mouth: 'small' }, suspicious: { brows: 0.6, mouth: 'none' },
  creep: { brows: 0, mouth: 'none', creep: 1 },
};
const POSE = {
  stand: {}, sit: { legs: 'sit' },
  phone: { hold: 'phone', armL: [-0.15, -1.9] }, radio: { hold: 'radio', armL: [-0.15, -1.9] },
  hold: { armL: [-0.25, -1.55] }, point: { armR: [1.9, 0.1] }, handsup: { armL: [0.3, 3.05], armR: [0.3, 3.05] },
  reach: { armR: [1.3, 0.3] }, cover: { armL: [-0.2, -2.3], armR: [-0.2, -2.3] }, knock: { armR: [1.5, -1.0] },
};
function tears(c, f, t) { if (!f) return; for (const s of [-1, 1]) { const x = f.x + s * 0.36 * f.r, y0 = f.y + 0.2 * f.r; c.save(); c.fillStyle = 'rgba(190,220,255,0.75)'; c.beginPath(); c.ellipse(x, y0 + 0.18 * f.r, 0.05 * f.r, 0.2 * f.r, 0, 0, 7); c.fill(); const d = (t * 0.8 + (s > 0 ? 0.5 : 0)) % 1; c.beginPath(); c.ellipse(x + 2, y0 + (0.3 + d * 0.5) * f.r, 0.045 * f.r, 0.06 * f.r, 0, 0, 7); c.fill(); c.restore(); } }
function creepFace(c, f, k = 1, grin = 1, t = 0) {   // a face that has stopped being a face: grey skin, sunken sockets, pinprick eyes, a too-wide grin full of teeth
  if (!f || k <= 0) return;
  const r = f.r, ey = f.y + 0.04 * r, tw = Math.sin(t * 23) * Math.sin(t * 3.1) * 0.012 * r;   // a small twitch now and then
  c.save(); c.globalAlpha = clamp(k);
  // pallor and shadow pooled under the brow, painted only onto the figure
  c.globalCompositeOperation = 'source-atop';
  let g = c.createRadialGradient(f.x, f.y, 0.1 * r, f.x, f.y, 1.25 * r); g.addColorStop(0, 'rgba(150,160,150,0.35)'); g.addColorStop(1, 'rgba(20,24,22,0.55)'); c.fillStyle = g; c.fillRect(f.x - 1.4 * r, f.y - 1.4 * r, 2.8 * r, 2.8 * r);
  for (const sx of [-1, 1]) {   // the sockets: soft and deep, darker toward the nose
    const ex = f.x + sx * 0.36 * r; g = c.createRadialGradient(ex - sx * 0.04 * r, ey, 0, ex, ey, 0.34 * r);
    g.addColorStop(0, 'rgba(4,3,6,0.98)'); g.addColorStop(0.45, 'rgba(10,6,10,0.85)'); g.addColorStop(1, 'rgba(20,10,16,0)');
    c.fillStyle = g; c.beginPath(); c.ellipse(ex, ey, 0.34 * r, 0.3 * r, sx * 0.25, 0, 7); c.fill();
    c.fillStyle = 'rgba(4,3,6,0.97)'; c.beginPath(); c.ellipse(ex, ey, 0.19 * r, 0.17 * r, sx * 0.25, 0, 7); c.fill();
  }
  c.globalCompositeOperation = 'source-over';
  for (const sx of [-1, 1]) {   // pinprick eyes, slightly different sizes, a cold glint
    const ex = f.x + sx * 0.36 * r + tw, pr = (sx < 0 ? 0.03 : 0.024) * r;
    g = c.createRadialGradient(ex, ey, 0, ex, ey, pr * 4); g.addColorStop(0, 'rgba(230,235,220,0.5)'); g.addColorStop(1, 'rgba(230,235,220,0)');
    c.fillStyle = g; c.beginPath(); c.arc(ex, ey, pr * 4, 0, 7); c.fill();
    c.fillStyle = '#EEF0E4'; c.beginPath(); c.arc(ex, ey, pr, 0, 7); c.fill();
  }
  // the grin: corners pulled up past the cheeks, a wide crescent of gums and narrow uneven teeth
  const wd = lerp(0.45, 0.95, grin) * r, cy = f.my ?? f.y + 0.3 * r, up = lerp(0.04, 0.2, grin) * r;
  const L = [f.x - wd, cy - up], R = [f.x + wd + tw, cy - up], bU = lerp(0.12, 0.2, grin) * r, bL = lerp(0.2, 0.5, grin) * r;
  const curve = (b, u) => [lerp(L[0], R[0], u), lerp(L[1], R[1], u) + b * (1 - (2 * u - 1) ** 2)];
  const lip = () => { c.beginPath(); for (let i = 0; i <= 24; i++) c.lineTo(...curve(bU, i / 24)); for (let i = 24; i >= 0; i--) c.lineTo(...curve(bL, i / 24)); c.closePath(); };
  c.save(); lip(); c.shadowColor = 'rgba(0,0,0,0.7)'; c.shadowBlur = 0.08 * r; c.fillStyle = '#0E0406'; c.fill(); c.restore();
  c.save(); lip(); c.clip();
  c.fillStyle = '#5E1C20'; c.beginPath(); for (let i = 0; i <= 24; i++) c.lineTo(...curve(bU, i / 24)); for (let i = 24; i >= 0; i--) c.lineTo(...curve(bU + 0.07 * r, i / 24)); c.fill();   // upper gum
  c.beginPath(); for (let i = 0; i <= 24; i++) c.lineTo(...curve(bL - 0.05 * r, i / 24)); for (let i = 24; i >= 0; i--) c.lineTo(...curve(bL, i / 24)); c.fill();   // lower gum
  const n = Math.round(lerp(10, 18, grin));
  for (let i = 0; i < n; i++) {   // upper teeth hang down, lower teeth push up, shorter toward the corners
    const u0 = (i + 0.1) / n, u1 = (i + 0.9) / n, um = (u0 + u1) / 2, e = 1 - (2 * um - 1) ** 2, gap = bL - bU;
    const hU = (0.3 + 0.08 * Math.sin(i * 7.3)) * gap * (0.3 + 0.7 * e) + 0.03 * r, hL = (0.22 + 0.06 * Math.cos(i * 5.1)) * gap * (0.3 + 0.7 * e) + 0.02 * r;
    const [ax, ay] = curve(bU + 0.05 * r, u0), [bx, by] = curve(bU + 0.05 * r, u1), mx = (ax + bx) / 2, w = (bx - ax);
    let g2 = c.createLinearGradient(0, ay, 0, ay + hU); g2.addColorStop(0, '#D6CFB4'); g2.addColorStop(1, '#9E9378');
    c.fillStyle = g2; c.beginPath(); c.moveTo(ax, ay - 0.02 * r); c.lineTo(bx, by - 0.02 * r); c.lineTo(mx + w * 0.22, (ay + by) / 2 + hU); c.lineTo(mx - w * 0.22, (ay + by) / 2 + hU); c.closePath(); c.fill();
    const [cx_, cy_] = curve(bL - 0.04 * r, u0), [dx, dy] = curve(bL - 0.04 * r, u1);
    c.fillStyle = '#958B70'; c.beginPath(); c.moveTo(cx_, cy_ + 0.02 * r); c.lineTo(dx, dy + 0.02 * r); c.lineTo(mx + w * 0.22, (cy_ + dy) / 2 - hL); c.lineTo(mx - w * 0.22, (cy_ + dy) / 2 - hL); c.closePath(); c.fill();
  }
  c.restore();
  c.strokeStyle = 'rgba(8,4,6,0.9)'; c.lineWidth = 0.03 * r; c.lineJoin = 'round'; c.lineCap = 'round'; lip(); c.stroke();
  for (const [px, py, sx] of [[...L, -1], [...R, 1]]) { c.beginPath(); c.moveTo(px, py); c.quadraticCurveTo(px + sx * 0.08 * r, py - 0.12 * r, px + sx * 0.02 * r, py - 0.26 * r); c.lineWidth = 0.018 * r; c.strokeStyle = 'rgba(8,4,6,0.6)'; c.stroke(); }   // cheek creases from the stretched corners
  c.restore();
}
let _cv = null;
// one cast member. m: {who, x, y, size close|medium|wide|far, pose, expr, look:[x,y], face, hold, talk, back, walk:[x0,x1], tint}

// ---------- sprite characters (story.json has drawn cast sheets: assets/cast/index.json) ----------
let SPR = null;   // {who: {label: Image}}
let SPTS = {};    // {who: {label: {eyes:[[x0,y0,x1,y1],..], mouth:[..], skin:'#hex'}}}
const FACE_FOR = { neutral: 'neutral', calm: 'neutral', smile: 'neutral', worried: 'sad', scared: 'scared', shocked: 'scared', sad: 'sad', crying: 'sad', angry: 'angry', stern: 'angry', suspicious: 'angry', creep: 'neutral' };
async function loadSprites() {
  try {
    const idx = await fetch(new URL('./assets/cast/index.json', import.meta.url)).then(r => r.ok ? r.json() : null);
    if (!idx) return;
    SPR = {};
    for (const [who, labs] of Object.entries(idx)) if (labs._points) SPTS[who] = labs._points;
    await Promise.all(Object.entries(idx).flatMap(([who, labs]) => Object.entries(labs).filter(([lab]) => !lab.startsWith('_')).map(async ([lab, fn]) => {
      const im = new Image(); im.src = new URL(`./assets/cast/${who}/${fn}`, import.meta.url).href;
      try { await im.decode(); (SPR[who] = SPR[who] || {})[lab] = im;
        const P = SPTS[who] && SPTS[who][lab];
        if (P) {   // the skin colour just under the eyes, for painting eyelids over them
          const o = new OffscreenCanvas(im.width, im.height).getContext('2d'); o.drawImage(im, 0, 0);
          const e = P.eyes[0], d = o.getImageData(Math.round((e[0] + e[2]) / 2 * im.width), Math.round(Math.min(0.98, e[3] + (e[3] - e[1]) * 0.9) * im.height), 1, 1).data;
          P.skin = `rgb(${d[0]},${d[1]},${d[2]})`;
        }
      } catch (e) {}
    })));
  } catch (e) { SPR = null; }
}
function drawSprite(c, m, t, k, sh, tint) {
  const set = SPR[m.who]; if (!set) return false;
  const size = m.size || 'medium', seed = (m.who.length * 7 + m.who.charCodeAt(0)) % 17;
  let x = m.x ?? 540; if (Array.isArray(m.walk)) x = lerp(m.walk[0], m.walk[1], k);
  const walking = m.pose === 'walk' || m.walk;
  let im, flip = false;
  const FACE_LABS = ['neutral', 'talking', 'scared', 'sad', 'angry', 'eyes_closed'], faceShot = size === 'close' && FACE_LABS.some(l => set[l]);
  if (faceShot) {
    let lab = FACE_FOR[m.expr || 'neutral'] || 'neutral';
    const isTalk = m.talk === true || (m.talk === 'quote' && quoteOn(sh.line, t));
    const pts = SPTS[m.who] || {};
    if (!set[lab]) lab = set.neutral ? 'neutral' : (FACE_LABS.find(k => set[k] && pts[k]) || FACE_LABS.find(k => set[k]) || lab);
    if (isTalk && set.talking && !pts[lab] && (lab === 'neutral' || Math.floor(t * 5) % 2 === 0)) lab = 'talking';
    if (lab === 'neutral' && blinkAt(t, seed + 3) > 0.3 && set.eyes_closed && !pts[lab]) lab = 'eyes_closed';
    im = set[lab] || set.neutral || set.front;
    var FP = pts[lab] ? { P: pts[lab], blink: blinkAt(t, seed + 3), talk: isTalk && lab !== 'scared' && lab !== 'talking' ? 0.35 + 0.65 * Math.abs(Math.sin(t * 15 + Math.sin(t * 7))) : 0 } : null;
  } else {
    if (m.back) im = set.back; else if (walking) { im = set.side; if (Array.isArray(m.walk) && m.walk[1] < m.walk[0]) flip = true; }
    else im = (m.look && Math.abs(m.look[0]) > 0.3 && set.three_quarter) ? set.three_quarter : set.front;
    if (!walking && m.look && m.look[0] < -0.3 && im === set.three_quarter) flip = true;
    im = im || set.front;
  }
  if (!im) return false;
  // height on screen and where the feet (or the chest cut) sit
  const Hs = faceShot ? (m.h ?? 1250) : size === 'close' ? (m.h ?? 4200) : size === 'medium' ? (m.h ?? 2300) : size === 'wide' ? (m.h ?? 1150 * (m.s ?? 0.95)) : (m.h ?? 640 * (m.s ?? 0.5) * 1.1);
  const base = faceShot ? 2000 : size === 'close' ? 3900 : size === 'medium' ? 2560 : (m.y ?? (size === 'wide' ? 1760 : 1320));
  const breathe = 1 + 0.006 * Math.sin(t * 1.9 + seed), bob = walking ? Math.abs(Math.sin(t * 6.2)) * 14 : 0, shiver = (m.expr === 'scared' || m.expr === 'shocked') ? Math.sin(t * 40) * 1.5 : 0;
  // close-ups with known eye positions: scale by the distance between the eyes and put them at the same spot every time
  const FPp = (typeof FP !== 'undefined' && FP) ? FP.P : null;
  let ax = 0.5, ay = 1, ty = base - bob, sc = Hs / im.height;
  if (FPp) { const e = FPp.eyes, ex = ((e[0][0] + e[0][2]) - (e[1][0] + e[1][2])) / 2; sc = (m.eyes ?? 175) / Math.max(0.02, Math.abs(ex) * im.width); ax = (e[0][0] + e[0][2] + e[1][0] + e[1][2]) / 4; ay = (e[0][1] + e[0][3] + e[1][1] + e[1][3]) / 4; ty = (m.y ?? 720) - bob * 0.3; }
  const w = im.width * sc, h = im.height * sc * breathe;
  if (!_cv) _cv = new OffscreenCanvas(W, H);
  const o = _cv.getContext('2d'); o.setTransform(1, 0, 0, 1, 0, 0); o.clearRect(0, 0, W, H); o.setTransform(c.getTransform());
  o.save(); o.translate(x + shiver, ty); if (flip) o.scale(-1, 1);
  if (size === 'wide' || size === 'far') { o.save(); o.scale(1, 0.18); o.beginPath(); o.ellipse(0, 0, w * 0.38, w * 0.38, 0, 0, 7); o.fillStyle = 'rgba(0,0,0,0.35)'; o.fill(); o.restore(); }
  o.drawImage(im, -ax * w, -ay * h, w, h);
  if (FPp && ty + (1 - ay) * h < H + 40) {   // a bust that ends above the bottom of the frame: fade its cut edge out
    const y1 = (1 - ay) * h, y0 = y1 - h * 0.22, g = o.createLinearGradient(0, y0, 0, y1); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(0,0,0,1)');
    o.save(); o.globalCompositeOperation = 'destination-out'; o.fillStyle = g; o.fillRect(-ax * w - 10, y0, w + 20, y1 - y0 + 2); o.restore();
  }
  if (typeof FP !== 'undefined' && FP) {   // blinks and lip flaps painted over the drawn face
    const X = v => (v - ax) * w, Y = v => (v - ay) * h;
    if (m.expr === 'creep') {   // the thing wearing their face: paint the drawn mouth out, then the sunken eyes and the grin over it
      const E0 = FP.P.eyes[0], E1 = FP.P.eyes[1], ex0 = X((E0[0] + E0[2]) / 2), ex1 = X((E1[0] + E1[2]) / 2), eyY = Y((E0[1] + E0[3] + E1[1] + E1[3]) / 4);
      const r = Math.abs(ex1 - ex0) / 0.72, mth = FP.P.mouth;
      const dist = Math.abs(ex1 - ex0), my = Math.max(mth ? Y((mth[1] + mth[3]) / 2) : 0, eyY + 0.72 * dist) - 0.06 * r;   // the grin sits over the drawn mouth and swallows it
      creepFace(o, { x: (ex0 + ex1) / 2, y: eyY - 0.04 * r, r, my }, 1, m.grin ?? ss(k), t);
    } else if (FP.blink > 0.3) for (const e of FP.P.eyes) {
      const cx = X((e[0] + e[2]) / 2), cy = Y((e[1] + e[3]) / 2), rx = (e[2] - e[0]) * w * 0.62, ry = (e[3] - e[1]) * h * 0.75;
      o.beginPath(); o.ellipse(cx, cy, rx, ry, 0, 0, 7); o.fillStyle = FP.P.skin || '#E8C4A6'; o.fill();
      o.beginPath(); o.moveTo(cx - rx * 0.95, cy); o.quadraticCurveTo(cx, cy + ry * 0.55, cx + rx * 0.95, cy); o.lineWidth = Math.max(3, ry * 0.22); o.strokeStyle = '#1E1418'; o.lineCap = 'round'; o.stroke();
    }
    if (FP.talk > 0 && m.expr !== 'creep') {
      const mth = FP.P.mouth, cx = X((mth[0] + mth[2]) / 2), cy = Y((mth[1] + mth[3]) / 2), rx = (mth[2] - mth[0]) * w * 0.36, ry = (mth[3] - mth[1]) * h * 0.65 * FP.talk;
      o.beginPath(); o.ellipse(cx, cy + ry * 0.2, rx, Math.max(2, ry), 0, 0, 7); o.fillStyle = '#3A1418'; o.fill(); o.lineWidth = Math.max(2, rx * 0.08); o.strokeStyle = '#1E1014'; o.stroke();
      o.beginPath(); o.ellipse(cx, cy + ry * 0.2 + ry * 0.55, rx * 0.55, ry * 0.3, 0, 0, 7); o.fillStyle = '#A04050'; o.fill();
    }
  }
  o.restore();
  o.restore(); o.save();
  { // light from above: the lower part of the figure falls into shadow, like the inked backgrounds
    const top = ty - ay * h, bot = ty + (1 - ay) * h, g = o.createLinearGradient(0, top, 0, bot); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(0.45, 'rgba(0,0,0,0.05)'); g.addColorStop(1, `rgba(0,0,0,${STORY.shade ?? 0.42})`);
    o.globalCompositeOperation = 'source-atop'; o.fillStyle = g; o.fillRect(-2000, top, 5000, bot - top + 50); o.globalCompositeOperation = 'source-over';
  }
  o.restore();
  o.setTransform(1, 0, 0, 1, 0, 0);
  if (tint) { o.globalCompositeOperation = 'source-atop'; o.globalAlpha = sh.tintK ?? 0.16; o.fillStyle = tint; o.fillRect(0, 0, W, H); o.globalAlpha = 1; o.globalCompositeOperation = 'source-over'; }
  if (m.glow === 0) { o.globalCompositeOperation = 'source-atop'; o.globalAlpha = 0.85; o.fillStyle = '#050608'; o.fillRect(0, 0, W, H); o.globalAlpha = 1; o.globalCompositeOperation = 'source-over'; }   // a figure in the dark: a silhouette
  c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.drawImage(_cv, 0, 0); c.restore();
  return true;
}
function drawMember(c, m, t, k, sh, tint) {
  const MS = (STORY.cast || {})[m.who];
  if (MS && MS.monster) {   // the legend itself: its own rig, mostly in shadow, eyes lit
    const size = m.size || 'wide', x = Array.isArray(m.walk) ? lerp(m.walk[0], m.walk[1], k) : (m.x ?? 540);
    const at = { far: [1440, 0.5], wide: [1600, 0.9], medium: [1980, 1.5], close: [2500, 2.6] }[size] || [1600, 0.9];
    const reach = m.reach === 'in' ? ss(k) : m.reach === 'out' ? 1 - ss(k) : (m.reach ?? 0.2);
    const rise = m.rise ? ss(clamp(k / 0.6)) : 1, y = (m.y ?? at[0]) + (m.rise ? (1 - rise) * 500 * (m.s ?? at[1]) : 0);
    drawMonster(c, MS, { x, y, s: m.s ?? at[1], t, reach, lean: m.lean || 0, flip: !!m.flip, below: m.below, dark: m.dark ?? (size === 'close' ? 0.75 : 0.6), k: m.fade ? ss(clamp(k * 2)) : 1 });
    return;
  }
  if (SPR && SPR[m.who] && drawSprite(c, m, t, k, sh, tint)) return;
  const S = CAST[m.who]; if (!S) return;
  const e = EXPR[m.expr || 'neutral'] || EXPR.neutral, P = POSE[m.pose || 'stand'] || {};
  const seed = (m.who.length * 7 + m.who.charCodeAt(0)) % 17;
  let x = m.x ?? 540;
  const walking = m.pose === 'walk' || m.walk;
  if (Array.isArray(m.walk)) x = lerp(m.walk[0], m.walk[1], k);
  const base = { look: m.look || [0, 0], face: m.face || 0, blink: e.blink ?? blinkAt(t, seed + 3), brows: m.brows ?? e.brows, legs: 'stand', t, back: !!m.back };
  Object.assign(base, P);
  if (m.hold) { base.hold = m.hold; if (!P.armL) base.armL = [-0.25, -1.55]; }
  const isTalk = m.talk === true || (m.talk === 'quote' && quoteOn(sh.line, t));
  base.mouth = isTalk ? talk(t, true) : e.mouth;
  // walking from the front: feet lift in turn, arms hang straight and swing a little against the legs, the body bobs
  let bob = 0;
  if (walking) { const ph = t * 5.2, sw = Math.sin(ph); base.walk = ph; base.armL = [0.05 - sw * 0.08, -0.05 + Math.max(0, -sw) * 0.1]; base.armR = [0.05 + sw * 0.08, -0.05 + Math.max(0, sw) * 0.1]; base.rot = sw * 0.015; bob = Math.abs(Math.cos(ph)) * 7; }
  // scared or shocked with no other pose: hands snap up to the chin, elbows in, a small tremble
  const fear = (m.expr === 'scared' || m.expr === 'shocked' || m.expr === 'terrified') && (!m.pose || m.pose === 'stand' || m.pose === 'sit') && !walking && !m.hold;
  if (fear) { const a = m.at ? ww(sh.line, m.at) : sh.t0, q = clamp((t - a) / 0.2), tr = Math.sin(t * 34) * 0.04 * q;
    base.armL = [0.05 + 0.25 * q, -0.05 + 3.1 * q + tr]; base.armR = [0.05 + 0.25 * q, -0.05 + 3.1 * q - tr]; }
  // talking with empty hands: one hand rises a little in front and settles, in time with the words
  if (isTalk && (!m.pose || m.pose === 'stand' || m.pose === 'sit') && !walking && !m.hold && !fear) { const g = 0.5 + 0.5 * Math.sin(t * 2.6 + seed); base.armR = [0.1 + 0.03 * Math.sin(t * 2.6), 0.2 + 0.25 * g]; }
  if (m.legs) base.legs = m.legs;
  if (m.seatColor) base.seatColor = m.seatColor;
  let pose;
  const size = m.size || 'medium';
  if (size === 'close') pose = framed(S, x, m.y ?? 760, m.r ?? 235, base);
  else if (size === 'medium') pose = framed(S, x, m.y ?? 900, m.r ?? 118, base);
  else if (size === 'wide') pose = Object.assign(base, { x, y: (m.y ?? 1600) - bob, s: m.s ?? 0.9 });
  else pose = Object.assign(base, { x, y: (m.y ?? 1440) - bob * 0.5, s: m.s ?? 0.5 });
  // draw onto a layer, tint it toward the painting's colour, then lay it down
  if (!_cv) _cv = new OffscreenCanvas(W, H);
  const o = _cv.getContext('2d'); o.setTransform(1, 0, 0, 1, 0, 0); o.clearRect(0, 0, W, H); o.setTransform(c.getTransform());
  const n0 = SO.FACES.length; SO.person(o, S, pose); const f = SO.FACES[SO.FACES.length - 1];
  if (e.tears && f) tears(o, f, t);
  if (e.creep && f) { creepFace(o, f, 1, m.grin ?? ss(k), t); f.k = 0; }
  if (SO.FACES.length > n0 && f && f.k) f.k *= m.glow ?? 1;
  o.setTransform(1, 0, 0, 1, 0, 0);
  if (m.shadow ?? S.shadow) {   // a ghost or monster is only ever a shadow: a near-black figure with two pale eyes, edges lost in the dark
    if (f) f.k = 0;
    o.globalCompositeOperation = 'source-atop'; o.fillStyle = '#040508'; o.globalAlpha = 0.97; o.fillRect(0, 0, W, H); o.globalAlpha = 1;
    o.globalCompositeOperation = 'source-over';
    if (f && !m.back && m.eyes !== false) {
      const r = f.r, ey = f.y + 0.02 * r, on = 1 - (blinkAt(t, seed + 9) > 0.5 ? 1 : 0) * 0.9, ec = S.eyeColor;
      for (const sx of [-1, 1]) {
        const ex = f.x + sx * 0.32 * r, g = o.createRadialGradient(ex, ey, 0, ex, ey, 0.34 * r);
        g.addColorStop(0, rgba(ec, 0.55 * on)); g.addColorStop(1, rgba(ec, 0)); o.fillStyle = g; o.beginPath(); o.arc(ex, ey, 0.34 * r, 0, 7); o.fill();
        o.fillStyle = rgba(ec, on); o.beginPath(); o.ellipse(ex, ey, 0.075 * r, 0.05 * r * (0.3 + 0.7 * on), 0, 0, 7); o.fill();
      }
    }
    c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.filter = 'blur(1.5px)'; c.drawImage(_cv, 0, 0); c.filter = 'none'; c.restore();
    return;
  }
  if (m.mark && f) MARKS.push({ ch: m.mark, x: f.x, y: f.y - f.r * 2.1, r: f.r, a: m.markAt ? ww(sh.line, m.markAt) : (m.at ? ww(sh.line, m.at) : sh.t0 + 0.3) });
  if (tint) { o.globalCompositeOperation = 'source-atop'; o.globalAlpha = sh.tintK ?? 0.22; o.fillStyle = tint; o.fillRect(0, 0, W, H); o.globalAlpha = 1; o.globalCompositeOperation = 'source-over'; }
  c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.drawImage(_cv, 0, 0); c.restore();
}

// ---------- cards drawn over the picture ----------
function drawCard(c, cd, t, k) {
  const a = clamp(k * 4);
  if (cd.kind === 'phone') { c.save(); c.globalAlpha = a; c.fillStyle = 'rgba(5,7,12,0.55)'; c.fillRect(0, 0, W, H); c.restore(); c.save(); c.globalAlpha = a; c.translate(0, (1 - eo(clamp(k * 3))) * 120); phoneScreen(c, t, { time: cd.time || '9:14', ampm: cd.ampm || '', day: cd.day || 'Friday', bars: cd.bars ?? 0, notif: cd.notif || 0 }); c.restore(); return; }
  if (cd.kind === 'map') { c.save(); c.globalAlpha = a; LG.mapCard(c, cd, t, clamp((t - (cd._t0 ?? 0)) / Math.max(1, cd._dur ?? 3.5))); c.restore(); return; }
  if (cd.kind === 'legend' && STORY.format === 'legend' || cd.kind === 'file') { c.save(); c.globalAlpha = a; LG.fileCard(c, cd, t, clamp((t - (cd._t0 ?? 0)) / Math.max(1, cd._dur ?? 3.5)), (STORY.cast || {})[cd.monster] || Object.values(STORY.cast || {}).find(v => v.monster)); c.restore(); return; }
  if (cd.kind === 'legend') {   // the legend's file card: name, where the story comes from, a dread meter, two or three facts
    c.save(); c.globalAlpha = a; c.fillStyle = 'rgba(4,5,9,0.62)'; c.fillRect(0, 0, W, H);
    c.translate(0, (1 - eo(clamp(k * 2.5))) * 60);
    const nm = (cd.name || '').toUpperCase(); let fs = 132; c.font = `400 ${fs}px "Archivo Black"`;
    while (c.measureText(nm).width > 940 && fs > 60) { fs -= 4; c.font = `400 ${fs}px "Archivo Black"`; }
    c.textAlign = 'center'; c.textBaseline = 'alphabetic'; c.shadowColor = 'rgba(0,0,0,0.7)'; c.shadowBlur = 20;
    c.fillStyle = '#F4F1EA'; c.fillText(nm, 540, 470);
    c.shadowBlur = 0; c.font = '700 34px "Plex Mono"'; c.fillStyle = '#E2403A'; c.fillText(`[ ${(cd.origin || '').toUpperCase()} ]`, 540, 540);
    const bars = 14, lvl = Math.round((cd.dread ?? 0.85) * bars), bk = clamp((k - 0.15) * 3);
    c.font = '600 24px "Plex Mono"'; c.fillStyle = 'rgba(233,237,241,0.7)'; c.fillText('DREAD LEVEL', 540, 600);
    for (let i = 0; i < bars; i++) { const on = i < lvl * bk; c.fillStyle = on ? (i < 5 ? '#59C06A' : i < 10 ? '#F2C230' : '#E2403A') : 'rgba(255,255,255,0.14)'; c.fillRect(540 - bars * 26 + i * 52, 622, 42, 22); }
    (cd.facts || []).slice(0, 3).forEach((fct, i) => {
      const fk = clamp((k - 0.35 - i * 0.18) * 4); if (fk <= 0) return; c.globalAlpha = a * fk;
      const [lab, val] = String(fct).includes(':') ? String(fct).split(/:(.*)/s) : ['', String(fct)];
      c.textAlign = 'left'; c.font = '700 30px "Plex Mono"'; c.fillStyle = 'rgba(233,237,241,0.6)'; c.fillText(lab.toUpperCase().trim(), 120, 1420 + i * 70);
      c.font = '700 34px "Plex Mono"'; c.fillStyle = '#F4F1EA'; c.fillText(val.toUpperCase().trim(), lab ? 330 : 120, 1420 + i * 70);
    });
    c.restore(); return;
  }
  if (cd.kind === 'checkout') {   // a library checkout card: dates stamped down the left, borrowers on the right, the last row picked out
    c.save(); c.globalAlpha = a; c.fillStyle = 'rgba(5,7,12,0.5)'; c.fillRect(0, 0, W, H);
    c.translate(540, 900); c.rotate(-0.04); c.translate(-330, -470);
    SO.blob(c, 0, 0, 660, 940, 10, '#EFE6CB', 0.5);
    c.font = '400 40px "Archivo Black"'; c.fillStyle = '#3A3A44'; c.textAlign = 'center'; c.fillText(cd.title || 'MERIDIAN PUBLIC LIBRARY', 330, 80);
    c.fillStyle = 'rgba(70,80,120,0.6)'; c.fillRect(30, 120, 600, 3); c.fillRect(250, 120, 3, 780);
    c.font = '600 26px "Plex Mono"'; c.textAlign = 'left'; c.fillStyle = '#5A5A66'; c.fillText('DATE DUE', 50, 160); c.fillText("BORROWER'S NAME", 280, 160);
    const rows = cd.rows || [];
    rows.forEach((r, i) => {
      const y = 230 + i * 80, last = i === rows.length - 1, rk = clamp((k - 0.15 - i * 0.12) * 4);
      c.fillStyle = 'rgba(70,80,120,0.35)'; c.fillRect(30, y + 26, 600, 2);
      c.globalAlpha = a * rk;
      c.font = '700 30px "Plex Mono"'; c.fillStyle = last ? '#C23A30' : '#4A4A8A'; c.fillText(r[0], 50, y);
      if (r[1].startsWith('~')) { c.save(); c.strokeStyle = '#1E2236'; c.lineWidth = 5; c.lineCap = 'round'; c.beginPath(); for (let q = 0; q <= 60; q++) { const xx = 290 + q * 5, yy = y - 12 + Math.sin(q * 0.9) * 14 * (1 - Math.abs(q - 30) / 40) + (q > 40 ? -(q - 40) * 0.6 : 0); q ? c.lineTo(xx, yy) : c.moveTo(xx, yy); } c.stroke(); c.restore(); }
      else { c.font = '600 46px Caveat'; c.fillStyle = last ? '#1E2236' : '#3A3F60'; c.fillText(r[1], 280, y + 4); }
      if (last && cd.hi) { c.fillStyle = 'rgba(255,214,60,0.35)'; c.fillRect(270, y - 40, 340, 56); }
      c.globalAlpha = a;
    });
    c.restore(); return;
  }
  if (cd.kind === 'page') {   // a handwritten notebook / logbook page; lines: [{text, hard}] — hard lines are pressed in, dark, slightly torn
    c.save(); c.globalAlpha = a; c.fillStyle = 'rgba(5,7,12,0.5)'; c.fillRect(0, 0, W, H);
    c.translate(540, 900); c.rotate(-0.03); c.translate(-400, -520);
    SO.blob(c, 0, 0, 800, 1040, 6, '#EEE8D6', 0.4);
    for (let i = 0; i < 18; i++) { c.fillStyle = 'rgba(90,120,180,0.3)'; c.fillRect(0, 120 + i * 52, 800, 2); }
    c.fillStyle = 'rgba(200,70,60,0.4)'; c.fillRect(90, 0, 3, 1040);
    c.font = '600 30px "Plex Mono"'; c.fillStyle = '#555'; c.textAlign = 'left'; if (cd.head) c.fillText(cd.head, 110, 80);
    (cd.lines || []).forEach((L, i) => {
      const lk = clamp((k - 0.1 - i * 0.15) * 4); c.globalAlpha = a * lk;
      const y = 160 + i * 104;
      c.font = L.hard ? '700 66px Caveat' : '600 48px Caveat'; c.fillStyle = L.hard ? '#14141C' : '#2A3552';
      c.save(); if (L.hard) { c.translate(110, y + 40); c.rotate(-0.02); c.fillText(L.text, 0, 0); c.fillStyle = 'rgba(20,20,28,0.2)'; c.fillText(L.text, 2, 2); } else c.fillText(L.text, 110, y + 30); c.restore();
      c.globalAlpha = a;
    });
    c.restore(); return;
  }
  if (cd.kind === 'radio') {   // who is on the radio: a small channel chip at the top with the speaker's name and a level meter
    c.save(); c.globalAlpha = a; const x = 120, y = 300, wd = 840;
    c.fillStyle = 'rgba(10,12,18,0.78)'; c.beginPath(); c.roundRect(x, y, wd, 130, 22); c.fill();
    c.fillStyle = cd.color || '#7FD0A0'; c.font = '700 26px "Plex Mono"'; c.textAlign = 'left'; c.fillText(cd.channel || 'CH 4 · DISPATCH', x + 34, y + 48);
    c.fillStyle = '#F2F2F6'; c.font = '700 44px Inter'; c.fillText(cd.who || 'UNKNOWN', x + 34, y + 102);
    for (let i = 0; i < 14; i++) { const h = 10 + Math.abs(Math.sin(t * 13 + i * 1.7)) * 46 * (cd.live === false ? 0.1 : 1); c.fillStyle = cd.color || '#7FD0A0'; c.fillRect(x + wd - 330 + i * 21, y + 92 - h, 12, h); }
    c.restore(); return;
  }
  if (cd.kind === 'text') {   // a text message
    c.save(); c.globalAlpha = a; c.translate(0, (1 - eo(clamp(k * 3))) * 100); const x = 110, y = 300;
    c.fillStyle = 'rgba(243,245,248,0.96)'; c.beginPath(); c.roundRect(x, y, 860, 220, 40); c.fill();
    c.fillStyle = '#1E2633'; c.font = '700 36px Inter'; c.textAlign = 'left'; c.fillText(cd.from || 'Unknown', x + 50, y + 70);
    c.font = '600 38px Inter'; c.fillText(cd.text || '', x + 50, y + 150, 760); c.restore(); return;
  }
}

// ---------- effects ----------
function fx(c, t, list, k, sh) {
  for (const f of list || []) {
    const n = typeof f === 'string' ? f : f.type;
    if (n === 'rain' || n === 'sleet') { c.save(); c.strokeStyle = n === 'sleet' ? 'rgba(220,235,255,0.45)' : 'rgba(200,215,240,0.3)'; c.lineWidth = 2; for (let i = 0; i < 140; i++) { const x = (hash(i) * W + t * 120) % W, y = (hash(i + 99) * H + t * 1500) % H; c.beginPath(); c.moveTo(x, y); c.lineTo(x - 10, y + 44); c.stroke(); } c.restore(); }
    if (n === 'snow') { c.save(); c.fillStyle = 'rgba(240,245,255,0.8)'; for (let i = 0; i < 120; i++) { const x = (hash(i) * W + Math.sin(t + i) * 30) % W, y = (hash(i + 7) * H + t * 90) % H; c.beginPath(); c.arc(x, y, 2 + hash(i + 3) * 3, 0, 7); c.fill(); } c.restore(); }
    if (n === 'flicker') { const on = (Math.sin(t * 37) + Math.sin(t * 23.7)) > 1.1; if (on) { c.fillStyle = 'rgba(0,0,0,0.55)'; c.fillRect(0, 0, W, H); } }
    if (n === 'blackout') { const at = f.at ? ww(sh.line, f.at) : sh.t0; if (t > at) { c.fillStyle = `rgba(0,0,0,${0.9 * clamp((t - at) / 0.08)})`; c.fillRect(0, 0, W, H); } }
    if (n === 'lightning') { const p = (t * 0.37 + 0.2) % 1; if (p < 0.04 || (p > 0.07 && p < 0.09)) { c.fillStyle = 'rgba(225,235,255,0.55)'; c.fillRect(0, 0, W, H); } }
    if (n === 'blink') { const on = Math.floor(t * 1.6) % 2 === 0, at = f.at ? ww(sh.line, f.at) : sh.t0, off = f.off ? ww(sh.line, f.off) : 1e9; if (on && t > at && t < off) { SO.lightPool(c, f.x ?? 700, f.y ?? 900, f.r ?? 60, '#FFF2C0', 0.95); SO.lightPool(c, f.x ?? 700, f.y ?? 900, (f.r ?? 60) * 4, '#FFF2C0', 0.25); } }
    if (n === 'glowAt') SO.lightPool(c, f.x, f.y, f.r || 400, f.c || '#FFD58A', f.a ?? 0.35);
    if (n === 'dark') { c.fillStyle = `rgba(3,4,8,${f.k ?? 0.4})`; c.fillRect(0, 0, W, H); }
  }
}
function grade(c, g, t, sh) {
  if (g === 'none') return;
  if (g === 'night') SO.nightGrade(c, { tint: '#9AA4D0', k: 0.55 });
  if (g === 'warm') { SO.nightGrade(c, { tint: '#E8C9A8', k: 0.35 }); SO.lightPool(c, 540, 500, 1000, '#FFD9A0', 0.15); }
  if (g === 'dusk') { SO.nightGrade(c, { tint: '#D8B0B8', k: 0.35 }); }
  if (g === 'emergency') { SO.nightGrade(c, { tint: '#8A4A5A', k: 0.85 }); c.save(); c.globalCompositeOperation = 'screen'; const gr = c.createLinearGradient(0, H, 0, H * 0.55); gr.addColorStop(0, 'rgba(255,40,40,0.35)'); gr.addColorStop(1, 'rgba(255,40,40,0)'); c.fillStyle = gr; c.fillRect(0, 0, W, H); c.restore(); }
  if (g === 'lantern') { SO.nightGrade(c, { tint: '#8890B8', k: 0.6 }); SO.lightPool(c, sh.lx ?? 540, sh.ly ?? 1100, 900, '#FFC878', 0.22); }
  if (g === 'dawn') { SO.nightGrade(c, { tint: '#E8C2B8', k: 0.4 }); SO.lightPool(c, 540, 200, 1100, '#FFD9B8', 0.25); }
}

// ---------- shots ----------
let STORY, PLAN, S = [];
function shots() {
  S = [];
  const p = PLAN.shots;
  p.forEach((sh, i) => {
    let t0 = sh.at ? ww(sh.line, sh.at) - 0.08 : L0(sh.line) - 0.1;
    if (i === 0) t0 = 0;
    S.push(Object.assign({}, sh, { t0, name: sh.name || `s${i + 1}` }));
  });
  for (let i = 0; i < S.length; i++) {
    const last = S[S.length - 1].line;
    S[i].t1 = i + 1 < S.length ? S[i + 1].t0 : L1(last) + (PLAN.tail ?? 2.2);
  }
  // the end card
  const endT = L1(IDS[IDS.length - 1]) + (PLAN.tail ?? 2.2);
  S.push({ name: 'endcard', t0: endT, t1: endT + 6, end: 1 });
  return endT;
}
function drawShot(c, sh, t) {
  const k = clamp((t - sh.t0) / Math.max(0.5, sh.t1 - sh.t0));
  const key = sh.insert || sh.bg;
  drawImg(c, key, k, sh.cam || (sh.insert ? { z0: 1.02, z1: 1.12 } : {}), t);
  const tint = sh.tint ?? (AVG[key] ? mix(AVG[key], '#000000', 0.15) : null);
  const zc = sh.castCam;   // cast can share the background's push: {z0,z1,fx,fy}
  c.save(); if (zc) camera(c, lerp(zc.z0 ?? 1, zc.z1 ?? 1, ss(k)), zc.fx ?? 540, zc.fy ?? 960);
  for (const m of sh.cast || []) drawMember(c, m, t, k, sh, tint);
  c.restore();
  fx(c, t, sh.fx, k, sh);
  if (sh.shake) { /* applied in render */ }
}

export async function init(ctx, q = new URLSearchParams()) {
  const NOSUB = q.get('nosub') === '1';
  const part = q.get('part') || '1';
  const base = new URL(`./part${part}/`, import.meta.url);
  const [timing, lines, plan, story] = await Promise.all([new URL('voices/timing.json', base), new URL('lines.json', base), new URL('plan.json', base), new URL('./story.json', import.meta.url)].map(u => fetch(u).then(r => r.json())));
  STORY = story; PLAN = plan;
  build(timing, lines);
  CAST = {}; for (const [id, d] of Object.entries(story.cast)) if (!d.monster) CAST[id] = SO.castFrom(id, d);
  const keys = new Set(); for (const sh of plan.shots) { if (sh.bg) keys.add(sh.bg); if (sh.insert) keys.add(sh.insert); }
  await Promise.all([...keys].filter(k => !setSpec(k)).map(loadImg));
  await loadSprites();
  if (plan.shots.some(sh => sh.card && sh.card.kind === 'map')) await LG.loadGeo(new URL('./assets/', import.meta.url));
  const endT = shots();
  for (let i = 0; i < S.length; i++) if (S[i].flashback) { let j = i; while (j + 1 < S.length && S[j + 1].flashback) j++; for (let q = i; q <= j; q++) { S[q].fb0 = S[i].t0; S[q].fb1 = S[j].t1; } i = j; }
  TEXT.end = [plan.end?.title || `PART ${+part + 1}`, plan.end?.hook || '', plan.end?.sub || "Follow so you don't miss it"];
  window.DUR = Math.round((endT + 0.7 + 4.67) * 30) / 30;
  // ---- sound events for mix.py ----
  const ev = [{ t: LEAD, type: 'vo', file: 'voices/narration.wav' }];
  for (const id of IDS) ev.push({ t: L0(id), type: 'line', id, t1: L1(id) });
  for (const sh of S) {
    ev.push({ t: sh.t0, type: 'cut', name: sh.name });
    for (const s of sh.sfx || []) { const o = typeof s === 'string' ? { type: s } : Object.assign({}, s); o.t = o.at ? ww(sh.line, o.at) + (o.dt || 0) : sh.t0 + 0.1 + (o.dt || 0); delete o.at; delete o.dt; if (o.dur) { o.t1 = o.t + o.dur; delete o.dur; } ev.push(o); }
    if (sh.tense) ev.push({ t: sh.t0, t1: sh.t1, type: 'tense' });
  }
  if (plan.reveal) ev.push({ t: L0(plan.reveal), type: 'reveal' });
  ev.push({ t: endT, type: 'silence' }, { t: endT + 0.7, type: 'hit', final: /THE END/i.test(TEXT.end[0]) });
  window.EV = ev.sort((a, b) => a.t - b.t);
  window.CUES = IDS.map(id => ({ t0: L0(id), t1: L1(id) + 0.2, text: LINES[id].spoken }));
  const partLabel = plan.label || `PART ${part}`;
  window.render = t => {
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1; ctx.filter = 'none';
    let i = S.length - 1; while (i > 0 && S[i].t0 > t) i--;
    const sh = S[i];
    ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
    SO.FACES.length = 0; MARKS.length = 0;
    if (sh.end) { endCard(ctx, seg(t - sh.t0, 0.7, 1.3), t - sh.t0); return; }
    ctx.save();
    if (sh.shake) { const a = sh.shake.at ? ww(sh.line, sh.shake.at) : sh.t0, e = t > a ? Math.exp(-(t - a) * 5) : 0; ctx.translate(Math.sin(t * 70) * 14 * e, Math.cos(t * 53) * 8 * e); }
    const k_ = clamp((t - sh.t0) / Math.max(0.5, sh.t1 - sh.t0));
    const MON = Object.values(STORY.cast || {}).find(v => v.monster);
    const scene = o => {   // the shot itself, seen through the monster's eyes if it's a POV shot
      if (sh.pov === 'water') LG.povUnder(o, t, k_, oo => drawShot(oo, sh, t)); else drawShot(o, sh, t);
      if (sh.pov) { LG.povArms(o, t, k_, MON); LG.povVignette(o, k_); }
    };
    if (sh.flashback) LG.flashback(ctx, (t - (sh.fb0 ?? sh.t0)) / Math.max(1, (sh.fb1 ?? sh.t1) - (sh.fb0 ?? sh.t0)), typeof sh.flashback === 'object' ? sh.flashback.date : (typeof sh.flashback === 'string' ? sh.flashback : ''), scene);
    else scene(ctx);
    ctx.restore();
    grade(ctx, sh.flashback ? 'none' : (sh.grade || STORY.grade || 'night'), t, sh);
    if (!SPR) SO.faceGlow(ctx, [], sh.glowK ?? 0.6); else SO.FACES.length = 0; glow(ctx, 0.35); SO.grain(ctx, 0.045); vignette(ctx, 0.4);
    drawMarks(ctx, t);
    if (sh.card) { const a = sh.card.at ? ww(sh.line, sh.card.at) - 0.1 : sh.t0; sh.card._t0 = a; sh.card._dur = sh.t1 - a; if (t >= a) drawCard(ctx, sh.card, t, (t - a) / 1.2); }
    if (i === 0) titleTop(ctx, STORY.title, partLabel, clamp(1 - seg(t, L1(IDS[0]) - 0.3, L1(IDS[0]) + 0.2)));
    if (sh.chip) timeChip(ctx, t, Object.assign({ y: i === 0 ? 360 : 330, k: i === 0 ? 1 : ss(seg(t, sh.t0, sh.t0 + 0.3)) }, sh.chip));
    const cp = NOSUB ? null : capAt(t); if (cp) caption(ctx, cp.words, cp.k);
  };
  window.TEXTS = t => { window.render(t); return []; };
}
