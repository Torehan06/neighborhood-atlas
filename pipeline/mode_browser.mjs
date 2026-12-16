#!/usr/bin/env node
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
};

const CHROME_CANDIDATES = [
  process.env.CHROME_PATH,
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
  '/usr/bin/chromium-browser',
].filter(Boolean);

const FORBIDDEN_EAGER_RE = /\/(metrics\.json|elections\.json|twins\/|ui\/lab\.(html|css|mjs)|ui\/stats\.mjs|ui\/plot\.mjs)(\?|$)/;

function parseArgs(argv) {
  const out = { site: 'dist', cities: null, json: false };
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] === '--site' && argv[i + 1]) out.site = argv[++i];
    else if (argv[i] === '--cities' && argv[i + 1]) out.cities = argv[++i].split(',').filter(Boolean);
    else if (argv[i] === '--json') out.json = true;
  }
  return out;
}

function findChrome() {
  for (const p of CHROME_CANDIDATES) {
    if (fs.existsSync(p)) return p;
  }
  throw new Error(`Chrome/Chromium executable not found. Checked: ${CHROME_CANDIDATES.join(', ')}`);
}

function discoverCitySlugs(siteDir) {
  const html = fs.readFileSync(path.join(siteDir, 'index.html'), 'utf8');
  const slugs = [...html.matchAll(/<tr\s[^>]*data-slug="([a-z0-9-]+)"/g)].map(m => m[1]);
  if (!slugs.length) throw new Error('No city slugs found in dist/index.html');
  return [...new Set(slugs)];
}

function startStaticServer(rootDir) {
  const srv = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://127.0.0.1');
    if (u.pathname === '/favicon.ico') {
      res.writeHead(204);
      res.end();
      return;
    }
    let p = path.join(rootDir, decodeURIComponent(u.pathname));
    if (fs.existsSync(p) && fs.statSync(p).isDirectory()) p = path.join(p, 'index.html');
    if (!fs.existsSync(p) || !fs.statSync(p).isFile()) {
      res.writeHead(404);
      res.end('Not found');
      return;
    }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream' });
    fs.createReadStream(p).pipe(res);
  });
  return new Promise(resolve => {
    srv.listen(0, '127.0.0.1', () => resolve({ srv, port: srv.address().port }));
  });
}

async function launchChromeAttempt(chromePath) {
  const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'atlas-mode-chk-'));
  const proc = spawn(chromePath, [
    '--headless=new',
    '--disable-gpu',
    '--no-sandbox',
    '--disable-dev-shm-usage',
    '--no-first-run',
    '--no-default-browser-check',
    '--use-mock-keychain',
    '--remote-debugging-port=0',
    `--user-data-dir=${userDataDir}`,
    'about:blank',
  ], {
    env: { ...process.env, DBUS_SESSION_BUS_ADDRESS: '' },
    stdio: ['ignore', 'ignore', 'pipe'],
  });

  const wsUrl = await new Promise((resolve, reject) => {
    let stderr = '';
    const timer = setTimeout(() => {
      try { proc.kill('SIGKILL'); } catch {}
      reject(new Error(`Timed out waiting for Chrome DevTools endpoint.\n${stderr}`));
    }, 45000);
    proc.stderr.on('data', chunk => {
      stderr += chunk.toString();
      const m = stderr.match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (m) {
        clearTimeout(timer);
        resolve(m[1]);
      }
    });
    proc.on('exit', code => {
      clearTimeout(timer);
      reject(new Error(`Chrome exited early (${code}).\n${stderr}`));
    });
  });

  const baseHttp = wsUrl.replace(/^ws:/, 'http:').replace(/\/devtools\/browser\/.*/, '');
  const targets = await (await fetch(`${baseHttp}/json/list`)).json();
  const pageTarget = targets.find(t => t.type === 'page') || targets[0];
  const ws = new WebSocket(pageTarget.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.onopen = resolve;
    ws.onerror = reject;
  });

  let seq = 0;
  const pending = new Map();
  const listeners = new Map();

  ws.onmessage = ev => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      msg.error ? reject(new Error(`${msg.error.message} (${msg.error.code})`)) : resolve(msg.result);
    } else if (msg.method && listeners.has(msg.method)) {
      for (const fn of listeners.get(msg.method)) fn(msg.params);
    }
  };

  const cdp = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++seq;
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });

  const on = (method, fn) => {
    if (!listeners.has(method)) listeners.set(method, []);
    listeners.get(method).push(fn);
  };

  const cleanup = () => {
    try { ws.close(); } catch {}
    try { proc.kill('SIGKILL'); } catch {}
    setTimeout(() => {
      try { fs.rmSync(userDataDir, { recursive: true, force: true }); } catch {}
    }, 250);
  };

  return { cdp, on, cleanup };
}

async function launchChrome(chromePath) {
  try {
    return await launchChromeAttempt(chromePath);
  } catch (err) {
    console.warn(`Retrying Chrome launch after error: ${err.message.split('\n')[0]}`);
    return await launchChromeAttempt(chromePath);
  }
}

async function waitFor(cdp, predExpr, label, timeoutMs = 15000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    const res = await cdp('Runtime.evaluate', { expression: `Boolean(${predExpr})`, returnByValue: true });
    if (res.result?.value) return true;
    await new Promise(r => setTimeout(r, 60));
  }
  throw new Error(`Timeout waiting for ${label}`);
}

async function evalJs(cdp, expr) {
  const res = await cdp('Runtime.evaluate', {
    expression: expr,
    returnByValue: true,
    awaitPromise: true,
  });
  if (res.exceptionDetails) {
    const txt = res.exceptionDetails.exception?.description || res.exceptionDetails.text;
    throw new Error(`Page eval failed: ${txt}`);
  }
  return res.result?.value;
}

function assert(cond, msg) {
  if (!cond) throw new Error(msg);
}

async function checkHome(cdp, origin, vp) {
  await cdp('Emulation.setDeviceMetricsOverride', { ...vp, deviceScaleFactor: 1 });
  await cdp('Page.navigate', { url: `${origin}/` });
  await waitFor(cdp, 'document.querySelectorAll("#cards .card").length===29 && document.querySelectorAll(".theme-pill").length===6', `home (${vp.name})`);
  await evalJs(cdp, 'localStorage.clear()');
  await cdp('Page.navigate', { url: `${origin}/` });
  await waitFor(cdp, 'document.querySelectorAll("#cards .card").length===29 && document.querySelectorAll(".theme-pill").length===6', `home reset (${vp.name})`);

  const d1 = await evalJs(cdp, `({
    mode: document.documentElement.dataset.mode,
    pills: document.querySelectorAll('.theme-pill').length,
    vis: document.querySelectorAll('#cards .card:not([hidden])').length,
    ov: document.documentElement.scrollWidth > window.innerWidth + 1
  })`);
  assert(d1.mode === 'discover', `home ${vp.name}: expected discover mode, got ${d1.mode}`);
  assert(d1.vis === 29, `home ${vp.name}: expected 29 cities, got ${d1.vis}`);
  assert(!d1.ov, `home ${vp.name}: horizontal overflow in discover`);

  await evalJs(cdp, 'document.querySelector("[data-theme=mega]").click()');
  const megaVis = await evalJs(cdp, 'document.querySelectorAll("#cards .card:not([hidden])").length');
  assert(megaVis === 7, `home ${vp.name}: mega filter expected 7, got ${megaVis}`);

  await evalJs(cdp, 'document.querySelector("[data-theme=all]").click()');
  await evalJs(cdp, 'document.querySelector("[data-mode-btn=advanced]").click()');
  const adv = await evalJs(cdp, `({
    mode: document.documentElement.dataset.mode,
    vis: document.querySelectorAll('#cards .card:not([hidden])').length,
    themesDisp: getComputedStyle(document.querySelector('#discover-themes')).display,
    ov: document.documentElement.scrollWidth > window.innerWidth + 1
  })`);
  assert(adv.mode === 'advanced' && adv.vis === 29 && adv.themesDisp === 'none' && !adv.ov, `home ${vp.name}: advanced state invalid (${JSON.stringify(adv)})`);

  await evalJs(cdp, 'localStorage.clear()');
}

async function checkPlacesAndLab(cdp, origin, vp) {
  await cdp('Emulation.setDeviceMetricsOverride', { ...vp, deviceScaleFactor: 1 });
  await cdp('Page.navigate', { url: `${origin}/places/` });
  await waitFor(cdp, 'document.querySelector("[data-mode-switch] [data-mode-btn=discover]")', `places (${vp.name})`);
  const pl = await evalJs(cdp, `({
    mode: document.documentElement.dataset.mode,
    ov: document.documentElement.scrollWidth > window.innerWidth + 1
  })`);
  assert(pl.mode === 'discover' && !pl.ov, `places ${vp.name}: invalid ${JSON.stringify(pl)}`);

  await cdp('Page.navigate', { url: `${origin}/ui/lab.html?city=berlin` });
  await waitFor(cdp, 'document.querySelector("[data-mode-switch]") && (document.querySelector("#work svg") || document.querySelector("#work section"))', `lab (${vp.name})`);
  const lab = await evalJs(cdp, `({
    modeActive: document.querySelector('[data-mode-switch]')?.dataset.modeActive,
    ov: document.documentElement.scrollWidth > window.innerWidth + 1
  })`);
  assert(lab.modeActive === 'advanced' && !lab.ov, `lab ${vp.name}: invalid ${JSON.stringify(lab)}`);

  await Promise.all([
    waitFor(cdp, 'location.pathname.endsWith("/berlin/")', `lab->berlin (${vp.name})`),
    evalJs(cdp, 'document.querySelector("[data-mode-btn=discover]").click()'),
  ]);
  await waitFor(cdp, 'document.querySelector("#discover-panel .disc-tabs")', `berlin from lab (${vp.name})`);
  const back = await evalJs(cdp, 'document.documentElement.dataset.mode');
  assert(back === 'discover', `lab->berlin ${vp.name}: expected discover, got ${back}`);
  await evalJs(cdp, 'localStorage.clear()');
}

async function checkOrthogonality(cdp, origin, vp) {
  await cdp('Emulation.setDeviceMetricsOverride', { ...vp, deviceScaleFactor: 1 });
  const cases = [
    { url: '/?lang=ar', pred: 'document.documentElement.dir==="rtl" && document.querySelectorAll(".theme-pill").length===6', expect: r => r.dir === 'rtl' },
    { url: '/?lang=fa', clickTheme: true, pred: 'document.documentElement.dir==="rtl" && document.querySelectorAll(".theme-pill").length===6', expect: r => r.dir === 'rtl' && r.theme === 'light' },
    { url: '/berlin/?lang=ar', pred: 'document.documentElement.dir==="rtl" && document.querySelector("#discover-panel .disc-tabs")', surprise: true, expect: r => r.dir === 'rtl' && r.mode === 'discover' },
    { url: '/ankara/?lang=fa', clickTheme: true, pred: 'document.documentElement.dir==="rtl" && document.querySelector("#discover-panel .disc-tabs")', surprise: true, expect: r => r.dir === 'rtl' && r.theme === 'light' },
    { url: '/berlin/?ui=classic', pred: 'document.documentElement.dataset.ui==="classic" && document.querySelector("#discover-panel .disc-tabs")', expect: r => r.ui === 'classic' },
  ];
  for (const c of cases) {
    await evalJs(cdp, 'localStorage.clear()').catch(() => {});
    await cdp('Page.navigate', { url: `${origin}${c.url}` });
    await waitFor(cdp, c.pred, `${c.url} (${vp.name})`);
    if (c.clickTheme) {
      await evalJs(cdp, 'document.querySelector(".theme")?.click()');
      await waitFor(cdp, 'document.documentElement.dataset.theme==="light"', `${c.url} light theme (${vp.name})`);
    }
    if (c.surprise) {
      await waitFor(cdp, 'document.querySelector("#discover-panel .disc-axes .disc-ax") || document.querySelector("#disc-empty-surprise")', `${c.url} ready (${vp.name})`);
      await evalJs(cdp, 'document.querySelector("#disc-empty-surprise")?.click()');
      await waitFor(cdp, 'document.querySelectorAll("#discover-panel .disc-axes .disc-ax").length >= 3', `${c.url} story (${vp.name})`);
    }
    const state = await evalJs(cdp, `({
      dir: document.documentElement.dir,
      theme: document.documentElement.dataset.theme,
      ui: document.documentElement.dataset.ui,
      mode: document.documentElement.dataset.mode,
      ov: document.documentElement.scrollWidth > window.innerWidth + 1
    })`);
    assert(c.expect(state) && !state.ov, `${c.url} (${vp.name}) failed: ${JSON.stringify(state)}`);
  }
  await evalJs(cdp, 'localStorage.clear()');
}

async function checkCity(cdp, origin, slug, vp, reqUrls) {
  await cdp('Emulation.setDeviceMetricsOverride', { ...vp, deviceScaleFactor: 1 });
  // Ensure clean default mode & theme per city visit
  await evalJs(cdp, 'try{localStorage.removeItem("atlas-mode");localStorage.removeItem("atlas-theme");localStorage.removeItem("atlas-lang")}catch{}').catch(() => {});
  reqUrls.length = 0;

  await cdp('Page.navigate', { url: `${origin}/${slug}/` });
  await waitFor(
    cdp,
    '(!document.querySelector("#load") || getComputedStyle(document.querySelector("#load")).display==="none") && document.querySelectorAll("#disc-lenses .disc-lens").length >= 4 && document.querySelector("#discover-panel .disc-tabs")',
    `${slug} discover ready (${vp.name})`
  );

  // Check zero eager advanced fetches in Discover startup
  const eagerBad = reqUrls.filter(u => FORBIDDEN_EAGER_RE.test(u));
  assert(eagerBad.length === 0, `${slug} (${vp.name}): eager advanced requests in Discover: ${eagerBad.join(', ')}`);

  // If city opens on city-wide overview before a neighborhood is selected, pick one via Surprise me
  await waitFor(cdp, 'document.querySelectorAll("#discover-panel .disc-axes .disc-ax").length >= 3 || document.querySelector("#disc-empty-surprise")', `${slug} story/empty ready (${vp.name})`);
  await evalJs(cdp, 'document.querySelector("#disc-empty-surprise")?.click()');
  await waitFor(cdp, 'document.querySelectorAll("#discover-panel .disc-axes .disc-ax").length >= 3', `${slug} story axes (${vp.name})`);

  const d0 = await evalJs(cdp, `({
    mode: document.documentElement.dataset.mode,
    lenses: document.querySelectorAll('#disc-lenses .disc-lens').length,
    axes: document.querySelectorAll('#discover-panel .disc-axes .disc-ax').length,
    ov: document.documentElement.scrollWidth > window.innerWidth + 1,
    hasHash: location.hash.length > 1
  })`);
  assert(d0.mode === 'discover', `${slug} (${vp.name}): expected discover, got ${d0.mode}`);
  assert(d0.lenses >= 4 && d0.axes >= 3, `${slug} (${vp.name}): missing lenses/axes (${JSON.stringify(d0)})`);
  assert(!d0.ov, `${slug} (${vp.name}): horizontal overflow in Story`);

  // Switch lens (triggers lazy metrics load if non-density)
  await evalJs(cdp, `(() => {
    const btns = [...document.querySelectorAll('#disc-lenses .disc-lens')];
    const alt = btns.find(b => b.getAttribute('aria-pressed') !== 'true') || btns[0];
    alt.click();
  })()`);
  await new Promise(r => setTimeout(r, 120));

  // Highlights tab + vibe filter click
  await evalJs(cdp, 'document.querySelector("[data-dtab=highlights]").click()');
  await waitFor(cdp, 'document.querySelectorAll(".disc-spot-card").length >= 2', `${slug} highlights (${vp.name})`);
  const hi = await evalJs(cdp, `({
    spots: document.querySelectorAll('.disc-spot-card').length,
    vibes: document.querySelectorAll('.disc-vibe-pill').length,
    ov: document.documentElement.scrollWidth > window.innerWidth + 1
  })`);
  assert(!hi.ov, `${slug} (${vp.name}): horizontal overflow in Highlights`);
  if (hi.vibes > 0) {
    await evalJs(cdp, 'document.querySelector(".disc-vibe-pill").click()');
    const pressed = await evalJs(cdp, 'document.querySelector(".disc-vibe-pill")?.getAttribute("aria-pressed")');
    assert(pressed === 'true', `${slug} (${vp.name}): vibe pill did not activate`);
  }

  // Compare tab: pick second option for B, verify rows, swap
  await evalJs(cdp, 'document.querySelector("[data-dtab=compare]").click()');
  await waitFor(cdp, 'document.querySelector("#disc-ca") && document.querySelector("#disc-cb")', `${slug} compare (${vp.name})`);
  const unitBefore = await evalJs(cdp, `(() => {
    const ca = document.querySelector('#disc-ca');
    const cb = document.querySelector('#disc-cb');
    const bOpt = [...cb.options].find(o => o.value && o.value !== ca.value);
    if (bOpt) {
      cb.value = bOpt.value;
      cb.dispatchEvent(new Event('change', { bubbles: true }));
    }
    return { a: ca.value, b: cb.value, rows: document.querySelectorAll('.disc-cmp-row').length };
  })()`);
  assert(unitBefore.a && unitBefore.b && unitBefore.a !== unitBefore.b && unitBefore.rows >= 3, `${slug} (${vp.name}): compare render failed (${JSON.stringify(unitBefore)})`);

  await evalJs(cdp, 'document.querySelector("#disc-swap").click()');
  const swapped = await evalJs(cdp, `({
    a: document.querySelector('#disc-ca')?.value,
    b: document.querySelector('#disc-cb')?.value,
    ov: document.documentElement.scrollWidth > window.innerWidth + 1
  })`);
  assert(swapped.a === unitBefore.b && swapped.b === unitBefore.a && !swapped.ov, `${slug} (${vp.name}): compare swap/overflow failed (${JSON.stringify(swapped)})`);

  // Switch Discover -> Advanced preserving active neighborhood & compare pair, then back to Discover
  const activeHashBefore = await evalJs(cdp, 'location.hash');
  await evalJs(cdp, 'document.querySelector("[data-mode-btn=advanced]").click()');
  await waitFor(cdp, 'document.documentElement.dataset.mode === "advanced"', `${slug} advanced (${vp.name})`);
  const advState = await evalJs(cdp, `({
    mode: document.documentElement.dataset.mode,
    discDisp: getComputedStyle(document.querySelector('#discover-panel')).display,
    hash: location.hash,
    hasProfileOrCmp: Boolean(document.querySelector('#profile h2, #profile h3, #cmp-a, #ca')),
    ov: document.documentElement.scrollWidth > window.innerWidth + 1
  })`);
  assert(advState.mode === 'advanced' && advState.discDisp === 'none' && advState.hash === activeHashBefore && advState.hasProfileOrCmp && !advState.ov, `${slug} (${vp.name}): advanced state/preservation/overflow failed (${JSON.stringify(advState)})`);

  await evalJs(cdp, 'document.querySelector("[data-mode-btn=discover]").click()');
  await waitFor(cdp, 'document.documentElement.dataset.mode === "discover" && document.querySelector("#discover-panel .disc-tabs")', `${slug} back to discover (${vp.name})`);
  const backState = await evalJs(cdp, `({
    a: document.querySelector('#disc-ca')?.value || null,
    b: document.querySelector('#disc-cb')?.value || null,
    hash: location.hash
  })`);
  assert(backState.hash === activeHashBefore, `${slug} (${vp.name}): hash lost returning to Discover (${backState.hash} !== ${activeHashBefore})`);
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const siteDir = path.resolve(args.site);
  const slugs = args.cities || discoverCitySlugs(siteDir);
  const chromePath = findChrome();
  const { srv, port } = await startStaticServer(siteDir);
  const origin = `http://127.0.0.1:${port}`;
  const { cdp, on, cleanup } = await launchChrome(chromePath);

  const reqUrls = [];
  const errors = [];
  let activeContext = 'init';

  try {
    await cdp('Page.enable');
    await cdp('Runtime.enable');
    await cdp('Network.enable');

    on('Network.requestWillBeSent', params => {
      const u = params.request?.url || '';
      if (u.startsWith(origin)) reqUrls.push(u.slice(origin.length));
    });
    on('Runtime.exceptionThrown', params => {
      const txt = params.exceptionDetails?.exception?.description || params.exceptionDetails?.text || 'Runtime exception';
      errors.push(`[${activeContext}] ${txt}`);
    });
    on('Log.entryAdded', params => {
      if (params.entry?.level === 'error') errors.push(`[${activeContext}] console error: ${params.entry.text}`);
    });
    await cdp('Log.enable');

    const viewports = [
      { name: 'desktop', width: 1280, height: 850, mobile: false },
      { name: 'mobile', width: 375, height: 812, mobile: true },
    ];

    for (const vp of viewports) {
      activeContext = `home:${vp.name}`;
      await checkHome(cdp, origin, vp);

      activeContext = `places+lab:${vp.name}`;
      await checkPlacesAndLab(cdp, origin, vp);

      activeContext = `orthogonality:${vp.name}`;
      await checkOrthogonality(cdp, origin, vp);

      for (const slug of slugs) {
        activeContext = `${slug}:${vp.name}`;
        await checkCity(cdp, origin, slug, vp, reqUrls);
      }
      console.log(`Verified ${vp.name} (${vp.width}x${vp.height}): Home, Places, Lab, RTL/theme/classic, and all ${slugs.length} cities.`);
    }

    assert(errors.length === 0, `Browser errors detected:\n${errors.join('\n')}`);
    console.log(`PASS: Verified Discover and Advanced modes across all ${slugs.length} cities on desktop and mobile with 0 errors.`);
  } finally {
    cleanup();
    srv.close();
  }
}

main().catch(err => {
  console.error(err.stack || err.message);
  process.exit(1);
});
