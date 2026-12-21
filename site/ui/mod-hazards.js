/* Capability module: flood call-outs and distance to the nearest active fault (manifest feature hazards). */
(()=>{
const I=window.I18n,nf=n=>I.n(n),on=f=>AtlasCore.features[f]?.available;
AtlasCore.register({
  layers(ctx){
    if(!on('hazards'))return [];
    return [
  {grp:'land',id:'flood',label:I.t('ankara.flood_callouts_per_1_000_residents_2017_'),tag:'measured',v:f=>f.hazard?.flood_per1k??null,fmt:v=>I.n(v,1)},
  {grp:'land',id:'fault',label:I.t('ankara.distance_to_nearest_mapped_active_fault'),tag:'measured',v:f=>f.hazard?.fault_km??null,fmt:v=>I.n(v,1)+' km'},
    ].map(ctx.L);
  },
  profile(ctx,p){
    const z=p.hazard;if(!on('hazards')||!z||!p.pop)return '';
    return `<h3>${I.esc(I.t('ankara.land_and_hazards'))} <span class="est">${I.esc(I.t('atlas.tag.measured'))}</span></h3><div class="kpis">
   <div><b>${nf(z.flood_calls)}</b><span>${I.esc(I.t('ankara.fire_brigade_flood_callouts_since_2017'))}${z.flood_per1k!=null?` · ${I.n(z.flood_per1k,1)} ${I.esc(I.t('ankara.per_1_000_residents'))}`:''}</span></div>
   <div><b>${z.fault_km==null?'–':I.n(z.fault_km,1)+' km'}</b><span>${I.esc(I.t('ankara.to_the_nearest_mapped_active_fault'))}</span></div></div>`;
  }
});
})();
