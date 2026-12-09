// Legend-format pieces (Rishi's reference videos, Dec 2026): the map that zooms to where it happened, the legend's
// file card with a threat meter and its portrait, the old-painting flashback frame, and the monster's point of view.
import { soft, oval } from './soft.js';
import { mix, rgba, clamp, lerp, ss, eo } from './kit.js';
import { drawMonster } from './monster.js';
import { drawSet } from './sets.js';
const W = 1080, H = 1920, TAU = Math.PI * 2;
function rr(c, x, y, w, h, r) { c.beginPath(); c.roundRect(x, y, w, h, r); }

// ---------- map ----------
let GEO = null, REG = null;
export async function loadGeo(base) {
  if (GEO) return;
  [GEO, REG] = await Promise.all(['countries', 'regions'].map(n => fetch(new URL(`./geo/${n}.json`, base)).then(r => r.json())));
}
function bbox(rings) { let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9; for (const r of rings) for (const [x, y] of r) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); } return [x0, y0, x1, y1]; }
function mainRings(rings) {   // the main landmass and what's near it (drops far-off territories like Alaska, Hawaii, Réunion)
  const big = rings.reduce((a, r) => r.length > a.length ? r : a, rings[0]), [bx0, by0, bx1, by1] = bbox([big]), cx = (bx0 + bx1) / 2, cy = (by0 + by1) / 2, span = Math.max(bx1 - bx0, by1 - by0);
  return rings.filter(r => { const [x0, y0, x1, y1] = bbox([r]); return Math.abs((x0 + x1) / 2 - cx) < span * 0.9 && Math.abs((y0 + y1) / 2 - cy) < span * 0.9; });
}
// cd: {kind:'map', country:'JPN', region:'USA-CA' (optional), lat, lon, label:'TONO', title:'JAPAN', red:false}
export function mapCard(c, cd, t, k) {
  const red = !!cd.red, bg = red ? '#2A080C' : '#0B101C';
  c.fillStyle = bg; c.fillRect(0, 0, W, H);
  if (!GEO) return;
  const focus = GEO[cd.country] || null, reg = cd.region && REG ? REG[cd.region] : null;
  const fr = focus ? mainRings(focus.rings) : [[[cd.lon - 5, cd.lat - 5], [cd.lon + 5, cd.lat + 5]]];
  const [x0, y0, x1, y1] = bbox(fr), cy0 = (y0 + y1) / 2, kx0 = Math.cos(cy0 * Math.PI / 180);
  const fit = Math.min(860 / ((x1 - x0) * kx0 || 1), 1000 / ((y1 - y0) || 1));
  const zk = ss(clamp((k - 0.5) / 0.35));   // after the outline draws, push in toward the place
  const cx = lerp((x0 + x1) / 2, cd.lon ?? (x0 + x1) / 2, zk), cy = lerp(cy0, cd.lat ?? cy0, zk), S = fit * (1 + (cd.zoom ?? 2.2) * zk), kx = Math.cos(cy * Math.PI / 180);
  const P = ([x, y]) => [540 + (x - cx) * S * kx, 1000 - (y - cy) * S];
  const path = rings => { c.beginPath(); for (const r of rings) r.forEach((p, i) => { const [x, y] = P(p); i ? c.lineTo(x, y) : c.moveTo(x, y); }); };
  // neighbours, faint
  for (const [iso, g] of Object.entries(GEO)) { if (iso === cd.country) continue; const [a, b, e, f] = bbox([g.rings[0]]); if (e < cx - 60 || a > cx + 60 || f < cy - 45 || b > cy + 45) continue; path(g.rings); c.fillStyle = red ? '#1E070A' : '#121826'; c.fill(); c.strokeStyle = 'rgba(150,170,200,0.18)'; c.lineWidth = 2; c.stroke(); }
  if (focus) {
    path(focus.rings); c.fillStyle = red ? '#5A1A20' : '#2A1E26'; c.fill();
    c.save(); c.shadowColor = red ? '#FF5A5A' : '#8FD8FF'; c.shadowBlur = 26; c.strokeStyle = red ? '#FF8A80' : '#BFEBFF'; c.lineWidth = 4;
    c.setLineDash([6000 * ss(clamp(k * 2.4)), 6000]); c.stroke(); c.restore();
  }
  if (reg && zk > 0) { path(reg.rings); c.save(); c.globalAlpha = zk; c.fillStyle = red ? 'rgba(255,90,80,0.25)' : 'rgba(140,210,255,0.18)'; c.fill(); c.strokeStyle = red ? '#FFB0A8' : '#DFF4FF'; c.lineWidth = 3; c.stroke(); c.restore(); }
  c.textAlign = 'center'; c.font = '400 74px "Archivo Black"'; c.fillStyle = '#EEF2F8'; c.globalAlpha = eo(clamp(k * 4)); c.fillText((cd.title || focus?.name || '').toUpperCase(), 540, 250); c.globalAlpha = 1;
  const pk = clamp((k - 0.72) * 4);
  if (pk > 0 && cd.lat != null) {
    const [px, py] = P([cd.lon, cd.lat]);
    for (let i = 0; i < 2; i++) { const rk = (t * 0.8 + i * 0.5) % 1; c.strokeStyle = `rgba(255,90,80,${1 - rk})`; c.lineWidth = 4; c.beginPath(); c.arc(px, py, 10 + rk * 80, 0, TAU); c.stroke(); }
    c.fillStyle = '#FF5A50'; c.beginPath(); c.arc(px, py, 15 * eo(pk), 0, TAU); c.fill();
    c.globalAlpha = eo(pk); c.font = '700 44px "Plex Mono"'; c.textAlign = px > 700 ? 'right' : 'left'; c.fillStyle = '#FFFFFF';
    c.shadowColor = 'rgba(0,0,0,0.8)'; c.shadowBlur = 10; c.fillText((cd.label || '').toUpperCase(), px + (px > 700 ? -36 : 36), py - 24); c.shadowBlur = 0; c.globalAlpha = 1;
  }
  c.textAlign = 'left';
}

// ---------- the legend's file card ----------
// cd: {kind:'legend', name, origin, level 0..1, facts:[...], monster:'<cast id>', bg:{set...}} ; M = the monster's spec
export function fileCard(c, cd, t, k, M) {
  c.fillStyle = '#0B101C'; c.fillRect(0, 0, W, H);
  const g = c.createRadialGradient(540, 760, 100, 540, 760, 900); g.addColorStop(0, '#1A2640'); g.addColorStop(1, '#0A0E18'); c.fillStyle = g; c.fillRect(0, 0, W, H);
  const a = eo(clamp(k * 3)); c.save(); c.globalAlpha = a; c.textAlign = 'center';
  const nm = (cd.name || '').toUpperCase(); let fs = 140; c.font = `400 ${fs}px "Archivo Black"`; while (c.measureText(nm).width > 960 && fs > 60) { fs -= 4; c.font = `400 ${fs}px "Archivo Black"`; }
  c.fillStyle = '#EEF2F8'; c.fillText(nm, 540, 290);
  c.font = '600 34px "Plex Mono"'; c.fillStyle = '#9FB2CC'; c.fillText(`[ ${(cd.origin || '').toUpperCase()} ]`, 540, 360);
  const bx = 160, bw = 760, by = 410, seg = 20, fill = ss(clamp((k - 0.15) * 2.2)) * (cd.level ?? cd.dread ?? 0.86);
  rr(c, bx - 8, by - 8, bw + 16, 52, 6); c.strokeStyle = '#C9D3E0'; c.lineWidth = 3; c.stroke();
  for (let i = 0; i < seg; i++) { const on = i / seg < fill; c.fillStyle = on ? (i < 7 ? '#4CC26A' : i < 13 ? '#F0C23A' : '#E2453C') : 'rgba(255,255,255,0.06)'; c.fillRect(bx + i * bw / seg + 3, by, bw / seg - 6, 36); }
  c.font = '600 24px "Plex Mono"'; c.fillStyle = '#9FB2CC'; c.fillText('THREAT LEVEL', 540, 488);
  if (fill > 0.72) { c.font = '800 36px "Plex Mono"'; c.fillStyle = '#E2453C'; c.fillText(fill > 0.85 ? 'LETHAL' : 'DANGEROUS', 540, 534); }
  // the portrait: its place, the monster standing in it
  rr(c, 240, 570, 600, 600, 8); c.fillStyle = '#121A2C'; c.fill(); c.strokeStyle = '#2C3A55'; c.lineWidth = 6; c.stroke();
  c.save(); rr(c, 246, 576, 588, 588, 6); c.clip(); c.translate(246, 576); c.scale(588 / 1080, 588 / 1080); c.translate(0, -520);
  drawSet(c, cd.bg || { set: 'forest_path' }, t);
  if (M) drawMonster(c, M, { x: 540, y: 1780, s: 1.45 / Math.max(1, (M.tall ?? 1) * 0.85), t, reach: 0.35, dark: 0.35 });
  c.restore();
  c.font = '700 30px "Plex Mono"'; c.fillStyle = '#C9D3E0';
  (cd.facts || []).slice(0, 3).forEach((f, i) => { c.globalAlpha = a * eo(clamp((k - 0.35 - i * 0.12) * 4)); c.fillText(String(f).toUpperCase(), 540, 1230 + i * 50); });
  c.restore(); c.textAlign = 'left';
}

// ---------- flashback: the shot becomes an old painting in a worn frame, with a date plate ----------
let _F;
export function flashback(c, k, date, draw) {
  if (!_F) _F = new OffscreenCanvas(W, H);
  const o = _F.getContext('2d'); o.setTransform(1, 0, 0, 1, 0, 0); o.clearRect(0, 0, W, H);
  const s = 828 / 1080; o.translate(126, 396); o.scale(s, s); o.translate(0, -(1920 - 1028 / s) / 2); draw(o);
  c.fillStyle = '#0D0C10'; c.fillRect(0, 0, W, H);
  const g = c.createRadialGradient(540, 900, 200, 540, 900, 1100); g.addColorStop(0, 'rgba(70,56,40,0.35)'); g.addColorStop(1, 'rgba(0,0,0,0)'); c.fillStyle = g; c.fillRect(0, 0, W, H);
  const z = 0.97 + 0.03 * ss(k); c.save(); c.translate(540, 910); c.scale(z, z); c.translate(-540, -910);
  rr(c, 104, 374, 872, 1072, 8); c.fillStyle = '#3A2A1C'; c.fill(); rr(c, 116, 386, 848, 1048, 6); c.fillStyle = '#1D1610'; c.fill();
  c.save(); rr(c, 126, 396, 828, 1028, 4); c.clip();
  c.filter = 'sepia(0.85) contrast(1.15) brightness(1.25) saturate(0.8)'; c.drawImage(_F, 0, 0); c.filter = 'none';
  c.globalCompositeOperation = 'multiply'; c.fillStyle = 'rgba(214,190,150,0.55)'; c.fillRect(0, 0, W, H); c.globalCompositeOperation = 'source-over';
  const v = c.createRadialGradient(540, 910, 250, 540, 910, 700); v.addColorStop(0, 'rgba(0,0,0,0)'); v.addColorStop(1, 'rgba(20,12,6,0.55)'); c.fillStyle = v; c.fillRect(0, 0, W, H);
  c.restore();
  if (date) { c.font = '700 40px "Plex Mono"'; const tw = c.measureText(date).width + 70; rr(c, 540 - tw / 2, 282, tw, 70, 6); c.fillStyle = '#B79A6A'; c.fill(); c.strokeStyle = '#5A4228'; c.lineWidth = 3; c.stroke(); c.fillStyle = '#2A1C10'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(date.toUpperCase(), 540, 319); c.textAlign = 'left'; c.textBaseline = 'alphabetic'; }
  c.restore();
}

// ---------- the monster's point of view ----------
// pov: 'monster' (watching from the dark: its arms in the foreground, breathing vignette) or 'water' (from under the surface)
export function povUnder(c, t, k, draw) {   // the whole shot seen from under water: the image above wobbles, murk below
  const L = new OffscreenCanvas(W, H), o = L.getContext('2d'); draw(o);
  const SURF = 760 + Math.sin(t * 0.9) * 6;
  for (let y = 0; y < SURF; y += 4) { const off = Math.sin(y * 0.05 + t * 4) * 8 + Math.sin(y * 0.013 - t * 2) * 6; c.drawImage(L, 0, y + 700, W, 4, off, y, W, 4); }
  c.save(); c.globalCompositeOperation = 'multiply'; c.fillStyle = '#6E9AA0'; c.fillRect(0, 0, W, SURF); c.restore();
  const wg = c.createLinearGradient(0, SURF, 0, H); wg.addColorStop(0, '#2C4A4C'); wg.addColorStop(0.4, '#142826'); wg.addColorStop(1, '#060C0C'); c.fillStyle = wg; c.fillRect(0, SURF, W, H - SURF);
  c.save(); c.globalCompositeOperation = 'screen';
  for (let i = 0; i < 6; i++) { const x = 120 + i * 170 + Math.sin(t * 0.6 + i) * 30, g = c.createLinearGradient(0, SURF, 0, SURF + 800); g.addColorStop(0, 'rgba(160,210,200,0.22)'); g.addColorStop(1, 'rgba(160,210,200,0)'); c.fillStyle = g; c.beginPath(); c.moveTo(x - 24, SURF); c.lineTo(x + 24, SURF); c.lineTo(x + 110, SURF + 800); c.lineTo(x - 60, SURF + 800); c.fill(); }
  c.restore();
  c.strokeStyle = 'rgba(200,230,230,0.5)'; c.lineWidth = 3; c.beginPath(); for (let x = 0; x <= W; x += 10) c.lineTo(x, SURF + Math.sin(x * 0.04 + t * 3) * 4); c.stroke();
  c.fillStyle = 'rgba(200,230,220,0.5)'; for (let i = 0; i < 18; i++) { const bx = (i * 131) % W, by = H - ((t * 90 + i * 77) % (H - SURF)); c.beginPath(); c.arc(bx + Math.sin(t * 3 + i) * 6, by, 3 + (i % 3) * 2, 0, TAU); c.fill(); }
}
export function povArms(c, t, k, M) {   // its own arms reaching up from the bottom of the frame toward what it watches
  const skin = (M && M.skin) || '#25402C', dk = mix(skin, '#000000', 0.55), up = ss(clamp(k * 1.3)), sway = Math.sin(t * 0.9) * 10;
  for (const sx of [-1, 1]) {
    const x0 = 540 + sx * 300, y0 = H + 60, hx = 540 + sx * (110 + 80 * (1 - up)) + sway, hy = H - 200 - 620 * up;
    c.lineCap = 'round'; c.strokeStyle = dk; c.lineWidth = 56; c.beginPath(); c.moveTo(x0, y0); c.quadraticCurveTo(x0 - sx * 20, (y0 + hy) / 2 + 80, hx, hy); c.stroke();
    c.strokeStyle = skin; c.lineWidth = 36; c.stroke();
    for (let f = -2; f <= 2; f++) { const fx = hx + f * 22 * sx * 0.8, fy = hy - 64 + Math.abs(f) * 8; c.strokeStyle = dk; c.lineWidth = 12; c.beginPath(); c.moveTo(hx, hy); c.lineTo(fx, fy); c.stroke(); c.fillStyle = '#C9C2AA'; c.beginPath(); c.moveTo(fx - 5, fy); c.lineTo(fx, fy - 22); c.lineTo(fx + 5, fy); c.fill(); }
  }
}
export function povVignette(c, k) {
  const v = c.createRadialGradient(540, 900, 260 - 80 * k, 540, 900, 900); v.addColorStop(0, 'rgba(0,0,0,0)'); v.addColorStop(1, 'rgba(0,0,0,0.88)'); c.fillStyle = v; c.fillRect(0, 0, W, H);
}
