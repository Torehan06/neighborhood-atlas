/* Neighbourhood atlas: internationalisation runtime.

   One system for every page. Text lives in locale files (site/i18n/locales/<lang>/<namespace>.json), never in
   per-language copies of a page. English is the source language and the fallback for any missing key.

   Messages are plain strings with two kinds of placeholders:
     {name}                                   a value (numbers are formatted for the locale, strings are used as given)
     {n, plural, one {# item} other {# items}}  plural by the language's own rules (# = the formatted number)
     {k, select, a {…} b {…} other {…}}       pick by a string value
   Names of places, establishments, parties and people are passed in as values and never translated.

   Numbers, percentages, currencies, units, dates, lists and sort order all go through Intl for the active locale.

   API (window.I18n):
     await I18n.load(['common','home'])   load namespaces for the active language (and English as fallback)
     I18n.t(key, params)                  text (params are not escaped)      I18n.th(key, params)  HTML (params escaped)
     I18n.has(key)                        true if the key exists in English
     I18n.apply(root)                     fill [data-i18n], [data-i18n-html], [data-i18n-attr]
     await I18n.setLang(code)             switch language, update <html lang dir>, URL and storage, fire 'atlas-lang'
     I18n.n / pct / signed / cur / unit / date / list / region / collator / fold   locale-aware formatting
*/
(() => {
  const LANGS = [
    // code, native name, English name, direction
    ['en', 'English', 'English', 'ltr'], ['tr', 'Türkçe', 'Turkish', 'ltr'], ['fr', 'Français', 'French', 'ltr'],
    ['kk', 'Қазақша', 'Kazakh', 'ltr'], ['de', 'Deutsch', 'German', 'ltr'], ['es', 'Español', 'Spanish', 'ltr'],
    ['it', 'Italiano', 'Italian', 'ltr'], ['ja', '日本語', 'Japanese', 'ltr'], ['nl', 'Nederlands', 'Dutch', 'ltr'],
    ['sv', 'Svenska', 'Swedish', 'ltr'], ['ru', 'Русский', 'Russian', 'ltr'], ['ca', 'Català', 'Catalan', 'ltr'],
    ['pt', 'Português', 'Portuguese', 'ltr'], ['ko', '한국어', 'Korean', 'ltr'], ['zh-Hans', '简体中文', 'Chinese (Simplified)', 'ltr'],
    ['zh-Hant', '繁體中文', 'Chinese (Traditional)', 'ltr'], ['ar', 'العربية', 'Arabic', 'rtl'], ['pl', 'Polski', 'Polish', 'ltr'],
    ['uk', 'Українська', 'Ukrainian', 'ltr'], ['el', 'Ελληνικά', 'Greek', 'ltr'], ['ro', 'Română', 'Romanian', 'ltr'],
    ['id', 'Bahasa Indonesia', 'Indonesian', 'ltr'], ['hi', 'हिन्दी', 'Hindi', 'ltr'], ['fa', 'فارسی', 'Persian', 'rtl'],
    ['cs', 'Čeština', 'Czech', 'ltr'], ['hu', 'Magyar', 'Hungarian', 'ltr'],
  ].map(([code, native, english, dir]) => ({ code, native, english, dir }));
  const BY = Object.fromEntries(LANGS.map(l => [l.code, l]));
  const ALIAS = { 'zh': 'zh-Hans', 'zh-cn': 'zh-Hans', 'zh-sg': 'zh-Hans', 'zh-tw': 'zh-Hant', 'zh-hk': 'zh-Hant', 'zh-mo': 'zh-Hant',
    'pt-br': 'pt', 'pt-pt': 'pt', 'jp': 'ja', 'kz': 'kk', 'gr': 'el', 'se': 'sv', 'ua': 'uk', 'cz': 'cs' };
  const norm = c => {
    if (!c) return null; const s = String(c).trim(), l = s.toLowerCase();
    return BY[s] ? s : ALIAS[l] || (LANGS.find(x => x.code.toLowerCase() === l) || LANGS.find(x => x.code.toLowerCase() === l.split('-')[0]) || {}).code || null;
  };
  // where the runtime lives, so locale files resolve from any page depth
  const SRC = document.currentScript ? document.currentScript.src : location.href;
  const BASE = new URL('locales/', SRC).href;

  const state = { lang: 'en', dict: {}, en: {}, ns: new Set(), listeners: new Set() };
  const boot = window.AtlasBoot && window.AtlasBoot.lang;
  state.lang = norm(boot) || 'en';

  /* ---------- loading ---------- */
  const cache = new Map();
  const fetchNs = (lang, ns) => {
    const k = lang + '/' + ns;
    if (!cache.has(k)) cache.set(k, fetch(`${BASE}${lang}/${ns}.json`).then(r => r.ok ? r.json() : {}).catch(() => ({})));
    return cache.get(k);
  };
  let queue = Promise.resolve();   // loads run one after another, so a slow early call can never overwrite a later, fuller one
  const load = namespaces => (queue = queue.then(() => doLoad(namespaces)));
  async function doLoad(namespaces) {
    const list = [].concat(namespaces || []);
    list.forEach(n => state.ns.add(n));
    const all = [...state.ns];
    const [en, cur] = await Promise.all([
      Promise.all(all.map(n => fetchNs('en', n))),
      state.lang === 'en' ? null : Promise.all(all.map(n => fetchNs(state.lang, n))),
    ]);
    state.en = Object.assign({}, ...en);
    state.dict = cur ? Object.assign({}, ...cur) : state.en;
    return I18n;
  }

  /* ---------- formatting helpers ---------- */
  const loc = () => state.lang;
  const memo = new Map();
  const nfo = (key, make) => { const k = state.lang + '|' + key; let f = memo.get(k); if (!f) { try { f = make(); } catch (e) { f = make(true); } memo.set(k, f); } return f; };
  const NF = (o) => nfo('n' + JSON.stringify(o), (fb) => new Intl.NumberFormat(fb ? 'en' : loc(), o));
  const isNum = v => typeof v === 'number' && isFinite(v);
  const n = (v, d = 0, o) => isNum(v) ? NF({ maximumFractionDigits: d, minimumFractionDigits: d, ...o }).format(v) : '–';
  const pct = (v, d = 0) => isNum(v) ? NF({ style: 'percent', maximumFractionDigits: d, minimumFractionDigits: d }).format(v / 100) : '–';
  const signed = (v, d = 1) => isNum(v) ? NF({ maximumFractionDigits: d, minimumFractionDigits: d, signDisplay: 'exceptZero' }).format(v) : '–';
  // compact: 12.3K / 4,5 Mio. / 1,2 млн …
  const compact = (v, d = 1) => isNum(v) ? NF({ notation: 'compact', maximumFractionDigits: d }).format(v) : '–';
  const NARROW = new Set(['USD', 'EUR', 'GBP', 'JPY', 'KRW', 'TRY', 'SEK', 'DKK', 'INR', 'CNY']);
  // cur(1234, 'try') -> "₺1,234"; { compact: true } -> "₺1.2K"; { cap: 200000 } -> "$200K+"
  const cur = (v, code, o = {}) => {
    if (!isNum(v)) return '–';
    if (o.cap && v >= o.cap) return cur(o.cap, code, { ...o, cap: 0 }) + '+';
    const c = String(code || 'USD').toUpperCase();
    const opt = { style: 'currency', currency: c, currencyDisplay: NARROW.has(c) ? 'narrowSymbol' : 'symbol', maximumFractionDigits: o.compact ? (v >= 1e6 && v < 1e7 ? 1 : 0) : 0 };
    if (o.compact && v >= 1000) { opt.notation = 'compact'; if (v < 1e6) opt.maximumFractionDigits = 0; }
    try { return NF(opt).format(v); } catch (e) { return NF({ ...opt, currencyDisplay: 'symbol' }).format(v); }
  };
  // unit(12.5, 'kilometer') uses CLDR unit names ("12.5 km", "12,5 км", "12.5キロメートル")
  const unit = (v, u, d = 0, display = 'short') => isNum(v) ? NF({ style: 'unit', unit: u, unitDisplay: display, maximumFractionDigits: d, minimumFractionDigits: d }).format(v) : '–';
  const pp = (v, d = 1) => isNum(v) ? (has('common.unit.pp') ? t('common.unit.pp', { v: signed(v, d) }) : signed(v, d) + ' pp') : '–';
  const dist = m => isNum(m) ? (m >= 1000 ? unit(m / 1000, 'kilometer', 1) : unit(Math.round(m), 'meter', 0)) : '–';
  const m2 = (v, d = 0) => isNum(v) ? (has('common.unit.m2') ? t('common.unit.m2', { v: n(v, d) }) : n(v, d) + ' m²') : '–';
  const km2 = (v, d = 2) => isNum(v) ? (has('common.unit.km2') ? t('common.unit.km2', { v: n(v, d) }) : n(v, d) + ' km²') : '–';
  const perKm2 = (v, d = 0) => isNum(v) ? (has('common.unit.per_km2') ? t('common.unit.per_km2', { v: n(v, d) }) : n(v, d) + '/km²') : '–';
  const mins = v => isNum(v) ? unit(Math.round(v), 'minute', 0) : '–';
  const temp = (v, d = 1) => isNum(v) ? unit(v, 'celsius', d) : '–';
  const tempDelta = (v, d = 1) => isNum(v) ? NF({ style: 'unit', unit: 'celsius', unitDisplay: 'short', signDisplay: 'exceptZero', maximumFractionDigits: d, minimumFractionDigits: d }).format(v) : '–';
  const year = y => isNum(y) ? NF({ useGrouping: false, maximumFractionDigits: 0 }).format(y) : String(y ?? '');
  const DF = (o) => nfo('d' + JSON.stringify(o), (fb) => new Intl.DateTimeFormat(fb ? 'en' : loc(), o));
  const date = (d, o = { dateStyle: 'long' }) => { const x = d instanceof Date ? d : new Date(d); return isNaN(x) ? '' : DF(o).format(x); };
  const list = (a, type = 'conjunction') => nfo('l' + type, (fb) => new Intl.ListFormat(fb ? 'en' : loc(), { style: 'long', type })).format(a);
  const region = code => { try { return nfo('dn-r', (fb) => new Intl.DisplayNames(fb ? 'en' : loc(), { type: 'region' })).of(code) || code; } catch (e) { return code; } };
  const collator = () => nfo('coll', (fb) => new Intl.Collator(fb ? 'en' : loc(), { numeric: true, sensitivity: 'base' }));
  // search folding: case, accents and the Turkish dotless i, using the locale's own lower-casing
  const fold = s => String(s ?? '').toLocaleLowerCase(loc()).normalize('NFD').replace(/\p{M}/gu, '').replace(/ı/g, 'i').replace(/ß/g, 'ss');
  const plural = (v) => nfo('pr', (fb) => new Intl.PluralRules(fb ? 'en' : loc())).select(v);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  /* ---------- messages ---------- */
  function close(s, i) { let d = 0; for (let j = i; j < s.length; j++) { if (s[j] === '{') d++; else if (s[j] === '}' && --d === 0) return j; } return s.length - 1; }
  function render(msg, p, html) {
    if (typeof msg !== 'string' || msg.indexOf('{') < 0) return msg;
    let out = '', i = 0;
    while (i < msg.length) {
      const c = msg[i];
      if (c !== '{') { out += c; i++; continue; }
      const end = close(msg, i), inner = msg.slice(i + 1, end); i = end + 1;
      const c1 = inner.indexOf(',');
      if (c1 < 0) { const v = p[inner.trim()]; out += v == null ? '' : isNum(v) ? n(v, Number.isInteger(v) ? 0 : 1) : html ? esc(v) : String(v); continue; }
      const name = inner.slice(0, c1).trim(), rest = inner.slice(c1 + 1), c2 = rest.indexOf(','), kind = rest.slice(0, c2).trim(), opts = rest.slice(c2 + 1);
      const table = {}; let j = 0;
      while (j < opts.length) {
        while (j < opts.length && /\s/.test(opts[j])) j++;
        let k = j; while (k < opts.length && opts[k] !== '{' && !/\s/.test(opts[k])) k++;
        const sel = opts.slice(j, k); while (k < opts.length && opts[k] !== '{') k++;
        if (k >= opts.length) break; const e2 = close(opts, k); table[sel] = opts.slice(k + 1, e2); j = e2 + 1;
      }
      const v = p[name]; let body;
      if (kind === 'plural') { const num = Number(v); body = table['=' + num] ?? table[plural(num)] ?? table.other ?? ''; body = body.replaceAll('#', n(num, Number.isInteger(num) ? 0 : 1)); }
      else body = table[String(v)] ?? table.other ?? '';
      out += render(body, p, html);
    }
    return out;
  }
  const raw = key => state.dict[key] ?? state.en[key];
  const missing = new Set();
  function t(key, p = {}) {
    const m = raw(key);
    if (m == null) { if (!missing.has(key)) { missing.add(key); if (/[?&]i18n=debug/.test(location.search)) console.warn('i18n: missing', key); } return key; }
    return render(m, p, false);
  }
  const th = (key, p = {}) => { const m = raw(key); return m == null ? esc(key) : render(m, p, true); };
  const has = key => state.en[key] != null;

  /* ---------- DOM ---------- */
  function apply(root = document) {
    root.querySelectorAll('[data-i18n]').forEach(el => { el.textContent = t(el.dataset.i18n, el.dataset.i18nParams ? JSON.parse(el.dataset.i18nParams) : {}); });
    root.querySelectorAll('[data-i18n-html]').forEach(el => { el.innerHTML = th(el.dataset.i18nHtml, el.dataset.i18nParams ? JSON.parse(el.dataset.i18nParams) : {}); });
    root.querySelectorAll('[data-i18n-attr]').forEach(el => {
      for (const pair of el.dataset.i18nAttr.split(';')) { const [a, k] = pair.split(':').map(s => s.trim()); if (a && k) el.setAttribute(a, t(k)); }
    });
  }

  /* Each script gets a font that covers it; Latin, Cyrillic and Greek are covered by the page's own font. */
  const FONT = { ar: 'IBM+Plex+Sans+Arabic:wght@400;600', fa: 'IBM+Plex+Sans+Arabic:wght@400;600', ja: 'Noto+Sans+JP:wght@400;600', ko: 'Noto+Sans+KR:wght@400;600',
    'zh-Hans': 'Noto+Sans+SC:wght@400;600', 'zh-Hant': 'Noto+Sans+TC:wght@400;600', hi: 'Noto+Sans+Devanagari:wght@400;600' };
  function font(lang) {
    document.getElementById('atlas-lang-font')?.remove();
    if (!FONT[lang]) return;
    const l = document.createElement('link'); l.id = 'atlas-lang-font'; l.rel = 'stylesheet';
    l.href = `https://fonts.googleapis.com/css2?family=${FONT[lang]}&display=swap`; document.head.append(l);
  }
  function setDoc(lang) {
    const d = document.documentElement; d.lang = lang; d.dir = BY[lang].dir; font(lang);
  }

  async function setLang(code, { persist = true, url = true } = {}) {
    const lang = norm(code) || 'en'; state.lang = lang; memo.clear();
    setDoc(lang);
    if (persist) { try { localStorage.setItem('atlas-lang', lang); } catch (e) { } }
    if (url) { const u = new URL(location.href); u.searchParams.set('lang', lang); history.replaceState(history.state, '', u); }
    await load([]);
    apply();
    dispatchEvent(new CustomEvent('atlas-lang', { detail: { lang } }));
    return lang;
  }

  const I18n = {
    LANGS, norm, load, t, th, has, apply, setLang, n, pct, signed, compact, cur, unit, pp, dist, m2, km2, perKm2, mins, temp, tempDelta, year, date, list, region, collator, fold, plural, esc,
    get lang() { return state.lang; }, get dir() { return BY[state.lang].dir; }, get info() { return BY[state.lang]; }, get keys() { return Object.keys(state.en); },
  };
  setDoc(state.lang);
  window.I18n = I18n;
})();
