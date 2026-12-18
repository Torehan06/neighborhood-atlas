/* Capability module: Change view (manifest features change_flipped, change_grew, change_densified).
   A year slider over the years that really exist (never interpolated), data in <slug>/change.json built by pipeline/world/change.py:
   - flipped: the winner of an election changed against the previous election of the same kind
   - grew: built-up surface added (GHS-BUILT-S epochs, hectares), or Ankara's registered-voter growth
   - densified: change of the built-up share of the neighbourhood (percentage points), where at least 10% was built at the start
   Each mode is its own map layer (chg_flip, chg_grew, chg_dens); the Change tab holds the slider. URL: ?chg=flip|grew|dens&cy=<year>&cs=<series or source>. */
(()=>{
const I=window.I18n,esc=I.esc,M=AtlasCore.ctx,$=s=>document.querySelector(s),F=()=>AtlasCore.features;
const has=k=>F()[k]?.available&&CH;
let CH=null;
const anyChange=()=>['change_flipped','change_grew','change_densified'].some(k=>F()[k]?.available);
(AtlasCore.pending=AtlasCore.pending||[]).push(anyChange()?fetch('change.json',{cache:'no-cache'}).then(r=>r.json()).then(d=>{CH=d}).catch(()=>{}):Promise.resolve());
const PAL=['#e4002b','#3b78d8','#02a95b','#faa61a','#70147a','#12b6cf','#c9302c','#6b4226','#008080','#9bc53d'];
const st={mode:null,series:0,pi:null,bi:null,vi:null,since:false,src:'built'};
const ser=()=>CH.vote.series[st.series];
const modes=()=>[has('change_flipped')&&CH.vote?['flip','chg_flip']:null,has('change_grew')?['grew','chg_grew']:null,has('change_densified')&&CH.built?['dens','chg_dens']:null].filter(Boolean);
const srcs=()=>[CH.built?'built':null,CH.voters?'voters':null].filter(Boolean);
const clipI=(i,n)=>Math.max(0,Math.min(n-1,i));
/* ---- values */
const pairOf=()=>{const s=ser();return s.pairs[clipI(st.pi??s.pairs.length-1,s.pairs.length)]};
function flipVal(p){const s=ser(),[a,b]=pairOf(),w=s.w[p.id];if(!w||w[a]==null||w[b]==null)return null;return w[a]===w[b]?'same':'to:'+s.parties[w[b]]}
const bEnd=()=>clipI(st.bi??CH.built.epochs.length-1,CH.built.epochs.length),bStart=()=>st.since?0:Math.max(0,bEnd()-1);
function builtDelta(p){const u=CH.built.u[p.id];if(!u)return null;const e=bEnd(),s=bStart();return e===s?null:{a:u[0],b0:u[1+s],b1:u[1+e]}}
function votersGrow(p){const u=CH.voters.u[p.id];if(!u)return null;const e=clipI(st.vi??CH.voters.years.length-1,CH.voters.years.length),s=st.since?0:Math.max(0,e-1),v0=u[s],v1=u[e];return v0>=200&&v1!=null?100*(v1/v0-1):null}
function growVal(p,sub){
  const k=sub||st.src;
  if(k==='voters')return votersGrow(p);
  const d=builtDelta(p);return d?(d.b1-d.b0)/1e4:null}
function densVal(p){const d=builtDelta(p);return d&&d.a>0&&d.b0/d.a>=.1?100*(d.b1-d.b0)/d.a:null}
const color=(s,k)=>s.colors?.[k]||PAL[s.parties.indexOf(k)%PAL.length];
/* ---- text for the legend */
const yrs=()=>st.mode==='flip'?null:st.mode==='grew'&&st.src==='voters'?[CH.voters.years[st.since?0:Math.max(0,clipI(st.vi??99,CH.voters.years.length)-1)],CH.voters.years[clipI(st.vi??99,CH.voters.years.length)]]:[CH.built.epochs[bStart()],CH.built.epochs[bEnd()]];
function refreshLayer(id){const L=(M.layers||[]).find(l=>l.id===id);
  if(L){const y=yrs();
    if(id==='chg_flip'){const s=ser(),[a,b]=pairOf();L.def=I.t('change.flip_def',{a:s.labels[a],b:s.labels[b]})+(s.coarse[a]||s.coarse[b]?' '+I.t('change.coarse'):'')}
    else if(id==='chg_grew')L.def=st.src==='voters'?I.t('change.voters_def',{a:String(y[0]),b:String(y[1])}):I.t('change.grew_def',{a:String(y[0]),b:String(y[1])});
    else L.def=I.t('change.dens_def',{a:String(y[0]),b:String(y[1])})}
  if(M.cur?.id===id)M.setLayer(id,id==='chg_grew'?st.src:undefined,false)}
function setUrl(){const u=new URL(location.href);for(const k of ['chg','cy','cs'])u.searchParams.delete(k);
  if(st.mode){u.searchParams.set('chg',st.mode);const y=curYear();if(y!=null)u.searchParams.set('cy',y);
    if(st.mode==='flip'&&CH.vote.series.length>1)u.searchParams.set('cs',ser().kind);if(st.mode==='grew'&&srcs().length>1)u.searchParams.set('cs',st.src)}
  history.replaceState(history.state,'',u)}
/* ---- the years of the current mode */
function years(){
  if(st.mode==='flip'){const s=ser();return s.pairs.map(([,b])=>({y:s.dates[b]!=null?Math.floor(s.dates[b]):s.labels[b],t:s.labels[b]}))}
  if(st.mode==='grew'&&st.src==='voters')return CH.voters.years.slice(1).map(y=>({y,t:String(y)}));
  return CH.built.epochs.slice(1).map(y=>({y,t:String(y)}))}
const idx=()=>st.mode==='flip'?clipI(st.pi??99,ser().pairs.length):st.mode==='grew'&&st.src==='voters'?clipI(st.vi??99,CH.voters.years.length)-1:bEnd()-1;
function curYear(){const y=years()[idx()];return y?y.y:null}
function setIdx(i){i=clipI(i,years().length);if(st.mode==='flip')st.pi=i;else if(st.mode==='grew'&&st.src==='voters')st.vi=i+1;else st.bi=i+1}
/* ---- panel */
const MT=()=>({flip:I.t('change.mode_flip'),grew:I.t('change.mode_grew'),dens:I.t('change.mode_dens')}),ST=()=>({built:I.t('change.src_built'),voters:I.t('change.src_voters')});
const nf=v=>I.n(Math.round(v)),LAYER={flip:'chg_flip',grew:'chg_grew',dens:'chg_dens'};
function summary(){
  const units=M.F.map(f=>f.p);let h='',rows=[];
  if(st.mode==='flip'){
    const s=ser(),[a,b]=pairOf();let n=0,fl=0;for(const p of units){const v=flipVal(p);if(v==null)continue;n++;if(v!=='same')fl++}
    h=`<p><b>${I.n(fl)}</b> / ${I.n(n)} ${esc(I.t('change.flip_sum',{a:s.labels[a],b:s.labels[b]}))}</p>`;
    s.pairs.forEach(([x,y],k)=>{let nn=0,ff=0;for(const w of Object.values(s.w)){if(w[x]==null||w[y]==null)continue;nn++;if(w[x]!==w[y])ff++}rows.push([String(s.dates[y]!=null?Math.floor(s.dates[y]):s.labels[y]),nn?100*ff/nn:0,nn?Math.round(100*ff/nn)+'%':'–',k===idx()])});
    if(s.coarse[a]||s.coarse[b])h+=`<p class="small mute">${esc(I.t('change.coarse'))}</p>`;
  }else if(st.mode==='grew'&&st.src==='voters'){
    const e=clipI(st.vi??99,CH.voters.years.length),s0=st.since?0:Math.max(0,e-1);let t0=0,t1=0;
    for(const u of Object.values(CH.voters.u))if(u[s0]!=null&&u[e]!=null){t0+=u[s0];t1+=u[e]}
    h=`<p>${esc(I.t('change.voters_sum',{a:String(CH.voters.years[s0]),b:String(CH.voters.years[e]),n:I.n(t1-t0),pct:(100*(t1/t0-1)).toFixed(1)}))}</p>`;
    CH.voters.years.forEach((y,k)=>{let t=0;for(const u of Object.values(CH.voters.u))if(u[k]!=null)t+=u[k];rows.push([String(y),t,I.compact?I.compact(t,1):nf(t),k===e])});
  }else{
    const E=CH.built.epochs,e=bEnd(),s0=bStart();let t=E.map(()=>0);
    for(const u of Object.values(CH.built.u))E.forEach((_,k)=>{t[k]+=u[1+k]});
    h=`<p>${esc(I.t('change.built_sum',{a:String(E[s0]),b:String(E[e]),km:I.n((t[e]-t[s0])/1e6,1),pct:t[s0]?(100*(t[e]/t[s0]-1)).toFixed(0):'–'}))}</p>`;
    E.forEach((y,k)=>rows.push([String(y),t[k],I.n(t[k]/1e6,0)+' km²',k===e||k===s0]));
  }
  const mx=Math.max(...rows.map(r=>r[1]),1e-9);
  return h+`<div class="bars">`+rows.map(([l,v,txt,hi])=>`<div class="bar${hi?' hi':''}"><span>${esc(l)}</span><span class="t"><i style="width:${Math.max(0,v/mx*100)}%"></i></span><em>${esc(txt)}</em></div>`).join('')+'</div>'}
const srcLine=()=>st.mode==='flip'?I.t('change.src_flip',{source:CH.vote.source}):st.mode==='grew'&&st.src==='voters'?I.t('change.src_voters_s',{source:CH.voters.source}):I.t('change.src_built_s',{source:CH.built.source});
function render(){
  const pane=$('#change');if(!pane||!CH)return;
  const ms=modes();if(!st.mode)st.mode=ms[0][0];
  const ys=years(),i=idx(),sr=st.mode==='flip'&&CH.vote.series.length>1,so=st.mode==='grew'&&srcs().length>1;
  const cum=st.mode!=='flip'&&!(st.mode==='grew'&&st.src==='voters'&&false);
  pane.innerHTML=`<h2>${esc(I.t('change.title'))}</h2><p class="mute small">${esc(I.t('change.intro'))}</p>
  <div class="row sub" id="chg-modes">${ms.map(([m])=>`<button type="button" data-m="${m}"${m===st.mode?' aria-pressed="true" class="on"':''}>${esc(MT()[m])}</button>`).join('')}</div>
  ${sr?`<label class="small">${esc(I.t('change.series'))} <select id="chg-ser" style="max-width:100%">${CH.vote.series.map((s,k)=>`<option value="${k}"${k===st.series?' selected':''}>${esc(s.kind)}: ${esc(s.labels[0])} … ${esc(s.labels[s.labels.length-1])}</option>`).join('')}</select></label>`:''}
  ${so?`<label class="small">${esc(I.t('change.source'))} <select id="chg-src" style="max-width:100%">${srcs().map(k=>`<option value="${k}"${k===st.src?' selected':''}>${esc(ST()[k])}</option>`).join('')}</select></label>`:''}
  <div style="margin:12px 0 2px"><label for="chg-sl" class="small"><b id="chg-yr">${esc(ys[i]?.t||'')}</b></label>
  <input type="range" id="chg-sl" min="0" max="${ys.length-1}" step="1" value="${i}" style="width:100%" aria-label="${esc(I.t('change.slider'))}">
  <div class="small mute" style="display:flex;justify-content:space-between">${ys.length<=11?ys.map(y=>`<span>${esc(String(y.y))}</span>`).join(''):`<span>${esc(String(ys[0].y))}</span><span>${esc(String(ys[ys.length-1].y))}</span>`}</div></div>
  ${cum?`<label class="small"><input type="checkbox" id="chg-since"${st.since?' checked':''}> ${esc(I.t('change.since_first'))}</label>`:''}
  <div id="chg-sum" style="margin-top:10px">${summary()}</div>
  <p class="small mute">${esc(I.t('change.src_note'))}</p><p class="small mute">${esc(srcLine())}</p>`;
  $('#chg-modes').onclick=e=>{const b=e.target.closest('button[data-m]');if(b)setMode(b.dataset.m)};
  $('#chg-sl').oninput=e=>{setIdx(+e.target.value);apply(false)};
  $('#chg-ser')&&($('#chg-ser').onchange=e=>{st.series=+e.target.value;st.pi=null;apply(true)});
  $('#chg-src')&&($('#chg-src').onchange=e=>{st.src=e.target.value;st.since=false;apply(true,true)});
  $('#chg-since')&&($('#chg-since').onchange=e=>{st.since=e.target.checked;apply(false)});
}
function apply(rerender,layerSwitch){
  const id=LAYER[st.mode];refreshLayer(id);if(layerSwitch||M.cur?.id!==id)M.setLayer(id,id==='chg_grew'?st.src:undefined);
  setUrl();
  if(rerender)render();else{$('#chg-yr').textContent=years()[idx()]?.t||'';$('#chg-sum').innerHTML=summary()}
}
function setMode(m){st.mode=m;st.since=false;if(m==='grew'&&!srcs().includes(st.src))st.src=srcs()[0];render();apply(false,true)}
AtlasCore.register({
  layers(ctx){
    if(!CH)return [];const out=[],g='change.grp';
    if(has('change_flipped')&&CH.vote)out.push({grp:g,id:'chg_flip',tag:'measured',label:I.t('change.layer_flip'),def:I.t('change.flip_def0'),cat:p=>flipVal(p),
      cats:()=>{const s=ser();return [['same',I.t('change.same'),'#8a94a3'],...s.parties.map(k=>['to:'+k,I.t('change.flip_to',{party:k}),color(s,k)])]}});
    if(has('change_grew'))out.push({grp:g,id:'chg_grew',tag:'derived',label:I.t('change.layer_grew'),def:I.t('change.grew_def0'),
      sub:()=>srcs().map(k=>[k,ST()[k]]),v:(p,s)=>growVal(p,s),fmt:v=>st.src==='voters'?(v>0?'+':'')+I.n(v,1)+'%':(v>0?'+':'')+nf(v)+' ha'});
    if(has('change_densified')&&CH.built)out.push({grp:g,id:'chg_dens',tag:'derived',label:I.t('change.layer_dens'),def:I.t('change.dens_def0'),v:densVal,fmt:v=>(v>0?'+':'')+I.n(v,1)+' pp'});
    return out.map(ctx.L);
  },
  tabs(){return CH&&anyChange()&&modes().length?[{id:'change',before:'about',label:()=>I.t('change.tab'),build(){render();apply(false,true)}}]:[]},
  start(){
    if(!CH||!modes().length)return;const q=new URLSearchParams(location.search),m=q.get('chg');if(!m||!modes().some(x=>x[0]===m))return;
    st.mode=m;const cs=q.get('cs'),cy=+q.get('cy');
    if(m==='flip'&&cs){const k=CH.vote.series.findIndex(s=>s.kind===cs);if(k>=0)st.series=k}
    if(m==='grew'&&cs&&srcs().includes(cs))st.src=cs;
    const k=years().findIndex(y=>y.y===cy);if(k>=0)setIdx(k);
    M.tab('change');
  }
});
})();
