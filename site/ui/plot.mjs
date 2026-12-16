import {finite,sorted,quantile} from './stats.mjs';

export function plot({s,shown,rows,data,normalize,fmt,picked,title,t,pick,range}) {
  const canvas=document.getElementById('plot'), tip=document.getElementById('tip'),legend=document.getElementById('legend');
  const w=canvas.clientWidth,h=canvas.clientHeight,dpr=Math.min(devicePixelRatio,2);
  canvas.width=w*dpr;canvas.height=h*dpr;
  const c=canvas.getContext('2d');
  c.scale(dpr,dpr);
  const style=getComputedStyle(canvas),ink=style.color,accent=style.getPropertyValue('--acc'),line=style.getPropertyValue('--line');
  const hits=[];
  function hit(test,text,click) {hits.push({test,text,click})}
  function find(ev) {return hits.find(a=>a.test(ev.offsetX,ev.offsetY))}
  canvas.onpointermove=ev=>{tip.textContent=find(ev)?.text||''};
  canvas.onclick=ev=>find(ev)?.click?.();
  const x=r=>normalize(r,s.x),y=r=>normalize(r,s.y);
  const valid=shown.filter(r=>finite(x(r))&&(s.view!=='scatter'||finite(y(r))));
  if(!valid.length) {tip.textContent=t('explore.too_few');return}
  const xs=sorted(valid.map(x)),ys=sorted(valid.map(y));
  const p=(a,f)=>quantile(a,f);
  const extent=a=>s.clip&&s.view!=='box'?[p(a,.02),p(a,.98)]:[a[0],a.at(-1)];
  const [low,high]=extent(xs),[bottom,top]=extent(ys);
  const scale=(v,a,b)=>a===b?.5:Math.min(1,Math.max(0,(v-a)/(b-a)));
  const left=54,right=w-15,base=h-32;
  const X=v=>left+scale(v,low,high)*(right-left),Y=v=>base-scale(v,bottom,top)*(base-24);
  const text=(str,x,y,align='center')=>{
    c.font='12px system-ui';c.fillStyle=ink;c.textAlign=align;c.fillText(str,x,y,95);
  };
  function stroke(x,y,x2,y2) {
    c.beginPath();c.strokeStyle=line;c.moveTo(x,y);c.lineTo(x2,y2);c.stroke();
  }
  if(s.view==='map') {
    const n=+s.bins;
    const palettes={sea:['#253560','#285284','#207298','#218c95','#2fa89a','#6ccaa4','#c9ebac'],
      fire:['#522454','#923665','#b44255','#de5b41','#f38a43','#f9b452','#ffe098'],
      div:['#345085','#507cb4','#93bcda','#eee9dc','#edab87','#d7654e','#a82e42']};
    const color=i=>palettes[s.palette][Math.round(i*6/(n-1))];
    const cuts=Array.from({length:n},(_,i)=>s.classes==='equal'?low+(high-low)*(i+1)/n:p(xs,(s.clip?.02:0)+(s.clip?.96:1)*(i+1)/n));
    const bucket=v=>{const i=cuts.findIndex(b=>v<=b);return i<0?n-1:i};
    const group=new Map(shown.map(r=>[r.group,r])),visible=new Set(shown);
    const geom=data.map.geom;
    if(!data.paths) {
      let xmax=0,ymax=0;
      const ratio=Math.cos(geom.origin[1]*Math.PI/180);
      const paths=geom.g.map(polys=>{
        const path=new Path2D();
        for(const poly of polys) for(const ring of poly) {
          let x=0,y=0;
          for(let i=0;i<ring.length;i+=2) {
            x+=ring[i]*ratio;y+=ring[i+1];
            xmax=Math.max(xmax,x);ymax=Math.max(ymax,y);
            if(i) path.lineTo(x,y);else path.moveTo(x,y);
          }
          path.closePath();
        }
        return path;
      });
      data.paths={paths,xmax,ymax};
    }
    const {paths,xmax,ymax}=data.paths;
    const k=Math.min((w-10)/xmax,(h-10)/ymax),dx=(w-xmax*k)/2,dy=(h+ymax*k)/2;
    c.save();c.translate(dx,dy);c.scale(k,-k);
    const outlines=[];
    paths.forEach((path,i)=>{
      const r=s.level==='group'?group.get(data.map.groups[(data.map.u.g||data.map.u.d)[i]]):rows[i];
      const on=visible.has(r);
      c.fillStyle=!on?line:finite(x(r))?color(bucket(x(r))):'#888';
      c.globalAlpha=on?1:.35;
      c.fill(path,'evenodd');c.lineWidth=.45/k;c.strokeStyle=line;c.stroke(path);
      if(on) {
        if(picked(r)) outlines.push(path);
        hit((a,b)=>c.isPointInPath(path,(a-dx)*dpr/k,(dy-b)*dpr/k,'evenodd'),title(r)+' · '+fmt(x(r)),()=>pick(r));
      }
    });
    c.globalAlpha=1;c.strokeStyle=ink;c.lineWidth=2/k;
    for(const path of outlines)c.stroke(path);
    c.restore();
    for(let i=0;i<n;i++) {
      const values=valid.filter(r=>bucket(x(r))===i);
      if(!values.length)continue;
      const b=document.createElement('button');
      b.innerHTML=`<span class="swatch" style="background:${color(i)}"></span> ${fmt(Math.min(...values.map(x)))} – ${fmt(Math.max(...values.map(x)))} (${values.length})`;
      b.onclick=()=>range(Math.min(...values.map(r=>r[s.x])),Math.max(...values.map(r=>r[s.x])));
      legend.append(b);
    }
    return;
  }
  stroke(left,base,right,base);
  text(fmt(low),left,h-10);text(fmt(high),right,h-10,'right');
  if(s.view==='scatter') {
    stroke(left,20,left,base);text(fmt(top),2,14,'left');text(fmt(bottom),2,base,'left');
    for(const r of [...valid].sort((a,b)=>Number(picked(a))-Number(picked(b)))) {
      const a=X(x(r)),b=Y(y(r));
      c.beginPath();c.arc(a,b,picked(r)?6:3.5,0,2*Math.PI);
      c.fillStyle=picked(r)?'#f89940':accent;c.globalAlpha=picked(r)?1:.55;c.fill();c.globalAlpha=1;
      hit((u,v)=>Math.hypot(a-u,b-v)<6,title(r)+' · '+fmt(x(r))+' × '+fmt(y(r)),()=>pick(r));
    }
    hits.reverse();
  } else if(s.view==='box') {
    const mid=base/2;
    stroke(left,mid,right,mid);
    const q=[0,.25,.5,.75,1].map(v=>p(xs,v));
    c.fillStyle=accent;c.fillRect(X(q[1]),mid-30,Math.max(1,X(q[3])-X(q[1])),60);
    q.forEach((v,i)=>{
      stroke(X(v),mid-36,X(v),mid+36);
      const b=document.createElement('button');b.textContent='P'+i*25+' · '+fmt(v);
      b.onclick=()=>{const a=valid.filter(r=>i<4?x(r)>=v&&x(r)<=q[i+1]:x(r)===v);
        if(a.length)range(Math.min(...a.map(r=>r[s.x])),Math.max(...a.map(r=>r[s.x])))};
      legend.append(b);
    });
    for(const r of valid) {
      const a=X(x(r)),b=mid+55+(rows.indexOf(r)%5)*5;
      c.fillStyle=picked(r)?'#ff9233':accent;c.fillRect(a,b,3,3);
      hit((u,v)=>Math.hypot(a-u,b-v)<6,title(r)+' · '+fmt(x(r)),()=>pick(r));
    }
  } else {
    const n=low===high?1:Math.min(18,Math.ceil(Math.sqrt(xs.length)),Math.max(4,Math.floor(w/32)));
    const buckets=Array.from({length:n},()=>[]);
    for(const r of valid) buckets[Math.min(n-1,Math.floor(n*scale(x(r),low,high)))].push(r);
    const max=Math.max(...buckets.map(b=>b.length)),width=(right-left)/n;
    buckets.forEach((list,i)=>{
      if(!list.length) return;
      const a=left+i*width,height=(base-30)*list.length/max;
      c.fillStyle=accent;c.fillRect(a,base-height,width-3,height);
      c.fillStyle='#ff9233';c.fillRect(a,base,width-3,-height*list.filter(picked).length/list.length);
      text(fmt(list.length),a+width/2,base-height-5);
      const values=sorted(list.map(x)),raw=sorted(list.map(r=>r[s.x]));
      hit((u,v)=>u>=a&&u<a+width&&v<=base,fmt(values[0])+' – '+fmt(values.at(-1))+' · n='+list.length,()=>range(raw[0],raw.at(-1)));
    });
  }
}
