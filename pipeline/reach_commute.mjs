#!/usr/bin/env node
/* Travel time from every neighbourhood to the city centre, by walking and rail, from the shared reach engine.
     node pipeline/reach_commute.mjs --dist dist            ->  dist/<slug>/commute.json for every city the dataset covers
   One reach search from the centre point (walking and riding are symmetric enough, see the page note), read at each
   neighbourhood's centroid (area centroid of its largest part). A centroid with no street within 400 m, or further than
   MAX_MIN minutes away, gets no value: nothing is filled in. Deterministic: same files, same numbers. */
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const a = process.argv.slice(2);
const dist = path.resolve(a[a.indexOf('--dist') + 1] || 'dist');
const MAX_MIN = 120, WALK = 1.34;
const { parseCity } = await import(pathToFileURL(path.join(dist, 'ui', 'reach-engine.js')).href);
const ids = JSON.parse(fs.readFileSync(path.join(import.meta.dirname, '..', 'data', 'reach-cities.json'), 'utf8')).map || {};
const index = JSON.parse(fs.readFileSync(path.join(dist, 'reach', 'v1', 'index.json'), 'utf8')).cities.map(c => c.id);
const read = (p, enc) => fs.readFileSync(p, enc);

function decodeRing(r, o, s) { const out = []; let x = 0, y = 0; for (let i = 0; i < r.length; i += 2) { x += r[i]; y += r[i + 1]; out.push([o[0] + x / s, o[1] + y / s]); } if (out.length) out.push(out[0]); return out; }
function centroid(ring) {          // area centroid of one ring, plus its (signed) area; degrees are fine at city scale
  let A = 0, cx = 0, cy = 0;
  for (let i = 0; i < ring.length - 1; i++) { const [x0, y0] = ring[i], [x1, y1] = ring[i + 1], f = x0 * y1 - x1 * y0; A += f; cx += (x0 + x1) * f; cy += (y0 + y1) * f; }
  if (!A) return null;
  return { a: Math.abs(A) / 2, p: [cx / (3 * A), cy / (3 * A)] };
}
function unitCentroid(polys, o, s) {   // polys: one polygon = list of rings, the first is the outer ring
  let best = null;
  for (const poly of polys) { const c = centroid(decodeRing(poly[0], o, s)); if (c && (!best || c.a > best.a)) best = c; }
  return best?.p || null;
}

let done = 0;
for (const slug of fs.readdirSync(dist).sort()) {
  const mp = path.join(dist, slug, 'map.json');
  if (!fs.existsSync(mp)) continue;
  const rid = ids[slug] || slug;
  if (!index.includes(rid)) continue;
  const map = JSON.parse(read(mp, 'utf8')), dir = path.join(dist, 'reach', fs.existsSync(path.join(dist, 'reach', 'v2', rid)) ? 'v2' : 'v1', rid);
  const city = parseCity({
    id: rid, stations: JSON.parse(read(path.join(dir, 'stations.json'), 'utf8')), lines: JSON.parse(read(path.join(dir, 'lines.json'), 'utf8')),
    walk: new Uint8Array(read(path.join(dir, 'walk.bin'))), pop: new Uint8Array(read(path.join(dir, 'pop.bin'))),
  });
  const centre = map.city.centre, res = city.reachFrom(centre, { minutes: [MAX_MIN] });
  const out = {}, g = map.geom;
  if (isFinite(res.origin.snapOffsetM)) {
    const osnap = city.snap(centre);
    map.u.id.forEach((id, i) => {
      const polys = g.g[i], c = unitCentroid(polys, g.origin, g.scale);
      if (!c) return;
      const sn = city.snap(c);
      if (!sn) return;
      let t = Math.min(res.seconds[sn.a] + (sn.t * sn.edgeM + sn.offsetM) / WALK, res.seconds[sn.b] + ((1 - sn.t) * sn.edgeM + sn.offsetM) / WALK);
      if ((osnap.a === sn.a && osnap.b === sn.b) || (osnap.a === sn.b && osnap.b === sn.a)) {
        const ot = osnap.a === sn.a ? osnap.t : 1 - osnap.t;
        t = Math.min(t, (Math.abs(ot - sn.t) * sn.edgeM + osnap.offsetM + sn.offsetM) / WALK);
      }
      if (t <= MAX_MIN * 60) out[id] = Math.round(t / 6) / 10;     // minutes, one decimal
    });
  }
  const n = Object.keys(out).length;
  fs.writeFileSync(path.join(dist, slug, 'commute.json'), JSON.stringify({ v: 1, reach: rid, centre, centreName: map.city.centre_name, snapOffsetM: Math.round(res.origin.snapOffsetM), maxMin: MAX_MIN, min: out }));
  console.log(`${slug}: ${n} of ${map.u.id.length} neighbourhoods have a travel time to ${map.city.centre_name}`);
  done++;
}
console.log(`commute.json written for ${done} cities`);
