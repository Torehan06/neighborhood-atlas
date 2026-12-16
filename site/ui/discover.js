/* Discover experience for Neighborhood Atlas:
   Presents everyday questions, intuitive map lenses, plain-language narratives,
   curated insights, and approachable visual summaries while sharing AtlasMetrics
   with Advanced mode and never eagerly loading metrics.json on startup. */
(() => {
  const I = window.I18n;
  const M = window.AtlasMetrics;
  if (!I || !M) return;

  const esc = s => I.esc(s);
  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));

  const ICONS = {
    liveliness: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 12V7m4 5V4m4 8V6m4 6V2" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>',
    walkability: '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="9" cy="3" r="1.4" fill="currentColor"/><path d="M7.5 6l2 2.2-1.5 2.5 2 3.3M7.5 6L5.5 8.5m2 2.2L5 14" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    transit: '<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="3.5" y="2" width="9" height="10" rx="2" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M3.5 7.5h9M6 12l-1.5 2M10 12l1.5 2" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/><circle cx="6" cy="9.8" r=".8" fill="currentColor"/><circle cx="10" cy="9.8" r=".8" fill="currentColor"/></svg>',
    green: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 14V8m0 0c-3 0-5-2-5-4.5C5.5 3.5 8 5 8 8zm0 0c0-3 2.5-4.5 5-4.5 0 2.5-2 4.5-5 4.5z" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/></svg>',
    heat: '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="3" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M8 1.8v1.5M8 12.7v1.5M1.8 8h1.5M12.7 8h1.5M3.6 3.6l1.1 1.1M11.3 11.3l1.1 1.1M12.4 3.6l-1.1 1.1M4.7 11.3l-1.1 1.1" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>',
    everyday: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 6.5h10v6.5a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6.5zm-.5 0L4 3h8l1.5 3.5" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/></svg>',
    spark: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.5l1.6 4.4L14 7.5l-4.4 1.6L8 13.5l-1.6-4.4L2 7.5l4.4-1.6z" fill="currentColor"/></svg>',
  };

  let B = null;
  let bench = null;
  let lensEl = null;
  let legEl = null;
  let panelEl = null;
  let legCollapsed = false;
  let lastUnitId = null;

  function isDiscover() {
    return (document.documentElement.dataset.mode || 'discover') === 'discover';
  }

  function formatTraitParam(p) {
    const out = {};
    if (p.pctRaw != null) out.pct = I.pct(p.pctRaw);
    if (p.pctVal != null) out.pct = I.pct(Math.round(p.pctVal));
    if (p.score != null) out.score = I.n(p.score);
    if (p.heatAbs != null) out.delta = I.unit(p.heatAbs, 'celsius', 1);
    if (p.density != null) out.density = I.n(p.density);
    if (p.centreVal != null) out.dist = I.unit(p.centreVal, 'kilometer', 1);
    if (p.slopeVal != null) out.slope = I.pct(p.slopeVal, 1);
    if (p.label != null) out.label = p.label;
    if (p.val != null && B?.fmtVal) out.val = B.fmtVal(p.fmt, p.val, true);
    if (p.avg != null && B?.fmtVal) out.avg = B.fmtVal(p.fmt, p.avg, true);
    out.city = B.cityName();
    out.centre = B.centreName();
    return out;
  }

  function surpriseUnit() {
    const units = B.getUnits();
    const res = units.filter(u => M.read(B.slug, u).res);
    const pool = res.length > 1 ? res : units;
    const cur = B.getSelected();
    const candidates = pool.filter(u => !cur || u.id !== cur.id);
    const list = candidates.length ? candidates : pool;
    const pick = list[Math.floor(Math.random() * list.length)];
    if (pick) B.selectUnit(pick.id, true);
  }

  function renderLenses() {
    if (!lensEl) return;
    const lenses = M.lenses({ isAnkara: B.slug === 'ankara', hasRail: B.cityMeta.rail !== false });
    const activeLens = M.lensForLayer(B.getLayerId(), { isAnkara: B.slug === 'ankara', hasRail: B.cityMeta.rail !== false });
    const btns = lenses.map(l => {
      const on = activeLens && activeLens.id === l.id;
      return `<button type="button" class="disc-lens" data-lens="${esc(l.id)}" data-layer="${esc(l.layer)}"${l.sub ? ` data-sub="${esc(l.sub)}"` : ''} aria-pressed="${on}">${ICONS[l.id] || ''}<span class="disc-lens-lbl">${esc(I.t(l.labelKey))}</span></button>`;
    }).join('');
    lensEl.innerHTML = `<div class="disc-lens-track" role="toolbar" aria-label="${esc(I.t('atlas.ctl.cats'))}">${btns}</div><button type="button" class="disc-surprise" id="disc-surprise">${ICONS.spark}<span>${esc(I.t('discover.lens.surprise'))}</span></button>`;
  }

  function renderLegend() {
    if (!legEl) return;
    const lenses = M.lenses({ isAnkara: B.slug === 'ankara', hasRail: B.cityMeta.rail !== false });
    const active = M.lensForLayer(B.getLayerId(), { isAnkara: B.slug === 'ankara', hasRail: B.cityMeta.rail !== false }) || lenses[0];
    const info = B.getLayerInfo();
    const selP = B.getSelected();
    const curVal = selP && info?.valueOf ? info.valueOf(selP) : null;
    const fmtCur = (curVal != null && Number.isFinite(curVal) && info?.fmt) ? info.fmt(curVal) : null;
    const colors = info?.colors || [];

    let markerPct = null;
    if (curVal != null && Number.isFinite(curVal) && info?.values?.length) {
      const vals = info.values.slice().sort((a, b) => a - b);
      if (active.div) {
        markerPct = curVal < 0 ? 50 - 50 * clamp(curVal / -4) : 50 + 50 * clamp(curVal / 4);
      } else if (vals.length > 1) {
        let less = 0;
        for (const v of vals) if (v < curVal) less++;
        markerPct = clamp(less / (vals.length - 1), 0.02, 0.98) * 100;
      }
    }

    legEl.classList.toggle('collapsed', legCollapsed);
    legEl.innerHTML = `
      <div class="disc-leg-head">
        <b>${esc(I.t(active.qKey))}</b>
        <button type="button" class="disc-leg-toggle" aria-expanded="${!legCollapsed}">${esc(I.t(legCollapsed ? 'atlas.legend.more' : 'atlas.legend.less'))}</button>
      </div>
      <div class="disc-leg-body">
        <div class="disc-ramp-wrap">
          <div class="disc-ramp">${colors.map(c => `<i style="background:${c}"></i>`).join('')}</div>
          ${markerPct != null ? `<span class="disc-ramp-pin" style="left:${markerPct.toFixed(1)}%" aria-hidden="true"></span>` : ''}
        </div>
        <div class="disc-rlab">
          <span>${esc(I.t(active.loKey))}</span>
          ${fmtCur ? `<span class="disc-leg-cur">${esc(I.t('discover.legend.you_are_here', { v: fmtCur }))}</span>` : ''}
          <span>${esc(I.t(active.hiKey))}</span>
        </div>
      </div>`;
    const tBtn = legEl.querySelector('.disc-leg-toggle');
    if (tBtn) {
      tBtn.onclick = () => { legCollapsed = !legCollapsed; renderLegend(); };
    }
  }

  function renderAxisRows(axes) {
    if (!axes.length) return '';
    return `<div class="disc-axes">${axes.map(ax => `
      <div class="disc-ax">
        <span class="disc-ax-lbl">${esc(I.t(ax.key))}</span>
        <svg class="disc-ax-svg" viewBox="0 0 200 18" aria-hidden="true">
          <rect x="0" y="6" width="200" height="6" rx="3" class="disc-ax-bg"/>
          <rect x="0" y="6" width="${Math.max(6, ax.value * 2)}" height="6" rx="3" class="disc-ax-fill"/>
          ${ax.typical != null ? `<line x1="${ax.typical * 2}" x2="${ax.typical * 2}" y1="2" y2="16" class="disc-ax-ref"/>` : ''}
          <circle cx="${clamp(ax.value, 3, 97) * 2}" cy="9" r="4.5" class="disc-ax-dot"/>
        </svg>
        <strong class="disc-ax-val">${I.n(ax.value)}</strong>
      </div>`).join('')}
      <p class="disc-ax-note small mute"><span class="disc-ax-ref-swatch"></span>${esc(I.t('discover.profile.city_typical'))}</p>
    </div>`;
  }

  function renderConnectedSection(r, p) {
    const cn = B.cityName();
    const centre = B.centreName();
    const hasRail = B.cityMeta.rail !== false && B.slug !== 'shymkent';
    const st = r.station;
    const walkMin = st?.m != null ? Math.max(1, Math.round(st.m / 80)) : null;

    let stHtml = '';
    if (hasRail) {
      stHtml = st
        ? `<div class="disc-stat-pill"><strong>${esc(st.name || I.t('atlas.prof.unnamed'))}</strong><span>${esc(I.t('discover.conn.station_walk', { name: B.kindOf ? B.kindOf(st.kind) : st.kind, min: walkMin }))}</span></div>`
        : `<div class="disc-stat-pill"><strong>–</strong><span>${esc(I.t('discover.conn.no_station'))}</span></div>`;
    }
    const centreHtml = r.centre != null
      ? `<div class="disc-stat-pill"><strong>${esc(I.unit(r.centre, 'kilometer', 1))}</strong><span>${esc(I.t('discover.conn.from_centre', { dist: I.unit(r.centre, 'kilometer', 1), centre }))}</span></div>`
      : '';

    const meters = [];
    if (hasRail && r.rail != null) meters.push([I.t('discover.conn.rail'), r.rail]);
    if (r.bus != null) meters.push([I.t('discover.conn.bus'), r.bus]);
    if (r.ess != null) meters.push([I.t('discover.conn.essentials'), r.ess]);

    let commuteHtml = '';
    if (B.slug === 'ankara' && p.commute && B.cityMeta.dests) {
      const entries = Object.entries(B.cityMeta.dests);
      commuteHtml = `<h4 class="disc-subh">${esc(I.t('discover.conn.commutes'))}</h4><div class="disc-meters">${entries.map(([k, lbl]) => {
        const mins = p.commute[k];
        if (mins == null) return '';
        return `<div class="disc-meter"><span>${esc(lbl)}</span><span class="disc-track"><i style="width:${clamp(mins / 90) * 100}%"></i></span><em>${esc(I.mins(mins))}</em></div>`;
      }).join('')}</div>`;
    }

    let placesHtml = '';
    const pn = r.poiNear;
    if (pn) {
      const groups = [
        [I.t('discover.places.food_cafe'), (pn.food || 0) + (pn.cafe || 0)],
        [I.t('discover.places.groceries'), pn.grocery || 0],
        [I.t('discover.places.health'), (pn.pharmacy || 0) + (pn.health || 0)],
        [I.t('discover.places.schools'), pn.school || 0],
        [I.t('discover.places.parks_sport'), pn.sport || 0],
        [I.t('discover.places.culture'), (pn.library || 0) + (pn.museum || 0) + (pn.theatre || 0) + (pn.cinema || 0)],
      ].filter(([, v]) => v > 0);
      if (groups.length) {
        placesHtml = `<h4 class="disc-subh">${esc(I.t('discover.conn.places_title'))}</h4>
          <div class="disc-places-grid">${groups.map(([lbl, v]) => `<div class="disc-place-chip"><b>${I.n(v)}</b><span>${esc(lbl)}</span></div>`).join('')}</div>`;
      }
    }

    return `
      <section class="disc-sec">
        <h3>${esc(I.t('discover.q.connected'))}</h3>
        ${(stHtml || centreHtml) ? `<div class="disc-pill-row">${stHtml}${centreHtml}</div>` : ''}
        ${meters.length ? `<div class="disc-meters">${meters.map(([lbl, v]) => `<div class="disc-meter"><span>${esc(lbl)}</span><span class="disc-track"><i style="width:${clamp(v / 100) * 100}%"></i></span><em>${esc(I.pct(Math.round(v)))}</em></div>`).join('')}</div>` : ''}
        ${commuteHtml}
        ${placesHtml}
        <p class="disc-places-link"><a href="../places/?city=${encodeURIComponent(B.slug)}">↗ ${esc(I.t('discover.conn.browse_places', { city: cn }))}</a></p>
      </section>`;
  }

  function renderWhoSection(r, p) {
    const cn = B.cityName();
    let body = '';
    if (B.slug === 'ankara') {
      const parts = [];
      if (p.age?.median != null) {
        parts.push(`<p class="disc-lead-p">${esc(I.t('discover.who.ankara_summary', {
          age: I.n(Math.round(p.age.median)),
          p65: I.pct(Math.round(p.age.p65 || 0)),
          newc: p.newcomers != null ? I.pct(p.newcomers) : '–',
        }))}</p>`);
      }
      if (Array.isArray(p.top_arch) && p.top_arch.length && B.cityMeta.archetypes) {
        const top = p.top_arch.slice(0, 3).map(id => B.cityMeta.archetypes.find(a => a.id === id)).filter(Boolean);
        if (top.length) {
          parts.push(`<h4 class="disc-subh">${esc(I.t('discover.who.ankara_arch'))}</h4>
            <div class="disc-arch-row">${top.map(a => `<div class="disc-arch-chip"><b>${esc(a.name)}</b><span>${esc(a.desc)}</span></div>`).join('')}</div>`);
        }
      }
      if (p.rent_m2) {
        parts.push(`<p class="small mute">${esc(I.t('discover.who.ankara_rent', {
          rent: I.cur(p.rent_m2, 'TRY'),
          flat: I.cur(p.rent_m2 * 100, 'TRY'),
        }))}</p>`);
      }
      body = parts.join('');
    } else if (r.res && Array.isArray(B.cityMeta.fields) && B.cityMeta.fields.length && B.cityMeta.city_avg && r.local) {
      const items = B.cityMeta.fields
        .filter(([k, , fmt]) => (fmt === 'pct' || fmt === 'age') && r.local[k] != null && B.cityMeta.city_avg[k] != null)
        .slice(0, 6);
      if (items.length) {
        body = `<h4 class="disc-subh">${esc(I.t('discover.who.vs_city', { city: cn }))}</h4>
          <div class="disc-div-list">${items.map(([k, rawL, fmt]) => {
            const val = r.local[k], avg = B.cityMeta.city_avg[k];
            const label = B.localLabel ? B.localLabel(k, rawL) : rawL;
            const scale = fmt === 'age' ? 12 : 30;
            const diff = val - avg;
            const w = clamp(Math.abs(diff) / scale, 0.04, 1) * 50;
            const left = diff >= 0 ? 50 : 50 - w;
            const valStr = B.fmtVal ? B.fmtVal(fmt, val, true) : I.n(val, 1);
            const avgStr = B.fmtVal ? B.fmtVal(fmt, avg, true) : I.n(avg, 1);
            return `<div class="disc-div-row">
              <div class="disc-div-meta"><span>${esc(label)}</span><strong>${esc(valStr)}</strong></div>
              <div class="disc-div-track"><span class="disc-div-mid" aria-hidden="true"></span><i class="${diff >= 0 ? 'pos' : 'neg'}" style="left:${left.toFixed(1)}%;width:${w.toFixed(1)}%"></i></div>
              <div class="disc-div-avg">${esc(I.t('discover.who.city_avg', { v: avgStr }))}</div>
            </div>`;
          }).join('')}</div>`;
      }
    } else if (r.res) {
      body = `<p class="small mute">${esc(I.t('discover.who.no_census', { city: cn }))}</p>`;
    }

    return `
      <section class="disc-sec">
        <h3>${esc(I.t('discover.q.who'))}${r.pop != null ? ` <span class="disc-h-meta">${esc(I.t('discover.who.residents', { pop: I.n(r.pop) }))}</span>` : ''}</h3>
        ${body}
        <details class="disc-det" id="disc-civic-det">
          <summary>${esc(I.t('discover.civic.toggle'))}</summary>
          <div id="disc-civic-body"></div>
          <div id="disc-el-body"></div>
        </details>
      </section>`;
  }

  function renderPanel() {
    if (!panelEl) return;
    const p = B.getSelected();
    if (!p) {
      panelEl.innerHTML = `<div class="disc-empty"><h2>${esc(I.t('discover.empty_title'))}</h2><p class="mute">${esc(I.t('discover.empty_body'))}</p><button type="button" class="disc-btn-pri" id="disc-empty-surprise">${ICONS.spark}<span>${esc(I.t('discover.action.surprise'))}</span></button></div>`;
      panelEl.querySelector('#disc-empty-surprise')?.addEventListener('click', surpriseUnit);
      return;
    }

    const cn = B.cityName();
    const r = M.read(B.slug, p);
    const loading = !r.full;
    const traits = r.full ? M.distinctiveTraits(B.slug, p, bench, B.cityMeta, { localLabel: B.localLabel }) : [];
    const axes = r.full ? M.everydayProfile(B.slug, p, bench, B.cityMeta.rail !== false && B.slug !== 'shymkent') : [];
    const paceKey = M.densityBand(r.density, bench?.medDensity);
    const walkKey = M.walkBand(r.walk);
    const heatKey = M.heatBand(r.heat);

    const traitPills = traits.slice(0, 3).map(tr => `<span class="disc-pill" data-tone="${tr.tone}">${esc(I.t(tr.labelKey, formatTraitParam(tr.params)))}</span>`).join('');
    const desc = r.full ? B.formatDesc(p) : '';

    let bodyHtml = '';
    if (loading) {
      bodyHtml = `<div class="disc-cards-4">
        <div class="disc-card"><span>${esc(I.t('discover.card.pace'))}</span><b>${esc(paceKey ? I.t('discover.pace.' + paceKey) : '–')}</b><small>${r.density != null ? esc(I.perKm2(r.density)) : ''}</small></div>
        <div class="disc-card"><span>${esc(I.t('discover.who.residents', { pop: r.pop != null ? I.n(r.pop) : '–' }))}</span><b>${r.pop != null ? esc(I.compact(r.pop, 1)) : '–'}</b><small>${r.area != null ? esc(I.km2(r.area)) : ''}</small></div>
      </div><p class="small mute" style="margin-top:14px">${esc(I.t('common.loading'))}</p>`;
    } else {
      const cardGreen = r.green != null ? I.pct(r.green, 1) : '–';
      const cardHeat = heatKey ? I.t('discover.heat.' + heatKey, { delta: I.unit(Math.abs(r.heat || 0), 'celsius', 1) }) : '';
      const cardFloors = r.floors != null ? I.t('discover.built.floors', { n: I.n(Math.round(r.floors)) }) : '–';
      const cardCov = r.cover != null ? I.t('discover.built.coverage', { pct: I.pct(r.cover, 1) }) : '';

      const simIds = (p.similar || []).filter(id => B.hasUnit(id));
      const simCards = simIds.map(id => {
        const u = B.getUnit(id);
        const ur = M.read(B.slug, u);
        return `<button type="button" class="disc-sim-card" data-unit="${esc(id)}"><b>${esc(ur.name)}</b><span>${esc(ur.group)}${ur.pop != null ? ' · ' + esc(I.compact(ur.pop, 1)) : ''}</span></button>`;
      }).join('');

      bodyHtml = `
        ${!r.res ? `<p class="disc-banner mute">${esc(I.t('discover.non_res_note'))}</p>` : ''}
        <section class="disc-sec">
          <h3>${esc(I.t('discover.q.like'))}</h3>
          <div class="disc-cards-4">
            <div class="disc-card"><span>${esc(I.t('discover.card.pace'))}</span><b>${esc(paceKey ? I.t('discover.pace.' + paceKey) : '–')}</b><small>${r.density != null ? esc(I.perKm2(r.density)) : ''}</small></div>
            <div class="disc-card"><span>${esc(I.t('discover.card.walk'))}</span><b>${esc(walkKey ? I.t('discover.walk.' + walkKey) : '–')}</b><small>${r.walk != null ? esc(I.t('discover.walk.score_out', { score: I.n(Math.round(r.walk)), city: cn })) : ''}</small></div>
            <div class="disc-card"><span>${esc(I.t('discover.card.green_heat'))}</span><b>${esc(cardGreen)}</b><small>${esc(cardHeat || (r.greenpc != null ? I.m2(Math.round(r.greenpc)) : ''))}</small></div>
            <div class="disc-card"><span>${esc(I.t('discover.card.built'))}</span><b>${esc(cardFloors)}</b><small>${esc(cardCov)}</small></div>
          </div>
          ${axes.length ? `<h4 class="disc-subh">${esc(I.t('discover.profile.title'))}</h4>${renderAxisRows(axes)}` : ''}
        </section>
        ${r.res ? renderConnectedSection(r, p) : ''}
        ${renderWhoSection(r, p)}
        ${traits.length ? `<section class="disc-sec"><h3>${esc(I.t('discover.q.distinctive'))}</h3><div class="disc-insights">${traits.map(tr => `<div class="disc-insight" data-tone="${tr.tone}"><b>${esc(I.t(tr.labelKey, formatTraitParam(tr.params)))}</b><p>${esc(I.t(tr.detailKey, formatTraitParam(tr.params)))}</p></div>`).join('')}</div></section>` : ''}
        <section class="disc-sec">
          <h3>${esc(I.t('discover.q.compare'))}</h3>
          ${simCards ? `<h4 class="disc-subh">${esc(I.t('discover.sim.title', { city: cn }))}</h4><div class="disc-sim-grid">${simCards}</div>` : ''}
          ${B.slug !== 'ankara' && r.res && (r.pop || 0) >= 1000 ? `<details class="disc-det" id="disc-twins-det"><summary>${esc(I.t('discover.twins.title'))}</summary><div id="disc-twins-body"><p class="small mute">${esc(I.t('common.loading'))}</p></div></details>` : ''}
          <details class="disc-det" id="disc-about-det"><summary>${esc(I.t('discover.about.title'))}</summary><div id="disc-about-body"></div></details>
          <div class="disc-foot">
            <button type="button" class="disc-adv-cta" id="disc-to-adv">${esc(I.t('discover.cta.advanced'))} →</button>
            <div class="disc-foot-meta small mute"><span data-ui-switch></span></div>
          </div>
        </section>
      `;
    }

    panelEl.innerHTML = `
      <div class="disc-hero">
        <p class="disc-eyebrow">${esc(r.group)} · ${esc(cn)}</p>
        <h2>${esc(r.name)}</h2>
        ${p.en ? `<p class="disc-native mute">${esc(r.nativeName)}</p>` : ''}
        ${traitPills ? `<div class="disc-pills">${traitPills}</div>` : ''}
        ${desc ? `<p class="disc-desc">${esc(desc)}</p>` : ''}
        <div class="disc-actions">
          <button type="button" id="disc-act-surprise">${ICONS.spark}<span>${esc(I.t('discover.action.surprise'))}</span></button>
          <button type="button" id="disc-act-compare">${esc(I.t('discover.action.compare'))}</button>
          <button type="button" id="disc-act-zoom">${esc(I.t('atlas.action.zoom'))}</button>
          <button type="button" id="disc-act-share">${esc(I.t('atlas.action.share'))}</button>
        </div>
      </div>
      ${bodyHtml}
    `;

    panelEl.querySelector('#disc-act-surprise')?.addEventListener('click', surpriseUnit);
    panelEl.querySelector('#disc-act-zoom')?.addEventListener('click', () => B.selectUnit(p.id, true));
    panelEl.querySelector('#disc-act-compare')?.addEventListener('click', () => B.openCompare(p.id, p.similar?.[0] || null));
    const shareBtn = panelEl.querySelector('#disc-act-share');
    if (shareBtn && window.AtlasApp?.shareButton) window.AtlasApp.shareButton(shareBtn, () => location.href);

    panelEl.querySelectorAll('.disc-sim-card').forEach(btn => {
      btn.addEventListener('click', () => B.selectUnit(btn.dataset.unit, true));
    });

    const civicDet = panelEl.querySelector('#disc-civic-det');
    if (civicDet) {
      civicDet.addEventListener('toggle', () => {
        if (!civicDet.open || civicDet.dataset.loaded) return;
        civicDet.dataset.loaded = '1';
        const cBody = panelEl.querySelector('#disc-civic-body');
        const eBody = panelEl.querySelector('#disc-el-body');
        if (cBody && B.mountDirectory) B.mountDirectory(cBody, p);
        if (eBody && B.mountElections) B.mountElections(eBody, p);
      });
    }

    const twDet = panelEl.querySelector('#disc-twins-det');
    if (twDet) {
      twDet.addEventListener('toggle', () => {
        if (!twDet.open || twDet.dataset.loaded) return;
        twDet.dataset.loaded = '1';
        const tBody = panelEl.querySelector('#disc-twins-body');
        if (tBody && B.mountTwins) B.mountTwins(tBody, p);
      });
    }

    const abDet = panelEl.querySelector('#disc-about-det');
    if (abDet) {
      abDet.addEventListener('toggle', () => {
        if (!abDet.open || abDet.dataset.loaded) return;
        abDet.dataset.loaded = '1';
        const aBody = panelEl.querySelector('#disc-about-body');
        if (aBody && B.aboutHtml) aBody.innerHTML = B.aboutHtml();
      });
    }

    panelEl.querySelector('#disc-to-adv')?.addEventListener('click', () => {
      window.AtlasBoot?.setMode?.('advanced', true);
    });
    const uiSw = panelEl.querySelector('[data-ui-switch]');
    if (uiSw) window.AtlasUI?.mountUiSwitch?.(uiSw);
  }

  function update() {
    if (!B) return;
    renderLenses();
    renderLegend();
    const curId = B.getSelected()?.id || null;
    if (isDiscover() || curId !== lastUnitId) {
      lastUnitId = curId;
      renderPanel();
    }
  }

  function mount(bridge) {
    B = bridge;
    bench = M.coreBenchmarks(B.getUnits(), B.slug);
    const mapbox = document.getElementById('mapbox');
    const aside = document.querySelector('aside');

    if (mapbox && !document.getElementById('disc-lenses')) {
      lensEl = document.createElement('div');
      lensEl.id = 'disc-lenses';
      lensEl.className = 'disc-only';
      mapbox.appendChild(lensEl);
      lensEl.addEventListener('click', e => {
        const lb = e.target.closest('button[data-layer]');
        if (lb) {
          B.setLayer(lb.dataset.layer, lb.dataset.sub || null);
          return;
        }
        if (e.target.closest('#disc-surprise')) surpriseUnit();
      });
    }
    if (mapbox && !document.getElementById('disc-legend')) {
      legEl = document.createElement('div');
      legEl.id = 'disc-legend';
      legEl.className = 'disc-only';
      mapbox.appendChild(legEl);
    }
    if (aside && !document.getElementById('discover-panel')) {
      panelEl = document.createElement('div');
      panelEl.id = 'discover-panel';
      panelEl.className = 'disc-only';
      aside.appendChild(panelEl);
    }

    addEventListener('atlas-mode', () => {
      if (isDiscover()) update();
      else B.onEnterAdvanced?.();
    });
    addEventListener('atlas-theme', renderLegend);
    addEventListener('atlas-lang', update);

    update();
  }

  window.AtlasDiscover = { mount, update };
})();
