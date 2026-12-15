/* Runs first, in <head>, before anything paints. One place for the three choices every visitor can make:
   - theme    dark (default) or light, remembered across the whole atlas
   - ui       "2" is the current look; ?ui=classic (or the footer link) switches back to the previous one, ?ui=new returns
   - language English by default; ?lang=xx or the language menu changes it, and the choice is remembered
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
  document.addEventListener('click', e => { if (e.target.closest('.theme')) setTheme(d.dataset.theme === 'dark' ? 'light' : 'dark', 1); });
  addEventListener('storage', e => { if (e.key === TK) setTheme(e.newValue === 'light' ? 'light' : 'dark'); });

  /* ui version: the redesign is switchable, so rolling back never needs a deploy */
  const uq = q.get('ui');
  if (uq === 'classic') put('atlas-ui', 'classic'); else if (uq === 'new' || uq === '2') put('atlas-ui', null);
  d.dataset.ui = get('atlas-ui') === 'classic' ? 'classic' : '2';

  /* language */
  const CODES = ['en', 'tr', 'fr', 'kk', 'de', 'es', 'it', 'ja', 'nl', 'sv', 'ru', 'ca', 'pt', 'ko', 'zh-Hans', 'zh-Hant', 'ar', 'pl', 'uk', 'el', 'ro', 'id', 'hi', 'fa', 'cs', 'hu'];
  const ALIAS = { zh: 'zh-Hans', 'zh-cn': 'zh-Hans', 'zh-sg': 'zh-Hans', 'zh-tw': 'zh-Hant', 'zh-hk': 'zh-Hant', 'zh-mo': 'zh-Hant', 'pt-br': 'pt', 'pt-pt': 'pt', jp: 'ja', kz: 'kk', gr: 'el', se: 'sv', ua: 'uk', cz: 'cs' };
  const norm = c => { if (!c) return null; const l = String(c).toLowerCase(); return CODES.find(x => x.toLowerCase() === l) || ALIAS[l] || CODES.find(x => x.toLowerCase() === l.split('-')[0]) || null; };
  let lang = norm(q.get('lang'));
  if (lang) put('atlas-lang', lang); else lang = norm(get('atlas-lang')) || 'en';
  d.lang = lang; d.dir = lang === 'ar' || lang === 'fa' ? 'rtl' : 'ltr';
  window.AtlasBoot = { lang, ui: d.dataset.ui, get, put, norm, CODES };
})();
