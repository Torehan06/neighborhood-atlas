/* A typical 240 m square of a place, built from its measures like an architect's massing model. Not a picture of the real streets:
   every count, height, share and distance in it comes from a number, the arrangement is made up (seeded, so a place always looks the same). */
export const SIDE = 240, AREA = (SIDE / 1000) ** 2, REACH = Math.PI * 0.8 * 0.8;
const h01 = (s, a, b = 0) => { let x = (s ^ Math.imul(a + 1, 0x9E3779B1) ^ Math.imul(b + 1, 0x85EBCA6B)) >>> 0; x = Math.imul(x ^ x >>> 15, 0x2C1B3C6D); x = Math.imul(x ^ x >>> 12, 0x297A2D39); return ((x ^ x >>> 15) >>> 0) / 4294967296; };
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));

/* p: raw measures by id, plus fp (typical building footprint, m²; 0 if unknown). Pure, so it can be tested. */
export function plan(p, seed) {
  const v = (k, d) => (p[k] == null || Number.isNaN(p[k]) ? d : p[k]);
  const gap = clamp(1000 / Math.sqrt(Math.max(v('streets', 60), 4)), 42, 260), main = v('road', 0) >= 50;
  const cuts = ax => { const c = [], off = gap * (0.25 + 0.5 * h01(seed, 11 + ax)); for (let q = off, i = 0; q < SIDE - 12; q += gap, i++) c.push(clamp(q + (h01(seed, 20 + ax, i) - 0.5) * gap * 0.22, 9, SIDE - 9)); return c; };
  const X = cuts(0), Y = cuts(1), w = i => (main && i === 0 ? 11 : gap < 70 ? 2.6 : 4.2), wy = gap < 70 ? 2.6 : 4.2;
  const span = (c, wd) => { const e = [[0, 0], ...c.map((q, i) => [q, wd(i)]), [SIDE, 0]], o = []; for (let i = 1; i < e.length; i++) { const a = e[i - 1][0] + e[i - 1][1], b = e[i][0] - e[i][1]; if (b - a > 4) o.push([a, b]); } return o; };
  const xs = span(X, w), ys = span(Y, () => wy), blocks = [];
  xs.forEach(([x0, x1], i) => ys.forEach(([y0, y1], j) => blocks.push({ x0, x1, y0, y1, a: (x1 - x0) * (y1 - y0), r: h01(seed, 40 + i, j) })));
  // green: whole blocks first, then a strip of one more, until the share is right
  let need = clamp(v('green', 0) / 100, 0, 0.92) * SIDE * SIDE; const parks = [], plots = [];
  for (const b of [...blocks].sort((a, c) => a.r - c.r)) {
    if (need <= 60) { plots.push(b); continue; }
    if (need >= b.a) { parks.push(b); need -= b.a; continue; }
    const cut = b.y0 + (b.y1 - b.y0) * need / b.a; parks.push({ ...b, y1: cut, a: need }); need = 0; if (b.y1 - cut > 8) plots.push({ ...b, y0: cut + 1, a: (b.x1 - b.x0) * (b.y1 - cut - 1) });
  }
  const free = plots.reduce((s, b) => s + b.a, 0) || 1, built = clamp(v('cover', 25) / 100, 0, 0.9) * SIDE * SIDE, fill = clamp(built / free, 0.015, 0.92);
  const mean = Math.max(2.6, v('height', 6)), foot = clamp(p.fp || (mean > 14 ? 260 : 130), 55, 1600), lot = Math.max(foot / fill, 60), B = [];
  for (const [bi, b] of plots.entries()) {
    const W = b.x1 - b.x0, H = b.y1 - b.y0, c = Math.max(1, Math.round(W / Math.sqrt(lot))), r = Math.max(1, Math.round(b.a / lot / c)), cw = W / c, ch = H / r, s = Math.sqrt(fill);
    for (let i = 0; i < c; i++) for (let j = 0; j < r; j++) {
      const q = bi * 997 + i * 31 + j, u = h01(seed, 60, q), t = h01(seed, 61, q), sx = clamp(s * (0.9 + 0.2 * u), 0.08, 0.985), sy = clamp(fill / sx, 0.08, 0.985);
      const px = c > 1 ? h01(seed, 63, q) : 0.5, bw = cw * sx, bh = ch * sy, x = b.x0 + i * cw + (cw - bw) * px, y = b.y0 + j * ch + (ch - bh) * (r > 1 ? (j ? 1 : 0) : 0.5);
      B.push({ x, y, w: bw, d: bh, h: Math.max(2.5, mean * (0.72 + 0.56 * t)), old: h01(seed, 62, q) < v('old', 50) / 100, r: h01(seed, 64, q), eat: 0 });
    }
  }
  const eats = Math.round(v('lively', 0) * AREA / REACH);
  [...B].sort((a, b) => a.r - b.r).slice(0, eats).forEach(b => { b.eat = 1; }); const spare = Math.max(0, eats - B.length);
  const people = Math.round(v('density', 0) * AREA / 10), P = [];
  for (let i = 0; i < Math.min(people, 700); i++) {     // on the streets and in the parks, one for every ten residents
    const a = h01(seed, 80, i), b = h01(seed, 81, i), park = parks.length && h01(seed, 82, i) < 0.3 ? parks[h01(seed, 83, i) * parks.length | 0] : null;
    if (park) P.push([park.x0 + a * (park.x1 - park.x0), park.y0 + b * (park.y1 - park.y0)]);
    else { const l = h01(seed, 84, i) * (X.length + Y.length) | 0; P.push(l < X.length ? [X[l] + (a - 0.5) * 2 * w(l) * 0.9, b * SIDE] : Y.length ? [b * SIDE, Y[l - X.length] + (a - 0.5) * 2 * wy * 0.9] : [a * SIDE, b * SIDE]); }
  }
  const T = []; parks.forEach((k, pi) => { const m = Math.min(90, Math.round(k.a / 95)); for (let i = 0; i < m; i++) T.push([k.x0 + 2 + h01(seed, 90 + pi, i) * Math.max(0, k.x1 - k.x0 - 4), k.y0 + 2 + h01(seed, 190 + pi, i) * Math.max(0, k.y1 - k.y0 - 4), 2.2 + 2.2 * h01(seed, 290 + pi, i)]); });
  return { X, Y, w, wy, main, parks, buildings: B, people: P, trees: T, eats, spare, station: v('rail', 0) >= 50, slope: v('slope', 0), mean };
}

const INK = '#22303f';
const TONE = { new: ['#fdfdfb', '#d9dee2', '#b9c3cb'], old: ['#e9c9b4', '#cf9d83', '#ad7b65'] };

/* One square on its own, as large as the canvas allows. */
export function draw(canvas, p, seed) {
  const f = fit(canvas); if (!f) return null; const [g, W, H] = f, S = plan(p, seed), tan = Math.tan(Math.min(S.slope, 24) * Math.PI / 180), top = Math.max(...S.buildings.map(b => b.h), 10) * 1.05;
  const k = Math.min((W - 12) / (2 * SIDE * C), (H - 14) / (2 * SIDE * N + top * 0.92 + SIDE * tan * 0.6)); paint(g, S, k, W / 2, H - 8 - 2 * SIDE * N * k, tan); return S;
}
/* Up to nine squares side by side. Returns where each one is on the canvas. Slopes are left out so that the squares meet. */
export function drawCity(canvas, pieces, pad) {
  const f = fit(canvas); if (!f) return []; const [g, W, H] = f, step = SIDE + 16, plans = pieces.map(q => q && plan({ ...q.p, slope: 0 }, q.seed)), top = Math.max(30, ...plans.filter(Boolean).map(s => Math.max(...s.buildings.map(b => b.h), 0)));
  const L = 3 * step - 16, w = W - pad.l - pad.r, h = H - pad.t - pad.b, k = Math.min(w / (2 * L * C), h / (2 * L * N + top)), ox = pad.l + w / 2, oy = pad.t + (h - 2 * L * N * k) / 2 + top * k * 0.4, out = [];
  for (const q of [0, 1, 3, 2, 4, 6, 5, 7, 8]) {
    const a = q % 3, b = q / 3 | 0, x = ox + (a - b) * step * C * k, y = oy + (a + b) * step * N * k; out[q] = [x, y + SIDE * N * k, SIDE * k];
    if (plans[q]) paint(g, plans[q], k, x, y, 0); else { g.beginPath(); [[0, 0], [SIDE, 0], [SIDE, SIDE], [0, SIDE]].forEach(([u, v], i) => g[i ? 'lineTo' : 'moveTo'](x + (u - v) * C * k, y + (u + v) * N * k)); g.closePath(); g.fillStyle = 'rgba(255,255,255,.35)'; g.fill(); g.setLineDash([5, 5]); g.strokeStyle = '#fff'; g.lineWidth = 1.5; g.stroke(); g.setLineDash([]); }
  }
  return out;
}
const C = Math.cos(Math.PI / 6), N = 0.5;
function fit(canvas) {
  const dpr = Math.min(2, window.devicePixelRatio || 1), W = canvas.clientWidth, H = canvas.clientHeight; if (!W || !H) return null;
  if (canvas.width !== W * dpr || canvas.height !== H * dpr) { canvas.width = W * dpr; canvas.height = H * dpr; }
  const g = canvas.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H); return [g, W, H];
}
function paint(g, S, k, ox, oy, tan) {
  const lift = (x, y) => (SIDE - (x + y) / 2) * tan, pt = (x, y, z = 0) => [ox + (x - y) * C * k, oy + (x + y) * N * k - (z + lift(x, y)) * k * 0.92];
  const poly = (pts, fill, stroke) => { g.beginPath(); pts.forEach((q, i) => (i ? g.lineTo(q[0], q[1]) : g.moveTo(q[0], q[1]))); g.closePath(); if (fill) { g.fillStyle = fill; g.fill(); } if (stroke) { g.strokeStyle = stroke; g.stroke(); } };
  const flat = (x0, y0, x1, y1, c) => poly([pt(x0, y0), pt(x1, y0), pt(x1, y1), pt(x0, y1)], c);
  g.lineJoin = 'round'; g.lineWidth = 0.6;
  const low = (x, y) => { const q = pt(x, y); return [q[0], pt(SIDE, SIDE)[1] + (x + y - 2 * SIDE) * N * k + 7 * k]; };
  poly([pt(0, SIDE), pt(SIDE, SIDE), low(SIDE, SIDE), low(0, SIDE)], '#a9b4ab'); poly([pt(SIDE, 0), pt(SIDE, SIDE), low(SIDE, SIDE), low(SIDE, 0)], '#8f9c95');
  flat(0, 0, SIDE, SIDE, '#dfe5da');
  S.X.forEach((x, i) => flat(x - S.w(i), 0, x + S.w(i), SIDE, S.main && !i ? '#f3c64b' : '#fbfcfb')); S.Y.forEach(y => flat(0, y - S.wy, SIDE, y + S.wy, '#fbfcfb'));
  S.parks.forEach(b => flat(b.x0, b.y0, b.x1, b.y1, '#a9cf97'));
  const items = [...S.buildings.map(b => ({ z: b.x + b.y + (b.w + b.d) / 2, b })), ...S.trees.map(t => ({ z: t[0] + t[1], t })), ...S.people.map(q => ({ z: q[0] + q[1], q }))];
  if (S.station) { const x = clamp((S.X[0] ?? 120) + 7, 6, SIDE - 26), y = clamp((S.Y[S.Y.length - 1] ?? 120) + 5, 6, SIDE - 20); items.push({ z: 1e6, s: [x, y] }); }
  items.sort((a, b) => a.z - b.z); const line = k > 0.9;
  for (const it of items) {
    if (it.b) {
      const { x, y, w, d, h, old, eat } = it.b, [t, l, r] = old ? TONE.old : TONE.new, X = x + w, Y = y + d; g.lineWidth = 0.5;
      const box = (z0, z1, L, R) => { poly([pt(x, Y, z0), pt(X, Y, z0), pt(X, Y, z1), pt(x, Y, z1)], L); poly([pt(X, y, z0), pt(X, Y, z0), pt(X, Y, z1), pt(X, y, z1)], R); };
      box(0, h, l, r); poly([pt(x, y, h), pt(X, y, h), pt(X, Y, h), pt(x, Y, h)], t, 'rgba(34,48,63,.32)');
      if (line && h > 5) { g.strokeStyle = 'rgba(34,48,63,.16)'; g.beginPath(); for (let z = 3.2; z < h - 1; z += 3.2) { const a = pt(x, Y, z), b = pt(X, Y, z), c = pt(X, y, z); g.moveTo(...a); g.lineTo(...b); g.lineTo(...c); } g.stroke(); }
      if (eat) box(0, Math.min(3.4, h), '#d3222a', '#a8151d');
    } else if (it.t) { const [x, y, r] = it.t, a = pt(x, y, r * 1.5), R = r * k * 1.15; g.fillStyle = '#4d8a55'; g.beginPath(); g.arc(a[0], a[1], R, 0, 7); g.fill(); g.fillStyle = '#6fa868'; g.beginPath(); g.arc(a[0] - R * 0.25, a[1] - R * 0.3, R * 0.62, 0, 7); g.fill(); }
    else if (it.q) { const a = pt(it.q[0], it.q[1], 1); g.fillStyle = INK; g.beginPath(); g.arc(a[0], a[1], Math.max(0.8, k * 0.85), 0, 7); g.fill(); }
    else { const a = pt(it.s[0], it.s[1]), u = clamp(k * 13, 13, 22); g.strokeStyle = INK; g.lineWidth = 1.6; g.beginPath(); g.moveTo(a[0], a[1]); g.lineTo(a[0], a[1] - u * 1.7); g.stroke(); g.fillStyle = '#1f5fae'; g.fillRect(a[0] - u / 2, a[1] - u * 2.5, u, u); g.fillStyle = '#fff'; const q = u / 14, bx = a[0], by = a[1] - u * 2; g.fillRect(bx - 4 * q, by - 4.5 * q, 8 * q, 7 * q); g.fillStyle = '#1f5fae'; g.fillRect(bx - 3 * q, by - 3.3 * q, 6 * q, 2.6 * q); g.fillStyle = '#fff'; g.fillRect(bx - 4 * q, by + 3.2 * q, 2 * q, 1.4 * q); g.fillRect(bx + 2 * q, by + 3.2 * q, 2 * q, 1.4 * q); }
  }
}

export function describe(S) {
  const parts = [`${S.buildings.length} buildings averaging ${Math.round(S.mean)} metres`, `${S.eats} places to eat or drink`, S.parks.length ? 'a green area' : 'no public green', S.station ? 'a station nearby' : 'no station for most residents'];
  return `Model of a typical 240 metre square: ${parts.join(', ')}.`;
}
