// All samples omit missing observations. Quantiles use linear interpolation (type 7).
export const finite = Number.isFinite;
export const sorted = xs => xs.filter(finite).sort((a,b) => a-b);
export function quantile(xs,p) {
  if (!xs.length) return null;
  const i = (xs.length-1)*p, j = Math.floor(i);
  return xs[j] + (i-j)*(xs[Math.ceil(i)]-xs[j]);
}
export function reference(values) {
  const xs = sorted(values), n = xs.length;
  const mean = n ? xs.reduce((a,b)=>a+b,0)/n : null;
  const sd = xs[0]===xs.at(-1)?0:Math.sqrt(xs.reduce((s,x)=>s+(x-mean)**2,0)/n);
  function bound(x,right) {
    let l=0,h=n;
    while(l<h) {
      const m=(l+h)>>1;
      if(xs[m]<x || (right && xs[m]===x)) l=m+1;
      else h=m;
    }
    return l;
  }
  return {xs,mean,sd,
    percentile:x=>finite(x)&&n ? 50*(bound(x,false)+bound(x,true))/n : null,
    z:x=>finite(x)&&sd ? (x-mean)/sd : null};
}
export function aggregate(rows,k,mode) {
  const pairs=rows.filter(r=>finite(r[k]) && (!['pop','area'].includes(mode)||r[mode]>0));
  if(!pairs.length) return null;
  if(mode==='median') return quantile(sorted(pairs.map(r=>r[k])),.5);
  let sum=0,total=0;
  for(const r of pairs) {
    const w=mode==='mean'?1:r[mode];
    sum+=w*r[k]; total+=w;
  }
  return sum/total;
}
export function pearson(rows,a,b) {
  const pairs=rows.filter(r=>finite(r[a])&&finite(r[b])), n=pairs.length;
  const x=aggregate(pairs,a,'mean'),y=aggregate(pairs,b,'mean');
  let xx=0,yy=0,xy=0;
  for(const r of pairs) {
    const dx=r[a]-x,dy=r[b]-y;
    xx+=dx*dx; yy+=dy*dy; xy+=dx*dy;
  }
  return {n,r:n>=3&&xx&&yy&&pairs.some(r=>r[a]!==pairs[0][a])&&pairs.some(r=>r[b]!==pairs[0][b])?xy/Math.sqrt(xx*yy):null};
}
export function distance(a,b,weights,refs) {
  let total=0,sum=0;
  for(const [k,w] of Object.entries(weights)) {
    if(!(w>0)) continue;
    const x=refs[k].z(a[k]),y=refs[k].z(b[k]);
    if(!finite(x)||!finite(y)) return null;
    sum+=w*(x-y)**2; total+=w;
  }
  return total?Math.sqrt(sum/total):null;
}
export function spearman(rows,a,b) {
  // Rank within each complete pair sample, with midranks for ties.
  const pairs=rows.filter(r=>finite(r[a])&&finite(r[b]));
  const x=reference(pairs.map(r=>r[a])),y=reference(pairs.map(r=>r[b]));
  return pearson(pairs.map(r=>({x:x.percentile(r[a]),y:y.percentile(r[b])})),'x','y');
}
export function matches(row,rules,refs,any) {
  let count=0,matched=false;
  for(const {key,p,lo,hi,brush} of rules) {
    if(lo===''&&hi==='') continue;
    const x=p?refs[key].percentile(row[key]):row[key];
    const pass=finite(x)&&(lo===''||x>=+lo)&&(hi===''||x<=+hi);
    if(!pass&&(brush||!any)) return false;
    if(!brush) {count++;matched ||= pass}
  }
  return !count||matched;
}
export const REACH=['food','cafe','bar','grocery','shops'];   // kinds of place in the 10-minute walk figures
export function units(slug,map,metrics,denom) {
  const {u,groups}=map;
  return u.id.map((id,i)=>{
    const t=metrics[id],m=t.m, access=m;
    const group=groups[u.g[i]],pop=u.pop[i],area=u.area_km2[i];
    const row={slug,id,i,group,name:u.name[i],pop,area,density:u.density[i],
      rail:access?.rail800,bus:access?.bus300,ess:access?.ess800,
      green:m?.green_pct,greenpc:m?.green_pc,cover:m?.cover,inter:m?.junc_km2,errands:t.foot?.errands,discovery:t.foot?.discovery,
      heat:t.land?.heat,elev:t.land?.elev_m,slope:t.land?.slope};
    for(const k of ['school','cafe','grocery','pharmacy','food','library']) {
      const x=m?.poi?.[k], d=denom==='pop'?pop/1000:denom==='area'?area:1;
      row[k]=finite(x)&&d>0?x/d:null;
    }
    for(const k of REACH) row['reach_'+k]=m?.reach?.[k];
    for(const [k,v] of Object.entries(t.local||{})) row[slug+'.'+k]=v;
    return row;
  });
}
