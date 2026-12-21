/* The landscape, drawn like a walking map. Height is how many people live there, green is public green space, water runs where likeness breaks.
   Far out it is one shaded relief, rendered once. Close in, every place appears with its own real outline. */
import { clamp } from './core.js';
const PX = 11, H3 = Math.sqrt(3) / 2;
const INK = '#1c2b3a', RED = '#d3222a';
const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

function lerpRamp(stops, t) { t = clamp(t, 0, 1) * (stops.length - 1); const i = Math.min(stops.length - 2, t | 0), f = t - i, a = stops[i], b = stops[i + 1]; return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f]; }
const GROUND = [[134, 172, 158], [170, 198, 165], [207, 215, 168], [235, 219, 166], [243, 212, 172], [246, 222, 205], [253, 246, 242]];
const LENS = [[243, 240, 226], [240, 208, 137], [226, 143, 88], [180, 66, 78], [96, 30, 78]];
const rgb = c => `rgb(${c[0] | 0},${c[1] | 0},${c[2] | 0})`;

export function relief(D, lens, contours = true) {
  const C = D.cols, R = D.rows, W = Math.ceil((C + 1.5) * PX), H = Math.ceil((R * H3 + 1) * PX), N = W * H;
  const el = new Float32Array(N), gr = new Float32Array(N), ms = new Float32Array(N), ws = new Float32Array(N), rad = Math.ceil(PX * 2), K = new Float32Array((2 * rad + 1) ** 2);
  for (let y = -rad; y <= rad; y++) for (let x = -rad; x <= rad; x++) K[(y + rad) * (2 * rad + 1) + x + rad] = Math.exp(-(x * x + y * y) / (2 * (PX * 0.72) ** 2));
  const jd = D.j.density, jg = D.j.green;
  for (let c = 0; c < C * R; c++) {
    const i = D.at[c], r = c / C | 0, cx = Math.round((c % C + 0.5 * (r & 1) + 0.75) * PX), cy = Math.round((r * H3 + 0.75) * PX), land = i >= 0;
    let e = 0, g = 0; if (land) { const z = D.Z[i * D.k + jd]; e = lens ? lens[i] : ((z === z ? z : 0) + D.clip) / (2 * D.clip); const q = D.Z[i * D.k + jg]; g = ((q === q ? q : 0) + D.clip) / (2 * D.clip); }
    for (let y = Math.max(0, cy - rad); y <= Math.min(H - 1, cy + rad); y++) { let o = y * W + Math.max(0, cx - rad), k = (y - cy + rad) * (2 * rad + 1) + Math.max(0, cx - rad) - cx + rad;
      for (let x = Math.max(0, cx - rad); x <= Math.min(W - 1, cx + rad); x++, o++, k++) { const w = K[k]; ws[o] += w; if (land) { ms[o] += w; el[o] += w * e; gr[o] += w * g; } } }
  }
  for (let o = 0; o < N; o++) { if (ms[o] > 0) { el[o] /= ms[o]; gr[o] /= ms[o]; } ms[o] = ws[o] > 1e-6 ? ms[o] / ws[o] : 0; }
  const cv = document.createElement('canvas'); cv.width = W; cv.height = H; const g = cv.getContext('2d'), im = g.createImageData(W, H), d = im.data, step = 0.062;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const o = y * W + x, m = ms[o], l = x ? o - 1 : o, u = y ? o - W : o, rr = x < W - 1 ? o + 1 : o, dn = y < H - 1 ? o + W : o; let c;
    if (m < 0.5) { const t = clamp((0.5 - m) * 2, 0, 1); c = lerpRamp([[196, 224, 233], [170, 207, 222], [150, 193, 212], [139, 184, 206]], t); if (m > 0.45) c = [98, 143, 168]; else if (Math.abs(m - 0.3) < 0.012 || Math.abs(m - 0.12) < 0.006) c = c.map(v => v * 0.94); }
    else {
      c = lens ? lerpRamp(LENS, el[o]) : lerpRamp(GROUND, (el[o] - 0.12) * 1.25);
      if (!lens) { const w = clamp((gr[o] - 0.5) * 2.6, 0, 0.78); c = [c[0] + (128 - c[0]) * w, c[1] + (176 - c[1]) * w, c[2] + (124 - c[2]) * w]; }
      const f = lens ? 9 : 44, dx = (el[rr] - el[l]) * f, dy = (el[dn] - el[u]) * f, sh = clamp((1 + dx + dy) / Math.sqrt(1 + dx * dx + dy * dy), 0, 2);   // light from the north-west
      if (sh < 1) { const a = (1 - sh) * 0.78; c = [c[0] * (1 - a) + 66 * a, c[1] * (1 - a) + 78 * a, c[2] * (1 - a) + 128 * a]; } else { const a = Math.min(1, sh - 1) * 0.55; c = [c[0] + (255 - c[0]) * a, c[1] + (252 - c[1]) * a, c[2] + (236 - c[2]) * a]; }
      if (!lens && contours) { const q = el[o] / step, qi = Math.floor(q); if (Math.floor(el[rr] / step) !== qi || Math.floor(el[dn] / step) !== qi) { const hi = Math.max(qi, Math.floor(el[rr] / step), Math.floor(el[dn] / step)) % 4 === 0, a = hi ? 0.5 : 0.24; c = [c[0] * (1 - a) + 150 * a, c[1] * (1 - a) + 96 * a, c[2] * (1 - a) + 60 * a]; } }
    }
    d[o * 4] = c[0]; d[o * 4 + 1] = c[1]; d[o * 4 + 2] = c[2]; d[o * 4 + 3] = 255;
  }
  g.putImageData(im, 0, 0); return cv;
}

export class Landscape {
  constructor(canvas, D, on) {
    this.cv = canvas; this.D = D; this.on = on; this.s = { sel: -1, target: -1, posts: [], city: -1, trail: [], lens: null, lensRaster: null, hover: -1 };
    this.w = D.cols + 0.5; this.h = D.rows * H3; this.base = relief(D); this.pad = { l: 0, r: 0, t: 0, b: 0 };
    this.v = { x: this.w / 2, y: this.h / 2, z: 6 }; this.bind(); new ResizeObserver(() => { const first = !this.W; this.size(); if (first || this.home) this.fit(false); this.draw(); }).observe(canvas); this.size();
  }
  size() { const d = Math.min(2, devicePixelRatio || 1); this.W = this.cv.clientWidth; this.Hh = this.cv.clientHeight; this.cv.width = this.W * d; this.cv.height = this.Hh * d; this.d = d; }
  get mid() { const p = this.pad; return [(p.l + this.W - p.r) / 2, (p.t + this.Hh - p.b) / 2]; }
  get min() { const p = this.pad; return Math.min((this.W - p.l - p.r) / (this.w + 5), (this.Hh - p.t - p.b) / (this.h + 5)); }
  fit(move = true) { const p = this.pad, z = Math.max(this.min, this.W < 760 ? (this.Hh - p.t - p.b) / (this.h + 3) : 0); this.go(this.w / 2, this.h / 2, z, move); this.home = true; }
  toScreen(x, y) { const [a, b] = this.mid; return [(x + 0.5 - this.v.x) * this.v.z + a, (y + 0.5 - this.v.y) * this.v.z + b]; }
  toMap(px, py) { const [a, b] = this.mid; return [(px - a) / this.v.z + this.v.x - 0.5, (py - b) / this.v.z + this.v.y - 0.5]; }
  hit(px, py) { const D = this.D, [x, y] = this.toMap(px, py), r0 = Math.round(y / H3); let best = -1, bd = 0.62;
    for (let r = r0 - 1; r <= r0 + 1; r++) { if (r < 0 || r >= D.rows) continue; const c = Math.round(x - 0.5 * (r & 1)); if (c < 0 || c >= D.cols) continue; const d = Math.hypot(x - c - 0.5 * (r & 1), y - r * H3); if (d < bd) { bd = d; best = D.at[r * D.cols + c]; } } return best; }
  go(x, y, z, move = true) {
    cancelAnimationFrame(this.anim); this.home = false; const a = { ...this.v }, b = { x, y, z: clamp(z, this.min * 0.8, 150) };
    if (!move || calm()) { this.v = b; this.draw(); return; }
    const dist = Math.hypot(x - a.x, y - a.y), T = clamp(350 + dist * 9, 400, 1300), t0 = performance.now(), dip = Math.min(a.z, b.z) * (dist > 25 ? 0.45 : 1);
    const f = now => { const t = clamp((now - t0) / T, 0, 1), e = t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2, lz = Math.exp(Math.log(a.z) * (1 - e) + Math.log(b.z) * e), k = Math.sin(Math.PI * e); this.v = { x: a.x + (b.x - a.x) * e, y: a.y + (b.y - a.y) * e, z: lz * (1 - k) + Math.min(lz, Math.max(dip, this.min)) * k }; this.paint(); if (t < 1) this.anim = requestAnimationFrame(f); else { this.v = b; this.draw(); } };
    this.anim = requestAnimationFrame(f);
  }
  show(i, z) { this.go(this.D.x(i) + 0.5, this.D.y(i) + 0.5, z ?? Math.max(this.v.z, 34)); }
  frame(list) { const D = this.D, xs = list.map(D.x), ys = list.map(D.y), p = this.pad, x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys); this.go((x0 + x1) / 2 + 0.5, (y0 + y1) / 2 + 0.5, Math.min(44, (this.W - p.l - p.r) / (x1 - x0 + 12), (this.Hh - p.t - p.b) / (y1 - y0 + 12))); }
  set(o) { Object.assign(this.s, o); if ('lens' in o) this.s.lensRaster = o.lens ? relief(this.D, o.lens) : null; this.draw(); }
  draw() { if (!this.q) this.q = requestAnimationFrame(() => { this.q = 0; this.paint(); }); }

  shape(g, i, x, y, r) { g.beginPath(); for (const p of this.D.outlines[i]) { for (let q = 0; q < p.length; q += 2) { const a = x + p[q] / 120 * r, b = y - p[q + 1] / 120 * r; q ? g.lineTo(a, b) : g.moveTo(a, b); } g.closePath(); } }
  tint(i) { const D = this.D, L = this.s.lens; if (L) return rgb(lerpRamp(LENS, L[i])); const n = z => ((z === z ? z : 0) + D.clip) / (2 * D.clip); let c = lerpRamp(GROUND, (n(D.Z[i * D.k + D.j.density]) - 0.12) * 1.25); const w = clamp((n(D.Z[i * D.k + D.j.green]) - 0.5) * 2.6, 0, 0.78); return rgb([c[0] + (128 - c[0]) * w, c[1] + (176 - c[1]) * w, c[2] + (124 - c[2]) * w]); }

  paint() {
    const { D, s, W, Hh } = this, g = this.cv.getContext('2d'), z = this.v.z; if (!W || this.busy) return;
    g.setTransform(this.d, 0, 0, this.d, 0, 0); g.fillStyle = rgb([139, 184, 206]); g.fillRect(0, 0, W, Hh);
    const [ox, oy] = this.toScreen(-0.75, -0.75), im = s.lensRaster || (z > 24 ? this.smooth ||= relief(D, null, false) : this.base); g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high'; g.drawImage(im, ox, oy, im.width / PX * z, im.height / PX * z);
    const near = clamp((z - 13) / 9, 0, 1), [mx, my] = this.toMap(0, 0), [nx, ny] = this.toMap(W, Hh);
    const r0 = Math.max(0, Math.floor(my / H3) - 1), r1 = Math.min(D.rows - 1, Math.ceil(ny / H3) + 1), c0 = Math.max(0, Math.floor(mx) - 1), c1 = Math.min(D.cols - 1, Math.ceil(nx) + 1);
    const each = f => { for (let r = r0; r <= r1; r++) for (let c = c0; c <= c1; c++) { const i = D.at[r * D.cols + c]; if (i >= 0) { const p = this.toScreen(c + 0.5 * (r & 1), r * H3); f(i, p[0], p[1]); } } };
    if (near > 0) {                                      // the places themselves, with their real outlines
      g.globalAlpha = near; g.lineWidth = z > 40 ? 1 : 0.6; g.strokeStyle = 'rgba(60,52,44,.62)';
      each((i, x, y) => { g.fillStyle = this.tint(i); this.shape(g, i, x, y, z * 0.41); g.fill(); g.stroke(); }); g.globalAlpha = 1;
    }
    if (s.city >= 0) {                                   // one city's places on the map, everything else under tracing paper
      g.fillStyle = 'rgba(248,249,246,.62)'; g.fillRect(0, 0, W, Hh); g.fillStyle = RED; g.strokeStyle = '#fff'; g.lineWidth = 0.5;
      each((i, x, y) => { if (D.city[i] !== s.city) return; if (near > 0.5) { this.shape(g, i, x, y, z * 0.41); g.fill(); } else { g.beginPath(); g.arc(x, y, Math.max(1.6, z * 0.42), 0, 7); g.fill(); if (z > 5) g.stroke(); } });
    }
    if (s.year) {                                        // blank paper over whatever was not built yet
      g.fillStyle = '#fbfcfa'; const y = s.year; each((i, x, yy) => { const v = y[i]; if (v === 255) return; const a = clamp((1 - v / 250) * 1.5 - 0.08, 0, 1); if (a < 0.03) return; g.globalAlpha = a; g.beginPath(); g.arc(x, yy, z * 0.6, 0, 7); g.fill(); }); g.globalAlpha = 1;
    }
    this.boxes = [];
    if (z < 26) this.regions(g, z);
    if (s.sel >= 0 && !s.walk) for (const p of s.posts) this.path(g, s.sel, p.i, false);
    if (s.walk) { for (let i = 1; i < s.walk.length; i++) this.path(g, s.walk[i - 1], s.walk[i], true); for (const i of s.walk) if (i !== s.sel) { const [x, y] = this.toScreen(D.x(i), D.y(i)); g.beginPath(); g.arc(x, y, 4.5, 0, 7); g.fillStyle = '#ffd21f'; g.fill(); g.lineWidth = 1.6; g.strokeStyle = INK; g.stroke(); } }
    if (s.trail.length > 1) for (let i = 1; i < s.trail.length; i++) this.path(g, s.trail[i - 1], s.trail[i], true);
    if (z > 44) this.names(g, z, each);
    for (const p of s.posts) if (p.i !== s.sel) this.pin(g, p.i, 5, '#ffd21f', INK, D.short(p.i), D.cities[D.city[p.i]].name);
    if (s.hover >= 0 && s.hover !== s.sel) this.pin(g, s.hover, 4, '#fff', INK, D.short(s.hover), D.cities[D.city[s.hover]].name, true);
    if (s.target >= 0 && s.target !== s.sel) this.pin(g, s.target, 8, '#ffd21f', RED, D.short(s.target), D.cities[D.city[s.target]].name, true);
    if (s.sel >= 0) this.pin(g, s.sel, 8, RED, '#fff', D.short(s.sel), D.cities[D.city[s.sel]].name, true);
  }
  /* The opening: every place at its real position on Earth (each city enlarged so that it can be seen), then off to where it belongs by likeness. */
  intro(done) {
    const { D } = this, g = this.cv.getContext('2d'), p = this.pad, w = this.W - p.l - p.r, h = this.Hh - p.t - p.b, n = D.n, A = new Float32Array(n * 2), B = new Float32Array(n * 2), wait = new Float32Array(n), cs = D.cities;
    // crowded latitudes and longitudes get more room, but the order never changes: north stays north of south, west stays west of east
    const bend = (v, T) => { let i = 1; while (i < T.length - 1 && v > T[i][0]) i++; const [a, x] = T[i - 1], [b, y] = T[i]; return x + (y - x) * (v - a) / (b - a); };
    const sx = l => p.l + w * bend(l, [[-123, 0.05], [-99, 0.13], [-87, 0.17], [-70, 0.3], [-4, 0.37], [3, 0.44], [14, 0.545], [27, 0.6], [36, 0.71], [69, 0.77], [77, 0.83], [135, 0.89], [152, 0.96]]), sy = l => p.t + h * bend(l, [[-38, 0.88], [-33, 0.76], [19, 0.7], [34, 0.62], [38, 0.55], [42, 0.4], [46, 0.32], [49, 0.24], [53, 0.13], [60, 0.05]]), R = Math.min(w, h) * 0.05;
    const ext = cs.map((c, q) => { const r = []; for (let i = 0; i < n; i++) if (D.city[i] === q) r.push(Math.hypot((D.lon[i] - c.lon) * Math.cos(c.lat / 57.3), D.lat[i] - c.lat)); r.sort((a, b) => a - b); return r[r.length * 0.9 | 0] || 0.1; });
    const at = cs.map(c => [sx(c.lon), sy(c.lat)]);     // push crowded cities apart, Europe most of all
    for (let t = 0; t < 60; t++) for (let a = 0; a < at.length; a++) for (let b = 0; b < a; b++) { const dx = at[a][0] - at[b][0], dy = at[a][1] - at[b][1], d = Math.hypot(dx, dy) || 1, o = R * 1.9 - d; if (o > 0) { at[a][0] += dx / d * o / 2; at[a][1] += dy / d * o / 2; at[b][0] -= dx / d * o / 2; at[b][1] -= dy / d * o / 2; } }
    at.forEach(q => { q[0] = clamp(q[0], p.l + R, this.W - p.r - R); q[1] = clamp(q[1], p.t + R, this.Hh - p.b - R); });
    for (let i = 0; i < n; i++) { const c = D.city[i], k = R * 0.85 / ext[c]; let dx = (D.lon[i] - cs[c].lon) * Math.cos(cs[c].lat / 57.3) * k, dy = -(D.lat[i] - cs[c].lat) * k; const q = Math.hypot(dx, dy); if (q > R * 1.15) { dx *= R * 1.15 / q; dy *= R * 1.15 / q; } A[i * 2] = at[c][0] + dx; A[i * 2 + 1] = at[c][1] + dy; const s = this.toScreen(D.x(i), D.y(i)); B[i * 2] = s[0]; B[i * 2 + 1] = s[1]; wait[i] = 0.42 * (B[i * 2] - p.l) / w + 0.1 * ((i * 7919 % 997) / 997); }
    const tint = Array.from({ length: n }, (_, i) => this.tint(i)), order = Array.from(tint.keys()).sort((a, b) => (tint[a] < tint[b] ? -1 : 1)), t0 = performance.now(), HOLD = 1700, FLY = 3300, FADE = 900; let stop = false;
    const end = () => { if (stop) return; stop = true; this.busy = false; document.body.classList.remove('opening'); for (const e of ['pointerdown', 'keydown', 'wheel', 'hashchange']) removeEventListener(e, end); this.draw(); done?.(); };
    for (const e of ['pointerdown', 'keydown', 'wheel', 'hashchange']) addEventListener(e, end); this.busy = true; document.body.classList.add('opening');
    const f = now => {
      if (stop) return; const t = now - t0; if (t > HOLD + FLY + FADE) return end(); g.setTransform(this.d, 0, 0, this.d, 0, 0); g.globalAlpha = 1;
      const land = clamp((t - HOLD - FLY) / FADE, 0, 1); if (land > 0) { this.busy = false; this.paint(); this.busy = true; g.globalAlpha = 1 - land; } else { g.fillStyle = 'rgb(139,184,206)'; g.fillRect(0, 0, this.W, this.Hh); }
      const u = clamp((t - HOLD) / FLY, 0, 1), r = 1.1 + (this.v.z * 0.5 - 1.1) * u, z = Math.max(1.6, r * 2); let last = '';
      for (const i of order) { const q = clamp((u - wait[i]) / 0.48, 0, 1), e = q < 0.5 ? 4 * q ** 3 : 1 - (-2 * q + 2) ** 3 / 2, ax = A[i * 2], ay = A[i * 2 + 1], bx = B[i * 2], by = B[i * 2 + 1], b = Math.sin(Math.PI * e) * 0.12; if (tint[i] !== last) { last = tint[i]; g.fillStyle = last; } g.fillRect(ax + (bx - ax) * e - (by - ay) * b - r, ay + (by - ay) * e + (bx - ax) * b - r, z, z); }
      const a = clamp(t / 400, 0, 1) * clamp(1 - (t - HOLD) / 700, 0, 1); if (a > 0) { g.globalAlpha = a; g.fillStyle = INK; g.textAlign = 'center'; g.textBaseline = 'top'; g.font = `700 ${this.W < 760 ? 10 : 13}px "Istok Web", sans-serif`; cs.forEach((c, i) => g.fillText(c.name, at[i][0], at[i][1] + R * 0.98)); }
      g.globalAlpha = 1; requestAnimationFrame(f);
    }; requestAnimationFrame(f);
  }
  regions(g, z) {
    g.textAlign = 'center'; g.textBaseline = 'middle';
    for (const [name, x, y, n] of this.D.labels) {
      const [a, b] = this.toScreen(x, y), size = clamp(z * (1.0 + Math.sqrt(n) / 34), 11, 34); g.font = `italic 700 ${size}px "Gentium Book Plus", Georgia, serif`;
      const words = name.split(' '), lines = []; if (words.length > 2 || n < 900) { let l = ''; for (const w of words) { if (l && (l + ' ' + w).length > 11) { lines.push(l); l = w; } else l = l ? l + ' ' + w : w; } lines.push(l); } else lines.push(name);
      g.globalAlpha = clamp((26 - z) / 6, 0, 1) * (this.s.city >= 0 ? 0.55 : 1); g.strokeStyle = 'rgba(252,250,240,.72)'; g.lineWidth = size / 5; g.lineJoin = 'round'; g.fillStyle = '#2d3a46';
      lines.forEach((t, i) => { const yy = b + (i - (lines.length - 1) / 2) * size * 1.02; g.strokeText(t, a, yy); g.fillText(t, a, yy); });
    }
    g.globalAlpha = 1;
  }
  names(g, z, each) {
    g.textAlign = 'center'; g.textBaseline = 'top'; const a = clamp((z - 44) / 14, 0, 1), size = clamp(z / 7.4, 9, 15); g.lineJoin = 'round'; g.globalAlpha = a;
    each((i, x, y) => { const cut = (t, w) => { if (g.measureText(t).width <= w) return t; while (t.length > 2 && g.measureText(t + '…').width > w) t = t.slice(0, -1); return t.trimEnd() + '…'; };
      g.strokeStyle = 'rgba(250,248,240,.85)'; g.lineWidth = 3; g.font = `700 ${size}px "Istok Web", sans-serif`; const t = cut(this.D.short(i), z * 0.98); g.fillStyle = INK; g.strokeText(t, x, y + z * 0.12); g.fillText(t, x, y + z * 0.12);
      g.font = `${size * 0.86}px "Istok Web", sans-serif`; const c = this.D.cities[this.D.city[i]].name; g.fillStyle = '#44525f'; g.strokeText(c, x, y + z * 0.12 + size * 1.15); g.fillText(c, x, y + z * 0.12 + size * 1.15); }); g.globalAlpha = 1;
  }
  path(g, a, b, strong) {
    const D = this.D, [x0, y0] = this.toScreen(D.x(a), D.y(a)), [x1, y1] = this.toScreen(D.x(b), D.y(b)), dx = x1 - x0, dy = y1 - y0, k = 0.14;
    g.beginPath(); g.moveTo(x0, y0); g.quadraticCurveTo((x0 + x1) / 2 - dy * k, (y0 + y1) / 2 + dx * k, x1, y1); g.setLineDash([]); g.strokeStyle = 'rgba(255,255,255,.85)'; g.lineWidth = strong ? 5 : 3.4; g.stroke();
    g.setLineDash(strong ? [9, 5] : [3, 4]); g.strokeStyle = strong ? RED : INK; g.lineWidth = strong ? 2.6 : 1.4; g.stroke(); g.setLineDash([]);
  }
  pin(g, i, r, fill, ring, name, city, force) {
    const [x, y] = this.toScreen(this.D.x(i), this.D.y(i)); g.beginPath(); g.arc(x, y, r, 0, 7); g.fillStyle = fill; g.fill(); g.lineWidth = 2; g.strokeStyle = ring; g.stroke(); if (ring === '#fff') { g.beginPath(); g.arc(x, y, r + 1.6, 0, 7); g.lineWidth = 1.2; g.strokeStyle = INK; g.stroke(); }
    g.font = '700 13px "Istok Web", sans-serif'; const t = name.length > 30 ? name.slice(0, 29) + '…' : name, w = Math.max(g.measureText(t).width, g.measureText(city).width) + 12, h = 34;
    const spots = [[x + r + 5, y - h / 2], [x - r - 5 - w, y - h / 2], [x - w / 2, y - r - 5 - h], [x - w / 2, y + r + 5]], free = ([a, b]) => a > this.pad.l && a + w < this.W - this.pad.r && !this.boxes.some(q => a < q[0] + q[2] && a + w > q[0] && b < q[1] + q[3] && b + h > q[1]);
    const p = spots.find(free) || (force ? spots[0] : null); if (!p) return; this.boxes.push([p[0], p[1], w, h]);
    g.fillStyle = 'rgba(255,255,255,.93)'; g.beginPath(); g.roundRect(p[0], p[1], w, h, 2); g.fill(); g.fillStyle = INK; g.textAlign = 'left'; g.textBaseline = 'alphabetic'; g.fillText(t, p[0] + 6, p[1] + 15); g.font = '12px "Istok Web", sans-serif'; g.fillStyle = '#44525f'; g.fillText(city, p[0] + 6, p[1] + 28);
  }

  bind() {
    const cv = this.cv, P = new Map(); let moved = 0, last = null;
    const at = e => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    const zoom = (px, py, f) => { cancelAnimationFrame(this.anim); this.home = false; const [x, y] = this.toMap(px, py); this.v.z = clamp(this.v.z * f, this.min * 0.8, 150); const [a, b] = this.mid; this.v.x = x + 0.5 - (px - a) / this.v.z; this.v.y = y + 0.5 - (py - b) / this.v.z; this.keep(); this.draw(); }; this.zoom = f => zoom(...this.mid, f);
    cv.addEventListener('wheel', e => { e.preventDefault(); zoom(...at(e), Math.exp(-e.deltaY * (e.ctrlKey ? 0.012 : 0.0022))); }, { passive: false });
    cv.addEventListener('pointerdown', e => { cv.setPointerCapture(e.pointerId); P.set(e.pointerId, at(e)); moved = P.size > 1 ? 99 : 0; last = null; cancelAnimationFrame(this.anim); });
    cv.addEventListener('pointermove', e => {
      const q = at(e); if (!P.has(e.pointerId)) { const i = this.hit(...q); if (i !== this.s.hover) { this.s.hover = i; cv.style.cursor = i >= 0 ? 'pointer' : 'grab'; this.draw(); } return; }
      const o = P.get(e.pointerId); P.set(e.pointerId, q);
      if (P.size === 1) { moved += Math.hypot(q[0] - o[0], q[1] - o[1]); if (moved > 4) { this.home = false; this.v.x -= (q[0] - o[0]) / this.v.z; this.v.y -= (q[1] - o[1]) / this.v.z; this.keep(); this.draw(); } }
      else { const [a, b] = [...P.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]), c = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]; if (last) { this.v.x -= (c[0] - last.c[0]) / this.v.z; this.v.y -= (c[1] - last.c[1]) / this.v.z; zoom(...c, d / last.d); } last = { d, c }; }
    });
    const up = e => { if (P.delete(e.pointerId) && e.type === 'pointerup' && moved <= 4) { const i = this.hit(...at(e)); if (i >= 0) this.on(i); } last = null; };
    cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up); cv.addEventListener('pointerleave', () => { if (this.s.hover >= 0) { this.s.hover = -1; this.draw(); } });
    cv.addEventListener('keydown', e => { const s = 60 / this.v.z, k = { ArrowLeft: [-s, 0], ArrowRight: [s, 0], ArrowUp: [0, -s], ArrowDown: [0, s] }[e.key]; if (k) { this.home = false; this.v.x += k[0]; this.v.y += k[1]; this.keep(); this.draw(); } else if (e.key === '+' || e.key === '=') this.zoom(1.4); else if (e.key === '-') this.zoom(1 / 1.4); else if (e.key === '0') this.fit(); else if (e.key === 'Enter') { const i = this.hit(...this.mid); if (i >= 0) this.on(i); } else return; e.preventDefault(); });
  }
  keep() { this.v.x = clamp(this.v.x, 0, this.w); this.v.y = clamp(this.v.y, 0, this.h); }
}
