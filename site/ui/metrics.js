/* Shared metric definitions, qualitative bands, and city benchmarks for Neighborhood Atlas.
   Keeps Discover and Advanced aligned on the exact same underlying unit fields as stats.mjs. */
(() => {
  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  const EVERY = ['food', 'grocery', 'pharmacy', 'school', 'health', 'bank'];

  function read(slug, p) {
    if (!p) return null;
    const isAnkara = slug === 'ankara';
    const m = p.m || p.urban || {};
    const access = p.access || m;
    const land = p.land || {};
    const ht = p.ht || {};
    const pop = p.pop ?? p.pop2023 ?? null;
    const area = p.area_km2 ?? null;
    const density = p.density ?? null;
    const centre = p.centre_km ?? p.dist_kizilay_km ?? null;
    const group = p.group ?? p.district ?? '';
    const res = isAnkara ? (!p.osb && !p.institutional && (pop || 0) > 0) : Boolean(p.res);
    const passes = isAnkara ? (land.heat_passes || 0) : (land.passes || 0);
    const minPasses = isAnkara ? 4 : 3;
    const poi = m.poi || null;
    const poiNear = m.poi_near || null;
    const everyNear = poiNear ? EVERY.reduce((a, k) => a + (poiNear[k] || 0), 0) : null;
    const floors = ht.osm ?? p.floors?.typ ?? (ht.m != null ? Math.max(1, Math.round(ht.m / 3.3)) : null);
    const height = ht.m ?? (p.floors?.typ != null ? p.floors.typ * 3.3 : null);
    const station = isAnkara
      ? (p.rail?.nearest ? { name: p.rail.nearest, kind: 'rail', m: p.rail.median_m } : null)
      : (m.station || null);
    return {
      id: p.id,
      name: p.en || p.name || p.id,
      nativeName: p.name || p.id,
      group,
      res,
      full: Boolean(p._full || p.m || p.urban),
      pop,
      area,
      density,
      centre,
      walk: p.walk?.score ?? null,
      walkGlobal: p.walk?.global ?? null,
      walkParts: p.walk?.parts ?? null,
      rail: access.rail800 ?? null,
      bus: access.bus300 ?? null,
      ess: access.ess800 ?? null,
      green: m.green_pct ?? null,
      greenpc: m.green_pc ?? null,
      cover: m.cover ?? null,
      inter: m.inter_km2 ?? null,
      height,
      height90: ht.m90 ?? null,
      floors,
      floors90: ht.osm90 ?? p.floors?.max ?? null,
      fp: m.fp_med ?? null,
      heatRaw: land.heat ?? null,
      heat: passes >= minPasses ? (land.heat ?? null) : null,
      lst: land.lst_c ?? null,
      passes,
      slope: land.slope ?? null,
      elev: land.elev_m ?? null,
      relief: land.relief_m ?? null,
      road: (p.hazard || m).road100 ?? null,
      poi,
      poiNear,
      everyNear,
      station,
      local: p.local || null,
    };
  }

  function lenses({ isAnkara = false, hasRail = true } = {}) {
    return [
      {
        id: 'liveliness',
        layer: 'density',
        sub: null,
        labelKey: 'discover.lens.liveliness',
        qKey: 'discover.lens.liveliness_q',
        loKey: 'discover.scale.quieter',
        hiKey: 'discover.scale.livelier',
      },
      {
        id: 'walkability',
        layer: isAnkara ? 'walkscore' : 'walk',
        sub: null,
        labelKey: 'discover.lens.walkability',
        qKey: 'discover.lens.walkability_q',
        loKey: 'discover.scale.car',
        hiKey: 'discover.scale.walkable',
      },
      {
        id: 'transit',
        layer: isAnkara ? 'resrail' : (hasRail ? 'rail' : 'bus'),
        sub: null,
        labelKey: 'discover.lens.transit',
        qKey: hasRail ? 'discover.lens.transit_q' : 'discover.lens.bus_q',
        loKey: 'discover.scale.fewer',
        hiKey: 'discover.scale.most',
      },
      {
        id: 'green',
        layer: isAnkara ? 'greenpct' : 'green',
        sub: null,
        labelKey: 'discover.lens.green',
        qKey: 'discover.lens.green_q',
        loKey: 'discover.scale.less',
        hiKey: 'discover.scale.greener',
      },
      {
        id: 'heat',
        layer: 'heat',
        sub: null,
        labelKey: 'discover.lens.heat',
        qKey: 'discover.lens.heat_q',
        loKey: 'discover.scale.cooler',
        hiKey: 'discover.scale.warmer',
        div: true,
      },
      {
        id: 'everyday',
        layer: isAnkara ? 'ess' : 'every',
        sub: isAnkara ? 'ess800' : null,
        labelKey: 'discover.lens.everyday',
        qKey: 'discover.lens.everyday_q',
        loKey: 'discover.scale.fewer',
        hiKey: 'discover.scale.more',
      },
    ];
  }

  function lensForLayer(layerId, opts = {}) {
    const list = lenses(opts);
    const direct = list.find(l => l.layer === layerId);
    if (direct) return direct;
    if (layerId === 'bus' || layerId === 'bus300' || layerId === 'rail') {
      return list.find(l => l.id === 'transit') || null;
    }
    if (layerId === 'greenpc') return list.find(l => l.id === 'green') || null;
    if (layerId === 'food') return list.find(l => l.id === 'everyday') || null;
    return null;
  }

  function median(vals) {
    const xs = vals.filter(v => v != null && Number.isFinite(v)).sort((a, b) => a - b);
    if (!xs.length) return null;
    const mid = (xs.length - 1) / 2;
    const lo = Math.floor(mid), hi = Math.ceil(mid);
    return xs[lo] + (mid - lo) * (xs[hi] - xs[lo]);
  }

  function coreBenchmarks(unitPropsList, slug) {
    const isAnkara = slug === 'ankara';
    const resUnits = unitPropsList.filter(p => (
      isAnkara ? (!p.osb && !p.institutional && (p.pop2023 || 0) > 0) : Boolean(p.res)
    ));
    const pool = resUnits.length ? resUnits : unitPropsList;
    return {
      medDensity: median(pool.map(p => p.density)) || 1,
      medPop: median(pool.map(p => p.pop ?? p.pop2023)) || 1,
      medCentre: median(pool.map(p => p.centre_km ?? p.dist_kizilay_km)) || 5,
      resCount: resUnits.length,
    };
  }

  function walkBand(score) {
    if (score == null || !Number.isFinite(score)) return null;
    if (score >= 80) return 'very_high';
    if (score >= 60) return 'high';
    if (score >= 40) return 'mid';
    return 'low';
  }

  function densityBand(density, medDensity) {
    if (density == null || !Number.isFinite(density) || !medDensity) return null;
    const r = density / medDensity;
    if (r >= 2.0) return 'very_lively';
    if (r >= 1.25) return 'lively';
    if (r >= 0.65) return 'typical';
    return 'quiet';
  }

  function heatBand(heat) {
    if (heat == null || !Number.isFinite(heat)) return null;
    if (heat <= -0.8) return 'cooler';
    if (heat >= 0.8) return 'warmer';
    return 'average';
  }

  function everydayProfile(slug, p, bench, hasRail = true) {
    const r = read(slug, p);
    if (!r) return [];
    const transit = (r.rail != null && hasRail)
      ? Math.round(0.65 * r.rail + 0.35 * (r.bus ?? r.rail))
      : (r.bus != null ? Math.round(r.bus) : null);
    let green = null;
    if (r.greenpc != null && Number.isFinite(r.greenpc)) {
      green = Math.round(clamp(Math.log10(Math.max(1, r.greenpc)) / Math.log10(80), 0.05, 1) * 100);
    } else if (r.green != null && Number.isFinite(r.green)) {
      green = Math.round(clamp(r.green / 30, 0.05, 1) * 100);
    }
    let calm = null;
    if (r.density != null && bench?.medDensity) {
      const lo = Math.log10(Math.max(80, bench.medDensity * 0.2));
      const hi = Math.log10(Math.max(5000, bench.medDensity * 4.5));
      const cur = Math.log10(Math.max(80, r.density));
      calm = Math.round(clamp(1 - (cur - lo) / Math.max(0.5, hi - lo), 0.06, 0.96) * 100);
    }
    return [
      { id: 'walk', key: 'discover.axis.walk', value: r.walk != null ? Math.round(r.walk) : null, typical: 50 },
      { id: 'transit', key: 'discover.axis.transit', value: transit, typical: null },
      { id: 'everyday', key: 'discover.axis.everyday', value: r.ess != null ? Math.round(r.ess) : null, typical: null },
      { id: 'green', key: 'discover.axis.green', value: green, typical: null },
      { id: 'calm', key: 'discover.axis.calm', value: calm, typical: 50 },
    ].filter(x => x.value != null);
  }

  function distinctiveTraits(slug, p, bench, cityMeta = {}, helpers = {}) {
    const r = read(slug, p);
    if (!r || !r.res) return [];
    const traits = [];
    const push = (salience, id, tone, labelKey, detailKey, params = {}) => {
      traits.push({ salience, id, tone, labelKey, detailKey, params });
    };

    if (r.walk != null) {
      if (r.walk >= 80) push(90 + (r.walk - 80) * 0.4, 'walk_hi', 'pos', 'discover.trait.walk_hi', 'discover.trait.walk_hi_d', { pctRaw: Math.max(1, 100 - Math.round(r.walk)) });
      else if (r.walk <= 20) push(68 + (20 - r.walk) * 0.3, 'walk_lo', 'neu', 'discover.trait.walk_lo', 'discover.trait.walk_lo_d', { score: Math.round(r.walk) });
    }
    if (r.rail != null && cityMeta.rail !== false && slug !== 'shymkent') {
      if (r.rail >= 80) push(84 + (r.rail - 80) * 0.3, 'rail_hi', 'pos', 'discover.trait.rail_hi', 'discover.trait.rail_hi_d', { pctVal: Math.round(r.rail) });
    } else if (r.bus != null && r.bus >= 95) {
      push(66, 'bus_hi', 'pos', 'discover.trait.bus_hi', 'discover.trait.bus_hi_d', { pctVal: Math.round(r.bus) });
    }
    if (r.green != null && r.green >= 20) {
      push(78 + Math.min(20, r.green - 20) * 0.4, 'green_hi', 'pos', 'discover.trait.green_hi', 'discover.trait.green_hi_d', { pctVal: r.green });
    }
    if (r.heat != null) {
      if (r.heat <= -1.0) push(80 + Math.min(3, -r.heat) * 4, 'cool', 'pos', 'discover.trait.cool', 'discover.trait.cool_d', { heatAbs: Math.abs(r.heat) });
      else if (r.heat >= 1.2) push(74 + Math.min(3, r.heat) * 3, 'warm', 'warn', 'discover.trait.warm', 'discover.trait.warm_d', { heatAbs: r.heat });
    }
    if (r.density != null && bench?.medDensity) {
      const ratio = r.density / bench.medDensity;
      if (ratio >= 2.2) push(72 + Math.min(20, ratio * 3), 'lively_hi', 'acc', 'discover.trait.lively_hi', 'discover.trait.lively_hi_d', { density: r.density });
      else if (ratio <= 0.45) push(68 + Math.min(18, (1 / Math.max(0.1, ratio)) * 2), 'quiet_lo', 'neu', 'discover.trait.quiet_lo', 'discover.trait.quiet_lo_d', { density: r.density });
    }
    if (r.centre != null && r.centre <= 2.5) {
      push(70 + (2.5 - r.centre) * 4, 'central', 'acc', 'discover.trait.central', 'discover.trait.central_d', { centreVal: r.centre });
    }
    if (r.slope != null && r.slope >= 8) {
      push(64 + Math.min(12, r.slope - 8), 'hilly', 'neu', 'discover.trait.hilly', 'discover.trait.hilly_d', { slopeVal: r.slope });
    }

    if (r.local && Array.isArray(cityMeta.fields) && cityMeta.city_avg && typeof helpers.localLabel === 'function') {
      let best = null;
      for (const [k, rawLabel, fmt] of cityMeta.fields) {
        const val = r.local[k], avg = cityMeta.city_avg[k];
        if (val == null || avg == null || !Number.isFinite(val) || !Number.isFinite(avg)) continue;
        let diff = 0;
        if (fmt === 'pct') diff = Math.abs(val - avg);
        else if (fmt === 'age') diff = Math.abs(val - avg) * 2.5;
        if (diff >= 10 && (!best || diff > best.diff)) {
          best = { k, rawLabel, fmt, val, avg, diff, higher: val > avg };
        }
      }
      if (best) {
        push(76 + Math.min(16, best.diff * 0.35), 'local_' + best.k, 'acc',
          best.higher ? 'discover.trait.local_hi' : 'discover.trait.local_lo',
          best.higher ? 'discover.trait.local_hi_d' : 'discover.trait.local_lo_d',
          { label: helpers.localLabel(best.k, best.rawLabel), fmt: best.fmt, val: best.val, avg: best.avg });
      }
    }

    traits.sort((a, b) => b.salience - a.salience || a.id.localeCompare(b.id));
    return traits.slice(0, 4);
  }

  window.AtlasMetrics = {
    EVERY,
    read,
    lenses,
    lensForLayer,
    median,
    coreBenchmarks,
    walkBand,
    densityBand,
    heatBand,
    everydayProfile,
    distinctiveTraits,
  };
})();
