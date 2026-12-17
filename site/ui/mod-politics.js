/* Capability module: election history and politics layers, voter-roll growth (manifest features political_history, elections). */
(()=>{
const I=window.I18n,nf=n=>I.n(n),pct=v=>I.pct(v),esc=I.esc,on=f=>AtlasCore.features[f]?.available&&shape(f);
const shape=f=>!['age','political_history','rent'].includes(f)||(AtlasCore.ctx.C?.ext||[]).includes(f);
const PARTY={'CHP':'#d7191c','AK Parti':'#f2a900','YENİDEN REFAH':'#1b8a3c','MHP':'#a3262a','İYİ Parti':'#3aa6d8','DEM Parti':'#7b3fa0','HDP':'#7b3fa0','YEŞİL SOL':'#7b3fa0','ZP':'#1f3f8f','BBP':'#5b2c83','SP':'#6d9c3a','DSP':'#4a7fb5','DP':'#9b5d3b','Bağımsız':'#8a8a8a','Diğer':'#bbbbbb',
 'Evet':'#f2a900','Hayır':'#d7191c','Recep Tayyip Erdoğan':'#f2a900','Kemal Kılıçdaroğlu':'#d7191c','Ekmeleddin İhsanoğlu':'#d7191c','Muharrem İnce':'#d7191c','Selahattin Demirtaş':'#7b3fa0','Meral Akşener':'#3aa6d8','Sinan Oğan':'#1f3f8f','Temel Karamollaoğlu':'#6d9c3a','Doğu Perinçek':'#555'};
const ESS={ess800:I.t('terms.all'),grocery800:I.t('terms.shop'),pharmacy800:I.t('atlas.amen.pharmacy'),school800:I.t('atlas.amen.school'),park800:I.t('terms.park'),transit800:I.t('terms.stop')};
const ERD={'2010referandum':I.t('ankara.2010_referendum_yes'),'2014cb':I.t('ankara.2014_presidential_erdo_an'),'2017referandum':I.t('ankara.2017_referendum_yes'),'2018cb':I.t('ankara.2018_presidential_erdo_an'),'2023cb1tur':I.t('ankara.2023_round_1_erdo_an'),'2023cb2tur':I.t('ankara.2023_runoff_erdo_an')};
const LOCALY={'2009':I.t('ankara.2009'),'2014':I.t('ankara.2014'),'2019':I.t('ankara.2019'),'2024':I.t('ankara.2024')};
const KURD={'2014cb':I.t('ankara.2014_presidential_demirta'),'2015Haziran':I.t('ankara.june_2015_hdp'),'2015Kasim':I.t('ankara.nov_2015_hdp'),'2018':I.t('ankara.2018_hdp'),'2023':I.t('ankara.2023_ye_il_sol_ysp')};
const TURN={'2019yerel':I.t('ankara.2019_local'),'2023':I.t('ankara.2023_general'),'2023cb2tur':I.t('ankara.2023_runoff'),'2024yerel':I.t('ankara.2024_local')};
const WINS={'2024yerel':I.t('ankara.2024_district_mayor'),'2019yerel':I.t('ankara.2019_district_mayor'),'2014yerel':I.t('ankara.2014_district_mayor'),'2023':I.t('ankara.2023_general'),'2018':I.t('ankara.2018_general'),'2015Kasim':I.t('ankara.nov_2015_general'),'2015Haziran':I.t('ankara.june_2015_general'),'2011':I.t('ankara.2011_general')};
const EDATE={'2009yerel':2009.24,'2010referandum':2010.7,'2011':2011.45,'2014yerel':2014.25,'2014cb':2014.6,'2015Haziran':2015.43,'2015Kasim':2015.84,'2017referandum':2017.29,'2018':2018.48,'2018cb':2018.48,'2019yerel':2019.24,'2023':2023.37,'2023cb1tur':2023.37,'2023cb2tur':2023.4,'2024yerel':2024.25};
const ELORDER=['2009yerel','2010referandum','2011','2014yerel','2014cb','2015Haziran','2015Kasim','2017referandum','2018','2018cb','2019yerel','2023','2023cb1tur','2023cb2tur','2024yerel'];
function lineChart(series,{h=170,ymax=100,ylab=v=>v+'%',xs=[2009,2011,2015,2019,2023]}={}){
  const W=380,L=30,R=8,T=8,B=20,x=t=>L+(t-2009)/(2024.5-2009)*(W-L-R),y=v=>T+(1-v/ymax)*(h-T-B);
  let g='';for(const v of [0,.25,.5,.75,1].map(k=>k*ymax)){g+=`<line x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${L-4}" y="${y(v)+4}" text-anchor="end">${esc(ylab(Math.round(v)))}</text>`}
  for(const t of xs)g+=`<text x="${x(t+.3)}" y="${h-4}" text-anchor="middle">${t}</text>`;
  for(const s of series){const pts=s.pts.filter(p=>p[1]!=null);if(!pts.length)continue;
    g+=`<polyline fill="none" stroke="${s.c}" stroke-width="2" ${s.dash?'stroke-dasharray="4 3"':''} points="${pts.map(p=>x(p[0])+','+y(p[1])).join(' ')}"/>`+pts.map(p=>`<circle cx="${x(p[0])}" cy="${y(p[1])}" r="2.6" fill="${s.c}"><title>${esc(s.n)} · ${esc(p[2]||'')}: ${esc(ylab(Math.round(p[1]*10)/10))}</title></circle>`).join('')}
  return `<svg class="chart" viewBox="0 0 ${W} ${h}" role="img" aria-label="${esc(series.map(s=>s.n).join(', '))}">${g}</svg><div class="leg">${series.map(s=>`<span><i style="background:${s.c}"></i>${esc(s.n)}</span>`).join('')}</div>`;
}
function polHistory(p,EL){
  const m=EL?.m?.[p.id];if(!m)return `<p class="mute small">${I.esc(I.t('ankara.no_ballot_box_history_matched_this_mahal'))}</p>`;
  const lab=Object.fromEntries(EL.elections.map(e=>[e.id,e.label]));
  const get=(ids,...ps)=>ids.map(id=>[EDATE[id],m[id]?ps.reduce((a,k)=>a+(m[id][2][k]||0),0):null,lab[id]]);
  const GEN=['2011','2015Haziran','2015Kasim','2018','2023'];
  const ser=[
    {n:'Erdoğan / "Yes"',c:'#ff7a1a',dash:1,pts:get(Object.keys(ERD),'Recep Tayyip Erdoğan','Evet')},
    {n:'AK Parti',c:'#c98a00',pts:get(GEN,'AK Parti')},{n:'CHP',c:'#d7191c',pts:get(GEN,'CHP')},
    {n:'MHP',c:'#7a1c20',pts:get(GEN,'MHP')},{n:'İYİ',c:'#3aa6d8',pts:get(['2018','2023'],'İYİ Parti')},
    {n:'HDP / YSP',c:'#7b3fa0',pts:get(GEN,'HDP','YEŞİL SOL')}];
  const ids=EL.elections.map(e=>e.id).filter(id=>m[id]);
  const vmax=Math.max(...ids.map(id=>m[id][1]||0),1);
  const turn=[{n:I.t('atlas.layer.turnout'),c:'var(--ink)',pts:ids.map(id=>[EDATE[id],m[id][0],lab[id]])}];
  let h=`<p class="small" style="margin:14px 0 2px"><b>${I.esc(I.t('ankara.vote_share_since_2011'))}</b> ${esc(I.t('terms.general'))} · Erdoğan / Evet</p>${lineChart(ser)}
  <p class="small" style="margin:14px 0 2px"><b>${I.esc(I.t('atlas.layer.turnout'))}</b> ${I.esc(I.t('ankara.every_vote'))}</p>${lineChart(turn,{h:120,ymax:100})}
  <p class="small" style="margin:14px 0 2px"><b>${I.esc(I.t('atlas.el.voters'))}</b></p>${lineChart([{n:I.t('atlas.el.voters'),c:'var(--acc)',pts:ids.map(id=>[EDATE[id],m[id][1],lab[id]])}],{h:120,ymax:4*([100,250,500,750,1000,1250,2500,3750,5000,7500,10000,12500,25000,50000].find(st=>4*st>=vmax)||100000),ylab:v=>v>=1000?(v/1000).toFixed(v>=10000?0:1)+'k':String(v)})}
  <details class="el"><summary>${I.esc(I.t('atlas.cat.all'))} ${ids.length} ${I.esc(I.t('ankara.votes_winner_and_runner_up'))}</summary><table class="el">${ids.slice().reverse().map(id=>{const [t,v,s]=m[id];const e=Object.entries(s);return `<tr><td>${esc(lab[id])}</td><td><span class="dot" style="background:${PARTY[e[0][0]]||'#999'}"></span>${esc(e[0][0])} ${e[0][1].toFixed(1)}%</td><td>${e[1]?esc(e[1][0])+' '+e[1][1].toFixed(1)+'%':''}</td><td>${t==null?'–':t.toFixed(0)+'%'}</td></tr>`}).join('')}</table></details>`;
  return Directory.history(EL,p.id)+h;
}
function growthBlock(p){
  const pts=(p.vhist||[]).map((n,i)=>[EDATE[ELORDER[i]],n,ELORDER[i]]).filter(x=>x[1]);if(pts.length<3)return '';
  const vmax=Math.max(...pts.map(x=>x[1]),1);let best=null;
  for(let i=1;i<pts.length;i++){const a=pts[i-1][1],b=pts[i][1];if(a>=200){const g=b/a-1;if(!best||Math.abs(g)>Math.abs(best.g))best={g,a:pts[i-1][0],b:pts[i][0]}}}
  const yr=x=>Math.floor(x);const first=pts[0],last=pts[pts.length-1];
  const tot=first[1]>=200?Math.round(100*(last[1]/first[1]-1)):null;
  return `<h3>${I.esc(I.t('ankara.how_it_grew'))} <span class="est">${I.esc(I.t('ankara.ysk_voter_rolls'))}</span></h3>${lineChart([{n:I.t('atlas.el.voters'),c:'var(--acc)',pts:pts.map(([x,n,id])=>[x,n,id])}],{h:120,ymax:4*([100,250,500,750,1000,1250,2500,3750,5000,7500,10000,12500,25000,50000].find(st=>4*st>=vmax)||100000),ylab:v=>v>=1000?(v/1000).toFixed(v>=10000?0:1)+'k':String(v)})}
  <p class="small mute">${tot!=null?`${tot>0?'+':''}${tot}${I.esc(I.t('ankara.registered_voters_from'))} ${yr(first[0])} ${I.esc(I.t('ankara.to'))} ${yr(last[0])}. `:''}${best&&Math.abs(best.g)>=0.08?`${I.esc(I.t('ankara.biggest_change'))} ${best.g>0?'+':''}${Math.round(100*best.g)}${I.esc(I.t('ankara.between'))} ${yr(best.a)} ${I.esc(I.t('ankara.and'))} ${yr(best.b)}.`:'No sudden jumps.'}</p>`;
}
function electionsBlock(p,EL){
  let h=`<h3>${esc(I.t('atlas.grp.elections'))} <span class="est">${esc(I.t('atlas.tag.measured'))}</span></h3>`;
  const el=p.el2024,cb=p.cb2023_r2;
  if(el){const top=Object.entries(el.shares).slice(0,5);h+=`<p class="small">${esc(I.t('ankara.2024_district_mayor_turnout'))} ${I.pct(el.turnout)}</p><div class="bars">${top.map(([k,s])=>`<div class="bar"><span>${esc(k)}</span><span class="t"><i style="width:${s}%;background:${PARTY[k]||'#999'}"></i></span><em>${s.toFixed(1)}%</em></div>`).join('')}</div>`}
  if(cb){const k=cb.shares['Kemal Kılıçdaroğlu'];h+=`<p class="small" style="margin-top:12px">${esc(I.t('ankara.2023_presidential_runoff_turnout'))} ${I.pct(cb.turnout)}</p><div class="ramp" style="height:16px"><i style="flex:${100-k};background:#f2a900"></i><i style="flex:${k};background:#d7191c"></i></div><div class="rlab small"><span>Erdoğan ${(100-k).toFixed(1)}%</span><span>Kılıçdaroğlu ${k.toFixed(1)}%</span></div>`}
  if(!el&&!cb)h+=`<p class="mute small">${esc(I.t('ankara.no_ballot_box_data_matched'))}</p>`;
  const pp=p.pol||{};if(pp.swing_19_24!=null||pp.enp23!=null)h+=`<div class="kpis"><div><b>${pp.swing_19_24==null?'–':(pp.swing_19_24>0?'+':'')+I.n(pp.swing_19_24,1)+' pp'}</b><span>${esc(I.t('ankara.akp_mhp_bbp_swing_district_mayor_2019_24'))}</span></div><div><b>${pp.enp23==null?'–':I.n(pp.enp23,2)}</b><span>${esc(I.t('ankara.effective_number_of_parties_2023'))}</span></div></div>`;
  return h+`<div id="polhist">${polHistory(p,EL)}</div>`;
}
AtlasCore.register({
  layers(ctx){const D=ctx.raw;
    const out=[];
    if(on('political_history'))out.push(
  {grp:'elections',id:'erd',label:I.t('ankara.erdo_an_yes_share'),tag:'measured',sub:()=>Object.entries(ERD),v:(f,s)=>f.pol.erd[s],fmt:v=>I.pct(v,0),polE:true},
  {grp:'elections',id:'cumhur',label:I.t('ankara.district_mayor_race_akp_mhp_bbp_share'),tag:'measured',sub:()=>Object.entries(LOCALY),v:(f,s)=>f.pol.cumhur[s],fmt:v=>I.pct(v,0),steps:[20,30,40,50,60,70,101]},
  {grp:'elections',id:'swing',label:I.t('atlas.el_derived.swing.8434add7'),tag:'measured',v:f=>f.pol.swing_19_24,fmt:v=>(v>0?'+':'')+I.n(v,1)+' pp',div:[-30,0,30],divlab:['−30 pp','0','+30 pp']},
  {grp:'elections',id:'kurd',label:I.t('ankara.hdp_ysp_dem'),tag:'measured',sub:()=>Object.entries(KURD),v:(f,s)=>f.pol.kurd[s],fmt:v=>I.pct(v,1),steps:[1,2,3,5,8,12,101]},
  {grp:'elections',id:'iyi',label:I.t('ankara.i_yi_parti_share'),tag:'measured',sub:()=>[['2018','2018 general'],['2023','2023 general']],v:(f,s)=>f.pol.iyi[s],fmt:v=>I.pct(v,1)},
  {grp:'elections',id:'enp',label:I.t('ankara.party_fragmentation_2023_effective_no_of'),tag:'measured',v:f=>f.pol.enp23,fmt:v=>I.n(v,2)},
  {grp:'elections',id:'dturn',label:I.t('atlas.el_derived.turn_19_24.5beff90c'),tag:'measured',v:f=>f.pol.turn_19_24,fmt:v=>(v>0?'+':'')+I.n(v,1)+' pp',div:[-15,0,15],divlab:['−15 pp','0','+15 pp']},
  {grp:'elections',id:'win',label:I.t('ankara.winner'),tag:'measured',sub:()=>Object.entries(WINS),cat:(f,s)=>f.pol.win[s]??null,cats:()=>Object.entries(PARTY).filter(([k])=>k!=='Diğer').map(([k,c])=>[k,k,c])},
  {grp:'people',id:'growth',label:I.t('ankara.then_vs_now_voter_growth_2014_24'),tag:'measured',v:f=>f.growth_14_24,fmt:v=>(v>0?'+':'')+v+'%',div:[-40,0,150]},
  {grp:'people',id:'newc',label:I.t('ankara.newcomers_since_2019_net_voter_roll_grow'),tag:'measured',v:f=>f.newcomers,fmt:v=>I.pct(v),steps:[0,5,10,15,25,40,101]},);
    return out.map(ctx.L);
  },
  elections(ctx,p,EL){return on('political_history')&&p.pol?electionsBlock(p,EL):[]},
  profile(ctx,p){return on('political_history')?growthBlock(p):''},
  compareRows(ctx){
    if(!on('political_history'))return [];
    return [[I.t('ankara.then_vs_now_voter_growth_2014_24'),p=>p.growth_14_24??null,v=>v==null?'–':I.pct(v),0],
      [I.t('ankara.2023_runoff_erdo_an'),p=>p.pol?.erd?.['2023cb2tur']??null,v=>v==null?'–':I.pct(v,1),0],
      [I.t('ankara.akp_mhp_bbp_swing_district_mayor_2019_24'),p=>p.pol?.swing_19_24??null,v=>v==null?'–':I.pp(v,1),0],
      [I.t('ankara.effective_number_of_parties_2023'),p=>p.pol?.enp23??null,v=>v==null?'–':I.n(v,2),0]];
  }
});
})();
