/* Capability module: commute model, station catchments and the Ankara rail block (manifest features commute, station_catchments). */
(()=>{
const I=window.I18n,pct=v=>I.pct(v),nf=n=>I.n(n),esc=I.esc,on=f=>AtlasCore.features[f]?.available;
const bars=(...a)=>AtlasCore.ctx.bars(...a);
let STL=[];
const chipsFor=(ctx,lines)=>lines.map(id=>{const L=ctx.raw.rail.find(r=>r.id===id);return `<span class="chip" style="background:${L?.color||'#555'}">${esc(L?.chip||id)}</span>`}).join(' ');
const bars2=(rows,max=100,hiN=0,cls='')=>`<div class="bars ${cls}">`+rows.map(([l,v,txt],i)=>`<div class="bar${i<hiN?' hi':''}"><span>${esc(l)}</span><span class="t"><i style="width:${Math.max(0,Math.min(1,(v??0)/max))*100}%"></i></span><em>${esc(txt??nf(v))}</em></div>`).join('')+'</div>';
AtlasCore.register({
  layers(ctx){
    const D=ctx.raw,out=[];
    if(on('commute'))out.push(
  {grp:'transit',id:'commute',label:I.t('ankara.commute_time_no_car'),tag:'model',sub:()=>Object.entries(D.dests),v:(f,s)=>f.commute[s],fmt:v=>v+' min'},
  {grp:'transit',id:'m5',label:I.t('ankara.minutes_saved_when_dikimevi_natoyolu_ope'),tag:'model',sub:()=>Object.entries(D.dests),v:(f,s)=>f.pop?(f.commute_built?.[s]!=null?f.commute[s]-f.commute_built[s]:0):null,fmt:v=>v+' min',steps:[0,1,3,5,8,12,99]},);
    if(on('station_catchments'))out.push(
  {grp:'transit',id:'resrailb',label:I.t('ankara.once_dikimevi_natoyolu_opens'),tag:'OSM + TÜİK',v:f=>f.access.rail800_built,fmt:pct,steps:[0,10,25,50,75,90,100]},
  {grp:'transit',id:'stops',label:I.t('ankara.bus_stops_per_km'),tag:'EGO',v:f=>f.area_km2>0.05?f.urban.bus_stops/f.area_km2:null,fmt:v=>I.n(v,1)},
  {grp:'transit',id:'railarea',label:I.t('ankara.area_within_800_m_of_rail'),tag:'model',v:f=>f.pop||f.rail.share800?f.rail.share800:null,fmt:v=>I.pct(v)},
  {grp:'transit',id:'stwalk',label:I.t('ankara.walk_to_nearest_station'),tag:'model',v:f=>f.rail.median_m,fmt:v=>v>=1000?(v/1000).toFixed(1)+' km':v+' m'},);
    return out.map(ctx.L);
  },
  aliases:()=>({rail:'railarea',walk:'stwalk',resrail:'rail',walkscore:'walk',greenpct:'green',bus300:'bus',turn:'turnout',cb23:{layer:'vote',sub:'2023cb2tur|Kemal Kılıçdaroğlu'}}),
  profile(ctx,p){
    if(!on('commute')||!p.rail||!p.commute)return '';
    const D=ctx.raw,a=p.access||{},u=p.urban||{};
    let h=`<h3>${esc(I.t('ankara.rail_and_commute'))} <span class="est">${esc(I.t('atlas.tag.model'))}</span></h3>
  <p class="small">${esc(I.t('ankara.nearest_station'))} <b>${esc(p.rail.nearest)}</b> ${chipsFor(ctx,p.rail.lines)} ${esc(I.t('ankara.typical_walk'))} ${I.dist(p.rail.median_m)} · ${p.rail.share800}${esc(I.t('ankara.of_the_area_within_800_m'))}</p>
  ${bars2(Object.entries(D.dests).map(([k,n])=>[n,p.commute[k],I.mins(p.commute[k])]),90)}`;
    if(p.pop){
      h+=`<div class="kpis"><div><b>${u.bus_stops==null?'–':nf(u.bus_stops)}</b><span>${esc(I.t('ankara.ego_bus_stops'))}</span></div><div><b>${a.rail800_built!=null&&a.rail800_built!==a.rail800?I.pct(a.rail800_built):I.t('controls.unchanged')}</b><span>${esc(I.t('ankara.800_m_once_dikimevi_natoyolu_opens'))}</span></div></div>`;
      const g=Object.entries(D.dests).filter(([k])=>p.commute_built?.[k]!=null).map(([k,n])=>`${esc(n)} ${p.commute[k]} → ${p.commute_built[k]} min`);
      if(g.length)h+=`<p class="small">${esc(I.t('ankara.when_dikimevi_natoyolu_opens'))} <span class="est">${esc(I.t('atlas.tag.model'))}</span>: ${g.join(' · ')}</p>`;
    }
    return h;
  },
  compareRows(ctx){
    const D=ctx.raw,r=[];
    if(on('commute')&&D.dests)r.push(...Object.entries(D.dests).map(([k,n])=>['→ '+n,p=>p.commute?.[k]??null,v=>v==null?'–':I.mins(v),-1]));
    return r;
  },
  exploreViews(ctx){
    if(!on('station_catchments'))return [];
    return [{id:'stations',label:()=>I.t('controls.stations'),
      html(ctx){
        const D=ctx.raw,S=D.stations.slice().sort((a,b)=>b.p800-a.p800),lp=Object.entries(D.lines_pop).sort((a,b)=>b[1]-a[1]),lm=Math.max(...lp.map(x=>x[1]));
        const lname=id=>D.rail.find(r=>r.id===id)?.name||id;
        STL=S;
        return `<div class="kpis"><div><b>${I.pct(D.cover.open)}</b><span>${esc(I.t('ankara.of_residents_live_800_m_from_a_running_s'))}</span></div><div><b>${I.pct(D.cover.built)}</b><span>${esc(I.t('ankara.once_dikimevi_natoyolu_opens_201'))}</span></div><div><b>${I.pct(D.cover.bus300)}</b><span>${esc(I.t('ankara.live_300_m_from_a_bus_stop'))}</span></div><div><b>${S.length}</b><span>${esc(I.t('ankara.stations_interchanges_counted_once'))}</span></div></div>
    <h3>${esc(I.t('ankara.residents_within_800_m_by_line'))} <span class="est">${esc(I.t('ankara.osm_t_i_k'))}</span></h3>${bars2(lp.map(([id,n])=>[lname(id),n,nf(n)]),lm,0,'w')}
    <h3>${esc(I.t('ankara.every_station'))} <span class="est">${esc(I.t('ankara.residents_800_m_1_5_km'))}</span></h3><ol class="lst" id="stl">${S.map((s,i)=>`<li><button data-st="${i}"><b>${i+1}</b><span>${esc(s.n)} ${chipsFor(ctx,s.l)}${s.s!=='open'?` <span class="est">${esc(I.t('ankara.under_construction'))}</span>`:''}<br><span class="mute small">${esc(ctx.byId[s.m]?.p.name||'')}</span></span><span>${nf(s.p800)}<br><span class="mute small">${nf(s.p1500)}</span></span></button></li>`).join('')}</ol>`;
      },
      bind(ctx){document.querySelector('#stl').onclick=e=>{const b=e.target.closest('button[data-st]');if(!b)return;const s=STL[+b.dataset.st];if(s.m&&ctx.byId[s.m])ctx.select(s.m,false,true);ctx.map.setView([s.la,s.lo],15)}}
    }];
  }
});
})();
