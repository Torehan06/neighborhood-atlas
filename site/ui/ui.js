/* Shared interface pieces: the language menu, classic/new look switch, analytics notice, and global/home tracking.
   Pages put <div data-lang-menu></div> in their header; this file does the rest. */
(() => {
  const I = window.I18n, $ = (s, r = document) => r.querySelector(s);
  const track = (name, params) => window.AtlasBoot?.analytics?.track?.(name, params);
  const GLOBE = '<svg viewBox="0 0 16 16" aria-hidden="true" width="16" height="16"><circle cx="8" cy="8" r="6.2" fill="none" stroke="currentColor" stroke-width="1.3"/><path d="M1.8 8h12.4M8 1.8c2 1.8 3 3.9 3 6.2s-1 4.4-3 6.2c-2-1.8-3-3.9-3-6.2s1-4.4 3-6.2z" fill="none" stroke="currentColor" stroke-width="1.3"/></svg>';
  const CHEV = '<svg viewBox="0 0 10 6" aria-hidden="true" width="10" height="6"><path d="M1 1l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>';
  const COMPASS = '<svg viewBox="0 0 16 16" aria-hidden="true" width="14" height="14"><circle cx="8" cy="8" r="6" fill="none" stroke="currentColor" stroke-width="1.4"/><polygon points="10.8,5.2 9.1,9.1 5.2,10.8 6.9,6.9" fill="currentColor"/></svg>';
  const SLIDERS = '<svg viewBox="0 0 16 16" aria-hidden="true" width="14" height="14"><path d="M2 4h12M2 8h12M2 12h12" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/><circle cx="5" cy="4" r="1.6" fill="currentColor"/><circle cx="11" cy="8" r="1.6" fill="currentColor"/><circle cx="6.5" cy="12" r="1.6" fill="currentColor"/></svg>';
  let uid = 0;

  const refreshers = [];
  let commonReady = false;

  function mountLang(host) {
    if (host.dataset.mounted) return; host.dataset.mounted = '1';
    const id = 'lang-pop-' + (++uid);
    host.classList.add('lang');
    host.innerHTML = `<button type="button" class="lang-btn" aria-haspopup="dialog" aria-expanded="false" aria-controls="${id}">${GLOBE}<span class="lang-cur"></span><span class="lang-code" aria-hidden="true"></span>${CHEV}</button>
      <div class="lang-pop" id="${id}" role="dialog" hidden>
        <input type="search" class="lang-q" autocomplete="off" spellcheck="false">
        <ul class="lang-list"></ul><p class="lang-none" hidden></p>
      </div>`;
    const btn = $('.lang-btn', host), pop = $('.lang-pop', host), q = $('.lang-q', host), ul = $('.lang-list', host), none = $('.lang-none', host);

    const label = () => {
      const c = I.info;
      $('.lang-cur', host).textContent = c.native; $('.lang-cur', host).lang = c.code;
      $('.lang-code', host).textContent = c.code.split('-')[0].toUpperCase();
      if (!commonReady && !I.has('common.language')) return;
      btn.setAttribute('aria-label', `${I.t('common.language')}: ${c.native}`);
      pop.setAttribute('aria-label', I.t('common.language.menu'));
      q.placeholder = I.t('common.language.search'); q.setAttribute('aria-label', I.t('common.language.search'));
      none.textContent = I.t('common.language.none');
    };
    const fill = () => {
      const f = I.fold(q.value.trim());
      const items = I.LANGS.filter(l => !f || I.fold(l.native + ' ' + l.english + ' ' + l.code).includes(f));
      ul.innerHTML = items.map(l => `<li><button type="button" lang="${l.code}" data-code="${l.code}"${l.code === I.lang ? ' aria-current="true"' : ''}><span class="n" dir="auto">${I.esc(l.native)}</span><span class="e" lang="en" dir="ltr">${I.esc(l.english)}</span></button></li>`).join('');
      none.hidden = items.length > 0;
    };
    const items = () => [...ul.querySelectorAll('button')];
    const open = () => { q.value = ''; fill(); pop.hidden = false; btn.setAttribute('aria-expanded', 'true'); host.classList.add('open'); q.focus({ preventScroll: true }); ul.querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest' }); };
    const close = (back) => { if (pop.hidden) return; pop.hidden = true; btn.setAttribute('aria-expanded', 'false'); host.classList.remove('open'); if (back) btn.focus(); };

    btn.onclick = () => pop.hidden ? open() : close(true);
    q.oninput = fill;
    q.onkeydown = e => { if (e.key === 'ArrowDown') { e.preventDefault(); items()[0]?.focus(); } else if (e.key === 'Enter') { items()[0]?.click(); } };
    ul.onclick = async e => {
      const b = e.target.closest('button[data-code]');
      if (!b) return;
      if (b.dataset.code !== I.lang) track('language_change', { from_lang: I.lang, to_lang: b.dataset.code });
      close(true);
      await I.setLang(b.dataset.code);
    };
    ul.onkeydown = e => {
      const a = items(), i = a.indexOf(document.activeElement); if (i < 0) return;
      const cols = getComputedStyle(ul).gridTemplateColumns.split(' ').length || 1; const rtl = I.dir === 'rtl';
      const step = { ArrowDown: cols, ArrowUp: -cols, ArrowRight: rtl ? -1 : 1, ArrowLeft: rtl ? 1 : -1 }[e.key];
      if (step) { e.preventDefault(); const j = i + step; if (j < 0) q.focus(); else (a[Math.min(j, a.length - 1)] || a[i]).focus(); }
      else if (e.key === 'Home') { e.preventDefault(); a[0].focus(); } else if (e.key === 'End') { e.preventDefault(); a.at(-1).focus(); }
    };
    host.onkeydown = e => { if (e.key === 'Escape' && !pop.hidden) { e.stopPropagation(); close(true); } };
    document.addEventListener('pointerdown', e => { if (!host.contains(e.target)) close(false); });
    host.addEventListener('focusout', e => { if (!pop.hidden && e.relatedTarget && !host.contains(e.relatedTarget)) close(false); });
    addEventListener('atlas-lang', () => { label(); if (!pop.hidden) fill(); });
    refreshers.push(label);
    label();
  }

  function mountModeSwitch(host) {
    if (host.dataset.mounted) return;
    host.dataset.mounted = '1';
    host.classList.add('mode-sw');
    host.setAttribute('role', 'group');
    host.innerHTML = `<button type="button" data-mode-btn="discover">${COMPASS}<span></span></button><button type="button" data-mode-btn="advanced">${SLIDERS}<span></span></button>`;
    const dBtn = host.querySelector('[data-mode-btn="discover"]');
    const aBtn = host.querySelector('[data-mode-btn="advanced"]');
    const sync = () => {
      const cur = host.dataset.modeActive || document.documentElement.dataset.mode || 'discover';
      dBtn.setAttribute('aria-pressed', String(cur === 'discover'));
      aBtn.setAttribute('aria-pressed', String(cur === 'advanced'));
      if (!commonReady && !I.has('common.mode.discover')) return;
      host.setAttribute('aria-label', I.t('common.mode.label'));
      dBtn.querySelector('span').textContent = I.t('common.mode.discover');
      aBtn.querySelector('span').textContent = I.t('common.mode.advanced');
    };
    host.onclick = e => {
      const b = e.target.closest('button[data-mode-btn]');
      if (!b) return;
      const next = b.dataset.modeBtn;
      const prev = host.dataset.modeActive || document.documentElement.dataset.mode || 'discover';
      if (next !== prev) track('mode_switch', { from_mode: prev, to_mode: next });
      window.AtlasBoot?.setMode?.(next, true);
      if (typeof window.AtlasModeNavigate === 'function') {
        window.AtlasModeNavigate(next);
        return;
      }
      const u = new URL(location.href);
      if (u.searchParams.has('mode')) {
        u.searchParams.delete('mode');
        try { history.replaceState(null, '', u.href); } catch (_) { }
      }
    };
    addEventListener('atlas-lang', sync);
    addEventListener('atlas-mode', sync);
    refreshers.push(sync);
    sync();
  }

  /* classic / new look + subtle analytics toggle. Stored in localStorage and shared by every page; ?ui=classic and ?ui=new do the same. */
  function mountUiSwitch(host) {
    const classic = document.documentElement.dataset.ui === 'classic';
    const hasAn = Boolean(window.AtlasBoot?.analytics);
    host.innerHTML = `<button type="button" class="linklike ui-btn"></button>${hasAn ? '<span class="an-sep" aria-hidden="true">·</span><button type="button" class="linklike an-toggle"></button>' : ''}`;
    const b = host.querySelector('.ui-btn'), an = host.querySelector('.an-toggle');
    const text = () => {
      const k = classic ? 'common.footer.new' : 'common.footer.classic';
      if (commonReady || I.has(k)) b.textContent = I.t(k);
      if (an && hasAn) {
        const ak = AtlasBoot.analytics.enabled ? 'common.analytics.on' : 'common.analytics.off';
        if (commonReady || I.has(ak)) an.textContent = I.t(ak);
      }
    };
    text(); addEventListener('atlas-lang', text); addEventListener('atlas-analytics', text); refreshers.push(text);
    b.onclick = () => {
      track('ui_look_switch', { to_ui: classic ? '2' : 'classic' });
      AtlasBoot.put('atlas-ui', classic ? null : 'classic');
      const u = new URL(location.href); u.searchParams.delete('ui');
      if (u.href === location.href || u.search === location.search) location.reload();
      else location.href = u.href;
    };
    if (an && hasAn) {
      an.onclick = () => {
        if (AtlasBoot.analytics.enabled) AtlasBoot.analytics.optOut();
        else AtlasBoot.analytics.optIn();
        text();
      };
    }
  }

  function mountAnalyticsNotice() {
    const ab = window.AtlasBoot?.analytics;
    if (!ab || ab.isNoticeDismissed() || $('.an-notice')) return;
    const el = document.createElement('aside');
    el.className = 'an-notice';
    el.setAttribute('role', 'region');
    el.hidden = true;
    el.innerHTML = '<p class="an-text"></p><div class="an-actions"><button type="button" class="an-ok"></button><button type="button" class="linklike an-optout"></button></div>';
    document.body.append(el);
    const render = () => {
      if (!el.isConnected) return;
      if (!commonReady && !I.has('common.analytics.notice')) return;
      el.setAttribute('aria-label', I.t('common.analytics.label'));
      el.querySelector('.an-text').textContent = I.t('common.analytics.notice');
      el.querySelector('.an-ok').textContent = I.t('common.analytics.ok');
      el.querySelector('.an-optout').textContent = I.t('common.analytics.optout');
      el.hidden = false;
    };
    const remove = () => {
      removeEventListener('atlas-lang', render);
      removeEventListener('atlas-analytics', onState);
      removeEventListener('storage', onStorage);
      el.remove();
    };
    const onState = () => { if (ab.isNoticeDismissed()) remove(); };
    const onStorage = e => {
      if ((e.key === 'atlas-analytics-notice' || e.key === 'atlas-analytics') && ab.isNoticeDismissed()) remove();
    };
    el.querySelector('.an-ok').onclick = () => {
      ab.dismissNotice();
      remove();
      track('analytics_notice_action', { action: 'dismiss' });
    };
    el.querySelector('.an-optout').onclick = () => {
      ab.optOut();
      remove();
    };
    refreshers.push(render);
    addEventListener('atlas-lang', render);
    addEventListener('atlas-analytics', onState);
    addEventListener('storage', onStorage);
    render();
  }

  let trackingMounted = false;
  function mountTracking() {
    if (trackingMounted) return;
    trackingMounted = true;
    document.addEventListener('click', e => {
      const a = e.target.closest('a[href]');
      if (!a) return;
      const href = a.getAttribute('href') || '';
      if (/(^|\/)places\/(\?|$)/.test(href)) {
        const pt = window.AtlasBoot?.analytics?.pageContext?.().page_type;
        track('places_entry', { source: pt === 'home' ? 'home' : 'city_header' });
        return;
      }
      let u;
      try { u = new URL(a.href, location.href); } catch (_) { return; }
      if (/^https?:$/.test(u.protocol) && u.origin !== location.origin) {
        const host = u.hostname;
        let link_kind = 'external';
        if (host === 'github.com') link_kind = 'github';
        else if (/(^|\.)wikipedia\.org$/.test(host)) link_kind = 'wikipedia';
        else if (/(^|\.)wikidata\.org$/.test(host)) link_kind = 'wikidata';
        else if (/(^|\.)openstreetmap\.org$/.test(host)) link_kind = 'openstreetmap';
        else if (a.closest('.dir-links, article')) link_kind = 'official';
        track('outbound_click', { link_host: host, link_kind });
      }
    });

    if (window.AtlasBoot?.analytics?.pageContext?.().page_type !== 'home') return;
    const filterPayload = sortBy => ({
      country: $('#country')?.value || 'all',
      sort_by: sortBy || $('#sort')?.value || 'pop',
      has_query: Boolean($('#q')?.value?.trim()),
    });
    document.addEventListener('click', e => {
      const card = e.target.closest('#cards a[data-slug]');
      if (card) { track('city_open', { target_city: card.dataset.slug, source: 'card' }); return; }
      const dot = e.target.closest('#globe a[data-slug]');
      if (dot) { track('city_open', { target_city: dot.dataset.slug, source: 'globe' }); return; }
      const row = e.target.closest('#list tr[data-slug]');
      if (row && !getSelection?.().toString()) { track('city_open', { target_city: row.dataset.slug, source: 'table' }); return; }
      if (e.target.closest('#surprise')) { track('city_open', { source: 'surprise' }); return; }
      const seg = e.target.closest('.seg button[data-view]');
      if (seg) { track('home_view_change', { view: seg.dataset.view }); return; }
      const thBtn = e.target.closest('th[data-k] button');
      if (thBtn) { track('home_filter', filterPayload(thBtn.closest('th[data-k]').dataset.k)); }
    });
    document.addEventListener('change', e => {
      if (e.target.id === 'country' || e.target.id === 'sort') {
        track('home_filter', filterPayload());
      }
    });
    let qTimer;
    document.addEventListener('input', e => {
      if (e.target.id !== 'q') return;
      clearTimeout(qTimer);
      qTimer = setTimeout(() => track('home_filter', filterPayload()), 800);
    });
    document.addEventListener('keydown', e => {
      if (e.target.id === 'q' && e.key === 'Enter') track('city_open', { source: 'search_enter' });
    });
  }

  function init() {
    document.querySelectorAll('[data-mode-switch]').forEach(mountModeSwitch);
    document.querySelectorAll('[data-lang-menu]').forEach(mountLang);
    document.querySelectorAll('[data-ui-switch]').forEach(mountUiSwitch);
    mountAnalyticsNotice();
    mountTracking();
  }
  window.AtlasUI = { mountModeSwitch, mountLang, mountUiSwitch, mountAnalyticsNotice, init };
  const go = () => {
    init();
    I.load(['common']).then(() => {
      commonReady = true;
      refreshers.forEach(fn => fn());
      I.apply();
    });
  };
  document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', go) : go();
})();
