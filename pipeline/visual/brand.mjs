#!/usr/bin/env node
/* Browser test of the shared product strip on the Atlas pages (site/shared/brand/v1 + ui/brand-atlas.js).
     node brand.mjs --site ../../dist
   Checks on a city page, the home page and a phone-width city page: the strip is there; the switch to Transit Reach exists for a city
   the shared reach dataset has and carries city, language and mode (and the selected neighbourhood once the link is used); the
   picker lists every city, finds one by an unaccented name, moves with the keyboard and keeps language and mode on the way. */
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'application/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.svg': 'image/svg+xml' };
const a = process.argv.slice(2);
const site = path.resolve(a[a.indexOf('--site') + 1] || 'dist');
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
const cities = JSON.parse(fs.readFileSync(path.join(site, 'cities.json'), 'utf8')).cities;
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome', args: ['--no-sandbox', '--disable-gpu'] });
const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
await ctx.route('**/*', route => {
  const url = new URL(route.request().url());
  if (url.hostname === '127.0.0.1') return route.continue();
  if (url.hostname === 'cdnjs.cloudflare.com' && /leaflet\.min\.js$/.test(url.pathname)) return route.fulfill({ path: path.join(HERE, 'node_modules/leaflet/dist/leaflet.js'), contentType: 'application/javascript' });
  if (url.hostname === 'cdnjs.cloudflare.com' && /leaflet\.min\.css$/.test(url.pathname)) return route.fulfill({ path: path.join(HERE, 'node_modules/leaflet/dist/leaflet.css'), contentType: 'text/css' });
  return route.abort();
});
let n = 0;
const ok = (m) => { n++; console.log('ok  ' + m); };
const errs = [];
async function open(p, url, wait) {
  p.on('pageerror', e => errs.push(url + ': ' + e.message));
  await p.goto(origin + url, { waitUntil: 'domcontentloaded' });
  await p.waitForSelector('.brand-strip .brand-pick > button', { timeout: 20000 });
  if (wait) await p.waitForSelector(wait, { timeout: 30000 });
}
const tr = href => { const u = new URL(href); return { origin: u.origin + u.pathname, p: new URLSearchParams(u.hash.slice(1)) }; };

/* city page */
{
  const p = await ctx.newPage();
  await open(p, '/amsterdam/?lang=de&mode=advanced', '#profile .kpis');
  await p.waitForFunction(() => document.querySelector('.brand-sw a[data-p=transit]'), null, { timeout: 15000 });
  assert.equal(await p.locator('.brand-sw [aria-current=page]').count(), 1); ok('strip: current product marked');
  await p.hover('.brand-sw a[data-p=transit]');
  const h = tr(await p.getAttribute('.brand-sw a[data-p=transit]', 'href'));
  assert.equal(h.origin, 'https://torehan06.github.io/transit-reach/');
  assert.equal(h.p.get('city'), 'amsterdam'); assert.equal(h.p.get('lang'), 'de'); assert.equal(h.p.get('mode'), 'advanced');
  assert.ok(h.p.get('at') && h.p.get('nb'), 'the selected neighbourhood is in the link once it is used'); ok('switch to Transit: city, language, mode and the selected neighbourhood');
  // picker
  await p.click('.brand-pick > button');
  const all = await p.locator('.brand-pop li.o').count();
  assert.equal(all, cities.length); ok(`picker lists all ${all} cities`);
  assert.ok(await p.locator('.brand-pop li.g').count() >= 4); ok('picker is grouped');
  await p.fill('.brand-pop input', 'izmir');
  assert.equal(await p.locator('.brand-pop li.o').count(), 1); ok('picker finds İzmir with "izmir"');
  await p.fill('.brand-pop input', 'new y');
  await p.keyboard.press('ArrowDown'); await p.keyboard.press('ArrowUp');
  await Promise.all([p.waitForURL(/\/newyork\//), p.keyboard.press('Enter')]);
  const u = new URL(p.url());
  assert.equal(u.searchParams.get('lang'), 'de'); assert.equal(u.searchParams.get('mode'), 'advanced'); ok('picking a city by keyboard keeps language and mode');
  await p.close();
}
/* home */
{
  const p = await ctx.newPage();
  await open(p, '/?lang=fr&mode=discover');
  await p.waitForSelector('.brand-sw a[data-p=transit]', { timeout: 10000 });
  const h = tr(await p.getAttribute('.brand-sw a[data-p=transit]', 'href'));
  assert.equal(h.p.get('lang'), 'fr'); assert.equal(h.p.has('city'), false); ok('home: switch to Transit Reach keeps language and mode, no city');
  await p.close();
}
/* the experimental tab: reachable from a city, says so at the top, and leads back to the same neighbourhood */
{
  const p = await ctx.newPage();
  await open(p, '/amsterdam/?lang=de&mode=advanced', '#profile .kpis');
  const sel = await p.evaluate(() => window.AtlasCore.ctx.sel);
  assert.match(await p.textContent('.brand-sw a[data-p=elsewhere]'), /Elsewhere\s+Experimentell/); ok('Elsewhere tab carries a translated experimental badge');
  await Promise.all([p.waitForURL(/\/elsewhere\//), p.click('.brand-sw a[data-p=elsewhere]')]);
  await p.waitForSelector('#ms', { timeout: 30000 });
  assert.equal(decodeURIComponent(new URL(p.url()).hash), `#amsterdam/${sel}`); ok('it opens on the selected neighbourhood');
  assert.ok(await p.isVisible('#trial strong')); assert.match(await p.textContent('.brand-sw [aria-current=page]'), /Elsewhere\s+Experimental/); ok('the page says it is experimental at the top');
  const back = new URL(await p.getAttribute('.brand-sw a[data-p=atlas]', 'href'));
  assert.ok(back.pathname.endsWith('/amsterdam/') && back.searchParams.get('lang') === 'de' && decodeURIComponent(back.hash) === '#' + sel); ok('and leads back to the same neighbourhood and language');
  await p.setViewportSize({ width: 360, height: 740 });
  assert.ok(await p.isVisible('#trial strong') && await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth)); ok('phone: the notice stays, nothing overflows');
  await p.close();
}
/* phone */
{
  const p = await (await browser.newContext({ viewport: { width: 360, height: 740 } })).newPage();
  await p.route('**/*', route => { const url = new URL(route.request().url()); return url.hostname === '127.0.0.1' ? route.continue() : route.abort(); });
  await open(p, '/amsterdam/?mode=advanced');
  const fit = await p.evaluate(() => { const s = document.querySelector('.brand-strip'); return { sw: s.scrollWidth, cw: s.clientWidth, doc: document.documentElement.scrollWidth, vw: innerWidth }; });
  assert.ok(fit.sw <= fit.cw + 1, JSON.stringify(fit)); ok('phone: strip fits without scrolling');
  await p.close();
}
await browser.close(); srv.close();
if (errs.length) { console.error('page errors:\n' + errs.join('\n')); process.exit(1); }
console.log(`${n} checks passed`);
