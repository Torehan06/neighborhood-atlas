/* Elsewhere: data and arithmetic. No DOM, so pipeline/elsewhere_test.mjs runs the same code in node.
   A place is an index 0..n-1. z = its standardised measures, the space in which places are compared (see pipeline/elsewhere.py). */
const NULL = 65535;

/* Words for each measure: name, unit formatter, what "more" and "less" of it are called. */
export const WORDS = {
  density: { name: 'People', f: v => `${sig(v)} per km²`, more: 'more crowded', less: 'fewer people' },
  height: { name: 'Building height', f: v => `${v.toFixed(v < 10 ? 1 : 0)} m`, more: 'taller', less: 'lower' },
  cover: { name: 'Ground built on', f: v => `${Math.round(v)}%`, more: 'more built up', less: 'more open' },
  green: { name: 'Public green', f: v => `${v < 0.05 ? 0 : v < 1 ? v.toFixed(1) : Math.round(v)}%`, more: 'greener', less: 'less green' },
  streets: { name: 'Street corners', f: v => `${sig(v)} per km²`, more: 'finer streets', less: 'coarser streets' },
  lively: { name: 'Places to eat and drink', f: v => `${sig(v)} within 800 m`, more: 'livelier', less: 'quieter' },
  daily: { name: 'Everyday places', f: v => `${sig(v)} within 800 m`, more: 'more on the doorstep', less: 'less on the doorstep' },
  rail: { name: 'Near a station', f: v => `${Math.round(v)}% of people`, more: 'closer to rail', less: 'further from rail' },
  road: { name: 'On a main road', f: v => `${Math.round(v)}% of people`, more: 'more main roads', less: 'fewer main roads' },
  slope: { name: 'Slope', f: v => `${v.toFixed(1)}°`, more: 'steeper', less: 'flatter' },
  old: { name: 'Built by 1975', f: v => `${Math.round(v)}%`, more: 'older', less: 'newer' },
  heat: { name: 'Summer heat', f: v => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(1)} °C vs its city`, more: 'hotter for its city', less: 'cooler for its city' },
};
function sig(v) { const p = v >= 1000 ? 100 : v >= 100 ? 10 : 1; return (Math.round(v / p) * p).toLocaleString('en'); }

const FWD = { log: v => Math.log1p(Math.max(v, 0)), sqrt: v => Math.sqrt(Math.max(v, 0)), lin: v => v };
const INV = { log: Math.expm1, sqrt: v => Math.max(v, 0) ** 2, lin: v => v };
const PERCENT = new Set(['cover', 'green', 'rail', 'road', 'old']);

export function build(index, values, shapes) {
  const n = index.n, M = index.measures, k = M.length;
  let o = 0; const take = (T, len) => { const a = new T(values, o, len); o += a.byteLength; return a; };
  const pop = take(Uint32Array, n), lat = take(Float32Array, n), lon = take(Float32Array, n);
  const raw = take(Uint16Array, n * k), fp = take(Uint16Array, n), cell = take(Uint16Array, n), twin = take(Uint16Array, n), lone = take(Uint16Array, n);
  const city = new Uint8Array(n); { let i = 0; index.count.forEach((c, ci) => { city.fill(ci, i, i + c); i += c; }); }
  const toZ = (j, v) => clamp((FWD[M[j].t](v) - M[j].mu) / M[j].sd, -index.clip, index.clip);
  const fromZ = (j, z) => { const v = INV[M[j].t](z * M[j].sd + M[j].mu); return PERCENT.has(M[j].id) ? clamp(v, 0, 100) : M[j].id === 'heat' ? v : Math.max(0, v); };
  const Z = new Float32Array(n * k);
  const value = (i, j) => { const q = raw[j * n + i]; return q === NULL ? null : (q - M[j].off) / M[j].scale; };
  for (let i = 0; i < n; i++) for (let j = 0; j < k; j++) { const v = value(i, j); Z[i * k + j] = v == null ? NaN : toZ(j, v); }
  const at = new Int32Array(index.cols * index.rows).fill(-1); for (let i = 0; i < n; i++) at[cell[i]] = i;
  const outlines = shapes ? unpack(shapes, n) : null;
  const D = {
    ...index, M, k, pop, lat, lon, fp, cell, twin, city, Z, at, outlines, toZ, fromZ, value,
    loneOf: i => lone[i] / 10000,
    x: i => cell[i] % index.cols + 0.5 * ((cell[i] / index.cols | 0) & 1), y: i => (cell[i] / index.cols | 0) * Math.sqrt(3) / 2,
    zOf: i => Z.slice(i * k, i * k + k), j: Object.fromEntries(M.map((m, j) => [m.id, j])),
    short: i => (index.en[i] || index.name[i]).split(' · ')[0],
    title: i => index.en[i] || index.name[i], native: i => (index.en[i] ? index.name[i] : ''),
    where: i => { const c = index.cities[city[i]], g = c.groups[index.g[i]]; return g && g !== index.name[i] && g !== c.name ? `${g}, ${c.name}` : c.name; },
    key: i => `${index.cities[city[i]].slug}/${index.id[i]}`,
    kind: i => index.kinds.name[index.kinds.of.charCodeAt(i) - 97],
  };
  let map = null; D.find = key => { if (!map) { map = new Map(); for (let i = 0; i < n; i++) map.set(D.key(i), i); } return map.get(key) ?? -1; };
  return D;
}

function unpack(buf, n) {
  const hl = new DataView(buf).getUint32(0, true), h = new Uint8Array(buf, 4, hl), b = new Int8Array(buf, 4 + hl), out = new Array(n);
  let p = 0, q = 0;
  for (let i = 0; i < n; i++) { const r = []; for (let c = h[p++]; c > 0; c--) { const len = h[p++] * 2; r.push(b.subarray(q, q + len)); q += len; } out[i] = r; }
  return out;
}

export const clamp = (x, a, b) => Math.min(b, Math.max(a, x));

/* Weighted root mean square difference over the measures both have. */
export function distance(D, z, i) {
  let s = 0, w = 0; const o = i * D.k;
  for (let j = 0; j < D.k; j++) { const d = z[j] - D.Z[o + j]; if (d === d) { s += D.M[j].w * d * d; w += D.M[j].w; } }
  return w ? Math.sqrt(s / w) : 9;
}

/* The closest places to a profile. opts: skip (Set of places), city (only there), notCity, per (at most this many per city) */
export function nearest(D, z, count, { skip, city, notCity, per } = {}) {
  const all = [];
  for (let i = 0; i < D.n; i++) {
    if (city != null && D.city[i] !== city || notCity != null && D.city[i] === notCity || skip?.has(i)) continue;
    all.push([distance(D, z, i), i]);
  }
  all.sort((a, b) => a[0] - b[0]);
  if (!per) return all.slice(0, count).map(([d, i]) => ({ i, d }));
  const seen = {}, out = [];
  for (const [d, i] of all) { const c = D.city[i]; if ((seen[c] = (seen[c] || 0) + 1) <= per) out.push({ i, d }); if (out.length >= count) break; }
  return out;
}

/* How good a match is, in words. The cut-offs are the 50th, 90th and 97th percentile of the distance between a place and its best match abroad. */
export function closeness(D, d) { const [a, b, c] = D.lone; return d <= a ? 'a true double' : d <= b ? 'close' : d <= c ? 'a loose match' : 'not really alike'; }

/* The largest differences from profile z to place i, in words, most noticeable first. */
export function differences(D, z, i, count = 2, min = 0.45) {
  const out = [];
  for (let j = 0; j < D.k; j++) { const d = D.Z[i * D.k + j] - z[j]; if (Math.abs(d) >= min) out.push([Math.abs(d) * Math.sqrt(D.M[j].w), d > 0 ? WORDS[D.M[j].id].more : WORDS[D.M[j].id].less]); }
  return out.sort((a, b) => b[0] - a[0]).slice(0, count).map(x => x[1]);
}

/* What stands out about a place against all cities. */
export function character(D, i, count = 3) {
  const z = D.zOf(i), o = [];
  for (let j = 0; j < D.k; j++) if (Math.abs(z[j]) > 0.7) o.push([Math.abs(z[j]) * Math.sqrt(D.M[j].w), z[j] > 0 ? WORDS[D.M[j].id].more : WORDS[D.M[j].id].less]);
  return o.sort((a, b) => b[0] - a[0]).slice(0, count).map(x => x[1]);
}

export const fold = s => s.toLowerCase().replace(/ı/g, 'i').replace(/ß/g, 'ss').replace(/ø/g, 'o').replace(/ł/g, 'l').normalize('NFKD').replace(/[\u0300-\u036f]/g, '');

export function searcher(D) {
  const hay = Array.from({ length: D.n }, (_, i) => ' ' + fold(`${D.title(i)} ${D.native(i)} ${D.where(i)}`));
  const name = Array.from({ length: D.n }, (_, i) => fold(D.title(i)));
  return (q, count = 8) => {
    const parts = fold(q).split(/[\s,]+/).filter(Boolean); if (!parts.length) return [];
    const hits = [];
    for (let i = 0; i < D.n; i++) {
      let s = 0;
      for (const p of parts) { const a = hay[i].indexOf(p); if (a < 0) { s = -1; break; } s += (hay[i][a - 1] === ' ' ? 2 : 0) + (name[i].startsWith(p) ? 4 : name[i].includes(p) ? 1 : 0); }
      if (s >= 0) hits.push([s * 1000 - name[i].length, i]);
    }
    return hits.sort((a, b) => b[0] - a[0]).slice(0, count).map(h => h[1]);
  };
}

/* ---- Taste: learned from choices between two unnamed places ----
   Utility of a place = a·z + b·z², so "some, not endless" can be learned. Logistic choice model with a Gaussian prior, fitted by Newton steps.
   Summer heat is left out: the choices do not show it, so they cannot say anything about it.
   The next pair is the one whose answer would teach the most: uncertain outcome, in a direction not yet explored. */
export class Taste {
  constructor(D, rand = Math.random) {
    this.D = D; this.rand = rand; this.m = D.k * 2; this.w = new Float64Array(this.m); this.obs = []; this.picks = []; this.shown = new Set();
    this.prior = Float64Array.from({ length: this.m }, (_, j) => (j < D.k ? 1.2 : 6)); this.mean = Float64Array.from({ length: this.m }, (_, j) => (j < D.k ? 0 : -0.12));
    this.w.set(this.mean); this.H = this.hessian();
  }
  phi(i) { const { D } = this, f = new Float64Array(this.m); for (let j = 0; j < D.k; j++) { const z = D.Z[i * D.k + j], s = Math.sqrt(D.M[j].w * D.k); if (z === z && D.M[j].id !== 'heat') { f[j] = z * s; f[j + D.k] = z * z * s; } } return f; }
  score(i) { const f = this.phi(i); let u = 0; for (let j = 0; j < this.m; j++) u += f[j] * this.w[j]; return u; }
  hessian() {
    const m = this.m, H = Array.from({ length: m }, (_, a) => { const r = new Float64Array(m); r[a] = this.prior[a]; return r; });
    for (const d of this.obs) { const p = sigmoid(dot(d, this.w)), q = p * (1 - p); for (let a = 0; a < m; a++) if (d[a]) for (let b = 0; b < m; b++) H[a][b] += q * d[a] * d[b]; }
    return H;
  }
  choose(win, lose) {
    const a = this.phi(win), b = this.phi(lose); this.obs.push(a.map((v, j) => v - b[j])); this.picks.push([win, lose]);
    for (let it = 0; it < 12; it++) {
      const g = this.w.map((w, j) => -this.prior[j] * (w - this.mean[j])); for (const d of this.obs) { const r = 1 - sigmoid(dot(d, this.w)); for (let j = 0; j < this.m; j++) g[j] += r * d[j]; }
      this.H = this.hessian(); const s = solve(this.H, g); for (let j = 0; j < this.m; j++) this.w[j] += s[j];
      if (Math.sqrt(dot(s, s)) < 1e-6) break;
    }
  }
  pair() {
    const { D } = this; let best = null, bs = -1;
    // cities take turns, so the thousands of small Paris and Madrid units do not fill the viewing
    const pick = () => { for (;;) { const c = this.rand() * D.cities.length | 0; let o = 0; for (let q = 0; q < c; q++) o += D.count[q]; const i = o + (this.rand() * D.count[c] | 0); if (!this.shown.has(i) && D.pop[i] > 600 && !Number.isNaN(D.Z.slice(i * D.k, i * D.k + D.k).reduce((a, b) => a + b, 0))) return i; } };
    for (let t = 0; t < 70; t++) {
      const a = pick(), b = pick(), d = distance(D, D.zOf(a), b); if (a === b || d < 0.7 || d > 1.9) continue;
      const x = this.phi(a), y = this.phi(b), v = x.map((q, j) => q - y[j]), p = sigmoid(dot(v, this.w)), s = p * (1 - p) * dot(v, solve(this.H, v));
      if (s > bs) { bs = s; best = [a, b]; }
    }
    best.forEach(i => this.shown.add(i)); return best;
  }
  /* The measures that moved the choices most: [measure, direction, strength], strongest first. */
  reasons(count = 4) {
    const { D } = this;
    return D.M.map((m, j) => [m.id, this.w[j] > 0 ? 1 : -1, Math.abs(this.w[j]) * Math.sqrt(m.w * D.k)]).filter(r => r[2] > 0.12).sort((a, b) => b[2] - a[2]).slice(0, count);
  }
  ranking(count, { per = 1, city } = {}) {
    const all = []; for (let i = 0; i < this.D.n; i++) if (city == null || this.D.city[i] === city) all.push([this.score(i), i]);
    all.sort((a, b) => b[0] - a[0]); const seen = {}, out = [];
    for (const [u, i] of all) { const c = this.D.city[i]; if ((seen[c] = (seen[c] || 0) + 1) <= per) out.push({ i, u }); if (out.length >= count) break; }
    return out;
  }
}
const sigmoid = x => 1 / (1 + Math.exp(-x));
function dot(a, b) { let s = 0; for (let i = 0; i < a.length; i++) s += a[i] * b[i]; return s; }
function solve(A, b) {
  const n = b.length, M = A.map((r, i) => { const q = new Float64Array(n + 1); q.set(r); q[n] = b[i]; return q; });
  for (let c = 0; c < n; c++) { let p = c; for (let r = c + 1; r < n; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r; [M[c], M[p]] = [M[p], M[c]];
    for (let r = c + 1; r < n; r++) { const f = M[r][c] / M[c][c]; if (f) for (let q = c; q <= n; q++) M[r][q] -= f * M[c][q]; } }
  const x = new Float64Array(n); for (let r = n - 1; r >= 0; r--) { let s = M[r][n]; for (let q = r + 1; q < n; q++) s -= M[r][q] * x[q]; x[r] = s / M[r][r]; } return x;
}

/* ---- Walks: from one place to another through real places, each as like the last as possible ----
   Shortest path over every place's closest matches. A step costs its difference to the power 1.8, so a few small steps beat one leap,
   and a third more if it stays in the same city, so the walk travels. */
export function walk(D, steps, a, b) {
  const n = D.n, m = D.steps, cost = new Float64Array(n).fill(Infinity), from = new Int32Array(n).fill(-1), done = new Uint8Array(n), heap = [[0, a]]; cost[a] = 0;
  // the links work both ways, so nobody is unreachable just because no one counts them among their closest
  if (!D.back) { D.back = Array.from({ length: n }, () => []); for (let i = 0; i < n; i++) for (let q = 0; q < m; q++) D.back[steps[i * m + q]].push(i); }
  const push = e => { let i = heap.push(e) - 1; while (i) { const p = (i - 1) >> 1; if (heap[p][0] <= heap[i][0]) break; [heap[p], heap[i]] = [heap[i], heap[p]]; i = p; } };
  const pop = () => { const top = heap[0], last = heap.pop(); if (heap.length) { heap[0] = last; let i = 0; for (;;) { let c = 2 * i + 1; if (c >= heap.length) break; if (c + 1 < heap.length && heap[c + 1][0] < heap[c][0]) c++; if (heap[i][0] <= heap[c][0]) break; [heap[c], heap[i]] = [heap[i], heap[c]]; i = c; } } return top; };
  while (heap.length) {
    const [d, i] = pop(); if (done[i]) continue; done[i] = 1; if (i === b) break; const z = D.zOf(i);
    const go = j => { if (done[j]) return; const c = d + Math.max(distance(D, z, j), 0.15) ** 1.8 * (D.city[i] === D.city[j] ? 1.33 : 1); if (c < cost[j]) { cost[j] = c; from[j] = i; push([c, j]); } };
    for (let q = 0; q < m; q++) go(steps[i * m + q]); D.back[i].forEach(go);
  }
  if (b !== a && from[b] < 0) return null; const path = [b]; while (path[0] !== a) path.unshift(from[path[0]]); return path;
}

/* ---- One city read through another: for every place of A its closest place in B, and one distinct B name for each district of A.
   A district's name is the double of its most typical place, because the average of a mixed district is a place that does not exist. ---- */
export function translate(D, a, b) {
  const A = [], doubles = new Map(); for (let i = 0; i < D.n; i++) if (D.city[i] === a) A.push(i);
  for (const i of A) { const [p] = nearest(D, D.zOf(i), 1, { city: b }); doubles.set(i, p); }
  const groups = {}; for (const i of A) (groups[D.g[i]] ||= []).push(i);
  const cand = Object.entries(groups).map(([g, m]) => ({ g: +g, m, pop: m.reduce((s, i) => s + D.pop[i], 0), best: nearest(D, D.zOf(typical(D, m)), 60, { city: b }) }));
  const used = new Set(), names = []; cand.sort((x, y) => x.best[0].d - y.best[0].d);
  for (const c of cand) { const p = c.best.find(q => !used.has(D.short(q.i))) || c.best[0]; used.add(D.short(p.i)); names.push({ g: c.g, name: D.cities[a].groups[c.g], members: c.m, pop: c.pop, i: p.i, d: p.d }); }
  return { places: A, doubles, districts: names.sort((x, y) => y.pop - x.pop) };
}

/* The average standardised profile of a set of places, weighted by residents. */
export function profile(D, list, weight = i => D.pop[i]) {
  const z = new Float32Array(D.k); for (let j = 0; j < D.k; j++) { let s = 0, w = 0; for (const i of list) { const v = D.Z[i * D.k + j]; if (v === v) { s += v * weight(i); w += weight(i); } } z[j] = w ? s / w : NaN; } return z;
}
export function typical(D, list) { const z = profile(D, list); return list.reduce((a, i) => { const d = distance(D, z, i); return d < a[0] ? [d, i] : a; }, [Infinity, list[0]])[1]; }
