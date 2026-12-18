#!/usr/bin/env node
/* Smoke test of the LIVE sites (GitHub Pages) in a real browser, at desktop and phone size.
     node run.mjs [--only 1a,4b] [--profile desktop|mobile] [--out live-out]
   Env: ATLAS_BASE, TR_BASE (default: the production sites), WAIT_S (seconds to wait first, for Pages to catch up).
   Writes <out>/shots/<profile>-<id>.png, <out>/results.json, <out>/summary.md; prints a PASS/FAIL table; exits 1 on any FAIL.
   Checks live in checks.mjs. Failing conditions besides a check's own assertions: an uncaught page error, or a failed
   (4xx/5xx) request to the two sites themselves. Console errors and third-party requests (tiles, fonts, analytics) are ignored. */
import fs from 'node:fs';
import path from 'node:path';
import { chromium, devices } from 'playwright';
import { CHECKS } from './checks.mjs';

const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : d; };
const A = (process.env.ATLAS_BASE || 'https://torehan06.github.io/neighborhood-atlas').replace(/\/$/, '');
const T = (process.env.TR_BASE || 'https://torehan06.github.io/transit-reach').replace(/\/$/, '');
const out = path.resolve(arg('out', 'live-out'));
const only = arg('only', '') ? arg('only').split(',') : null;
const onlyProfile = arg('profile', '');
const CHECK_TIMEOUT = 150000;
const own = u => u.startsWith(A + '/') || u.startsWith(T + '/') || u === A || u === T;
const { defaultBrowserType, ...phone } = devices['iPhone 13'];
const PROFILES = [
  { name: 'desktop', mobile: false, opts: { viewport: { width: 1366, height: 900 } } },
  { name: 'mobile', mobile: true, opts: phone },
].filter(p => !onlyProfile || p.name === onlyProfile);
fs.mkdirSync(path.join(out, 'shots'), { recursive: true });

const sleep = ms => new Promise(r => setTimeout(r, ms));
const wait = +(process.env.WAIT_S || 0);
if (wait) { console.log(`waiting ${wait}s for Pages to catch up`); await sleep(wait * 1000); }

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });

async function attempt(check, profile) {
  const ctx = await browser.newContext(profile.opts);   // a fresh context per check: no remembered mode or language
  await ctx.route(/googletagmanager|google-analytics|doubleclick/, r => r.abort());
  const page = await ctx.newPage();
  page.setDefaultTimeout(30000);
  const errors = [], bad = [], notes = [];
  page.on('pageerror', e => errors.push(String(e.message || e).split('\n')[0]));
  page.on('response', r => { const u = r.url(); if (r.status() >= 400 && own(u) && !/favicon/.test(u)) bad.push(`${r.status()} ${u.replace(A, '').replace(T, '')}`); });
  const t = {
    page, mobile: profile.mobile, A, T,
    async goto(url) {
      await page.goto(url, { waitUntil: 'load', timeout: 60000 });
      await page.waitForLoadState('networkidle', { timeout: 10000 }).catch(() => {});
    },
    async visible(sel, label) {
      try { await page.locator(sel).first().waitFor({ state: 'visible', timeout: 30000 }); }
      catch { throw new Error(`${label || sel} is not visible (${sel})`); }
    },
    assert(cond, msg) { if (!cond) throw new Error(msg); },
    note(s) { notes.push(s); },
  };
  const file = `${profile.name}-${check.id}.png`;
  let err = null;
  try {
    await Promise.race([check.run(t), sleep(CHECK_TIMEOUT).then(() => { throw new Error(`timed out after ${CHECK_TIMEOUT / 1000}s`); })]);
    await page.waitForTimeout(500);
    if (errors.length) err = new Error(`uncaught page error: ${errors[0]}`);
    else if (bad.length) err = new Error(`failed request: ${[...new Set(bad)].slice(0, 3).join(', ')}`);
  } catch (e) { err = e; }
  await page.screenshot({ path: path.join(out, 'shots', file) }).catch(() => {});
  await ctx.close().catch(() => {});
  return { err, notes, file };
}

async function runProfile(profile) {
  const rows = [];
  for (const check of CHECKS) {
    if (only && !only.includes(check.id)) continue;
    const t0 = Date.now();
    let r = await attempt(check, profile), retried = false;
    if (r.err) { retried = true; await sleep(4000); const r2 = await attempt(check, profile); if (!r2.err) r = r2; else r.err = r2.err; }
    const row = { id: check.id, title: check.title, profile: profile.name, status: r.err ? 'FAIL' : 'PASS', retried: retried && !r.err, ms: Date.now() - t0, detail: r.err ? String(r.err.message).split('\n')[0] : r.notes.join('; '), shot: r.file };
    rows.push(row);
    console.log(`${row.status}${row.retried ? '*' : ' '} ${profile.name.padEnd(7)} ${check.id.padEnd(4)} ${check.title}${row.detail ? '  [' + row.detail.slice(0, 160) + ']' : ''}`);
  }
  return rows;
}

const all = (await Promise.all(PROFILES.map(runProfile))).flat();
await browser.close();

const ids = [...new Set(all.map(r => r.id))];
const cell = (id, p) => { const r = all.find(x => x.id === id && x.profile === p); return r ? r.status + (r.retried ? ' (retry)' : '') : '-'; };
const title = id => all.find(r => r.id === id).title;
const fails = all.filter(r => r.status === 'FAIL');
let md = `## Live check: ${all.length - fails.length}/${all.length} pass\n\n${A}\n${T}\n\n| # | Check | ${PROFILES.map(p => p.name).join(' | ')} |\n|---|---|${PROFILES.map(() => '---').join('|')}|\n`;
for (const id of ids) md += `| ${id} | ${title(id).replace(/\|/g, '/')} | ${PROFILES.map(p => cell(id, p.name)).join(' | ')} |\n`;
if (fails.length) { md += `\n### Failures\n\n`; for (const f of fails) md += `- **${f.id} ${f.profile}**: ${f.title}: ${f.detail}\n`; }
fs.writeFileSync(path.join(out, 'summary.md'), md);
fs.writeFileSync(path.join(out, 'results.json'), JSON.stringify({ A, T, when: new Date().toISOString(), rows: all }, null, 1));
if (process.env.GITHUB_STEP_SUMMARY) fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY, md + '\n');
console.log('\n' + md.replace(/\|---.*\n/g, ''));
process.exit(fails.length ? 1 : 0);
