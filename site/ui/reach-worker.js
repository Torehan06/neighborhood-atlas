/* Web Worker for the reach capability (mod-reach.js, mod-where.js). Runs the shared reach engine (ui/reach-engine.js,
   the same file and data Transit Reach uses) so the page never blocks. Module worker: new Worker(url, {type: 'module'}).
   Messages in:  {id, op: 'load', base, cityId, pois?}   {id, op: 'reach', lon, lat, minutes, rail}   {id, op: 'times', lon, lat, targets, rail, maxMin}
   Messages out: {id, ok: true, ...} or {id, ok: false, error}. */
import { loadCity } from './reach-engine.js';

const WALK = 1.34;           // m/s, the engine's default, kept in step so point-to-point times agree with its thresholds
const STEP_M = 100;          // raster step of the drawn areas
let city = null, cityId = null, pois = {}, poiMeta = null;

/* Seconds from a reach result to an arbitrary point: the point is snapped to its nearest street segment (like the
   engine does for the origin) and the earlier of the two ends plus the walk along the segment wins. */
function arrival(res, origSnap, p) {
  const s = city.snap(p);
  if (!s) return Infinity;
  const ta = res.seconds[s.a] + (s.t * s.edgeM + s.offsetM) / WALK;
  const tb = res.seconds[s.b] + ((1 - s.t) * s.edgeM + s.offsetM) / WALK;
  let best = Math.min(ta, tb);
  if (origSnap && ((origSnap.a === s.a && origSnap.b === s.b) || (origSnap.a === s.b && origSnap.b === s.a))) {
    const ot = origSnap.a === s.a ? origSnap.t : 1 - origSnap.t;     // same segment: walk straight along it
    best = Math.min(best, (Math.abs(ot - s.t) * s.edgeM + origSnap.offsetM + s.offsetM) / WALK);
  }
  return best;
}

function mark(g, lon, lat) {
  const x = Math.floor((lon - g.x0) / g.dLon), y = Math.floor((lat - g.y0) / g.dLat);
  if (x >= 0 && y >= 0 && x < g.w && y < g.h) g.data[y * g.w + x] = 1;
}
function segment(g, lon0, lat0, lon1, lat1, frac) {
  const mLat = 111320, mLon = 111320 * Math.cos((lat0 * Math.PI) / 180);
  const len = Math.hypot((lon1 - lon0) * mLon, (lat1 - lat0) * mLat) * frac;
  const n = Math.max(1, Math.ceil(len / (STEP_M / 2)));
  for (let i = 0; i <= n; i++) {
    const t = (i / n) * frac;
    mark(g, lon0 + (lon1 - lon0) * t, lat0 + (lat1 - lat0) * t);
  }
}
/* 3x3 closing: fills the gaps between streets (blocks) without pushing the outline outwards. */
function close(g) {
  const { w, h, data } = g, a = new Uint8Array(w * h), b = new Uint8Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    if (!data[y * w + x]) continue;
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
      const xx = x + dx, yy = y + dy;
      if (xx >= 0 && yy >= 0 && xx < w && yy < h) a[yy * w + xx] = 1;
    }
  }
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    let all = 1;
    for (let dy = -1; dy <= 1 && all; dy++) for (let dx = -1; dx <= 1; dx++) {
      const xx = x + dx, yy = y + dy;
      if (xx < 0 || yy < 0 || xx >= w || yy >= h || !a[yy * w + xx]) { all = 0; break; }
    }
    b[y * w + x] = all;
  }
  /* closing = dilate then erode; keep the original marks too, so thin spurs are not lost at the border */
  for (let i = 0; i < b.length; i++) if (data[i]) b[i] = 1;
  g.data = b;
}

function raster(res, minutes, origin) {
  const T = minutes.map(m => m * 60), maxT = T[T.length - 1];
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  const big = res.thresholds[res.thresholds.length - 1].nodes;
  for (const n of big) { const lo = city.lon[n], la = city.lat[n]; if (lo < x0) x0 = lo; if (lo > x1) x1 = lo; if (la < y0) y0 = la; if (la > y1) y1 = la; }
  x0 = Math.min(x0, origin[0]); x1 = Math.max(x1, origin[0]); y0 = Math.min(y0, origin[1]); y1 = Math.max(y1, origin[1]);
  const latMid = (y0 + y1) / 2;
  let step = STEP_M;
  while (((y1 - y0) * 111320) / step > 1500 || (((x1 - x0) * 111320 * Math.cos((latMid * Math.PI) / 180)) / step > 1500)) step *= 1.5;
  const dLat = step / 111320, dLon = dLat / Math.cos((latMid * Math.PI) / 180);
  const pad = 2;
  const gx0 = x0 - pad * dLon, gy0 = y0 - pad * dLat;
  const w = Math.ceil((x1 - gx0) / dLon) + pad + 1, h = Math.ceil((y1 - gy0) / dLat) + pad + 1;
  const grids = T.map(() => ({ x0: gx0, y0: gy0, dLon, dLat, w, h, data: new Uint8Array(w * h) }));
  const { edgeA, edgeB, edgeW } = city, sec = res.seconds, lon = city.lon, lat = city.lat;
  if (edgeA) {
    for (let e = 0; e < edgeA.length; e++) {
      const a = edgeA[e], b = edgeB[e], ta = sec[a], tb = sec[b];
      if (ta > maxT && tb > maxT) continue;
      const len = edgeW[e] || 1;
      for (let k = 0; k < T.length; k++) {
        const t = T[k], g = grids[k];
        if (ta <= t && tb <= t) segment(g, lon[a], lat[a], lon[b], lat[b], 1);
        else if (ta <= t) segment(g, lon[a], lat[a], lon[b], lat[b], Math.min(1, ((t - ta) * WALK) / len));
        else if (tb <= t) segment(g, lon[b], lat[b], lon[a], lat[a], Math.min(1, ((t - tb) * WALK) / len));
      }
    }
  } else {
    for (let k = 0; k < T.length; k++) for (const n of res.thresholds[k].nodes) mark(grids[k], lon[n], lat[n]);
  }
  for (const g of grids) { mark(g, origin[0], origin[1]); close(g); }
  return grids.map(g => ({ x0: g.x0, y0: g.y0, dLon: g.dLon, dLat: g.dLat, w: g.w, h: g.h, data: g.data }));
}

const rails = rail => (rail ? undefined : []);   // undefined = every mode with lines, [] = walking only

const ops = {
  async load({ base, cityId: id, pois: p }) {
    if (!city || cityId !== id) { city = await loadCity(base, id); cityId = id; }
    if (p) { pois = p; }
    return { nodes: city.nodeCount, cells: city.cellCount, stations: city.stations.length, lines: city.lines.length,
             totalPopulation: city.totalPopulation, totalAreaKm2: city.totalAreaKm2 };
  },
  reach({ lon, lat, minutes, rail }) {
    const res = city.reachFrom([lon, lat], { minutes, modes: rails(rail) });
    if (!isFinite(res.origin.snapOffsetM)) return { none: true };
    const osnap = city.snap([lon, lat]);
    const out = res.thresholds.map(t => ({ minutes: t.minutes, areaKm2: t.areaKm2, population: t.population, cells: t.cells, poi: {} }));
    for (const [kind, items] of Object.entries(pois)) {
      const cnt = out.map(() => 0);
      for (const pts of items) {          // one item = one place; parks carry several boundary points, the earliest counts
        let best = Infinity;
        for (const p of pts) { const t = arrival(res, osnap, p); if (t < best) best = t; }
        for (let k = 0; k < out.length; k++) if (best <= out[k].minutes * 60) cnt[k]++;
      }
      out.forEach((o, k) => { o.poi[kind] = cnt[k]; });
    }
    const grids = raster(res, minutes, [lon, lat]);
    return { origin: res.origin, thresholds: out, grids, _t: grids.map(g => g.data.buffer) };
  },
  /* minutes from one point to many points (reverse reach: walking and riding are symmetric enough, see the page note) */
  times({ lon, lat, targets, rail, maxMin }) {
    const res = city.reachFrom([lon, lat], { minutes: [maxMin], modes: rails(rail) });
    if (!isFinite(res.origin.snapOffsetM)) return { none: true };
    const osnap = city.snap([lon, lat]);
    const n = targets.length / 2, out = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const t = arrival(res, osnap, [targets[2 * i], targets[2 * i + 1]]);
      out[i] = t <= maxMin * 60 ? t / 60 : NaN;
    }
    return { minutes: out, origin: res.origin, _t: [out.buffer] };
  },
  /* minutes from one point to another (a single commute) */
  between({ lon, lat, to, rail, maxMin }) {
    const res = city.reachFrom([lon, lat], { minutes: [maxMin], modes: rails(rail) });
    if (!isFinite(res.origin.snapOffsetM)) return { none: true };
    const t = arrival(res, city.snap([lon, lat]), to);
    return { minutes: t <= maxMin * 60 ? t / 60 : null };
  },
};

self.onmessage = async e => {
  const { id, op } = e.data;
  try {
    const r = await ops[op](e.data);
    const t = r && r._t; if (r) delete r._t;
    self.postMessage({ id, ok: true, ...r }, t || []);
  } catch (err) {
    self.postMessage({ id, ok: false, error: String((err && err.message) || err) });
  }
};
