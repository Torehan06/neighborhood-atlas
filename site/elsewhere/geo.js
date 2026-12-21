/* A real map of one city, lettered with the names of another. Same gestures as the landscape. */
import { clamp } from './core.js';
const INK = '#1c2b3a', RED = '#d3222a';
const RAMP = [[92, 28, 74], [168, 58, 80], [222, 130, 84], [241, 201, 133], [246, 238, 214]];
export const shade = t => { t = clamp(t, 0, 1) * (RAMP.length - 1); const i = Math.min(RAMP.length - 2, t | 0), f = t - i; return `rgb(${RAMP[i].map((v, q) => v + (RAMP[i + 1][q] - v) * f | 0)})`; };

export class CityMap {
  constructor(canvas, D, on) { this.cv = canvas; this.D = D; this.on = on; this.cache = {}; this.hover = -1; this.sel = -1; this.v = { x: 0, y: 0, z: 1 }; this.pad = { l: 0, r: 0, t: 0, b: 0 }; this.bind(); new ResizeObserver(() => { if (this.shapes) { this.size(); this.fit(); } }).observe(canvas); }
  size() { const d = Math.min(2, devicePixelRatio || 1); this.W = this.cv.clientWidth; this.H = this.cv.clientHeight; this.cv.width = this.W * d; this.cv.height = this.H * d; this.d = d; }
  async load(c, base) {
    const D = this.D, slug = D.cities[c].slug, r = this.cache[slug] ||= fetch(new URL(`${slug}/map.json`, base)).then(q => { if (!q.ok) throw new Error(`${slug}/map.json: ${q.status}`); return q.json(); }); const m = await r, k = Math.cos(D.cities[c].lat / 57.29578), G = m.geom;
    this.city = c; this.shapes = []; let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    m.u.id.forEach((id, q) => { const p = new Path2D(), i = D.find(`${slug}/${id}`); let bx0 = 1e9, bx1 = -1e9, by0 = 1e9, by1 = -1e9;
      for (const poly of G.g[q]) for (const ring of poly) { let x = 0, y = 0; for (let e = 0; e < ring.length; e += 2) { x += ring[e]; y += ring[e + 1]; const X = (G.origin[0] + x / G.scale) * k * 1000, Y = -(G.origin[1] + y / G.scale) * 1000; e ? p.lineTo(X, Y) : p.moveTo(X, Y); bx0 = Math.min(bx0, X); bx1 = Math.max(bx1, X); by0 = Math.min(by0, Y); by1 = Math.max(by1, Y); } p.closePath(); }
      this.shapes.push({ p, i, b: [bx0, by0, bx1, by1] }); if (i >= 0) { x0 = Math.min(x0, bx0); x1 = Math.max(x1, bx1); y0 = Math.min(y0, by0); y1 = Math.max(y1, by1); } });
    this.k = k; this.box = [x0, y0, x1, y1]; this.size(); this.fit();
  }
  set(o) { Object.assign(this, o); this.draw(); }
  xy(i) { return [this.D.lon[i] * this.k * 1000, -this.D.lat[i] * 1000]; }
  fit() { const [a, b, c, d] = this.box, p = this.pad; this.min = Math.min((this.W - p.l - p.r) / (c - a), (this.H - p.t - p.b) / (d - b)) * 0.93; this.v = { x: (a + c) / 2, y: (b + d) / 2, z: this.min }; this.draw(); }
  get mid() { const p = this.pad; return [(p.l + this.W - p.r) / 2, (p.t + this.H - p.b) / 2]; }
  scr(x, y) { const [a, b] = this.mid; return [(x - this.v.x) * this.v.z + a, (y - this.v.y) * this.v.z + b]; }
  un(px, py) { const [a, b] = this.mid; return [(px - a) / this.v.z + this.v.x, (py - b) / this.v.z + this.v.y]; }
  hit(px, py) { if (!this.shapes) return -1; const [x, y] = this.un(px, py), g = this.cv.getContext('2d'); g.setTransform(1, 0, 0, 1, 0, 0); const s = this.shapes.find(q => q.i >= 0 && x >= q.b[0] && x <= q.b[2] && y >= q.b[1] && y <= q.b[3] && g.isPointInPath(q.p, x, y, 'evenodd')); return s ? s.i : -1; }
  draw() { if (!this.q) this.q = requestAnimationFrame(() => { this.q = 0; this.paint(); }); }
  paint() {
    if (!this.shapes || !this.W || !this.color) return; const { D } = this, g = this.cv.getContext('2d'), z = this.v.z, d = this.d, [a, b] = this.mid;
    g.setTransform(d, 0, 0, d, 0, 0); g.fillStyle = '#dfe8ea'; g.fillRect(0, 0, this.W, this.H);
    g.setTransform(d * z, 0, 0, d * z, d * (a - this.v.x * z), d * (b - this.v.y * z)); g.lineJoin = 'round'; g.lineWidth = 0.6 / z; g.strokeStyle = 'rgba(255,255,255,.55)';
    for (const s of this.shapes) { g.fillStyle = s.i < 0 ? '#ccd6d8' : this.color(s.i); g.fill(s.p, 'evenodd'); g.stroke(s.p); }
    for (const [i, c, w] of [[this.hover, '#fff', 2.5], [this.sel, RED, 3.5]]) { const s = i >= 0 && this.shapes.find(q => q.i === i); if (s) { g.strokeStyle = c; g.lineWidth = w / z; g.stroke(s.p); } }
    g.setTransform(d, 0, 0, d, 0, 0); const used = []; g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineJoin = 'round'; const zoom = z / this.min;
    const room = (x, y, w, h) => { const q = [x - w / 2, y - h / 2, x + w / 2, y + h / 2]; if (q[0] < this.pad.l || q[2] > this.W || used.some(u => q[0] < u[2] && q[2] > u[0] && q[1] < u[3] && q[3] > u[1])) return false; used.push(q); return true; };
    const put = (big, small, x, y, s, force) => { g.font = `italic 700 ${s}px "Gentium Book Plus", Georgia, serif`; const w1 = g.measureText(big).width; g.font = `${Math.max(11, s * 0.62)}px "Istok Web", sans-serif`; const w2 = g.measureText(small).width; if (!room(x, y, Math.max(w1, w2) + 10, s * 1.95) && !force) return; g.strokeStyle = 'rgba(255,255,255,.9)'; g.lineWidth = 4; g.fillStyle = '#33424f'; g.strokeText(small, x, y + s * 0.62); g.fillText(small, x, y + s * 0.62); g.font = `italic 700 ${s}px "Gentium Book Plus", Georgia, serif`; g.fillStyle = INK; g.strokeText(big, x, y - s * 0.26); g.fillText(big, x, y - s * 0.26); };
    for (const [n, m] of (this.marks || []).entries()) { const [x, y] = this.scr(...this.xy(m.i)); g.beginPath(); g.arc(x, y, 7, 0, 7); g.fillStyle = '#ffd21f'; g.fill(); g.lineWidth = 2; g.strokeStyle = INK; g.stroke(); put(m.big, m.small, x, y - 26, 17, !n); }
    if (this.hover >= 0 && this.tip) { const t = this.tip(this.hover), [x, y] = this.scr(...this.xy(this.hover)); put(t[0], t[1], clamp(x, this.pad.l + 90, this.W - 90), Math.max(30, y - 4), 20, true); }
    for (const l of this.labels || []) { const c = l.members.reduce((s, i) => { const q = this.xy(i), w = D.pop[i]; return [s[0] + q[0] * w, s[1] + q[1] * w, s[2] + w]; }, [0, 0, 0]), [x, y] = this.scr(c[0] / c[2], c[1] / c[2]); if (x > this.pad.l && x < this.W && y > 0 && y < this.H) put(l.big, l.small, x, y, clamp(13 + Math.sqrt(l.pop) / 75 + (zoom - 1) * 1.5, 14, 27)); }
    if (zoom > 4.5 && this.tip) for (const s of this.shapes) if (s.i >= 0 && (s.b[2] - s.b[0]) * z > 70) { const [x, y] = this.scr(...this.xy(s.i)); if (x > this.pad.l && x < this.W && y > 0 && y < this.H) { const t = this.tip(s.i); put(t[0], t[1], x, y, 14); } }
  }
  zoom(f, at = this.mid) { const [x, y] = this.un(...at); this.v.z = clamp(this.v.z * f, this.min * 0.7, this.min * 60); const [a, b] = this.mid; this.v.x = x - (at[0] - a) / this.v.z; this.v.y = y - (at[1] - b) / this.v.z; this.draw(); }
  bind() {
    const cv = this.cv, P = new Map(); let moved = 0, last = null; const at = e => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }, on = () => cv.dataset.as === 'geo';
    cv.addEventListener('wheel', e => { if (!on()) return; e.preventDefault(); this.zoom(Math.exp(-e.deltaY * (e.ctrlKey ? 0.012 : 0.0022)), at(e)); }, { passive: false });
    cv.addEventListener('pointerdown', e => { if (!on()) return; cv.setPointerCapture(e.pointerId); P.set(e.pointerId, at(e)); moved = P.size > 1 ? 99 : 0; last = null; });
    cv.addEventListener('pointermove', e => { if (!on()) return; const q = at(e); if (!P.has(e.pointerId)) { const i = this.hit(...q); if (i !== this.hover) { this.hover = i; cv.style.cursor = i >= 0 ? 'pointer' : 'grab'; this.draw(); } return; }
      const o = P.get(e.pointerId); P.set(e.pointerId, q); if (P.size === 1) { moved += Math.hypot(q[0] - o[0], q[1] - o[1]); if (moved > 4) { this.v.x -= (q[0] - o[0]) / this.v.z; this.v.y -= (q[1] - o[1]) / this.v.z; this.draw(); } } else { const [a, b] = [...P.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]), c = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]; if (last) this.zoom(d / last, c); last = d; } });
    const up = e => { if (!on()) return; if (P.delete(e.pointerId) && e.type === 'pointerup' && moved <= 4) { const i = this.hit(...at(e)); if (i >= 0) this.on(i); } last = null; }; cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
    cv.addEventListener('keydown', e => { if (!on()) return; const s = 60 / this.v.z, k = { ArrowLeft: [-s, 0], ArrowRight: [s, 0], ArrowUp: [0, -s], ArrowDown: [0, s] }[e.key]; if (k) { this.v.x += k[0]; this.v.y += k[1]; this.draw(); } else if (e.key === '+' || e.key === '=') this.zoom(1.4); else if (e.key === '-') this.zoom(1 / 1.4); else if (e.key === 'Enter') { const i = this.hit(...this.mid); if (i >= 0) this.on(i); } else return; e.preventDefault(); });
  }
}
