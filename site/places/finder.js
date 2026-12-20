'use strict';
(async () => {
  const I = I18n, $ = id => document.getElementById(id);
  const track = (name, params) => window.AtlasBoot?.analytics?.track?.(name, params);
  const {fold, placeCard, placeLabel, placeTerms} = Directory;
  const city = $('city'), type = $('type'), district = $('district'), area = $('area'), q = $('q');
  const params = new URLSearchParams(location.search);
  const json = async url => {
    const response = await fetch(url, {cache: 'no-cache'});
    if (!response.ok) throw Error(response.statusText || response.status);
    return response.json();
  };
  const [{cities}, counts] = await Promise.all([
    json('../cities.json'), json('counts.json'), I.load(['common','cities','home','atlas','directory'])
  ]);
  I.apply();
  addEventListener('atlas-lang', () => location.reload());
  const compare = I.collator().compare;
  const cityName = c => I.has('city.'+c.slug) ? I.t('city.'+c.slug) : c.name;
  const translated = {place_of_worship:'worship', cafe:'cafe', pharmacy:'pharmacy',
    school:'school', library:'library', cinema:'cinema', theatre:'theatre'};
  const label = t => translated[t] ? I.t('atlas.amen.'+translated[t]) :
    placeLabel(t).replace(/^./,c => c.toUpperCase());
  const categories = [...new Set(Object.values(counts).flatMap(Object.keys))]
    .sort((a,b) => compare(label(a),label(b)));
  function options(select, first, pairs, value) {
    select.replaceChildren(new Option(first,''));
    for (const [id,name] of pairs) select.add(new Option(name,id));
    select.value = value || '';
    if (select.selectedIndex < 0) select.selectedIndex = 0;
  }
  cities.sort((a,b) => compare(cityName(a),cityName(b)));
  options(city,I.t('atlas.header.all_cities'),cities.map(c => [c.slug,cityName(c)]),params.get('city'));
  options(type,I.t('directory.all_categories'),categories.map(t => [t,label(t)]),params.get('type'));
  q.value = params.get('q') || '';
  for (const t of ['place_of_worship','cafe','library','books','pharmacy','video_games','park']) {
    const button = document.createElement('button');
    button.textContent = label(t);
    button.value = t;
    button.onclick = () => {
      type.value = type.value === t ? '' : t;
      track('places_quick_category', { category: t, active: type.value === t });
      filter(true);
    };
    $('quick').append(button);
  }
  let generation = 0, rows = [], areas = {}, matches = [], shown = 0, ready = false;
  let map, pins;
  const all = I.t('atlas.cat.all');
  function areaOptions(value) {
    const list = Object.entries(areas).filter(([, [g]]) => !district.value || g === district.value)
      .map(([id,[g,name]]) => [id, district.value || g === name ? name : name+' · '+g])
      .sort((a,b) => compare(a[1],b[1]));
    options(area,all,list,value);
  }
  async function loadCity(initial = false) {
    const current = ++generation;
    ready = false;
    rows = matches = [];
    $('list').replaceChildren();
    $('cities').replaceChildren();
    $('areas').hidden = $('results').hidden = $('atlas').hidden = true;
    $('status').textContent = I.t('common.loading');
    const slug = city.value;
    $('prompt').textContent = I.t(slug ? 'directory.search_name_or_category' : 'home.search');
    if (!slug) {
      options(type,I.t('directory.all_categories'),categories.map(t => [t,label(t)]),type.value);
      ready = true;
      filter();
      return;
    }
    const base = '../'+slug+'/';
    const optional = url => json(url).catch(() => ({}));
    try {
      const [index, listings, sites, accounts, wiki] = await Promise.all([
        json(base+'place-areas.json'), json(base+'places.json'), optional(base+'websites.json'),
        optional('../place-accounts.json'), optional('../place-wikidata.json')
      ]);
      if (current !== generation) return;
      areas = index.areas;
      const groupKey = 'atlas.group.'+index.group;
      $('groupLabel').textContent = I.has(groupKey) ? I.t(groupKey) : index.group;
      $('unitLabel').textContent = I.has('cityunit.'+slug) ? I.t('cityunit.'+slug) : cities.find(c => c.slug === slug).unit;
      const groups = [...new Set(Object.values(areas).map(a => a[0]))].sort(compare);
      options(district,all,groups.map(g => [g,g]),initial && params.get('district'));
      district.parentElement.hidden = groups.length < 2;
      areaOptions(initial && params.get('area'));
      const terms = new Map(categories.map(t => [t,fold(placeTerms(t)+' '+label(t))]));
      for (const [id,items] of Object.entries(listings)) {
        const [group,name] = areas[id];
        const card = placeCard(accounts[slug]?.[id],wiki,sites[id],t => I.esc(label(t)));
        const locationText = fold(name+' '+group);
        for (const item of items) rows.push({id,group,item,card,
          search:fold(item[0])+' '+terms.get(item[1])+' '+locationText});
      }
      rows.sort((a,b) => compare(a.item[0],b.item[0]));
      $('atlas').href = base;
      $('atlas').textContent = city.selectedOptions[0].text;
      $('atlas').hidden = $('areas').hidden = false;
      ready = true;
      filter();
    } catch (e) {
      if (current === generation) $('status').textContent = I.t('common.error.load',{message:e.message});
    }
  }
  function trackFilter() {
    if (!ready) return;
    track('places_filter', {
      target_city: city.value || 'all',
      category: type.value || 'all',
      has_district: Boolean(district.value),
      has_area: Boolean(area.value),
      has_query: Boolean(q.value.trim()),
      result_count: city.value ? matches.length : $('cities').childElementCount,
    });
  }
  function filter(emit = false) {
    if (!ready) return;
    const slug = city.value, category = type.value;
    const url = new URL(location.href);
    for (const [key,value] of Object.entries({city:slug,type:category,q:q.value,
        district:slug && district.value,area:slug && area.value})) {
      if (value) url.searchParams.set(key,value);
      else url.searchParams.delete(key);
    }
    history.replaceState(null,'',url);
    for (const b of $('quick').children) b.setAttribute('aria-pressed',b.value === category);
    const words = fold(q.value.trim()).split(/\s+/);
    const hit = text => words.every(w => text.includes(w));
    if (!slug) {
      $('cities').replaceChildren();
      let total = 0;
      for (const c of cities) {
        const country = I.region(c.cc);
        if (!hit(fold([cityName(c),c.name,country,c.country,c.slug].join(' ')))) continue;
        const n = category ? counts[c.slug][category] || 0 : Object.values(counts[c.slug]).reduce((a,b)=>a+b,0);
        const link = document.createElement('a');
        const target = new URL(url);
        target.searchParams.delete('q');
        target.searchParams.set('city',c.slug);
        link.href = target;
        link.className = 'city';
        link.onclick = () => track('places_city_select', { target_city: c.slug, source: 'city_card' });
        const count = n ? '<span>'+I.n(n)+'</span>' : '';
        link.innerHTML = '<b>'+I.esc(cityName(c))+'</b>'+count+'<small>'+I.esc(country)+'</small>';
        if (!n) {
          const empty = document.createElement('small');
          empty.textContent = I.t('directory.no_named_places_matched_this_area');
          link.append(empty);
        }
        $('cities').append(link);
        total += n;
      }
      $('status').textContent = $('cities').childElementCount ?
        I.t('home.count.all',{n:$('cities').childElementCount})+' · '+I.n(total)+' '+I.t('directory.places') : I.t('home.none');
      if (emit) trackFilter();
      return;
    }
    const group = district.value, unit = area.value;
    const scoped = rows.filter(r => (!group || r.group === group) && (!unit || r.id === unit));
    const totals = new Map();
    for (const r of scoped) totals.set(r.item[1],(totals.get(r.item[1]) || 0)+1);
    for (const option of type.options) {
      if (!option.value) continue;
      const count = totals.get(option.value) || 0;
      option.text = label(option.value)+' ('+I.n(count)+')';
      option.hidden = !count && option.value !== category;
    }
    matches = scoped.filter(r => (!category || r.item[1] === category) && hit(r.search));
    shown = 0;
    $('list').replaceChildren();
    $('results').hidden = !matches.length;
    if (!matches.length) {
      $('status').textContent = I.t('directory.no_named_places_matched_this_area');
      if (emit) trackFilter();
      return;
    }
    more();
    drawMap();
    if (emit) trackFilter();
  }
  function profile(r) {
    const [group,name] = areas[r.id];
    return '<a href="../'+city.value+'/#'+encodeURIComponent(r.id)+'">'+I.esc(name === group ? name : name+' · '+group)+'</a>';
  }
  function more() {
    const end = Math.min(shown+30,matches.length);
    for (;shown<end;shown++) {
      const r = matches[shown], div = document.createElement('div');
      div.innerHTML = r.card(r.item)+'<div class="area">'+profile(r)+'</div>';
      if (window.L) {
        const button = document.createElement('button');
        button.textContent = I.t('atlas.explore.show_map');
        button.onclick = () => {
          track('places_show_on_map', { target_city: city.value, category: r.item[1] });
          $('map').scrollIntoView({block:'nearest'});
          map.setView(r.item.slice(2,4),17,{animate:false});
          popup(r);
        };
        div.lastElementChild.append(button);
      }
      $('list').append(div);
    }
    $('status').textContent = I.t('directory.count',{shown,total:matches.length});
    $('more').hidden = shown === matches.length;
  }
  function popup(r) {
    L.popup().setLatLng(r.item.slice(2,4)).setContent(r.card(r.item)+profile(r)).openOn(map);
  }
  // Group nearby results in screen-space cells so dense cities stay usable.
  function redraw() {
    pins.clearLayers();
    const cells = new Map(), bounds = map.getBounds().pad(0.1);
    for (const r of matches) {
      const point = r.item.slice(2,4);
      if (!bounds.contains(point)) continue;
      const p = map.project(point);
      const key = Math.floor(p.x/48)+','+Math.floor(p.y/48);
      if (!cells.has(key)) cells.set(key,[]);
      cells.get(key).push(r);
    }
    for (const cell of cells.values()) {
      const r = cell[0], point = r.item.slice(2,4);
      if (cell.length === 1) {
        L.circleMarker(point,{radius:7,weight:2,color:'#fff',fillColor:'#3342ae',fillOpacity:1})
          .bindTooltip(() => I.esc(r.item[0])).on('click',() => {
            track('places_map_pin_click', { target_city: city.value, category: r.item[1], is_cluster: false });
            popup(r);
          }).addTo(pins);
      } else {
        const box = L.latLngBounds(cell.map(v => v.item.slice(2,4)));
        const icon = L.divIcon({className:'cluster',html:I.n(cell.length),iconSize:[40,40]});
        L.marker(box.getCenter(),{icon}).on('click',() => {
          track('places_map_pin_click', { target_city: city.value, category: type.value || 'mixed', is_cluster: true });
          if (map.getZoom() < 19) map.fitBounds(box,{maxZoom:19});
          else L.popup({maxHeight:240}).setLatLng(box.getCenter())
            .setContent(cell.map(v => v.card(v.item)+profile(v)).join('<hr>')).openOn(map);
        }).addTo(pins);
      }
    }
  }
  function drawMap() {
    if (!window.L || !matches.length) return;
    $('map').hidden = false;
    if (!map) {
      map = L.map('map',{scrollWheelZoom:false,maxZoom:19});
      L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{
        attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',maxZoom:19
      }).addTo(map);
      pins = L.layerGroup().addTo(map);
      map.on('moveend',redraw);
    }
    map.closePopup();
    map.invalidateSize();
    map.fitBounds(matches.map(r => r.item.slice(2,4)),{padding:[28,28],maxZoom:16,animate:false});
  }
  window.addEventListener('load',() => { if (ready && matches.length && !map && window.L) filter(); });
  city.onchange = () => {
    track('places_city_select', { target_city: city.value || 'all', source: 'dropdown' });
    q.value = '';
    loadCity();
  };
  district.onchange = () => { areaOptions(); filter(true); };
  area.onchange = type.onchange = () => filter(true);
  let timer, qTrackTimer;
  q.oninput = () => {
    clearTimeout(timer); timer = setTimeout(filter,140);
    clearTimeout(qTrackTimer); qTrackTimer = setTimeout(trackFilter,800);
  };
  $('more').onclick = () => {
    more();
    track('places_load_more', { target_city: city.value, category: type.value || 'all', shown_count: shown, total_count: matches.length });
  };
  $('clear').onclick = () => {
    track('places_clear_filters', { target_city: city.value });
    q.value = type.value = district.value = '';
    areaOptions();
    filter();
  };
  await loadCity(true);
})().catch(e => {
  document.getElementById('status').textContent = I18n.t('common.error.load',{message:e.message});
});
