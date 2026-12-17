/* Feature hooks: stamps data-feature="<id>" (space separated when one element serves several) on the page element
   that renders each capability-manifest feature, so the parity test (pipeline/visual/parity.mjs) can check that a
   feature the manifest calls available really renders. One table, two page flavours (core = generic city page,
   rich = the Ankara-grade page). Attributes only: no layout or visual effect. */
(() => {
  const opt = v => `#layer option[value="${v}"]`;
  const CORE = {
    density: opt('density'), walkability: opt('walk'), amenities: opt('every'), street_connectivity: opt('inter'),
    green_space: opt('green'), building_cover: opt('cover'), footprints: opt('fp'), transit_access: opt('bus'),
    centre_distance: opt('centre'), heat: opt('heat'), terrain: opt('slope'), skyline: opt('height'), floors: opt('floors'),
    census: '#layer option[value^="l_"]', age: ['l_median_age', 'l_mean_age', 'l_p65'].map(opt).join(','),
    income: ['l_income', 'l_income_hh', 'l_high_income', 'l_low_income', 'l_rich'].map(opt).join(','),
    housing_tenure: ['l_owner', 'l_renter', 'l_private_rent', 'l_social_rent'].map(opt).join(','), rent: opt('l_rent'),
    similar_places: '#profile .sim', rail: '#trail', rail_q: '#trail', elections: opt('vote'), election_turnout: opt('turnout'),
    contests: opt('vote'), political_history: '#contests', twins: '#twins-det', places: 'a.finder-link',
  };
  const RICH = {
    density: opt('density'), walkability: opt('walkscore'), amenities: opt('poi'), street_connectivity: opt('inter'),
    green_space: opt('greenpct'), building_cover: opt('cover'), footprints: opt('fp'), transit_access: opt('resrail'),
    heat: opt('heat'), terrain: opt('slope'), floors: opt('fl'), building_age: opt('era'), earthquake_code: opt('pre07'),
    hazards: opt('flood'), census: opt('mix'), age: opt('medage'), income: opt('ses'), rent: opt('rent'),
    archetypes: opt('arch'), commute: opt('commute'), priorities_match: '.tabs [data-tab=match]',
    similar_places: '#simlist', rail: '#trail', elections: opt('cb23'), election_turnout: opt('turn'), contests: opt('erd'),
    political_history: '#polhist', places: 'a.finder-link', station_catchments: '#stl',
  };
  function stamp() {
    const table = document.querySelector('#match') ? RICH : CORE;
    for (const [id, sel] of Object.entries(table)) {
      const el = document.querySelector(sel);
      if (!el) continue;
      const cur = (el.getAttribute('data-feature') || '').split(' ').filter(Boolean);
      if (!cur.includes(id)) el.setAttribute('data-feature', cur.concat(id).join(' '));
    }
  }
  let t = 0;
  const later = () => { clearTimeout(t); t = setTimeout(stamp, 50); };
  new MutationObserver(later).observe(document.documentElement, { childList: true, subtree: true });
  document.addEventListener('DOMContentLoaded', later);
  window.AtlasFeatures = { stamp, CORE, RICH };
})();
