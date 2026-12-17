/* Shared interactive components and statistics helpers for city atlas pages (world cities and Ankara).
   All UI text comes from I18n ('atlas' + 'common' namespaces) and re-renders cleanly on 'atlas-lang'. */
(() => {
  const I = window.I18n, $ = (s, r = document) => r.querySelector(s);
  const track = (name, params) => window.AtlasBoot?.analytics?.track?.(name, params);
  const clip = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  let hasInteracted = false;

  // The selected panel can also change via map clicks and keyboard shortcuts.
  const tabs = [...document.querySelectorAll('.tabs [data-tab]')];
  let lastTab = tabs.find(b => b.classList.contains('on'))?.dataset.tab || null;
  function syncTabs() {
    let activeTab = null;
    for (const button of tabs) {
      const selected = button.classList.contains('on');
      if (selected) activeTab = button.dataset.tab;
      button.tabIndex = selected ? 0 : -1;
      button.setAttribute('aria-selected', String(selected));
    }
    if (activeTab && activeTab !== lastTab) {
      lastTab = activeTab;
      if (hasInteracted) track('tab_view', { tab: activeTab });
    }
  }
  const observer = new MutationObserver(syncTabs);
  for (const button of tabs) {
    const panel = document.getElementById(button.dataset.tab);
    button.id = 'tab-' + panel.id;
    button.setAttribute('role', 'tab');
    button.setAttribute('aria-controls', panel.id);
    panel.setAttribute('role', 'tabpanel');
    panel.setAttribute('aria-labelledby', button.id);
    panel.tabIndex = 0;
    observer.observe(button, { attributes: true, attributeFilter: ['class'] });
    button.addEventListener('keydown', e => {
      const step = I.dir === 'rtl' ? -1 : 1;
      const index = tabs.indexOf(button);
      const next = { ArrowLeft: index - step, ArrowRight: index + step, Home: 0, End: tabs.length - 1 }[e.key];
      if (next == null) return;
      e.preventDefault();
      const target = tabs[(next + tabs.length) % tabs.length];
      target.click();
      target.focus();
    });
  }
  syncTabs();

  function containFocus(dialog) {
    dialog.addEventListener('keydown', e => {
      if (e.key !== 'Tab') return;
      const items = dialog.querySelectorAll('input,button:not([tabindex="-1"])');
      const first = items[0], last = items[items.length - 1];
      if (document.activeElement === (e.shiftKey ? first : last)) {
        e.preventDefault();
        (e.shiftKey ? last : first).focus();
      }
    });
  }

  /* ---------- distribution sparkline in legend ---------- */
  function legendHistogram({ values, selected, colorFn, log = false, div = null }) {
    const clean = values.filter(v => v != null && isFinite(v) && (!log || v > 0));
    if (clean.length < 5) return '';
    const sorted = clean.slice().sort((a, b) => a - b);
    const tx = v => (log ? Math.log10(v) : v);
    let lo, hi;
    if (div) {
      lo = div[0]; hi = div[1];
    } else {
      const p02 = sorted[Math.floor(sorted.length * 0.01)];
      const p98 = sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * 0.97))];
      lo = tx(p02); hi = tx(p98);
      if (hi <= lo) { lo = tx(sorted[0]); hi = tx(sorted[sorted.length - 1]); }
      if (hi <= lo) return '';
    }
    const BINS = 18, counts = new Array(BINS).fill(0);
    for (const v of clean) {
      const t = clip((tx(v) - lo) / (hi - lo), 0, 0.9999);
      counts[Math.floor(t * BINS)]++;
    }
    const maxC = Math.max(...counts, 1), W = 240, H = 28, bw = W / BINS;
    let bars = '';
    for (let i = 0; i < BINS; i++) {
      const midT = lo + ((i + 0.5) / BINS) * (hi - lo);
      const midV = log ? 10 ** midT : midT;
      const col = colorFn(midV) || 'var(--data)';
      const h = counts[i] ? Math.max(2, (counts[i] / maxC) * (H - 4)) : 0;
      bars += `<rect x="${(i * bw + 0.8).toFixed(1)}" y="${(H - h).toFixed(1)}" width="${Math.max(1, bw - 1.6).toFixed(1)}" height="${h.toFixed(1)}" rx="1.5" fill="${col}" opacity="0.88"/>`;
    }
    let marker = '';
    if (selected != null && isFinite(selected) && (!log || selected > 0)) {
      const mx = clip((tx(selected) - lo) / (hi - lo), 0, 1) * W;
      marker = `<line x1="${mx.toFixed(1)}" x2="${mx.toFixed(1)}" y1="0" y2="${H}" stroke="var(--ink)" stroke-width="1.5"/>`
        + `<circle cx="${mx.toFixed(1)}" cy="3.5" r="3" fill="var(--ink)" stroke="var(--bg)" stroke-width="1"/>`;
    }
    return `<svg class="hist" viewBox="0 0 ${W} ${H}" aria-hidden="true">${bars}${marker}</svg>`;
  }

  /* ---------- category quick-filter chips ---------- */
  function mountCategoryChips({ host, getGroups, getActiveGroup, onPick }) {
    function render() {
      const cur = getActiveGroup(), groups = getGroups();
      host.innerHTML = `<button type="button" data-grp="" aria-pressed="${!cur}">${I.esc(I.t('atlas.cat.all'))}</button>`
        + groups.map(g => `<button type="button" data-grp="${I.esc(g.id)}" aria-pressed="${cur === g.id}">${I.esc(g.label)}</button>`).join('');
    }
    host.onclick = e => {
      const b = e.target.closest('button[data-grp]');
      if (b) {
        track('layer_category_filter', { category: b.dataset.grp || 'all' });
        onPick(b.dataset.grp);
      }
    };
    render();
    return { render };
  }

  /* ---------- first-visit onboarding banner ---------- */
  function mountOnboarding(host) {
    if (!host || AtlasBoot.get('atlas-onboard') === '1') { if (host) host.hidden = true; return { render() {} }; }
    function render() {
      if (AtlasBoot.get('atlas-onboard') === '1') { host.hidden = true; return; }
      host.hidden = false;
      host.className = 'onboard v2only';
      host.innerHTML = `<div class="onboard-head"><span>${I.esc(I.t('atlas.onboard.title'))}</span><button type="button" class="onboard-close" aria-label="${I.esc(I.t('common.close'))}">×</button></div>`
        + `<ol><li>${I.th('atlas.onboard.1')}</li><li>${I.th('atlas.onboard.2')}</li><li>${I.th('atlas.onboard.3')}</li></ol>`;
      host.querySelector('.onboard-close').onclick = () => {
        AtlasBoot.put('atlas-onboard', '1');
        host.hidden = true;
        track('onboarding_dismiss', {});
      };
    }
    render();
    addEventListener('atlas-lang', render);
    return { render };
  }

  /* ---------- command palette (/, Ctrl+K, Cmd+K) ---------- */
  function mountCommandPalette({ trigger, getGroups, onSelect }) {
    const back = document.createElement('div');
    back.className = 'modal-back'; back.hidden = true;
    back.innerHTML = `<div class="cmdk" role="dialog" aria-modal="true"><div class="cmdk-in"><svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" style="color:var(--mute);flex:none"><circle cx="7" cy="7" r="4.8" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M10.6 10.6L14 14" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg><input type="search" autocomplete="off" spellcheck="false"><button type="button" class="onboard-close" aria-label="Close">×</button></div><div class="cmdk-list" role="listbox"></div><div class="cmdk-foot"><span><kbd>↑</kbd><kbd>↓</kbd> ${I.esc(I.t('atlas.cmdk.nav'))}</span><span><kbd>↵</kbd> ${I.esc(I.t('atlas.cmdk.open'))}</span><span><kbd>Esc</kbd> ${I.esc(I.t('common.close'))}</span></div></div>`;
    document.body.append(back);
    const dlg = back.firstElementChild, inp = $('input', dlg), list = $('.cmdk-list', dlg), cls = $('.onboard-close', dlg), foot = $('.cmdk-foot', dlg);
    let idx = 0, flat = [], lastFocus = null;
    containFocus(dlg);
    list.id = 'atlas-search-options';
    inp.setAttribute('role', 'combobox');
    inp.setAttribute('aria-controls', list.id);
    inp.setAttribute('aria-expanded', 'true');
    inp.setAttribute('aria-autocomplete', 'list');

    const labels = () => {
      dlg.setAttribute('aria-label', I.t('atlas.cmdk.title'));
      inp.placeholder = I.t('atlas.cmdk.placeholder');
      inp.setAttribute('aria-label', I.t('atlas.cmdk.title'));
      cls.setAttribute('aria-label', I.t('common.close'));
      foot.innerHTML = `<span><kbd>↑</kbd><kbd>↓</kbd> ${I.esc(I.t('atlas.cmdk.nav'))}</span><span><kbd>↵</kbd> ${I.esc(I.t('atlas.cmdk.open'))}</span><span><kbd>Esc</kbd> ${I.esc(I.t('common.close'))}</span>`;
      if (trigger) {
        const sp = trigger.querySelector('span');
        if (sp) sp.textContent = I.t('atlas.search.short');
        trigger.setAttribute('aria-label', I.t('atlas.cmdk.title'));
      }
    };

    function renderList() {
      const q = I.fold(inp.value.trim());
      const groups = getGroups();
      flat = [];
      let html = '';
      for (const g of groups) {
        const matches = q
          ? g.items.filter(it => I.fold(it.search || (it.label + ' ' + (it.meta || ''))).includes(q)).slice(0, g.limit || 12)
          : g.items.slice(0, g.defaultLimit || 6);
        if (!matches.length) continue;
        html += `<div class="cmdk-grp">${I.esc(g.title)}</div>`;
        for (const it of matches) {
          const i = flat.length;
          flat.push(it);
          html += `<button type="button" class="cmdk-item" role="option" tabindex="-1" id="atlas-option-${i}" data-i="${i}" aria-selected="${i === idx}"><span>${I.esc(it.label)}</span><span class="meta">${I.esc(it.meta || '')}</span></button>`;
        }
      }
      if (!flat.length) html = `<p class="cmdk-empty">${I.esc(I.t('atlas.cmdk.none'))}</p>`;
      list.innerHTML = html;
      idx = Math.min(idx, Math.max(0, flat.length - 1));
      mark();
    }

    function mark() {
      if (flat.length) inp.setAttribute('aria-activedescendant', 'atlas-option-' + idx);
      else inp.removeAttribute('aria-activedescendant');
      list.querySelectorAll('.cmdk-item').forEach((el, i) => {
        el.setAttribute('aria-selected', String(i === idx));
        if (i === idx) el.scrollIntoView({ block: 'nearest' });
      });
    }

    function open(trig = 'shortcut') {
      lastFocus = document.activeElement;
      labels(); inp.value = ''; idx = 0; back.hidden = false;
      renderList(); inp.focus({ preventScroll: true });
      track('command_palette_open', { trigger: trig });
    }
    function close() {
      if (back.hidden) return;
      back.hidden = true;
      if (lastFocus && typeof lastFocus.focus === 'function') lastFocus.focus();
    }

    inp.oninput = () => { idx = 0; renderList(); };
    inp.onkeydown = e => {
      if (e.key === 'ArrowDown') { e.preventDefault(); if (flat.length) { idx = (idx + 1) % flat.length; mark(); } }
      else if (e.key === 'ArrowUp') { e.preventDefault(); if (flat.length) { idx = (idx - 1 + flat.length) % flat.length; mark(); } }
      else if (e.key === 'Enter') {
        e.preventDefault();
        const it = flat[idx];
        close();
        if (it) {
          track('command_palette_select', { item_type: it.type || (it.layer ? 'layer' : 'unit'), item_id: it.id || it.slug || it.layer });
          onSelect(it);
        }
      }
      else if (e.key === 'Escape') { e.preventDefault(); close(); }
    };
    dlg.onkeydown = e => { if (e.key === 'Enter' && e.target.closest('.cmdk-item')) { e.preventDefault(); e.target.closest('.cmdk-item').click(); } };
    list.onclick = e => {
      const b = e.target.closest('.cmdk-item');
      if (!b) return;
      const it = flat[+b.dataset.i];
      if (it) {
        close();
        track('command_palette_select', { item_type: it.type || (it.layer ? 'layer' : 'unit'), item_id: it.id || it.slug || it.layer });
        onSelect(it);
      }
    };
    cls.onclick = close;
    back.onpointerdown = e => { if (e.target === back) close(); };
    if (trigger) trigger.onclick = () => open('button');
    document.addEventListener('keydown', e => {
      if (back.hidden && document.querySelector('.modal-back:not([hidden]), .lang.open')) return;
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); back.hidden ? open('shortcut') : close(); return; }
      if (!back.hidden && e.key === 'Escape') { e.preventDefault(); close(); return; }
      if (back.hidden && e.key === '/' && !e.metaKey && !e.ctrlKey && !e.altKey) {
        const tag = document.activeElement?.tagName;
        if (tag !== 'INPUT' && tag !== 'TEXTAREA' && tag !== 'SELECT' && !document.activeElement?.isContentEditable) {
          e.preventDefault(); open('shortcut');
        }
      }
    });
    addEventListener('atlas-lang', labels);
    labels();
    return { open, close };
  }

  /* ---------- keyboard shortcuts & help dialog ---------- */
  function mountShortcuts({ btn, rows, onAction }) {
    const back = document.createElement('div');
    back.className = 'modal-back'; back.hidden = true;
    back.innerHTML = `<div class="kbd-dialog" role="dialog" aria-modal="true"><div class="kbd-dialog-h"><h3 style="margin:0;font-size:16px"></h3><button type="button" class="onboard-close">×</button></div><table class="kbd-table"><tbody></tbody></table></div>`;
    document.body.append(back);
    const dlg = back.firstElementChild, ttl = $('h3', dlg), tbody = $('tbody', dlg), cls = $('.onboard-close', dlg);

    const render = () => {
      dlg.setAttribute('aria-label', I.t('atlas.kbd.title'));
      ttl.textContent = I.t('atlas.kbd.title');
      cls.setAttribute('aria-label', I.t('common.close'));
      if (btn) { btn.setAttribute('aria-label', I.t('atlas.kbd.title')); btn.title = I.t('atlas.kbd.title'); }
      tbody.innerHTML = rows().map(([key, label]) => `<tr><td>${I.esc(label)}</td><td>${key.split(' ').map(k => `<kbd>${I.esc(k)}</kbd>`).join(' ')}</td></tr>`).join('');
    };
    containFocus(dlg);
    let previous;
    const open = (trig = 'shortcut') => {
      previous = document.activeElement; render(); back.hidden = false; cls.focus();
      track('shortcuts_help_open', { trigger: trig });
    };
    const close = () => { back.hidden = true; previous?.focus(); };
    cls.onclick = close;
    back.onpointerdown = e => { if (e.target === back) close(); };
    if (btn) btn.onclick = () => open('button');
    document.addEventListener('keydown', e => {
      if (!back.hidden && e.key === 'Escape') { e.preventDefault(); close(); return; }
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.defaultPrevented || document.querySelector('.modal-back:not([hidden]), .lang.open')) return;
      const tag = document.activeElement?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || document.activeElement?.isContentEditable) return;
      if (e.key === '?') { e.preventDefault(); open('shortcut'); return; }
      if (onAction(e.key)) { e.preventDefault(); track('keyboard_shortcut', { shortcut_key: e.key.toLowerCase() }); }
    });
    addEventListener('atlas-lang', render);
    render();
    return { open, close };
  }

  /* ---------- share deep link button ---------- */
  function shareButton(btn, getUrl) {
    if (!btn) return;
    btn.onclick = async () => {
      const { layer, id } = readUrl();
      track('share_link_copy', { layer_id: layer || 'density', unit_id: id });
      const url = getUrl ? getUrl() : location.href;
      try { await navigator.clipboard.writeText(url); } catch (e) {
        const ta = document.createElement('textarea'); ta.value = url; document.body.append(ta); ta.select();
        try { document.execCommand('copy'); } catch (_) { } ta.remove();
      }
      const prev = btn.textContent;
      btn.classList.add('ok');
      btn.textContent = I.t('atlas.action.copied');
      setTimeout(() => { btn.classList.remove('ok'); btn.textContent = prev; }, 1600);
    };
  }

  /* ---------- statistics & scatter SVG ---------- */
  function rankArr(a) {
    const o = a.map((v, i) => [v, i]).sort((x, y) => x[0] - y[0]);
    const r = new Array(a.length);
    for (let i = 0; i < o.length;) {
      let j = i; while (j + 1 < o.length && o[j + 1][0] === o[i][0]) j++;
      for (let k = i; k <= j; k++) r[o[k][1]] = (i + j) / 2;
      i = j + 1;
    }
    return r;
  }
  function pearson(x, y) {
    const n = x.length; if (n < 3) return null;
    const mx = x.reduce((a, b) => a + b) / n, my = y.reduce((a, b) => a + b) / n;
    let sxy = 0, sxx = 0, syy = 0;
    for (let i = 0; i < n; i++) { const a = x[i] - mx, b = y[i] - my; sxy += a * b; sxx += a * a; syy += b * b; }
    return sxx && syy ? sxy / Math.sqrt(sxx * syy) : null;
  }
  function wmean(rows, vf, wf) {
    let s = 0, w = 0;
    for (const p of rows) {
      const v = vf(p), ww = wf(p);
      if (v != null && isFinite(v) && ww > 0) { s += v * ww; w += ww; }
    }
    return w ? s / w : null;
  }

  function scatterSVG({ pts, xLabel, yLabel, xFmt, yFmt, logx, logy, sizeByPop, getPop, getGroupColor, getTitle, selectedId }) {
    const W = 380, H = 330, L = 52, R = 10, T = 10, B = 34;
    const tx = v => (logx ? Math.log10(v) : v), ty = v => (logy ? Math.log10(v) : v);
    const xs = pts.map(p => tx(p[0])), ys = pts.map(p => ty(p[1]));
    const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    const sx = v => L + (x1 > x0 ? (v - x0) / (x1 - x0) : 0.5) * (W - L - R);
    const sy = v => T + (1 - (y1 > y0 ? (v - y0) / (y1 - y0) : 0.5)) * (H - T - B);
    const pm = Math.max(...pts.map(p => getPop(p[2]) || 0), 1);
    const inv = (v, lg) => (lg ? 10 ** v : v);
    let g = '';
    for (const k of [0, 0.5, 1]) {
      const vx = x0 + k * (x1 - x0), vy = y0 + k * (y1 - y0);
      g += `<line x1="${sx(vx)}" x2="${sx(vx)}" y1="${T}" y2="${H - B}" stroke="var(--line)"/>`
        + `<text x="${sx(vx)}" y="${H - B + 14}" text-anchor="${k ? (k < 1 ? 'middle' : 'end') : 'start'}">${I.esc(xFmt(inv(vx, logx)))}</text>`;
      g += `<line x1="${L}" x2="${W - R}" y1="${sy(vy)}" y2="${sy(vy)}" stroke="var(--line)"/>`
        + `<text x="${L - 4}" y="${sy(vy) + 4}" text-anchor="end">${I.esc(yFmt(inv(vy, logy)))}</text>`;
    }
    const order = pts.map((_, i) => i).sort((a, b) => (getPop(pts[b][2]) || 0) - (getPop(pts[a][2]) || 0));
    for (const i of order) {
      const [a, b, p] = pts[i];
      const r = sizeByPop ? 2 + 7 * Math.sqrt((getPop(p) || 0) / pm) : 3.2;
      const on = p.id === selectedId;
      const col = getGroupColor ? getGroupColor(p) : 'var(--acc)';
      g += `<circle data-id="${I.esc(p.id)}" cx="${sx(xs[i]).toFixed(1)}" cy="${sy(ys[i]).toFixed(1)}" r="${on ? r + 3 : r}" fill="${col}" fill-opacity="${on ? 1 : 0.68}" stroke="${on ? 'var(--ink)' : 'var(--bg)'}" stroke-width="${on ? 2 : 0.6}"><title>${I.esc(getTitle(p, a, b))}</title></circle>`;
    }
    const logTag = I.t('atlas.explore.log_tag');
    g += `<text x="${(L + W - R) / 2}" y="${H - 2}" text-anchor="middle">${I.esc(xLabel)}${logx ? ' ' + I.esc(logTag) : ''} →</text>`;
    const r = pearson(xs, ys), rho = pearson(rankArr(xs), rankArr(ys));
    return {
      r, r2: r == null ? null : r * r, rho, n: pts.length,
      svg: `<svg class="sc" viewBox="0 0 ${W} ${H}" role="img" aria-label="${I.esc(yLabel)} / ${I.esc(xLabel)}">${g}</svg>`,
    };
  }

  /* ---------- downloads & URL state ---------- */
  let lastDownloadAt = 0;
  function download(name, text, type) {
    lastDownloadAt = Date.now();
    track('data_download', {
      format: /\.geojson$/i.test(name) || /geo/i.test(type) ? 'geojson' : 'csv',
      filename: name,
    });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([text], { type }));
    a.download = name; document.body.append(a); a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }
  function downloadCSV(name, objs) {
    const flat = (o, pre = '', out = {}) => {
      for (const [k, v] of Object.entries(o || {})) {
        const key = pre ? pre + '.' + k : k;
        if (v && typeof v === 'object' && !Array.isArray(v)) flat(v, key, out);
        else out[key] = Array.isArray(v) ? v.join('|') : v;
      }
      return out;
    };
    const rows = objs.map(o => flat(o));
    const cols = [...new Set(rows.flatMap(r => Object.keys(r)))];
    const q = v => (v == null ? '' : /[",\n]/.test(String(v)) ? '"' + String(v).replace(/"/g, '""') + '"' : String(v));
    download(name, '\ufeff' + [cols.join(','), ...rows.map(r => cols.map(c => q(r[c])).join(','))].join('\n'), 'text/csv;charset=utf-8');
  }
  function readUrl() {
    const q = new URLSearchParams(location.search);
    return { layer: q.get('layer'), sub: q.get('sub'), id: decodeURIComponent(location.hash.slice(1)) };
  }
  let seenInitUnit = false, lastUnit = null, lastLayerKey = null;
  function syncUrl({ layer, sub, id }) {
    if (id !== undefined) {
      if (!seenInitUnit) {
        seenInitUnit = true;
        lastUnit = id;
      } else if (id && id !== lastUnit) {
        lastUnit = id;
        track('unit_select', { unit_id: id });
      }
    }
    if (layer !== undefined) {
      const key = (layer || '') + '|' + (sub || '');
      if (!hasInteracted && lastLayerKey === null) {
        lastLayerKey = key;
      } else if (key !== lastLayerKey) {
        lastLayerKey = key;
        track('layer_change', { layer_id: layer, sublayer_id: sub || '' });
      }
    }
    const u = new URL(location.href);
    if (layer !== undefined) { if (layer) u.searchParams.set('layer', layer); else u.searchParams.delete('layer'); }
    if (sub !== undefined) { if (sub) u.searchParams.set('sub', sub); else u.searchParams.delete('sub'); }
    if (id !== undefined) u.hash = id ? '#' + encodeURIComponent(id) : '';
    history.replaceState(history.state, '', u);
  }

  // Both builders record the facts they selected for the English narrative.
  // Keep raw names and values until the visitor's locale is known.
  function storyText(p, context) {
    const unit = (v, name) => I.unit(v, name, Number.isInteger(v) ? 0 : 1);
    const sentences = p.story.map(([key, values = {}]) => {
      const args = { ...values };
      if (key === 'local') {
        const [field, label, format] = context.fields.find(([k]) => k === args.field);
        args.label = context.localLabel(field, label);
        for (const k of ['value', 'average']) args[k] = context.fmtVal(format, args[k], false);
      }
      if (args.station !== undefined && !args.station) args.station = I.t('atlas.prof.unnamed');
      if (args.kind) args.kind = context.kindOf(args.kind);
      if (args.density != null) args.density = I.perKm2(args.density);
      if (args.area != null) args.area = key === 'small' ? I.km2(args.area, 1) : I.m2(args.area, key === 'bare' ? 1 : 0);
      if (args.height != null) args.height = unit(args.height, 'meter');
      if (args.km != null) args.km = unit(args.km, 'kilometer');
      if (args.time != null) args.time = I.mins(args.time);
      if (args.temp != null) args.temp = I.temp(args.temp, 1);
      for (const k of ['share', 'median', 'cover', 'average']) {
        if (typeof args[k] === 'number') args[k] = I.pct(args[k], Number.isInteger(args[k]) ? 0 : 1);
      }
      return I.t('story.' + key, args);
    });
    return sentences.join(['ja', 'zh-Hans', 'zh-Hant'].includes(I.lang) ? '' : ' ');
  }

  function description(p, context) {
    if (I.lang === 'en' && p.desc) return p.desc;
    if (p.story?.length && I.has('story.people')) return storyText(p, context);
    // Older cached data may lack the structured facts.
    const pop = p.pop, rail = p.m?.rail800;
    const sentences = [];
    if (Number.isFinite(p.area_km2)) {
      sentences.push(I.t(pop > 0 ? 'atlas.summary.people' : 'atlas.summary.area',
        { name: p.name, pop: I.n(pop), area: I.km2(p.area_km2) }));
    }
    if (pop > 0 && Number.isFinite(p.density))
      sentences.push(I.t('atlas.summary.density', { density: I.perKm2(p.density) }));
    if (pop > 0 && Number.isFinite(rail))
      sentences.push(I.t('atlas.summary.rail', { share: I.pct(rail) }));
    if (Number.isFinite(p.walk?.score))
      sentences.push(I.t('atlas.summary.walk', { score: I.n(p.walk.score) }));
    return sentences.join(' ');
  }

  if (typeof document.addEventListener === 'function') {
    const markInteract = () => { hasInteracted = true; };
    for (const ev of ['pointerdown', 'keydown', 'change', 'click']) {
      document.addEventListener(ev, markInteract, true);
    }

    document.addEventListener('change', e => {
      const t = e.target;
      if (!t || !t.id) return;
      if (t.id === 'city') {
        track('city_switch', { to_city: t.value, source: 'header_select' });
      } else if (t.id === 'trail' || t.id === 'tdist') {
        track('overlay_toggle', { overlay: t.id === 'trail' ? 'rail' : 'districts', enabled: t.checked });
      } else if ((t.id === 'sx' || t.id === 'sy' || t.id === 'lx' || t.id === 'ly' || t.id === 'sz') && t.closest('#explore')) {
        track('scatter_update', {
          x_metric: document.getElementById('sx')?.value,
          y_metric: document.getElementById('sy')?.value,
          log_x: Boolean(document.getElementById('lx')?.checked),
          log_y: Boolean(document.getElementById('ly')?.checked),
          size_by_pop: Boolean(document.getElementById('sz')?.checked),
        });
      } else if (t.id === 'rk' && t.closest('#explore')) {
        track('rank_metric_change', { metric_id: t.value });
      } else if (t.id === 'dm' && t.closest('#explore')) {
        track('group_metric_change', { metric_id: t.value });
      } else if ((t.id === 'ca' || t.id === 'cb') && t.closest('#compare')) {
        track('compare_select', {
          slot: t.id === 'ca' ? 'a' : 'b',
          unit_id: t.value,
          complete: Boolean(document.getElementById('ca')?.value && document.getElementById('cb')?.value),
        });
      }
    });

    document.addEventListener('click', e => {
      const t = e.target;
      if (!t || typeof t.closest !== 'function') return;
      const xvBtn = t.closest('#explore .sub button[data-xv]');
      if (xvBtn) { track('explore_subview', { subview: xvBtn.dataset.xv }); return; }
      if (t.closest('#explore #paint')) {
        track('rank_show_on_map', { metric_id: document.getElementById('rk')?.value });
        return;
      }
      const dlBtn = t.closest('#explore #dcsv, #explore #dgeo');
      if (dlBtn) {
        const isCsv = dlBtn.id === 'dcsv';
        setTimeout(() => {
          if (Date.now() - lastDownloadAt > 100) {
            track('data_download', {
              format: isCsv ? 'csv' : 'geojson',
              filename: location.pathname.replace(/\/+$/, '').split('/').pop() + (isCsv ? '-atlas.csv' : '-atlas.geojson'),
            });
          }
        }, 0);
        return;
      }
      const cmpBtn = t.closest('#profile #toA, #profile #toB');
      if (cmpBtn) {
        track('compare_select', {
          slot: cmpBtn.id === 'toA' ? 'a' : 'b',
          unit_id: readUrl().id,
          complete: false,
        });
        return;
      }
      const twinLink = t.closest('#twins a[href]');
      if (twinLink) {
        try {
          const u = new URL(twinLink.href, location.href);
          const parts = u.pathname.split('/').filter(Boolean);
          const target_city = parts[parts.length - 1] || '';
          const target_unit = decodeURIComponent((u.hash || '').slice(1));
          track('twin_click', { target_city, target_unit });
        } catch (_) { }
        return;
      }
      const simLink = t.closest('.sim a[href^="#"]');
      if (simLink) {
        track('similar_unit_click', { target_unit: decodeURIComponent(simLink.getAttribute('href').slice(1)) });
        return;
      }
      const legBtn = t.closest('#legend .leg-toggle');
      if (legBtn) {
        track('legend_toggle', { expanded: legBtn.getAttribute('aria-expanded') !== 'true' });
      }
    });

    document.addEventListener('toggle', e => {
      const d = e.target;
      if (!d || d.tagName !== 'DETAILS' || !d.open || typeof d.closest !== 'function' || !d.closest('#profile')) return;
      const section = (d.classList.contains('el') || d.closest('#contests'))
        ? 'elections'
        : d.closest('.dir, .dir-box')
          ? 'directory'
          : 'profile_details';
      track('profile_section_expand', { section });
    }, true);
  }

  window.AtlasApp = {
    description,
    legendHistogram, mountCategoryChips, mountOnboarding, mountCommandPalette, mountShortcuts, shareButton,
    rankArr, pearson, wmean, scatterSVG, download, downloadCSV, readUrl, syncUrl,
  };
})();
