/* Capability module: reach from any point (manifest feature "reach").
   Pick a point (or use the selected neighbourhood) and see what is within 15, 30 and 45 minutes on foot and by rail:
   area, residents and, where the city has point data, food shops and parks. Computed in a Web Worker by the shared reach
   engine (ui/reach-engine.js) on the shared dataset (reach/v1/), loaded only when this tab is first used.
   Also exposes AtlasCore.reach (worker access and the city's reach ids) to the "Where should I live?" module. */
(() => {
const I = window.I18n, esc = I.esc, M = AtlasCore.ctx, $ = s => document.querySelector(s);
const feat = () => AtlasCore.features.reach;
const BASE = '../reach/' + (feat()?.version || 'v1');
const MIN = [15, 30, 45], COL = { 15: '#0b4fb3', 30: '#2a9fd6', 45: '#8fd8ee' };
const POI_KINDS = ['grocery', 'park'];
let worker = null, seq = 0, ready = null, info = null, meta = null, origin = null, rail = true, busy = false, imgs = [], dot = null, poiOn = false;
const waiting = new Map();

function rpc(op, args = {}, transfer = []) {
  if (!worker) {
    worker = new Worker('../ui/reach-worker.js', { type: 'module' });
    worker.onmessage = e => { const w = waiting.get(e.data.id); if (!w) return; waiting.delete(e.data.id); e.data.ok ? w[0](e.data) : w[1](new Error(e.data.error)); };
    worker.onerror = e => { for (const w of waiting.values()) w[1](new Error(e.message || 'worker')); waiting.clear(); };
  }
  return new Promise((ok, no) => { const id = ++seq; waiting.set(id, [ok, no]); worker.postMessage({ id, op, ...args }, transfer); });
}
async function loadPois() {
  if (!AtlasCore.features.reach_poi?.available) return null;
  try {
    const d = await (await fetch('reach-poi.json', { cache: 'no-cache' })).json();
    poiOn = true;
    return { grocery: d.grocery.map(p => [p]), park: d.park, _src: d };
  } catch (e) { return null; }
}
/* the worker holds the city; load it once, on first use */
function ensure() {
  return ready || (ready = (async () => {
    const id = feat().id;
    meta = await (await fetch(`${BASE}/${id}/manifest.json`)).json().catch(() => null);
    const pois = await loadPois();
    info = await rpc('load', { base: BASE, cityId: id, pois: pois ? { grocery: pois.grocery, park: pois.park } : undefined });
    return info;
  })().catch(e => { ready = null; throw e; }));
}
/* centroids of the neighbourhoods (area centroid of the largest part), for point-to-point times */
let CEN = null;
function centroids() {
  if (CEN) return CEN;
  const g = M.raw.geom, ids = M.raw.u.id, o = g.origin, sc = g.scale, ok = [], xy = [];
  ids.forEach((id, i) => {
    let best = null;
    for (const poly of g.g[i]) {
      const r = poly[0]; let x = 0, y = 0; const pts = [];
      for (let k = 0; k < r.length; k += 2) { x += r[k]; y += r[k + 1]; pts.push([o[0] + x / sc, o[1] + y / sc]); }
      pts.push(pts[0]);
      let A = 0, cx = 0, cy = 0;
      for (let k = 0; k < pts.length - 1; k++) { const f = pts[k][0] * pts[k + 1][1] - pts[k + 1][0] * pts[k][1]; A += f; cx += (pts[k][0] + pts[k + 1][0]) * f; cy += (pts[k][1] + pts[k + 1][1]) * f; }
      if (A && (!best || Math.abs(A) / 2 > best.a)) best = { a: Math.abs(A) / 2, p: [cx / (3 * A), cy / (3 * A)] };
    }
    if (best) { ok.push(id); xy.push(best.p[0], best.p[1]); }
  });
  return (CEN = { ids: ok, xy: new Float64Array(xy) });
}
/* minutes from a point to every neighbourhood centroid, as {unitId: minutes}; units out of reach are absent */
async function timesFrom(lon, lat, { rail = true, maxMin = 90 } = {}) {
  await ensure();
  const c = centroids(), res = await rpc('times', { lon, lat, targets: c.xy.slice(), rail, maxMin });
  if (res.none) return null;
  const out = {}; c.ids.forEach((id, i) => { if (!isNaN(res.minutes[i])) out[id] = res.minutes[i]; });
  return out;
}
AtlasCore.reach = { timesFrom, centroids, rpc, ensure, id: () => feat()?.id, hasPoi: () => poiOn, base: BASE, get info() { return info; }, get meta() { return meta; } };

/* ---- travel time to the city centre (manifest feature centre_travel_time): dist/<slug>/commute.json, read before the layers are built */
let TT = null;
const hasTT = () => AtlasCore.features.centre_travel_time?.available;
if (hasTT()) (AtlasCore.pending = AtlasCore.pending || []).push(fetch('commute.json', { cache: 'no-cache' }).then(r => r.json()).then(d => { TT = d; }).catch(() => {}));
const ttOf = p => TT?.min?.[p.id] ?? null;
const ttName = () => TT?.centreName || M.C.centre_name;

const pane = () => $('#reach');
const fmtKm2 = v => I.km2(v, v < 10 ? 2 : v < 100 ? 1 : 0);
function clear() {
  for (const l of imgs) l.remove();
  imgs = []; dot?.remove(); dot = null;
}
function paint(grid, color) {
  const c = document.createElement('canvas'); c.width = grid.w; c.height = grid.h;
  const ctx = c.getContext('2d'), im = ctx.createImageData(grid.w, grid.h);
  const r = parseInt(color.slice(1, 3), 16), g = parseInt(color.slice(3, 5), 16), b = parseInt(color.slice(5, 7), 16);
  for (let y = 0; y < grid.h; y++) for (let x = 0; x < grid.w; x++) {
    if (!grid.data[y * grid.w + x]) continue;
    const o = ((grid.h - 1 - y) * grid.w + x) * 4;      // canvas row 0 is the north edge
    im.data[o] = r; im.data[o + 1] = g; im.data[o + 2] = b; im.data[o + 3] = 255;
  }
  ctx.putImageData(im, 0, 0);
  const bounds = [[grid.y0, grid.x0], [grid.y0 + grid.h * grid.dLat, grid.x0 + grid.w * grid.dLon]];
  return L.imageOverlay(c.toDataURL(), bounds, { pane: 'reachPane', opacity: 0.55, interactive: false });
}
function draw(res) {
  clear();
  const map = M.map;
  if (!map.getPane('reachPane')) { const p = map.createPane('reachPane'); p.style.zIndex = 450; p.style.pointerEvents = 'none'; }
  for (let k = res.grids.length - 1; k >= 0; k--) { const o = paint(res.grids[k], COL[MIN[k]]).addTo(map); imgs.push(o); }
  dot = L.circleMarker([origin.lat, origin.lon], { radius: 6, color: '#fff', weight: 2, fillColor: '#111', fillOpacity: 1, interactive: false }).addTo(map);
  const g = res.grids[res.grids.length - 1];
  map.fitBounds([[g.y0, g.x0], [g.y0 + g.h * g.dLat, g.x0 + g.w * g.dLon]], { padding: [20, 20], maxZoom: 14 });
}
function setUrl() {
  const u = new URL(location.href);
  if (origin) u.searchParams.set('reach', origin.lon.toFixed(5) + ',' + origin.lat.toFixed(5)); else u.searchParams.delete('reach');
  if (origin && !rail) u.searchParams.set('rail', '0'); else u.searchParams.delete('rail');
  history.replaceState(history.state, '', u);
}
function table(res) {
  const th = res.thresholds, tp = info.totalPopulation;
  const rows = [
    [I.t('reach.row.area'), t => fmtKm2(t.areaKm2)],
    [I.t('reach.row.pop'), t => I.n(Math.round(t.population))],
    [I.t('reach.row.share'), t => I.pct(tp ? (100 * t.population) / tp : 0, t.population / tp < 0.1 ? 1 : 0)],
  ];
  for (const k of POI_KINDS) if (poiOn && th[0].poi?.[k] != null) rows.push([I.t('reach.row.' + k), t => I.n(t.poi[k])]);
  return `<table class="cmp" data-feature="reach"><tr><th></th>${th.map(t => `<th><span class="reach-sw" style="background:${COL[t.minutes]}"></span>${esc(I.t('reach.min', { m: t.minutes }))}</th>`).join('')}</tr>
  ${rows.map(([l, f]) => `<tr><td>${esc(l)}</td>${th.map(t => `<td>${esc(f(t))}</td>`).join('')}</tr>`).join('')}</table>`;
}
function method() {
  const m = meta || {}, speed = I.unit(4.8, 'kilometer-per-hour', 1);
  return `<p class="small mute">${I.th('reach.method', { version: m.version ?? 1, built: m.built || '–', speed })}</p>${poiOn ? `<p class="small mute">${esc(I.t('reach.poi_note'))}</p>` : ''}`;
}
function shell() {
  pane().innerHTML = `<h2>${esc(I.t('reach.title'))}</h2><p class="mute small">${esc(I.t('reach.intro'))}</p>
  <div class="row"><button type="button" id="rc-use">${esc(I.t('reach.use_sel'))}</button></div>
  <p class="small" id="rc-hint">${esc(I.t('reach.picking'))}</p>
  <label class="small"><input type="checkbox" id="rc-rail"${rail ? ' checked' : ''}> ${esc(I.t('reach.rail'))}</label>
  <div id="rc-out" aria-live="polite"></div>`;
  $('#rc-use').onclick = () => {
    const f = M.sel && M.byId[M.sel]; if (!f) return;
    const c = f.layer.getCenter ? f.layer.getCenter() : f.layer.getBounds().getCenter();
    run(c.lng, c.lat);
  };
  $('#rc-rail').onchange = e => { rail = e.target.checked; if (origin) run(origin.lon, origin.lat); };
}
async function run(lon, lat) {
  if (busy) return;
  busy = true; origin = { lon, lat };
  const out = $('#rc-out');
  try {
    if (!info) {
      const b = feat().bytes;
      out.innerHTML = `<p class="small mute">${esc(I.t('reach.loading', { city: M.cityName(M.C.slug), size: b ? I.n(Math.round(b / 1e5) / 10, 1) + ' MB' : '' }))}</p>`;
      await ensure();
    } else out.innerHTML = `<p class="small mute">${esc(I.t('reach.computing'))}</p>`;
    const res = await rpc('reach', { lon, lat, minutes: MIN, rail });
    if (res.none) { clear(); out.innerHTML = `<p class="small">${esc(I.t('reach.none'))}</p>`; return; }
    origin = { lon: res.origin.lon, lat: res.origin.lat };
    draw(res); setUrl();
    out.innerHTML = table(res) + method();
  } catch (e) {
    console.error(e);
    out.innerHTML = `<p class="small">${esc(I.t('reach.err', { message: e.message }))}</p>`;
  } finally { busy = false; }
}
/* clicks on the map (also on a neighbourhood) pick the point while this tab is open */
AtlasCore.pick = ll => {
  const p = pane();
  if (!p || p.hidden || !feat()?.available) return false;
  run(ll.lng, ll.lat); return true;
};
AtlasCore.register({
  layers(ctx) {
    if (!hasTT() || !TT) return [];
    const c = ttName();
    return [{ grp: 'transit', id: 'tt_centre', tag: 'model', label: I.t('reach.tt.layer', { centre: c }), def: I.t('reach.tt.def', { centre: c }), v: ttOf, fmt: v => I.mins(v) }].map(ctx.L);
  },
  profile(ctx, p) {
    const v = hasTT() && TT ? ttOf(p) : null;
    if (v == null) return '';
    return `<h3>${esc(I.t('reach.tt.profile', { centre: ttName() }))} <span class="est">${esc(I.t('atlas.tag.model'))}</span></h3>
  <div class="kpis"><div><b>${esc(I.mins(v))}</b><span>${esc(I.t('reach.tt.sub'))}</span></div></div><p class="small mute">${esc(I.t('reach.tt.note'))}</p>`;
  },
  compareRows() {
    return hasTT() && TT ? [[I.t('reach.tt.row', { centre: ttName() }), p => ttOf(p), v => (v == null ? '–' : I.mins(v)), -1]] : [];
  },
  tabs() {
    if (!feat()?.available) return [];
    return [{ id: 'reach', before: 'about', label: () => I.t('reach.tab'), build() { if (!$('#rc-out')) shell(); } }];
  },
  start() {
    const q = new URLSearchParams(location.search).get('reach');
    if (!q || !feat()?.available) return;
    const [lon, lat] = q.split(',').map(Number);
    if (!isFinite(lon) || !isFinite(lat)) return;
    rail = new URLSearchParams(location.search).get('rail') !== '0';
    M.tab('reach'); run(lon, lat);
  },
});
})();
