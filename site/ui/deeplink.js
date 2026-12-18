/* Deep links between the Atlas and Transit Reach: pure functions, no DOM, so a Node test can run them.
   Atlas -> Transit Reach:  <TR>#city=<reach id>&at=<lon>,<lat>&bb=<w>,<s>,<e>,<n>&nm=<name>&nb=<unit id>&lang=<xx>&mode=<m>&from=atlas
   Transit Reach -> Atlas:  <Atlas>/<slug>/?at=<lon>,<lat>&lang=<xx>&mode=<m>   (the page selects the neighbourhood that contains the point)
   City ids: the Atlas slug is the Transit Reach id unless data/reach-cities.json "map" says otherwise (newyork -> new-york). */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.AtlasDeepLink = api;
})(typeof self !== 'undefined' ? self : this, function () {
  const TR = 'https://torehan06.github.io/transit-reach/';
  const ATLAS = 'https://torehan06.github.io/neighborhood-atlas/';
  const r5 = v => Math.round(v * 1e5) / 1e5;
  const num = v => typeof v === 'number' && isFinite(v);

  /** Transit Reach URL for a neighbourhood. `reachId` is the shared dataset id of the city. Returns null without a valid point. */
  function trUrl({ reachId, lon, lat, bbox, name, unitId, lang, mode, base = TR }) {
    if (!reachId || !num(lon) || !num(lat) || Math.abs(lat) > 90 || Math.abs(lon) > 180) return null;
    const p = new URLSearchParams();
    p.set('city', reachId);
    p.set('at', `${r5(lon)},${r5(lat)}`);
    if (Array.isArray(bbox) && bbox.length === 4 && bbox.every(num)) p.set('bb', bbox.map(r5).join(','));
    if (name) p.set('nm', String(name).slice(0, 80));
    if (unitId) p.set('nb', String(unitId).slice(0, 60));
    if (lang) p.set('lang', lang);
    if (mode) p.set('mode', mode);
    p.set('from', 'atlas');
    return base + '#' + p.toString();
  }

  /** Transit Reach URL for a whole city (no place), or for no city at all: language and mode still ride along. */
  function trCityUrl({ reachId, lang, mode, base = TR }) {
    const p = new URLSearchParams();
    if (reachId) p.set('city', reachId);
    if (lang) p.set('lang', lang);
    if (mode) p.set('mode', mode);
    p.set('from', 'atlas');
    return base + '#' + p.toString();
  }

  /** Atlas URL for a point (station), or null when the city has no Atlas page. `slug` is the Atlas slug. */
  function atlasUrl({ slug, lon, lat, lang, mode, base = ATLAS }) {
    if (!slug || !/^[a-z0-9-]+$/.test(slug) || !num(lon) || !num(lat)) return null;
    const p = new URLSearchParams();
    p.set('at', `${r5(lon)},${r5(lat)}`);
    if (lang) p.set('lang', lang);
    if (mode) p.set('mode', mode);
    return `${base}${slug}/?${p.toString()}`;
  }

  /** Atlas slug -> reach id. */
  const reachId = (slug, map) => (map && map[slug]) || slug;
  /** Reach id -> Atlas slug, or null when the Atlas lacks the city. `atlas` lists the Atlas slugs. */
  function atlasSlug(id, map, atlas) {
    const inv = Object.keys(map || {}).find(k => map[k] === id);
    const slug = inv || id;
    return atlas && atlas.includes(slug) ? slug : null;
  }

  /** "lon,lat" -> [lon, lat] or null. */
  function parsePoint(s) {
    if (typeof s !== 'string') return null;
    const a = s.split(',').map(Number);
    if (a.length !== 2 || !a.every(num) || Math.abs(a[1]) > 90 || Math.abs(a[0]) > 180) return null;
    return a;
  }

  function inRing(x, y, ring) {
    let c = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [xi, yi] = ring[i], [xj, yj] = ring[j];
      if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c;
    }
    return c;
  }
  function inPolygon(x, y, rings) {
    if (!rings.length || !inRing(x, y, rings[0])) return false;
    for (let k = 1; k < rings.length; k++) if (inRing(x, y, rings[k])) return false;
    return true;
  }
  /** Id of the unit (GeoJSON feature with properties.id) whose polygon contains [lon, lat], or null. */
  function unitAt(features, lon, lat) {
    for (const f of features) {
      const g = f.geometry;
      if (!g) continue;
      const polys = g.type === 'Polygon' ? [g.coordinates] : g.type === 'MultiPolygon' ? g.coordinates : [];
      if (polys.some(rings => inPolygon(lon, lat, rings))) return f.properties.id;
    }
    return null;
  }

  /** Share of residents within `metres` of a station by any mode, from a reach dataset manifest's `check` (the reference
      values of Transit Reach's published curves): the set of modes with the most residents, i.e. every mode the city has. */
  function checkShare(manifest, metres = 800) {
    const c = manifest && manifest.check;
    if (!c || !c.byModes || !(c.totalPopulation > 0)) return null;
    const k = c.distancesM.indexOf(metres);
    if (k < 0) return null;
    let best = 0;
    for (const v of Object.values(c.byModes)) best = Math.max(best, v.population[k]);
    return best / c.totalPopulation;
  }

  return { TR, ATLAS, trUrl, trCityUrl, atlasUrl, reachId, atlasSlug, parsePoint, unitAt, checkShare };
});
