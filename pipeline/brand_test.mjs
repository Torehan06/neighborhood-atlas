#!/usr/bin/env node
/* Unit tests for the shared product strip and city picker (site/shared/brand/v1/brand.js), the pure parts.
     node pipeline/brand_test.mjs [--dist dist]
   The browser behaviour (strip, switcher links, picker keyboard and search) is tested by pipeline/visual/brand.mjs. */
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const B = require('../site/shared/brand/v1/brand.js');
let n = 0;
const t = (name, f) => { f(); n++; console.log('ok  ' + name); };

t('fold ignores case, accents and Turkish dotless i', () => {
  assert.equal(B.fold('İzmir'), 'izmir'); assert.equal(B.fold('ISPARTA'), 'isparta'); assert.equal(B.fold('São Paulo'), 'sao paulo'); assert.equal(B.fold('Ürümqi'), 'urumqi');
});
t('continent rule: Istanbul in Europe, the rest of Türkiye in Asia, unknown countries fall back to the region', () => {
  assert.equal(B.continentOf({ id: 'istanbul', country: 'Türkiye' }), 'Europe');
  assert.equal(B.continentOf({ id: 'ankara', country: 'Türkiye' }), 'Asia');
  assert.equal(B.continentOf({ id: 'x', country: 'Nowhere', region: 'Oceania' }), 'Oceania');
});
t('group: continents in a fixed order, country then city inside, query filters on label, country and keys', () => {
  const items = [
    { id: 'a', label: 'Zagreb', sub: 'Croatia', group: 'Europe' }, { id: 'b', label: 'Sydney', sub: 'Australia', group: 'Oceania' },
    { id: 'c', label: 'Berlin', sub: 'Germany', group: 'Europe' }, { id: 'd', label: 'Hamburg', sub: 'Germany', group: 'Europe' },
    { id: 'e', label: 'Lima', sub: 'Peru', group: 'South America', keys: ['Ciudad de los Reyes'] },
  ];
  const g = B.group(items, '');
  assert.deepEqual(g.map(x => x[0]), ['Europe', 'South America', 'Oceania']);
  assert.deepEqual(g[0][1].map(i => i.label), ['Zagreb', 'Berlin', 'Hamburg']);          // Croatia, then Germany
  assert.deepEqual(B.group(items, 'germany').flatMap(x => x[1].map(i => i.id)), ['c', 'd']);
  assert.deepEqual(B.group(items, 'reyes').flatMap(x => x[1].map(i => i.id)), ['e']);
  assert.deepEqual(B.group(items, 'zzz'), []);
});
t('group names follow the page language where Intl knows the continent', () => {
  assert.equal(B.groupName('Europe', 'en'), 'Europe');
  assert.notEqual(B.groupName('Europe', 'de'), '');
  assert.equal(B.groupName('Atlantis', 'en'), 'Atlantis');
});
const di = process.argv.indexOf('--dist');
if (di > 0) {
  const dist = path.resolve(process.argv[di + 1]);
  const cities = JSON.parse(fs.readFileSync(path.join(dist, 'cities.json'), 'utf8')).cities;
  t('every Atlas city lands in a known continent group', () => {
    for (const c of cities) assert.ok(['Europe', 'Asia', 'Africa', 'North America', 'South America', 'Oceania'].includes(B.continentOf({ id: c.slug, country: c.country })), c.slug + ' ' + c.country);
  });
  t('the module is published with the site at the versioned path', () => {
    for (const f of ['brand.js', 'brand.css']) assert.equal(fs.readFileSync(path.join(dist, 'shared', 'brand', 'v1', f), 'utf8'), fs.readFileSync(path.join(import.meta.dirname, '..', 'site', 'shared', 'brand', 'v1', f), 'utf8'));
  });
}
console.log(`${n} checks passed`);
