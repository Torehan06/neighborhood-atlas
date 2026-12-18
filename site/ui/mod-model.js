/* Capability module: archetypes, "Match me" priorities, rent and sale estimates, resident-mix estimates
   (manifest features archetypes, priorities_match, rent). Two tabs, layers and profile blocks. */
(()=>{
const I=window.I18n,nf=n=>I.n(n),pct=v=>I.pct(v),esc=I.esc,clip=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)),on=f=>AtlasCore.features[f]?.available&&shape(f);
const shape=f=>!['age','political_history','rent'].includes(f)||(AtlasCore.ctx.C?.ext||[]).includes(f);
const M=AtlasCore.ctx,$=s=>document.querySelector(s);
M.archs=()=>M.raw.archetypes.map(a=>({...a,name:I.t('ankara.arch.'+a.id+'.name'),desc:I.t('ankara.arch.'+a.id+'.desc')}));
const v1s=()=>AtlasCore.features.archetypes_v2?.available?' ('+I.t('arch2.v1_suffix')+')':'';
const select=(...a)=>M.select(...a),setLayer=(...a)=>M.setLayer(...a),tab=t=>M.tab(t);

const MIX2={university:[I.t('ankara.university_degree'),I.t('ankara.medium')],graduate:[I.t('ankara.graduate_degree_master_s_phd'),I.t('atlas.legend.low')],middle_aged:[I.t('ankara.middle_aged_40_64'),I.t('ankara.medium')],civil_servants:[I.t('ankara.civil_servants_devlet_memurlar'),I.t('atlas.legend.low')]};
const mixv=(p,k)=>k in MIX2?(p.mix2?.[k]??null):p.mix[k];
const MIX={students:I.t('ankara.students'),young_pros:I.t('ankara.young_pros_25_35'),white_collar:I.t('ankara.white_collar'),families_kids:I.t('ankara.families_with_kids'),large_families:I.t('ankara.large_families'),retirees:I.t('ankara.retirees'),affluent:I.t('ankara.affluent'),hs_or_less:I.t('ankara.high_school_or_less'),blue_collar:I.t('ankara.blue_collar'),migrants:I.t('ankara.migrants_refugees'),state_military:I.t('ankara.state_military_housing'),villagers:I.t('ankara.villagers')};
const ARCHC=['#8d6cab','#e4002b','#6b4226','#008080','#9bc53d','#74a892','#b5a46a','#c7522a','#ff7b00','#3d5a80','#e5c185','#f2a900','#0b0b10','#a8c686','#777','#00a6d6'];
let matchScore={};
const CRIT=[
 ['rail',I.t('controls.match.rail'),p=>p.rail.share800/100*.7+p.rail.share1500/100*.3],
 ['commute',I.t('controls.match.commute'),(p,d)=>1-clip((p.commute[d]-12)/70)],
 ['lively',I.t('controls.match.lively'),p=>clip(Math.log10(Math.max(p.density,10))/4.5)],
 ['quiet',I.t('controls.match.quiet'),p=>1-clip(Math.log10(Math.max(p.density,10))/4.5)],
 ['young',I.t('controls.match.young'),p=>clip((p.mix.young_pros+p.mix.students*.5)/100)],
 ['families',I.t('controls.match.families'),p=>p.mix.families_kids/100],
 ['affluent',I.t('controls.match.affluent'),p=>p.mix.affluent/100],
 ['cheap',I.t('controls.match.cheap'),p=>p.rent_m2?1-clip((p.rent_m2-180)/360):0],
 ['new',I.t('controls.match.new'),p=>{const e=p.era.split('/');return e[0]in{S:1,T:1,V:1}?1:e.includes('U')||e.includes('S')?.6:e[0]==='K'?.45:.1}],
 ['low',I.t('controls.match.low'),p=>1-clip((p.floors.typ-2)/12)],
 ['high',I.t('controls.match.high'),p=>clip((p.floors.max-4)/26)],
 ['center',I.t('controls.match.center'),p=>1-clip(p.centre_km/18)],
];
const PRESETS={
 'Car-free 20s–30s':{rail:3,commute:3,lively:2,young:3,cheap:1,center:2,dest:'kizilay'},
 'Young family':{families:3,new:2,quiet:1,cheap:1,rail:1,dest:'sogutozu'},
 'Student on a budget':{cheap:3,young:2,rail:2,commute:3,dest:'odtu'},
 'Quiet and green':{quiet:3,low:2,affluent:1,dest:'kizilay'},
 'Tower life':{high:3,new:3,affluent:1,rail:1,dest:'sogutozu'},
};
let W={rail:3,commute:3,lively:2,young:3,cheap:1,center:2},mDest='kizilay',mMaxRent=0,mMinPop=2000;
function runMatch(){
  const tot=Object.values(W).reduce((a,b)=>a+b,0)||1;matchScore={};
  const WH=AtlasCore.where?.state,WT=WH?.dest&&WH.times;
  for(const f of M.F){const p=f.p;if((p.pop||0)<mMinPop||!p.res)continue;if(WT&&(WT[p.id]==null||WT[p.id]>WH.max))continue;if(mMaxRent&&p.rent_m2&&p.rent_m2>mMaxRent)continue;
    let s=0;for(const [k,,fn] of CRIT)if(W[k])s+=W[k]*fn(p,mDest);matchScore[p.id]=100*s/tot}
  const top=Object.entries(matchScore).sort((a,b)=>b[1]-a[1]).slice(0,15);
  $('#mlist').innerHTML=top.map(([id,s],i)=>{const p=M.byId[id].p;return `<li><button data-id="${esc(id)}"><b>${i+1}</b><span>${esc(p.name)} <span class="mute small">${esc(p.group)}</span></span><span>${WT&&WT[id]!=null?I.mins(WT[id])+'<br>':''}${Math.round(s)}</span></button></li>`}).join('');
  if(M.cur.id==='match')M.restyle()
}
function buildMatch(){
  $('#match').innerHTML=`<h2>${I.esc(I.t('ankara.rank_every_mahalle_against_what_you_want'))}</h2><p class="mute small">${I.esc(I.t('ankara.set_how_much_each_thing_matters_0_3_the_'))}</p>
  <div class="row" id="pres">${Object.keys(PRESETS).map((k,i)=>`<button data-preset="${esc(k)}">${esc(I.t("controls.preset."+i))}</button>`).join('')}</div>
  <div id="sls" style="margin-top:12px">${CRIT.map(([k,l])=>`<div class="sl"><label for="w_${k}">${esc(l)}${k==='commute'?` <select id="mdest" aria-label="${I.esc(I.t('ankara.destination'))}">${Object.entries(M.raw.dests).map(([d,n])=>`<option value="${d}">${esc(n)}</option>`).join('')}</select>`:''}</label><input type="range" min="0" max="3" step="1" id="w_${k}" value="${W[k]||0}"><b id="o_${k}">${W[k]||0}</b></div>`).join('')}</div>
  <div id="wh-dp"></div>
  <div class="row" style="margin-top:8px"><label class="small">${I.esc(I.t('ankara.max_rent_m'))} <input type="number" id="mrent" min="0" step="10" placeholder="${I.esc(I.t('ankara.any'))}" style="width:110px"></label><label class="small">${I.esc(I.t('ankara.min_population'))} <input type="number" id="mpop" min="0" step="500" value="2000" style="width:110px"></label></div>
  <h3>${I.esc(I.t('ankara.best_matches'))}</h3><ol class="lst" id="mlist"></ol>`;
  if($('#wh-dp')&&AtlasCore.where&&AtlasCore.features.where_live?.available){AtlasCore.where.destPanel($('#wh-dp'));AtlasCore.where.onChange=()=>runMatch()}
  for(const [k] of CRIT)$('#w_'+k).oninput=e=>{W[k]=+e.target.value;$('#o_'+k).textContent=e.target.value;runMatch()};
  $('#mdest').onchange=e=>{mDest=e.target.value;runMatch()};
  $('#mrent').oninput=e=>{mMaxRent=+e.target.value||0;runMatch()};
  $('#mpop').oninput=e=>{mMinPop=+e.target.value||0;runMatch()};
  $('#pres').onclick=e=>{const b=e.target.closest('button');if(!b)return;const P=PRESETS[b.dataset.preset];W={};for(const k in P)if(k!=='dest')W[k]=P[k];mDest=P.dest;$('#mdest').value=mDest;for(const [k] of CRIT){$('#w_'+k).value=W[k]||0;$('#o_'+k).textContent=W[k]||0}runMatch()};
  $('#mlist').onclick=e=>{const b=e.target.closest('button');if(b)select(b.dataset.id,true)};
}

// ------------------------------------------------ archetypes
function buildArch(){
  if(!M.metricsLoaded){$('#arch').innerHTML=`<p class="mute">${I.esc(I.t('common.loading'))}</p>`;M.loadMetrics().then(()=>{if(!$('#arch').hidden)buildArch()});return}
  $('#arch').innerHTML=`<h2>${I.esc(I.t('ankara.16_urban_archetypes'))}</h2><p class="mute small">${I.esc(I.t('ankara.every_mahalle_gets_a_0_100_score_on_each'))}</p>`+M.archs().map((a,i)=>{
    const top=M.F.filter(f=>f.p.res).sort((x,y)=>y.p.arch[a.id]-x.p.arch[a.id]).slice(0,5).map(f=>f.p.name).join(', ');
    return `<h3><button data-a="${a.id}"><span style="color:${ARCHC[i]}" aria-hidden="true">●</span>${esc(a.name)}</button></h3><p class="small" style="margin:0">${esc(a.desc)}</p><p class="small mute" style="margin:2px 0 0">${I.esc(I.t('ankara.top'))} ${esc(top)}</p>`}).join('');
  $('#arch').onclick=e=>{const b=e.target.closest('button[data-a]');if(b)setLayer('arch',b.dataset.a)};
}

const bars=(rows,max=100,hiN=0)=>`<div class="bars">`+rows.map(([l,v,txt],i)=>`<div class="bar${i<hiN?' hi':''}"><span>${esc(l)}</span><span class="t"><i style="width:${clip((v??0)/max)*100}%"></i></span><em>${esc(txt??nf(v))}</em></div>`).join('')+'</div>';
const loading=id=>$('#'+id).innerHTML=`<p class="mute">${esc(I.t('common.loading'))}</p>`;
AtlasCore.register({
  layers(ctx){const D=ctx.raw;
    const out=[];
    if(on('rent'))out.push(
  {grp:'ankara.estimates_and_models',id:'rent',label:I.t('ankara.rent_per_m_late_2026'),tag:'model',v:f=>f.rent_m2,fmt:v=>I.cur(v,'TRY')},
  {grp:'ankara.estimates_and_models',id:'sale',label:I.t('ankara.sale_price_per_m'),tag:'model',v:f=>f.sale_m2,fmt:v=>I.cur(v,'TRY')},);
    if(on('archetypes'))out.push(
  {grp:'ankara.estimates_and_models',id:'ses',label:I.t('ankara.wealth_level_1_5'),tag:'estimate',v:f=>f.pop>200?f.ses:null,fmt:v=>I.n(v,1),steps:[1.5,2,2.5,3,3.5,4,5]},
  {grp:'ankara.estimates_and_models',id:'mix',label:I.t('atlas.grp.who'),tag:'estimate',sub:()=>[...Object.entries(MIX),...Object.entries(MIX2).map(([k,[n,c]])=>[k,n+' ('+c+')'])],v:(f,s)=>f.pop>200?mixv(f,s):null,fmt:v=>v+'/100',steps:[5,15,30,45,60,75,101]},
  {grp:'ankara.estimates_and_models',id:'arch',label:I.t('ankara.archetype_score')+v1s(),tag:'estimate',sub:()=>D.archetypes.map(a=>[a.id,a.name]),v:(f,s)=>f.arch[s],fmt:v=>v+'/100',steps:[10,25,40,55,70,85,101]},
  {grp:'ankara.estimates_and_models',id:'top',label:I.t('ankara.strongest_archetype')+v1s(),tag:'estimate',cat:f=>f.top_arch[0],cats:()=>D.archetypes.map((a,i)=>[a.id,a.name,ARCHC[i]])},);
    if(on('priorities_match'))out.push(
  {grp:'ankara.estimates_and_models',id:'match',label:I.t('ankara.my_match_score'),tag:'model',v:f=>matchScore[f.id]??null,fmt:v=>Math.round(v)+'/100',steps:[20,35,50,60,70,80,101]},);
    return out.map(ctx.L);
  },
  tabs(ctx){
    const t=[];
    if(on('priorities_match'))t.push({id:'match',before:'compare',label:()=>I.t('ankara.match_me'),build(c){
      if(!M.metricsLoaded){loading('match');M.loadMetrics().then(()=>{buildMatch();runMatch();setLayer('match')})}else{if(!$('#sls'))buildMatch();runMatch();setLayer('match')}}});
    if(on('archetypes'))t.push({id:'arch',before:'about',label:()=>AtlasCore.features.archetypes_v2?.available?I.t('arch2.v1_tab'):I.t('ankara.archetypes'),build(c){buildArch()}});
    return t;
  },
  profileTop(ctx,p){
    return on('archetypes')&&I.lang==='en'&&p.vibe&&p.vibe.split(' ').length>=4?`<p class="vibe">${esc(p.vibe)}</p>`:'';
  },
  profile(ctx,p){
    let h='';
    if(on('archetypes')&&p.arch&&p.mix){
      const arch=M.archs().map(a=>[a.name,p.arch[a.id]]).sort((a,b)=>b[1]-a[1]);
      const mix=[...Object.entries(MIX).map(([k,n])=>[n,p.mix[k]]),...(p.mix2?Object.entries(MIX2).map(([k,[n,c]])=>[n+(c==='low'?' ·  low conf.':''),p.mix2[k]]):[])].sort((a,b)=>b[1]-a[1]);
      h+=`<h3>${esc(I.t('atlas.grp.who'))} <span class="est">${esc(I.t('atlas.prof.pop_estimate'))}</span></h3>${bars(mix,100,3)}<p class="small mute" style="margin:6px 0 0">${esc(I.t('ankara.0_100_indices_not_percentages_degree_age'))}</p>
  <h3>${esc(I.t('ankara.archetype_scores')+v1s())} <span class="est">0–100</span></h3>${bars(arch,100,3)}`;
    }
    if(on('rent')&&p.pop!=null)h+=`<h3>${esc(I.t('ankara.housing_cost'))} <span class="est">${esc(I.t('atlas.tag.model'))}</span></h3>
  ${p.rent_m2?`<div class="kpis"><div><b>${I.cur(p.rent_m2,'TRY')}</b><span>${esc(I.t('ankara.rent_per_m_month'))}</span></div><div><b>${I.cur(p.rent_m2*100,'TRY')}</b><span>${esc(I.t('ankara.100_m_flat_month'))}</span></div><div><b>${I.cur(p.sale_m2,'TRY')}</b><span>${esc(I.t('ankara.sale_per_m'))}</span></div><div><b>₺${(p.sale_m2*100/1e6).toFixed(1)}M</b><span>${esc(I.t('ankara.100_m_flat'))}</span></div></div>`:`<p class="mute small">${esc(I.t('ankara.no_meaningful_housing_market_here'))}</p>`}`;
    return h;
  },
  compareRows(ctx){
    const r=[];
    if(on('rent'))r.push([I.t('ankara.rent_per_m_late_2026'),p=>p.rent_m2??null,v=>v?I.cur(v,'TRY'):'–',-1],[I.t('ankara.sale_price_per_m'),p=>p.sale_m2??null,v=>v?I.cur(v,'TRY'):'–',-1]);
    if(on('archetypes'))r.push([I.t('ankara.wealth_level_1_5'),p=>p.ses??null,v=>v==null?'–':I.n(v),0],
      ...Object.entries(MIX).map(([k,n])=>[n,p=>p.mix?.[k]??null,v=>v==null?'–':I.n(v),0]),...Object.entries(MIX2).map(([k,[n]])=>[n,p=>p.mix2?.[k]??null,v=>v??'–',0]),
      ...M.archs().map(x=>[x.name,p=>p.arch?.[x.id]??null,v=>v==null?'–':I.n(v),0]));
    return r;
  }
});
})();
