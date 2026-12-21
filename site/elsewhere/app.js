import { build, nearest, distance, closeness, differences, character, searcher, Taste, WORDS, clamp, walk, translate, profile, typical } from './core.js';
import { draw as drawBlock, drawCity, describe } from './block.js';
import { Landscape } from './map.js';
import { CityMap, shade } from './geo.js';

const $ = s => document.querySelector(s), body = $('#body'), say = t => { $('#say').textContent = t; };
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const get = (f, as) => fetch(new URL(`data/${f}`, import.meta.url)).then(r => { if (!r.ok) throw new Error(`${f}: ${r.status}`); return r[as](); });
const cityHome = new URL('../', new URL('.', import.meta.url));
/* back to the city atlases, keeping the visitor's language and mode */
const query = new URLSearchParams([...new URLSearchParams(location.search)].filter(([k]) => k === 'lang' || k === 'mode')).toString();
const atlas = (slug, id) => `${cityHome}${slug ? slug + '/' : ''}${query ? '?' + query : ''}${id ? '#' + encodeURIComponent(id) : ''}`;
const MAIN = ['density', 'height', 'green', 'lively', 'rail', 'old'], ROUNDS = 12;
const plural = (n, w) => `${n.toLocaleString('en')} ${w}${n === 1 ? '' : 's'}`;
const list = a => (a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1]);
const cap = s => s[0].toUpperCase() + s.slice(1);

let D, map, geo, search, view, playing = 0, S = { sel: -1, z: null, moved: new Set(), to: '', trail: [] }, taste = null;

Promise.all([get('index.json', 'json'), get('values.bin', 'arrayBuffer'), get('shapes.bin', 'arrayBuffer')]).then(([i, v, s]) => {
  D = build(i, v, s); search = searcher(D); geo = new CityMap($('#stage'), D, i => geo.pick(i)); map = new Landscape($('#map'), D, i => open(i)); globalThis.elsewhere = { D, map };
  pads(); map.fit(false); document.fonts?.load('italic 700 20px "Gentium Book Plus"').then(() => map.draw());
  $('#by').innerHTML = '<option value="">height and green</option>' + D.M.map((m, j) => `<option value="${j}">${WORDS[m.id].name.toLowerCase()}</option>`).join('');
  addEventListener('hashchange', route);
  const first = !location.hash && !matchMedia('(prefers-reduced-motion: reduce)').matches && !seen(); route(); if (first) map.intro();
}).catch(e => { body.innerHTML = `<h1>The landscape did not load</h1><p class="lede">Reload the page to try again. If you are running it locally, build the data first with <code>python3 pipeline/elsewhere.py</code>.</p><p class="note">${esc(e.message)}</p>`; });

/* ---- the strip shared by every page of the site: this tab is current, the others lead back to the same place ---- */
function here() { const m = /^([a-z]+)(?:\/(.+))?$/.exec(decodeURIComponent(location.hash.slice(1))) || []; return m[1] === 'years' ? {} : { slug: m[1], id: m[2] }; }
const bar = globalThis.Brand?.mount($('#brand'), { product: 'atlas', lang: 'en', homeHref: atlas(''), items: [], value: null, onPick: s => { location.hash = s; },
  href: { atlas: () => atlas(here().slug, here().id), transit: () => 'https://torehan06.github.io/transit-reach/' }, extra: { id: 'elsewhere', label: 'Elsewhere', badge: 'Experimental', current: true } });
fetch(new URL('cities.json', cityHome)).then(r => r.json()).then(({ cities }) => bar.setItems(cities.map(c => ({ id: c.slug, label: c.name, sub: c.country, group: Brand.continentOf({ id: c.slug, country: c.country }) })))).catch(() => {});

/* ---- where we are: #city/place, #city, or nothing ---- */
function seen() { try { const v = sessionStorage.getItem('elsewhere-intro'); sessionStorage.setItem('elsewhere-intro', '1'); return v; } catch { return false; } }
function route() {
  bar?.setValue(here().slug); const h = decodeURIComponent(location.hash.slice(1)), [verb, rest = ''] = h.split('='), parts = rest.split('~'); clearInterval(playing); stage(null); map.set({ walk: null, year: null });
  if (verb === 'read') return reading(D.cities.findIndex(c => c.slug === parts[0]), D.cities.findIndex(c => c.slug === parts[1]), D.find(parts[2] || ''));
  if (verb === 'walk') return walking(D.find(parts[0] || ''), D.find(parts[1] || ''));
  if (verb === 'years') return years();
  if (verb === 'mine') return mine(parts.map(k => D.find(k)).filter(i => i >= 0));
  const i = D.find(h), c = D.cities.findIndex(q => q.slug === h.split('/')[0]);
  if (i >= 0) place(i); else if (c >= 0) city(c); else home();
}
/* the second canvas, over the landscape: a real city map, or the city you are building */
function stage(as) { const s = $('#stage'); s.hidden = !as; s.dataset.as = as || ''; $('#lens').hidden = !!as; $('#zoom').hidden = as === 'mine'; view = as === 'geo' ? geo : map; pads(); }
function open(i, trail) { S.next = trail; const h = '#' + D.key(i); if (decodeURIComponent(location.hash) === h) place(i); else location.hash = h; }
function pads() { const small = innerWidth < 760; map.pad = geo.pad = small ? { l: 0, r: 0, t: 56, b: $('#sheet').offsetHeight } : { l: $('#sheet').offsetWidth, r: 0, t: 0, b: 0 }; }
addEventListener('resize', () => { if (geo) { pads(); map.draw(); if ($('#stage').dataset.as === 'mine') mine.paint?.(); } });

/* ---- home ---- */
const P = (d, f, st = 'none') => `<path d="${d}" fill="${f}" stroke="${st}" stroke-width="1.5" stroke-linejoin="round"/>`, o = (x, y, r, f) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${f}" stroke="#1c2b3a" stroke-width="1.5"/>`;
const WAYS = [
  ['find', 'Find your neighbourhood’s doubles', 'Then change it, and see what it turns into', P('M2 9H44L56 20 44 31H2Z', '#ffd21f', '#1c2b3a') + o(12, 20, 4, '#d3222a')],
  ['read', 'Read one city through another', 'London labelled in Tokyo. Any two cities', P('M3 7L24 3 31 14 25 34 6 37Z', '#de8254', '#1c2b3a') + P('M31 14L50 6 56 27 25 34Z', '#f1c985', '#1c2b3a')],
  ['walk', 'Walk from one place to another', 'Through real places, each barely different from the last', '<path d="M6 32Q18 4 30 20T52 9" fill="none" stroke="#d3222a" stroke-width="2.5" stroke-dasharray="5 3"/>' + o(6, 32, 4, '#d3222a') + o(20, 15, 3, '#ffd21f') + o(35, 23, 3, '#ffd21f') + o(52, 9, 4, '#ffd21f')],
  ['blind', 'Choose without knowing the names', `${ROUNDS} choices show your taste, and where it lives`, P('M3 28L15 21 27 28 15 35Z', '#fff', '#1c2b3a') + P('M3 28V14L15 7 27 14V28L15 35Z', '#e9c9b4', '#1c2b3a') + P('M31 28L43 21 55 28 43 35Z', '#a9cf97', '#1c2b3a') + P('M37 27V22L43 19 49 22V27L43 30Z', '#fff', '#1c2b3a')],
  ['mine', 'Build a city from nine pieces', 'Take the parts you want from anywhere', [[29, 4], [17, 11], [41, 11], [29, 18]].map(([x, y], i) => P(`M${x} ${y}l11 6.5-11 6.5-11-6.5Z`, ['#fff', '#a9cf97', '#e9c9b4', '#ffd21f'][i], '#1c2b3a')).join('')],
  ['years', 'Watch it being built', '1975 to 2020, seen from space', [[4, 28, 9], [15, 23, 14], [26, 17, 20], [37, 11, 26], [48, 4, 33]].map(([x, y, h], i) => `<rect x="${x}" y="${y}" width="8" height="${h}" fill="${i < 1 ? '#cf9d83' : '#fff'}" stroke="#1c2b3a" stroke-width="1.5"/>`).join('')],
];
function home() {
  S.sel = -1; document.title = 'Elsewhere: every neighbourhood, next to the ones most like it';
  body.innerHTML = `<h1>Every neighbourhood, next to the ones most like it</h1>
    <p class="lede">${D.n.toLocaleString('en')} neighbourhoods from ${D.cities.length} cities, on one landscape. Distance here is difference: two places side by side are alike, even with an ocean between them.</p>
    <div class="ways" style="margin-top:20px">${WAYS.map(([id, t, d, svg]) => `<button data-way="${id}"><svg viewBox="0 0 58 40" aria-hidden="true">${svg}</svg><b>${t}</b><small>${d}</small></button>`).join('')}</div>
    <h2>See one city on the landscape</h2><select id="cities" aria-label="City"><option value="">Choose a city</option>${cityOptions()}</select>
    <h2>Reading the map</h2>
    <div class="key"><i style="background:linear-gradient(100deg,#86ac9e,#cfd7a8 35%,#ebdba6 55%,#f6decd)"></i><span>Higher ground: more people per km²</span><i style="background:#80b07c"></i><span>Woods: more public green space</span><i style="background:#8bb8ce"></i><span>Water: likeness changes abruptly here</span></div>
    <p class="note">Likeness compares twelve things measured the same way in every city: people, building height, ground built on, green space, street corners, places to eat and drink, everyday places, stations, main roads, slope, age and summer heat. It leaves out income, origin and votes, which each country counts differently. Zoom in to see each place's real outline.</p>
    <p class="note"><button class="link" id="replay">Play the opening again</button></p>
    <p class="note"><a href="${atlas('')}">All city atlases</a></p>
    <p class="note">Uses cookieless, aggregate analytics (GoatCounter). No cookies, no tracking IDs.</p>`;
  const ways = { find: () => $('#q').focus(), blind, read: () => { location.hash = 'read=london~tokyo'; }, walk: () => { location.hash = 'walk='; }, years: () => { location.hash = 'years'; }, mine: () => { location.hash = 'mine=' + kept().join('~'); } };
  for (const b of body.querySelectorAll('[data-way]')) b.onclick = ways[b.dataset.way]; $('#replay').onclick = () => { map.fit(false); map.intro(); }; $('#cities').onchange = e => { if (e.target.value) location.hash = e.target.value; };
  map.set({ sel: -1, target: -1, posts: [], city: -1, trail: [] }); map.fit();
}
const cityOptions = sel => [...D.cities.entries()].sort((a, b) => a[1].name.localeCompare(b[1].name)).map(([, c]) => `<option value="${c.slug}"${c.slug === sel ? ' selected' : ''}>${esc(c.name)}</option>`).join('');

/* ---- one place ---- */
const params = (i, z) => { const p = { fp: D.fp[i] }; D.M.forEach((m, j) => { p[m.id] = !z || !S.moved.has(j) ? D.value(i, j) : D.fromZ(j, z[j]); }); return p; };
function place(i) {
  const from = S.next; S = { sel: i, z: D.zOf(i), moved: new Set(), to: S.to, trail: from != null && from >= 0 ? [from, i] : [] };
  document.title = `${D.title(i)}, ${D.cities[D.city[i]].name} | Elsewhere`; const c = D.cities[D.city[i]], ch = character(D, i), nat = D.native(i);
  body.innerHTML = `<h1>${esc(D.title(i))}</h1><p class="where">${nat ? `<span>${esc(nat)}</span>, ` : ''}${esc(D.where(i))}. ${plural(D.pop[i], 'resident')}.</p>
    <p class="lede">${ch.length ? `Compared with all ${D.cities.length} cities: ${list(ch)}.` : `Close to the middle of all ${D.cities.length} cities on every measure.`} It lies in ${esc(kindName(D.kind(i)))}.</p>
    <div class="model stay"><canvas id="model" role="img"></canvas></div>
    <p class="note" id="cap"></p>
    <div class="row" style="justify-content:flex-start;margin-top:12px"><button class="go" id="walkto">Walk somewhere from here</button><button class="go" id="keep"></button></div>
    <div id="there"></div>
    <div class="row"><h2>Change it</h2><button class="link" id="reset" hidden>Put it back</button></div>
    <p class="note" style="margin:-6px 0 6px">Drag anything. The model follows, and so do the signposts above.</p><div id="verdict"></div>
    <div id="ms">${MAIN.map(row).join('')}<details><summary>Six more measures</summary>${D.M.filter(m => !MAIN.includes(m.id)).map(m => row(m.id)).join('')}</details></div>
    <p style="margin-top:22px"><a href="${atlas(c.slug, D.id[i])}">Full profile in the ${esc(c.name)} atlas</a></p>
    <p style="margin-top:8px"><a href="#${c.slug}">All of ${esc(c.name)} on the landscape</a></p>
    <p class="note">Values describe the blocks around the place, averaged over a few hundred metres, so that small and large units can be compared. They can differ slightly from the city atlas.</p>`;
  body.scrollTop = 0;
  $('#ms').addEventListener('input', e => { const j = +e.target.dataset.j; S.z[j] = +e.target.value; S.moved.add(j); update(); });
  $('#walkto').onclick = () => { location.hash = `walk=${D.key(i)}~`; }; const kb = $('#keep'), label = () => { const k = kept(); kb.textContent = k.includes(D.key(i)) ? `See your city (${k.length} of 9)` : k.length >= 9 ? 'Your city is full' : 'Add to your city'; }; label();
  kb.onclick = () => { const k = kept(); if (k.includes(D.key(i)) || k.length >= 9) location.hash = 'mine=' + k.join('~'); else { keep([...k, D.key(i)]); label(); } };
  $('#reset').onclick = () => { S.z = D.zOf(i); S.moved.clear(); D.M.forEach((m, j) => { $(`[data-j="${j}"]`).value = Number.isNaN(S.z[j]) ? 0 : S.z[j]; }); update(); $('#ms input').focus(); };
  map.set({ city: -1 }); update(true); say(`${D.title(i)}, ${c.name}`);
}
const kindName = k => (/^(The|Old|New|Quiet|Far|Park|Leafy|Houses|Stacked|Scattered)/.test(k) ? `“${k}”` : k);
const row = id => { const j = D.j[id], z = S.z[j], w = WORDS[id]; return `<label class="m"><span>${w.name}</span><output></output><input type="range" min="${-D.clip}" max="${D.clip}" step="0.02" value="${Number.isNaN(z) ? 0 : z}" data-j="${j}"></label>`; };

let blockTimer = 0;
function update(first) {
  const i = S.sel, changed = S.moved.size > 0, to = D.cities.findIndex(c => c.slug === S.to), here = D.city[i];
  for (const el of document.querySelectorAll('#ms input')) {
    const j = +el.dataset.j, m = el.closest('.m'), z = S.z[j], v = S.moved.has(j) ? D.fromZ(j, z) : D.value(i, j), txt = v == null ? 'not measured' : WORDS[D.M[j].id].f(v);
    m.classList.toggle('moved', S.moved.has(j)); m.classList.toggle('none', v == null); m.querySelector('output').textContent = txt; el.setAttribute('aria-valuetext', txt); el.style.setProperty('--at', `${(+el.value + D.clip) / (2 * D.clip) * 100}%`);
  }
  $('#reset').hidden = !changed;
  cancelAnimationFrame(blockTimer); blockTimer = requestAnimationFrame(() => { const cv = $('#model'); if (!cv) return; const s = drawBlock(cv, params(i, S.z), i); if (!s) return; cv.setAttribute('aria-label', describe(s)); $('#cap').textContent = `A typical 240 m square, modelled from the numbers${changed ? ' as you changed them' : ''}. The street plan is invented. Each dot is ten residents, red is a place to eat or drink, brick is what stood by 1975.`; });
  const skip = new Set([i]), posts = to >= 0 && to !== here ? nearest(D, S.z, 5, { city: to, skip }) : changed ? nearest(D, S.z, 6, { per: 2, skip }) : nearest(D, S.z, 6, { per: 1, notCity: here, skip });
  const best = changed ? nearest(D, S.z, 1)[0] : null, none = best && best.d > D.lone[3];
  const moving = `<label class="moving">Look in <select id="to"><option value="">every city</option>${cityOptions(S.to)}</select></label>`;
  let head, lead = '';
  if (changed) { head = 'Places already like that'; lead = none ? `<p class="verdict">None of the ${D.n.toLocaleString('en')} places is really like this. These come nearest.</p>` : best.i === i ? `<p class="verdict">Still closest to ${esc(D.title(i))} itself. Push further.</p>` : `<p class="verdict">It has turned into ${esc(D.short(best.i))}, ${esc(D.cities[D.city[best.i]].name)}.</p>`; }
  else if (to >= 0 && to !== here) { head = `Its doubles in ${D.cities[to].name}`; const d = posts[0].d; if (d > D.lone[2]) lead = `<p class="verdict">${esc(D.cities[to].name)} has nothing really like it. These come nearest.</p>`; }
  else { head = 'Its doubles elsewhere'; if (posts[0].d > D.lone[2]) lead = '<p class="verdict">Few places are this hard to match. These come nearest.</p>'; }
  const act = document.activeElement?.id === 'to';
  $('#there').innerHTML = `<h2>${esc(head)}</h2>${moving}${changed ? '' : lead}<div class="posts">${posts.map(p => post(p, S.z, i)).join('')}</div>`;
  $('#verdict').innerHTML = changed ? lead : '';
  const sel = $('#to'); if (act) sel.focus(); sel.onchange = () => { S.to = sel.value; update(true); };
  for (const b of document.querySelectorAll('#there .post')) b.onclick = () => open(+b.dataset.i, i);
  const target = changed && best && best.i !== i ? best.i : -1; map.set({ sel: i, target, posts: target < 0 ? posts : posts.filter(p => p.i !== target), trail: target >= 0 ? [i, target] : S.trail });
  if (first) map.frame([i, ...posts.map(p => p.i)]); else if (target >= 0) say(`Now closest to ${D.short(target)}, ${D.cities[D.city[target]].name}`);
}
function post(p, z, from) {
  const west = from >= 0 && D.x(p.i) < D.x(from), diff = z ? differences(D, z, p.i, 2) : [], how = z ? closeness(D, p.d) : '';
  return `<button class="post${west ? ' west' : ''}" data-i="${p.i}"><span><b>${esc(D.short(p.i))}</b><em>${esc(D.cities[D.city[p.i]].name)}</em><small>${z ? esc(cap(how) + (diff.length ? `${p.d > D.lone[2] ? ':' : ', but'} ${list(diff)}` : ', no clear difference')) : esc(p.text || '')}</small></span></button>`;
}

/* ---- one city ---- */
function city(c) {
  S.sel = -1; const me = D.cities[c], all = []; for (let i = 0; i < D.n; i++) if (D.city[i] === c) all.push(i); document.title = `${me.name} | Elsewhere`;
  const kin = D.kin[c].map((v, q) => [v, q]).sort((a, b) => b[0] - a[0]).slice(0, 4), kinds = {}; all.forEach(i => { kinds[D.kind(i)] = (kinds[D.kind(i)] || 0) + 1; });
  const ok = all.filter(i => D.pop[i] >= 1000), own = ok.length ? ok : all;
  const alien = own.reduce((a, b) => (D.loneOf(b) < D.loneOf(a) ? b : a)), rare = own.reduce((a, b) => (D.loneOf(b) > D.loneOf(a) ? b : a));
  const bar = Object.entries(kinds).sort((a, b) => b[1] - a[1]).slice(0, 6), pct = v => `${Math.round(v * 100)}%`;
  const t = D.twin[alien];
  body.innerHTML = `<h1>${esc(me.name)}</h1><p class="where">${plural(all.length, 'neighbourhood')}, in red on the landscape</p>
    <p class="lede">Outside ${esc(me.name)}, its neighbourhoods look most like ${esc(D.cities[kin[0][1]].name)}, then ${esc(D.cities[kin[1][1]].name)}.</p>
    <h2>Which city each neighbourhood is most like</h2><div class="bars">${kin.map(([v, q]) => `<span>${esc(D.cities[q].name)}</span><i style="width:${v / kin[0][0] * 100}%"></i><span>${pct(v)}</span>`).join('')}</div>
    <h2>What it is made of</h2><div class="bars">${bar.map(([k, v]) => `<span>${esc(k)}</span><i style="width:${v / bar[0][1] * 100}%"></i><span>${pct(v / all.length)}</span>`).join('')}</div>
    <h2>Go and look</h2><div class="posts">${[[typical(D, all), 'The most typical place in the city'], [alien, `Could pass for ${D.short(t)}, ${D.cities[D.city[t]].name}`], [rare, 'The hardest to match anywhere else']].map(([i, text]) => post({ i, text })).join('')}</div>
    <p style="margin-top:22px"><a href="#read=${me.slug}~${D.cities[kin[0][1]].slug}">Read ${esc(me.name)} through ${esc(D.cities[kin[0][1]].name)}</a></p>
    <p style="margin-top:8px"><a href="${atlas(me.slug)}">Open the ${esc(me.name)} atlas</a></p>
    <p class="note">Shares count neighbourhoods, not people. Cities with few neighbourhoods here (${plural(all.length, 'neighbourhood')} for ${esc(me.name)}) give rougher shares.</p>`;
  body.scrollTop = 0; for (const b of document.querySelectorAll('.post')) b.onclick = () => open(+b.dataset.i);
  map.set({ sel: -1, target: -1, posts: [], trail: [], city: c }); map.fit(); say(`${me.name}: ${all.length} neighbourhoods`);
}

/* ---- a search box anywhere: box(host, label, value, only this city, what to do with the choice) ---- */
function box(host, label, value, only, done) {
  host.className = 'ask'; const id = host.id; host.innerHTML = `<label for="${id}-q">${esc(label)}</label><input id="${id}-q" type="search" autocomplete="off" spellcheck="false" value="${esc(value)}" role="combobox" aria-expanded="false" aria-controls="${id}-l" aria-autocomplete="list"><ul id="${id}-l" role="listbox" hidden></ul>`;
  const q = host.querySelector('input'), ul = host.querySelector('ul'); let hits = [], at = 0; const close = () => { ul.hidden = true; q.setAttribute('aria-expanded', 'false'); };
  const paint = () => { ul.innerHTML = hits.map((i, n) => `<li role="option" id="${id}-${n}" aria-selected="${n === at}" data-n="${n}">${esc(D.title(i))}<small>${esc(D.where(i))}</small></li>`).join('') || '<li>No neighbourhood by that name.</li>'; q.setAttribute('aria-activedescendant', hits.length ? `${id}-${at}` : ''); };
  q.oninput = () => { if (!q.value.trim()) return close(); hits = search(q.value, only != null ? 4000 : 8).filter(i => only == null || D.city[i] === only).slice(0, 8); at = 0; paint(); ul.hidden = false; q.setAttribute('aria-expanded', 'true'); };
  q.onfocus = () => q.select(); q.onblur = close; ul.onpointerdown = e => { e.preventDefault(); const li = e.target.closest('[data-n]'); if (li) { close(); done(hits[+li.dataset.n]); } };
  q.onkeydown = e => { if (e.key === 'Escape') close(); if (ul.hidden) return; if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); at = clamp(at + (e.key === 'ArrowDown' ? 1 : -1), 0, Math.max(0, hits.length - 1)); paint(); } if (e.key === 'Enter' && hits[at] != null) { close(); done(hits[at]); } };
  return q;
}
const model = (cv, i) => { const s = drawBlock(cv, params(i), i); if (s) cv.setAttribute('aria-label', describe(s)); };

/* ---- read one city through another ---- */
let readN = 0;
async function reading(a, b, ask) {
  if (a < 0) a = 0; if (b < 0 || b === a) b = a ? 0 : 1; const A = D.cities[a], B = D.cities[b], me = ++readN, to = (x, y, q) => { location.hash = `read=${x}~${y}${q ? '~' + q : ''}`; }; S.sel = -1; document.title = `${A.name} read through ${B.name} | Elsewhere`; if (ask >= 0 && D.city[ask] !== b) ask = -1;
  stage('geo'); $('#stage').setAttribute('aria-label', `Map of ${A.name}, labelled with places in ${B.name}`);
  body.innerHTML = `<h1>${esc(A.name)}, for someone who knows ${esc(B.name)}</h1>
    <div style="display:grid;grid-template-columns:auto 1fr;gap:8px 12px;align-items:center;margin-top:14px"><label for="ra">Show</label><select id="ra">${cityOptions(A.slug)}</select><label for="rb">I know</label><select id="rb">${cityOptions(B.slug)}</select></div>
    <p style="margin-top:8px"><button class="link" id="swap">Swap them</button></p><div id="ask" style="margin-top:18px"></div><div id="out"><p class="note">Reading ${esc(A.name)}…</p></div>`;
  body.scrollTop = 0; $('#ra').onchange = e => to(e.target.value, B.slug === e.target.value ? A.slug : B.slug); $('#rb').onchange = e => to(e.target.value === A.slug ? B.slug : A.slug, e.target.value); $('#swap').onclick = () => to(B.slug, A.slug);
  box($('#ask'), `Where is this part of ${B.name} here?`, ask >= 0 ? D.title(ask) : '', b, i => to(A.slug, B.slug, D.key(i)));
  geo.set({ color: null, labels: [], marks: [], sel: -1, hover: -1 }); const T = translate(D, a, b);
  try { await geo.load(a, cityHome); } catch (e) { $('#out').innerHTML = `<p class="verdict">The map of ${esc(A.name)} did not load. Reload the page to try again.</p><p class="note">${esc(e.message)}</p>`; return; }
  if (me !== readN) return;
  const tip = i => [D.short(T.doubles.get(i).i), D.short(i)], pair = i => { geo.set({ sel: i }); const q = T.doubles.get(i), box = $('#pair'); if (!box) return; box.innerHTML = `<h2>${esc(D.short(i))} is ${q.d > D.lone[2] ? 'a little like' : 'like'} ${esc(D.short(q.i))}</h2><div class="two">${[i, q.i].map(x => `<div><canvas role="img"></canvas><p><a href="#${esc(D.key(x))}">${esc(D.short(x))}</a><br>${esc(D.where(x))}</p></div>`).join('')}</div><p class="note">${esc(cap(closeness(D, q.d)))}. Next to ${esc(D.short(i))}, ${esc(D.short(q.i))} is ${list(differences(D, D.zOf(i), q.i, 3)) || 'not clearly different on anything'}.</p>`; box.querySelectorAll('canvas').forEach((cv, k) => model(cv, [i, q.i][k])); box.scrollIntoView({ block: 'nearest' }); };
  geo.pick = pair;
  if (ask >= 0) {
    const z = D.zOf(ask), all = nearest(D, z, 1e9, { city: a }), top = all.slice(0, 5);
    geo.set({ tip, labels: [], marks: top.map((p, n) => ({ i: p.i, big: D.short(p.i), small: n ? closeness(D, p.d) : 'closest of all' })), color: i => shade((distance(D, z, i) - 0.2) / 1.1) });
    $('#out').innerHTML = `<h2>The ${esc(D.short(ask))} of ${esc(A.name)}</h2>${top[0].d > D.lone[2] ? `<p class="verdict">${esc(A.name)} has nothing really like it. These come nearest.</p>` : ''}<div class="posts">${top.map(p => post(p, z, -1)).join('')}</div><div class="ramp" style="margin-top:18px"></div><div class="row note" style="margin:0"><span>Like ${esc(D.short(ask))}</span><span>Nothing like it</span></div><p style="margin-top:12px"><a href="#read=${A.slug}~${B.slug}">Show all of ${esc(A.name)} again</a></p><div id="pair"></div>`;
    for (const el of body.querySelectorAll('.post')) el.onclick = () => pair(+el.dataset.i); return;
  }
  const far = i => Math.hypot((D.lon[i] - B.lon) * Math.cos(B.lat / 57.3), D.lat[i] - B.lat) * 111, ds = []; for (let i = 0; i < D.n; i++) if (D.city[i] === b) ds.push(far(i)); ds.sort((x, y) => x - y); const pos = d => { let lo = 0, hi = ds.length; while (lo < hi) { const m = (lo + hi) >> 1; if (ds[m] < d) lo = m + 1; else hi = m; } return lo / ds.length; };
  const tone = new Map(T.places.map(i => [i, pos(far(T.doubles.get(i).i))])), good = T.places.filter(i => T.doubles.get(i).d <= D.lone[1]).length / T.places.length;
  geo.set({ tip, marks: [], color: i => shade(tone.get(i)), labels: T.districts.map(d => ({ members: d.members, pop: d.pop, big: D.short(d.i), small: d.name })) });
  $('#out').innerHTML = `<p class="lede">${Math.round(good * 100)}% of ${esc(A.name)} has a close match in ${esc(B.name)}. Click anywhere on the map to see which.</p><div id="pair"></div>
    <h2>Colours</h2><div class="ramp"></div><div class="row note" style="margin:0"><span>Like the middle of ${esc(B.name)}</span><span>Like its edges</span></div>
    <h2>District by district</h2><table>${T.districts.slice(0, 60).map(d => `<tr><td>${esc(d.name)}</td><td><b>${esc(D.short(d.i))}</b>${d.d > D.lone[2] ? ' <span class="note">(loosely)</span>' : ''}</td></tr>`).join('')}</table>
    <p class="note">Each district takes the name of the closest match to its most typical neighbourhood, and no name is used twice. Districts are mixed, so zoom in or click for the neighbourhoods inside them.</p>`;
}

/* ---- walk from one place to another ---- */
let steps = null;
async function walking(a, b) {
  S.sel = -1; document.title = 'A walk | Elsewhere'; const go = (x, y) => { location.hash = `walk=${x >= 0 ? D.key(x) : ''}~${y >= 0 ? D.key(y) : ''}`; };
  body.innerHTML = `<h1>${a >= 0 && b >= 0 ? `From ${esc(D.short(a))} to ${esc(D.short(b))}` : 'Walk from one place to another'}</h1><p class="lede">${a >= 0 && b >= 0 ? '' : 'Pick two places, however different. The way between them runs through real neighbourhoods, each as like the last as possible.'}</p>
    <div id="wa" style="margin-top:14px"></div><div id="wb"></div><p><button class="link" id="deal">Surprise me</button></p><div id="out"></div>`; body.scrollTop = 0;
  const qa = box($('#wa'), 'From', a >= 0 ? `${D.title(a)}, ${D.cities[D.city[a]].name}` : '', null, i => go(i, b)), qb = box($('#wb'), 'To', b >= 0 ? `${D.title(b)}, ${D.cities[D.city[b]].name}` : '', null, i => go(a, i));
  $('#deal').onclick = () => { const pick = () => { const c = Math.random() * D.cities.length | 0; let q = 0; for (let k = 0; k < c; k++) q += D.count[k]; return q + (Math.random() * D.count[c] | 0); }; let x = pick(), y = pick(); for (let t = 0; t < 40 && distance(D, D.zOf(x), y) < 1.5; t++) { x = pick(); y = pick(); } go(x, y); };
  if (a < 0 || b < 0) { map.set({ city: -1, trail: [], target: -1, sel: a, posts: [] }); if (a >= 0) { map.show(a, 14); qb.focus(); } else { map.fit(); qa.focus(); } return; }
  if (!steps) try { steps = new Uint16Array(await get('steps.bin', 'arrayBuffer')); } catch (e) { $('#out').innerHTML = `<p class="verdict">The paths did not load. Reload the page to try again.</p>`; return; }
  if (!decodeURIComponent(location.hash).startsWith('#walk=')) return;
  const W = walk(D, steps, a, b); if (!W) { $('#out').innerHTML = '<p class="verdict">No way through was found between these two.</p>'; return; }
  const cities = new Set(W.map(i => D.city[i])).size;
  $('.lede').textContent = W.length < 3 ? 'They are already neighbours in likeness.' : `${W.length - 1} steps through ${plural(cities, 'city').replace('citys', 'cities')}.`;
  $('#out').innerHTML = `<div class="model stay"><canvas id="model" role="img"></canvas></div><p id="now" style="margin-top:8px"></p><input class="range" id="at" type="range" min="0" max="${W.length - 1}" value="0" step="1" aria-label="Step"><button class="go" id="play">Play the walk</button>
    <h2>The way</h2><ol class="steps">${W.map((i, n) => { const d = n ? differences(D, D.zOf(W[n - 1]), i, 2, 0.3) : []; return `<li><button data-n="${n}"><b>${esc(D.short(i))}</b><small>${esc(D.cities[D.city[i]].name)}${n ? `. ${esc(cap(list(d) || 'barely a change'))}` : ''}</small></button></li>`; }).join('')}</ol><p class="note">Click a step to go there. Each line says what changes from the step before. Given the choice, the walk prefers to change city.</p>`;
  const show = n => { $('#at').value = n; model($('#model'), W[n]); $('#now').innerHTML = `<b>${esc(D.short(W[n]))}</b>, ${esc(D.cities[D.city[W[n]]].name)} <a href="#${esc(D.key(W[n]))}">Open</a>`; body.querySelectorAll('.steps li').forEach((l, k) => l.classList.toggle('at', k === n)); map.set({ sel: W[n] }); };
  const halt = () => { clearInterval(playing); playing = 0; const b = $('#play'); if (b) b.textContent = 'Play the walk'; };
  $('#at').oninput = e => { halt(); show(+e.target.value); }; body.querySelectorAll('.steps button').forEach(b => { b.onclick = () => { halt(); show(+b.dataset.n); }; });
  $('#play').onclick = () => { if (playing) return halt(); let n = +$('#at').value; if (n >= W.length - 1) n = -1; $('#play').textContent = 'Stop'; const tick = () => { if (!$('#at')) return halt(); show(++n); if (n >= W.length - 1) halt(); }; playing = setInterval(tick, 1100); tick(); };
  map.set({ city: -1, trail: [], target: -1, posts: [{ i: a }, { i: b }], walk: W }); show(0); map.frame(W);
}

/* ---- 1975 to 2020 ---- */
let growth = null;
async function years() {
  S.sel = -1; document.title = '1975 to 2020 | Elsewhere'; map.set({ sel: -1, target: -1, posts: [], trail: [], city: -1 }); map.fit();
  if (!growth) try { growth = new Uint8Array(await get('growth.bin', 'arrayBuffer')); } catch (e) { body.innerHTML = '<h1>The satellite record did not load</h1><p class="lede">Reload the page to try again.</p>'; return; }
  if (location.hash !== '#years') return; const E = D.epochs;
  body.innerHTML = `<h1>Watch it being built</h1><p class="year" id="yr"></p><input class="range" id="at" type="range" min="0" max="${E.length - 1}" step="1" aria-label="Year"><button class="go" id="play">Play</button><p class="lede" id="yt"></p>
    <h2>How much of today’s city was there</h2><div class="bars" id="yb"></div><p class="note">White paper covers what was not built yet: the whiter a place, the less of its present built-up ground existed. From satellite images every five years (GHS-BUILT-S, European Commission). It shows ground being covered, not buildings being replaced, so a rebuilt centre looks old. Places keep the position they have today.</p>`; body.scrollTop = 0;
  const order = D.cities.map((c, i) => i).sort((a, b) => D.grown[b][0] - D.grown[a][0]); $('#yb').innerHTML = order.map(c => `<a href="#${D.cities[c].slug}">${esc(D.cities[c].name)}</a><i></i><span></span>`).join(''); const bars = [...$('#yb').querySelectorAll('i')], nums = [...$('#yb').querySelectorAll('span')];
  const show = n => { const y = growth.subarray(n * D.n, (n + 1) * D.n); let half = 0, ok = 0; for (const v of y) if (v !== 255) { ok++; if (v < 125) half++; } $('#at').value = n; $('#at').setAttribute('aria-valuetext', E[n]); $('#yr').textContent = E[n]; $('#yt').textContent = half ? `${half.toLocaleString('en')} of these ${ok.toLocaleString('en')} places had less than half the built-up ground they have today.` : 'Every place has at least half the built-up ground it has today.'; order.forEach((c, k) => { bars[k].style.width = `${D.grown[c][n] * 100}%`; nums[k].textContent = `${Math.round(D.grown[c][n] * 100)}%`; }); map.set({ year: y }); };
  const halt = () => { clearInterval(playing); playing = 0; const b = $('#play'); if (b) b.textContent = 'Play'; }; $('#at').oninput = e => { halt(); show(+e.target.value); };
  $('#play').onclick = () => { if (playing) return halt(); let n = +$('#at').value; if (n >= E.length - 1) n = -1; $('#play').textContent = 'Stop'; const tick = () => { if (!$('#yr')) return halt(); show(++n); if (n >= E.length - 1) halt(); }; playing = setInterval(tick, 800); tick(); }; show(0);
}

/* ---- build a city ---- */
function kept() { try { return JSON.parse(localStorage.getItem('elsewhere-city') || '[]').filter(k => D.find(k) >= 0).slice(0, 9); } catch { return []; } }
function keep(k) { try { localStorage.setItem('elsewhere-city', JSON.stringify(k)); } catch { /* private window: the address still holds the city */ } }
function mine(P) {
  P = [...new Set(P)].slice(0, 9); S.sel = -1; document.title = 'Your city | Elsewhere'; stage('mine'); const set = k => { keep(k); const h = 'mine=' + k.join('~'); if (decodeURIComponent(location.hash.slice(1)) === h) route(); else location.hash = h; }, keys = P.map(D.key); keep(keys);
  const cv = $('#stage'); cv.setAttribute('aria-label', P.length ? `Your city: ${P.map(i => `${D.short(i)} from ${D.cities[D.city[i]].name}`).join(', ')}` : 'Your city, still empty');
  mine.paint = () => { const small = innerWidth < 760, at = drawCity(cv, Array.from({ length: 9 }, (_, q) => (P[q] != null ? { p: params(P[q]), seed: P[q] } : null)), { l: map.pad.l + 20, r: 20, t: small ? 20 : 40, b: map.pad.b + (small ? 14 : 40) }); const g = cv.getContext('2d'); g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineJoin = 'round';
    P.forEach((i, q) => { const [x, y, r] = at[q], s = clamp(r / 11, 10, 19); g.strokeStyle = 'rgba(255,255,255,.92)'; g.lineWidth = 4; g.fillStyle = '#1c2b3a'; g.font = `italic 700 ${s}px "Gentium Book Plus", Georgia, serif`; g.strokeText(D.short(i), x, y); g.fillText(D.short(i), x, y); g.font = `${s * 0.72}px "Istok Web", sans-serif`; g.strokeText(D.cities[D.city[i]].name, x, y + s); g.fillText(D.cities[D.city[i]].name, x, y + s); }); };
  let facts = ''; if (P.length) {
    const z = profile(D, P, () => 1), real = D.cities.map((c, q) => { D.means ||= []; const m = D.means[q] ||= profile(D, Array.from({ length: D.n }, (_, i) => i).filter(i => D.city[i] === q)); let s = 0; for (let j = 0; j < D.k; j++) { const d = z[j] - m[j]; if (d === d) s += D.M[j].w * d * d; } return [Math.sqrt(s), q]; }).sort((a, b) => a[0] - b[0]);
    const avg = id => { const v = P.map(i => D.value(i, D.j[id])).filter(x => x != null); return v.length ? WORDS[id].f(v.reduce((a, b) => a + b, 0) / v.length) : 'not measured'; }, std = Array.from(z, (v, j) => [v * Math.sqrt(D.M[j].w), j]).filter(q => q[0] === q[0]).sort((a, b) => Math.abs(b[0]) - Math.abs(a[0])).slice(0, 3);
    facts = `<h2>What you built</h2><p>Of the real cities, it comes closest to <a href="#${D.cities[real[0][1]].slug}">${esc(D.cities[real[0][1]].name)}</a>, then ${esc(D.cities[real[1][1]].name)}. It is furthest from ${esc(D.cities[real[real.length - 1][1]].name)}. Against all ${D.cities.length} cities it is ${list(std.map(([v, j]) => (v > 0 ? WORDS[D.M[j].id].more : WORDS[D.M[j].id].less)))}.</p>
      <table style="margin-top:10px">${['density', 'height', 'green', 'lively', 'rail', 'old'].map(id => `<tr><td>${WORDS[id].name}</td><td>${avg(id)}</td></tr>`).join('')}</table><p class="note">Plain averages of your pieces, each counting the same.</p>`;
  }
  body.innerHTML = `<h1>Your city</h1><p class="lede">${P.length ? `${P.length} of 9 pieces, from ${new Set(P.map(i => D.city[i])).size === 1 ? 'one city' : new Set(P.map(i => D.city[i])).size + ' cities'}. The address of this page is the city: copy it to share.` : 'Nine empty plots. Take a neighbourhood from anywhere for each one.'}</p>
    ${P.length < 9 ? '<div id="more" style="margin-top:14px"></div>' : ''}<p><button class="link" id="fill">${P.length && P.length < 9 ? 'Fill the rest by chance' : 'Deal nine by chance'}</button>${P.length ? ' &nbsp; <button class="link" id="clear">Clear it</button>' : ''}</p>
    ${facts}${P.length ? `<h2>Pieces</h2><ul class="pieces">${P.map((i, q) => `<li><span><a href="#${esc(keys[q])}">${esc(D.short(i))}</a><small>${esc(D.where(i))}</small></span><button class="link" data-q="${q}" aria-label="Remove ${esc(D.short(i))}">Remove</button></li>`).join('')}</ul><p class="note">Every piece is drawn to the same scale, flat. Dots are residents, ten each.</p>` : ''}`; body.scrollTop = 0;
  if ($('#more')) box($('#more'), 'Add a piece', '', null, i => set([...keys, D.key(i)]));
  $('#fill').onclick = () => { const k = P.length < 9 ? [...keys] : [], used = new Set(k.map(x => x.split('/')[0])), left = D.cities.map((_, q) => q).filter(q => !used.has(D.cities[q].slug)); while (k.length < 9 && left.length) { const c = left.splice(Math.random() * left.length | 0, 1)[0]; let o = 0; for (let q = 0; q < c; q++) o += D.count[q]; k.push(D.key(o + (Math.random() * D.count[c] | 0))); } set(k); };
  if ($('#clear')) $('#clear').onclick = () => set([]); for (const b of body.querySelectorAll('.pieces button')) b.onclick = () => set(keys.filter((_, q) => q !== +b.dataset.q));
  requestAnimationFrame(mine.paint); document.fonts?.load('italic 700 20px "Gentium Book Plus"').then(() => { if (cv.dataset.as === 'mine') mine.paint(); });
}

/* ---- blind viewing ---- */
function blind() {
  const dlg = $('#blind'); taste = new Taste(D); let pair; const facts = i => { const v = id => D.value(i, D.j[id]), f = (id, t) => `<li><span>${t}</span>${v(id) == null ? 'not measured' : WORDS[id].f(v(id))}</li>`; return f('density', 'People') + f('lively', 'Eat and drink') + f('green', 'Public green') + f('rail', 'Near a station') + f('daily', 'Everyday places') + f('slope', 'Slope'); };
  const show = () => {
    pair = taste.pair(); const n = taste.obs.length;
    dlg.innerHTML = `<div class="bv"><div class="row"><h1 id="blind-h">Which would you rather live in?</h1><button class="link" id="quit">Stop</button></div>
      <div class="row" style="margin-top:8px"><p>Two real places, names hidden until the end. Choice ${n + 1} of ${ROUNDS}.</p><div class="tally" aria-hidden="true">${Array.from({ length: ROUNDS }, (_, i) => `<i class="${i < n ? 'on' : ''}"></i>`).join('')}</div></div>
      <div class="pair">${pair.map((i, s) => `<button class="pick" data-s="${s}"><canvas aria-hidden="true"></canvas><ul>${facts(i)}</ul><strong>${s ? 'This one <small>(right arrow key)</small>' : 'This one <small>(left arrow key)</small>'}</strong></button>`).join('')}</div>
      <p class="note">Models are drawn from each place's numbers. Dots are residents, ten each. Red is somewhere to eat or drink, brick was standing by 1975.</p></div>`;
    dlg.querySelectorAll('.pick').forEach((b, s) => { drawBlock(b.querySelector('canvas'), params(pair[s]), pair[s]); b.onclick = () => choose(s); }); $('#quit').onclick = () => dlg.close();
  };
  const choose = s => { taste.choose(pair[s], pair[1 - s]); if (taste.obs.length >= ROUNDS) { dlg.close(); result(); } else { show(); dlg.querySelector('.pick').focus(); } };
  dlg.onkeydown = e => { if (e.key === 'ArrowLeft') { e.preventDefault(); choose(0); } if (e.key === 'ArrowRight') { e.preventDefault(); choose(1); } };
  dlg.showModal(); show(); dlg.querySelector('.pick').focus();
}
function result(to = '') {
  S.sel = -1; history.replaceState(null, '', location.pathname + location.search); document.title = 'Your taste | Elsewhere';
  const why = taste.reasons(), u = Float64Array.from({ length: D.n }, (_, i) => taste.score(i)), order = Array.from(u.keys()).sort((a, b) => u[a] - u[b]), rank = new Float32Array(D.n); order.forEach((i, r) => { rank[i] = r / (D.n - 1); });
  const c = D.cities.findIndex(q => q.slug === to), top = taste.ranking(6, c >= 0 ? { per: 6, city: c } : {}), pc = i => `${Math.max(0.1, (1 - rank[i]) * 100).toFixed(rank[i] > 0.99 ? 1 : 0)}%`;
  const byCity = D.cities.map((q, ci) => { let s = 0, n = 0; for (let i = 0; i < D.n; i++) if (D.city[i] === ci) { n++; if (rank[i] >= 0.9) s++; } return [s / n, ci]; }).sort((a, b) => b[0] - a[0]).slice(0, 5);
  body.innerHTML = `<h1>Your kind of place</h1>
    <p class="lede">${why.length ? `Given the choice, you lean ${list(why.map(([id, d]) => (d > 0 ? WORDS[id].more : WORDS[id].less)))}.` : 'Your choices point in no single direction.'}</p>
    <h2>Where it is</h2><label class="moving">Look in <select id="to"><option value="">every city</option>${cityOptions(to)}</select></label>
    <div class="posts">${top.map(p => post({ i: p.i, text: `In the top ${pc(p.i)} for you: ${list(character(D, p.i, 2)) || 'close to average'}` })).join('')}</div>
    <h2>Cities with the most of it</h2><div class="bars">${byCity.map(([v, q]) => `<span>${esc(D.cities[q].name)}</span><i style="width:${v / (byCity[0][0] || 1) * 100}%"></i><span>${Math.round(v * 100)}%</span>`).join('')}</div>
    <p class="note">Share of each city's neighbourhoods that fall in your top tenth.</p>
    <h2>What you turned down, and what you took</h2><ol class="note">${taste.picks.map(([a, b]) => `<li>${link(a)} over ${link(b)}</li>`).join('')}</ol>
    <p style="margin-top:18px"><button class="link" id="again">Choose again</button></p>
    <p class="note">${ROUNDS} choices give a sketch, not a verdict. Rent, safety, schools and who your neighbours are do not come into it. Your choices stay in this tab.</p>`;
  body.scrollTop = 0; $('#to').onchange = e => result(e.target.value); $('#again').onclick = blind; for (const b of document.querySelectorAll('.post')) b.onclick = () => open(+b.dataset.i);
  const opt = $('#by'); if (!opt.querySelector('[value=taste]')) opt.insertAdjacentHTML('beforeend', '<option value="taste">your taste</option>'); opt.value = 'taste'; S.rank = rank;
  map.set({ sel: -1, target: -1, trail: [], city: -1, posts: top.map(p => ({ i: p.i })), lens: rank }); map.fit(); tasteRank = rank; say('Your result is ready');
}
const link = i => `<a href="#${esc(D.key(i))}">${esc(D.title(i))}, ${esc(D.cities[D.city[i]].name)}</a>`;
let tasteRank = null;

/* ---- controls around the map ---- */
$('#by').onchange = e => { const v = e.target.value; if (v === '') return map.set({ lens: null }); if (v === 'taste') return map.set({ lens: tasteRank }); const j = +v; map.set({ lens: Float32Array.from({ length: D.n }, (_, i) => { const z = D.Z[i * D.k + j]; return clamp(((z === z ? z : 0) + D.clip) / (2 * D.clip), 0, 1); }) }); };
$('#zoom').onclick = e => { const z = e.target.dataset.z; if (z && view) +z ? view.zoom(+z) : view.fit(); };
$('#home').onclick = e => { e.preventDefault(); if (location.hash) location.hash = ''; else if (D) home(); };

/* search */
{ const q = $('#q'), ul = $('#hits'); let hits = [], at = 0;
  const paint = () => { ul.innerHTML = hits.length ? hits.map((i, n) => `<li role="option" id="h${n}" aria-selected="${n === at}" data-n="${n}">${esc(D.title(i))}${D.native(i) ? ` ${esc(D.native(i))}` : ''}<small>${esc(D.where(i))}</small></li>`).join('') : '<li>No neighbourhood by that name in these cities. Try the district or the city.</li>'; q.setAttribute('aria-activedescendant', hits.length ? `h${at}` : ''); };
  const close = () => { ul.hidden = true; q.setAttribute('aria-expanded', 'false'); }, pick = n => { if (hits[n] == null) return; close(); q.value = ''; q.blur(); open(hits[n]); };
  q.oninput = () => { if (!D || !q.value.trim()) return close(); hits = search(q.value); at = 0; paint(); ul.hidden = false; q.setAttribute('aria-expanded', 'true'); };
  q.onkeydown = e => { if (e.key === 'Escape') return close(); if (ul.hidden) return; if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); at = clamp(at + (e.key === 'ArrowDown' ? 1 : -1), 0, hits.length - 1); paint(); $(`#h${at}`)?.scrollIntoView({ block: 'nearest' }); } if (e.key === 'Enter') pick(at); };
  ul.onpointerdown = e => { e.preventDefault(); const li = e.target.closest('[data-n]'); if (li) pick(+li.dataset.n); }; q.onblur = close; }
addEventListener('keydown', e => { if (e.key === '/' && !/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); $('#q').focus(); } });

/* phone: drag the sheet up and down */
{ const s = $('#sheet'), b = document.createElement('button'); b.id = 'grip'; b.setAttribute('aria-label', 'Resize the panel'); s.prepend(b); const set = h => { s.style.setProperty('--sheet', `${clamp(h, 90, $('#app').clientHeight - 90)}px`); if (geo) { pads(); map.draw(); geo.draw(); if ($('#stage').dataset.as === 'mine') mine.paint?.(); } }; let y = null, h0 = 0, m = 0;
  b.onpointerdown = e => { b.setPointerCapture(e.pointerId); y = e.clientY; h0 = s.offsetHeight; m = 0; }; b.onpointermove = e => { if (y == null) return; m = Math.max(m, Math.abs(e.clientY - y)); set(h0 + y - e.clientY); }; b.onpointerup = () => { y = null; }; b.onclick = () => { if (m < 5) set(s.offsetHeight > $('#app').clientHeight * 0.6 ? $('#app').clientHeight * 0.5 : $('#app').clientHeight * 0.85); m = 0; }; }
