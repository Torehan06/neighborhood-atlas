/* Runs first, in <head>, before anything paints. One place for the choices every visitor can make:
   - theme    dark (default) or light, remembered across the whole atlas
   - ui       "2" is the current look; ?ui=classic (or the footer link) switches back to the previous one, ?ui=new returns
   - mode     discover (default) or advanced, remembered across the whole atlas
   - language English by default; ?lang=xx or the language menu changes it, and the choice is remembered
   City and neighbourhood events use GoatCounter.
   Nothing here depends on the page, so every page includes the same file. */
(() => {
  const d = document.documentElement;
  const get = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  const put = (k, v) => { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch (e) { } };
  const q = new URLSearchParams(location.search);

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
  /* analytics (cookieless GoatCounter event helpers; pageviews & localhost filtering handled by count.js) */
  const CHAR_MAP = { 'ı': 'i', 'İ': 'i', 'ß': 'ss', 'ø': 'o', 'Ø': 'o', 'œ': 'oe', 'Œ': 'oe', 'æ': 'ae', 'Æ': 'ae', 'ł': 'l', 'Ł': 'l', 'đ': 'd', 'Đ': 'd', 'ð': 'd', 'Ð': 'd', 'þ': 'th', 'Þ': 'th' };
  const slugify = str => String(str || '')
    .replace(/[ıİßøØœŒæÆłŁđĐðÐþÞ]/g, ch => CHAR_MAP[ch] || ch)
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');

  const gcQueue = [];
  let gcTimer = null, gcTries = 0, lastCity = null;
  const flushGC = () => {
    if (typeof window.goatcounter?.count !== 'function') return false;
    while (gcQueue.length) {
      const item = gcQueue.shift();
      window.goatcounter.count(item);
    }
    if (gcTimer) { clearInterval(gcTimer); gcTimer = null; }
    return true;
  };
  addEventListener('load', flushGC);

  const countEvent = (path, title) => {
    const payload = { path, title: title || path, event: true };
    if (flushGC()) {
      window.goatcounter.count(payload);
      return;
    }
    if (gcTries >= 100 || gcQueue.length >= 100) return;
    gcQueue.push(payload);
    if (!gcTimer) {
      gcTries = 0;
      gcTimer = setInterval(() => {
        if (flushGC() || ++gcTries >= 100) { clearInterval(gcTimer); gcTimer = null; }
      }, 100);
    }
  };

  const trackCity = (slug, name) => {
    if (!slug) { lastCity = null; return; }
    const cSlug = slugify(slug);
    if (!cSlug || cSlug === lastCity) return;
    lastCity = cSlug;
    countEvent('city/' + cSlug, name || cSlug);
  };

  const trackHood = (citySlug, hoodName, hoodId, cityName) => {
    const cSlug = slugify(citySlug);
    const hSlug = slugify(hoodName) || slugify(hoodId) || String(hoodId || '').toLowerCase();
    if (!cSlug || !hSlug) return;
    const label = hoodName || hoodId || hSlug;
    const title = cityName ? `${cityName}: ${label}` : `${cSlug}: ${label}`;
    countEvent(`hood/${cSlug}/${hSlug}`, title);
  };

  const analytics = { slugify, countEvent, trackCity, trackHood };

  window.AtlasBoot = { lang, ui: d.dataset.ui, mode: d.dataset.mode, setMode, get, put, norm, CODES, analytics };
})();
