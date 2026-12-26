/* The list of live checks. Add one object to CHECKS to extend the smoke test; run.mjs does the rest.
     { id, title, run: async (t) => { ... } }
   `t` gives: page, mobile, A (Atlas base, no trailing slash), T (Transit Reach base), goto(url), atlasReady(), selectUnit(),
   visible(selector, label), assert(cond, message), note(text). A check fails by throwing (assert does); uncaught page errors
   and failed same-origin requests are added by the runner. Selectors come from the code: site/ui/city-core.js and the mod-*.js
   modules (Atlas), src/main.ts and index.html in transit-reach. */

/* ---- helpers shared by the checks ---- */
const num = /\d/;

export const helpers = {
  /* the Atlas city page has loaded its data and drawn the map */
  async atlasReady(t, { sel = true } = {}) {
    await t.page.waitForFunction(({ sel }) => {
      try { const c = window.AtlasCore?.ctx; return !!(c && c.F && c.F.length > 0 && c.map && (!sel || c.sel)); } catch { return false; }
    }, { sel }, { timeout: 45000 });
    // .leaflet-map-pane (the first .leaflet-pane) has a 0x0 box; check the container and that something is drawn instead
    await t.visible('#map.leaflet-container', 'map');
    await t.page.waitForFunction(() => !!document.querySelector('#map .leaflet-overlay-pane path, #map .leaflet-overlay-pane canvas'), null, { timeout: 30000 })
      .catch(() => { throw new Error('map has no drawn neighbourhoods (empty overlay pane)'); });
  },
  /* select a mid-sized residential neighbourhood the way a click does; returns its id */
  async selectUnit(t) {
    const id = await t.page.evaluate(() => {
      const c = window.AtlasCore.ctx, ok = c.F.filter(f => f.p.res && f.p.pop >= 3000);
      const f = ok[Math.floor(ok.length / 3)] || c.F[0]; c.select(f.p.id, false); return f.p.id;
    });
    await t.page.waitForFunction(id => window.AtlasCore.ctx.sel === id, id, { timeout: 10000 });
    await t.visible('#profile .kpis', 'profile figures');
    return id;
  },
  async layerIs(t, id) {
    await t.page.waitForFunction(id => { try { return window.AtlasCore.ctx.cur?.id === id; } catch { return false; } }, id, { timeout: 20000 });
    await t.visible('#legend', 'legend');
    const txt = (await t.page.locator('#legend').innerText()).trim();
    t.assert(txt.length > 2, `legend is empty for layer ${id}`);
  },
  async tabVisible(t, tab) { await t.visible(`.tabs button[data-tab="${tab}"]`, `tab ${tab}`); },
  async brand(t) {
    await t.visible('.brand-strip .brand-pick > button', 'product strip and city picker');
    const fam = (await t.page.locator('.brand-strip .brand-mark b').first().textContent() || '').trim();
    t.assert(fam === 'Mahalle', `brand name is "${fam}", expected "Mahalle"`);
  },
  async picker(t, min = 10) {
    await t.page.click('.brand-pick > button');
    await t.page.waitForSelector('.brand-pop li.o', { timeout: 10000 });
    const n = await t.page.locator('.brand-pop li.o').count();
    t.assert(n >= min, `city picker lists ${n} cities, expected at least ${min}`);
    t.note(`picker lists ${n} cities`);
  },
  /* Transit Reach: the city is drawn and its figures are filled in */
  async trReady(t) {
    await t.page.waitForFunction(() => /\d/.test(document.getElementById('kpi-pop-pct')?.textContent || ''), null, { timeout: 60000 });
    await t.visible('#map canvas', 'map canvas');
  },
};

export const CHECKS = [
  /* 1. Ankara */
  ...[['1a', '/ankara/', false], ['1b', '/ankara/?mode=advanced', true]].map(([id, path, adv]) => ({
    id, title: `Ankara ${path}: map, Match me and Archetypes tabs`,
    async run(t) {
      await t.goto(t.A + path);
      await helpers.atlasReady(t);
      await helpers.brand(t);
      for (const tab of ['match', 'arch']) t.assert(await t.page.locator(`.tabs button[data-tab="${tab}"]`).count() === 1, `tab ${tab} missing`);
      if (adv) { await helpers.tabVisible(t, 'match'); await helpers.tabVisible(t, 'arch'); await t.visible('#profile .kpis', 'profile'); }
      const txt = await t.page.locator('.tabs button[data-tab="match"]').innerText();
      t.assert(/match/i.test(txt), `Match me tab text is "${txt}"`);
    },
  })),
  { id: '1c', title: 'Ankara manifest.json loads',
    async run(t) {
      const r = await t.page.request.get(t.A + '/ankara/manifest.json');
      t.assert(r.status() === 200, `manifest.json status ${r.status()}`);
      const m = await r.json();
      t.assert(m.features && Object.keys(m.features).length > 20, 'manifest has no features');
      t.note(`${Object.values(m.features).filter(f => f.available).length} features available`);
    } },

  /* 2. other cities: loads, profile panel */
  ...['london', 'tokyo', 'newyork'].map((slug, i) => ({
    id: '2' + 'abc'[i], title: `${slug}: loads, profile panel`,
    async run(t) {
      await t.goto(`${t.A}/${slug}/`);
      await helpers.atlasReady(t);
      await t.goto(`${t.A}/${slug}/?mode=advanced`);
      await helpers.atlasReady(t);
      await t.visible('#profile .kpis', 'profile figures');
      const h = (await t.page.locator('#profile h2').first().innerText()).trim();
      t.assert(h.length > 0, 'profile has no heading');
      t.note(`profile: ${h}`);
    },
  })),

  /* 3. twins, skyline legend */
  { id: '3a', title: 'Ankara profile: twins elsewhere',
    async run(t) {
      await t.goto(`${t.A}/ankara/?mode=advanced`);
      await helpers.atlasReady(t);
      await helpers.selectUnit(t);
      await t.visible('#twins-det[data-feature~="twins"]', 'twins block');
      await t.page.click('#twins-det > summary');
      await t.page.waitForSelector('#twins .twin', { timeout: 30000 });
      const n = await t.page.locator('#twins .twin').count();
      t.assert(n > 0, 'no twin cities listed');
      t.note(`twins in ${n} cities`);
    } },
  { id: '3b', title: 'Ankara layer=height: legend',
    async run(t) {
      await t.goto(`${t.A}/ankara/?mode=advanced&layer=height`);
      await helpers.atlasReady(t);
      await helpers.layerIs(t, 'height');
    } },

  /* 4. reach */
  { id: '3c', title: 'Street intersections and places within a 10-minute walk: values, layers, Lab note',
    async run(t) {
      const n = await t.page.evaluate(async A => {
        const out = {};
        for (const c of await (await fetch(A + '/cities.json')).json().then(r => (r.cities || r).map(x => x.slug))) {
          const m = Object.values(await (await fetch(`${A}/${c}/metrics.json`)).json());
          out[c] = [m.filter(u => u.m?.junc_km2 != null).length / m.length, m.filter(u => u.m?.reach).length / m.length];
        }
        return out;
      }, (await t.goto(`${t.A}/istanbul/?mode=advanced&layer=reach_food`), t.A));
      for (const [c, [j, r]] of Object.entries(n)) t.assert(j > .5 && r > .3, `${c}: intersections for ${Math.round(100 * j)}%, reach for ${Math.round(100 * r)}% of units`);
      t.note(`${Object.keys(n).length} cities have both`);
      await helpers.atlasReady(t);
      await helpers.layerIs(t, 'reach_food');
      await t.goto(`${t.A}/ui/lab.html?city=istanbul`);
      await t.page.waitForSelector('#about', { state: 'attached', timeout: 60000 });
      t.assert(/mapped more completely in some cities/.test(await t.page.locator('#about').textContent()), 'the Lab does not say that place data differs between cities');
    } },

  { id: '4a', title: 'Amsterdam reach: 15/30/45 rows with numbers',
    async run(t) {
      await t.goto(`${t.A}/amsterdam/?mode=advanced&reach=4.90,52.37`);
      await helpers.atlasReady(t, { sel: false });
      await t.page.waitForSelector('#rc-out table.cmp', { timeout: 90000 });
      const heads = await t.page.locator('#rc-out table.cmp th').allInnerTexts();
      for (const m of [15, 30, 45]) t.assert(heads.some(h => h.includes(String(m))), `no ${m} min column (${heads.join('|')})`);
      const rows = await t.page.locator('#rc-out table.cmp tr:not(:first-child)').evaluateAll(trs => trs.map(tr => [...tr.cells].map(c => c.textContent.trim())));
      t.assert(rows.length >= 3, `only ${rows.length} data rows`);
      for (const r of rows) t.assert(r.slice(1).every(c => num.test(c)), `row without numbers: ${r.join('|')}`);
      t.note(`${rows.length} rows; ${rows[0].join(' / ')}`);
      await t.visible('#reach, #rc-out', 'reach panel');
    } },
  { id: '4b', title: 'Ankara reach: food and park rows',
    async run(t) {
      await t.goto(`${t.A}/ankara/?mode=advanced&reach=32.854,39.92`);
      await helpers.atlasReady(t, { sel: false });
      await t.page.waitForSelector('#rc-out table.cmp', { timeout: 90000 });
      const labels = await t.page.locator('#rc-out table.cmp tr td:first-child').allInnerTexts();
      t.assert(labels.some(l => /food|grocer/i.test(l)), `no food row (${labels.join('|')})`);
      t.assert(labels.some(l => /park/i.test(l)), `no park row (${labels.join('|')})`);
      const cells = await t.page.locator('#rc-out table.cmp tr:has(td:text-matches("food|park","i")) td:not(:first-child)').allInnerTexts();
      t.assert(cells.length >= 6 && cells.every(c => num.test(c)), `poi cells without numbers: ${cells.join('|')}`);
    } },

  { id: '4c', title: 'World cities reach: food and park rows (Amsterdam, Tokyo)',
    async run(t) {
      for (const [slug, at] of [['amsterdam', '4.90,52.37'], ['tokyo', '139.7671,35.6812']]) {
        await t.goto(`${t.A}/${slug}/?mode=advanced&reach=${at}`);
        await helpers.atlasReady(t, { sel: false });
        await t.page.waitForSelector('#rc-out table.cmp', { timeout: 90000 });
        const labels = await t.page.locator('#rc-out table.cmp tr td:first-child').allInnerTexts();
        t.assert(labels.some(l => /food|grocer/i.test(l)), `${slug}: no food row (${labels.join('|')})`);
        t.assert(labels.some(l => /park/i.test(l)), `${slug}: no park row (${labels.join('|')})`);
        const cells = await t.page.locator('#rc-out table.cmp tr:has(td:text-matches("food|grocer|park","i")) td:not(:first-child)').allInnerTexts();
        t.assert(cells.length >= 6 && cells.every(c => num.test(c)), `${slug}: poi cells without numbers: ${cells.join('|')}`);
      }
    } },
  { id: '4d', title: 'Rent and building-age layers exist where a source was found',
    async run(t) {
      for (const [slug, layers] of [['newyork', ['l_rent', 'l_built_pre1950']], ['toronto', ['l_rent', 'l_built_pre1961']], ['london', ['l_built_pre1940']], ['paris', ['l_built_pre1945']], ['amsterdam', ['l_built_pre1945']]]) {
        await t.goto(`${t.A}/${slug}/?mode=advanced`);
        await helpers.atlasReady(t, { sel: false });
        for (const l of layers) t.assert(await t.page.locator(`#layer option[value="${l}"]`).count() === 1, `${slug}: layer ${l} missing`);
      }
    } },

  /* 5. travel time */
  { id: '5', title: 'London layer=tt_centre: legend',
    async run(t) {
      await t.goto(`${t.A}/london/?mode=advanced&layer=tt_centre`);
      await helpers.atlasReady(t);
      await helpers.layerIs(t, 'tt_centre');
    } },

  /* 6. where to live */
  { id: '6', title: 'Amsterdam where-to-live: ranked list',
    async run(t) {
      await t.goto(`${t.A}/amsterdam/?mode=advanced&where=4.9,52.37&max=35&w=green:3,walk:2`);
      await helpers.atlasReady(t, { sel: false });
      await t.visible('.tabs button[data-tab="where"]', 'where tab');
      await t.page.waitForSelector('#wh-out ol.lst li', { timeout: 90000 });
      const n = await t.page.locator('#wh-out ol.lst li').count();
      t.assert(n > 0, 'ranked list is empty');
      t.note(`${n} ranked neighbourhoods`);
    } },

  /* 7. archetypes v2 */
  { id: '7a', title: 'London: measured archetypes tab',
    async run(t) {
      await t.goto(`${t.A}/london/?mode=advanced`);
      await helpers.atlasReady(t);
      await helpers.tabVisible(t, 'arch2');
      await t.page.click('.tabs button[data-tab="arch2"]');
      await t.visible('#arch2 h3', 'archetype list');
      t.assert(await t.page.locator('#arch2 h3').count() >= 3, 'fewer than 3 archetypes');
    } },
  { id: '7b', title: 'Ankara layer=arch2: legend',
    async run(t) {
      await t.goto(`${t.A}/ankara/?mode=advanced&layer=arch2`);
      await helpers.atlasReady(t);
      await helpers.layerIs(t, 'arch2');
    } },

  /* 8. change view */
  ...[['8a', 'london', 'chg=flip&cs=mayor&cy=2016', 'flip'], ['8b', 'ankara', 'chg=grew&cy=2020', 'grew'], ['8c', 'tokyo', 'chg=dens', 'dens']].map(([id, slug, q, mode]) => ({
    id, title: `${slug} change view (${q})`,
    async run(t) {
      await t.goto(`${t.A}/${slug}/?mode=advanced&${q}`);
      await helpers.atlasReady(t, { sel: false });
      await helpers.tabVisible(t, 'change');
      await t.visible('#change #chg-sl', 'year slider');
      t.assert(await t.page.locator(`#chg-modes button[data-m="${mode}"][aria-pressed="true"]`).count() === 1, `mode ${mode} is not the pressed mode`);
      const want = /cy=(\d+)/.exec(q)?.[1];
      if (want) t.assert((await t.page.locator('#chg-yr').innerText()).includes(want), `year is not ${want}`);
      await t.visible('#legend', 'legend');
      t.assert((await t.page.locator('#chg-sum').innerText()).trim().length > 0, 'change summary is empty');
    },
  })),

  /* 9. reach data served */
  { id: '9', title: 'Shared reach data and engine are served',
    async run(t) {
      const r = await t.page.request.get(t.A + '/reach/v1/index.json');
      t.assert(r.status() === 200, `reach/v1/index.json status ${r.status()}`);
      const idx = await r.json();
      t.assert(JSON.stringify(idx).length > 100, 'index.json is nearly empty');
      const e = await t.page.request.get(t.A + '/ui/reach-engine.js');
      t.assert(e.status() === 200, `reach-engine.js status ${e.status()}`);
      t.assert((await e.text()).length > 1000, 'reach-engine.js is nearly empty');
    } },

  /* 10. deep links */
  { id: '10a', title: 'Atlas (nl) to Transit Reach: link keeps lang, pill shows, way back works',
    async run(t) {
      await t.goto(`${t.A}/amsterdam/?lang=nl&mode=advanced`);
      await helpers.atlasReady(t);
      await helpers.selectUnit(t);
      await t.visible('#profile .tr-link a', 'Transit Reach link');
      const href = await t.page.getAttribute('#profile .tr-link a', 'href');
      const u = new URL(href), p = new URLSearchParams(u.hash.slice(1));
      t.assert(u.pathname.startsWith('/transit-reach/'), `link goes to ${u.pathname}`);
      t.assert(p.get('lang') === 'nl', `lang is ${p.get('lang')}`);
      t.assert(p.get('city') === 'amsterdam' && p.get('at') && p.get('nb'), `link lacks city/at/nb: ${u.hash}`);
      await t.goto(href);
      await t.page.waitForSelector('#deeplink-pill:not(.hidden)', { timeout: 60000 });
      const back = (await t.page.locator('#deeplink-back').innerText()).trim();
      t.assert(/back to the atlas/i.test(back), `back link says "${back}"`);
      await helpers.trReady(t);
      const bh = await t.page.getAttribute('#deeplink-back', 'href');
      t.assert(bh && bh.includes('/neighborhood-atlas/amsterdam/') && /lang=nl/.test(bh), `back link is ${bh}`);
      await t.goto(bh);
      await helpers.atlasReady(t);
      t.assert(await t.page.evaluate(() => document.documentElement.lang) === 'nl', 'language is not nl after the round trip');
    } },
  { id: '10b', title: 'Transit Reach station to Atlas: link and neighbourhood selected',
    async run(t) {
      await t.goto(`${t.T}/#city=amsterdam&lang=nl`);
      await helpers.trReady(t);
      const box = await t.page.locator('#map canvas').first().boundingBox();
      // Street and dot tiles load after the figures; a click before they are drawn hits nothing. Give them time,
      // then try a denser grid over the visible map (on phones the bottom sheet covers the lower half).
      await t.page.waitForTimeout(3000);
      const xs = t.mobile ? [.5, .4, .6, .3, .7, .45, .55, .35, .65] : [.65, .55, .75, .5, .8, .6, .7, .45, .85];
      const ys = t.mobile ? [.25, .3, .2, .35, .15, .4, .1] : [.45, .5, .4, .55, .6, .35, .3];
      let found = false;
      for (const fy of ys) { for (const fx of xs) {
        await t.page.mouse.click(box.x + box.width * fx, box.y + box.height * fy);
        await t.page.waitForTimeout(700);
        if (await t.page.locator('#inspect-card:not(.hidden) .inspect-atlas').count()) { found = true; break; }
      } if (found) break; }
      t.assert(found, 'clicking the map never opened an inspect card with an Atlas link');
      const href = await t.page.getAttribute('.inspect-atlas', 'href');
      const u = new URL(href);
      t.assert(u.pathname.includes('/neighborhood-atlas/amsterdam/') && u.searchParams.get('at'), `atlas link is ${href}`);
      t.assert(u.searchParams.get('lang') === 'nl', `lang is ${u.searchParams.get('lang')}`);
      await t.goto(href);
      await helpers.atlasReady(t);
      const [lon, lat] = u.searchParams.get('at').split(',').map(Number);
      const r = await t.page.evaluate(([lon, lat]) => {
        const c = window.AtlasCore.ctx; return { sel: c.sel, want: window.AtlasDeepLink.unitAt(c.D.units.features, lon, lat) };
      }, [lon, lat]);
      if (r.want) t.assert(r.sel === r.want, `selected ${r.sel}, the point is in ${r.want}`);
      else t.note('the clicked point is outside every neighbourhood; default view loaded');
      t.assert(!!r.sel, 'no neighbourhood selected');
    } },

  /* 11. brand strip, picker, RTL */
  { id: '11a', title: 'Amsterdam: strip, switcher keeps city and lang, picker opens',
    async run(t) {
      await t.goto(`${t.A}/amsterdam/?lang=de&mode=advanced`);
      await helpers.atlasReady(t);
      await helpers.brand(t);
      await t.page.waitForSelector('.brand-sw a[data-p=transit]', { timeout: 15000 });
      const href = await t.page.getAttribute('.brand-sw a[data-p=transit]', 'href');
      const p = new URLSearchParams(new URL(href).hash.slice(1));
      t.assert(href.includes('/transit-reach/') && p.get('city') === 'amsterdam' && p.get('lang') === 'de', `switcher link is ${href}`);
      await helpers.picker(t);
    } },
  { id: '11b', title: 'Atlas home: strip and picker',
    async run(t) {
      await t.goto(`${t.A}/?lang=fr`);
      await helpers.brand(t);
      await t.page.waitForSelector('.brand-sw a[data-p=transit]', { timeout: 15000 });
      const href = await t.page.getAttribute('.brand-sw a[data-p=transit]', 'href');
      t.assert(href.includes('/transit-reach/') && /lang=fr/.test(href), `switcher link is ${href}`);
      await helpers.picker(t);
    } },
  { id: '11c', title: 'Atlas places: strip and picker',
    async run(t) {
      await t.goto(`${t.A}/places/`);
      await helpers.brand(t);
      await helpers.picker(t);
    } },
  { id: '11f', title: 'Elsewhere (experimental tab): notice, landscape, one place',
    async run(t) {
      await t.goto(`${t.A}/elsewhere/#london`);
      await helpers.brand(t);
      await t.visible('#trial strong', 'experimental notice');
      await t.page.waitForFunction(() => window.elsewhere?.D.n > 10000, null, { timeout: 30000 });
      await t.page.evaluate(() => { const D = window.elsewhere.D; location.hash = D.key(D.city.indexOf(D.cities.findIndex(c => c.slug === 'london'))); });
      await t.visible('#there .post', 'signposts to similar places');
    } },
  { id: '11d', title: 'Transit Reach new-york: strip, switcher to the Atlas, picker',
    async run(t) {
      await t.goto(`${t.T}/#city=new-york`);
      await helpers.trReady(t);
      await helpers.brand(t);
      await t.page.waitForSelector('.brand-sw a[data-p=atlas]', { timeout: 15000 });
      const href = await t.page.getAttribute('.brand-sw a[data-p=atlas]', 'href');
      t.assert(href.includes('/neighborhood-atlas/') && href.includes('newyork'), `switcher link is ${href}`);
      await helpers.picker(t);
    } },
  { id: '11e', title: 'Istanbul lang=ar: right to left',
    async run(t) {
      await t.goto(`${t.A}/istanbul/?lang=ar`);
      await helpers.atlasReady(t);
      const d = await t.page.evaluate(() => ({ dir: document.documentElement.dir, lang: document.documentElement.lang }));
      t.assert(d.dir === 'rtl' && d.lang === 'ar', `dir=${d.dir} lang=${d.lang}`);
      await helpers.brand(t);
    } },

  /* 12. Transit Reach what-if editor and data warnings */
  { id: '12a', title: 'Transit Reach amsterdam: what-if editor opens',
    async run(t) {
      await t.goto(`${t.T}/#city=amsterdam`);
      await helpers.trReady(t);
      await t.page.waitForSelector('#scenario-btn:not(.hidden)', { timeout: 30000 });
      await t.page.click('#scenario-btn');
      await t.page.waitForSelector('#scenario-card:not(.hidden)', { timeout: 10000 });
      t.assert(await t.page.locator('#scenario-card .seg-btn[data-tool]').count() >= 2, 'editor has no tools');
    } },
  { id: '12b', title: 'Transit Reach delft sk= link opens the older sketch card',
    async run(t) {
      await t.goto(`${t.T}/#city=delft&sk=800_xn4.b58g.b4.5k`);
      await helpers.trReady(t);
      await t.page.waitForSelector('#sketch-card:not(.hidden)', { timeout: 30000 });
      await t.page.waitForSelector('#sketch-share:not(.hidden)', { timeout: 30000 });
      t.assert(/older estimate/i.test(await t.page.locator('#sketch-card .scenario-title').innerText()), 'card is not labelled as the older estimate');
      // the figures are computed on a short timer after the card opens
      const filled = await t.page.waitForFunction(() => (document.getElementById('sketch-body')?.textContent || '').trim().length > 0, null, { timeout: 20000 }).then(() => true, () => false);
      t.assert(filled, 'sketch body is empty');
    } },
  { id: '12c', title: 'Transit Reach kirklareli: data warning',
    async run(t) {
      await t.goto(`${t.T}/#city=kirklareli`);
      await helpers.trReady(t);
      await t.page.waitForSelector('#city-data-warning:not(.hidden)', { timeout: 15000 });
      t.assert((await t.page.locator('#city-data-warning').innerText()).trim().length > 10, 'data warning is empty');
    } },
  { id: '12d', title: 'Transit Reach cape-town loads',
    async run(t) {
      await t.goto(`${t.T}/#city=cape-town`);
      await helpers.trReady(t);
      t.assert((await t.page.inputValue('#city-select')) === 'cape-town', 'city select is not cape-town');
    } },
  { id: '12e', title: 'Transit Reach delft: new-line button is visible (Sketch a line)',
    async run(t) {
      await t.goto(`${t.T}/#city=delft`);
      await helpers.trReady(t);
      await t.visible('#scenario-btn', 'new-line button');
      const label = ((await t.page.locator('#scenario-btn-label').textContent()) || '').trim(); // textContent: the label is hidden on phones
      t.assert(/sketch a line/i.test(label), `button says "${label}"`);
      await t.page.click('#scenario-btn');
      await t.page.waitForSelector('#sketch-card:not(.hidden)', { timeout: 10000 });
    } },

  /* 13. Errands and discovery scores */
  { id: '13a', title: 'Home page ranks every city by errands and discovery type, and sorts',
    async run(t) {
      const want = await (await t.page.request.get(t.A + '/foot.json')).json(), n = want.cities.length;
      await t.goto(t.A + '/#foot');
      await t.visible('#foot-rank tbody tr', 'city ranking');
      const rows = await t.page.locator('#foot-rank tbody tr').count();
      t.assert(rows === n && n >= 29, `ranking has ${rows} rows, foot.json ${n} cities`);
      for (const c of want.cities) {
        const sum = Object.values(c.share).reduce((a, b) => a + Math.round(b * 10), 0);
        t.assert(sum === 1000, `type shares of ${c.slug} add up to ${sum / 10}%`);
      }
      const col = async () => (await t.page.locator('#foot-rank tbody tr').first().innerText()).replace(/\s+/g, ' ');
      const lead = await col();
      t.assert(lead.includes(`${want.cities[0].share.both.toFixed(1)}%`), `first row is "${lead}"`);
      await t.page.click('#foot-rank [data-fk=e]');
      const best = Math.max(...want.cities.map(c => c.errands)).toFixed(1);
      t.assert((await col()).includes(best), `sorted by errands, the first row is "${await col()}", expected ${best}`);
      t.note(`${n} cities, first: ${lead}`);
    } },
  { id: '13b', title: 'Berlin: map by type, type filter and sort by discovery',
    async run(t) {
      await t.goto(t.A + '/berlin/?mode=advanced&layer=foot_type');
      await helpers.atlasReady(t, { sel: false });
      await helpers.layerIs(t, 'foot_type');
      await t.page.click('.tabs button[data-tab="explore"]');
      await t.page.click('[data-xv=foot]');
      await t.visible('.foot-list tbody tr', 'neighbourhood list');
      await t.page.selectOption('#foot-type', 'both');
      await t.page.click('.foot-list [data-fk=discovery]');
      const d = (await t.page.locator('.foot-list tbody tr td:nth-child(3)').allInnerTexts()).map(Number);
      t.assert(d.length > 0 && d.every((v, i) => v >= 50 && (!i || v <= d[i - 1])), `filtered discovery scores: ${d.slice(0, 8)}`);
      t.note(`${d.length} rows, top ${d.slice(0, 3)}`);
    } },
];
