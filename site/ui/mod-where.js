/* Capability module: "Where should I live?" (manifest feature where_live).
   Inputs: a work or study place (searched in the city's places, or clicked on the map, or the city centre), the longest
   commute you accept, and how much each measured thing matters. Output: neighbourhoods ranked, with commute time and the
   measures that made them score. Deterministic: each measure becomes a 0-100 percentile among the city's residential
   neighbourhoods, the score is the weighted mean of those, and a neighbourhood missing a weighted measure is left out
   (never filled in). Commute: minutes on foot and by rail from the destination to each neighbourhood centroid, from the shared
   reach engine (walking and riding are symmetric enough to search from the destination). Shared URL: ?where=lon,lat&max=&w=.
   In a city that has "Match me" (priorities_match) this module adds no tab: the same destination and commute limit are added to that tab. */
(() => {
const I = window.I18n, esc = I.esc, M = AtlasCore.ctx, $ = s => document.querySelector(s), f = () => AtlasCore.features;
const on = k => f()[k]?.available;
const EVERY = ['food', 'grocery', 'pharmacy', 'school', 'health', 'bank'];
/* id, label key, available?, value of a neighbourhood, higher is better? */
const CRIT = [
  ['lively', p => (p.res ? p.density : null), 1, () => on('density')],
  ['quiet', p => (p.res ? p.density : null), -1, () => on('density')],
  ['green', p => p.m?.green_pct ?? null, 1, () => on('green_space')],
  ['walk', p => p.walk?.score ?? null, 1, () => on('walkability')],
  ['amen', p => (p.res && p.m?.poi_near ? EVERY.reduce((a, k) => a + (p.m.poi_near[k] || 0), 0) : null), 1, () => on('amenities')],
  ['rail', p => (p.res ? p.m?.rail800 ?? null : null), 1, () => on('transit_access')],
  ['cool', p => (p.res && (p.land?.passes || 0) >= 3 ? p.land.heat : null), -1, () => on('heat')],
  ['cheap', p => (p.res ? p.local?.rent ?? null : null), -1, () => (M.C?.fields || []).some(x => x[0] === 'rent')],
];
const DEF = { lively: 1, green: 2, walk: 2, amen: 1, rail: 1 };
const st = { dest: null, destName: '', max: 40, rail: true, w: { ...DEF }, minPop: 1000, times: null, rows: [] };
let pickOn = false, marker = null, places = null;

const active = () => CRIT.filter(c => c[3]());
function pctRanks(fn, units) {
  const v = units.map(p => [fn(p), p.id]).filter(x => x[0] != null && isFinite(x[0])).sort((a, b) => a[0] - b[0]);
  const out = new Map(), n = v.length;
  v.forEach(([x, id], i) => out.set(id, n > 1 ? (100 * i) / (n - 1) : 50));
  return out;
}
function score() {
  const units = M.F.map(x => x.p).filter(p => p.res && (p.pop || 0) >= st.minPop);
  const cr = active().filter(c => st.w[c[0]] > 0);
  const ranks = cr.map(c => { const r = pctRanks(c[1], units); if (c[2] < 0) for (const [k, v] of r) r.set(k, 100 - v); return r; });
  const T = st.times;
  const rows = [];
  let cm = null;
  if (T) cm = pctRanks(p => T[p.id] ?? null, units.filter(p => T[p.id] != null && T[p.id] <= st.max)), cm.forEach((v, k) => cm.set(k, 100 - v));
  const wc = T ? (st.w.commute ?? 2) : 0;
  let dropped = 0;
  for (const p of units) {
    if (T && (T[p.id] == null || T[p.id] > st.max)) continue;
    const parts = []; let ok = true;
    cr.forEach((c, i) => { const r = ranks[i].get(p.id); if (r == null) ok = false; else parts.push([c[0], st.w[c[0]], r]); });
    if (!ok) { dropped++; continue; }
    if (wc > 0) parts.push(['commute', wc, cm.get(p.id) ?? 50]);
    const tw = parts.reduce((a, x) => a + x[1], 0);
    if (!tw) continue;
    rows.push({ id: p.id, p, min: T ? T[p.id] : null, s: parts.reduce((a, x) => a + x[1] * x[2], 0) / tw, parts });
  }
  rows.sort((a, b) => b.s - a.s || (a.id < b.id ? -1 : 1));
  st.rows = rows; st.dropped = dropped; st.scores = Object.fromEntries(rows.map(r => [r.id, r.s]));
}
const lab = k => I.t('where.c.' + k);
function list() {
  const out = $('#wh-out'); if (!out) return;
  if (!st.rows.length) { out.innerHTML = `<p class="small mute">${esc(I.t(st.dest ? 'where.none' : 'where.need_dest'))}</p>`; return; }
  out.innerHTML = `<p class="small mute">${esc(I.t('where.count', { n: st.rows.length }))}${st.dropped ? ' ' + esc(I.t('where.dropped', { n: st.dropped })) : ''}</p>
  <ol class="lst">${st.rows.slice(0, 15).map((r, i) => {
    const why = r.parts.slice().sort((a, b) => b[1] * b[2] - a[1] * a[2]).slice(0, 3).map(x => `${esc(lab(x[0]))} ${I.n(Math.round(x[2]))}`).join(' · ');
    return `<li><button data-id="${esc(r.id)}"><b>${i + 1}</b><span>${esc(r.p.en || r.p.name)} <span class="mute small">${esc(r.p.group)}</span><br><span class="mute small">${esc(why)}</span></span><span>${r.min == null ? '' : esc(I.mins(r.min)) + '<br>'}<span class="mute small">${I.n(Math.round(r.s))}</span></span></button></li>`;
  }).join('')}</ol><p class="small mute">${esc(I.t('where.how'))}</p>`;
  out.onclick = e => { const b = e.target.closest('button[data-id]'); if (b) M.select(b.dataset.id, true); };
}
function setUrl() {
  const u = new URL(location.href);
  for (const k of ['where', 'max', 'w', 'rail', 'dn']) u.searchParams.delete(k);
  if (st.dest) {
    u.searchParams.set('where', st.dest[0].toFixed(5) + ',' + st.dest[1].toFixed(5)); u.searchParams.set('max', st.max);
    u.searchParams.set('w', Object.entries(st.w).filter(([, v]) => v > 0).map(([k, v]) => k + ':' + v).join(','));
    if (!st.rail) u.searchParams.set('rail', '0');
    if (st.destName) u.searchParams.set('dn', st.destName);
  }
  history.replaceState(history.state, '', u);
}
let seq = 0;
async function recompute(paint = true) {
  if (!st.dest) { st.times = null; st.rows = []; list(); return; }
  const my = ++seq, out = $('#wh-out');
  if (out) out.innerHTML = `<p class="small mute">${esc(I.t('reach.computing'))}</p>`;
  try {
    if (!st.times || st.timesKey !== st.dest + '|' + st.rail) {
      await M.loadMetrics();
      st.times = await AtlasCore.reach.timesFrom(st.dest[0], st.dest[1], { rail: st.rail, maxMin: 90 });
      st.timesKey = st.dest + '|' + st.rail;
      if (!st.times) { if (out) out.innerHTML = `<p class="small">${esc(I.t('reach.none'))}</p>`; return; }
    }
    if (my !== seq) return;
    await M.loadMetrics(); score(); list(); setUrl();
    if (paint && $('#where')) M.setLayer('where');
    AtlasCore.where.onChange?.();
  } catch (e) { console.error(e); if (out) out.innerHTML = `<p class="small">${esc(I.t('reach.err', { message: e.message }))}</p>`; }
}
function setDest(lon, lat, name) {
  st.dest = [lon, lat]; st.destName = name || ''; st.times = null;
  marker?.remove(); marker = L.circleMarker([lat, lon], { radius: 7, color: '#fff', weight: 2, fillColor: '#0b4fb3', fillOpacity: 1, interactive: false }).addTo(M.map);
  const d = $('#wh-dest'); if (d) d.textContent = name || I.t('where.dest_point', { lat: I.n(lat, 4), lon: I.n(lon, 4) });
  recompute();
}
async function search(q) {
  const box = $('#wh-hits'); if (!box) return;
  q = I.fold(q.trim()); if (q.length < 2) { box.innerHTML = ''; return; }
  if (!places) { box.innerHTML = `<p class="small mute">${esc(I.t('common.loading'))}</p>`; places = await (await fetch('places.json')).json().catch(() => ({})); }
  const hits = [];
  for (const [uid, arr] of Object.entries(places)) for (const [n, kind, la, lo] of arr) if (I.fold(n).includes(q)) { hits.push([n, kind, la, lo, uid]); if (hits.length >= 40) break; }
  const seen = new Set(), top = hits.filter(h => !seen.has(h[0] + h[1]) && seen.add(h[0] + h[1])).slice(0, 8);
  box.innerHTML = top.length ? `<ul class="lst">${top.map((h, i) => `<li><button data-i="${i}"><span>${esc(h[0])} <span class="mute small">${esc(h[1])} · ${esc(M.byId[h[4]]?.p.name || '')}</span></span></button></li>`).join('')}</ul>` : `<p class="small mute">${esc(I.t('where.nohit'))}</p>`;
  box.onclick = e => { const b = e.target.closest('button[data-i]'); if (!b) return; const h = top[+b.dataset.i]; box.innerHTML = ''; setDest(h[3], h[2], h[0]); };
}
/* destination + commute limit controls, used by this tab and by Match me */
function destPanel(host, opts = {}) {
  host.innerHTML = `<h3>${esc(I.t('where.dest'))}</h3>
  <div class="row"><input type="search" id="wh-q" placeholder="${esc(I.t('where.search'))}" aria-label="${esc(I.t('where.search'))}" style="flex:1;min-width:0"></div>
  <div id="wh-hits"></div>
  <div class="row" style="margin-top:6px"><button type="button" id="wh-centre">${esc(I.t('where.centre', { centre: M.C.centre_name }))}</button><button type="button" id="wh-pick">${esc(I.t('where.pick'))}</button></div>
  <p class="small" id="wh-dest">${st.dest ? esc(st.destName || I.t('where.dest_point', { lat: I.n(st.dest[1], 4), lon: I.n(st.dest[0], 4) })) : esc(I.t('where.no_dest'))}</p>
  <div class="sl"><label for="wh-max">${esc(I.t('where.max'))} <b id="wh-maxv">${esc(I.mins(st.max))}</b></label><input type="range" id="wh-max" min="10" max="90" step="5" value="${st.max}"></div>
  <label class="small"><input type="checkbox" id="wh-rail"${st.rail ? ' checked' : ''}> ${esc(I.t('reach.rail'))}</label>`;
  let tm = 0;
  $('#wh-q').oninput = e => { clearTimeout(tm); const v = e.target.value; tm = setTimeout(() => search(v), 200); };
  $('#wh-centre').onclick = () => setDest(M.C.centre[0], M.C.centre[1], M.C.centre_name);
  $('#wh-pick').onclick = () => { pickOn = true; $('#wh-dest').textContent = I.t('where.picking'); };
  $('#wh-max').oninput = e => { st.max = +e.target.value; $('#wh-maxv').textContent = I.mins(st.max); recompute(); };
  $('#wh-rail').onchange = e => { st.rail = e.target.checked; st.times = null; recompute(); };
}
function build() {
  const pane = $('#where');
  if ($('#wh-out')) return;
  pane.innerHTML = `<h2>${esc(I.t('where.title'))}</h2><p class="mute small">${esc(I.t('where.intro'))}</p><div id="wh-dp"></div>
  <h3>${esc(I.t('where.vibes'))}</h3><div id="wh-sl"></div><label class="small">${esc(I.t('where.minpop'))} <input type="number" id="wh-mp" min="0" step="500" value="${st.minPop}" style="width:100px"></label>
  <h3>${esc(I.t('where.best'))}</h3><div id="wh-out" aria-live="polite"></div>`;
  destPanel($('#wh-dp'));
  const sl = [...active().map(c => c[0]), 'commute'];
  $('#wh-sl').innerHTML = sl.map(k => `<div class="sl"><label for="wh-w-${k}">${esc(lab(k))}</label><input type="range" min="0" max="3" step="1" id="wh-w-${k}" value="${st.w[k] ?? (k === 'commute' ? 2 : 0)}"><b id="wh-o-${k}">${st.w[k] ?? (k === 'commute' ? 2 : 0)}</b></div>`).join('');
  for (const k of sl) $('#wh-w-' + k).oninput = e => { st.w[k] = +e.target.value; $('#wh-o-' + k).textContent = e.target.value; if (st.times) { M.loadMetrics().then(() => { score(); list(); setUrl(); M.restyle(); }); } };
  $('#wh-mp').oninput = e => { st.minPop = +e.target.value || 0; if (st.times) { score(); list(); M.restyle(); } };
  list();
}
AtlasCore.where = { destPanel, state: st, score, recompute, onChange: null };
const basePick = AtlasCore.pick;
AtlasCore.pick = ll => {
  if (pickOn) { pickOn = false; setDest(ll.lng, ll.lat, ''); return true; }
  return basePick ? basePick(ll) : false;
};
AtlasCore.register({
  layers(ctx) {
    if (!on('where_live')) return [];
    return [{ grp: 'transit', id: 'where', tag: 'model', label: I.t('where.layer'), def: I.t('where.layer_def'), v: p => st.scores?.[p.id] ?? null, fmt: v => I.n(Math.round(v)) + '/100', steps: [20, 35, 50, 60, 70, 80, 101] }].map(ctx.L);
  },
  tabs() {
    if (!on('where_live') || on('priorities_match')) return [];
    return [{ id: 'where', before: 'about', label: () => I.t('where.tab'), build }];
  },
  start() {
    const q = new URLSearchParams(location.search), w = q.get('where');
    if (!w || !on('where_live')) return;
    const [lon, lat] = w.split(',').map(Number); if (!isFinite(lon) || !isFinite(lat)) return;
    st.max = Math.min(90, Math.max(10, +q.get('max') || 40)); st.rail = q.get('rail') !== '0';
    if (q.get('w')) { st.w = {}; for (const kv of q.get('w').split(',')) { const [k, v] = kv.split(':'); if (k && isFinite(+v)) st.w[k] = Math.min(3, Math.max(0, +v)); } }
    if (!on('priorities_match')) { M.tab('where'); }
    setDest(lon, lat, q.get('dn') || '');
  },
});
})();
