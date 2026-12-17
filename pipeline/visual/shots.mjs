#!/usr/bin/env node
/* Screenshot gate for the city pages.

   capture: node shots.mjs capture --site <dist> --out <dir> [--cities a,b] [--states s1,s2]
   diff:    node shots.mjs diff --a <dirA> --b <dirB> --out <dir> [--md summary.md] [--threshold 0.02]

   capture serves a built site on loopback, blocks every external host (basemap tiles, analytics,
   web fonts) and serves Leaflet from node_modules, so two runs of the same build give identical
   pixels. diff compares two capture directories and exits 1 when any state changed by more than
   --threshold percent of its pixels (default 0.02). */
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { PNG } from 'pngjs';
import pixelmatch from 'pixelmatch';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png',
};
const DEFAULT_CITIES = ['ankara', 'istanbul', 'london', 'tokyo', 'newyork'];
const VIEWPORTS = [
  { name: 'desktop', width: 1366, height: 900 },
  { name: 'mobile', width: 390, height: 844 },
];
const STATES = ['discover', 'profile', 'layer', 'explore', 'compare-discover', 'compare-advanced', 'light'];

function args(argv) {
  const o = { _: argv[0] };
  for (let i = 1; i < argv.length; i += 2) o[argv[i].replace(/^--/, '')] = argv[i + 1];
  return o;
}

function serve(root) {
  const srv = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://127.0.0.1');
    let p = path.join(root, decodeURIComponent(u.pathname));
    if (fs.existsSync(p) && fs.statSync(p).isDirectory()) p = path.join(p, 'index.html');
    if (!fs.existsSync(p) || !fs.statSync(p).isFile()) { res.writeHead(404); res.end('Not found'); return; }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream' });
    fs.createReadStream(p).pipe(res);
  });
  return new Promise(r => srv.listen(0, '127.0.0.1', () => r(srv)));
}

const LEAFLET = p => path.join(HERE, 'node_modules', 'leaflet', 'dist', p);
const FREEZE_CSS = '*,*::before,*::after{animation:none!important;transition:none!important;caret-color:transparent!important;scroll-behavior:auto!important}';
const SEED_JS = `(() => { let s = 123456789; Math.random = () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; })();`;

async function newPage(browser, origin, vp) {
  const ctx = await browser.newContext({ viewport: { width: vp.width, height: vp.height }, deviceScaleFactor: 1, locale: 'en-US', timezoneId: 'UTC', reducedMotion: 'reduce' });
  await ctx.addInitScript(SEED_JS);
  await ctx.addInitScript("try{localStorage.setItem('atlas-analytics-notice','1')}catch(e){}");
  await ctx.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.hostname === '127.0.0.1') return route.continue();
    if (url.hostname === 'cdnjs.cloudflare.com' && /leaflet\.min\.js$/.test(url.pathname)) return route.fulfill({ path: LEAFLET('leaflet.js'), contentType: 'application/javascript' });
    if (url.hostname === 'cdnjs.cloudflare.com' && /leaflet\.min\.css$/.test(url.pathname)) return route.fulfill({ path: LEAFLET('leaflet.css'), contentType: 'text/css' });
    return route.abort();
  });
  const page = await ctx.newPage();
  return { ctx, page };
}

const settle = async page => {
  await page.addStyleTag({ content: FREEZE_CSS }).catch(() => {});
  await page.evaluate(() => document.fonts && document.fonts.ready).catch(() => {});
  await page.waitForTimeout(350);
};

async function ready(page) {
  await page.waitForFunction(() => {
    const l = document.querySelector('#load');
    return (!l || getComputedStyle(l).display === 'none') && document.querySelector('#layer') && document.querySelector('#profile h2, #profile h3, #discover-panel .disc-tabs');
  }, null, { timeout: 30000 });
  await page.waitForLoadState('networkidle').catch(() => {});
  await settle(page);
}

async function open(page, origin, slug, { mode = 'discover', theme = 'dark' } = {}) {
  await page.goto(`${origin}/${slug}/?mode=${mode}`, { waitUntil: 'domcontentloaded' });
  await page.evaluate(t => { try { localStorage.setItem('atlas-theme', t); } catch (e) {} }, theme);
  if (theme !== 'dark') await page.reload({ waitUntil: 'domcontentloaded' });
  await ready(page);
}

const STATE_FNS = {
  async discover(page, origin, slug) { await open(page, origin, slug); },
  async profile(page, origin, slug) {
    await open(page, origin, slug, { mode: 'advanced' });
    await page.click('[data-tab=profile]').catch(() => {});
    await settle(page);
  },
  async layer(page, origin, slug) {
    await open(page, origin, slug, { mode: 'advanced' });
    const v = await page.evaluate(() => {
      const s = document.querySelector('#layer');
      const o = [...s.options].filter(x => x.value !== 'density' && !x.disabled);
      return o.length ? o[Math.min(1, o.length - 1)].value : null;
    });
    if (v) await page.selectOption('#layer', v);
    await page.waitForLoadState('networkidle').catch(() => {});
    await page.waitForFunction(() => document.querySelector('#legend')?.textContent.trim().length > 0, null, { timeout: 15000 }).catch(() => {});
    await settle(page);
  },
  async explore(page, origin, slug) {
    await open(page, origin, slug, { mode: 'advanced' });
    await page.click('[data-tab=explore]');
    await page.waitForLoadState('networkidle').catch(() => {});
    await page.waitForFunction(() => document.querySelector('#explore')?.textContent.trim().length > 0, null, { timeout: 15000 }).catch(() => {});
    await settle(page);
  },
  async 'compare-discover'(page, origin, slug) {
    await open(page, origin, slug);
    await page.click('[data-dtab=compare]');
    await page.waitForSelector('#disc-ca', { timeout: 15000 });
    await page.evaluate(() => {
      const ca = document.querySelector('#disc-ca'), cb = document.querySelector('#disc-cb');
      const o = [...cb.options].find(x => x.value && x.value !== ca.value);
      if (o) { cb.value = o.value; cb.dispatchEvent(new Event('change', { bubbles: true })); }
    });
    await page.waitForLoadState('networkidle').catch(() => {});
    await settle(page);
  },
  async 'compare-advanced'(page, origin, slug) {
    await open(page, origin, slug, { mode: 'advanced' });
    await page.click('[data-tab=compare]');
    await page.waitForLoadState('networkidle').catch(() => {});
    await page.waitForFunction(() => document.querySelector('#compare')?.textContent.trim().length > 0, null, { timeout: 15000 }).catch(() => {});
    await settle(page);
  },
  async light(page, origin, slug) { await open(page, origin, slug, { theme: 'light' }); },
};

async function capture(a) {
  const site = path.resolve(a.site || 'dist');
  const out = path.resolve(a.out || 'shots');
  const cities = (a.cities || DEFAULT_CITIES.join(',')).split(',').filter(Boolean);
  const states = (a.states || STATES.join(',')).split(',').filter(Boolean);
  fs.mkdirSync(out, { recursive: true });
  const srv = await serve(site);
  const origin = `http://127.0.0.1:${srv.address().port}`;
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome', args: ['--no-sandbox', '--disable-gpu', '--font-render-hinting=none', '--disable-lcd-text', '--force-color-profile=srgb'] });
  const problems = [];
  try {
    for (const slug of cities) {
      if (!fs.existsSync(path.join(site, slug, 'index.html'))) { problems.push(`${slug}: page missing`); continue; }
      for (const vp of VIEWPORTS) {
        for (const st of states) {
          const { ctx, page } = await newPage(browser, origin, vp);
          const errs = [];
          page.on('pageerror', e => errs.push(String(e.message).slice(0, 160)));
          const file = path.join(out, `${slug}__${vp.name}__${st}.png`);
          try {
            await STATE_FNS[st](page, origin, slug);
            await page.screenshot({ path: file, fullPage: vp.name === 'mobile' });
            console.log(`ok   ${slug} ${vp.name} ${st}${errs.length ? ' (page errors: ' + errs.join('; ') + ')' : ''}`);
          } catch (e) {
            problems.push(`${slug} ${vp.name} ${st}: ${String(e.message).split('\n')[0]}`);
            console.log(`FAIL ${slug} ${vp.name} ${st}: ${String(e.message).split('\n')[0]}`);
            await page.screenshot({ path: file, fullPage: false }).catch(() => {});
          }
          await ctx.close();
        }
      }
    }
  } finally { await browser.close(); srv.close(); }
  if (problems.length) { console.error('\nCapture problems:\n' + problems.join('\n')); process.exitCode = 1; }
}

function diff(a) {
  const A = path.resolve(a.a), B = path.resolve(a.b), out = path.resolve(a.out || 'diff');
  const thr = parseFloat(a.threshold ?? '0.02');
  fs.mkdirSync(out, { recursive: true });
  const names = [...new Set([...fs.readdirSync(A), ...fs.readdirSync(B)].filter(f => f.endsWith('.png')))].sort();
  const rows = []; let failed = 0;
  for (const n of names) {
    const fa = path.join(A, n), fb = path.join(B, n);
    if (!fs.existsSync(fa) || !fs.existsSync(fb)) { rows.push({ n, pct: 100, note: fs.existsSync(fa) ? 'missing in head' : 'missing in base' }); failed++; continue; }
    const ia = PNG.sync.read(fs.readFileSync(fa)), ib = PNG.sync.read(fs.readFileSync(fb));
    if (ia.width !== ib.width || ia.height !== ib.height) { rows.push({ n, pct: 100, note: `size ${ia.width}x${ia.height} vs ${ib.width}x${ib.height}` }); failed++; continue; }
    const d = new PNG({ width: ia.width, height: ia.height });
    const px = pixelmatch(ia.data, ib.data, d.data, ia.width, ia.height, { threshold: 0.1 });
    const pct = px / (ia.width * ia.height) * 100;
    if (px) fs.writeFileSync(path.join(out, n), PNG.sync.write(d));
    if (pct > thr) failed++;
    rows.push({ n, pct, px });
  }
  const md = [`### Screenshot diff (base vs head), threshold ${thr}% of pixels`, '', '| state | changed | result |', '|---|---:|---|',
    ...rows.map(r => `| ${r.n.replace(/\.png$/, '').replace(/__/g, ' / ')} | ${r.note || (r.pct.toFixed(3) + '%')} | ${r.pct > thr ? 'DIFF' : 'same'} |`), '',
    failed ? `${failed} of ${rows.length} states differ.` : `All ${rows.length} states match.`].join('\n');
  console.log(md);
  if (a.md) fs.writeFileSync(a.md, md + '\n');
  fs.writeFileSync(path.join(out, 'summary.json'), JSON.stringify({ threshold: thr, failed, rows }, null, 1));
  process.exitCode = failed ? 1 : 0;
}

const a = args(process.argv.slice(2));
if (a._ === 'capture') await capture(a);
else if (a._ === 'diff') diff(a);
else { console.error('usage: shots.mjs capture|diff ...'); process.exit(2); }
