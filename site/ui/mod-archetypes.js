/* Capability module: archetypes v2 (manifest feature archetypes_v2). Scores 0-100 from measured inputs only, built by
   pipeline/world/archetypes2.py into <slug>/arch2.json for every city: core archetypes with the same formula and pooled
   percentiles in every city, and local ones only where the measured signal exists (census concepts ranked within the city,
   Ankara building age by earthquake code and voter-roll growth). Formulas: docs/archetypes-v2.md. Ankara's v1 archetypes
   (hand estimates) stay in mod-model.js, labelled as such. */
(()=>{
const I=window.I18n,esc=I.esc,M=AtlasCore.ctx,$=s=>document.querySelector(s),on=()=>AtlasCore.features.archetypes_v2?.available&&A2;
const COL=['#e4002b','#3d5a80','#6b4226','#00a6d6','#008080','#9bc53d','#e5c185','#777','#ff7b00','#8d6cab'];
let A2=null;
(AtlasCore.pending=AtlasCore.pending||[]).push(AtlasCore.features.archetypes_v2?.available?fetch('arch2.json',{cache:'no-cache'}).then(r=>r.json()).then(d=>{A2=d}).catch(()=>{}):Promise.resolve());
const nm=id=>I.t('arch2.'+id+'.name'),ds=id=>I.t('arch2.'+id+'.desc');
const row=id=>A2.u[id]||null;
const core=()=>A2.defs.map((d,i)=>[d,i]).filter(([d])=>d.scope==='core');
const scope=d=>d.scope==='core'?I.t('arch2.scope_core'):(['old_stock','new_stock','fast_growth'].includes(d.id)?I.t('arch2.scope_ankara'):I.t('arch2.scope_census'));
const top=p=>{const r=row(p.id);if(!r)return null;let b=null,bv=-1;for(const [d,i] of core())if(r[i]!=null&&r[i]>bv){bv=r[i];b=d.id}return b};
const bars=rows=>`<div class="bars">`+rows.map(([l,v],i)=>`<div class="bar${i<3?' hi':''}"><span>${esc(l)}</span><span class="t"><i style="width:${Math.max(0,Math.min(100,v||0))}%"></i></span><em>${v}</em></div>`).join('')+'</div>';
function build(){
  const tops=i=>M.F.filter(f=>f.p.res&&row(f.p.id)?.[i]!=null).sort((a,b)=>row(b.p.id)[i]-row(a.p.id)[i]).slice(0,5).map(f=>f.p.name).join(', ');
  $('#arch2').innerHTML=`<h2>${esc(I.t('arch2.title'))}</h2><p class="mute small">${esc(I.t('arch2.intro'))}</p>`+
    A2.defs.map((d,i)=>`<h3><button data-a="${esc(d.id)}"><span style="color:${d.scope==='core'?COL[i%COL.length]:'#777'}" aria-hidden="true">●</span>${esc(nm(d.id))}</button> <span class="est">${esc(scope(d))}</span></h3><p class="small" style="margin:0">${esc(ds(d.id))}</p><p class="small mute" style="margin:2px 0 0">${esc(I.t('ankara.top'))} ${esc(tops(i))}</p>`).join('')+
    `<p class="small mute" style="margin-top:12px">${esc(I.t('arch2.method'))}</p>`;
  $('#arch2').onclick=e=>{const b=e.target.closest('button[data-a]');if(b)M.setLayer('arch2',b.dataset.a)};
}
AtlasCore.register({
  layers(ctx){
    if(!on())return [];
    return [
      {grp:'who',id:'arch2',tag:'derived',label:I.t('arch2.layer'),def:I.t('arch2.layer_def'),sub:()=>A2.defs.map(d=>[d.id,nm(d.id)]),v:(p,s)=>{const r=row(p.id),i=A2.defs.findIndex(d=>d.id===s);return r&&i>=0?r[i]:null},fmt:v=>v+'/100',steps:[10,25,40,55,70,85,101]},
      {grp:'who',id:'arch2top',tag:'derived',label:I.t('arch2.top_layer'),def:I.t('arch2.top_def'),cat:p=>top(p),cats:()=>core().map(([d],i)=>[d.id,nm(d.id),COL[i%COL.length]])},
    ].map(ctx.L);
  },
  tabs(){
    return on()?[{id:'arch2',before:'about',label:()=>I.t('arch2.tab'),build}]:[];
  },
  profile(ctx,p){
    const r=on()&&p.res!==false&&row(p.id);if(!r)return '';
    const rows=A2.defs.map((d,i)=>[nm(d.id)+(d.scope==='core'?'':' ·  '+I.t('arch2.local_short')),r[i]]).filter(x=>x[1]!=null).sort((a,b)=>b[1]-a[1]);
    return rows.length?`<h3>${esc(I.t('arch2.profile_h'))} <span class="est">${esc(I.t('atlas.tag.derived'))}</span></h3>${bars(rows)}<p class="small mute" style="margin:6px 0 0">${esc(I.t('arch2.profile_note'))}</p>`:'';
  },
  compareRows(){
    if(!on())return [];
    return A2.defs.map((d,i)=>[nm(d.id),p=>row(p.id)?.[i]??null,v=>v==null?'–':I.n(v),0]);
  }
});
})();
