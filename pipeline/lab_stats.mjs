import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {aggregate,reference,quantile,spearman,distance,matches,pearson,units} from '../site/ui/stats.mjs';
const data=name=>JSON.parse(readFileSync(new URL('../dist/'+name+'.json',import.meta.url)));
const sample=[{x:0,pop:2,y:3},{x:1,pop:1,y:2},{x:3,pop:0,y:0},{x:null,pop:10,y:1}];
assert.equal(aggregate(sample,'x','mean'),4/3);
assert.equal(aggregate(sample,'x','pop'),1/3);
assert.equal(aggregate(sample,'x','median'),1);
assert.equal(aggregate(sample,'z','median'),null);
assert.deepEqual(pearson(sample,'x','y'),{n:3,r:-1});
assert.equal(pearson(sample,'x','z').r,null);
const refs={x:reference([null,0,1,1,2]),y:reference([0,2,3])};
assert.equal(refs.x.percentile(1),50);
assert.equal(quantile(refs.x.xs,.25),.75);
assert.equal(reference([1,1]).z(1),null);
assert.equal(distance(sample[0],sample[0],{x:1},refs),0);
assert.equal(distance(sample[0],sample[3],{x:1},refs),null);
const rules=[{key:'x',lo:50,hi:50,p:true},{key:'y',lo:3,hi:''}];
assert(!matches(sample[1],rules,refs,false));
assert(matches(sample[1],rules,refs,true));
assert(!matches(sample[3],rules,refs,true));
const cities=data('cities').cities;
assert.equal(cities.length,29);
let n=0;
for(const {slug,units:count} of cities) {
  const map=data(slug+'/map'),metrics=data(slug+'/metrics');
  const rows=units(slug,map,metrics,'count'), rates=units(slug,map,metrics,'pop');
  assert.equal(rows.length,count,slug);
  assert.equal(map.geom.g.length,count);
  assert.equal(new Set(rows.map(r=>r.id)).size,count);
  for(const [i,r] of rows.entries()) {
    assert(map.groups.includes(r.group));
    const m=metrics[r.id];
    const src=slug==='ankara'?m.urban:m.m;
    assert.equal(r.pop,(slug==='ankara'?map.u.pop2023:map.u.pop)[i]);
    assert.equal(r.green,src?.green_pct);
    assert.equal(r.rail,(slug==='ankara'?m.access:m.m)?.rail800);
    assert.equal(r.heat,m.land?.heat);
    if(r.pop>0&&Number.isFinite(src?.poi?.cafe))
      assert(Math.abs(rates[i].cafe-1000*src.poi.cafe/r.pop)<1e-8);
    else assert.equal(rates[i].cafe,null);
  }
  n+=count;
}
console.log('Verified statistics and',n,'units in',cities.length,'cities');
assert.equal(reference([.1,.1,.1]).z(.1),null);
assert.equal(pearson(sample.map(r=>({...r,x:.1})),'x','y').r,null);
assert.equal(spearman([{x:1,y:3},{x:1,y:3},{x:5,y:1},{x:2,y:null}],'x','y').r,-1);
const brush={key:'x',lo:1,hi:2,brush:true};
assert(!matches(sample[0],[...rules,brush],refs,true));
assert(matches(sample[1],[...rules,brush],refs,true));
assert(matches(sample[3],[{key:'x',lo:'',hi:''}],refs,false));
