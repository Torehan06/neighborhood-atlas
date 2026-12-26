import {units,REACH,finite,aggregate,reference,quantile,pearson,spearman,distance,matches} from './stats.mjs';
import {plot} from './plot.mjs';
const I=window.I18n, e=I.esc, $=id=>document.getElementById(id);
const t=k=>I.t(k.includes('.')?'atlas.'+k:'lab.'+k);
const button=(action,label,value='',active=false)=>`<button data-act="${action}" value="${e(value)}"${active?' aria-pressed="true"':''}>${e(label)}</button>`;
const select=(key,options,v,label='')=>{
  const input=`<select data-key="${key}" aria-label="${e(label||key)}">${Object.entries(options).map(([id,name])=>`<option value="${e(id)}" ${id===String(v)?'selected':''}>${e(name)}</option>`).join('')}</select>`;
  return label?`<label>${e(label)}${input}</label>`:input;
};
const check=(key,v,label,on)=>`<label><input type="checkbox" data-key="${key}" value="${e(v)}" ${on?'checked':''}> ${e(label)}</label>`;
const details=(id,title,html)=>`<details id="${id}"><summary>${e(title)}</summary>${html}</details>`;
const json=async path=>{
  const res=await fetch('../'+path+'.json');
  if(!res.ok) throw Error(path);
  return res.json();
};
const defaults={city:'berlin',view:'hist',level:'unit',x:'density',y:'green',cols:['pop','density','green','rail'],
  balanced:false,rankCorr:false,mode:'mean',denom:'count',norm:'raw',palette:'sea',classes:'quantile',bins:'5',clip:false,
  q:'',groups:[],rules:[],join:'all',pins:[],only:false,sort:'density',desc:true,page:0,limit:'0',similar:false,weights:{},series:'',pinPage:0};
let s,cities,labels,rows,refs,shown,cols,peers,selected,baseline,views,format,cache=new Map(),saved=[];
const storage='atlas.analysis.1';
const id=r=>JSON.stringify([r.slug,r.level,r.id]);
const name=r=>r.name||r.id;
const title=r=>[cities[r.slug],r.level==='city'?'':name(r),r.level==='unit'?r.group:''].filter(Boolean).join(' · ');
const withCity=(r,k)=>peers.get(r.slug)[r.level].refs[k];
const normalize=(r,k)=>s.norm==='raw'?r[k]:withCity(r,k)?.[s.norm](r[k]);
const fmt=x=>finite(x)?format.format(x):'—';
const picked=r=>selected.has(id(r));
const available=c=>cache.get(c).map.city?.el_meta?.elections?.length;
const voterRolls=c=>cache.get(c)?.map.city?.vhist_ids;   // cities whose units carry registered-voter counts per election (vhist)
function fields() {
  const labels={pop:t('layer.pop'),area:t('compare.row.area'),density:t('compare.row.density')};
  for(const [k,u] of Object.entries({green:'%',greenpc:'m²',rail:'%',bus:'%',ess:'%',cover:'%',inter:'',heat:'°C',slope:'%',elev:'m'}))
    labels[k]=t('layer.'+k)+' '+u;
  for(const k of ['cafe','school','grocery','pharmacy','food','library'])
    labels[k]=t('amen.'+k)+({pop:' / 1,000 '+t('layer.pop'),area:' / km²',count:''})[s.denom];
  for(const k of ['errands','discovery']) labels[k]=I.t('foot.'+k);
  for(const k of REACH) labels['reach_'+k]=I.t('atlas.layer.reach',{kind:t('amen.'+k)});
  for(const [k,label,u] of cache.get(s.city).map.city?.fields||[]) {
    let h=2166136261;
    for(const b of new TextEncoder().encode(k+'|'+label)) h=Math.imul(h^b,16777619);
    const key='atlas.local.'+k+'.'+(h>>>0).toString(16).padStart(8,'0');
    labels[s.city+'.'+k]=(I.has(key)?I.t(key):label)+(u==='pct'?' %':'');
  }
  return labels;
}
function samples(slug) {
  const data=cache.get(slug),key=s.mode+'/'+s.denom+'/'+s.city;
  if(data.sampleKey===key) return data.samples;
  const unit=units(slug,data.map,data.metrics,s.denom);
  const groups=new Map();
  for(const r of unit) {
    r.level='unit';
    if(!groups.has(r.group)) groups.set(r.group,[]);
    groups.get(r.group).push(r);
  }
  const keys=Object.keys(labels);
  function summary(level,name,list) {
    const row={slug,id:name,name,level,group:level==='group'?name:'',n:list.length};
    for(const k of keys) row[k]=aggregate(list,k,s.mode);
    return row;
  }
  const sample=list=>({list,byId:new Map(list.map(r=>[id(r),r])),refs:Object.fromEntries(keys.map(k=>[k,reference(list.map(r=>r[k]))]))});
  data.samples={unit:sample(unit),group:sample([...groups].map(([g,list])=>summary('group',g,list))),
    city:sample([summary('city',cities[slug],unit)])};
  data.sampleKey=key;
  return data.samples;
}
function compute() {
  format=new Intl.NumberFormat(I.lang,{maximumSignificantDigits:5});
  labels=fields();
  const valid=k=>typeof k==='string'&&Object.hasOwn(labels,k);
  for(const k of ['x','y','sort']) if(!valid(s[k])&&!(k==='sort'&&s[k]==='name')) s[k]=defaults[k];
  s.cols=[...new Set(s.cols.filter(valid))];
  s.rules=s.rules.filter(r=>r&&typeof r.key==='string'&&valid(r.key));
  cols=[...new Set([s.x,...s.cols])];
  peers=new Map([...cache.keys()].map(slug=>[slug,samples(slug)]));
  const current=peers.get(s.city);
  ({list:rows,refs}=current[s.level]);
  selected=new Set(s.pins);
  const lookup=new Map();
  for(const key of selected) {
    const [slug,level]=JSON.parse(key);
    const r=peers.get(slug)?.[level]?.byId?.get(key);
    if(r) lookup.set(key,r);
  }
  s.pins=[...new Set(s.pins.filter(k=>lookup.has(k)))];
  baseline=lookup.get(s.pins[0]);
  const needle=I.fold(s.q);
  shown=rows.filter(r=>(!s.only||picked(r))&&(!s.groups.length||s.groups.includes(r.group))&&
    (!needle||I.fold([name(r),r.group,r.id].join(' ')).includes(needle))&&matches(r,s.rules,refs,s.join==='any'));
  const weights=Object.fromEntries(cols.map(k=>[k,s.weights[k]??1]));
  if(s.similar&&baseline?.slug===s.city&&baseline.level===s.level) {
    for(const r of shown) r.distance=distance(r,baseline,weights,refs);
    shown=shown.filter(r=>finite(r.distance)).sort((a,b)=>a.distance-b.distance);
  } else {
    s.similar=false;
    const collator=new Intl.Collator(I.lang,{numeric:true});
    shown.sort((a,b)=>{
      if(s.sort==='name') return collator.compare(name(a),name(b))*(s.desc?-1:1);
      const x=normalize(a,s.sort),y=normalize(b,s.sort);
      return finite(x)&&finite(y)?(x-y)*(s.desc?-1:1):Number(finite(y))-Number(finite(x));
    });
  }
  if(+s.limit) {
    if(!s.similar&&s.sort!=='name') shown=shown.filter(r=>finite(normalize(r,s.sort)));
    shown=shown.slice(0,+s.limit);
  }
  s.page=Math.min(s.page,Math.max(0,Math.ceil(shown.length/40)-1));
  return s.pins.map(k=>lookup.get(k));
}
const modes=()=>({mean:t('mean'),median:'P50',pop:t('mean')+' × '+t('layer.pop'),area:t('mean')+' × km²'});
function sidebar() {
  const data=cache.get(s.city).map;
  const list=(key,options)=>'<div class="list">'+Object.entries(options).map(([k,l])=>check(key,k,l,s[key].includes(k)||key==='cols'&&k===s.x)).join('')+'</div>';
  const rules=s.rules.map(({key,p,lo,hi,brush},i)=>`<div class="rule">
    ${brush?'∩ '+e(t('filters')):''}
    ${(lo!==''&&hi!==''&&+lo>+hi)||p&&(+lo<0||+hi>100||+lo>100||+hi<0)?'<strong>⚠ '+(p?'0 ≤ ':'')+'min ≤ max'+(p?' ≤ 100':'')+'</strong>':''}
    ${select('key-'+i,labels,key)}${select('p-'+i,{raw:t('value'),p:t('percentile')},p?'p':'raw')}
    ${[lo,hi].map((v,j)=>`<input type="number" step="any" aria-label="${j?'≤':'≥'}" placeholder="${j?'≤':'≥'}" data-key="${j?'hi':'lo'}-${i}" value="${e(v)}">`).join('')}
    ${button('remove','×',i)}</div>`).join('');
  return `<aside>
    ${select('city',cities,s.city,t('header.city_aria'))}
    ${select('level',{unit:data.city?.unit||'mahalle',...(data.groups.length>1?{group:data.city?.group||t('overlay.districts')}:{})},s.level,t('explore.groups'))}
    <input type="search" data-key="q" value="${e(s.q)}" placeholder="${e(t('search.short'))}" aria-label="${e(t('search.short'))}">
    ${data.groups.length>1?details('districts',t('overlay.districts')+' · '+s.groups.length,list('groups',Object.fromEntries(data.groups.map(g=>[g,g])))):''}
    ${details('filters',t('filters')+' · '+s.rules.length,select('join',{all:t('all'),any:t('any')},s.join)+rules+button('add','+ '+t('filters')))}
    ${details('columns',t('columns')+' · '+cols.length,list('cols',labels))}
    ${details('math',t('legend.more'),select('mode',modes(),s.mode,t('explore.groups')+' · '+t('legend.city_avg'))+
      select('norm',{raw:t('value'),percentile:t('percentile'),z:'z = (x − μ) / σ'},s.norm,t('explore.metric'))+
      select('denom',{count:'#',area:'/ km²',pop:'/ 1,000 '+t('layer.pop')},s.denom,t('amen.cafe')+' · '+t('amen.school')+' …')+
      '<p class="note">P = 100 × (n&lt; + ½ n=) / n · σ² = Σ(x − μ)² / n<br>— = '+e(t('missing'))+' · n = ∑ ✓</p>')}
    ${details('similar',t('similar'),'<p>√(Σ w Δz² / Σ w)</p>'+cols.map(k=>`<label>${e(labels[k])} · ${e(t('weight'))} <input type="number" min="0" step="any" data-key="w-${e(k)}" value="${e(s.weights[k]??1)}"></label>`).join('')+
      (baseline?.slug===s.city&&baseline.level===s.level?button('similar',t('similar')+' · '+name(baseline),'',s.similar):e(t('prof.empty'))))}
    ${button('reset','↺ '+t('reset'))}
  </aside>`;
}
function table() {
  const head=k=>button('sort',labels[k]||t('explore.groups'),k)+(s.sort===k&&!s.similar?(s.desc?' ↓':' ↑'):'');
  return `<section><div class="bar"><h2>${e(t('explore.rank'))} · ${e(s.norm==='raw'?t('value'):s.norm==='z'?'z':t('percentile'))}</h2>
    ${select('sort',{name:t('explore.groups'),...labels},s.sort,t('explore.rank_by'))}
    ${button('order',s.desc?t('explore.highest'):t('explore.lowest'))}
    ${select('limit',{0:t('all'),10:10,25:25,50:50,100:100},s.limit)}
    ${button('csv',t('explore.dl_csv'))}</div>
    <div class="scroll" id="results"><table><thead><tr><th>${head('name')}</th>${s.similar?'<th>Δz</th>':''}${cols.map(k=>'<th>'+head(k)+'</th>').join('')}</tr></thead>
    <tbody>${shown.slice(40*s.page,40*s.page+40).map((r,i)=>`<tr class="${picked(r)?'picked':''}"><td>
    ${button('pin',(i+1+s.page*40)+' · '+name(r),id(r),picked(r))}<br><small>${e(r.group)} · ${e(r.id)}</small></td>
    ${s.similar?'<td>'+fmt(r.distance)+'</td>':''}${cols.map(k=>'<td>'+fmt(normalize(r,k))+'</td>').join('')}</tr>`).join('')}</tbody></table></div>
    <div class="bar">${s.page?button('prev','‹'):''}${fmt(s.page+1)} / ${fmt(Math.max(1,Math.ceil(shown.length/40)))}${shown.length>40*(s.page+1)?button('next','›'):''}</div></section>`;
}
function comparisonValues(r,k) {
  const x=r[k],a=baseline[k],city=peers.get(r.slug).city.list[0][k];
  const compatible=r.level===baseline.level&&finite(x)&&finite(a);
  const delta=compatible?x-a:null;
  const relative=compatible&&a>0&&!['heat','elev'].includes(k)?100*delta/a:null;
  const percentile=r.level==='city'?null:withCity(r,k)?.percentile(x);
  return [x,city,percentile,delta,relative];
}
function comparison(pins) {
  if(!pins.length) return '';
  s.pinPage=Math.min(s.pinPage,Math.floor((pins.length-1)/20));
  const start=s.pinPage*20;
  return `<section><h2>${e(t('compare.title'))} · A = ${e(title(baseline))}</h2>${button('compareCsv',t('explore.dl_csv'))}
    <p class="note">${e(t('legend.city_avg'))} (μ) · ${e(modes()[s.mode])} · Δ = B − A · Δ% = 100 Δ / A</p>
    <div class="scroll" id="comparison"><table><thead><tr><th>A / B</th>${cols.map(k=>'<th>'+e(labels[k])+'</th>').join('')}</tr></thead><tbody>
    ${pins.slice(start,start+20).map((r,i)=>`<tr><td>${i+start?button('first','→ A',id(r)):'A'} ${e(title(r))}<br><small>${e(r.level==='unit'?cache.get(r.slug).map.city?.unit||'mahalle':r.level==='group'?t('overlay.districts'):t('header.city_aria'))} ${r.n?'n='+r.n:''}</small> ${button('pin','×',id(r))}</td>
    ${cols.map(k=>{
      const [x,city,p,delta,relative]=comparisonValues(r,k);
      return `<td><strong>${fmt(x)}</strong> ${r.level==='city'?'':'· P'+fmt(p)+'<br>μ '+fmt(city)}
        ${i+start?'<br>Δ '+fmt(delta)+' · '+(finite(relative)?fmt(relative)+'%':'—'):''}</td>`;
    }).join('')}</tr>`).join('')}</tbody></table></div>
    ${start?button('backPins','‹'):''} ${start+1}–${Math.min(start+20,pins.length)} / ${pins.length}
    ${pins.length>start+20?button('morePins','›'):''}</section>`;
}
function chart(data) {
  const pair=s.view==='scatter';
  const history=s.view==='history';
  const x=shown.map(r=>normalize(r,s.x)).filter(finite);
  const summary=reference(x);
  const correlate=s.rankCorr?spearman:pearson;
  const method=s.rankCorr?'Spearman ρ':'Pearson r';
  const stat=correlate(shown.map(r=>({a:normalize(r,s.x),b:normalize(r,s.y)})),'a','b');
  const transformed=s.view==='matrix'?shown.map(r=>Object.fromEntries(cols.map(k=>[k,normalize(r,k)]))):[];
  const matrix=()=>'<div class="scroll"><table><thead><tr><th>'+method+'</th>'+cols.map(k=>'<th>'+e(labels[k])+'</th>').join('')+'</tr></thead><tbody>'+
    cols.map(a=>'<tr><td>'+e(labels[a])+'</td>'+cols.map(b=>{
      const {r,n}=correlate(transformed,a,b);
      return `<td style="background:rgba(${r<0?'222,100,61':'20,172,160'},${Math.abs(r)*.55})">${button('pair',fmt(r)+' · n='+n,JSON.stringify([a,b]))}</td>`;
    }).join('')+'</tr>').join('')+'</tbody></table></div>';
  return `<article>
    <div class="bar">${select('x',labels,s.x,pair?'X':t('explore.metric'))}${pair?select('y',labels,s.y,'Y'):''}</div>
    <nav>${Object.entries(views).map(([k,v])=>button('view',v,k,k===s.view)).join('')}</nav>
    ${pair||s.view==='matrix'?check('rankCorr','','Spearman ρ',s.rankCorr):''}
    ${s.view==='matrix'?matrix():history?historyTable(data):`
    <div class="note">${e(s.norm==='raw'?'':s.norm==='z'?'z':'P')} n = ${fmt(x.length)} · ${t('missing')} ${shown.length-x.length} · ${t('mean')} ${fmt(summary.mean)} · P50 ${fmt(quantile(summary.xs,.5))} · ${t('legend.city_avg')} (${e(modes()[s.mode])}, 123) ${fmt(peers.get(s.city).city.list[0][s.x])}
    ${pair?' · '+method+' = '+fmt(stat.r)+' (n='+stat.n+')':''}</div>
    ${s.view==='map'?'<div class="bar">'+select('palette',{sea:'◼ 🟦 🟩',fire:'◼ 🟥 🟨',div:'🟦 ⚪ 🟥'},s.palette)+select('classes',{quantile:t('quantiles'),equal:t('equal')},s.classes)+select('bins',{3:3,5:5,7:7},s.bins)+'</div>':''}
    ${s.view!=='box'?check('clip','',t('clip')+' · P₂–P₉₈',s.clip):''}
    <small>${e(t('hint'))}</small><canvas id="plot"  aria-label="${e(views[s.view]+' · '+labels[s.x])}"></canvas><div id="tip" role="status"></div><div id="legend" class="bar"></div>`}
    </article>`;
}
function historyTable(data,download=false) {
  const ank=voterRolls(s.city);
  const series=data.elections?.series||[];
  const choices=Object.fromEntries(series.map((sr,i)=>['s'+i,sr.n]));
  if(data.map.city?.el_meta?.has_turnout) choices.turnout=t('layer.turnout');
  if(!Object.hasOwn(choices,s.series)) s.series=choices.turnout?'turnout':Object.keys(choices)[0]||'';
  const sr=series[s.series.slice(1)];
  function observed(r,id) {
    if(ank) return data.metrics[r.id].vhist?.[id];
    const result=data.elections.m[r.id]?.[id];
    if(!sr) return result?.[0];
    const values=sr.parties.map(k=>result?.[2]?.[k]).filter(finite);
    return values.length?values.reduce((a,b)=>a+b,0):null;
  }
  const dates=ank?ank.map((label,i)=>({label,id:i})):
    data.elections.elections.filter(d=>!sr||sr.ids.includes(d.id)).sort((a,b)=>a.date-b.date);
  const eligible=s.balanced?shown.filter(r=>dates.every(d=>finite(observed(r,d.id)))):shown;
  const records=dates.map(({id,label})=>{
    const values=eligible.map(r=>observed(r,id));
    const ref=reference(values);
    return {label,mean:ref.mean,n:ref.xs.length};
  });
  if(download) return downloadRows([
    ['city','event','measure','balanced','mean','n','excluded_from_selection','source'],
    ...records.map(r=>[s.city,r.label,ank?'registered voters':choices[s.series]+' %',s.balanced,r.mean,r.n,shown.length-r.n,ank?'YSK':data.elections.source])
  ],s.city+'-history.csv');
  const max=ank?Math.max(...records.map(r=>r.mean),1):100;
  return `${button('historyCsv',t('explore.dl_csv'))}${check('balanced','',t('balanced')+' ('+dates.length+') · n='+eligible.length,s.balanced)}
    <h2>${t('mean')} · ${ank?views.history:select('series',choices,s.series)}</h2><p>${e(sr?data.elections.series_note:'')} ${e(ank?'YSK':data.elections.source)} · ${e(t('warning'))}</p>
    <div class="scroll"><table>${records.map(r=>`<tr><td>${e(r.label)}</td><td style="width:40%">${r.n?`<meter min="0" max="${max}" value="${r.mean}" style="width:100%"></meter>`:''}</td><td>${fmt(r.mean)}${ank?'':'%'}</td><td>n=${r.n}</td></tr>`).join('')}</table></div>`;
}
function sourceNotes(slug,map) {
  const city=map.city;
  const key='atlas.prof.local_tag.'+String(city?.local_tag||'').replace(/[^a-z]+/gi,'_');
  const tag=I.has(key)?I.t(key):'';
  const notes=(city?.notes||[]).map((note,i)=>{
    const key='atlas.note.'+slug+'.'+i;
    return '<p>'+e(I.has(key)?I.t(key):note)+'</p>';
  }).join('');
  return `<p><a href="../${slug}/">${e(cities[slug])}</a> · ${e(city?.unit||'mahalle')} ·
    ${city?.pop_label==='estimate'?'<strong>≈ '+t('tag.estimate')+'</strong>':''}
    ${e(city?.census||'TÜİK ADNKS 2023')} · ${e(tag)}</p>${notes?details('notes-'+slug,t('tabs.about')+' · '+cities[slug],notes):''}`;
}
function render() {
  const open=[...document.querySelectorAll('details[open]')].map(d=>d.id);
  const scroll=[...document.querySelectorAll('.scroll[id],details .list')].map(el=>[el.id||el.parentNode.id,el.scrollTop,el.scrollLeft]);
  const active=document.activeElement.dataset.key;
  const focusButton=document.activeElement.dataset.act;
  const focusValue=document.activeElement.value;
  const caret=document.activeElement.selectionStart;
  const pins=compute(),data=cache.get(s.city);
  const cityRow=peers.get(s.city).city.list[0];
  views={hist:t('distribution'),map:t('map.aria'),scatter:t('explore.scatter'),matrix:s.rankCorr?'Spearman ρ':'Pearson r',box:t('box')};
  if(available(s.city)&&s.level==='unit') views.history=voterRolls(s.city)?t('el.voters'):t('el.share_time');
  if(!Object.hasOwn(views,s.view)) s.view='hist';
  const sources=[...cache].sort(([a],[b])=>Number(b===s.city)-Number(a===s.city)).map(([slug,{map}])=>sourceNotes(slug,map)).join('');
  document.title=t('title')+' · '+cities[s.city];
  $('work').innerHTML=`<div class="bar"><h1>${e(document.title)}</h1>
    ${button('save',t('save'))}${saved.length?select('saved',{'':t('save')+' …',...Object.fromEntries(saved.map(([name],i)=>[i,name]))},''):''}
    ${button('share',t('action.share'))}</div>
    <p class="note">${e(t('guide'))} ${e(t('warning'))}</p>${sources}
    <small>${e(t('explore.col_group'))} / ${e(t('header.city_aria'))} · ${e(t('units'))} · ${e(modes()[s.mode])} · — = ${e(t('missing'))}</small>
    <div class="grid">${sidebar()}<div style="min-width:0">
    <div class="bar"><strong role="status">${fmt(shown.length)} / ${fmt(rows.length)}</strong>
    ${button('pin',t('tabs.compare')+' · '+cities[s.city],id(cityRow),picked(cityRow))}
    ${button('batch','+ '+t('all'))}${button('clear','× '+t('cohort')+' ('+pins.length+')')}
    ${check('only','',t('only'),s.only)}</div>
    <div class="bar">
    ${s.rules.map(({key,lo,hi,p,brush},i)=>button('remove',
      (brush?'∩ ':'')+labels[key]+' '+(p?'P ':'')+(lo===''?'−∞':fmt(+lo))+' … '+(hi===''?'∞':fmt(+hi))+' ×',i)).join('')}
    ${s.rules.length||s.groups.length||s.q||s.only||s.similar||+s.limit?button('unfilter','↺ '+t('filters')):''}
    </div>
    ${shown.length?chart(data):'<p>'+e(t('cmdk.none'))+'</p>'}
    ${[...cols,s.y].some(k=>k.startsWith('reach_')||k==='errands'||k==='discovery')?'<p class="note">'+e(t('reach.compare'))+'</p>':''}
    ${comparison(pins)}${table()}</div></div>
    ${details('about',t('tabs.about'),'<p>'+e(I.t('common.footer.data'))+'</p>'+['rail','bus','ess','green','cover','heat','slope','inter','reach'].map(k=>'<p>'+e(t('def.'+k))+'</p>').join('')+['foot.def.errands','foot.def.discovery','foot.note'].map(k=>'<p>'+e(I.t(k))+'</p>').join('')+'<p>'+e(t('reach.compare'))+'</p>'+
    '<p>'+e(t('prof.amen_note'))+'</p>')}`;
  for(const key of open) if($(key)) $(key).open=true;
  for(const [key,y,x] of scroll) {
    const el=$(key)?.querySelector('.list')||$(key);
    if(el) el.scrollTo(x,y);
  }
  if(focusButton) {
    [...document.querySelectorAll('[data-act]')].find(b=>b.dataset.act===focusButton&&b.value===focusValue)?.focus({preventScroll:true});
  }
  if(active) {
    const el=[...document.querySelectorAll('[data-key]')].find(el=>el.dataset.key===active);
    el?.focus({preventScroll:true});
    if(el?.type==='search') el.setSelectionRange(caret,caret);
  }
  if($('plot')) plot({s,shown,rows,data,normalize,fmt,picked,title,t,
    pick:r=>action('pin',id(r)),range:(lo,hi)=>{
      s.rules.push({key:s.x,p:false,lo,hi,brush:true});s.page=0;render();$('filters').open=true;
    }});
}
function csv(compare=false) {
  const sim=s.similar&&!compare;
  const fields=cols.flatMap(k=>(compare?['value','city','percentile','delta','delta_pct']:['value']).map(stat=>k+' · '+labels[k]+' · '+stat));
  const lines=[['city','level','unit','source','population_basis','id','name','group','aggregate','poi_denominator','scale','selected',...(sim?['distance']:[]),...fields]];
  const records=compare?s.pins.map(key=>{
    const [slug,level]=JSON.parse(key);
    return peers.get(slug)[level].byId.get(key);
  }):shown;
  for(const r of records) {
    const meta=cache.get(r.slug).map.city;
    lines.push([r.slug,r.level,meta?.unit||'mahalle',meta?.census||'TÜİK ADNKS 2023',meta?.pop_label||'official count',
      r.id,name(r),r.group,r.level!=='unit'?s.mode:'',s.denom,compare?'raw':s.norm,picked(r),
      ...(sim?[r.distance]:[]),...cols.flatMap(k=>compare?comparisonValues(r,k):[normalize(r,k)])]);
  }
  downloadRows(lines,compare?'atlas-comparison.csv':s.city+'-atlas.csv');
}
function downloadRows(lines,filename) {
  const quote=x=>'"'+String(typeof x==='string'&&/^\s*[=+@-]/.test(x)?"'"+x:x??'').replaceAll('"','""')+'"';
  const link=document.createElement('a');
  link.href=URL.createObjectURL(new Blob(['\ufeff'+lines.map(l=>l.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));
  link.download=filename;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),5000);
}
function action(a,v) {
  if(a==='historyCsv') return historyTable(cache.get(s.city),true);
  if(a==='unfilter') {
    s.rules=[];s.groups=[];s.q='';s.only=false;s.similar=false;s.limit='0';
  }
  if(a==='csv'||a==='compareCsv') return csv(a==='compareCsv');
  if(a==='share') {
    const url=new URL(location.href);
    url.searchParams.set('city',s.city);url.searchParams.set('lang',I.lang);
    url.hash=encodeURIComponent(JSON.stringify(s));
    try {history.replaceState(null,'',url)} catch {}
    navigator.clipboard?.writeText(url.href).then(()=>{$('status').textContent=t('action.copied')}).catch(()=>prompt(t('action.share'),url.href))??prompt(t('action.share'),url.href);
    return;
  }
  if(a==='save') {
    const label=prompt(t('save'),document.title);
    if(label) try {
      saved=[[label,structuredClone(s)],...saved.filter(([n])=>n!==label)];
      localStorage.setItem(storage,JSON.stringify(saved));
    } catch {alert(t('save')+' ×')}
  }
  if(a==='reset') {history.replaceState(null,'','?city='+s.city+'&lang='+I.lang);s={...structuredClone(defaults),city:s.city}}
  if(a==='pin') {
    const remove=s.pins.includes(v);
    s.pins=remove?s.pins.filter(k=>k!==v):[...s.pins,v];
    if(!remove) s.pinPage=Math.floor((s.pins.length-1)/20);
  }
  if(a==='batch') s.pins=[...new Set([...s.pins,...shown.map(id)])];
  if(a==='backPins') s.pinPage--;
  if(a==='morePins') s.pinPage++;
  if(a==='first') s.pinPage=0;
  if(a==='first') s.pins=[v,...s.pins.filter(k=>k!==v)];
  if(a==='clear') {s.pins=[];s.only=false}
  if(a==='add') s.rules.push({key:s.x,p:false,lo:'',hi:''});
  if(a==='remove') s.rules.splice(+v,1);
  if(a==='sort') {s.desc=s.sort!==v||!s.desc;s.sort=v;s.similar=false}
  if(a==='order') {s.desc=!s.desc;s.similar=false}
  if(a==='similar') s.similar=!s.similar;
  if(a==='view') s.view=v;
  if(a==='pair') {[s.x,s.y]=JSON.parse(v);s.view='scatter'}
  if(a==='next') s.page++;
  else if(a==='prev') s.page--;
  else if(!['pin','save','first','view'].includes(a)) s.page=0;
  refresh();
}

$('work').onclick=ev=>{
  const b=ev.target.closest('button[data-act]');
  if(b) action(b.dataset.act,b.value);
};
$('work').oninput=ev=>{
  if(ev.target.dataset.key==='q') {s.q=ev.target.value;s.page=0;refresh()}
};
$('work').onchange=ev=>{
  const el=ev.target,k=el.dataset.key,v=el.value;
  if(!k||k==='q') return;
  if(k==='saved') {if(v!=='') restore(saved[v][1]);return}
  if(k==='city') {
    s.series='';s.groups=[];s.q='';s.only=false;s.level='unit';s.view='hist';
    s.rules=s.rules.filter(r=>!r.key.includes('.'));
  }
  if(k==='level') s.only=false;
  if(k==='denom') {
    // Numeric thresholds have physical units. Never carry counts into a rate.
    s.rules=s.rules.filter(r=>!['cafe','school','grocery','pharmacy','food','library'].includes(r.key));
  }
  if(k==='sort') s.similar=false;
  if(k.startsWith('w-')) s.weights[k.slice(2)]=Math.max(0,+v);
  else if(k.includes('-')) {
    const [field,i]=k.split('-');
    if(field==='key'||field==='p') Object.assign(s.rules[i],{lo:'',hi:''});
    s.rules[i][field]=field==='p'?v==='p':v;
  } else if(['groups','cols'].includes(k)) s[k]=el.checked?[...s[k],v]:s[k].filter(x=>x!==v);
  else s[k]=el.type==='checkbox'?el.checked:v;
  s.page=0;refresh();
};
let revision=0;
async function refresh() {
  const rev=++revision;
  try {
    const need=new Set([s.city,...s.pins.map(k=>JSON.parse(k)[0])]);
    for(const slug of cache.keys()) if(!need.has(slug)) cache.delete(slug);
    for(const slug of need) if(!cache.has(slug)) {
      if(typeof slug!=='string'||!Object.hasOwn(cities,slug)) throw Error('URL');
      $('status').textContent=I.t('common.loading');
      const [map,metrics]=await Promise.all(['map','metrics'].map(k=>json(slug+'/'+k)));
      if(rev!==revision) return;
      cache.set(slug,{map,metrics});
    }
    const data=cache.get(s.city);
    if(s.level==='group'&&data.map.groups.length<2) s.level='unit';
    if(s.view==='history'&&!voterRolls(s.city)&&available(s.city)&&!data.elections) {
      $('status').textContent=I.t('common.loading');
      data.elections=await json(s.city+'/elections');
      if(rev!==revision) return;
    }
    $('status').textContent='';render();
  } catch(err) {
    console.error(err);
    $('status').textContent=I.t('common.error.load',{message:err.message})+' ';
    const reset=document.createElement('a');reset.href='lab.html';reset.textContent=t('reset');$('status').append(reset);
  }
}
function restore(state) {
  s=structuredClone(defaults);
  for(const k of Object.keys(s)) if(typeof state[k]===typeof s[k]&&state[k]!=null&&Array.isArray(state[k])===Array.isArray(s[k])) s[k]=structuredClone(state[k]);
  for(const [k,allowed] of Object.entries({level:['unit','group'],mode:Object.keys(modes()),norm:['raw','z','percentile'],denom:['count','area','pop'],palette:['sea','fire','div'],classes:['quantile','equal'],bins:['3','5','7'],limit:['0','10','25','50','100']}))
    if(!allowed.includes(s[k])) s[k]=defaults[k];
  if(typeof s.city!=='string'||!Object.hasOwn(cities,s.city)) s.city=defaults.city;
  s.page=Math.max(0,Math.floor(s.page));s.pinPage=Math.max(0,Math.floor(s.pinPage));
  refresh();
}
try {
  await I.load(['common','atlas','lab','foot']);
  I.apply();
  cities=Object.fromEntries((await json('cities')).cities.map(c=>[c.slug,c.name]));
  try {saved=JSON.parse(localStorage.getItem(storage))||[]} catch {}
  const params=new URL(location.href).searchParams;
  let initial={city:params.get('city')};
  if(location.hash) try {initial=JSON.parse(decodeURIComponent(location.hash.slice(1)))||initial} catch {}
  else {
    const pins=[];
    for(const u of [params.get('unit'),params.get('cmp')]) if(u&&initial.city) pins.push(JSON.stringify([initial.city,'unit',u]));
    if(pins.length) initial.pins=pins;
  }
  window.AtlasModeNavigate=next=>{
    if(next==='discover'){
      const first=s?.pins?.map(k=>{try{return JSON.parse(k)}catch{return null}}).find(x=>x&&x[0]===s.city&&x[1]==='unit');
      const hash=first?'#'+encodeURIComponent(first[2]):'';
      location.href='../'+encodeURIComponent(s?.city||defaults.city)+'/'+hash;
    }
  };
  restore(initial);
  addEventListener('atlas-lang',refresh);
  addEventListener('atlas-theme',refresh);
  let timer;
  addEventListener('resize',()=>{clearTimeout(timer);timer=setTimeout(refresh,150)});
} catch(err) {$('status').textContent=I.t('common.error.load',{message:err.message})}
