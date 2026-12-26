(async()=>{
const I=window.I18n,A=window.AtlasApp,$=s=>document.querySelector(s),esc=I.esc;
await I.load(['common','cities','atlas','discover','directory','controls','story','terms']);
const clip=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
const SEQ=['#fbf3d5','#f6d98f','#f2b14f','#e4802f','#cc4f25','#a12b1f','#5e1717'];
const HEAT=['#2166ac','#67a9cf','#d1e5f0','#f7f7f7','#fddbc7','#ef8a62','#b2182b'];
const DIV=['#7f4f24','#b08055','#ddc4a5','#f3efe6','#a8d5a2','#4fa765','#1c6b3a'];
const POL=['#f2a900','#f6c75a','#f9e3b0','#f5f1ea','#f2b0ab','#e2605a','#c0161f'];
const DK=new Map([[DIV,['#c98b50','#8f6339','#54412e','#36393d','#2e5a3b','#3f9057','#70c584']],[POL,['#f2a900','#b38a2c','#665636','#3a3b3d','#6b3a39','#b33f3c','#ec4b45']],[SEQ,['#3b2b21','#5f3a22','#874a24','#ae5e27','#d27b31','#eea24c','#fbd48c']],[HEAT,['#5fa2e0','#3b78ad','#2d4a63','#36393d','#6a3a33','#ad503d','#ee7b5c']]]);
const R=p=>document.documentElement.dataset.theme==='dark'&&DK.get(p)||p;
const fnv=s=>{let h=2166136261;for(const b of new TextEncoder().encode(s))h=Math.imul(h^b,16777619);return(h>>>0).toString(16).padStart(8,'0')};
const CRC=(()=>{const t=new Uint32Array(256);for(let i=0;i<256;i++){let c=i;for(let k=0;k<8;k++)c=c&1?0xedb88320^(c>>>1):c>>>1;t[i]=c}return s=>{let c=0xffffffff;for(const b of new TextEncoder().encode(s))c=t[(c^b)&255]^(c>>>8);return(c^0xffffffff)>>>0}})();
const bucketOf=(id,n)=>n<=1?'00':String(CRC(id)%n).padStart(2,'0');
const unpackGeom=(pack,idx)=>{const s=pack.scale,[ox,oy]=pack.origin,polys=pack.g[idx];
  const dec=r=>{const out=[];let x=0,y=0;for(let i=0;i<r.length;i+=2){x+=r[i];y+=r[i+1];out.push([ox+x/s,oy+y/s])}if(out.length)out.push([out[0][0],out[0][1]]);return out};
  return polys.length===1?{type:'Polygon',coordinates:polys[0].map(dec)}:{type:'MultiPolygon',coordinates:polys.map(p=>p.map(dec))}};
const unpackRail=R=>{if(!R.origin)return R;const s=R.scale,[oa,oo]=R.origin;
  return {lines:R.lines.map(l=>({...l,geometry:l.g.map(r=>{const out=[];let a=0,o=0;for(let i=0;i<r.length;i+=2){a+=r[i];o+=r[i+1];out.push([oa+a/s,oo+o/s])}return out})}))}};
const AMEN=['food','cafe','bar','grocery','shops','pharmacy','school','health','bank','worship','library','cinema','theatre','museum','sport'];
const REACH=['food','cafe','bar','grocery','shops'],reachLabel=k=>I.t('atlas.layer.reach',{kind:I.t('atlas.amen.'+k)});
const EVERY=['food','grocery','pharmacy','school','health','bank'];
const GCOL=['#8c9bff','#4be3b0','#f2a900','#e45a65','#3aa6d8','#c77dff','#ff7b54','#8ecae6','#a8c686','#e5c185'];
const CC={Australia:'AU',Canada:'CA',France:'FR',Germany:'DE',Italy:'IT',Japan:'JP',Kazakhstan:'KZ',Mexico:'MX',Netherlands:'NL',Spain:'ES',Sweden:'SE','Türkiye':'TR','United Kingdom':'GB','United States':'US'};
let D,C,F=[],byId={},map,lay,sel=null,cur=null,brk=[],NAMES={},CITIES=[],railL=null,distL=null,EL=null,ELAB={},LAYERS=[],catGrp='',xv='scatter',X={x:'density',y:'walk',logx:true,logy:false,size:true,minpop:1000,rk:'walk',dm:'walk'},cmp=[null,null],legCollapsed=false;
let TH=null,casings=[],distGeo=null,chipApi=null,metricsLoaded=false,MET_P=null,EL_P=null;
const PROF_P=new Map(),TWP_P=new Map(),ELB_P=new Map();
const CORE_IDS=new Set(['density','pop','centre']);
/* Capability modules: ui/mod-*.js files are loaded only for cities whose manifest lists the feature as available, and
   register hooks here (layers, profile blocks, tabs, explore views, about notes). One program renders every city. */
const MODS=[],MODFILES={building_age:'mod-buildings.js',earthquake_code:'mod-buildings.js',hazards:'mod-hazards.js',walk_scores:'mod-foot.js',commute:'mod-transit.js',station_catchments:'mod-transit.js',age:'mod-people.js',political_history:'mod-politics.js',archetypes:'mod-model.js',archetypes_v2:'mod-archetypes.js',priorities_match:'mod-model.js',reach:'mod-reach.js',transit_reach_link:'mod-trlink.js',centre_travel_time:'mod-reach.js',where_live:'mod-where.js',change_flipped:'mod-change.js',change_grew:'mod-change.js',change_densified:'mod-change.js'};
const feats=()=>window.AtlasCore.features;
const hook=(name,...a)=>MODS.flatMap(m=>m[name]?[].concat(m[name](CTX,...a)||[]):[]);
const CTX={I,A,$,esc,clip,SEQ,HEAT,DIV,POL,R,L:d=>NORM(d),fmtVal:(...a)=>fmtVal(...a),hfmt:(...a)=>hfmt(...a),bars,select:(...a)=>select(...a),bars:(...a)=>bars(...a),setLayer:(...a)=>setLayer(...a),tab:t=>tab(t),loadMetrics:()=>loadMetrics(),
  get C(){return C},get D(){return D},get raw(){return D.raw},get F(){return F},get byId(){return byId},get sel(){return sel},get cur(){return cur},get map(){return map},get cmp(){return cmp},get EL(){return EL},get layers(){return LAYERS},
  get metricsLoaded(){return metricsLoaded},lineChart:(...a)=>lineChart(...a),cityName:s=>cityName(s),loadElections:()=>loadElections(),refresh:()=>{LAYERS=layers();MET=null;fillLayers()},restyle:()=>{lay.setStyle(style);legend()}};
window.AtlasCore={features:{},register:m=>MODS.push(m),ctx:CTX};
async function loadModules(){
  try{const r=await fetch('manifest.json',{cache:'no-cache'});if(r.ok)window.AtlasCore.features=(await r.json()).features||{}}catch(e){}
  const files=[...new Set(Object.entries(MODFILES).filter(([k])=>feats()[k]?.available).map(([,f])=>f))];
  if(files.length)await I.load(['ankara']);if(feats().walk_scores?.available)await I.load(['foot']);if(feats().reach?.available)await I.load(['reach','where']);if(feats().archetypes_v2?.available)await I.load(['arch2']);if(['change_flipped','change_grew','change_densified'].some(k=>feats()[k]?.available))await I.load(['change']);
  await Promise.all(files.map(f=>new Promise(ok=>{const sc=document.createElement('script');sc.src='../ui/'+f;sc.async=false;sc.onload=sc.onerror=ok;document.head.appendChild(sc)})));
}
/* Layer definitions written as {sub:()=>[...], v:(p,sub)=>..., cat/cats, div:[lo,0,hi], pol/polE} are turned into the core shape. */
const NORM=d=>{const o={...d,metrics:true},cats=d.cats;
  if(d.sub&&typeof d.sub==='function'){o.sub=d.sub();o.vs=d.cat||d.v;delete o.v}
  else if(d.cat){const k=d.cat;o.v=p=>k(p);}
  if(d.cat){o.cats=cats;o.fmt=k=>(cats().find(c=>c[0]===k)||[])[1]??k;delete o.cat}
  if(d.div&&d.div.length===3){o.div=[d.div[0],d.div[2]];o.pal=d.pal||DIV;o.lab=d.divlab||[`${I.t('ankara.shrank')} ${-d.div[0]}%`,'0',`${I.t('ankara.grew')}${d.div[2]}%+`]}
  if(d.pol)o.ramp={pal:POL,at:v=>(v-20)/60,lab:[I.t('ankara.erdo_an_80'),'50/50',I.t('ankara.k_l_daro_lu_80')]};
  if(d.polE)o.ramp={pal:POL,at:v=>(80-v)/60,lab:['80%+','50%',I.t('ankara.20_or_less')]};
  if(d.pol||d.polE){delete o.pol;delete o.polE}
  return o};
const grpL=g=>I.has('atlas.grp.'+g)?I.t('atlas.grp.'+g):I.has(g)?I.t(g):g;
const T=()=>TH||(TH=(s=>Object.fromEntries(['sel','edge','nodata','ink','casing'].map(k=>[k,s.getPropertyValue('--'+k).trim()])))(getComputedStyle(document.documentElement)));
addEventListener('atlas-theme',()=>{TH=null;if(lay){lay.setStyle(style);legend()}distGeo?.setStyle({color:T().ink});casings.forEach(l=>l.setStyle({color:T().casing}))});

const cityName=slug=>I.has('city.'+slug)?I.t('city.'+slug):(NAMES[slug]||slug);
const unitName=slug=>I.has('cityunit.'+slug)?I.t('cityunit.'+slug):C.unit;
const groupLabel=g=>I.has('atlas.group.'+g)?I.t('atlas.group.'+g):g;
const localLabel=(k,l)=>{const key=`atlas.local.${k}.${fnv(k+'|'+l)}`;return I.has(key)?I.t(key):l};
const elDerivedLabel=d=>{const key=`atlas.el_derived.${d.id}.${fnv(d.id+'|'+d.label)}`;return I.has(key)?I.t(key):d.label};
const localTag=tag=>{const k='atlas.prof.local_tag.'+String(tag||'census').replace(/[^a-z]+/gi,'_');return I.has(k)?I.t(k):tag};
const popLabel=l=>l==='estimate'?I.t('atlas.prof.pop_estimate'):I.t('atlas.prof.pop_official');
const nameOf=p=>p.en?`${p.en} · ${p.name}`:p.name;
const byV=o=>Object.entries(o).sort((a,b)=>b[1]-a[1]||(a[0]<b[0]?-1:1));
const kindOf=k=>I.has('atlas.kind.'+k)?I.t('atlas.kind.'+k):k;
const fieldMax={};
const CUR_MAP={usd:'USD',eur:'EUR',gbp:'GBP',jpy:'JPY',krw:'KRW',cad:'CAD',aud:'AUD',sek:'SEK',dkk:'DKK',mxn:'MXN',brl:'BRL',ars:'ARS'};
const fmtVal=(f,v,compact=true)=>v==null?'–':f==='pct'?I.pct(v,1):f==='age'||f==='num'?I.n(v,1):CUR_MAP[f]?I.cur(v,CUR_MAP[f],{compact,cap:f==='usd'?200000:0}):I.n(v,1);
const hfmt=v=>v==null?'–':`${I.unit(Math.round(v),'meter',0)} · ~${I.t('common.unit.fl',{v:I.n(Math.max(1,Math.round(v/3.3)))})}`;
const grpColMap=()=>{const gs=[...new Set(F.map(f=>f.p.group))].sort();return Object.fromEntries(gs.map((g,i)=>[g,GCOL[i%GCOL.length]]))};

function loadMetrics(){
  if(metricsLoaded)return Promise.resolve();
  return MET_P||(MET_P=fetch('metrics.json',{cache:'no-cache'}).then(r=>r.json()).then(M=>{
    for(const [id,v] of Object.entries(M))if(byId[id])Object.assign(byId[id].p,v);
    metricsLoaded=true;
  }));
}
function loadProfile(id){
  const curP=byId[id]?.p;
  if(!curP||curP._full)return Promise.resolve();
  const bkt=bucketOf(id,C.buckets||1);
  if(!PROF_P.has(bkt))PROF_P.set(bkt,fetch(`profiles/${bkt}.json`,{cache:'no-cache'}).then(r=>r.json()).then(P=>{
    for(const [uid,v] of Object.entries(P))if(byId[uid])Object.assign(byId[uid].p,v,{_full:true});
  }));
  return PROF_P.get(bkt);
}
function loadElections(){
  if(EL)return Promise.resolve(EL);
  return EL_P||(EL_P=fetch(C.elections_url||'elections.json',{cache:'no-cache'}).then(r=>r.json()).then(e=>{
    EL=e;for(const x of e.elections)ELAB[x.id]=x;
    return e;
  }));
}
function loadUnitElections(id){
  if(EL)return Promise.resolve(EL);
  const bkt=bucketOf(id,C.buckets||1);
  if(!ELB_P.has(bkt))ELB_P.set(bkt,fetch(`el/${bkt}.json`,{cache:'no-cache'}).then(r=>r.json()).then(e=>{
    for(const x of e.elections)ELAB[x.id]=x;
    return e;
  }));
  return ELB_P.get(bkt);
}
function loadUnitTwins(id){
  const bkt=bucketOf(id,C.buckets||1);
  if(!TWP_P.has(bkt))TWP_P.set(bkt,fetch(`twins/${bkt}.json`,{cache:'no-cache'}).then(r=>r.json()));
  return TWP_P.get(bkt);
}

function layers(){
  const cn=cityName(C.slug),cen=C.centre_name,cenCensus=C.census;
  const L=[
   {grp:'people',id:'density',tag:'measured',label:I.t('atlas.layer.density'),def:I.t('atlas.def.density'),v:p=>p.res?p.density:null,fmt:v=>I.perKm2(v),log:1},
   {grp:'people',id:'pop',tag:'measured',label:I.t('atlas.layer.pop'),def:I.t('atlas.def.pop'),v:p=>p.pop,fmt:v=>I.n(v)},
   ...C.fields.map(([k,l,f])=>({grp:'who',id:'l_'+k,tag:'measured',label:localLabel(k,l),def:I.t('atlas.def.local',{city:cn,census:cenCensus}),v:p=>p.res?p.local?.[k]??null:null,fmt:v=>fmtVal(f,v)})),
   {grp:'walking',id:'walk',tag:'derived',label:I.t('atlas.layer.walk',{city:cn}),def:I.t('atlas.def.walk',{city:cn}),v:p=>p.walk?.score??null,fmt:v=>I.n(Math.round(v))},
   {grp:'walking',id:'gwalk',tag:'derived',label:I.t('atlas.layer.gwalk'),def:I.t('atlas.def.gwalk'),v:p=>p.walk?.global??null,fmt:v=>I.n(Math.round(v))},
   {grp:'walking',id:'every',tag:'measured',label:I.t('atlas.layer.every'),def:I.t('atlas.def.every'),v:p=>p.res&&p.m?.poi_near?EVERY.reduce((a,k)=>a+(p.m.poi_near[k]||0),0):null,fmt:v=>I.n(v),log:1},
   {grp:'walking',id:'food',tag:'measured',label:I.t('atlas.layer.food'),def:I.t('atlas.def.food'),v:p=>p.res?p.m?.poi_near?.food:null,fmt:v=>I.n(v),log:1},
   ...REACH.map(k=>({grp:'walking',id:'reach_'+k,tag:'model',label:reachLabel(k),def:I.t('atlas.def.reach'),v:p=>p.res?p.m?.reach?.[k]??null:null,fmt:v=>I.n(v),log:1})),
   {grp:'walking',id:'inter',tag:'measured',label:I.t('atlas.layer.inter'),def:I.t('atlas.def.inter'),v:p=>p.m?.junc_km2,fmt:v=>I.n(v)},
   {grp:'walking',id:'ess',tag:'model',label:I.t('atlas.layer.ess'),def:I.t('atlas.def.ess'),v:p=>p.res?p.m?.ess800:null,fmt:v=>I.pct(Math.round(v))},
   {grp:'walking',id:'green',tag:'measured',label:I.t('atlas.layer.green'),def:I.t('atlas.def.green'),v:p=>p.m?.green_pct,fmt:v=>I.pct(v,1)},
   {grp:'walking',id:'greenpc',tag:'measured',label:I.t('atlas.layer.greenpc'),def:I.t('atlas.def.greenpc'),v:p=>p.res?p.m?.green_pc:null,fmt:v=>I.m2(Math.round(v)),log:1},
   {grp:'transit',id:'rail',tag:'model',label:I.t('atlas.layer.rail'),def:I.t('atlas.def.rail'),v:p=>p.res?p.m?.rail800:null,fmt:v=>I.pct(Math.round(v))},
   {grp:'transit',id:'bus',tag:'model',label:I.t('atlas.layer.bus'),def:I.t('atlas.def.bus'),v:p=>p.res?p.m?.bus300:null,fmt:v=>I.pct(Math.round(v))},
   {grp:'transit',id:'centre',tag:'measured',label:I.t('atlas.layer.centre',{centre:cen}),def:I.t('atlas.def.centre',{centre:cen}),v:p=>p.centre_km,fmt:v=>I.unit(v,'kilometer',1)},
   {grp:'buildings',id:'cover',tag:'measured',label:I.t('atlas.layer.cover'),def:I.t('atlas.def.cover'),v:p=>p.m?.cover,fmt:v=>I.pct(v,1)},
   {grp:'buildings',id:'height',tag:'model',label:I.t('atlas.layer.height'),def:I.t('atlas.def.height'),v:p=>p.ht?.m??null,fmt:hfmt},
   {grp:'buildings',id:'tall',tag:'model',label:I.t('atlas.layer.tall'),def:I.t('atlas.def.tall'),v:p=>p.ht?.m90??null,fmt:hfmt},
   {grp:'buildings',id:'floors',tag:'measured',label:I.t('atlas.layer.floors'),def:I.t('atlas.def.floors'),v:p=>p.ht?.osm??null,fmt:v=>I.t('common.unit.fl',{v:I.n(v,1)})},
   {grp:'buildings',id:'fp',tag:'measured',label:I.t('atlas.layer.fp'),def:I.t('atlas.def.fp'),v:p=>p.m?.fp_med,fmt:v=>I.m2(Math.round(v)),log:1},
   {grp:'land',id:'heat',tag:'measured',label:I.t('atlas.layer.heat'),def:I.t('atlas.def.heat'),v:p=>p.res&&(p.land?.passes||0)>=3?p.land.heat:null,fmt:v=>I.tempDelta(v,1),div:[-4,4],pal:HEAT,lab:[I.t('atlas.legend.cooler'),I.t('atlas.legend.city_avg'),I.t('atlas.legend.hotter')]},
   {grp:'land',id:'slope',tag:'measured',label:I.t('atlas.layer.slope'),def:I.t('atlas.def.slope'),v:p=>p.land?.slope,fmt:v=>I.pct(v,1)},
   {grp:'land',id:'elev',tag:'measured',label:I.t('atlas.layer.elev'),def:I.t('atlas.def.elev'),v:p=>p.land?.elev_m,fmt:v=>I.unit(Math.round(v),'meter',0)},
   {grp:'land',id:'road',tag:'measured',label:I.t('atlas.layer.road'),def:I.t('atlas.def.road'),v:p=>p.res?p.m?.road100:null,fmt:v=>I.pct(Math.round(v))},
  ];
  L.push(...hook('layers'));
  const em=EL||C.el_meta;
  if(em){const rev=em.elections.slice().reverse(),res=(p,e)=>EL?.m[p.id]?.[e];
    let sub=em.sub;
    if(!sub&&EL){sub=[];for(const e of rev){const tot={},n=Object.keys(EL.m).length;for(const m of Object.values(EL.m))if(m[e.id])for(const [k,v] of Object.entries(m[e.id][2]))tot[k]=(tot[k]||0)+v;
      Object.entries(tot).filter(([,v])=>v/n>=3).sort((a,b)=>b[1]-a[1]).forEach(([k])=>sub.push([e.id+'|'+k,e.label+': '+k]))}}
    if(sub)L.push({grp:'elections',id:'vote',tag:'measured',label:I.t('atlas.layer.vote'),def:I.t('atlas.def.vote'),sub,vs:(p,s)=>{const [e,k]=s.split('|'),r=res(p,e);return r?(r[2][k]??0):null},fmt:v=>I.pct(v,1)});
    if(em.has_turnout||(EL&&Object.values(EL.m).some(m=>Object.values(m).some(r=>r[0]!=null))))L.push({grp:'elections',id:'turnout',tag:'measured',label:I.t('atlas.layer.turnout'),def:I.t('atlas.def.turnout'),sub:rev.map(e=>[e.id,e.label]),vs:(p,s)=>res(p,s)?.[0]??null,fmt:v=>I.pct(v,1)});
    for(const d of em.derived||[])L.push({grp:'elections',id:'d_'+d.id,tag:'derived',label:elDerivedLabel(d),def:I.t('atlas.def.el_derived'),v:p=>EL?.d[p.id]?.[d.id]??null,fmt:d.fmt==='pp'?v=>I.pp(v,1):d.fmt==='pct'?v=>I.pct(v,1):v=>I.n(v,2),...(d.div?{div:[-d.div,d.div],pal:HEAT,lab:[I.t('atlas.legend.pp_neg',{v:I.n(d.div)}),I.n(0),I.t('atlas.legend.pp_pos',{v:I.n(d.div)})]}:{})});
  }
  return L}

function quant(vals,k=7){const s=vals.slice().sort((a,b)=>a-b);const br=[];for(let i=1;i<=k;i++)br.push(s[Math.min(s.length-1,Math.floor(i*s.length/k)-1)]);return br}
function applyLayer(id,s,sync=true){
  let b=LAYERS.find(l=>l.id===id)||LAYERS[0];
  if(catGrp&&b.grp!==catGrp){catGrp='';fillLayers();chipApi?.render()}
  $('#layer').value=b.id;const ss=$('#sublayer');
  if(b.sub&&b.sub.length){ss.hidden=false;const k=b.sub.some(x=>x[0]===s)?s:b.sub[0][0];ss.innerHTML=b.sub.map(([v,l])=>`<option value="${esc(v)}"${v===k?' selected':''}>${esc(l)}</option>`).join('');
    b={...b,s:k,label:b.label+': '+b.sub.find(x=>x[0]===k)[1],v:p=>b.vs(p,k)}}else ss.hidden=true;
  cur=b;
  const vals=F.map(f=>cur.v(f.p)).filter(v=>v!=null&&isFinite(v));brk=cur.div||cur.cats?null:cur.steps||quant(vals);
  lay.setStyle(style);legend();chipApi?.render();
  if(sync)A.syncUrl({layer:cur.id,sub:cur.s||null});
  if(!$('#explore').hidden)explore();
  window.AtlasDiscover?.update();
}
function setLayer(id,s,sync=true){
  const b=LAYERS.find(l=>l.id===id)||LAYERS[0];
  if(b.grp==='elections'&&!b.metrics&&!EL){loadElections().then(()=>applyLayer(id,s,sync));return}
  if(!CORE_IDS.has(b.id)&&(b.grp!=='elections'||b.metrics)&&!metricsLoaded){loadMetrics().then(()=>applyLayer(id,s,sync));return}
  applyLayer(id,s,sync);
}
/* Cities whose summers are too cloudy for a full heat map (Stockholm, Toronto) say so wherever heat is shown: C.heat_partial comes from
   the build (land_heat.json). Blank neighbourhoods have no reading; they are drawn as no-data, never as cool. */
function heatWarn(){const h=C.heat_partial;if(!h)return '';
  return `<p class="heat-warn small" role="note">${I.th('atlas.heat.partial',{pct:I.pct(Math.round(h.share_pct)),city:cityName(C.slug),url:h.source_url})}</p>`}
function color(v){if(cur.cats){if(v==null)return null;const c=cur.cats().find(x=>x[0]===v);return c?c[2]:'#bbb'}
  if(v==null||!isFinite(v))return null;
  if(cur.ramp)return R(cur.ramp.pal)[Math.round(clip(cur.ramp.at(v))*6)];
  if(cur.div){const t=v<0?3-3*clip(v/cur.div[0]):3+3*clip(v/cur.div[1]);return R(cur.pal)[Math.round(t)]}
  let i=brk.findIndex(b=>v<=b);if(i<0)i=SEQ.length-1;return R(SEQ)[i]}
/* AtlasCore.filter {test, label, clear}, set by a module: neighbourhoods that fail the test fade out, and the legend says so */
function style(ft){const p=ft.properties,c=color(cur.v(p)),on=p.id===sel,off=window.AtlasCore.filter&&!window.AtlasCore.filter.test(p);
  return {color:on?T().sel:(c?T().edge:T().nodata),weight:on?3:.5,dashArray:c?null:'3 3',fillColor:c||'transparent',fillOpacity:c?(off?.08:.82):0}}
function legend(){
  const vals=F.map(f=>cur.v(f.p)).filter(v=>v!=null&&isFinite(v));
  const sv=sel&&byId[sel]?cur.v(byId[sel].p):null;
  const hist=cur.cats?'':A.legendHistogram({values:vals,selected:sv,colorFn:color,log:!!cur.log,div:cur.div});
  const tagTxt=cur.tag?`<span class="est-pill" data-q="${esc(cur.tag)}">${esc(I.has('atlas.tag.'+cur.tag)?I.t('atlas.tag.'+cur.tag):cur.tag)}</span>`:'';
  let h=`<div class="leg-head"><b>${esc(cur.label)}</b><div class="row" style="gap:4px;flex:none">${tagTxt}<button type="button" class="leg-toggle">${esc(I.t(legCollapsed?'atlas.legend.more':'atlas.legend.less'))}</button></div></div>`;
  h+=`<div class="leg-body">${cur.def?`<p class="leg-def">${esc(cur.def)}</p>`:''}${cur.id==='heat'?heatWarn():''}${hist}`;
  if(cur.cats){const used=new Set(F.map(f=>cur.v(f.p)));h+=`<div class="lcats">${cur.cats().filter(c=>used.has(c[0])).map(c=>`<span><i style="background:${c[2]}"></i>${esc(c[1])}</span>`).join('')}</div>`}
  else if(cur.ramp)h+=`<div class="ramp">${R(cur.ramp.pal).map(c=>`<i style="background:${c}"></i>`).join('')}</div><div class="rlab">${cur.ramp.lab.map(x=>`<span>${esc(x)}</span>`).join('')}</div>`;
  else if(cur.div)h+=`<div class="ramp">${R(cur.pal).map(c=>`<i style="background:${c}"></i>`).join('')}</div><div class="rlab">${cur.lab.map(x=>`<span>${esc(x)}</span>`).join('')}</div>`;
  else if(brk.length)h+=`<div class="ramp">${R(SEQ).map(c=>`<i style="background:${c}"></i>`).join('')}</div><div class="rlab"><span>${esc(I.t('atlas.legend.low'))}</span><span>≤${esc(cur.fmt(brk[2]))}</span><span>≤${esc(cur.fmt(brk[4]))}</span><span>${esc(I.t('atlas.legend.high'))}</span></div>`;
  h+=`<div class="mute" style="margin-top:4px">${esc(I.t('atlas.legend.nodata'))}</div></div>`;
  const flt=window.AtlasCore.filter;if(flt)h+=`<div class="leg-filter">${esc(I.t('foot.filter'))}: <b>${esc(flt.label())}</b> <button type="button" class="leg-unfilter" aria-label="${esc(I.t('foot.all'))}">×</button></div>`;
  const leg=$('#legend');leg.classList.toggle('collapsed',legCollapsed);leg.innerHTML=h;
  const tg=leg.querySelector('.leg-toggle');if(tg)tg.onclick=()=>{legCollapsed=!legCollapsed;legend()};
  if(flt)leg.querySelector('.leg-unfilter').onclick=()=>flt.clear();
}
function bars(rows,max=100){return '<div class="bars">'+rows.map(([l,v,txt,mark,mx])=>{const M=mx??max;return `<div class="bar"><span>${esc(l)}</span><span class="t"><i style="width:${clip((v??0)/M)*100}%"></i>${mark!=null?`<u style="left:${clip(mark/M)*100}%"></u>`:''}</span><em>${esc(txt)}</em></div>`}).join('')+'</div>'}
function cityLink(c,id,label){const href=`../${c}/#${encodeURIComponent(id)}`;return `<a href="${href}">${esc(label)}</a>`}

function profile(p){
  const cn=cityName(C.slug);
  let h=`<p class="small mute" style="margin:0 0 4px">${esc(p.group)} · ${esc(cn)}</p><div class="prof-head"><h2>${esc(p.en||p.name)}</h2></div>`;
  if(p.en)h+=`<p class="mute" style="margin:4px 0 0">${esc(p.name)}</p>`;
  h+=`<div class="prof-actions v2only"><button type="button" id="toA">${esc(I.t('atlas.action.compare_a'))}</button><button type="button" id="toB">${esc(I.t('atlas.action.compare_b'))}</button><button type="button" id="pzoom">${esc(I.t('atlas.action.zoom'))}</button><button type="button" id="pshare">${esc(I.t('atlas.action.share'))}</button><a class="lab-link adv-only" href="../ui/lab.html?city=${encodeURIComponent(C.slug)}&unit=${encodeURIComponent(p.id)}">↗ ${esc(I.t('common.mode.open_lab'))}</a></div>`;
  if(!p._full){
    h+=`<div class="kpis k4">
     <div><b>${I.n(p.pop)}</b><span>${esc(I.t('atlas.prof.residents_sub',{label:popLabel(C.pop_label)}))}</span></div>
     <div><b>${I.n(p.density)}</b><span>${esc(I.t('atlas.prof.per_km2'))}</span></div>
     <div><b>${I.n(p.area_km2,2)}</b><span>${esc(I.t('atlas.prof.km2'))}</span></div>
     <div><b>${I.unit(p.centre_km,'kilometer',1)}</b><span>${esc(I.t('atlas.prof.from_centre',{centre:C.centre_name}))}</span></div></div>
     <p class="small mute" style="margin-top:12px">${esc(I.t('common.loading'))}</p>`;
    $('#profile').innerHTML=h;
    $('#toA')?.addEventListener('click',()=>{cmp[0]=p.id;tab('compare')});
    $('#toB')?.addEventListener('click',()=>{cmp[1]=p.id;tab('compare')});
    $('#pzoom')?.addEventListener('click',()=>select(p.id,true));
    A.shareButton($('#pshare'),()=>location.href);
    Directory.mount($('#profile'),C.slug,p);
    loadProfile(p.id).then(()=>{if(sel===p.id){profile(byId[p.id].p);window.AtlasDiscover?.update()}});
    return;
  }
  const m=p.m,L=p.land;
  h+=`<p class="desc">${esc(A.description(p,{fields:C.fields,localLabel,fmtVal,kindOf}))}</p><div class="kpis k4">
   <div><b>${I.n(p.pop)}</b><span>${esc(I.t('atlas.prof.residents_sub',{label:popLabel(C.pop_label)}))}</span></div>
   <div><b>${I.n(p.density)}</b><span>${esc(I.t('atlas.prof.per_km2'))}</span></div>
   <div><b>${I.n(p.area_km2,2)}</b><span>${esc(I.t('atlas.prof.km2'))}</span></div>
   <div><b>${I.unit(p.centre_km,'kilometer',1)}</b><span>${esc(I.t('atlas.prof.from_centre',{centre:C.centre_name}))}</span></div></div>`;
  h+=hook('profileTop',p).join('');
  if(!C.elections)h+=`<div id="contests"><h3>${esc(I.t('atlas.el.title'))}</h3>${Directory.history(null,p.id)}</div>`;
  else if(EL)h+=`<div id="contests">${elBlock(p,EL)}</div>`;
  else h+=`<details class="prof-det" id="el-det"><summary>${esc(I.t('atlas.el.title'))} <span class="est">${esc(I.t('atlas.tag.measured'))}</span></summary><div id="contests"><p class="small mute">${esc(I.t('atlas.el.loading'))}</p></div></details>`;
  if(p.res){
    const lf=C.fields.filter(([k])=>p.local?.[k]!=null);
    if(lf.length){
      h+=`<h3>${esc(I.t('atlas.prof.who_lives'))} <span class="est">${esc(localTag(C.local_tag))}</span></h3>${bars(lf.map(([k,l,f])=>{const v=p.local[k],a=C.city_avg[k],lb=localLabel(k,l);return f==='age'?[lb,v,I.n(v,1)+' · '+I.n(a,1),a,70]:f!=='pct'?[lb,v,fmtVal(f,v,true)+' · '+fmtVal(f,a,true),a,fieldMax[k]??=(C.field_max?.[k]||(Math.max(...F.map(u=>u.p.local?.[k]??0))*1.05))]:[lb,v,I.pct(Math.round(v))+' · '+I.pct(Math.round(a??0)),a,100]}))}`;
      h+=`<p class="small mute">${esc(I.t('atlas.prof.who_note',{city:cn,census:C.census}))}</p>`;
      if(p.local.age_check&&lf.some(([k])=>k==='median_age'||k==='p65'))h+=`<p class="small mute age-check">⚠ ${esc(I.t('atlas.age_check'))}</p>`;
    }
    if(p.walk){
      const wn=['atlas.walk.inter','atlas.walk.every','atlas.walk.ess','atlas.walk.bus','atlas.walk.flat'].map(k=>I.t(k));
      const ws=`${I.t('atlas.prof.walk_score',{score:I.n(p.walk.score),city:cn})}${p.walk.global!=null?' · '+I.t('atlas.prof.walk_global',{score:I.n(p.walk.global)}):''}`;
      h+=`<h3>${esc(I.t('atlas.prof.walk'))} <span class="est">${esc(ws)}</span></h3>${bars(wn.map((n,i)=>[n,p.walk.parts?.[i],p.walk.parts?.[i]==null?'–':I.n(p.walk.parts[i])+' / '+I.n(100)]),100)}<p class="small mute">${esc(I.t('atlas.prof.walk_note',{city:cn}))}</p>`;
    }
    h+=`<h3>${esc(I.t('atlas.prof.transit'))} <span class="est">OSM</span></h3><div class="kpis">
     <div><b>${m.rail800==null?'–':I.pct(Math.round(m.rail800))}</b><span>${esc(I.t('atlas.prof.rail800'))}</span></div>
     <div><b>${m.bus300==null?'–':I.pct(Math.round(m.bus300))}</b><span>${esc(I.t('atlas.prof.bus300'))}</span></div>
     <div><b>${m.ess800==null?'–':I.pct(Math.round(m.ess800))}</b><span>${esc(I.t('atlas.prof.ess800'))}</span></div>
     <div><b>${m.station?esc(m.station.name||I.t('atlas.prof.unnamed')):'–'}</b><span>${m.station?esc(I.t('atlas.prof.nearest_st',{kind:kindOf(m.station.kind),walk:I.dist(m.station.m)})):esc(I.t('atlas.prof.no_station'))}</span></div></div>`;
  }
  h+=`<h3>${esc(I.t('atlas.prof.streets_bldgs'))} <span class="est">${esc(I.t('atlas.prof.src_osm_ghsl'))}</span></h3><div class="kpis">
   <div><b>${I.n(m.bldg)}</b><span>${esc(I.t('atlas.prof.bldgs_mapped'))}</span></div>
   <div><b>${I.pct(m.cover,1)}</b><span>${esc(I.t('atlas.prof.ground_built'))}</span></div>
   <div><b>${p.ht?.m!=null?esc(hfmt(p.ht.m)):'–'}</b><span>${esc(I.t('atlas.prof.sat_height'))}${p.ht?.m90!=null?' · '+esc(I.t('atlas.prof.tallest_tenth',{h:hfmt(p.ht.m90)})):''}</span></div>
   <div><b>${p.ht?.osm!=null?esc(I.t('common.unit.fl',{v:I.n(Math.round(p.ht.osm))})):'–'}</b><span>${p.ht?.osm!=null?esc(I.t('atlas.prof.osm_floors',{pct:I.pct(m.floors_tagged),tall:I.t('common.unit.fl',{v:I.n(Math.round(p.ht.osm90))})})):esc(I.t('atlas.prof.osm_floors_few'))}</span></div>
   <div><b>${m.fp_med==null?'–':esc(I.m2(Math.round(m.fp_med)))}</b><span>${esc(I.t('atlas.prof.fp_med'))}</span></div>
   <div><b>${m.junc_km2==null?'–':I.n(m.junc_km2)}</b><span>${esc(I.t('atlas.prof.inter_km2'))}</span></div>
   <div><b>${I.pct(m.green_pct,1)}</b><span>${esc(I.t('atlas.prof.public_green'))}${m.green_pc!=null?' · '+esc(I.t('atlas.prof.green_pc_note',{v:I.m2(Math.round(m.green_pc))})):''}</span></div></div>`;
  if(m.poi){const mx=Math.max(1,...AMEN.map(k=>m.poi_near[k]||0));
    h+=`<h3>${esc(I.t('atlas.prof.amenities'))} <span class="est">OSM + Overture</span></h3>${bars(AMEN.map(k=>[I.t('atlas.amen.'+k),m.poi_near[k]||0,I.n(m.poi[k])+' · '+I.n(m.poi_near[k])]),mx)}<p class="small mute">${esc(I.t('atlas.prof.amen_note'))}</p>`}
  h+=window.AtlasCore.footBlock?.(p)||'';
  if(m.reach)h+=`<h3>${esc(I.t('atlas.prof.reach'))} <span class="est">OSM + Overture</span></h3>${bars(REACH.map(k=>[I.t('atlas.amen.'+k),m.reach[k],I.n(m.reach[k])]),Math.max(1,...REACH.map(k=>m.reach[k])))}<p class="small mute">${esc(I.t('atlas.def.reach'))}</p>`;
  h+=`<h3>${esc(I.t('atlas.prof.land_heat'))} <span class="est">${esc(I.t('atlas.tag.measured'))}</span></h3><div class="kpis">
   <div><b>${L.elev_m==null?'–':esc(I.unit(Math.round(L.elev_m),'meter',0))}</b><span>${esc(I.t('atlas.prof.elev'))}</span></div>
   <div><b>${L.slope==null?'–':esc(I.pct(L.slope,1))}</b><span>${esc(I.t('atlas.prof.slope'))}${L.relief_m!=null?' · '+esc(I.t('atlas.prof.relief',{v:I.unit(Math.round(L.relief_m),'meter',0)})):''}</span></div>
   <div><b>${L.heat==null?'–':esc(I.tempDelta(L.heat,1))}</b><span>${esc(I.t('atlas.prof.heat'))}${L.lst_c!=null?` (${esc(I.t('atlas.prof.heat_detail',{temp:I.temp(Math.round(L.lst_c),0),passes:L.passes}))})`:''}</span></div>
   <div><b>${m.road100==null?'–':esc(I.pct(Math.round(m.road100)))}</b><span>${esc(I.t('atlas.prof.road100'))}</span></div></div>${heatWarn()}${C.heat_partial&&L.heat==null?`<p class="small mute">${esc(I.t('atlas.heat.partial_blank'))}</p>`:''}`;
  if(p.similar?.length)h+=`<h3>${esc(I.t('atlas.prof.similar',{city:cn}))} <span class="est">${esc(I.t('atlas.prof.similar_tag'))}</span></h3><ol class="sim">${p.similar.filter(id=>byId[id]).map(id=>{const q=byId[id].p;return `<li><a href="#${encodeURIComponent(id)}">${esc(q.en||q.name)}</a> <span class="mute small">${esc(q.group)}</span></li>`}).join('')}</ol>`;
  if(p.res&&p.pop>=1000&&feats().twins?.available!==false){h+=`<details class="prof-det" id="twins-det"><summary>${esc(I.t('atlas.prof.twins'))} <span class="est">${esc(I.t('atlas.prof.twins_tag'))}</span></summary><div id="twins"><p class="small mute">${esc(I.t('common.loading'))}</p></div><p class="small mute">${esc(I.t('atlas.prof.twins_note'))}</p></details>`}
  h+=hook('profile',p).join('');
  $('#profile').innerHTML=h;
  $('#toA')?.addEventListener('click',()=>{cmp[0]=p.id;tab('compare')});
  $('#toB')?.addEventListener('click',()=>{cmp[1]=p.id;tab('compare')});
  $('#pzoom')?.addEventListener('click',()=>select(p.id,true));
  A.shareButton($('#pshare'),()=>location.href);
  Directory.mount($('#profile'),C.slug,p);
  hook('bind',p);
  const elDet=$('#el-det');
  if(elDet)elDet.ontoggle=()=>{if(!elDet.open)return;elDet.ontoggle=null;loadUnitElections(p.id).then(el=>{if(sel===p.id&&$('#contests'))$('#contests').innerHTML=elBlock(p,el)}).catch(()=>{if(sel===p.id&&$('#contests'))$('#contests').innerHTML=`<p class="small mute">${esc(I.t('atlas.el.err'))}</p>`})};
  const twDet=$('#twins-det');
  if(twDet)twDet.ontoggle=()=>{if(!twDet.open)return;twDet.ontoggle=null;loadUnitTwins(p.id).then(TW=>{const t=TW.twins[p.id];if(sel!==p.id||!$('#twins'))return;
    $('#twins').innerHTML=t?Object.entries(t).sort((a,b)=>I.collator().compare(cityName(a[0]),cityName(b[0]))).map(([c,list])=>`<div class="twin"><b>${esc(cityName(c))}</b>: ${list.map(id=>{const [n,g]=TW.names[c][id];return cityLink(c,id,n)+` <span class="mute small">${esc(g)}</span>`}).join(', ')}</div>`).join(''):`<p class="small mute">${esc(I.t('atlas.prof.twins_none'))}</p>`}).catch(()=>{if($('#twins'))$('#twins').innerHTML=`<p class="small mute">${esc(I.t('atlas.prof.twins_err'))}</p>`})};
}
function select(id,zoom,stay=false){const f=byId[id];if(!f)return;sel=id;lay.setStyle(style);legend();profile(f.p);if(!stay)tab('profile');
  A.syncUrl({id,name:f.p.en||f.p.name,city:C.slug,cityName:C.name});
  const el=$('#explore .lab-link');if(el)el.href=`../ui/lab.html?city=${encodeURIComponent(C.slug)}&unit=${encodeURIComponent(id)}${cmp[1]&&cmp[1]!==id?'&cmp='+encodeURIComponent(cmp[1]):(cmp[0]&&cmp[0]!==id?'&cmp='+encodeURIComponent(cmp[0]):'')}`;
  if(zoom)map.fitBounds(f.layer.getBounds(),{maxZoom:14,padding:[30,30]});
  if(innerWidth<=900&&!zoom&&!stay)$('aside').scrollIntoView({behavior:'smooth'});
  window.AtlasDiscover?.update()}

/* ---------------- Explore & Compare ---------------- */
let MET=null;
function metrics(){if(MET)return MET;MET=[];for(const L of LAYERS){if(L.cats||L.ramp&&L.nometric)continue;
  if(L.sub)for(const [k,n] of L.sub)MET.push({id:L.id+'|'+k,label:L.label+': '+n,grp:grpL(L.grp),rawGrp:L.grp,v:p=>L.vs(p,k),fmt:L.fmt,L,k});
  else MET.push({id:L.id,label:L.label,grp:grpL(L.grp),rawGrp:L.grp,v:L.v,fmt:L.fmt,L,k:null})}return MET}
const metOf=id=>metrics().find(m=>m.id===id)||metrics()[0];
function metSelect(id,val){const ms=metrics(),gs=[...new Set(ms.map(m=>m.grp))];return `<select id="${id}">${gs.map(G=>`<optgroup label="${esc(G)}">${ms.filter(m=>m.grp===G).map(m=>`<option value="${esc(m.id)}"${m.id===val?' selected':''}>${esc(m.label)}</option>`).join('')}</optgroup>`).join('')}</select>`}

function drawScatter(){
  const mx=metOf(X.x),my=metOf(X.y);if(!mx||!my)return;
  if((mx.rawGrp==='elections'||my.rawGrp==='elections')&&!EL){$('#scat').innerHTML=`<p class="small mute">${esc(I.t('atlas.el.loading'))}</p>`;loadElections().then(()=>{LAYERS=layers();MET=null;if(!$('#explore').hidden)drawScatter()});return}
  const pts=F.map(f=>f.p).filter(p=>(p.pop||0)>=X.minpop).map(p=>[mx.v(p),my.v(p),p]).filter(([a,b])=>a!=null&&b!=null&&isFinite(a)&&isFinite(b)&&(!X.logx||a>0)&&(!X.logy||b>0));
  if(pts.length<3){$('#scat').innerHTML=`<p class="mute">${esc(I.t('atlas.explore.too_few'))}</p>`;return}
  const gc=grpColMap();
  const res=A.scatterSVG({pts,xLabel:mx.label,yLabel:my.label,xFmt:mx.fmt,yFmt:my.fmt,logx:X.logx,logy:X.logy,sizeByPop:X.size,getPop:p=>p.pop||0,getGroupColor:p=>gc[p.group]||'var(--acc)',getTitle:(p,a,b)=>`${p.en||p.name} · ${p.group}\n${mx.label}: ${mx.fmt(a)}\n${my.label}: ${my.fmt(b)}`,selectedId:sel});
  const stats=I.th('atlas.explore.stats',{n:res.n,r:res.r==null?'–':I.n(res.r,2),r2:res.r2==null?'–':I.n(res.r2,2),rho:res.rho==null?'–':I.n(res.rho,2)})+(X.logx||X.logy?esc(I.t('atlas.explore.stats_log')):'');
  const gs=Object.entries(gc);
  $('#scat').innerHTML=`<p class="stat">${stats}</p>${res.svg}<p class="small mute" style="margin:4px 0">${esc(I.t('atlas.explore.scatter_hint',{y:my.label+(X.logy?' '+I.t('atlas.explore.log_tag'):'')}))}</p>`
    +(gs.length<=12?`<div class="leg">${gs.map(([d,c])=>`<span><i style="background:${c};height:9px;width:9px;border-radius:50%"></i>${esc(d)}</span>`).join('')}</div>`:'');
  $('#scat svg').onclick=e=>{const c=e.target.closest('circle[data-id]');if(c)select(c.dataset.id,true,true)};
}
function drawRank(){
  const m=metOf(X.rk);
  if(m.rawGrp==='elections'&&!EL){$('#rkout').innerHTML=`<p class="small mute">${esc(I.t('atlas.el.loading'))}</p>`;loadElections().then(()=>{LAYERS=layers();MET=null;if(!$('#explore').hidden)drawRank()});return}
  const rows=F.map(f=>f.p).filter(p=>(p.pop||0)>=X.minpop).map(p=>[m.v(p),p]).filter(([v])=>v!=null&&isFinite(v)).sort((a,b)=>b[0]-a[0]);
  const li=(arr,off)=>arr.map(([v,p],i)=>`<li><button data-id="${esc(p.id)}"><b>${I.n(off(i))}</b><span>${esc(p.en||p.name)} <span class="mute small">${esc(p.group)}</span></span><span>${esc(m.fmt(v))}</span></button></li>`).join('');
  const n=rows.length,k=Math.min(15,Math.floor(n/2));
  $('#rkout').innerHTML=`<p class="small mute">${esc(I.t('atlas.explore.rank_count',{n}))}</p><h3>${esc(I.t('atlas.explore.highest'))}</h3><ol class="lst">${li(rows.slice(0,k),i=>i+1)}</ol><h3>${esc(I.t('atlas.explore.lowest'))}</h3><ol class="lst">${li(rows.slice(-k).reverse(),i=>n-i)}</ol>`;
  $('#rkout').onclick=e=>{const b=e.target.closest('button[data-id]');if(b)select(b.dataset.id,true,true)};
}
function drawGroups(){
  const m=metOf(X.dm),pol=m.rawGrp==='elections';
  if(pol&&!EL){$('#dout').innerHTML=`<p class="small mute">${esc(I.t('atlas.el.loading'))}</p>`;loadElections().then(()=>{LAYERS=layers();MET=null;if(!$('#explore').hidden)drawGroups()});return}
  const wf=pol?(p=>{const ms=EL?.m?.[p.id];if(!ms)return p.pop||0;const vs=Object.values(ms).map(r=>r[1]).filter(Boolean);return vs.length?vs[vs.length-1]:(p.pop||0)}):(p=>p.pop||0);
  const gc=grpColMap(),groups=[...new Set(F.map(f=>f.p.group))];
  const ds=groups.map(g=>{const rows=F.map(f=>f.p).filter(p=>p.group===g);return [g,A.wmean(rows,m.v,wf),rows.reduce((a,p)=>a+(p.pop||0),0),rows.reduce((a,p)=>a+(p.area_km2||0),0)]});
  const all=A.wmean(F.map(f=>f.p),m.v,wf);
  const vals=ds.map(x=>x[1]).filter(v=>v!=null),mx=Math.max(...vals.map(Math.abs),1e-9);
  const gName=groupLabel(C.group||'District');
  $('#dout').innerHTML=`<p class="small mute">${I.th('atlas.explore.grp_note',{group:gName,weight:I.t(pol?'atlas.explore.w_voters':'atlas.explore.w_pop'),city:cityName(C.slug),avg:all==null?'–':m.fmt(all)})}</p>`
    +bars(ds.slice().sort((a,b)=>(b[1]??-1e9)-(a[1]??-1e9)).map(([d,v])=>[d,v==null?0:Math.abs(v),v==null?'–':m.fmt(v)]),mx)
    +`<table class="cmp" style="margin-top:14px"><tr><th>${esc(gName)}</th><th>${esc(I.t('atlas.explore.col_people'))}</th><th>${esc(I.t('atlas.explore.col_km2'))}</th><th>${esc(I.t('atlas.explore.col_per_km2'))}</th></tr>${ds.slice().sort((a,b)=>b[2]-a[2]).map(([d,,pop,ar])=>`<tr><td><span class="dot" style="background:${gc[d]||'var(--acc)'}"></span>${esc(d)}</td><td>${I.n(pop)}</td><td>${I.n(ar,1)}</td><td>${ar?I.n(pop/ar):'–'}</td></tr>`).join('')}</table>`;
}
function explore(){
  if(!metricsLoaded){$('#explore').innerHTML=`<p class="mute">${esc(I.t('common.loading'))}</p>`;loadMetrics().then(()=>{if(!$('#explore').hidden)explore()});return}
  MET=null;
  const XV=hook('exploreViews');
  const views=[['scatter',I.t('atlas.explore.scatter')],['rank',I.t('atlas.explore.rank')],['groups',groupLabel(C.group||'District')],...XV.map(v=>[v.id,v.label()]),['dl',I.t('atlas.explore.dl')]];
  const labHref=`../ui/lab.html?city=${encodeURIComponent(C.slug)}${sel?'&unit='+encodeURIComponent(sel):''}${cmp[1]&&cmp[1]!==sel?'&cmp='+encodeURIComponent(cmp[1]):(cmp[0]&&cmp[0]!==sel?'&cmp='+encodeURIComponent(cmp[0]):'')}`;
  let h=`<h2>${esc(I.t('atlas.explore.title'))}</h2><p><a class="lab-link" href="${labHref}">↗ ${I18n.esc(I18n.t('atlas.explore.title'))} · ${I18n.esc(I18n.t('atlas.header.all_cities'))}</a></p><div class="sub">${views.map(([k,n])=>`<button type="button" data-xv="${k}" class="${xv===k?'on':''}">${esc(n)}</button>`).join('')}</div>`;
  if(xv==='scatter'){
    h+=`<div class="ctl2"><label for="sx">${esc(I.t('atlas.explore.x'))}</label>${metSelect('sx',X.x)}<label for="sy">${esc(I.t('atlas.explore.y'))}</label>${metSelect('sy',X.y)}</div>
    <div class="row small" style="margin-top:8px"><label><input type="checkbox" id="lx"${X.logx?' checked':''}> ${esc(I.t('atlas.explore.log_x'))}</label><label><input type="checkbox" id="ly"${X.logy?' checked':''}> ${esc(I.t('atlas.explore.log_y'))}</label><label><input type="checkbox" id="sz"${X.size?' checked':''}> ${esc(I.t('atlas.explore.size_pop'))}</label><label>${esc(I.t('atlas.explore.min_pop'))} <input type="number" id="mp" value="${X.minpop}" min="0" step="500" style="width:90px;min-height:34px"></label></div><div id="scat"></div>`;
  } else if(xv==='rank'){
    h+=`<div class="ctl2"><label for="rk">${esc(I.t('atlas.explore.rank_by'))}</label>${metSelect('rk',X.rk)}</div><div class="row small" style="margin-top:8px"><label>${esc(I.t('atlas.explore.min_pop'))} <input type="number" id="mp" value="${X.minpop}" min="0" step="500" style="width:90px;min-height:34px"></label><button type="button" id="paint">${esc(I.t('atlas.explore.show_map'))}</button></div><div id="rkout"></div>`;
  } else if(xv==='groups'){
    h+=`<div class="ctl2"><label for="dm">${esc(I.t('atlas.explore.metric'))}</label>${metSelect('dm',X.dm)}</div><div id="dout"></div>`;
  } else if(XV.some(v=>v.id===xv)){
    h+=XV.find(v=>v.id===xv).html(CTX);
  } else {
    h+=`<p>${I.th('atlas.explore.dl_note')}</p><div class="row"><button type="button" id="dcsv">${esc(I.t('atlas.explore.dl_csv'))}</button><button type="button" id="dgeo">${esc(I.t('atlas.explore.dl_geo'))}</button></div>
    <ul class="small"><li><a href="${C.atlas_url||'atlas.json'}">atlas.json</a>: ${esc(I.t('atlas.explore.dl_atlas'))}</li>${feats().twins?.available!==false?`<li><a href="twins.json">twins.json</a>: ${esc(I.t('atlas.explore.dl_twins'))}</li>`:''}${C.rail?`<li><a href="rail.json">rail.json</a>: ${esc(I.t('atlas.explore.dl_rail'))}</li>`:''}${C.elections?`<li><a href="${C.elections_url||'elections.json'}">elections.json</a>: ${esc(I.t('atlas.explore.dl_elections'))}</li>`:''}</ul>`;
  }
  $('#explore').innerHTML=h;
  $('#explore .sub').onclick=e=>{const b=e.target.closest('button[data-xv]');if(b){xv=b.dataset.xv;explore()}};
  const on=(id,ev,fn)=>{const el=$('#'+id);if(el)el[ev]=fn};
  on('mp','oninput',e=>{X.minpop=+e.target.value||0;xv==='scatter'?drawScatter():drawRank()});
  if(xv==='scatter'){on('sx','onchange',e=>{X.x=e.target.value;drawScatter()});on('sy','onchange',e=>{X.y=e.target.value;drawScatter()});
    on('lx','onchange',e=>{X.logx=e.target.checked;drawScatter()});on('ly','onchange',e=>{X.logy=e.target.checked;drawScatter()});on('sz','onchange',e=>{X.size=e.target.checked;drawScatter()});drawScatter()}
  if(xv==='rank'){on('rk','onchange',e=>{X.rk=e.target.value;drawRank()});on('paint','onclick',()=>{const m=metOf(X.rk);setLayer(m.L.id,m.k)});drawRank()}
  if(xv==='groups'){on('dm','onchange',e=>{X.dm=e.target.value;drawGroups()});drawGroups()}
  XV.find(v=>v.id===xv)?.bind?.(CTX);
  if(xv==='dl'){on('dcsv','onclick',()=>A.downloadCSV(C.slug+'-atlas.csv',F.map(f=>f.p)));on('dgeo','onclick',()=>fetch(C.atlas_url||'atlas.json').then(r=>r.json()).then(a=>A.download(C.slug+'-atlas.geojson',JSON.stringify(a[C.atlas_key||'units']),'application/geo+json')))}
}

function compare(){
  if(!metricsLoaded){$('#compare').innerHTML=`<p class="mute">${esc(I.t('common.loading'))}</p>`;loadMetrics().then(()=>{if(!$('#compare').hidden)compare()});return}
  const opt=F.slice().sort((a,b)=>I.collator().compare(a.p.en||a.p.name,b.p.en||b.p.name)).map(f=>`<option value="${esc(f.p.id)}">${esc(f.p.en||f.p.name)} · ${esc(f.p.group)}</option>`).join('');
  const [a,b]=cmp.map(id=>id&&byId[id]?.p);
  let h=`<h2>${esc(I.t('atlas.compare.title'))}</h2><div class="row" style="margin-top:10px"><select id="ca" aria-label="${esc(I.t('atlas.compare.aria_a'))}"><option value="">${esc(I.t('atlas.compare.pick_a'))}</option>${opt}</select><select id="cb" aria-label="${esc(I.t('atlas.compare.aria_b'))}"><option value="">${esc(I.t('atlas.compare.pick_b'))}</option>${opt}</select></div>`;
  if(a&&b){
    const rows=[
      [I.t('atlas.compare.row.pop'),p=>p.pop,v=>I.n(v),0],
      [I.t('atlas.compare.row.density'),p=>p.res?p.density:null,v=>v==null?'–':I.n(v),0],
      [I.t('atlas.compare.row.area'),p=>p.area_km2,v=>I.n(v,2),0],
      [I.t('atlas.compare.row.centre',{centre:C.centre_name}),p=>p.centre_km,v=>I.unit(v,'kilometer',1),-1],
      [I.t('atlas.compare.row.walk'),p=>p.walk?.score??null,v=>v==null?'–':I.n(v),1],
      [I.t('atlas.compare.row.gwalk'),p=>p.walk?.global??null,v=>v==null?'–':I.n(v),1],
      [I.t('atlas.compare.row.rail800'),p=>p.res?p.m.rail800:null,v=>v==null?'–':I.pct(Math.round(v)),1],
      [I.t('atlas.compare.row.bus300'),p=>p.res?p.m.bus300:null,v=>v==null?'–':I.pct(Math.round(v)),1],
      [I.t('atlas.compare.row.ess800'),p=>p.res?p.m.ess800:null,v=>v==null?'–':I.pct(Math.round(v)),1],
      [I.t('atlas.compare.row.cover'),p=>p.m.cover,v=>I.pct(v,1),0],
      [I.t('atlas.compare.row.height'),p=>p.ht?.m??null,hfmt,0],
      [I.t('atlas.compare.row.inter'),p=>p.m.junc_km2,v=>v==null?'–':I.n(v),0],
      ...REACH.map(k=>[reachLabel(k),p=>p.res?p.m.reach?.[k]??null:null,v=>v==null?'–':I.n(v),1]),
      [I.t('atlas.compare.row.green'),p=>p.res?p.m.green_pc:null,v=>v==null?'–':I.m2(Math.round(v)),1],
      [I.t('atlas.compare.row.heat'),p=>p.res&&(p.land.passes||0)>=3?p.land.heat:null,v=>v==null?'–':I.tempDelta(v,1),0],
      [I.t('atlas.compare.row.slope'),p=>p.land.slope,v=>I.pct(v,1),0],
      ...C.fields.map(([k,l,f])=>[localLabel(k,l),p=>p.res?p.local?.[k]??null:null,v=>fmtVal(f,v,true),0,k==='median_age'||k==='p65'?p=>!!p.local?.age_check:null]),
      ...hook('compareRows')
    ];
    h+=`<table class="cmp" style="margin-top:12px"><tr><th></th><th>${esc(a.en||a.name)}</th><th>${esc(b.en||b.name)}</th></tr>${rows.map(([l,g,fm,dir,wf])=>{const va=g(a),vb=g(b);const wm=(p,v)=>wf&&v!=null&&wf(p)?` <span class="age-warn" role="img" title="${esc(I.t('atlas.age_check'))}" aria-label="${esc(I.t('atlas.age_check'))}">⚠</span>`:'';let ca='',cb='';if(dir&&va!=null&&vb!=null&&va!==vb){const aw=dir>0?va>vb:va<vb;ca=aw?'win':'';cb=aw?'':'win'}return `<tr><td>${esc(l)}</td><td class="${ca}">${esc(fm(va))}${wm(a,va)}</td><td class="${cb}">${esc(fm(vb))}${wm(b,vb)}</td></tr>`}).join('')}</table><p class="small mute">${esc(I.t('atlas.compare.note'))}</p>`;
  } else h+=`<p class="mute">${esc(I.t('atlas.compare.prompt'))}</p>`;
  $('#compare').innerHTML=h;
  $('#ca').value=cmp[0]||'';$('#cb').value=cmp[1]||'';
  $('#ca').onchange=e=>{cmp[0]=e.target.value;compare()};$('#cb').onchange=e=>{cmp[1]=e.target.value;compare()};
}

function aboutKeys(){const a=C.about;
  return `<h2>${esc(I.t(a.title))}</h2><p>${I.th(a.intro)}</p>${a.sections.map(sc=>`<h3>${esc(I.t(sc.h))}</h3>${sc.items.length?`<ul>${sc.items.map(k=>`<li>${I.th(k)}</li>`).join('')}</ul>`:''}${(sc.p||[]).map(k=>`<p>${I.th(k)}</p>`).join('')}`).join('')}<p class="mute small">${esc(I.t('ankara.built',{date:I.date(a.built,{dateStyle:'long',timeZone:'UTC'})}))}</p>`}
function about(){
  const foot = `<div class="about-foot small mute"><p>${esc(I.t('common.footer.analytics'))}</p><span data-ui-switch></span></div>`;
  if(C.about){$('#about').innerHTML=aboutKeys()+foot;window.AtlasUI?.mountUiSwitch($('#about [data-ui-switch]'));return}
  const full=hook('aboutFull');if(full.length){$('#about').innerHTML=full.join('')+foot;window.AtlasUI?.mountUiSwitch($('#about [data-ui-switch]'));return}
  const hp=(C.heat_passes||[]).map(d=>I.date(d+'T12:00:00Z',{dateStyle:'medium',timeZone:'UTC'}));
  const dates=hp.length?I.list(hp):'';
  const cn=cityName(C.slug);
  const notes=(C.notes||[]).map((n,i)=>{const k=`atlas.note.${C.slug}.${i}`;return `<li><b>${esc(cn)}:</b> ${I.has(k)?I.th(k):esc(n)}</li>`}).join('');
  $('#about').innerHTML=`<h2>${esc(I.t('atlas.about.title'))}</h2>
  <p>${I.th('atlas.about.intro',{city:cn,n:I.n(F.length),unit:unitName(C.slug),source:C.source})}</p>
  <ul>
   <li>${I.th('atlas.about.li.same')}</li>
   <li>${I.th('atlas.about.li.cov')}</li>
   ${notes}
   <li>${hp.length?I.th('atlas.about.li.heat_some',{count:hp.length,dates}):I.th('atlas.about.li.heat_none')}</li>
   ${C.heat_partial?`<li>${heatWarn().replace(/^<p[^>]*>|<\/p>$/g,'')}</li>`:''}
   <li>${I.th('atlas.about.li.height')}</li>
   <li>${I.th('atlas.about.li.rail')}</li>
   <li>${I.th('atlas.about.li.walk')}</li>
   <li>${I.th('atlas.about.li.junctions')}</li>
   <li>${I.th('atlas.about.li.reach')} ${I.th('atlas.reach.compare')}</li>
   <li>${I.th('atlas.about.li.twins')}</li>
   <li>${I.th('atlas.about.li.missing')}</li>
  </ul>
  ${hook('about').join('')}
  <p class="small mute">${I.th('atlas.about.foot',{link:'github.com/Torehan06/neighborhood-atlas'}).replace('github.com/Torehan06/neighborhood-atlas','<a href="https://github.com/Torehan06/neighborhood-atlas">github.com/Torehan06/neighborhood-atlas</a>')}</p>
  ${foot}`;
  window.AtlasUI?.mountUiSwitch($('#about [data-ui-switch]'));
}

function overlays(HOVER){
  const tg=[];
  if(D.districts){distGeo=L.geoJSON(D.districts,{style:{fill:false,color:T().ink,weight:1.5,opacity:.7},interactive:false});distL=L.layerGroup([distGeo,
    ...D.districts.features.map(d=>L.marker([d.properties.lat,d.properties.lon],{interactive:false,icon:L.divIcon({className:'dlab',html:esc(d.properties.name),iconSize:null})}))]);
    tg.push(`<label><input type="checkbox" id="tdist"> <span class="tdist-l">${esc(groupLabel(C.group||'Districts'))}</span></label>`)}
  if(C.rail)tg.push(`<label><input type="checkbox" id="trail" checked> <span class="trail-l">${esc(I.t('atlas.overlay.rail'))}</span></label>`);
  $('#tog').innerHTML=tg.join('');
  if(distL){if(D.districts.features.length<=40){$('#tdist').checked=true;distL.addTo(map)}$('#tdist').onchange=e=>e.target.checked?distL.addTo(map):distL.remove()}
  if(C.rail)fetch('rail-q.json').then(r=>r.ok?r.json():fetch('rail.json').then(x=>x.json())).then(raw=>{
    const R=unpackRail(raw),lines=R.lines;
    casings=lines.flatMap(l=>l.geometry.map(g=>L.polyline(g,{color:T().casing,weight:l.mode==='tram'?4:5.5,opacity:.85,interactive:false})));
    railL=L.layerGroup([...casings,
      ...lines.flatMap(l=>l.geometry.map(g=>L.polyline(g,{color:l.color,weight:l.mode==='tram'?2:3,opacity:.95,interactive:false,dashArray:l.status?'6 6':null}))),
      ...lines.flatMap(l=>l.stops.map(s=>{
        const closed=s[3]==='not_yet_open', touch=!!s[3];
        const m=L.circleMarker([s[1],s[2]],{radius:closed?5:l.mode==='tram'?2:3,color:closed?'#9a3412':l.color,weight:1.5,fillColor:closed?'#fed7aa':'#fff',fillOpacity:1,interactive:HOVER||touch});
        const label=()=>esc(s[0]||I.t('atlas.prof.unnamed_stop'))+' · '+esc(l.ref&&!l.name.includes(l.ref)?l.ref+' ':'')+esc(l.name)+' ('+esc(kindOf(l.mode))+')'+(s[4]?' ↔ '+esc(s[4]):'')+(closed?' · Henüz açılmadı / Not yet open':'');
        if(touch)m.bindPopup(label);
        return HOVER?m.bindTooltip(label):m}))]);
    if($('#trail').checked)railL.addTo(map);
    $('#trail').onchange=e=>e.target.checked?railL.addTo(map):railL.remove();
  }).catch(e=>console.error(e))
}

function lineChart(series,{h=170,ymax=100,ylab=v=>I.pct(Math.round(v))},elObj=EL){
  const ds=elObj.elections.map(e=>e.date),x0=Math.floor(Math.min(...ds)),x1=Math.max(...ds)+.5;
  const W=380,L=36,R=8,T=8,B=20,x=t=>L+(t-x0)/(x1-x0)*(W-L-R),y=v=>T+(1-v/ymax)*(h-T-B);
  const step=x1-x0>10?4:x1-x0>5?2:1;let g='';
  for(const v of [0,.25,.5,.75,1].map(k=>k*ymax))g+=`<line x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${L-4}" y="${y(v)+4}" text-anchor="end">${esc(ylab(Math.round(v)))}</text>`;
  for(let t=x0;t<=x1;t+=step)g+=`<text x="${x(t+.3)}" y="${h-4}" text-anchor="middle">${esc(I.year(t))}</text>`;
  for(const s of series){const pts=s.pts.filter(p=>p[1]!=null);if(!pts.length)continue;
    g+=`<polyline fill="none" stroke="${s.c}" stroke-width="2" ${s.dash?'stroke-dasharray="4 3"':''} points="${pts.map(p=>x(p[0])+','+y(p[1])).join(' ')}"/>`+pts.map(p=>`<circle cx="${x(p[0])}" cy="${y(p[1])}" r="2.6" fill="${s.c}"><title>${esc(s.n)} · ${esc(p[2]||'')}: ${esc(ylab(Math.round(p[1]*10)/10))}</title></circle>`).join('')}
  return `<svg class="chart" viewBox="0 0 ${W} ${h}" role="img" aria-label="${esc(series.map(s=>s.n).join(', '))}">${g}</svg><div class="leg">${series.map(s=>`<span><i style="background:${s.c}"></i>${esc(s.n)}</span>`).join('')}</div>`}
let electionError=false;
function elBlock(p,elObj=EL){const ov=elObj&&hook('elections',p,elObj);if(ov?.length)return ov.join('');
  if(electionError)return `<h3>${esc(I.t('atlas.el.title'))}</h3><p class="small mute">${esc(I.t('atlas.el.err'))}</p>`;
  if(!C.elections)return `<h3>${esc(I.t('atlas.el.title'))}</h3>`+Directory.history(null,p.id);
  if(!elObj)return `<h3>${esc(I.t('atlas.el.title'))}</h3><p class="small mute">${esc(I.t('atlas.el.loading'))}</p>`;
  const m=elObj.m[p.id];if(!m)return `<h3>${esc(I.t('atlas.el.title'))}</h3><p class="small mute">${esc(I.t('atlas.el.none'))}</p>`;
  const col=k=>elObj.colors?.[k]||'#999',ids=elObj.elections.map(e=>e.id).filter(id=>m[id]),last=ids[ids.length-1],[t,,s]=m[last];
  let h=`<h3>${esc(I.t('atlas.el.title'))} <span class="est">${esc(I.t('atlas.el.partial'))}</span></h3><p class="small">${esc(ELAB[last].label)}${t!=null?' · '+esc(I.t('atlas.el.turnout',{pct:I.pct(Math.round(t))})):''}</p><div class="bars">${byV(s).slice(0,5).map(([k,v])=>`<div class="bar"><span>${esc(k)}</span><span class="t"><i style="width:${v}%;background:${col(k)}"></i></span><em>${esc(I.pct(v,1))}</em></div>`).join('')}</div>`;
  h+=Directory.history(elObj,p.id);
  const dv=(elObj.derived||[]).filter(d=>elObj.d[p.id]?.[d.id]!=null);
  if(dv.length)h+=`<div class="kpis">${dv.map(d=>{const v=elObj.d[p.id][d.id];return `<div><b>${esc(d.fmt==='pp'?I.pp(v,1):d.fmt==='pct'?I.pct(v,1):I.n(v,2))}</b><span>${esc(elDerivedLabel(d))}</span></div>`}).join('')}</div>`;
  const pt=(id,v)=>[ELAB[id].date,v,ELAB[id].label];
  if(elObj.series&&ids.length>=2)h+=`<p class="small" style="margin:14px 0 2px"><b>${esc(I.t('atlas.el.share_time'))}</b>${elObj.series_note?' · '+esc(elObj.series_note):''}</p>${lineChart(elObj.series.map(sr=>({n:sr.n,c:sr.c,dash:sr.dash,pts:sr.ids.map(id=>pt(id,m[id]?sr.parties.reduce((a,k)=>a+(m[id][2][k]||0),0):null))})),{},elObj)}`;
  if(ids.length>=3&&ids.some(id=>m[id][0]!=null))h+=`<p class="small" style="margin:14px 0 2px"><b>${esc(I.t('atlas.el.turnout_all'))}</b> · ${esc(I.t('atlas.el.turnout_sub'))}</p>${lineChart([{n:I.t('atlas.el.turnout_all'),c:'var(--ink)',pts:ids.map(id=>pt(id,m[id][0]))}],{h:120},elObj)}`;
  const vmax=Math.max(...ids.map(id=>m[id][1]||0));
  if(ids.length>=3&&vmax>0)h+=`<p class="small" style="margin:14px 0 2px"><b>${esc(I.t('atlas.el.voters'))}</b></p>${lineChart([{n:I.t('atlas.el.voters'),c:'var(--acc)',pts:ids.map(id=>pt(id,m[id][1]))}],{h:120,ymax:4*([100,250,500,750,1000,1250,2500,3750,5000,7500,10000,12500,25000,50000,100000].find(st=>4*st>=vmax)||250000),ylab:v=>I.compact(v,1)},elObj)}`;
  h+=`<details class="el"><summary>${esc(I.t('atlas.el.all_votes',{n:ids.length}))}</summary><table class="el">${ids.slice().reverse().map(id=>{const [t,,s]=m[id],e=byV(s);return `<tr><td>${esc(ELAB[id].label)}</td><td><span class="dot" style="background:${col(e[0][0])}"></span>${esc(e[0][0])} ${esc(I.pct(e[0][1],1))}</td><td>${e[1]?esc(e[1][0])+' '+esc(I.pct(e[1][1],1)):''}</td><td>${t==null?'–':esc(I.pct(Math.round(t)))}</td></tr>`}).join('')}</table></details>
   <details class="el"><summary>${esc(I.t('atlas.el.sources'))}</summary><p class="small mute">${esc(elObj.source)}</p></details>`;
  return h}

function fillLayers(){
  const cid=cur?.id;
  const list=catGrp?LAYERS.filter(l=>l.grp===catGrp):LAYERS;
  $('#layer').innerHTML=[...new Set(list.map(l=>l.grp))].map(g=>`<optgroup label="${esc(grpL(g))}">${list.filter(l=>l.grp===g).map(l=>`<option value="${l.id}">${esc(l.label)}</option>`).join('')}</optgroup>`).join('');
  if(cid&&list.some(l=>l.id===cid))$('#layer').value=cid;
}
function headerText(){
  const cn=cityName(C.slug),cc=CC[C.country]?I.region(CC[C.country]):C.country;
  const tp=F.reduce((a,f)=>a+(f.p.pop||0),0);
  document.title=I.t('atlas.title',{city:cn});
  $('#title').textContent=I.t('atlas.header.title',{city:cn});
  $('#sub').textContent=I.t('atlas.header.sub',{n:F.length,pop:I.compact(tp,1),country:cc});
}
let XT=[];
function mountTabs(){
  XT=hook('tabs');const bar=document.querySelector('.tabs');bar.classList.toggle('many',XT.length>0);
  for(const t of XT){const b=document.createElement('button');b.type='button';b.dataset.tab=t.id;b.textContent=t.label();const ref=bar.querySelector(`[data-tab="${t.before}"]`);bar.insertBefore(b,ref||null);
    const pane=document.createElement('div');pane.className='pane';pane.id=t.id;pane.hidden=true;$('aside').appendChild(pane)}
}
function tab(t){document.querySelectorAll('.tabs button').forEach(b=>b.classList.toggle('on',b.dataset.tab===t));document.querySelectorAll('aside .pane').forEach(x=>x.hidden=x.id!==t);if(t==='explore')explore();if(t==='compare')compare();XT.find(x=>x.id===t)?.build(CTX)}
document.querySelector('.tabs').onclick=e=>{const b=e.target.closest('button');if(b)tab(b.dataset.tab)};

loadModules().then(()=>Promise.all([fetch('map.json',{cache:'no-cache'}).then(r=>r.json()),fetch('../cities.json',{cache:'no-cache'}).then(r=>r.json()).catch(()=>({cities:[],names:{}})),...(window.AtlasCore.pending||[])])).then(([raw,cl])=>{
  const units={type:'FeatureCollection',features:raw.u.id.map((id,i)=>({
    type:'Feature',
    geometry:unpackGeom(raw.geom,i),
    properties:{id,name:raw.u.name[i],en:raw.u.en?raw.u.en[i]:null,group:raw.groups[raw.u.g[i]],pop:raw.u.pop[i],res:!!raw.u.res[i],density:raw.u.density[i],area_km2:raw.u.area_km2[i],centre_km:raw.u.centre_km[i]}
  }))};
  const districts=raw.districts?{type:'FeatureCollection',features:raw.districts.meta.map((props,i)=>({type:'Feature',properties:props,geometry:unpackGeom(raw.districts.pack,i)}))}:null;
  D={city:raw.city,districts,units,raw};C=D.city;window.AtlasBoot?.analytics?.trackCity?.(C.slug,C.name);window.AtlasMetrics?.setCity(C);NAMES=cl.names||{};CITIES=cl.cities||[];LAYERS=layers();cur=LAYERS[0];$('#load').remove();
  map=L.map('map',{zoomControl:false,zoomSnap:.25,preferCanvas:true}).setView([C.centre[1],C.centre[0]],11);
  L.control.zoom({position:'topright'}).addTo(map);
  map.attributionControl.setPrefix('').addAttribution(`© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> (ODbL) · Overture Maps · Copernicus DEM · Landsat (USGS) · ${esc(C.source)}`);
  const HOVER=matchMedia('(hover: hover)').matches;
  lay=L.geoJSON(D.units,{style,onEachFeature:(ft,l)=>{const p=ft.properties;F.push({p,layer:l});byId[p.id]={p,layer:l};
    if(HOVER)l.bindTooltip(()=>{const v=cur.v(p);return `<b>${esc(p.en||p.name)}</b> · ${esc(p.group)}<br>${v==null?'–':esc(cur.fmt(v))}`},{sticky:true});
    l.on('click',e=>{if(window.AtlasCore.pick?.(e.latlng))return;select(p.id,false)})}}).addTo(map);
  map.on('click',e=>window.AtlasCore.pick?.(e.latlng));
  map.fitBounds(lay.getBounds(),{padding:[10,10]});
  overlays(HOVER);
  chipApi=A.mountCategoryChips({
    host:$('#cats'),
    getGroups:()=>[...new Set(LAYERS.map(l=>l.grp))].map(g=>({id:g,label:grpL(g)})),
    getActiveGroup:()=>catGrp,
    onPick:g=>{catGrp=g;fillLayers();const list=g?LAYERS.filter(l=>l.grp===g):LAYERS;if(list.length&&(!cur||!list.some(l=>l.id===cur.id)))setLayer(list[0].id);else chipApi.render()}
  });
  mountTabs();fillLayers();
  $('#layer').onchange=e=>setLayer(e.target.value);
  $('#sublayer').onchange=e=>setLayer(cur.id,e.target.value);
  $('#names').innerHTML=F.map(f=>`<option value="${esc(nameOf(f.p))} · ${esc(f.p.group)}">`).join('');
  $('#q').onchange=e=>{const v=I.fold(e.target.value);const f=F.find(f=>I.fold(nameOf(f.p)+' · '+f.p.group)===v)||F.find(f=>I.fold(nameOf(f.p)).includes(v.split(' · ')[0]));if(f)select(f.p.id,true)};
  headerText();about();dispatchEvent(new Event('atlas-city'));   // the page strip reads the city's capabilities (is it in Transit Reach?)
  const u0=A.readUrl();
  applyLayer('density',null,false);
  const al=hook('aliases')[0]?.[u0.layer];if(al&&!u0.sub)Object.assign(u0,typeof al==='string'?{layer:al}:al);
  if(u0.layer&&u0.layer!=='density')setLayer(u0.layer,u0.sub,false);
  const at=window.AtlasDeepLink?.parsePoint(new URLSearchParams(location.search).get('at'));   // from Transit Reach: the neighbourhood that contains this point
  if(!u0.id&&at)u0.id=window.AtlasDeepLink.unitAt(D.units.features,at[0],at[1])||'';
  if(u0.id&&byId[u0.id])select(u0.id,true);
  else{const ps=F.filter(f=>f.p.res).map(f=>f.p.pop).sort((a,b)=>a-b),mid=Math.min(5000,ps[ps.length>>1]||0);const top=F.filter(f=>f.p.res&&f.p.pop>=mid).sort((a,b)=>a.p.centre_km-b.p.centre_km)[0];if(top)select(top.p.id,false)}
  addEventListener('hashchange',()=>{const id=decodeURIComponent(location.hash.slice(1));if(byId[id]&&id!==sel)select(id,true)});
  hook('start');

  window.AtlasDiscover?.mount({
    slug:C.slug,
    cityName:()=>cityName(C.slug),
    centreName:()=>C.centre_name,
    cityMeta:{...C,dests:D.raw.dests,archetypes:CTX.archs?.()},
    hasTwins:()=>feats().twins?.available!==false,
    getUnits:()=>F.map(f=>f.p),
    getSelected:()=>sel?byId[sel]?.p||null:null,
    hasUnit:id=>Boolean(byId[id]),
    getUnit:id=>byId[id]?.p||null,
    getLayerId:()=>cur?.id||'density',
    getLayerInfo:()=>({
      id:cur?.id||'density',
      colors:R(cur?.div?cur.pal:SEQ),
      values:cur?F.map(f=>cur.v(f.p)).filter(v=>v!=null&&isFinite(v)):[],
      valueOf:p=>cur?.v(p)??null,
      fmt:v=>cur?.fmt?cur.fmt(v):I.n(v,1),
    }),
    selectUnit:(id,zoom)=>select(id,zoom),
    setLayer:(id,sub)=>setLayer(id,sub),
    isMetricsLoaded:()=>metricsLoaded,
    loadMetrics,
    getCompare:()=>cmp,
    setCompare:(a,b)=>{cmp[0]=a||null;cmp[1]=b||null},
    isCompareActive:()=>!$('#compare').hidden,
    formatDesc:p=>A.description(p,{fields:C.fields,localLabel,fmtVal,kindOf}),
    localLabel,
    fmtVal,
    kindOf,
    mountDirectory:(el,p)=>Directory.mount(el,C.slug,p),
    mountElections:(el,p)=>{
      if(!C.elections){el.innerHTML=Directory.history(null,p.id);return}
      el.innerHTML=`<p class="small mute">${esc(I.t('atlas.el.loading'))}</p>`;
      loadUnitElections(p.id).then(obj=>{if(sel===p.id)el.innerHTML=elBlock(p,obj)}).catch(()=>{el.innerHTML=`<p class="small mute">${esc(I.t('atlas.el.err'))}</p>`});
    },
    mountTwins:(el,p)=>{
      loadUnitTwins(p.id).then(TW=>{const t=TW.twins[p.id];if(sel!==p.id)return;
        el.innerHTML=t?Object.entries(t).sort((a,b)=>I.collator().compare(cityName(a[0]),cityName(b[0]))).map(([c,list])=>`<div class="twin"><b>${esc(cityName(c))}</b>: ${list.map(id=>{const [n,g]=TW.names[c][id];return cityLink(c,id,n)+` <span class="mute small">${esc(g)}</span>`}).join(', ')}</div>`).join(''):`<p class="small mute">${esc(I.t('atlas.prof.twins_none'))}</p>`}).catch(()=>{el.innerHTML=`<p class="small mute">${esc(I.t('atlas.prof.twins_err'))}</p>`});
    },
    aboutHtml:()=>{const tmp=document.createElement('div');tmp.innerHTML=$('#about').innerHTML;tmp.querySelector('.about-foot')?.remove();return tmp.innerHTML},
    onEnterAdvanced:opts=>{legend();if(opts?.openCompare){tab('compare');return}if(sel&&byId[sel])profile(byId[sel].p);if(!$('#explore').hidden)explore();if(!$('#compare').hidden)compare()},
  });

  A.mountOnboarding($('#onboard'));
  A.mountCommandPalette({
    trigger:$('#cmdk-btn'),
    getGroups:()=>[
      {title:I.t('atlas.cmdk.grp.units'),defaultLimit:5,limit:10,items:F.map(f=>({type:'unit',id:f.p.id,label:f.p.en||f.p.name,meta:f.p.group+(cur.v(f.p)!=null?' · '+cur.fmt(cur.v(f.p)):''),search:(f.p.en||'')+' '+f.p.name+' '+f.p.group}))},
      {title:I.t('atlas.cmdk.grp.layers'),defaultLimit:5,limit:10,items:LAYERS.map(l=>({type:'layer',id:l.id,label:l.label,meta:grpL(l.grp),search:l.label+' '+grpL(l.grp)}))},
      {title:I.t('atlas.cmdk.grp.cities'),defaultLimit:4,limit:8,items:CITIES.map(c=>({type:'city',slug:c.slug,label:cityName(c.slug),meta:CC[c.country]?I.region(CC[c.country]):c.country,search:c.name+' '+cityName(c.slug)+' '+c.country}))}
    ],
    onSelect:it=>{if(it.type==='unit')select(it.id,true);else if(it.type==='layer')setLayer(it.id);else if(it.type==='city')location.href=`../${it.slug}/`}
  });
  A.mountShortcuts({
    btn:$('#kbd-btn'),
    rows:()=>[['/',I.t('atlas.kbd.search')],[']',I.t('atlas.kbd.next')],['[',I.t('atlas.kbd.prev')],['R',I.t('atlas.kbd.rail')],['D',I.t('atlas.kbd.dist')],[`1–${4+XT.length}`,I.t('atlas.kbd.tabs')],['?',I.t('atlas.kbd.help')]],
    onAction:k=>{
      if(k===']'||k==='['){const i=LAYERS.findIndex(l=>l.id===cur.id);const j=(i+(k===']'?1:-1)+LAYERS.length)%LAYERS.length;setLayer(LAYERS[j].id);return true}
      if((k==='r'||k==='R')&&$('#trail')){$('#trail').click();return true}
      if((k==='d'||k==='D')&&$('#tdist')){$('#tdist').click();return true}
      const tabs=[...document.querySelectorAll('.tabs button')].map(b=>b.dataset.tab);if(k>='1'&&+k<=tabs.length){tab(tabs[+k-1]);return true}
      return false;
    }
  });
  addEventListener('atlas-lang',()=>{
    const cid=cur?.id,csub=cur?.s;
    LAYERS=layers();MET=null;fillLayers();chipApi.render();headerText();about();
    const td=$('.tdist-l'),tr=$('.trail-l');if(td)td.textContent=groupLabel(C.group||'Districts');if(tr)tr.textContent=I.t('atlas.overlay.rail');
    if(cid)setLayer(cid,csub,false);
    if(sel&&byId[sel])profile(byId[sel].p);
    if(!$('#explore').hidden)explore();
    if(!$('#compare').hidden)compare();
    I.apply();
  });
  I.apply();
}).catch(err=>{console.error(err);const l=$('#load');if(l)l.textContent=I.t('atlas.error',{message:err.message})});
})();
