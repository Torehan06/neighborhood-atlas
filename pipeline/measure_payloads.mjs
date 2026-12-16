#!/usr/bin/env node
/**
 * Measure compressed (gzip) bytes transferred on initial load for every city in site/.
 * Uses a local gzip-enabled HTTP server + headless Chrome over CDP (no npm deps).
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import http from 'node:http';
import zlib from 'node:zlib';
import { spawn } from 'node:child_process';

const COMPRESSIBLE = new Set([
  '.html', '.js', '.mjs', '.css', '.json', '.geojson', '.svg', '.txt', '.topojson', '.csv',
]);
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.geojson': 'application/geo+json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.txt': 'text/plain; charset=utf-8',
  '.png': 'image/png',
  '.ico': 'image/x-icon',
};

function parseArgs(argv) {
  const args = { site: 'site', metric: 'startup' };
  for (let i = 2; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--site') args.site = argv[++i];
    else if (a === '--json-out') args.jsonOut = argv[++i];
    else if (a === '--md-out') args.mdOut = argv[++i];
    else if (a === '--baseline') args.baseline = argv[++i];
    else if (a === '--max-bytes') args.maxBytes = Number(argv[++i]);
    else if (a === '--min-heaviest-reduction') args.minHeaviestReduction = Number(argv[++i]);
    else if (a === '--metric') args.metric = argv[++i];
    else if (a === '--cities') args.cities = argv[++i].split(',').filter(Boolean);
    else throw new Error(`Unknown flag: ${a}`);
  }
  return args;
}

function findChrome() {
  const candidates = [
    process.env.CHROME_BIN,
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/usr/bin/google-chrome',
    '/usr/bin/google-chrome-stable',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ].filter(Boolean);
  for (const p of candidates) {
    if (fs.existsSync(p)) return p;
  }
  throw new Error('No Chrome/Chromium binary found (set CHROME_BIN)');
}

function startStaticServer(siteDir) {
  const root = path.resolve(siteDir);
  const gzCache = new Map();
  let activeRecorder = null;

  const server = http.createServer((req, res) => {
    const reqUrl = new URL(req.url, 'http://127.0.0.1');
    let rel = decodeURIComponent(reqUrl.pathname);
    if (rel.endsWith('/')) rel += 'index.html';
    const filePath = path.resolve(root, '.' + rel);
    if (!filePath.startsWith(root + path.sep) && filePath !== root) {
      res.writeHead(403);
      res.end('Forbidden');
      return;
    }
    let stat;
    try {
      stat = fs.statSync(filePath);
      if (stat.isDirectory()) {
        const idx = path.join(filePath, 'index.html');
        stat = fs.statSync(idx);
        rel = rel.replace(/\/?$/, '/index.html');
        return serveFile(idx, rel, req, res);
      }
    } catch {
      res.writeHead(404);
      res.end('Not found');
      if (activeRecorder && reqUrl.pathname !== '/favicon.ico') {
        activeRecorder.errors.push(`404 ${reqUrl.pathname}`);
      }
      return;
    }
    return serveFile(filePath, rel, req, res);
  });

  function serveFile(filePath, rel, req, res) {
    const ext = path.extname(filePath).toLowerCase();
    const raw = fs.readFileSync(filePath);
    const wantsGzip = String(req.headers['accept-encoding'] || '').includes('gzip');
    const shouldGzip = wantsGzip && COMPRESSIBLE.has(ext);
    let body = raw;
    const headers = {
      'Content-Type': MIME[ext] || 'application/octet-stream',
      'Cache-Control': 'no-store',
    };
    if (shouldGzip) {
      let gz = gzCache.get(filePath);
      if (!gz) {
        gz = zlib.gzipSync(raw, { level: 6 });
        gzCache.set(filePath, gz);
      }
      body = gz;
      headers['Content-Encoding'] = 'gzip';
    }
    headers['Content-Length'] = String(body.length);
    res.writeHead(200, headers);
    res.end(body);
    if (activeRecorder) {
      activeRecorder.onResponse({
        path: rel,
        rawBytes: raw.length,
        gzipBytes: body.length,
        compressed: shouldGzip,
      });
    }
  }

  return new Promise((resolve, reject) => {
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      resolve({
        port,
        setRecorder(rec) { activeRecorder = rec; },
        close: () => new Promise(r => server.close(r)),
      });
    });
  });
}

function launchChromeOnce(chromeBin) {
  const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'atlas-chrome-'));
  const cleanup = () => {
    try { fs.rmSync(userDataDir, { recursive: true, force: true }); } catch { /* ignore */ }
  };
  return new Promise((resolve, reject) => {
    const proc = spawn(chromeBin, [
      '--headless=new',
      '--disable-gpu',
      '--no-sandbox',
      '--disable-dev-shm-usage',
      '--disable-extensions',
      '--disable-background-networking',
      '--no-first-run',
      '--no-default-browser-check',
      '--password-store=basic',
      '--use-mock-keychain',
      `--user-data-dir=${userDataDir}`,
      '--remote-debugging-port=0',
      'about:blank',
    ], {
      stdio: ['ignore', 'ignore', 'pipe'],
      env: { ...process.env, DBUS_SESSION_BUS_ADDRESS: '' },
    });

    let stderr = '';
    const timer = setTimeout(() => {
      proc.kill('SIGKILL');
      cleanup();
      reject(new Error(`Timed out waiting for DevTools WebSocket:\n${stderr}`));
    }, 45000);

    proc.stderr.on('data', chunk => {
      stderr += chunk.toString();
      const m = stderr.match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (m) {
        clearTimeout(timer);
        resolve({ proc, wsUrl: m[1] });
      }
    });
    proc.on('exit', code => {
      clearTimeout(timer);
      cleanup();
      reject(new Error(`Chrome exited early (${code}):\n${stderr}`));
    });
  });
}

async function launchChrome(chromeBin) {
  try {
    return await launchChromeOnce(chromeBin);
  } catch (err) {
    console.error(`Chrome launch attempt 1 failed (${err.message.split('\n')[0]}), retrying...`);
    return await launchChromeOnce(chromeBin);
  }
}

class CDPClient {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl);
    this.nextId = 1;
    this.pending = new Map();
    this.listeners = new Map();
    this.ready = new Promise((resolve, reject) => {
      this.ws.addEventListener('open', resolve, { once: true });
      this.ws.addEventListener('error', reject, { once: true });
    });
    this.ws.addEventListener('message', ev => {
      const msg = JSON.parse(ev.data);
      if (msg.id) {
        const p = this.pending.get(msg.id);
        if (p) {
          this.pending.delete(msg.id);
          if (msg.error) p.reject(new Error(`${msg.error.message} (${msg.error.code})`));
          else p.resolve(msg.result);
        }
      } else if (msg.method) {
        const key = `${msg.sessionId || ''}:${msg.method}`;
        for (const fn of this.listeners.get(key) || []) fn(msg.params);
      }
    });
  }
  send(method, params = {}, sessionId = undefined) {
    const id = this.nextId++;
    const payload = { id, method, params };
    if (sessionId) payload.sessionId = sessionId;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify(payload));
    });
  }
  on(method, fn, sessionId = '') {
    const key = `${sessionId}:${method}`;
    if (!this.listeners.has(key)) this.listeners.set(key, []);
    this.listeners.get(key).push(fn);
  }
  close() {
    this.ws.close();
  }
}

const sleep = ms => new Promise(r => setTimeout(r, ms));

async function measureCity(cdp, server, baseUrl, city) {
  const slug = city.slug;
  const files = new Map();
  const errors = [];
  let inFlightLocal = 0;
  let lastLocalActivity = Date.now();
  let mapInteractiveAt = null;
  let mapReadySnapshot = null;
  const localRequests = new Map();
  const cdnBytes = { total: 0, requests: [] };

  const recorder = {
    errors,
    onResponse({ path: p, rawBytes, gzipBytes }) {
      const prev = files.get(p);
      if (!prev) {
        files.set(p, { path: p, rawBytes, gzipBytes, count: 1 });
      } else {
        prev.rawBytes += rawBytes;
        prev.gzipBytes += gzipBytes;
        prev.count += 1;
      }
      lastLocalActivity = Date.now();
    },
  };
  server.setRecorder(recorder);

  const { targetId } = await cdp.send('Target.createTarget', { url: 'about:blank' });
  const { sessionId } = await cdp.send('Target.attachToTarget', { targetId, flatten: true });

  await cdp.send('Network.enable', {}, sessionId);
  await cdp.send('Network.setCacheDisabled', { cacheDisabled: true }, sessionId);
  await cdp.send('Page.enable', {}, sessionId);
  await cdp.send('Runtime.enable', {}, sessionId);
  await cdp.send('Fetch.enable', {
    patterns: [
      { urlPattern: 'https://www.googletagmanager.com/*' },
      { urlPattern: 'https://www.google-analytics.com/*' },
      { urlPattern: 'https://fonts.googleapis.com/*' },
      { urlPattern: 'https://fonts.gstatic.com/*' },
    ],
  }, sessionId);

  cdp.on('Fetch.requestPaused', async params => {
    const url = params.request.url;
    const isCss = url.includes('fonts.googleapis.com');
    try {
      await cdp.send('Fetch.fulfillRequest', {
        requestId: params.requestId,
        responseCode: 200,
        responseHeaders: [{ name: 'Content-Type', value: isCss ? 'text/css' : 'application/javascript' }],
        body: Buffer.from('').toString('base64'),
      }, sessionId);
    } catch { /* target may have closed */ }
  }, sessionId);

  cdp.on('Network.requestWillBeSent', params => {
    const url = params.request.url;
    if (url.startsWith(baseUrl)) {
      inFlightLocal++;
      lastLocalActivity = Date.now();
      localRequests.set(params.requestId, url);
    } else if (url.startsWith('https://cdnjs.cloudflare.com/')) {
      localRequests.set(params.requestId, url);
    }
  }, sessionId);

  cdp.on('Network.loadingFinished', params => {
    const url = localRequests.get(params.requestId);
    if (!url) return;
    if (url.startsWith(baseUrl)) {
      inFlightLocal = Math.max(0, inFlightLocal - 1);
      lastLocalActivity = Date.now();
    } else if (url.startsWith('https://cdnjs.cloudflare.com/')) {
      cdnBytes.total += params.encodedDataLength || 0;
      cdnBytes.requests.push({ url, encodedDataLength: params.encodedDataLength || 0 });
    }
  }, sessionId);

  cdp.on('Network.loadingFailed', params => {
    const url = localRequests.get(params.requestId);
    if (url && url.startsWith(baseUrl)) {
      inFlightLocal = Math.max(0, inFlightLocal - 1);
      errors.push(`Network failed: ${url} (${params.errorText})`);
    }
  }, sessionId);

  cdp.on('Network.responseReceived', params => {
    const url = params.response.url;
    if (url.startsWith(baseUrl) && params.response.status >= 400 && !url.endsWith('/favicon.ico')) {
      errors.push(`HTTP ${params.response.status}: ${url}`);
    }
  }, sessionId);

  cdp.on('Runtime.exceptionThrown', params => {
    const desc = params.exceptionDetails?.exception?.description || params.exceptionDetails?.text || 'Runtime exception';
    errors.push(`JS exception: ${desc}`);
  }, sessionId);

  const startedAt = Date.now();
  await cdp.send('Page.navigate', { url: `${baseUrl}/${slug}/` }, sessionId);

  // Poll until map is rendered & interactive
  const interactiveDeadline = Date.now() + 30000;
  while (Date.now() < interactiveDeadline) {
    const res = await cdp.send('Runtime.evaluate', {
      expression: `(() => {
        const load = document.querySelector('#load');
        const map = document.querySelector('#map');
        const title = document.querySelector('#title');
        const canvas = map && map.querySelector('.leaflet-pane canvas, .leaflet-pane svg');
        const zoom = map && map.querySelector('.leaflet-control-zoom');
        const hasDims = canvas && canvas.width > 0 && canvas.height > 0;
        const ok = !load && Boolean(title && title.textContent.trim()) && Boolean(zoom) && (Boolean(hasDims) || Boolean(map && map.querySelector('.leaflet-pane svg path')));
        return { ok, err: load && load.textContent ? load.textContent : null };
      })()`,
      returnByValue: true,
    }, sessionId);
    const val = res.result?.value;
    if (val?.ok) {
      mapInteractiveAt = Date.now() - startedAt;
      const list = [...files.values()];
      mapReadySnapshot = {
        gzipBytes: list.reduce((a, f) => a + f.gzipBytes, 0),
        rawBytes: list.reduce((a, f) => a + f.rawBytes, 0),
        requestCount: list.reduce((a, f) => a + f.count, 0),
        files: list.map(f => ({ ...f })),
      };
      break;
    }
    await sleep(40);
  }
  if (!mapReadySnapshot) {
    await cdp.send('Target.closeTarget', { targetId });
    throw new Error(`Timed out waiting for ${slug} map to become interactive. Errors: ${errors.join('; ')}`);
  }

  // Wait for eager startup fetches to settle (500ms with 0 local in-flight)
  const settleDeadline = Date.now() + 15000;
  while (Date.now() < settleDeadline) {
    if (inFlightLocal === 0 && Date.now() - lastLocalActivity >= 500) break;
    await sleep(50);
  }

  const allFiles = [...files.values()].sort((a, b) => b.gzipBytes - a.gzipBytes);
  const startupGzipBytes = allFiles.reduce((a, f) => a + f.gzipBytes, 0);
  const startupRawBytes = allFiles.reduce((a, f) => a + f.rawBytes, 0);
  const requestCount = allFiles.reduce((a, f) => a + f.count, 0);

  await cdp.send('Target.closeTarget', { targetId });
  server.setRecorder(null);

  if (errors.length) {
    throw new Error(`Errors while loading ${slug}: ${errors.join('; ')}`);
  }

  return {
    slug,
    name: city.name,
    country: city.country,
    units: city.units,
    mapReadyMs: mapInteractiveAt,
    mapReadyGzipBytes: mapReadySnapshot.gzipBytes,
    mapReadyRawBytes: mapReadySnapshot.rawBytes,
    startupGzipBytes,
    startupRawBytes,
    requestCount,
    cdnBytes: cdnBytes.total,
    largestFile: allFiles[0] ? { path: allFiles[0].path, gzipBytes: allFiles[0].gzipBytes, rawBytes: allFiles[0].rawBytes } : null,
    files: allFiles,
  };
}

function formatKb(bytes) {
  return (bytes / 1024).toFixed(1);
}

function renderMarkdown(rows, baselineMap, args) {
  const hasBase = Boolean(baselineMap);
  const lines = [];
  lines.push('# City Payload Baseline & Transfer Report');
  lines.push('');
  lines.push(`Measured against \`${args.site}\` using headless Chrome + gzip (level 6) HTTP responses, cache disabled.`);
  lines.push('Each city is measured at two points: **Map-Ready** (compressed same-origin bytes received by the moment `#load` clears and Leaflet draws the choropleth) and **Startup Total** (all eager same-origin requests until initial network idle).');
  lines.push('');
  if (hasBase) {
    lines.push('| City | Units | Reqs | Map-Ready (KB gz) | Startup Total (KB gz) | Baseline Startup (KB gz) | Startup Delta | Largest Startup File |');
    lines.push('| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |');
  } else {
    lines.push('| City | Units | Reqs | Map-Ready (KB gz) | Startup Total (KB gz) | Startup Raw (KB) | Largest File (KB gz) |');
    lines.push('| --- | ---: | ---: | ---: | ---: | ---: | --- |');
  }
  for (const r of rows) {
    const top = r.largestFile ? `\`${r.largestFile.path}\` (${formatKb(r.largestFile.gzipBytes)} KB)` : '—';
    if (hasBase) {
      const b = baselineMap.get(r.slug);
      const bGz = b ? b.startupGzipBytes : null;
      const delta = bGz ? (((r.startupGzipBytes - bGz) / bGz) * 100).toFixed(1) + '%' : '—';
      lines.push(`| ${r.slug} | ${r.units} | ${r.requestCount} | ${formatKb(r.mapReadyGzipBytes)} | ${formatKb(r.startupGzipBytes)} | ${bGz ? formatKb(bGz) : '—'} | ${delta} | ${top} |`);
    } else {
      lines.push(`| ${r.slug} | ${r.units} | ${r.requestCount} | ${formatKb(r.mapReadyGzipBytes)} | ${formatKb(r.startupGzipBytes)} | ${formatKb(r.startupRawBytes)} | ${top} |`);
    }
  }
  return lines.join('\n') + '\n';
}

async function main() {
  const args = parseArgs(process.argv);
  const siteDir = path.resolve(args.site);
  const citiesJson = JSON.parse(fs.readFileSync(path.join(siteDir, 'cities.json'), 'utf8'));
  let cities = citiesJson.cities.slice().sort((a, b) => a.slug.localeCompare(b.slug));
  if (args.cities) {
    const wanted = new Set(args.cities);
    cities = cities.filter(c => wanted.has(c.slug));
  }

  const chromeBin = findChrome();
  const server = await startStaticServer(siteDir);
  const baseUrl = `http://127.0.0.1:${server.port}`;
  const { proc, wsUrl } = await launchChrome(chromeBin);
  const cdp = new CDPClient(wsUrl);
  await cdp.ready;

  const results = [];
  try {
    for (const city of cities) {
      const r = await measureCity(cdp, server, baseUrl, city);
      results.push(r);
      console.error(`${r.slug.padEnd(14)} mapReady=${formatKb(r.mapReadyGzipBytes).padStart(7)} KB gz  startup=${formatKb(r.startupGzipBytes).padStart(7)} KB gz  reqs=${r.requestCount}`);
    }
  } finally {
    cdp.close();
    proc.kill('SIGTERM');
    await server.close();
  }

  results.sort((a, b) => b.startupGzipBytes - a.startupGzipBytes);

  let baselineMap = null;
  let heaviestBaseline = null;
  if (args.baseline) {
    const baseData = JSON.parse(fs.readFileSync(args.baseline, 'utf8'));
    baselineMap = new Map(baseData.cities.map(c => [c.slug, c]));
    heaviestBaseline = baseData.cities.slice().sort((a, b) => b.startupGzipBytes - a.startupGzipBytes)[0];
  }

  const md = renderMarkdown(results, baselineMap, args);
  const report = {
    generatedAt: new Date().toISOString(),
    siteDir: args.site,
    citiesCount: results.length,
    heaviestStartup: results[0] ? { slug: results[0].slug, startupGzipBytes: results[0].startupGzipBytes } : null,
    heaviestMapReady: results.slice().sort((a, b) => b.mapReadyGzipBytes - a.mapReadyGzipBytes)[0]?.slug || null,
    cities: results,
  };

  if (args.jsonOut) {
    fs.mkdirSync(path.dirname(args.jsonOut), { recursive: true });
    fs.writeFileSync(args.jsonOut, JSON.stringify(report, null, 2) + '\n');
  }
  if (args.mdOut) {
    fs.mkdirSync(path.dirname(args.mdOut), { recursive: true });
    fs.writeFileSync(args.mdOut, md);
  }
  if (!args.mdOut) process.stdout.write(md);

  // Enforce targets if requested
  if (args.maxBytes != null) {
    const offenders = results.filter(r => r.mapReadyGzipBytes > args.maxBytes || r.startupGzipBytes > args.maxBytes);
    if (offenders.length) {
      const list = offenders.map(r => `${r.slug} (mapReady=${r.mapReadyGzipBytes}, startup=${r.startupGzipBytes})`).join(', ');
      throw new Error(`Payload size ceiling ${args.maxBytes} bytes exceeded by: ${list}`);
    }
  }
  if (args.minHeaviestReduction != null) {
    if (!heaviestBaseline) throw new Error('--min-heaviest-reduction requires --baseline');
    const after = results.find(r => r.slug === heaviestBaseline.slug);
    if (!after) throw new Error(`Heaviest baseline city ${heaviestBaseline.slug} missing from results`);
    const startupDropPct = ((heaviestBaseline.startupGzipBytes - after.startupGzipBytes) / heaviestBaseline.startupGzipBytes) * 100;
    const mapReadyDropPct = ((heaviestBaseline.mapReadyGzipBytes - after.mapReadyGzipBytes) / heaviestBaseline.mapReadyGzipBytes) * 100;
    console.error(`Heaviest baseline city (${heaviestBaseline.slug}): startup drop ${startupDropPct.toFixed(1)}%, mapReady drop ${mapReadyDropPct.toFixed(1)}% (target >= ${args.minHeaviestReduction}%)`);
    if (startupDropPct < args.minHeaviestReduction || mapReadyDropPct < args.minHeaviestReduction) {
      throw new Error(`Heaviest city ${heaviestBaseline.slug} reduction below ${args.minHeaviestReduction}%`);
    }
  }
}

main().catch(err => {
  console.error(err);
  process.exit(1);
});
