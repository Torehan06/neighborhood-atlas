/* Capability module: building age and earthquake code, floors and era estimates (manifest features building_age, earthquake_code).
   Registers layers and a profile block with the one city page (ui/city-core.js). */
(()=>{
const I=window.I18n,nf=n=>I.n(n),on=f=>AtlasCore.features[f]?.available;
const ERA_C={R:'#b5a46a',G:'#c7522a',O:'#6b4226',A:'#e5c185',K:'#74a892',T:'#3d5a80',S:'#008080',V:'#9bc53d',U:'#e63946',I:'#555',C:'#8d6cab'};
const eraName=k=>(k==='T'?'TOKİ · ':'')+I.t('terms.'+k);
function sky(p){
  const W=380,H=120,fl=[['Homes',p.floors.typ],['Tallest',p.floors.max],['Shops/offices',p.floors.biz]];const m=Math.max(20,...fl.map(x=>x[1]));
  return `<svg class="sky" viewBox="0 0 ${W} ${H}" aria-label="${I.esc(I.t('ankara.building_heights'))}">${fl.map(([n,v],i)=>{const h=Math.max(4,(H-30)*v/m),x=20+i*125,w=90;let win='';for(let k=1;k<Math.min(v,40);k++){const y=H-18-k*(H-30)/m;win+=`<line x1="${x+8}" x2="${x+w-8}" y1="${y}" y2="${y}" stroke="var(--bg)" stroke-width="1" opacity=".5"/>`}return `<rect x="${x}" y="${H-18-h}" width="${w}" height="${h}" fill="${i==1?'var(--acc)':'var(--ink)'}" rx="2"/>${win}<text x="${x+w/2}" y="${H-18-h-5}" text-anchor="middle" font-size="13" font-weight="700" fill="var(--ink)">${v} ${I.esc(I.t('ankara.fl'))}</text><text x="${x+w/2}" y="${H-3}" text-anchor="middle" font-size="12" fill="var(--mute)">${n}</text>`}).join('')}</svg>`;
}
AtlasCore.register({
  layers(ctx){
    // These layers read the ABB building report fields (urban, floors, era), which only come with the
    // earthquake-code data; other cities with building_age draw their own building-age layers.
    if(!on('building_age')||!on('earthquake_code'))return [];
    const D=ctx.raw;
    return [
  {grp:'buildings',id:'bldg',label:I.t('ankara.buildings_per_km'),tag:'ABB',v:f=>f.urban.bldg_km2,fmt:nf},
  {grp:'buildings',id:'pre07',label:I.t('ankara.buildings_from_before_the_2007_earthquak'),tag:'ABB',v:f=>f.urban.pre2007,fmt:v=>I.pct(v),steps:[10,25,40,55,70,85,101]},
  {grp:'buildings',id:'code18',label:I.t('ankara.buildings_under_the_2018_earthquake_code'),tag:'ABB',v:f=>f.urban.code2018,fmt:v=>I.pct(v),steps:[1,2,5,10,20,30,101]},
  {grp:'buildings',id:'osmdone',label:I.t('ankara.osm_building_completeness_osm_abb_count'),tag:'OSM + ABB',v:f=>f.urban.osm_done,fmt:v=>I.pct(v),steps:[20,40,60,70,85,95,101]},
  {grp:'buildings',id:'fl',label:I.t('ankara.typical_floors_homes'),tag:'OSM / estimate',v:f=>f.floors.typ,fmt:v=>v+' fl',steps:[2,4,6,8,10,13,99]},
  {grp:'buildings',id:'fmax',label:I.t('ankara.tallest_common_buildings'),tag:'OSM / estimate',v:f=>f.floors.max,fmt:v=>v+' fl',steps:[4,8,12,16,20,30,99]},
  {grp:'buildings',id:'biz',label:I.t('ankara.typical_commercial_floors'),tag:'estimate',v:f=>f.floors.biz,fmt:v=>v+' fl',steps:[1,2,3,5,7,12,99]},
  {grp:'ankara.estimates_and_models',id:'era',label:I.t('ankara.dominant_building_era'),tag:'estimate',cat:f=>f.era.split('/')[0],cats:()=>Object.keys(D.eras).map(k=>[k,eraName(k),ERA_C[k]])},
  {grp:'ankara.estimates_and_models',id:'renew',label:I.t('ankara.urban_renewal_intensity'),tag:'estimate',cat:f=>String(f.renewal),cats:()=>[['0','None','#e9e4d8'],['1','Some','#f2b14f'],['2','Major','#c7161f']]},
    ].map(ctx.L);
  },
  profile(ctx,p){
    if(!on('building_age')||!p.floors||!p.urban)return '';
    const u=p.urban,esc=I.esc;
    let h=`<h3>${esc(I.t('ankara.building_heights'))} <span class="est">${p.est_src?.includes('osm')?'OSM':esc(I.t('atlas.tag.estimate'))}</span></h3>${sky(p)}
  <p class="small mute">${esc(p.era.split('/').map(eraName).join(' · '))} · ${esc(I.t('terms.renew'))} — ${esc(I.t('terms.'+['none','some','major'][p.renewal]))}${p.ses!=null?` · ${esc(I.t('terms.wealth'))} ${I.n(p.ses)}/5`:''}</p>`;
    h+=`<div class="kpis"><div><b>${u.pre2007==null?'–':u.pre2007+'%'}</b><span>${esc(I.t('ankara.built_before_the_2007_earthquake_code'))}${u.code2018!=null?` · ${u.code2018}${esc(I.t('ankara.under_the_2018_code'))}`:''}</span></div></div>`;
    if(u.osm_done<70)h+=`<p class="small mute">${esc(I.t('ankara.osm_has_only'))} ${u.osm_done}${esc(I.t('ankara.of_the_buildings_abb_counts_here_so_foot'))}</p>`;
    return h;
  },
  eraName
});
})();
