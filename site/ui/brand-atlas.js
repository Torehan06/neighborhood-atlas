/* The Atlas side of the shared product strip (site/shared/brand/v1): mounts the strip on every Atlas page with the city picker,
   and the switch to Transit Reach for the current city, selected neighbourhood, language and mode.
   Cities come from cities.json (all pages); nothing here is keyed on a city slug. */
(() => {
  const host = document.getElementById('brand');
  if (!host || !window.Brand || !window.I18n) return;
  const I = window.I18n, DL = window.AtlasDeepLink;
  const root = new URL('../', document.currentScript.src);
  const rel = location.pathname.startsWith(root.pathname) ? location.pathname.slice(root.pathname.length).split('/')[0] : '';
  let names = {}, cities = [], bar = null, slug = '';
  const q = () => { const u = new URLSearchParams(location.search), o = new URLSearchParams(); for (const k of ['lang', 'mode']) if (u.get(k)) o.set(k, u.get(k)); const s = o.toString(); return s ? '?' + s : ''; };
  const cityName = s => (I.has('city.' + s) ? I.t('city.' + s) : names[s] || s);
  const mode = () => document.documentElement.dataset.mode || undefined;
  const reachId = () => window.AtlasCore?.features?.reach?.id || null;
  const labels = () => ({ atlas: I.t('brand.atlas'), transit: I.t('brand.transit'), nav: I.t('brand.nav'), picker: I.t('brand.picker'), search: I.t('brand.search'), none: I.t('brand.none') });
  const items = () => cities.map(c => ({ id: c.slug, label: cityName(c.slug), sub: c.cc ? I.region(c.cc) : c.country, group: Brand.continentOf({ id: c.slug, country: c.country }), keys: [c.name, c.country] }));
  /* the Transit Reach link for where the visitor is: the selected neighbourhood, else the city, else Transit Reach itself */
  function transitHref() {
    const core = window.AtlasCore, rid = reachId();
    if (slug && rid) {
      const sel = core?.ctx?.sel, p = sel && core.ctx.byId?.[sel]?.p;
      const u = p && core.trHref ? core.trHref(p) : null;
      return u || DL.trCityUrl({ reachId: rid, lang: I.lang, mode: mode() });
    }
    return slug ? null : DL.trCityUrl({ lang: I.lang, mode: mode() });
  }
  /* the experimental tab, opened on the selected neighbourhood, else on the city */
  function elsewhereHref() {
    const sel = slug && window.AtlasCore?.ctx?.sel;
    return `${root.href}elsewhere/${q()}${slug ? `#${slug}${sel ? '/' + encodeURIComponent(sel) : ''}` : ''}`;
  }
  const extra = () => ({ id: 'elsewhere', label: 'Elsewhere', badge: I.t('brand.experimental'), href: elsewhereHref });
  const footer = () => ({ label: I.t('brand.more'), href: DL.trCityUrl({ lang: I.lang, mode: mode() }) });
  function mount() {
    bar = Brand.mount(host, {
      product: 'atlas', labels: labels(), lang: I.lang, items: items(), value: slug || null,
      homeHref: root.href + q(),
      href: { transit: transitHref }, extra: extra(),
      onPick: s => { location.href = `${root.href}${s}/${q()}`; },
      footer: footer(),
    });
    // a city page selects neighbourhoods and changes mode after the strip is up; the link is read when it is used, so only labels need a refresh
  }
  const redraw = () => { if (bar) { bar.setLang(I.lang); bar.setLabels(labels()); bar.setExtra?.(extra()); bar.setItems(items()); } };
  Promise.all([I.load(['common', 'cities']), fetch(new URL('cities.json', root), { cache: 'no-cache' }).then(r => r.json()).catch(() => ({ cities: [], names: {} }))]).then(([, cl]) => {
    cities = cl.cities || []; names = cl.names || {};
    slug = cities.some(c => c.slug === rel) ? rel : '';
    mount();
  });
  addEventListener('atlas-lang', redraw);
  addEventListener('atlas-city', () => bar && bar.refresh());
})();
