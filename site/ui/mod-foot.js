/* Errands and discovery scores and the type they give (pipeline/walk_scores.py, docs/walking.md).
   City page: capability module for manifest feature "walk_scores" (layers, profile block, Explore view with the type filter and sortable list).
   Home page: the city ranking in #foot, from foot.json. Both say how much is nearby, never how good a place is. */
(()=>{
const I=window.I18n,esc=I.esc,$=s=>document.querySelector(s);
const TYPES=['both','errands','discovery','neither'],COL={both:'#1baa7a',errands:'#2a78d6',discovery:'#eb6834',neither:'#9aa0a6'};
const LOW=.9;   // below this share of classified residents a city's figures carry a warning
const tn=k=>I.t('foot.t.'+k),s1=v=>I.pct(v,1);
const dot=k=>`<i class="foot-dot" style="background:${COL[k]||'transparent'}"></i>`;
const strip=sh=>`<span class="foot-strip" role="img" aria-label="${esc(TYPES.map(k=>tn(k)+' '+s1(sh[k])).join(', '))}">${TYPES.filter(k=>sh[k]>0).map(k=>`<i style="flex:${sh[k]} 0 0;background:${COL[k]}" title="${esc(tn(k)+' '+s1(sh[k]))}"></i>`).join('')}</span>`;
const key=()=>`<p class="foot-key small">${TYPES.map(k=>`<span>${dot(k)}${esc(tn(k))}</span>`).join('')}</p>`;
const low=r=>r.classified<LOW*r.residents;
const lowNote=r=>I.t('foot.low',{pct:I.pct(Math.floor(100*r.classified/r.residents))});
const head=(cols,st)=>`<thead><tr>${cols.map(([k,l,n])=>`<th${n?' class="n"':''}${st.k===k?` aria-sort="${st.desc?'descending':'ascending'}"`:''}><button type="button" data-fk="${k}">${esc(l)}</button></th>`).join('')}</tr></thead>`;
const resort=(st,k)=>{st.desc=st.k===k?!st.desc:k!=='name';st.k=k};
const by=(st,get)=>(a,b)=>{const x=get(a,st.k),y=get(b,st.k),d=typeof x==='string'?I.collator().compare(x,y):x-y;return st.desc?-d:d};

/* ---------------- home page: cities ranked by the share of residents in each type ---------------- */
const home=$('#foot-rank');
if(home){(async()=>{
  const st={k:'both',desc:true},name=r=>I.has('city.'+r.slug)?I.t('city.'+r.slug):r.slug;
  const get=(r,k)=>k==='name'?name(r):k==='covered'?r.classified/r.residents:k==='e'?r.errands:k==='d'?r.discovery:r.pop[k]/r.classified;
  let R;
  try{[R]=await Promise.all([fetch('foot.json').then(r=>r.json()),I.load(['foot','atlas','cities'])])}catch(e){console.error(e);home.closest('section').hidden=true;return}
  const draw=()=>{
    const cols=[['name',I.t('home.col.city')],...TYPES.map(k=>[k,tn(k),1]),['e',I.t('foot.errands'),1],['d',I.t('foot.discovery'),1],['covered',I.t('foot.covered'),1]];
    home.innerHTML=`<p>${esc(I.t('foot.rank.intro'))} ${esc(I.t('foot.note'))}</p><p class="foot-warn small">${esc(I.t('atlas.reach.compare'))}</p>${key()}
    <div class="foot-scroll"><table>${head(cols,st)}<tbody>${R.cities.slice().sort(by(st,get)).map((r,i)=>`<tr><td><span class="mute small">${I.n(i+1)}</span> <a href="${r.slug}/?mode=advanced&layer=foot_type">${esc(name(r))}</a>${strip(r.share)}</td>${TYPES.map(k=>`<td class="n">${esc(s1(r.share[k]))}</td>`).join('')}<td class="n">${I.n(r.errands,1)}</td><td class="n">${I.n(r.discovery,1)}</td><td class="n${low(r)?' foot-low':''}"${low(r)?` title="${esc(lowNote(r))}"`:''}>${low(r)?'⚠ ':''}${esc(I.pct(Math.floor(100*r.classified/r.residents)))}</td></tr>`).join('')}</tbody></table></div>
    ${R.cities.filter(low).map(r=>`<p class="small mute">⚠ ${esc(name(r))}: ${esc(lowNote(r))}</p>`).join('')}`;
  };
  home.onclick=e=>{const b=e.target.closest('button[data-fk]');if(b){resort(st,b.dataset.fk);draw();home.querySelector(`[data-fk="${b.dataset.fk}"]`).focus()}};
  draw();addEventListener('atlas-lang',draw);
  if(location.hash==='#foot')home.closest('section').scrollIntoView();
})()}
if(!window.AtlasCore)return;

/* ---------------- city page ---------------- */
const M=AtlasCore.ctx,on=()=>AtlasCore.features.walk_scores?.available;
const typeOf=p=>p.foot?.type||'none';
const st={k:'errands',desc:true,type:'',all:false};let RANK;
/* counts behind the scores; "other shops" is shops without the groceries */
const rawRows=p=>[['atlas.amen.grocery',p.m.reach.grocery],['atlas.amen.cafe',p.m.reach.cafe],['atlas.amen.bar',p.m.reach.bar],['foot.other',p.foot.other]];
function block(p){
  const h=`<h3>${esc(I.t('foot.title'))} <span class="est">${esc(I.t('atlas.tag.derived'))}</span></h3>`;
  if(!p.foot)return h+`<p class="small">${dot()}${esc(I.t('foot.none'))}</p>`;
  return h+`<p>${dot(p.foot.type)}<b>${esc(tn(p.foot.type))}</b></p>${M.bars([['foot.errands',p.foot.errands],['foot.discovery',p.foot.discovery]].map(([k,v])=>[I.t(k),v,I.n(v)+' / '+I.n(100)]))}
  <div class="kpis k4">${rawRows(p).map(([k,v])=>`<div><b>${I.n(v)}</b><span>${esc(I.t(k))}</span></div>`).join('')}</div><p class="small mute">${esc(I.t('foot.raw'))} ${esc(I.t('foot.note'))}</p>`;
}
AtlasCore.footBlock=p=>on()&&p.m?block(p):'';
function setFilter(k){st.type=k;st.all=false;
  AtlasCore.filter=k?{test:p=>typeOf(p)===k,label:()=>tn(k),clear(){setFilter('');if($('#foot-view'))list()}}:null;M.restyle()}
function list(){
  const rows=M.F.map(f=>f.p).filter(p=>!st.type||typeOf(p)===st.type).filter(p=>p.foot||st.type==='none');
  const get=(p,k)=>k==='name'?(p.en||p.name):k==='pop'?(p.pop||0):(p.foot?.[k]??-1);
  rows.sort((a,b)=>by(st,get)(a,b)||(b.pop||0)-(a.pop||0));
  const show=st.all?rows:rows.slice(0,100);
  $('#foot-view').innerHTML=`<p class="small mute">${esc(I.t('atlas.explore.rank_count',{n:rows.length}))}</p><table class="foot-list">${head([['name',I.t('foot.area')],['errands',I.t('foot.errands'),1],['discovery',I.t('foot.discovery'),1],['pop',I.t('atlas.explore.col_people'),1]],st)}
  <tbody>${show.map(p=>`<tr><td><button type="button" data-id="${esc(p.id)}">${dot(typeOf(p))}${esc(p.en||p.name)}</button> <span class="mute small">${esc(p.group)}</span></td><td class="n">${p.foot?I.n(p.foot.errands):'–'}</td><td class="n">${p.foot?I.n(p.foot.discovery):'–'}</td><td class="n">${I.n(p.pop)}</td></tr>`).join('')}</tbody></table>
  ${show.length<rows.length?`<button type="button" id="foot-all">${esc(I.t('foot.show_all',{n:I.n(rows.length)}))}</button>`:''}`;
  $('#foot-type').value=st.type;
}
const LAYERS=['errands','discovery','foot_type'],ln=id=>I.t('foot.'+(id==='foot_type'?'type':id));
AtlasCore.register({
  layers(ctx){
    if(!on())return [];
    /* one scale for every city; 50, the cutoff of the types, is a step */
    const score=k=>({grp:'walking',id:k,tag:'derived',label:I.t('foot.'+k),def:I.t('foot.def.'+k)+' '+I.t('foot.note'),v:p=>p.foot?.[k]??null,fmt:v=>I.n(Math.round(v)),steps:[12,24,36,49,65,82,100]});
    return [score('errands'),score('discovery'),{grp:'walking',id:'foot_type',tag:'derived',label:I.t('foot.type'),def:I.t('foot.def.type')+' '+I.t('foot.note'),cat:typeOf,cats:()=>[...TYPES.map(k=>[k,tn(k),COL[k]]),['none',tn('none'),'']]}].map(ctx.L);
  },
  compareRows(){return on()?[...['errands','discovery'].map(k=>[I.t('foot.'+k),p=>p.foot?.[k]??null,v=>v==null?'–':I.n(v),0]),[I.t('foot.type'),p=>typeOf(p),tn,0]]:[]},
  about(){return on()?[`<h3>${esc(I.t('foot.title'))}</h3><p>${esc(['foot.def.errands','foot.def.discovery','foot.def.type','foot.note','foot.none'].map(k=>I.t(k)).join(' '))}</p>`]:[]},
  exploreViews(){return on()?[{id:'foot',label:()=>I.t('foot.title'),
    html:()=>`<div id="foot-city"></div><p class="small mute">${esc(I.t('foot.note'))}</p>
      <div class="ctl2"><span>${esc(I.t('foot.paint'))}</span><div class="sub" id="foot-paint" style="margin:0">${LAYERS.map(k=>`<button type="button" data-l="${k}"${M.cur?.id===k?' class="on" aria-pressed="true"':''}>${esc(ln(k))}</button>`).join('')}</div>
      <label for="foot-type">${esc(I.t('foot.filter'))}</label><select id="foot-type"><option value="">${esc(I.t('foot.all'))}</option>${[...TYPES,'none'].map(k=>`<option value="${k}">${esc(tn(k))}</option>`).join('')}</select></div><div id="foot-view"></div>`,
    bind(){
      $('#foot-paint').onclick=e=>{const b=e.target.closest('button');if(b)M.setLayer(b.dataset.l)};
      $('#foot-type').onchange=e=>{setFilter(e.target.value);list()};
      $('#foot-view').onclick=e=>{const s=e.target.closest('[data-fk]'),u=e.target.closest('[data-id]');
        if(s){resort(st,s.dataset.fk);list()}else if(u)M.select(u.dataset.id,true,true);else if(e.target.id==='foot-all'){st.all=true;list()}};
      list();
      (RANK=RANK||fetch('../foot.json').then(r=>r.json())).then(R=>{const r=R.cities.find(x=>x.slug===M.C.slug),el=$('#foot-city');if(!r||!el)return;
        el.innerHTML=`<p class="small">${esc(I.t('foot.city',{city:M.cityName(r.slug),e:I.n(r.errands,1),d:I.n(r.discovery,1)}))}</p>${strip(r.share)}<p class="foot-key small">${TYPES.map(k=>`<span>${dot(k)}${esc(tn(k))} <b>${esc(s1(r.share[k]))}</b></span>`).join('')}</p>${low(r)?`<p class="small">⚠ ${esc(lowNote(r))}</p>`:''}<p class="small"><a href="../#foot">${esc(I.t('foot.rank.link'))}</a></p>`}).catch(e=>console.error(e));
    }}]:[]}
});
})();
