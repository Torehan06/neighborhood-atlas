/* Capability module: estimated age, under-18 proxy and area layers (manifest feature age). */
(()=>{
const I=window.I18n,nf=n=>I.n(n),esc=I.esc,on=f=>AtlasCore.features[f]?.available&&shape(f);
const shape=f=>!['age','political_history','rent'].includes(f)||(AtlasCore.ctx.C?.ext||[]).includes(f);
const AGEC={low:I.t('ankara.low_confidence'),district:I.t('ankara.district_average')};
AtlasCore.register({
  layers(ctx){
    if(!on('age'))return [];
    return [
  {grp:'people',id:'medage',label:I.t('ankara.median_age_estimated'),tag:'model',v:f=>f.age&&f.age.conf!=='district'?f.age.median:null,fmt:v=>Math.round(v)+' yrs'},
  {grp:'people',id:'old65',label:I.t('ankara.aged_65_estimated'),tag:'model',v:f=>f.age&&f.age.conf!=='district'?f.age.p65:null,fmt:v=>I.pct(v)},
  {grp:'people',id:'kids',label:I.t('ankara.under_18_share_proxy'),tag:'measured',v:f=>f.adult_share==null||f.adult_share<45||f.pop<2000?null:100-f.adult_share,fmt:v=>I.pct(v)},
  {grp:'people',id:'area',label:I.t('atlas.compare.row.area'),tag:'measured',v:f=>f.area_km2,fmt:v=>v<10?I.n(v,2):I.n(v,0)},
    ].map(ctx.L);
  },
  profileTop(ctx,p){
    if(!on('age')||!p.age)return '';
    const kids=p.adult_share!=null&&p.adult_share>=45&&p.pop>=2000?100-p.adult_share:null;
    return `<div class="kpis"><div><b>~${Math.round(p.age.median)}</b><span>${esc(I.t('ankara.median_age'))} <i class="estt">${esc(I.t('ankara.estimated'))}${AGEC[p.age.conf]||''}</i></span></div>
   <div><b>~${I.pct(p.age.p65)}</b><span>${esc(I.t('ankara.aged_65'))} <i class="estt">${esc(I.t('ankara.estimated'))}${AGEC[p.age.conf]||''}</i></span></div>
   ${kids==null?'':`<div><b>${I.pct(kids)}</b><span>${esc(I.t('ankara.under_18_proxy'))}</span></div>`}</div>${p.age.check&&p.age.conf!=='district'?`<p class="small mute age-check">⚠ ${esc(I.t('atlas.age_check'))}</p>`:''}`;
  }
});
})();
