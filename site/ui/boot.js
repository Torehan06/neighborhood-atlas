/* Runs first, in <head>, before anything paints. One place for the choices every visitor can make:
   - theme    dark (default) or light, remembered across the whole atlas
   - ui       "2" is the current look; ?ui=classic (or the footer link) switches back to the previous one, ?ui=new returns
   - mode     discover (default) or advanced, remembered across the whole atlas
   - language English by default; ?lang=xx or the language menu changes it, and the choice is remembered
   Also configures privacy-hardened GA4 (G-XVE72G820R) on top of the <head> Google Tag (GTM-TPTG35GP) on live HTTP(S) hosts (skipped on localhost, file://, or opt-out).
   Nothing here depends on the page, so every page includes the same file. */
(() => {
  const d = document.documentElement;
  const get = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  const put = (k, v) => { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch (e) { } };
  const q = new URLSearchParams(location.search);

  let siteRootPath = '/';
  try {
    if (document.currentScript && document.currentScript.src) {
      siteRootPath = new URL('../', document.currentScript.src).pathname;
    }
  } catch (e) { }

  /* theme */
  const TK = 'atlas-theme';
  d.dataset.theme = get(TK) === 'light' ? 'light' : 'dark';
  const sync = () => { for (const b of document.querySelectorAll('.theme')) b.setAttribute('aria-pressed', String(d.dataset.theme === 'dark')); };
  const setTheme = (t, save) => { d.dataset.theme = t; if (save) put(TK, t); sync(); dispatchEvent(new Event('atlas-theme')); };
  document.addEventListener('DOMContentLoaded', sync);
  document.addEventListener('click', e => {
    if (!e.target.closest('.theme')) return;
    const next = d.dataset.theme === 'dark' ? 'light' : 'dark';
    setTheme(next, 1);
    track('theme_change', { theme: next });
  });
  addEventListener('storage', e => { if (e.key === TK) setTheme(e.newValue === 'light' ? 'light' : 'dark'); });

  /* ui version: the redesign is switchable, so rolling back never needs a deploy */
  const uq = q.get('ui');
  if (uq === 'classic') put('atlas-ui', 'classic'); else if (uq === 'new' || uq === '2') put('atlas-ui', null);
  d.dataset.ui = get('atlas-ui') === 'classic' ? 'classic' : '2';

  /* experience mode: discover (default for first-time visitors) or advanced */
  const MK = 'atlas-mode';
  const normMode = m => (m === 'advanced' ? 'advanced' : 'discover');
  const mq = q.get('mode');
  if (mq === 'discover' || mq === 'advanced') put(MK, mq);
  d.dataset.mode = normMode(get(MK));
  const syncMode = () => {
    const cur = d.dataset.mode;
    for (const host of document.querySelectorAll('[data-mode-switch]')) {
      const active = host.dataset.modeActive || cur;
      for (const b of host.querySelectorAll('[data-mode-btn]')) {
        b.setAttribute('aria-pressed', String(b.dataset.modeBtn === active));
      }
    }
  };
  const setMode = (m, save = true) => {
    const next = normMode(m), prev = d.dataset.mode;
    d.dataset.mode = next;
    if (save) put(MK, next);
    if (window.AtlasBoot) window.AtlasBoot.mode = next;
    syncMode();
    if (next !== prev) dispatchEvent(new CustomEvent('atlas-mode', { detail: { mode: next, prev } }));
    return next;
  };
  document.addEventListener('DOMContentLoaded', syncMode);
  addEventListener('storage', e => { if (e.key === MK) setMode(e.newValue, false); });

  /* language */
  const CODES = ['en', 'tr', 'fr', 'kk', 'de', 'es', 'it', 'ja', 'nl', 'sv', 'ru', 'ca', 'pt', 'ko', 'zh-Hans', 'zh-Hant', 'ar', 'pl', 'uk', 'el', 'ro', 'id', 'hi', 'fa', 'cs', 'hu'];
  const ALIAS = { zh: 'zh-Hans', 'zh-cn': 'zh-Hans', 'zh-sg': 'zh-Hans', 'zh-tw': 'zh-Hant', 'zh-hk': 'zh-Hant', 'zh-mo': 'zh-Hant', 'pt-br': 'pt', 'pt-pt': 'pt', jp: 'ja', kz: 'kk', gr: 'el', se: 'sv', ua: 'uk', cz: 'cs' };
  const norm = c => { if (!c) return null; const l = String(c).toLowerCase(); return CODES.find(x => x.toLowerCase() === l) || ALIAS[l] || CODES.find(x => x.toLowerCase() === l.split('-')[0]) || null; };
  let lang = norm(q.get('lang'));
  if (lang) put('atlas-lang', lang); else lang = norm(get('atlas-lang')) || 'en';
  d.lang = lang; d.dir = lang === 'ar' || lang === 'fa' ? 'rtl' : 'ltr';
  /* analytics (privacy-hardened GA4 on top of <head> Google Tag, skipped on localhost, file://, and opt-out) */
  const GA_ID = 'G-XVE72G820R', GTM_ID = 'GTM-TPTG35GP', AK = 'atlas-analytics', ANK = 'atlas-analytics-notice';
  const liveHost = /^https?:$/.test(location.protocol) && !/^(localhost|127\.0\.0\.1|\[::1\]|)$/.test(location.hostname);
  window.dataLayer = window.dataLayer || [];
  if (typeof window.gtag !== 'function') {
    window.gtag = function () { window.dataLayer.push(arguments); };
  }
  const hasGoogleTag = () => Boolean(typeof document.querySelector === 'function' && document.querySelector('script[src*="googletagmanager.com/"]'));
  let gaConfigured = false, consentDefaultSet = false;

  const pageContext = () => {
    let rel = location.pathname || '/';
    if (siteRootPath && rel.startsWith(siteRootPath)) rel = rel.slice(siteRootPath.length);
    rel = rel.replace(/^\/+|\/+$/g, '').replace(/(?:^|\/)index\.html$/i, '').replace(/\/+$/g, '');
    const seg = rel.split('/').filter(Boolean)[0] || '';
    const page_type = !seg ? 'home' : seg === 'places' ? 'places' : 'city';
    const ctx = {
      page_type,
      site_lang: d.lang || lang,
      site_theme: d.dataset.theme || 'dark',
      site_ui: d.dataset.ui || '2',
      site_mode: d.dataset.mode || 'discover',
    };
    if (page_type === 'city') ctx.city_slug = seg;
    else if (page_type === 'places') {
      const c = new URLSearchParams(location.search).get('city');
      if (c) ctx.city_slug = c;
    }
    return ctx;
  };

  const sanitize = obj => {
    const out = {};
    for (const [k, v] of Object.entries(obj || {})) {
      if (v === undefined || v === null || v === '') continue;
      if (typeof v === 'number') { if (Number.isFinite(v)) out[k] = v; }
      else if (typeof v === 'boolean') out[k] = v;
      else out[k] = String(v).slice(0, 100);
    }
    return out;
  };

  const ensureGA = () => {
    if (!liveHost || gaConfigured) return;
    gaConfigured = true;
    window['ga-disable-' + GA_ID] = false;
    if (!consentDefaultSet) {
      consentDefaultSet = true;
      window.gtag('consent', 'default', {
        ad_storage: 'denied',
        ad_user_data: 'denied',
        ad_personalization: 'denied',
        analytics_storage: 'granted',
      });
    }
    if (!hasGoogleTag()) {
      const s = document.createElement('script');
      s.async = true;
      s.src = `https://www.googletagmanager.com/gtm.js?id=${GTM_ID}`;
      (document.head || document.documentElement).appendChild(s);
      window.gtag('js', new Date());
    }
    window.gtag('config', GA_ID, sanitize({
      allow_google_signals: false,
      allow_ad_personalization_signals: false,
      ...pageContext(),
    }));
  };

  const track = (eventName, params = {}) => {
    if (!liveHost || get(AK) === 'off' || typeof window.gtag !== 'function') return;
    window.gtag('event', String(eventName).slice(0, 40), sanitize({ ...pageContext(), ...params }));
  };

  const applyOptOut = off => {
    window['ga-disable-' + GA_ID] = off;
    if (off) {
      window.gtag('consent', 'update', { analytics_storage: 'denied' });
    } else if (liveHost) {
      window.gtag('consent', 'update', { analytics_storage: 'granted' });
      ensureGA();
    }
    dispatchEvent(new Event('atlas-analytics'));
  };

  const setOptOut = off => {
    put(AK, off ? 'off' : null);
    if (off) put(ANK, '1');
    applyOptOut(off);
  };

  if (!liveHost || get(AK) === 'off') {
    window['ga-disable-' + GA_ID] = true;
    consentDefaultSet = true;
    window.gtag('consent', 'default', {
      ad_storage: 'denied',
      ad_user_data: 'denied',
      ad_personalization: 'denied',
      analytics_storage: 'denied',
    });
  } else {
    ensureGA();
  }

  addEventListener('storage', e => {
    if (e.key === AK) applyOptOut(e.newValue === 'off');
  });

  const analytics = {
    get enabled() { return get(AK) !== 'off'; },
    isNoticeDismissed: () => get(ANK) === '1' || get(AK) === 'off',
    dismissNotice: () => put(ANK, '1'),
    optOut: () => setOptOut(true),
    optIn: () => setOptOut(false),
    track,
    pageContext,
  };

  window.AtlasBoot = { lang, ui: d.dataset.ui, mode: d.dataset.mode, setMode, get, put, norm, CODES, analytics, track };
})();
