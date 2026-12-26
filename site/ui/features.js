/* Feature hooks: stamps data-feature="<id>" (space separated when one element serves several) on the page element
   that renders each capability-manifest feature, so the parity test (pipeline/visual/parity.mjs) can check that a
   feature the manifest calls available really renders. One table, one page for every city. Attributes only: no layout or visual effect. */
(() => {
  const opt = v => `#layer option[value="${v}"]`;
  const any = (...v) => v.map(opt).join(',');
  const TABLE = {
    density: opt('density'), walkability: opt('walk'), amenities: opt('every'), street_connectivity: opt('inter'), walk_reach: opt('reach_food'), walk_scores: opt('errands'),
    green_space: opt('green'), building_cover: opt('cover'), footprints: opt('fp'), transit_access: opt('bus'),
    centre_distance: opt('centre'), heat: opt('heat'), terrain: opt('slope'), skyline: opt('height'), floors: any('floors', 'fl'),
    building_age: [opt('era'), '#layer option[value^="l_built_"]'].join(','), earthquake_code: opt('pre07'), hazards: opt('flood'),
    census: ['#layer option[value^="l_"]', opt('mix')].join(','), age: ['l_median_age', 'l_mean_age', 'l_p65', 'medage'].map(opt).join(','),
    income: ['l_income', 'l_income_hh', 'l_high_income', 'l_low_income', 'l_rich', 'ses'].map(opt).join(','),
    housing_tenure: ['l_owner', 'l_renter', 'l_private_rent', 'l_social_rent'].map(opt).join(','), rent: any('l_rent', 'rent'),
    archetypes: opt('arch'), archetypes_v2: opt('arch2'), change_flipped: opt('chg_flip'), change_grew: opt('chg_grew'), change_densified: opt('chg_dens'), commute: opt('commute'), priorities_match: '.tabs [data-tab=match]',
    similar_places: '#profile .sim', rail: '#trail', rail_q: '#trail', station_catchments: '#stl',
    elections: opt('vote'), election_turnout: opt('turnout'), contests: opt('vote'), political_history: '#contests',
    twins: '#twins-det', reach: '.tabs [data-tab=reach]', transit_reach_link: '#profile .tr-link', centre_travel_time: opt('tt_centre'), where_live: '.tabs [data-tab=where], .tabs [data-tab=match]', places: 'a.finder-link',
  };
  function stamp() {
    for (const [id, sel] of Object.entries(TABLE)) {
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
  window.AtlasFeatures = { stamp, TABLE };
})();
