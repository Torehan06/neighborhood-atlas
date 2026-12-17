#!/usr/bin/env node
/* Parity test: for every city and every manifest feature with available=true, the feature must render.
   node parity.mjs --site <dist> [--cities a,b] [--gaps ../parity_known_gaps.json]
   Fails when (a) an available feature has no rendered, non-empty, visible data-feature hook (see site/ui/features.js)
   and is not listed in the ratchet file, or (b) a listed gap now passes (remove it: the file can only shrink). */
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'application/javascript; charset=utf-8', '.mjs': 'application/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.svg': 'image/svg+xml' };
// Features that have no city-level page surface: they appear only inside per-unit sections that exist for some units.
const NO_SURFACE = {
  websites: 'per-neighbourhood links inside the profile, not a city-level element',
  directory: 'per-neighbourhood officials inside the profile, not a city-level element',
  reach_poi: 'food-shop and park rows inside the reach result table, which exists only after a point is picked',
  representatives: 'per-neighbourhood seat holders inside the profile, not a city-level element',
};

// Features whose surface is inside a tab or sub-view that only builds on demand: how to open it first.
const OPEN = {
  station_catchments: async page => { await page.click('.tabs [data-tab=explore]'); await page.click('[data-xv=stations]'); await page.waitForSelector('#stl', { timeout: 15000 }); },
};

const a = process.argv.slice(2);
const arg = (k, d) => { const i = a.indexOf('--' + k); return i >= 0 ? a[i + 1] : d; };
const site = path.resolve(arg('site', 'dist'));
const gapsFile = path.resolve(arg('gaps', path.join(HERE, '..', 'parity_known_gaps.json')));
const gaps = fs.existsSync(gapsFile) ? JSON.parse(fs.readFileSync(gapsFile, 'utf8')).gaps : [];
const gapKey = (c, f) => `${c}/${f}`;
const gapSet = new Map(gaps.map(g => [gapKey(g.city, g.feature), g]));

const srv = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://127.0.0.1');
  let p = path.join(site, decodeURIComponent(u.pathname));
  if (fs.existsSync(p) && fs.statSync(p).isDirectory()) p = path.join(p, 'index.html');
  if (!fs.existsSync(p) || !fs.statSync(p).isFile()) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream' });
  fs.createReadStream(p).pipe(res);
});
await new Promise(r => srv.listen(0, '127.0.0.1', r));
const origin = `http://127.0.0.1:${srv.address().port}`;

const cities = (arg('cities') || JSON.parse(fs.readFileSync(path.join(site, 'cities.json'), 'utf8')).cities.map(c => c.slug).join(',')).split(',').filter(Boolean);
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome', args: ['--no-sandbox', '--disable-gpu'] });
const ctx = await browser.newContext({ viewport: { width: 1366, height: 900 } });
await ctx.route('**/*', route => {
  const url = new URL(route.request().url());
  if (url.hostname === '127.0.0.1') return route.continue();
  if (url.hostname === 'cdnjs.cloudflare.com' && /leaflet\.min\.js$/.test(url.pathname)) return route.fulfill({ path: path.join(HERE, 'node_modules/leaflet/dist/leaflet.js'), contentType: 'application/javascript' });
  if (url.hostname === 'cdnjs.cloudflare.com' && /leaflet\.min\.css$/.test(url.pathname)) return route.fulfill({ path: path.join(HERE, 'node_modules/leaflet/dist/leaflet.css'), contentType: 'text/css' });
  return route.abort();
});

const failures = [], fixed = [], rows = [];
for (const slug of cities) {
  const man = JSON.parse(fs.readFileSync(path.join(site, slug, 'manifest.json'), 'utf8'));
  const avail = Object.entries(man.features).filter(([, v]) => v.available).map(([k]) => k).sort((x, y) => (OPEN[x] ? 1 : 0) - (OPEN[y] ? 1 : 0));
  const page = await ctx.newPage();
  const errs = [];
  page.on('pageerror', e => errs.push(e.message));
  await page.goto(`${origin}/${slug}/?mode=advanced`, { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => { const l = document.querySelector('#load'); return (!l || getComputedStyle(l).display === 'none') && document.querySelector('#layer option') && document.querySelector('#profile .kpis'); }, null, { timeout: 30000 });
  // let the full profile, elections and twins blocks arrive, then stamp the hooks
  await page.waitForLoadState('networkidle').catch(() => {});
  await page.waitForTimeout(600);
  await page.evaluate(() => window.AtlasFeatures.stamp());
  for (const f of avail) {
    if (NO_SURFACE[f]) continue;
    if (OPEN[f]) {
      try { await OPEN[f](page); await page.waitForTimeout(300); await page.evaluate(() => window.AtlasFeatures.stamp()); } catch (e) { /* reported below as missing */ }
    }
    const res = await page.evaluate(f => {
      const el = document.querySelector(`[data-feature~="${f}"]`);
      if (!el) return { ok: false, why: 'no element carries the data-feature hook' };
      const isOpt = el.tagName === 'OPTION';
      const host = isOpt ? el.closest('select') : el;
      const vis = h => { const r = h.getBoundingClientRect(); const cs = getComputedStyle(h); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
      if (!vis(host)) return { ok: false, why: 'hook element is not visible' };
      const empty = isOpt ? !(el.textContent || '').trim() : (el.tagName === 'INPUT' ? false : !(el.textContent || '').trim());
      return empty ? { ok: false, why: 'hook element is empty' } : { ok: true };
    }, f);
    const key = gapKey(slug, f), listed = gapSet.has(key);
    rows.push({ slug, f, ok: res.ok, listed });
    if (!res.ok && !listed) failures.push(`${slug}/${f}: ${res.why}`);
    if (res.ok && listed) fixed.push(`${slug}/${f}`);
  }
  if (errs.length) console.log(`note ${slug}: page errors: ${errs.slice(0, 2).join(' | ')}`);
  await page.close();
}
await browser.close(); srv.close();

const checked = rows.length, passed = rows.filter(r => r.ok).length, known = rows.filter(r => !r.ok && r.listed).length;
console.log(`parity: ${cities.length} cities, ${checked} available features checked, ${passed} render, ${known} known gaps, ${failures.length} new failures`);
// a listed gap for a feature that is no longer available (or city gone) is stale too
const stale = gaps.filter(g => cities.includes(g.city) && !rows.some(r => r.slug === g.city && r.f === g.feature)).map(g => `${g.city}/${g.feature}`);
if (failures.length) console.error('FAIL (available but not rendering, not in parity_known_gaps.json):\n  ' + failures.join('\n  '));
if (fixed.length) console.error('FAIL (listed in parity_known_gaps.json but now renders; delete these entries):\n  ' + fixed.join('\n  '));
if (stale.length) console.error('FAIL (listed gaps whose feature is no longer available; delete these entries):\n  ' + stale.join('\n  '));
process.exit(failures.length || fixed.length || stale.length ? 1 : 0);
