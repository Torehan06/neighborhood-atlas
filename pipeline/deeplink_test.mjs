#!/usr/bin/env node
/* Tests for the Atlas <-> Transit Reach deep links (site/ui/deeplink.js) and the shared city table (data/reach-cities.json).
     node pipeline/deeplink_test.mjs [--dist dist]
   With --dist (the built site), also checks every Atlas city against the shared reach dataset: the table, the dataset index and the
   share shown in the profile (read from each city's manifest) agree. */
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const DL = require('../site/ui/deeplink.js');
const here = import.meta.dirname;
const table = JSON.parse(fs.readFileSync(path.join(here, '..', 'data', 'reach-cities.json'), 'utf8'));
let n = 0;
const t = (name, f) => { f(); n++; console.log('ok  ' + name); };

t('table is well formed', () => {
  assert.deepEqual(table.atlas, [...table.atlas].sort());
  assert.equal(new Set(table.atlas).size, table.atlas.length);
  for (const [k, v] of Object.entries(table.map)) { assert.ok(table.atlas.includes(k), k); assert.notEqual(k, v); }
  assert.equal(new Set(Object.values(table.map)).size, Object.keys(table.map).length);
});
t('city ids map both ways', () => {
  assert.equal(DL.reachId('newyork', table.map), 'new-york');
  assert.equal(DL.reachId('london', table.map), 'london');
  assert.equal(DL.atlasSlug('new-york', table.map, table.atlas), 'newyork');
  assert.equal(DL.atlasSlug('london', table.map, table.atlas), 'london');
  assert.equal(DL.atlasSlug('lagos', table.map, table.atlas), null);        // a Transit Reach city the Atlas lacks: no link
  for (const s of table.atlas) assert.equal(DL.atlasSlug(DL.reachId(s, table.map), table.map, table.atlas), s);
});
t('Atlas -> Transit Reach keeps city, place, language and mode', () => {
  const u = new URL(DL.trUrl({ reachId: 'new-york', lon: -73.98765432, lat: 40.7, bbox: [-74, 40.6, -73.9, 40.8], name: 'Astoria', unitId: 'u12', lang: 'tr', mode: 'advanced' }));
  assert.equal(u.origin + u.pathname, 'https://torehan06.github.io/transit-reach/');
  const p = new URLSearchParams(u.hash.slice(1));
  assert.equal(p.get('city'), 'new-york'); assert.equal(p.get('at'), '-73.98765,40.7');
  assert.equal(p.get('bb'), '-74,40.6,-73.9,40.8'); assert.equal(p.get('nm'), 'Astoria'); assert.equal(p.get('nb'), 'u12');
  assert.equal(p.get('lang'), 'tr'); assert.equal(p.get('mode'), 'advanced'); assert.equal(p.get('from'), 'atlas');
});
t('a name with separators survives', () => {
  const p = new URLSearchParams(new URL(DL.trUrl({ reachId: 'x', lon: 1, lat: 2, name: 'A&B=C #1, ü' })).hash.slice(1));
  assert.equal(p.get('nm'), 'A&B=C #1, ü');
});
t('city-only link (the product switcher): language and mode, no point', () => {
  const p = new URLSearchParams(new URL(DL.trCityUrl({ reachId: 'amsterdam', lang: 'nl', mode: 'discover' })).hash.slice(1));
  assert.equal(p.get('city'), 'amsterdam'); assert.equal(p.get('lang'), 'nl'); assert.equal(p.get('mode'), 'discover'); assert.equal(p.has('at'), false);
  assert.equal(new URLSearchParams(new URL(DL.trCityUrl({ lang: 'fr' })).hash.slice(1)).has('city'), false);
});
t('bad input gives no link', () => {
  assert.equal(DL.trUrl({ reachId: '', lon: 1, lat: 2 }), null);
  assert.equal(DL.trUrl({ reachId: 'x', lon: NaN, lat: 2 }), null);
  assert.equal(DL.trUrl({ reachId: 'x', lon: 1, lat: 99 }), null);
  assert.equal(DL.atlasUrl({ slug: '../x', lon: 1, lat: 2 }), null);
});
t('Transit Reach -> Atlas link and the point round trip', () => {
  const u = new URL(DL.atlasUrl({ slug: 'newyork', lon: -73.9, lat: 40.75, lang: 'fr', mode: 'discover' }));
  assert.equal(u.pathname, '/neighborhood-atlas/newyork/');
  assert.equal(u.searchParams.get('lang'), 'fr'); assert.equal(u.searchParams.get('mode'), 'discover');
  assert.deepEqual(DL.parsePoint(u.searchParams.get('at')), [-73.9, 40.75]);
  assert.equal(DL.parsePoint('x,1'), null); assert.equal(DL.parsePoint('1,2,3'), null); assert.equal(DL.parsePoint(null), null);
});
t('unitAt: polygon, hole, multipolygon, outside', () => {
  const sq = (x, y, s) => [[x, y], [x + s, y], [x + s, y + s], [x, y + s], [x, y]];
  const fs_ = [
    { properties: { id: 'a' }, geometry: { type: 'Polygon', coordinates: [sq(0, 0, 10), sq(4, 4, 2)] } },
    { properties: { id: 'b' }, geometry: { type: 'MultiPolygon', coordinates: [[sq(20, 0, 5)], [sq(30, 0, 5)]] } },
  ];
  assert.equal(DL.unitAt(fs_, 1, 1), 'a'); assert.equal(DL.unitAt(fs_, 5, 5), null); assert.equal(DL.unitAt(fs_, 32, 2), 'b'); assert.equal(DL.unitAt(fs_, 50, 50), null);
});
t('checkShare takes the share of the widest set of modes at 800 m', () => {
  const m = { check: { distancesM: [400, 800], totalPopulation: 1000, byModes: { m: { population: [100, 300] }, mt: { population: [200, 650] } } } };
  assert.equal(DL.checkShare(m, 800), 0.65); assert.equal(DL.checkShare(m, 1200), null); assert.equal(DL.checkShare({}, 800), null);
});

const di = process.argv.indexOf('--dist');
if (di > 0) {
  const dist = path.resolve(process.argv[di + 1]);
  const cities = JSON.parse(fs.readFileSync(path.join(dist, 'cities.json'), 'utf8')).cities.map(c => c.slug).sort();
  t('the table lists exactly the cities the site has', () => assert.deepEqual(cities, table.atlas));
  const idx = JSON.parse(fs.readFileSync(path.join(dist, 'reach', 'v1', 'index.json'), 'utf8')).cities.map(c => c.id);
  t('every Atlas city has the id the shared dataset uses', () => { for (const s of table.atlas) assert.ok(idx.includes(DL.reachId(s, table.map)), s); });
  t('the profile number for every city comes from the dataset and is a share', () => {
    for (const s of table.atlas) {
      const id = DL.reachId(s, table.map);
      const mf = JSON.parse(fs.readFileSync(path.join(dist, 'reach', 'v1', id, 'manifest.json'), 'utf8'));
      const v = DL.checkShare(mf, 800);
      assert.ok(v > 0 && v <= 1, `${s}: ${v}`);
      const ft = JSON.parse(fs.readFileSync(path.join(dist, s, 'manifest.json'), 'utf8')).features;
      assert.equal(ft.transit_reach_link?.available, true, s + ' manifest');
      assert.equal(ft.reach.id, id, s + ' reach id');
    }
  });
}
console.log(`${n} checks passed`);
