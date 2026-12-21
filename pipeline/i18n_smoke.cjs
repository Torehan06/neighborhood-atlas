// Run with Node and full ICU. Exercise the site's actual runtime against local
// JSON without browser dependencies, external requests or a running server.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '../site');
const failures = [];
const context = vm.createContext({
  console, URL, Intl,
  location: new URL('https://atlas.test/'),
  document: {
    currentScript: { src: 'https://atlas.test/i18n/i18n.js' },
    documentElement: {}, head: { append() {} }, createElement: () => ({}),
    querySelectorAll: () => [], getElementById: () => null,
  },
  window: {}, MutationObserver: class {}, CustomEvent: class {}, dispatchEvent() {},
  async fetch(url) {
    const file = path.join(root, new URL(url).pathname);
    if (!fs.existsSync(file)) failures.push(url);
    const data = JSON.parse(fs.readFileSync(file));
    return { ok: true, json: () => data };
  },
});
for (const file of ['i18n/i18n.js', 'ui/atlas.js']) {
  vm.runInContext(fs.readFileSync(path.join(root, file), 'utf8'), context, { filename: file });
}
const { I18n: I, AtlasApp: A } = context.window;
async function test() {
  assert.equal(I.lang, 'en');
  assert.equal(I.LANGS.length, 26);
  await I.load(['common', 'cities', 'home', 'atlas', 'discover', 'directory', 'ankara', 'controls', 'story', 'terms']);
  const unit = { name: 'İstasyon', area_km2: 1.25, pop: 12345, density: 9876, m: { rail800: 0 } };
  for (const { code } of I.LANGS) {
    await I.setLang(code, { persist: false, url: false });
    assert.equal(I.lang, code);
    assert.equal(context.document.documentElement.dir, ['ar', 'fa'].includes(code) ? 'rtl' : 'ltr');
    const example = A.description({ story: [['people', { pop: 12345, density: 9876 }],
      ['rail', { share: 75, station: 'İstasyon', kind: 'metro' }]] }, { kindOf: k => k });
    for (const part of [I.n(12345), I.perKm2(9876), I.pct(75), 'İstasyon']) assert.ok(example.includes(part), code);
    assert.doesNotMatch(example, /undefined|NaN|story\.|[{}]/);
    const summary = A.description(unit);
    assert.ok(summary.includes(unit.name), code);
    assert.ok(summary.includes(I.n(unit.pop)), code);
    assert.ok(summary.includes(I.pct(0)), code);
    assert.doesNotMatch(A.description({ ...unit, m: {} }), /undefined|NaN|null/);
    assert.ok(!A.description({ ...unit, m: {} }).includes(I.pct(0)), code);
    assert.equal(I.n(12345.5, 1), new Intl.NumberFormat(code, { minimumFractionDigits: 1 }).format(12345.5));
    assert.ok(I.cur(12345, 'TRY').includes(I.n(12345)), code);
    assert.ok(I.date('2026-12-14', { timeZone: 'UTC', dateStyle: 'long' }));
    for (const n of [0, 1, 2, 5, 100]) {
      assert.ok(I.t('atlas.header.sub', { n, pop: 'P', country: 'C' }).includes(I.n(n)), code);
    }
    assert.doesNotMatch(I.t('discover.q.like'), /discover\.|[{}]|undefined/);
    assert.ok(I.t('discover.legend.you_are_here', { v: I.n(42) }).includes(I.n(42)), code);
  }
  assert.deepEqual(failures, []);
  console.log('Verified formatting and profiles in all 26 locales.');
}
test().catch(error => { console.error(error); process.exitCode = 1; });
