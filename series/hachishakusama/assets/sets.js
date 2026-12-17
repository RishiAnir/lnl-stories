// SETS: backgrounds drawn in code in the soft "Night Train" look (Rishi approved, Dec 9 2026): simple rounded shapes,
// gradient shading, distant layers out of focus, warm lights that bloom, a cool haze. Image generators can't match
// the characters' style, so every place a story needs is built here and picked by name in story.json:
//   "backgrounds": {"<key>": {"set": "river_bank", "time": "night", "snow": true, "region": "japan", "house": true}}
// set(c, spec, t) draws the full 1080x1920 frame. People stand with their feet around y 1560.
import { soft, blob, oval } from './soft.js';
import { mix, rgba, rng } from './kit.js';
const W = 1080, H = 1920, TAU = Math.PI * 2;
export const GROUND = 1460;   // where the near ground starts in outdoor sets

const TIMES = {
  night: { sky: ['#0A0F22', '#1A2650', '#2B3A66'], far: '#1A2344', mid: '#141B34', ground: '#1C2236', glow: '#FFC070', moon: 1, stars: 1, haze: '#7888C8' },
  dusk: { sky: ['#1E1838', '#6A3E5E', '#D07A5A'], far: '#3A2A44', mid: '#2A2036', ground: '#2A2230', glow: '#FFC070', moon: 0, stars: 0.3, haze: '#C08080' },
  day: { sky: ['#5A6A86', '#8D9BB4', '#B8C2D2'], far: '#6A7690', mid: '#56607A', ground: '#4A5262', glow: '#FFE0A8', moon: 0, stars: 0, haze: '#C8D0DC' },
};
const T = s => TIMES[s.time] || TIMES.night;

// ---------- helpers ----------
function layer(c, blur, draw) {   // a depth layer drawn off to the side and laid down out of focus
  const L = new OffscreenCanvas(W, H), o = L.getContext('2d'); o.setTransform(c.getTransform()); draw(o);
  c.save(); c.setTransform(1, 0, 0, 1, 0, 0); if (blur) c.filter = `blur(${blur}px)`; c.drawImage(L, 0, 0); c.restore();
}
export function bloom(c, x, y, r, col, a = 0.5) {
  const g = c.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, rgba(col, a)); g.addColorStop(1, rgba(col, 0));
  c.save(); c.globalCompositeOperation = 'screen'; c.fillStyle = g; c.fillRect(x - r, y - r, 2 * r, 2 * r); c.restore();
}
function sky(c, s, t) {
  const p = T(s), g = c.createLinearGradient(0, 0, 0, 1300); g.addColorStop(0, p.sky[0]); g.addColorStop(0.55, p.sky[1]); g.addColorStop(1, p.sky[2]);
  c.fillStyle = g; c.fillRect(0, 0, W, H);
  if (p.stars) { const r = rng(11); c.fillStyle = '#E8ECFF'; for (let i = 0; i < 80; i++) { c.globalAlpha = p.stars * (0.25 + 0.5 * Math.abs(Math.sin(t * 0.6 + i * 1.7))); c.beginPath(); c.arc(r() * W, r() * 760, 1.3 + r() * 1.4, 0, TAU); c.fill(); } c.globalAlpha = 1; }
  if (p.moon && s.moon !== false) { oval(c, 820, 300, 52, 52, '#E6EAF6', 0.4); bloom(c, 820, 300, 260, '#B4C2F0', 0.35); }
}
function hills(c, s, y = 900) {
  const p = T(s);
  layer(c, 10, o => {
    o.beginPath(); o.moveTo(0, y + 40); o.quadraticCurveTo(260, y - 180, 520, y - 20); o.quadraticCurveTo(780, y - 200, 1080, y - 40); o.lineTo(1080, y + 400); o.lineTo(0, y + 400); o.closePath(); soft(o, p.far, 0, y - 200, 1080, y + 400, 0.8);
    o.beginPath(); o.moveTo(0, y + 130); o.quadraticCurveTo(320, y, 640, y + 110); o.quadraticCurveTo(880, y + 30, 1080, y + 90); o.lineTo(1080, y + 450); o.lineTo(0, y + 450); o.closePath(); soft(o, p.mid, 0, y, 1080, y + 450, 0.8);
  });
}
function pine(o, x, base, h, col) { o.beginPath(); o.moveTo(x, base - h); o.lineTo(x + h * 0.22, base); o.lineTo(x - h * 0.22, base); o.closePath(); soft(o, col, x - h * 0.22, base - h, x + h * 0.22, base, 1); }
function tree(o, x, base, h, col) { blob(o, x - 8, base - h * 0.4, 16, h * 0.4, 6, mix(col, '#000000', 0.3)); oval(o, x, base - h * 0.62, h * 0.32, h * 0.36, col, 1.1); oval(o, x - h * 0.18, base - h * 0.5, h * 0.2, h * 0.2, col, 1.1); }
function trees(c, s, base, n, blur, scale = 1, seed = 3) {
  const p = T(s), r = rng(seed), col = mix(p.mid, '#000000', 0.25);
  layer(c, blur, o => { for (let i = 0; i < n; i++) { const x = r() * W, h = (220 + r() * 220) * scale; (s.trees === 'leafy' ? tree : pine)(o, x, base + r() * 20, h, col); } });
}
function house(o, s, x, base, w, h, lit = true) {
  const p = T(s), wall = s.region === 'japan' ? '#4A3A30' : '#4A4A56', roof = s.region === 'japan' ? '#2E2A2E' : '#30303C';
  blob(o, x, base - h, w, h, 10, wall, 1.1);
  if (s.region === 'japan') { o.beginPath(); o.moveTo(x - 50, base - h + 10); o.quadraticCurveTo(x + w / 2, base - h - h * 0.9, x + w + 50, base - h + 10); o.closePath(); soft(o, roof, x - 50, base - h * 2, x + w, base - h, 1.3); }
  else { o.beginPath(); o.moveTo(x - 24, base - h + 6); o.lineTo(x + w / 2, base - h - h * 0.6); o.lineTo(x + w + 24, base - h + 6); o.closePath(); soft(o, roof, x - 24, base - h * 1.6, x + w, base - h, 1.3); }
  for (let i = 0; i < 3; i++) { const wx = x + 30 + i * (w - 60) / 3, ww = (w - 60) / 3 - 18; o.beginPath(); o.roundRect(wx, base - h * 0.64, ww, h * 0.34, 6); o.fillStyle = lit ? p.glow : '#252A3E'; o.fill(); }
}
function ground(c, s, y = GROUND, col) {
  const p = T(s);
  c.beginPath(); c.moveTo(0, y); c.quadraticCurveTo(540, y - 40, 1080, y + 10); c.lineTo(1080, H); c.lineTo(0, H); c.closePath();
  soft(c, s.snow ? '#B8C2D8' : (col || p.ground), 0, y - 40, 1080, H, 0.9);
}
function grass(c, s, t, y = 1880, n = 26) {
  if (s.snow) return;
  layer(c, 6, o => { for (let i = 0; i < n; i++) { const x = (i * 83) % W, h = 60 + (i * 37) % 70; o.strokeStyle = 'rgba(30,40,56,0.9)'; o.lineWidth = 5; o.beginPath(); o.moveTo(x, y); o.quadraticCurveTo(x + 10 + Math.sin(t + i) * 6, y - h / 2, x + 18 + Math.sin(t * 1.3 + i) * 10, y - h); o.stroke(); } });
}
function water(c, s, t, y0, y1) {
  const p = T(s), g = c.createLinearGradient(0, y0, 0, y1); g.addColorStop(0, mix(p.sky[1], '#000000', 0.15)); g.addColorStop(1, mix(p.mid, '#000000', 0.2));
  c.fillStyle = g; c.fillRect(0, y0, W, y1 - y0);
  c.save(); c.globalCompositeOperation = 'screen';
  for (let i = 0; i < 16; i++) { const y = y0 + 12 + i * (y1 - y0 - 20) / 16, o = (t * 30 * (1 + i % 3) + i * 70) % 1300 - 200; c.strokeStyle = 'rgba(170,190,240,0.12)'; c.lineWidth = 3; c.beginPath(); c.moveTo(o, y); c.lineTo(o + 90, y); c.stroke(); }
  c.restore();
}
function weather(c, s, t) {
  if (s.snow) { const r = rng(5); c.fillStyle = 'rgba(240,244,255,0.85)'; for (let i = 0; i < 70; i++) { const x = (r() * W + Math.sin(t + i) * 24) % W, y = (r() * H + t * (40 + r() * 50)) % H; c.beginPath(); c.arc(x, y, 2 + r() * 3, 0, TAU); c.fill(); } }
  if (s.rain) { const r = rng(6); c.strokeStyle = 'rgba(190,205,240,0.35)'; c.lineWidth = 2; for (let i = 0; i < 90; i++) { const x = (r() * W + t * 60) % W, y = (r() * H + t * 1400) % H; c.beginPath(); c.moveTo(x, y); c.lineTo(x - 8, y + 40); c.stroke(); } }
  if (s.fog || s.time !== 'day') { const p = T(s), hz = c.createLinearGradient(0, 800, 0, 1500); hz.addColorStop(0, rgba(p.haze, 0)); hz.addColorStop(0.5, rgba(p.haze, s.fog ? 0.3 : 0.1)); hz.addColorStop(1, rgba(p.haze, 0)); c.fillStyle = hz; c.fillRect(0, 800, W, 700); }
}
function room(c, s, wall, floor) {   // an interior box: back wall, a floor that comes toward us
  blob(c, 0, 0, W, 1240, 0, wall, 0.6);
  c.beginPath(); c.roundRect(0, 1210, W, 40, 0); soft(c, mix(wall, '#000000', 0.35), 0, 1210, W, 1250);
  const fl = c.createLinearGradient(0, 1250, 0, H); fl.addColorStop(0, floor); fl.addColorStop(1, mix(floor, '#000000', 0.5)); c.fillStyle = fl; c.fillRect(0, 1250, W, H - 1250);
}
function windowPane(c, s, x, y, w, h, t, curtain) {
  const p = T(s);
  c.beginPath(); c.roundRect(x - 14, y - 14, w + 28, h + 28, 8); soft(c, '#3A3036', x, y, x + w, y + h);
  const g = c.createLinearGradient(0, y, 0, y + h); g.addColorStop(0, p.sky[0]); g.addColorStop(1, p.sky[2]); c.fillStyle = g; c.fillRect(x, y, w, h);
  if (p.moon) { c.fillStyle = 'rgba(230,236,250,0.8)'; c.beginPath(); c.arc(x + w * 0.7, y + h * 0.3, 22, 0, TAU); c.fill(); }
  c.strokeStyle = '#2A2228'; c.lineWidth = 10; c.beginPath(); c.moveTo(x + w / 2, y); c.lineTo(x + w / 2, y + h); c.moveTo(x, y + h / 2); c.lineTo(x + w, y + h / 2); c.stroke();
  if (curtain) for (const sx of [0, 1]) { c.beginPath(); c.roundRect(x - 30 + sx * (w - 30), y - 30, 90, h + 70, 20); soft(c, curtain, x, y, x + 60, y + h, 0.8); }
  bloom(c, x + w / 2, y + h / 2, w, '#8090D0', 0.12);
}
function lamp(c, x, y, t, col = '#FFB45C', r = 420) { const f = 0.9 + 0.1 * Math.sin(t * 9) * Math.sin(t * 4.1); oval(c, x, y, 60, 66, '#F2C780', 0.5); bloom(c, x, y, r * f, col, 0.5 * f); }
function door(c, x, y, w, h, col = '#4A3628', open = 0) {
  c.beginPath(); c.roundRect(x - 12, y - 12, w + 24, h + 12, 6); soft(c, mix(col, '#000000', 0.4), x, y, x + w, y + h);
  if (open > 0) { c.fillStyle = '#05060A'; c.fillRect(x, y, w, h); }
  c.beginPath(); c.roundRect(x + (open > 0 ? w * open * 0.8 : 0), y, w * (1 - open * 0.8), h, 4); soft(c, col, x, y, x + w, y + h, 1.1);
  oval(c, x + w - 30, y + h * 0.55, 10, 10, '#C9A860', 0.6);
}
function vignette(c, k = 0.55) { const v = c.createRadialGradient(540, 900, 300, 540, 960, 1200); v.addColorStop(0, 'rgba(0,0,0,0)'); v.addColorStop(1, `rgba(0,0,0,${k})`); c.fillStyle = v; c.fillRect(0, 0, W, H); }

// ---------- the sets ----------
export const SETS = {
  river_bank(c, s, t) {   // a river, the far bank with a house and trees, a near bank to stand on
    sky(c, s, t); hills(c, s, 900); trees(c, s, 1180, 6, 3, 0.9, 7);
    if (s.house !== false) { layer(c, 3, o => house(o, s, 360, 1180, 360, 170)); bloom(c, 470, 1080, 170, T(s).glow, 0.45); bloom(c, 620, 1080, 150, T(s).glow, 0.4); }
    water(c, s, t, 1190, 1460); ground(c, s, GROUND); grass(c, s, t); weather(c, s, t);
  },
  lake_dock(c, s, t) {
    sky(c, s, t); hills(c, s, 980); trees(c, s, 1160, 9, 5, 0.7, 9); water(c, s, t, 1160, H);
    blob(c, 300, 1420, 480, 60, 6, '#4A3A2C', 1.2); for (let i = 0; i < 4; i++) blob(c, 320 + i * 140, 1470, 22, 200, 6, '#2E241C');
    for (let i = 0; i < 8; i++) { c.strokeStyle = 'rgba(0,0,0,0.3)'; c.lineWidth = 3; c.beginPath(); c.moveTo(300 + i * 60, 1420); c.lineTo(300 + i * 60, 1480); c.stroke(); }
    weather(c, s, t);
  },
  forest_path(c, s, t) {
    sky(c, s, t); trees(c, s, 1100, 14, 9, 0.9, 1); trees(c, s, 1250, 10, 4, 1.4, 2);
    ground(c, s, 1300); c.beginPath(); c.moveTo(470, 1300); c.lineTo(610, 1300); c.lineTo(900, H); c.lineTo(180, H); c.closePath(); soft(c, s.snow ? '#C8D0E2' : '#3A3430', 180, 1300, 900, H, 0.7);
    trees(c, s, 1950, 4, 10, 2.6, 4); grass(c, s, t); weather(c, s, t);
  },
  country_road(c, s, t) {
    sky(c, s, t); hills(c, s, 1000); trees(c, s, 1220, 12, 6, 0.8, 5); ground(c, s, 1240);
    c.beginPath(); c.moveTo(500, 1240); c.lineTo(580, 1240); c.lineTo(1000, H); c.lineTo(80, H); c.closePath(); soft(c, '#24262E', 80, 1240, 1000, H, 0.6);
    c.fillStyle = 'rgba(230,220,180,0.5)'; for (let i = 0; i < 8; i++) { const y = 1260 + i * i * 10, w = 4 + i * 3; c.fillRect(540 - w / 2, y, w, 10 + i * 6); }
    blob(c, 820, 900, 14, 560, 6, '#1A1C24'); blob(c, 760, 890, 90, 14, 6, '#1A1C24'); lamp(c, 770, 910, t, '#FFD8A0', 380);
    grass(c, s, t); weather(c, s, t);
  },
  village_street(c, s, t) {
    sky(c, s, t); hills(c, s, 950);
    layer(c, 3, o => { house(o, s, 20, 1300, 300, 220); house(o, s, 380, 1280, 320, 200); house(o, s, 760, 1300, 300, 230); });
    for (const x of [120, 520, 900]) bloom(c, x, 1180, 160, T(s).glow, 0.35);
    ground(c, s, 1320); lamp(c, 540, 1000, t, '#FFC878', 300); weather(c, s, t);
  },
  farmhouse(c, s, t) {   // one house up close in a field
    sky(c, s, t); hills(c, s, 980); trees(c, s, 1200, 7, 5, 0.9, 8);
    layer(c, 2, o => house(o, s, 240, 1330, 600, 320)); bloom(c, 380, 1160, 220, T(s).glow, 0.45); bloom(c, 700, 1160, 220, T(s).glow, 0.45);
    ground(c, s, 1340); grass(c, s, t); weather(c, s, t);
  },
  cabin(c, s, t) {   // a wooden cabin in the trees
    sky(c, s, t); trees(c, s, 1150, 14, 8, 0.9, 12);
    layer(c, 2, o => { blob(o, 260, 1000, 560, 330, 14, '#4A3424', 1.2); for (let i = 0; i < 8; i++) { o.strokeStyle = 'rgba(0,0,0,0.25)'; o.lineWidth = 4; o.beginPath(); o.moveTo(260, 1030 + i * 38); o.lineTo(820, 1030 + i * 38); o.stroke(); }
      o.beginPath(); o.moveTo(220, 1010); o.lineTo(540, 800); o.lineTo(860, 1010); o.closePath(); soft(o, s.snow ? '#C8D2E6' : '#2E2620', 220, 800, 860, 1010, 1.2);
      o.beginPath(); o.roundRect(330, 1110, 120, 110, 8); o.fillStyle = T(s).glow; o.fill(); door(o, 600, 1130, 130, 200, '#3A2618'); });
    bloom(c, 390, 1165, 220, T(s).glow, 0.5); ground(c, s, 1340); trees(c, s, 1950, 3, 10, 2.6, 13); weather(c, s, t);
  },
  suburban_house(c, s, t) {
    sky(c, s, t); trees(c, s, 1150, 8, 7, 0.8, 14);
    layer(c, 2, o => { blob(o, 200, 960, 680, 380, 10, '#5A5E6C', 1.1); o.beginPath(); o.moveTo(170, 970); o.lineTo(540, 720); o.lineTo(910, 970); o.closePath(); soft(o, '#34343E', 170, 720, 910, 970, 1.3);
      for (const x of [260, 680]) { o.beginPath(); o.roundRect(x, 1040, 140, 130, 6); o.fillStyle = s.lightsOff ? '#22263A' : T(s).glow; o.fill(); }
      door(o, 480, 1130, 120, 210, '#3A2E2A'); blob(o, 420, 1330, 240, 20, 4, '#3A3C46'); });
    if (!s.lightsOff) { bloom(c, 330, 1105, 200, T(s).glow, 0.4); bloom(c, 750, 1105, 200, T(s).glow, 0.4); }
    lamp(c, 540, 1090, t, '#FFE0A0', 200); ground(c, s, 1350, '#253024'); grass(c, s, t); weather(c, s, t);
  },
  field(c, s, t) {
    sky(c, s, t); hills(c, s, 1000); trees(c, s, 1200, 5, 7, 0.7, 15); ground(c, s, 1220, '#2A3222');
    for (let i = 0; i < 9; i++) { const x = 80 + i * 120; blob(c, x, 1300 + i * 4, 12, 120, 4, '#3A3026'); }
    c.strokeStyle = '#3A3026'; c.lineWidth = 8; c.beginPath(); c.moveTo(60, 1330); c.lineTo(1080, 1360); c.moveTo(60, 1380); c.lineTo(1080, 1410); c.stroke();
    grass(c, s, t); weather(c, s, t);
  },
  shrine(c, s, t) {   // a torii gate and stone lanterns in the trees (Japan)
    sky(c, s, t); trees(c, s, 1150, 14, 8, 1, 16);
    layer(c, 2, o => { const red = '#A8342C'; blob(o, 300, 760, 40, 580, 8, red, 1.2); blob(o, 740, 760, 40, 580, 8, red, 1.2);
      o.beginPath(); o.moveTo(220, 760); o.quadraticCurveTo(540, 700, 860, 760); o.lineTo(860, 800); o.quadraticCurveTo(540, 740, 220, 800); o.closePath(); soft(o, '#2A1A18', 220, 700, 860, 800);
      blob(o, 260, 860, 560, 34, 6, red); for (const x of [140, 880]) { blob(o, x, 1160, 60, 180, 10, '#6A6A6E'); oval(o, x + 30, 1150, 54, 40, '#7A7A7E'); } });
    bloom(c, 170, 1220, 120, '#FFC070', 0.4); bloom(c, 910, 1220, 120, '#FFC070', 0.4);
    ground(c, s, 1340, '#3A3632'); weather(c, s, t);
  },
  beach(c, s, t) {
    sky(c, s, t); water(c, s, t, 1000, 1380);
    c.save(); c.globalCompositeOperation = 'screen'; for (let i = 0; i < 3; i++) { const y = 1360 + Math.sin(t * 0.8 + i) * 12 + i * 8; c.strokeStyle = 'rgba(220,230,250,0.25)'; c.lineWidth = 6; c.beginPath(); c.moveTo(0, y); c.quadraticCurveTo(540, y - 20, 1080, y); c.stroke(); } c.restore();
    ground(c, s, 1390, '#6A6256'); weather(c, s, t);
  },
  cave_mouth(c, s, t) {
    sky(c, s, t); trees(c, s, 1150, 6, 8, 0.8, 17);
    c.beginPath(); c.moveTo(0, 400); c.quadraticCurveTo(300, 300, 540, 380); c.quadraticCurveTo(800, 300, 1080, 420); c.lineTo(1080, 1500); c.lineTo(0, 1500); c.closePath(); soft(c, '#3A3A40', 0, 300, 1080, 1500, 1);
    c.beginPath(); c.moveTo(260, 1420); c.quadraticCurveTo(260, 760, 540, 720); c.quadraticCurveTo(820, 760, 820, 1420); c.closePath(); c.fillStyle = '#040506'; c.fill();
    ground(c, s, 1420, '#2C2A2E'); weather(c, s, t);
  },

  // ---------- close-ups (inserts): s._k is how far through the shot we are ----------
  grab(c, s, t) {   // a hand reaching over the water; a clawed hand comes up and closes on the wrist, then yanks it under
    const k = s._k ?? 0, EDGE = 820, skin = s.skin || '#25402C', dk = mix(skin, '#000000', 0.5);
    const gg = c.createLinearGradient(0, 0, 0, EDGE); gg.addColorStop(0, '#202620'); gg.addColorStop(1, '#3A4232'); c.fillStyle = gg; c.fillRect(0, 0, W, EDGE);
    c.fillStyle = '#4A4E44'; for (let i = 0; i < 8; i++) { c.beginPath(); c.ellipse(60 + i * 140, EDGE - 20 + (i % 2) * 10, 90, 36, 0, 0, TAU); c.fill(); }
    const wg = c.createLinearGradient(0, EDGE, 0, H); wg.addColorStop(0, '#22363E'); wg.addColorStop(1, '#0A1216'); c.fillStyle = wg; c.fillRect(0, EDGE, W, H - EDGE);
    c.strokeStyle = 'rgba(180,210,220,0.22)'; c.lineWidth = 4; for (let i = 0; i < 12; i++) { const y = EDGE + 50 + i * 80, o = (t * 50 + i * 70) % 260; c.beginPath(); c.moveTo(o, y); c.lineTo(o + 180, y); c.moveTo(o + 500, y); c.lineTo(o + 660, y); c.stroke(); }
    const grab = Math.min(1, Math.max(0, (k - 0.25) / 0.25)), yank = Math.min(1, Math.max(0, (k - 0.62) / 0.3)), e = q => q * q * (3 - 2 * q);
    const hx = 560 + 80 * e(yank), hy = EDGE + 40 + 420 * e(yank), sc = 1.5;
    c.save(); c.translate(hx, hy); c.rotate(0.35 + 0.7 * e(yank)); c.scale(sc, sc);
    const skinC = s.hand || '#E0C8B0', edgeC = '#8A6A58';
    const fing = (x, y, l, w, a) => { c.save(); c.translate(x, y); c.rotate(a); c.beginPath(); c.roundRect(-w / 2, 0, w, l, w / 2); c.fillStyle = skinC; c.fill(); c.strokeStyle = edgeC; c.lineWidth = 3; c.stroke(); c.restore(); };
    fing(-38, 20, 62, 24, 0.15); fing(-12, 26, 74, 25, 0.05); fing(14, 26, 72, 25, -0.05); fing(38, 20, 58, 22, -0.15);
    c.beginPath(); c.roundRect(-55, -50, 110, 86, 34); c.fillStyle = skinC; c.fill(); c.strokeStyle = edgeC; c.lineWidth = 3; c.stroke(); fing(-52, -18, 52, 24, 1.1);
    c.beginPath(); c.roundRect(-64, -190, 128, 150, 20); c.fillStyle = s.sleeve || '#7A2A24'; c.fill(); c.strokeStyle = 'rgba(0,0,0,0.4)'; c.lineWidth = 4; c.stroke();
    c.restore();
    if (grab > 0) {
      const cx = hx - 30, cy = EDGE + 480 - 440 * e(grab) + 420 * e(yank);
      c.lineCap = 'round'; c.strokeStyle = dk; c.lineWidth = 100; c.beginPath(); c.moveTo(cx + 200, H + 80); c.quadraticCurveTo(cx + 220, cy + 300, cx, cy + 60); c.stroke(); c.strokeStyle = skin; c.lineWidth = 70; c.stroke();
      for (let f = -2; f <= 2; f++) { const a = -Math.PI / 2 + f * 0.38, L = 140 + 30 * grab, fx = cx + Math.cos(a) * L * (1 - 0.35 * grab), fy = cy + Math.sin(a) * L * (1 - 0.5 * grab);
        c.strokeStyle = dk; c.lineWidth = 32; c.beginPath(); c.moveTo(cx, cy + 40); c.lineTo(fx, fy); c.stroke(); c.strokeStyle = skin; c.lineWidth = 20; c.stroke();
        c.fillStyle = '#D6CEB4'; c.beginPath(); c.moveTo(fx - 10, fy + 6); c.lineTo(fx + Math.cos(a + 0.9 * grab) * 38, fy + Math.sin(a + 0.9 * grab) * 38); c.lineTo(fx + 10, fy + 6); c.fill(); }
      c.fillStyle = 'rgba(150,200,190,0.7)'; for (let i = 0; i < 12; i++) { const d = (t * 2 + i * 0.37) % 1; c.beginPath(); c.ellipse(cx - 60 + i * 14, cy + 60 + d * 300, 4, 10, 0, 0, TAU); c.fill(); }
    }
    if (yank > 0.05 && yank < 0.95) { c.fillStyle = `rgba(220,235,240,${0.9 * (1 - yank)})`; for (let i = 0; i < 18; i++) { const a = -Math.PI * (0.05 + i * 0.052), r = 80 + 320 * e(yank); c.beginPath(); c.ellipse(hx + Math.cos(a) * r, EDGE + Math.sin(a) * r * 0.9, 12, 18, a, 0, TAU); c.fill(); } }
    vignette(c, 0.6);
  },
  window_eyes(c, s, t) {   // a dark window; two pale eyes open in the glass and stare
    const k = s._k ?? 0; c.fillStyle = '#16141C'; c.fillRect(0, 0, W, H);
    c.beginPath(); c.roundRect(150, 360, 780, 1100, 10); soft(c, '#3A3036', 150, 360, 930, 1460);
    c.fillStyle = '#05070C'; c.fillRect(190, 400, 700, 1020); c.strokeStyle = '#2A2228'; c.lineWidth = 22; c.beginPath(); c.moveTo(540, 400); c.lineTo(540, 1420); c.moveTo(190, 910); c.lineTo(890, 910); c.stroke();
    c.save(); c.globalCompositeOperation = 'screen'; const g = c.createLinearGradient(190, 400, 890, 1420); g.addColorStop(0, 'rgba(120,140,200,0.12)'); g.addColorStop(0.5, 'rgba(120,140,200,0)'); c.fillStyle = g; c.fillRect(190, 400, 700, 1020); c.restore();
    const o = Math.min(1, Math.max(0, (k - 0.3) / 0.2)), ec = s.eyes || '#E6FFD2';
    if (o > 0) for (const sx of [-1, 1]) { const x = 540 + sx * 90, y = 760, gg = c.createRadialGradient(x, y, 0, x, y, 70); gg.addColorStop(0, rgba(ec, 0.9 * o)); gg.addColorStop(0.3, rgba(ec, 0.3 * o)); gg.addColorStop(1, rgba(ec, 0)); c.fillStyle = gg; c.beginPath(); c.arc(x, y, 70, 0, TAU); c.fill(); c.fillStyle = rgba('#FFFFFF', o); c.beginPath(); c.ellipse(x, y, 9, 9 * o, 0, 0, TAU); c.fill(); }
    vignette(c, 0.6);
  },
  footprints(c, s, t) {   // a trail of prints in snow or mud leading away into the dark
    const k = s._k ?? 0, snow = s.snow !== false, gc = snow ? '#B8C2D8' : '#3A3028';
    const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, mix(gc, '#000000', 0.7)); g.addColorStop(1, gc); c.fillStyle = g; c.fillRect(0, 0, W, H);
    for (let i = 0; i < 10; i++) { const p = i / 10, y = H - 120 - p * p * 1300, x = 540 + (i % 2 ? 50 : -50) * (1 - p * 0.7) + Math.sin(i) * 20, sc = 1 - p * 0.8;
      c.fillStyle = snow ? 'rgba(60,70,100,0.55)' : 'rgba(10,8,6,0.6)'; c.beginPath(); c.ellipse(x, y, 50 * sc, 110 * sc, 0, 0, TAU); c.fill();
      for (let tq = -1; tq <= 1; tq++) { c.beginPath(); c.ellipse(x + tq * 34 * sc, y - 140 * sc, 12 * sc, 30 * sc, tq * 0.3, 0, TAU); c.fill(); } }
    vignette(c, 0.65);
  },
  door_handle(c, s, t) {   // a door handle, close; it slowly turns by itself
    const k = s._k ?? 0; c.fillStyle = '#1A1418'; c.fillRect(0, 0, W, H); blob(c, 140, 0, 800, H, 0, s.door || '#4A3628', 0.8);
    c.strokeStyle = 'rgba(0,0,0,0.3)'; c.lineWidth = 6; c.strokeRect(220, 120, 640, 700); c.strokeRect(220, 1000, 640, 800);
    oval(c, 700, 960, 90, 90, '#8A7040', 0.8); const a = -0.6 * Math.min(1, Math.max(0, (k - 0.3) / 0.5)) + Math.sin(t * 30) * 0.01;
    c.save(); c.translate(700, 960); c.rotate(a); c.beginPath(); c.roundRect(-300, -30, 320, 60, 30); soft(c, '#C9A860', -300, -30, 20, 30, 1.4); c.restore();
    bloom(c, 700, 900, 300, '#FFD8A0', 0.12); vignette(c, 0.6);
  },
  // ---------- inside ----------
  bedroom(c, s, t) {
    room(c, s, '#2C2A3A', '#3A3240'); windowPane(c, s, 140, 360, 300, 380, t, '#4A3E5A');
    door(c, 700, 620, 220, 600, '#3A2E2A', s.doorOpen ? 0.3 : 0);
    blob(c, 60, 1180, 520, 170, 26, '#3E4A6E', 1.2); blob(c, 80, 1120, 160, 90, 30, '#D8D2C8', 0.6); blob(c, 40, 1080, 40, 280, 10, '#2A2028');
    lamp(c, 600, 1060, t, '#FFC878', 300); vignette(c);
  },
  living_room(c, s, t) {
    room(c, s, '#2E2A2C', '#3A302A'); windowPane(c, s, 360, 340, 360, 420, t, '#5A3A34');
    blob(c, 120, 1100, 840, 220, 40, '#4A3A4A', 1.2); blob(c, 120, 1000, 840, 140, 40, '#56445A', 1.1);
    blob(c, 60, 1200, 120, 160, 30, '#4A3A4A'); blob(c, 900, 1200, 120, 160, 30, '#4A3A4A');
    if (s.tv !== false) { c.fillStyle = 'rgba(140,170,230,0.12)'; c.fillRect(0, 0, W, H); }
    lamp(c, 120, 820, t, '#FFC878', 360); vignette(c);
  },
  kitchen(c, s, t) {
    room(c, s, '#34363A', '#4A4640'); windowPane(c, s, 400, 380, 280, 300, t);
    blob(c, 0, 1000, W, 60, 4, '#5A5650'); blob(c, 0, 1060, W, 200, 4, '#3E3C38'); for (let i = 0; i < 5; i++) blob(c, 20 + i * 214, 1080, 200, 160, 6, '#46443E');
    blob(c, 0, 520, 340, 240, 6, '#3E3C38'); blob(c, 740, 520, 340, 240, 6, '#3E3C38');
    oval(c, 540, 160, 90, 26, '#DDE4EE', 0.3); bloom(c, 540, 260, 500, '#DDE8FF', 0.18); vignette(c);
  },
  hallway(c, s, t) {   // a corridor running away from us, doors on both sides, a window at the end
    c.fillStyle = '#1C1A22'; c.fillRect(0, 0, W, H);
    c.beginPath(); c.moveTo(0, 0); c.lineTo(400, 700); c.lineTo(400, 1150); c.lineTo(0, H); c.closePath(); soft(c, '#2C2834', 0, 0, 400, H);
    c.beginPath(); c.moveTo(W, 0); c.lineTo(680, 700); c.lineTo(680, 1150); c.lineTo(W, H); c.closePath(); soft(c, '#26222E', 680, 0, W, H);
    c.beginPath(); c.moveTo(0, H); c.lineTo(400, 1150); c.lineTo(680, 1150); c.lineTo(W, H); c.closePath(); soft(c, '#3A3036', 0, 1150, W, H);
    windowPane(c, s, 470, 780, 140, 220, t);
    for (const [x0, x1, y0, y1] of [[120, 220, 420, 1500], [300, 360, 650, 1250]]) { c.beginPath(); c.moveTo(x0, y0); c.lineTo(x1, y0 + 60); c.lineTo(x1, y1 - 80); c.lineTo(x0, y1); c.closePath(); soft(c, '#3E2E26', x0, y0, x1, y1); }
    for (const [x0, x1, y0, y1] of [[960, 860, 420, 1500], [780, 720, 650, 1250]]) { c.beginPath(); c.moveTo(x0, y0); c.lineTo(x1, y0 + 60); c.lineTo(x1, y1 - 80); c.lineTo(x0, y1); c.closePath(); soft(c, '#3E2E26', x1, y0, x0, y1); }
    oval(c, 540, 180, 70, 20, '#DDE4EE', 0.3); bloom(c, 540, 220, 360, '#C8D4FF', s.lightsOff ? 0.02 : 0.15); vignette(c, 0.7);
  },
  cabin_interior(c, s, t) {
    room(c, s, '#3A2A1E', '#4A3626'); for (let i = 0; i < 14; i++) { c.strokeStyle = 'rgba(0,0,0,0.25)'; c.lineWidth = 4; c.beginPath(); c.moveTo(0, 100 + i * 80); c.lineTo(W, 100 + i * 80); c.stroke(); }
    windowPane(c, s, 640, 400, 260, 300, t);
    blob(c, 80, 700, 380, 520, 20, '#4A4440', 1.1); c.beginPath(); c.roundRect(150, 900, 240, 300, 120); c.fillStyle = '#100A08'; c.fill();
    const f = 0.85 + 0.15 * Math.sin(t * 17) * Math.sin(t * 7.3);
    for (let i = 0; i < 5; i++) { const x = 220 + i * 25, h = 80 + 40 * Math.sin(t * 9 + i * 2); c.fillStyle = i % 2 ? '#FFB13B' : '#FF7A2A'; c.beginPath(); c.moveTo(x - 20, 1190); c.quadraticCurveTo(x, 1190 - h, x + 20, 1190); c.fill(); }
    bloom(c, 270, 1120, 700 * f, '#FF9040', 0.45); vignette(c);
  },
  tatami_room(c, s, t) {
    c.fillStyle = '#1A1620'; c.fillRect(0, 0, W, H); blob(c, 0, 0, W, 1250, 0, '#2A2430', 0.6);
    for (let i = 0; i < 4; i++) { const x = 70 + i * 240; c.beginPath(); c.roundRect(x, 260, 200, 760, 6); soft(c, '#4A5274', x, 260, x + 200, 1020, 0.5); c.strokeStyle = 'rgba(30,24,32,0.9)'; c.lineWidth = 8; c.stroke(); c.lineWidth = 4; for (let j = 1; j < 6; j++) { c.beginPath(); c.moveTo(x, 260 + j * 127); c.lineTo(x + 200, 260 + j * 127); c.stroke(); } c.beginPath(); c.moveTo(x + 100, 260); c.lineTo(x + 100, 1020); c.stroke(); }
    bloom(c, 540, 640, 620, '#7F8CC8', 0.2); c.beginPath(); c.roundRect(0, 1020, W, 40, 0); soft(c, '#2C2228', 0, 1020, W, 1060);
    const fl = c.createLinearGradient(0, 1060, 0, H); fl.addColorStop(0, '#5C5238'); fl.addColorStop(1, '#2E281C'); c.fillStyle = fl; c.fillRect(0, 1060, W, H - 1060);
    c.strokeStyle = 'rgba(20,16,12,0.5)'; c.lineWidth = 5; for (const x of [-200, 300, 800, 1300]) { c.beginPath(); c.moveTo(540 + (x - 540) * 0.35, 1060); c.lineTo(x, H); c.stroke(); } c.beginPath(); c.moveTo(0, 1360); c.lineTo(W, 1360); c.stroke();
    c.strokeStyle = '#100C10'; c.lineWidth = 4; c.beginPath(); c.moveTo(540, 0); c.lineTo(540, 300); c.stroke(); lamp(c, 540, 380, t, '#FFB45C', 520);
    blob(c, 340, 1250, 400, 40, 12, '#3A2A20', 1.2); vignette(c);
  },
  car_interior(c, s, t) {   // from the back seat: windshield, the road in the headlights, dashboard glow
    c.fillStyle = '#08090E'; c.fillRect(0, 0, W, H);
    c.save(); c.beginPath(); c.moveTo(80, 520); c.quadraticCurveTo(540, 440, 1000, 520); c.lineTo(1040, 1060); c.lineTo(40, 1060); c.closePath(); c.clip();
    const g = c.createLinearGradient(0, 480, 0, 1060); g.addColorStop(0, T(s).sky[0]); g.addColorStop(1, '#141824'); c.fillStyle = g; c.fillRect(0, 440, W, 640);
    c.beginPath(); c.moveTo(500, 760); c.lineTo(580, 760); c.lineTo(900, 1060); c.lineTo(180, 1060); c.closePath(); const rg = c.createLinearGradient(0, 760, 0, 1060); rg.addColorStop(0, 'rgba(60,60,70,0.4)'); rg.addColorStop(1, 'rgba(200,190,160,0.55)'); c.fillStyle = rg; c.fill();
    c.fillStyle = 'rgba(240,230,190,0.6)'; for (let i = 0; i < 5; i++) { const p = ((t * 0.9 + i / 5) % 1), y = 770 + p * p * 290, w = 3 + p * 16; c.fillRect(540 - w / 2, y, w, 6 + p * 30); }
    layer(c, 4, o => { for (let i = 0; i < 6; i++) { const p = ((t * 0.5 + i / 6) % 1); pine(o, i % 2 ? 540 + 60 + p * p * 700 : 540 - 60 - p * p * 700, 760 + p * 300, 120 + p * 500, '#0E1220'); } });
    c.restore();
    blob(c, 0, 1040, W, 380, 40, '#14161E', 1.2); bloom(c, 300, 1110, 200, '#60A0FF', 0.25);
    c.beginPath(); c.ellipse(300, 1190, 150, 150, 0, 0, TAU); c.lineWidth = 26; c.strokeStyle = '#0C0D12'; c.stroke();
    blob(c, 0, 1360, 420, 560, 60, '#1E1E28', 1.2); blob(c, 660, 1360, 420, 560, 60, '#1E1E28', 1.2); vignette(c, 0.7);
  },
};
export const SET_NAMES = Object.keys(SETS);

export function drawSet(c, spec, t) {
  const s = Object.assign({ time: 'night' }, spec), f = SETS[s.set] || SETS.forest_path;
  f(c, s, t);
}
