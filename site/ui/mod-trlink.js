/* Capability module: link to Transit Reach (manifest feature "transit_reach_link", available where the city is in the shared reach dataset).
   One line in the neighbourhood profile: a link that opens Transit Reach on the same city, zoomed to this neighbourhood, in the same language,
   and at most one number: the share of the city's residents within 800 m on foot of a station, read from the shared reach dataset's reference
   values (the number Transit Reach shows for the city). Station and line analysis stays in Transit Reach; the neighbourhood profile stays here. */
(() => {
const I = window.I18n, esc = I.esc, DL = window.AtlasDeepLink;
const feat = () => AtlasCore.features.transit_reach_link;
let share, loading;
function loadShare() {
  const id = AtlasCore.features.reach?.id;
  if (loading || !id) return;
  loading = fetch(`../reach/${AtlasCore.features.reach.version || 'v1'}/${id}/manifest.json`, { cache: 'no-cache' }).then(r => r.json()).then(m => {
    share = DL.checkShare(m, 800);
    document.querySelectorAll('.tr-link .tr-num').forEach(el => { el.textContent = numText(); });
  }).catch(() => { share = null; });
}
const numText = () => (share == null ? '' : I.t('reach.tr.share', { pct: I.pct(100 * share, 0), city: AtlasCore.ctx.cityName(AtlasCore.ctx.C.slug) }));
function href(ctx, p) {
  const rid = AtlasCore.features.reach?.id, f = ctx.byId[p.id];
  if (!rid || !f) return null;
  const b = f.layer.getBounds(), c = AtlasCore.reach?.centroids?.();
  const k = c ? c.ids.indexOf(p.id) : -1;
  const lon = k >= 0 ? c.xy[2 * k] : b.getCenter().lng, lat = k >= 0 ? c.xy[2 * k + 1] : b.getCenter().lat;
  return DL.trUrl({ reachId: rid, lon, lat, bbox: [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()], name: p.en || p.name, unitId: p.id, lang: I.lang, mode: document.documentElement.dataset.mode });
}
AtlasCore.trHref = p => href(AtlasCore.ctx, p);   // the product switcher in the page strip uses the same link for the selected neighbourhood
AtlasCore.register({
  profile(ctx, p) {
    if (!feat()?.available) return '';
    const u = href(ctx, p);
    if (!u) return '';
    loadShare();
    return `<p class="small tr-link" data-feature="transit_reach_link"><a href="${esc(u)}" target="_blank" rel="noopener">${esc(I.t('reach.tr.link'))} ↗</a> <span class="mute tr-num">${esc(numText())}</span></p>`;
  },
});
})();
