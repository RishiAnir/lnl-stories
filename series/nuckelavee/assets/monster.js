// MONSTERS: one rig for every legend, built from a spec in story.json's cast (Rishi: "make the monsters look scarier",
// shown fully, not as a plain shadow). Mostly sunk in darkness, lit by a cold rim, with eyes that always glow.
//   "kappa": {"monster": true, "name": "Kappa", "body": "gaunt", "head": "beak", "extras": ["shell", "dish", "hair"],
//             "skin": "#3F5A3C", "eyes": "#E6FFD2", "tall": 1.0}
// body: gaunt (hunched, long clawed arms) | hulk (huge, heavy) | woman (tall thin figure in a long dress) | crawler (low, spider-limbed)
// head: beak | skull (antlered deer skull) | grin (too-wide mouth of teeth) | longhair (hair over the face, one eye) | hat (wide pale hat) | mask
// extras: shell, dish, hair, antlers, horns, tail, dress, slit (Kuchisake mouth scars)
// drawMonster(c, spec, {x, y, s, t, reach 0..1, lean, below: y of a water line it rises out of, dark 0..1, k alpha})
import { soft, limb, oval } from './soft.js';
import { mix, rgba } from './kit.js';
const TAU = Math.PI * 2;
let _L;

export function drawMonster(c0, M, o) {
  const W = c0.canvas.width, H = c0.canvas.height, t = o.t || 0, s = o.s ?? 1, reach = o.reach ?? 0, dark = o.dark ?? 0.55;
  if (!_L || _L.width !== W) _L = new OffscreenCanvas(W, H);
  const c = _L.getContext('2d'); c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, W, H); c.setTransform(c0.getTransform());
  const EYES = [], ex = new Set(M.extras || []), T = M.tall ?? 1;
  const skin = M.skin || '#3F4A3C', dk = mix(skin, '#05060A', 0.55), eyeC = M.eyes || '#E6FFD2';
  c.save();
  if (o.below != null) { c.beginPath(); c.rect(-1e4, -1e4, 2e4, o.below + 1e4); c.clip(); }
  c.translate(o.x, o.y); c.scale(o.flip ? -s : s, s); c.rotate(o.lean || 0);
  const br = Math.sin(t * 1.7) * 5;
  const body = M.body || 'gaunt';
  let head;   // where the head goes and how big: {x, y, r}
  if (body === 'woman') head = woman(c, M, ex, t, T, skin, reach, br);
  else if (body === 'hulk') head = hulk(c, M, ex, t, T, skin, dk, reach, br);
  else if (body === 'crawler') head = crawler(c, M, ex, t, skin, dk, reach, br);
  else head = gaunt(c, M, ex, t, T, skin, dk, reach, br);
  drawHead(c, M, ex, t, head, skin, dk, EYES);
  c.restore();
  // sink it into the dark, lit only by a cold rim from above
  c.setTransform(1, 0, 0, 1, 0, 0); c.globalCompositeOperation = 'source-atop';
  const g = c.createLinearGradient(0, o.y - 700 * s * T, 0, o.y);
  g.addColorStop(0, `rgba(6,10,12,${dark * 0.5})`); g.addColorStop(1, `rgba(4,6,8,${Math.min(0.95, dark * 1.5)})`);
  c.fillStyle = g; c.fillRect(0, 0, W, H); c.globalCompositeOperation = 'source-over';
  c0.save(); c0.setTransform(1, 0, 0, 1, 0, 0); c0.globalAlpha = o.k ?? 1; c0.drawImage(_L, 0, 0);
  const blink = ((t * 0.23 + (M.name || '').length * 0.1) % 1) > 0.97;
  for (const e of EYES) {   // the eyes stay lit whatever the shadow, unless under the water
    if (o.below != null && e.y > o.below) continue; if (blink) continue;
    const r = e.r; const gg = c0.createRadialGradient(e.x, e.y, 0, e.x, e.y, r * 2.2);
    gg.addColorStop(0, rgba(eyeC, 0.95)); gg.addColorStop(0.25, rgba(eyeC, 0.4)); gg.addColorStop(1, rgba(eyeC, 0));
    c0.fillStyle = gg; c0.beginPath(); c0.arc(e.x, e.y, r * 2.2, 0, TAU); c0.fill();
    c0.fillStyle = mix(eyeC, '#FFFFFF', 0.6); c0.beginPath(); c0.arc(e.x, e.y, Math.max(2, r * 0.22), 0, TAU); c0.fill();
  }
  c0.restore();
}

// ---------- bodies (each returns its head position) ----------
function claws(c, hx, hy, sx, r, col) {
  for (let f = -1; f <= 1; f++) { const fx = hx + sx * (30 + 10 * r) + f * 12, fy = hy + 34 - 40 * r + f * 10; c.lineCap = 'round'; c.strokeStyle = '#0E120E'; c.lineWidth = 6; c.beginPath(); c.moveTo(hx, hy); c.lineTo(fx, fy); c.stroke(); c.strokeStyle = '#D8D2C0'; c.lineWidth = 3; c.beginPath(); c.moveTo(fx, fy); c.lineTo(fx + sx * 10, fy + 12); c.stroke(); }
}
function longArms(c, ay, span, len, reach, skin, w = 10) {
  for (const sx of [-1, 1]) {
    const r = sx > 0 ? reach : reach * 0.6, ax = sx * span, ex = ax + sx * (60 + 70 * r) * len, ey = ay + (120 - 160 * r) * len, hx = ex + sx * (40 + 110 * r) * len, hy = ey + (110 - 170 * r) * len;
    limb(c, ax, ay, ex, ey, w, skin); limb(c, ex, ey, hx, hy, w * 0.8, skin); claws(c, hx, hy, sx, r, skin);
  }
}
function gaunt(c, M, ex, t, T, skin, dk, reach, br) {
  for (const sx of [-1, 1]) { limb(c, sx * 40, -170 * T, sx * 85, -90 * T, 13, dk); limb(c, sx * 85, -90 * T, sx * 60, -10, 11, dk); oval(c, sx * 72, -4, 46, 14, '#141C15'); }
  if (ex.has('shell')) { c.beginPath(); c.ellipse(-8, -260 * T + br, 120, 140, -0.15, 0, TAU); soft(c, '#4A3F2A', -120, -400, 100, -120, 1.4); c.strokeStyle = 'rgba(0,0,0,0.35)'; c.lineWidth = 6; for (let i = 0; i < 5; i++) { c.beginPath(); c.ellipse(-8, -260 * T + br, 110 - i * 20, 128 - i * 24, -0.15, Math.PI * 0.9, Math.PI * 1.9); c.stroke(); } }
  if (ex.has('dress')) { c.beginPath(); c.moveTo(-70, -330 * T + br); c.lineTo(70, -330 * T + br); c.lineTo(110, -10); c.lineTo(-110, -10); c.closePath(); soft(c, M.cloth || '#2A2A30', -110, -330 * T, 110, 0, 1.2); }
  c.beginPath(); c.ellipse(20, -240 * T + br, 78, 118 * T, -0.1, 0, TAU); soft(c, skin, -60, -360 * T, 100, -120, 1.5);
  c.strokeStyle = rgba(dk, 0.55); c.lineWidth = 4; for (let i = 0; i < 4; i++) { c.beginPath(); c.moveTo(-10, -300 * T + i * 28 + br); c.quadraticCurveTo(25, -290 * T + i * 28 + br, 60, -300 * T + i * 28 + br); c.stroke(); }   // ribs
  if (ex.has('tail')) { c.lineCap = 'round'; c.strokeStyle = skin; c.lineWidth = 18; c.beginPath(); c.moveTo(-40, -140); c.quadraticCurveTo(-160 + Math.sin(t) * 20, -60, -200, -180 + Math.sin(t * 1.3) * 30); c.stroke(); }
  longArms(c, -320 * T + br, 70, 1, reach, skin);
  return { x: 30, y: -420 * T + br, r: 72 };
}
function hulk(c, M, ex, t, T, skin, dk, reach, br) {
  for (const sx of [-1, 1]) { limb(c, sx * 70, -200 * T, sx * 80, -10, 30, dk); oval(c, sx * 84, -4, 60, 18, '#141414'); }
  c.beginPath(); c.ellipse(0, -330 * T + br, 190, 210 * T, 0, 0, TAU); soft(c, skin, -190, -540 * T, 190, -120, 1.6);
  if (ex.has('fur')) { c.strokeStyle = rgba(dk, 0.7); c.lineWidth = 5; for (let i = 0; i < 40; i++) { const a = i / 40 * TAU, x = Math.cos(a) * 180, y = -330 * T + Math.sin(a) * 200; c.beginPath(); c.moveTo(x, y); c.lineTo(x * 1.1, y + 20); c.stroke(); } }
  longArms(c, -450 * T + br, 160, 1.4, reach, skin, 24);
  return { x: 0, y: -560 * T + br, r: 80 };
}
function woman(c, M, ex, t, T, skin, reach, br) {   // tall, too thin, a long dress that hides the feet, arms too long
  const cloth = M.cloth || '#E8E6E0', sway = Math.sin(t * 0.8) * 6, top = -520 * T;
  c.beginPath(); c.moveTo(-40 + sway, top + 40); c.lineTo(40 + sway, top + 40); c.quadraticCurveTo(70, -200, 130, 0); c.lineTo(-130, 0); c.quadraticCurveTo(-70, -200, -40 + sway, top + 40); c.closePath(); soft(c, cloth, -130, top, 130, 0, 1.3);
  c.strokeStyle = rgba(mix(cloth, '#000000', 0.4), 0.5); c.lineWidth = 4; for (let i = -2; i <= 2; i++) { c.beginPath(); c.moveTo(i * 12 + sway, top + 80); c.quadraticCurveTo(i * 30, -200, i * 50, 0); c.stroke(); }
  for (const sx of [-1, 1]) { const r = sx > 0 ? reach : reach * 0.5, ax = sx * 40 + sway, ay = top + 70, hx = ax + sx * (30 + 160 * r), hy = ay + 330 - 260 * r; limb(c, ax, ay, (ax + hx) / 2 + sx * 10, (ay + hy) / 2, 9, cloth); limb(c, (ax + hx) / 2 + sx * 10, (ay + hy) / 2, hx, hy, 6, skin); for (let f = -1; f <= 1; f++) { c.strokeStyle = mix(skin, '#000000', 0.2); c.lineWidth = 4; c.lineCap = 'round'; c.beginPath(); c.moveTo(hx, hy); c.lineTo(hx + f * 8, hy + 34); c.stroke(); } }
  return { x: sway, y: top - 10 + br * 0.3, r: 54 };
}
function crawler(c, M, ex, t, skin, dk, reach, br) {   // low to the ground, limbs bent high like a spider's
  const lift = Math.sin(t * 3) * 6;
  for (let i = 0; i < (ex.has('spider') ? 4 : 2); i++) for (const sx of [-1, 1]) { const a = -60 + i * 40, kx = sx * (160 + i * 20), ky = -260 - i * 20 + (i % 2 ? lift : -lift); limb(c, sx * 40, a - 120, kx, ky, 10, dk); limb(c, kx, ky, sx * (230 + i * 30), -6, 8, dk); }
  c.beginPath(); c.ellipse(0, -150 + br, 150, 80, 0, 0, TAU); soft(c, skin, -150, -230, 150, -70, 1.5);
  return { x: 140, y: -210 + br, r: 60 };
}

// ---------- heads ----------
function drawHead(c, M, ex, t, h, skin, dk, EYES) {
  const { x: hx, y: hy, r } = h, head = M.head || 'beak';
  const eye = (x, y, er) => { c.fillStyle = '#080A08'; c.beginPath(); c.ellipse(x, y, er * 1.25, er, 0, 0, TAU); c.fill(); const p = c.getTransform().transformPoint(new DOMPoint(x, y)); EYES.push({ x: p.x, y: p.y, r: er * Math.hypot(c.getTransform().a, c.getTransform().b) }); };
  if (head === 'skull') {   // a bare deer skull with antlers (Wendigo)
    if (ex.has('antlers') || true) for (const sx of [-1, 1]) { c.lineCap = 'round'; c.strokeStyle = '#2A2420'; c.lineWidth = 12; c.beginPath(); c.moveTo(hx + sx * 30, hy - r * 0.7); c.quadraticCurveTo(hx + sx * 90, hy - r * 2.2, hx + sx * 60, hy - r * 3.4); c.stroke(); for (const [a, b, d] of [[0.4, 1.4, 60], [0.65, 2.2, 50], [0.85, 2.9, 40]]) { c.beginPath(); c.moveTo(hx + sx * (30 + 60 * a), hy - r * b); c.lineTo(hx + sx * (30 + 60 * a + d), hy - r * (b + 0.6)); c.stroke(); } }
    c.beginPath(); c.moveTo(hx - r * 0.8, hy - r * 0.5); c.quadraticCurveTo(hx, hy - r * 1.2, hx + r * 0.8, hy - r * 0.5); c.quadraticCurveTo(hx + r * 0.6, hy + r * 0.6, hx + r * 0.25, hy + r * 1.4); c.lineTo(hx - r * 0.25, hy + r * 1.4); c.quadraticCurveTo(hx - r * 0.6, hy + r * 0.6, hx - r * 0.8, hy - r * 0.5); c.closePath(); soft(c, '#D8D0BC', hx - r, hy - r, hx + r, hy + r * 1.4, 1.4);
    for (const sx of [-1, 1]) eye(hx + sx * r * 0.36, hy - r * 0.05, r * 0.2);
    c.fillStyle = '#16110E'; for (let i = -2; i <= 2; i++) { c.beginPath(); c.roundRect(hx + i * r * 0.11 - r * 0.04, hy + r * 1.05, r * 0.08, r * 0.24, 3); c.fill(); }
    return;
  }
  if (head === 'hat') {   // a wide pale hat over a long face (Hachishakusama)
    oval(c, hx, hy, r * 0.8, r, M.skinHead || '#D8D4CC', 1.3);
    c.fillStyle = '#121014'; c.beginPath(); c.ellipse(hx, hy - r * 0.15, r * 0.9, r * 0.75, 0, Math.PI, TAU); c.fill();
    c.beginPath(); c.ellipse(hx, hy - r * 0.75, r * 2.3, r * 0.45, 0, 0, TAU); soft(c, '#E6E2DA', hx - r * 2.3, hy - r, hx + r * 2.3, hy - r * 0.3, 1.2);
    c.beginPath(); c.ellipse(hx, hy - r * 1.05, r * 1.0, r * 0.6, 0, Math.PI, TAU); soft(c, '#E6E2DA', hx - r, hy - r * 1.6, hx + r, hy - r, 1.2);
    for (const sx of [-1, 1]) eye(hx + sx * r * 0.3, hy + r * 0.05, r * 0.11);
    c.strokeStyle = '#1A1012'; c.lineWidth = 4; c.beginPath(); c.moveTo(hx - r * 0.4, hy + r * 0.55); c.quadraticCurveTo(hx, hy + r * 0.75, hx + r * 0.4, hy + r * 0.55); c.stroke();
    return;
  }
  if (head === 'longhair') {   // hair hanging over the face; one eye shows through
    c.beginPath(); c.ellipse(hx, hy, r * 0.85, r, 0, 0, TAU); soft(c, M.skinHead || '#C8C8CC', hx - r, hy - r, hx + r, hy + r, 1.2);
    c.fillStyle = '#08080C'; c.beginPath(); c.moveTo(hx - r * 1.05, hy - r * 0.2); c.quadraticCurveTo(hx, hy - r * 1.5, hx + r * 1.05, hy - r * 0.2); c.lineTo(hx + r * 1.2, hy + r * 4.2); c.lineTo(hx + r * 0.25, hy + r * 4.6); c.lineTo(hx + r * 0.18, hy + r * 0.4); c.lineTo(hx - r * 0.05, hy + r * 0.2); c.lineTo(hx - r * 0.2, hy + r * 4.8); c.lineTo(hx - r * 1.2, hy + r * 4.4); c.closePath(); c.fill();
    eye(hx + r * 0.06, hy + r * 0.05, r * 0.13);
    if (ex.has('slit')) { c.strokeStyle = '#5A1014'; c.lineWidth = 5; c.beginPath(); c.moveTo(hx - r * 0.1, hy + r * 0.55); c.lineTo(hx + r * 0.7, hy + r * 0.3); c.stroke(); }
    return;
  }
  // round-headed monsters: beak, grin, mask
  c.beginPath(); c.ellipse(hx, hy, r, r * 1.08, 0, 0, TAU); soft(c, skin, hx - r, hy - r, hx + r * 0.7, hy + r, 1.6);
  if (ex.has('hair')) for (let i = 0; i < 16; i++) { const a = Math.PI * (1.05 + i / 16 * 0.9); c.strokeStyle = '#141A14'; c.lineWidth = 7; c.lineCap = 'round'; c.beginPath(); c.moveTo(hx + Math.cos(a) * r * 0.86, hy - r * 0.55 + Math.sin(a) * r * 0.28); c.lineTo(hx + Math.cos(a) * r * 1.08, hy - r * 0.14 + Math.sin(a) * r * 0.4 + (i % 3) * 14); c.stroke(); }
  if (ex.has('dish')) { c.beginPath(); c.ellipse(hx, hy - r * 0.86, r * 0.7, r * 0.18, 0, 0, TAU); soft(c, '#9DB2B8', hx - r * 0.7, hy - r, hx + r * 0.7, hy - r * 0.7); c.fillStyle = 'rgba(40,70,80,0.9)'; c.beginPath(); c.ellipse(hx, hy - r * 0.87, r * 0.56, r * 0.11, 0, 0, TAU); c.fill(); }
  if (ex.has('horns')) for (const sx of [-1, 1]) { c.beginPath(); c.moveTo(hx + sx * r * 0.5, hy - r * 0.7); c.quadraticCurveTo(hx + sx * r * 1.2, hy - r * 1.3, hx + sx * r * 0.9, hy - r * 2); c.lineTo(hx + sx * r * 0.3, hy - r * 0.85); c.closePath(); soft(c, '#2A2420', hx, hy - r * 2, hx + sx * r, hy - r * 0.7); }
  for (const sx of [-1, 1]) eye(hx + sx * r * 0.36, hy - r * 0.1, r * 0.21);
  if (head === 'beak') {   // a hooked horn-dark bill jutting past the face, a thin jaw hanging open, two fangs
    const open = 10 + 12 * Math.abs(Math.sin(t * 1.3)), bx = hx, by = hy + r * 0.08, q = r / 72;
    c.save(); c.translate(bx, by); c.scale(q, q);
    c.beginPath(); c.moveTo(-30, 4); c.quadraticCurveTo(20, -18, 70, 18); c.quadraticCurveTo(92, 34, 78, 66); c.quadraticCurveTo(68, 44, 44, 40); c.lineTo(-22, 34); c.closePath(); soft(c, '#5A5436', -30, -18, 90, 66, 1.8);
    c.strokeStyle = 'rgba(220,210,170,0.3)'; c.lineWidth = 3; c.beginPath(); c.moveTo(-20, 4); c.quadraticCurveTo(22, -10, 66, 20); c.stroke();
    c.fillStyle = '#0B0706'; c.beginPath(); c.moveTo(-22, 34); c.lineTo(44, 40); c.quadraticCurveTo(52, 48 + open * 0.6, 40, 44 + open); c.lineTo(-18, 38 + open * 0.6); c.closePath(); c.fill();
    c.fillStyle = '#D8D0B8'; for (const fx of [-6, 26]) { c.beginPath(); c.moveTo(fx, 36); c.lineTo(fx + 5, 50); c.lineTo(fx + 10, 37); c.fill(); }
    c.beginPath(); c.moveTo(-18, 38 + open * 0.6); c.lineTo(40, 44 + open); c.quadraticCurveTo(20, 56 + open, -16, 48 + open * 0.6); c.closePath(); soft(c, '#3E3A26', -18, 38, 40, 56 + open, 1.4);
    c.restore();
  } else if (head === 'grin' || head === 'mask') {   // a mouth far too wide, full of small teeth
    const w = r * 0.85, my = hy + r * 0.45, open = r * (0.12 + 0.06 * Math.abs(Math.sin(t * 1.1)));
    c.fillStyle = '#0B0607'; c.beginPath(); c.moveTo(hx - w, my - r * 0.1); c.quadraticCurveTo(hx, my + open * 2.2, hx + w, my - r * 0.1); c.quadraticCurveTo(hx, my + open * 0.6, hx - w, my - r * 0.1); c.fill();
    c.fillStyle = '#DCD4BE'; for (let i = 0; i < 14; i++) { const u = i / 13, x = hx - w * 0.92 + u * w * 1.84, y = my - r * 0.08 + Math.sin(u * Math.PI) * open * 0.9; c.beginPath(); c.moveTo(x - 4, y); c.lineTo(x, y + r * 0.1); c.lineTo(x + 4, y); c.fill(); }
  }
}
