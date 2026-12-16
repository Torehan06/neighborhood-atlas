import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { units as statsUnits } from '../site/ui/stats.mjs';

const root = path.resolve(import.meta.dirname, '..');
const distDir = path.join(root, 'dist');
const ctx = vm.createContext({ window: {}, console, Math, Number, Array, Object, Set, Map });
vm.runInContext(fs.readFileSync(path.join(root, 'site/ui/metrics.js'), 'utf8'), ctx, { filename: 'site/ui/metrics.js' });
const M = ctx.window.AtlasMetrics;
assert(M && typeof M.read === 'function');

const cities = JSON.parse(fs.readFileSync(path.join(distDir, 'cities.json'), 'utf8')).cities;
assert.equal(cities.length, 29);

let checked = 0;
for (const { slug } of cities) {
  const map = JSON.parse(fs.readFileSync(path.join(distDir, slug, 'map.json'), 'utf8'));
  const metrics = JSON.parse(fs.readFileSync(path.join(distDir, slug, 'metrics.json'), 'utf8'));
  const expected = statsUnits(slug, map, metrics, 'count');
  const mapProps = map.u.id.map((id, i) => ({
    id,
    name: map.u.name[i],
    en: map.u.en ? map.u.en[i] : null,
    group: map.groups[(map.u.g || map.u.d)[i]],
    pop: map.u.pop ? map.u.pop[i] : undefined,
    pop2023: map.u.pop2023 ? map.u.pop2023[i] : undefined,
    res: map.u.res ? !!map.u.res[i] : undefined,
    osb: map.u.osb ? !!map.u.osb[i] : undefined,
    institutional: map.u.institutional ? !!map.u.institutional[i] : undefined,
    density: map.u.density[i],
    area_km2: map.u.area_km2[i],
    centre_km: map.u.centre_km ? map.u.centre_km[i] : undefined,
    dist_kizilay_km: map.u.dist_kizilay_km ? map.u.dist_kizilay_km[i] : undefined,
  }));

  const bench = M.coreBenchmarks(mapProps, slug);
  assert(Number.isFinite(bench.medDensity) && bench.medDensity > 0, `${slug} medDensity`);

  const lenses = M.lenses({ isAnkara: slug === 'ankara', hasRail: map.city?.rail !== false });
  assert.equal(lenses.length, 6);

  for (let i = 0; i < expected.length; i++) {
    const sRow = expected[i];
    const merged = { ...mapProps[i], ...metrics[sRow.id], _full: true };
    const mRow = M.read(slug, merged);

    for (const k of ['pop', 'area', 'density', 'rail', 'bus', 'ess', 'green', 'greenpc', 'cover', 'inter', 'slope', 'elev']) {
      assert.equal(mRow[k] ?? null, sRow[k] ?? null, `${slug} ${sRow.id} ${k}`);
    }
    assert.equal(mRow.heatRaw ?? null, sRow.heat ?? null, `${slug} ${sRow.id} heatRaw`);

    if (i < 15) {
      const axes = M.everydayProfile(slug, merged, bench, map.city?.rail !== false && slug !== 'shymkent');
      for (const ax of axes) {
        assert(Number.isFinite(ax.value) && ax.value >= 0 && ax.value <= 100, `${slug} ${sRow.id} axis ${ax.id}=${ax.value}`);
      }
      const traits = M.distinctiveTraits(slug, merged, bench, map.city || {}, { localLabel: (k, l) => l });
      assert(traits.length <= 4);
    }
    checked++;
  }

  const fullUnits = expected.map((sRow, i) => ({ ...mapProps[i], ...metrics[sRow.id], _full: true }));
  const spots = M.citySpotlights(slug, fullUnits, map.city || {});
  assert(spots.length >= 3, `${slug} spotlights=${spots.length}`);
  for (const sp of spots) {
    assert(sp.unit && sp.unit.id && Number.isFinite(sp.val), `${slug} spotlight ${sp.id}`);
  }
  const vibes = M.vibeSpec(slug, fullUnits, map.city || {});
  assert(vibes.length >= 3, `${slug} vibes=${vibes.length}`);
  for (const v of vibes) {
    const matched = M.filterVibes(slug, fullUnits, [v.id], map.city || {});
    assert(matched.length >= 1, `${slug} vibe ${v.id} empty`);
  }
  const dists = M.districtSummaries(slug, fullUnits);
  assert(dists.length === map.groups.length, `${slug} districts`);
  const cmpSum = M.compareSummary(slug, fullUnits[0], fullUnits[Math.min(1, fullUnits.length - 1)], map.city || {}, { localLabel: (k, l) => l });
  assert(cmpSum && cmpSum.groups.length >= 3, `${slug} compareSummary`);
}

console.log(`Verified AtlasMetrics parity and Discover helpers across ${checked} units in ${cities.length} cities.`);
