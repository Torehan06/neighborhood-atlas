// Shared by the Ankara and world profiles. Keep city-sized directories off the map's load path.
const Directory = (() => {
  const cache = new Map();
  const text = value => String(value).replace(/[&<>"']/g, c =>
    ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
  const link = (url, label) => /^https?:\/\//i.test(url)
    ? `<a href="${text(url)}" target="_blank" rel="noopener noreferrer">${label}</a>` : '';
  const website = url => url ? link(url, text(I18n.t('directory.website'))) : '';
  function wiki(tag) {
    const match = /^([a-z-]+):(.+)$/.exec(tag || '');
    return match ? link(`https://${match[1]}.wikipedia.org/wiki/${encodeURIComponent(match[2].replaceAll(' ','_'))}`, 'Wikipedia') : '';
  }
  function load(url) {
    if (!cache.has(url)) cache.set(url, fetch(url).then(r => {
      if (!r.ok) throw Error(r.status);
      return r.json();
    }).catch(e => { cache.delete(url); throw e; }));
    return cache.get(url);
  }
  const fold = s => s.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'').replaceAll('ı','i');
  const shops = {
    books: 'bookstores', video_games: 'video game stores', games: 'game stores',
    hobby: 'hobby stores', model: 'model shops', toys: 'toy stores', comics: 'comic book stores',
    anime: 'anime stores', collector: 'collectibles', trading_cards: 'trading cards',
    craft: 'craft stores', art_supplies: 'art supplies', fabric: 'fabric stores',
    wool: 'wool shops', yarn: 'yarn shops', music: 'music stores',
    musical_instrument: 'musical instruments', sheet_music: 'sheet music'
  };
  const labels = {...shops, townhall: 'town hall'};
  const aliases = {
    books: 'book stores bookshops', games: 'board games tabletop',
    nightclub: 'night club nightclubs club', townhall: 'townhall city hall',
    cinema: 'movie theater movie theatre', pharmacy: 'drugstore chemist',
    supermarket: 'grocery', fitness_centre: 'gym',
    place_of_worship: 'church mosque synagogue temple'
  };
  function placeTerms(type) {
    const category = type.replaceAll('_', ' ');
    const parts = [category];
    if (Object.hasOwn(labels, type)) parts.push(labels[type]);
    if (Object.hasOwn(shops, type) && type !== 'books') parts.push('hobby');
    if (Object.hasOwn(aliases, type)) parts.push(aliases[type]);
    return parts.join(' ');
  }
  const placeLabel = type => Object.hasOwn(labels, type) ? labels[type] : type.replaceAll('_',' ');
  function placeCard(accounts = [], wikidata = {}, websites = [], label = type => text(placeLabel(type))) {
    const sites = new Map(websites.map(([name,type,lat,lon,url]) =>
      [JSON.stringify([name,type,lat,lon]), url]));
    const tagged = new Map(accounts.map(([name,type,lat,lon,id]) =>
      [JSON.stringify([name,type,lat,lon]), id]));
    function social(name, type, lat, lon, item) {
      const handle = tagged.get(JSON.stringify([name,type,lat,lon])) || wikidata[item];
      return typeof handle === 'string' && /^[A-Za-z0-9_]{1,15}$/.test(handle)
        ? link('https://x.com/'+handle, 'Twitter/X · @'+handle) : '';
    }
    return ([name,type,lat,lon,article,item]) =>
      `<article><b>${text(name)}</b> · ${label(type)}<br>${link('https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(lat+','+lon),'Google Maps')} ${website(sites.get(JSON.stringify([name,type,lat,lon])))} ${wiki(article)} ${/^Q[1-9]\d*$/.test(item) ? link('https://www.wikidata.org/wiki/'+item,'Wikidata') : ''} ${social(name,type,lat,lon,item)}</article>`;
  }
  function places(box, rows, accounts = [], wikidata = {}, websites = []) {
    const card = placeCard(accounts, wikidata, websites);
    const counts = new Map();
    for (const [,type] of rows) counts.set(type, (counts.get(type) || 0) + 1);
    const types = [...counts.keys()].sort();
    const label = type => text(placeLabel(type));
    box.innerHTML = `<p class="mute">${I18n.esc(I18n.t('directory.named_places_inside_this_boundary_from'))} ${link('https://www.openstreetmap.org/copyright','OpenStreetMap contributors')} ${I18n.esc(I18n.t('directory.odbl_coverage_varies_and_can_differ_from'))}</p>`;
    if (!rows.length) {
      box.insertAdjacentHTML('beforeend',`<p>${I18n.esc(I18n.t('directory.no_named_places_matched_this_area'))}</p>`);
      return;
    }
    box.insertAdjacentHTML('beforeend', `<input type="search" aria-label="${I18n.esc(I18n.t('directory.search_places'))}" placeholder="${I18n.esc(I18n.t('directory.search_name_or_category'))}">
      <select aria-label="${I18n.esc(I18n.t('directory.place_category'))}"><option value="">${I18n.esc(I18n.t('directory.all_categories'))}</option>${types.map(t=>`<option value="${text(t)}">${label(t)} (${I18n.n(counts.get(t))})</option>`).join('')}</select>
      <p aria-live="polite"></p><div></div><button>${I18n.esc(I18n.t('directory.show_more'))}</button>`);
    const input = box.querySelector('input'), select = box.querySelector('select'), more = box.querySelector('button');
    let limit = 20;
    function render() {
      const query = fold(input.value.trim());
      const matches = rows.filter(([name,type]) => (!select.value || select.value === type) && fold(name+' '+placeTerms(type)).includes(query));
      box.querySelector('[aria-live]').textContent = I18n.t('directory.count',{shown:I18n.n(Math.min(matches.length,limit)),total:I18n.n(matches.length)});
      box.querySelector('div').innerHTML = matches.slice(0,limit).map(card).join('');
      more.hidden = limit >= matches.length;
    }
    input.oninput = select.onchange = () => { limit = 20; render(); };
    more.onclick = () => { limit += 20; render(); };
    render();
  }
  // Offices with a public address get a Google Maps search; the rosters carry no coordinates.
  const provinces = { ankara:'Ankara', istanbul:'İstanbul', izmir:'İzmir', bursa:'Bursa', adana:'Adana' };
  function officeQuery(role, party, area, district, slug) {
    const province = Object.hasOwn(provinces, slug) ? provinces[slug] : '';
    if (!province) return '';
    if (/^Muhtar/.test(role)) return `${area} Mahallesi Muhtarlığı, ${district}, ${province}`;
    if (/provincial governor/i.test(role)) return `${province} Valiliği`;
    if (/provincial party chair/i.test(role)) return `${party} ${province} İl Başkanlığı`;
    if (/district party chair/i.test(role)) return `${party} ${district} İlçe Başkanlığı, ${province}`;
    if (/suspended/i.test(role)) return '';
    if (/district mayor|Belediye Başkan/i.test(role)) return `${district} Belediyesi, ${province}`;
    return /^(acting metropolitan )?mayor$/i.test(role) ? `${province} Büyükşehir Belediyesi` : '';
  }
  function officials(box, data, seats, p, slug, profiles = {}, sites = {}) {
    function profilesFor(name, article, role, source) {
      if (!name || name === 'Vacant') return '';
      article ||= profiles.articles?.[slug]?.[name];
      article = profiles.redirects?.[article] || article;
      const handle = profiles.accounts?.[article]?.[0] || profiles.local?.[slug]?.[name];
      const query = encodeURIComponent(name);
      const language = profiles.languages?.[slug] || 'en';
      const biography = wiki(article) || link(
        `https://${language}.wikipedia.org/wiki/Special:Search?search=${query}`, 'Wikipedia · '+text(I18n.t('directory.profile_search')));
      const office = profiles.offices?.[article] || profiles.localOffices?.[slug]?.[name]
        || (data.city?.some(p => p.name === name && p.role === role) && profiles.institutions?.[slug]?.[role]);
      const hasHandle = /^[a-zA-Z0-9_]{1,15}$/.test(handle || '');
      const hasOffice = /^[a-zA-Z0-9_]{1,15}$/.test(office || '');
      const accountLink = (id, label) => link('https://x.com/'+id,
        'Twitter/X · '+(label ? text(I18n.t(label))+' · ' : '')+'@'+text(id));
      const social = hasHandle && (!hasOffice || office.toLowerCase() !== handle.toLowerCase())
        ? accountLink(handle, hasOffice ? 'directory.profile_individual' : '')
        : '';
      const urls = (sites[article] || []).filter(url => url !== source);
      const homepages = urls.map(url => urls.length > 1
        ? link(url, text(new URL(url).hostname)) : website(url));
      return [biography, ...homepages, social, hasOffice ? accountLink(office, 'directory.profile_office') : '']
        .filter(Boolean).join(' · ');
    }
    const sep = s => s ? ' · ' + s : '';
    const group = p.district || p.group;
    const people = [...(data.units?.[p.id] || []), ...(data.city || []), ...(seats.city || []), ...(data.groups?.[group] || [])];
    const matches = seats.units?.[p.id] || [];
    const maps = (role, party) => {
      const query = officeQuery(role, party, p.name || p.mahalle, group, slug);
      return query ? link('https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(query),'Google Maps') : '';
    };
    const card = ({role,name,party,position,party_switch,kayyum,url,wiki:article}) =>
      `<article><span class="mute">${text(role)}</span><br><b>${text(name === 'Vacant' ? I18n.t('directory.vacant') : name || I18n.t('terms.unknown'))}</b>${party?' · '+text(party):''}
      ${position?`<div class="mute">${text(position)}</div>`:''}
      ${party_switch?`<div class="mute">${I18n.esc(I18n.t('directory.party_switch'))} ${text(party_switch)}</div>`:''}
      ${kayyum?`<div class="mute">${I18n.esc(I18n.t('directory.previous_role'))} ${text(kayyum.previous_role)}</div><div class="mute">${I18n.esc(I18n.t('directory.elected_mayor_suspended'))} <b>${text(kayyum.elected_mayor)}</b> · ${text(kayyum.elected_party)}${kayyum.elected_party_switch?' ('+text(kayyum.elected_party_switch)+')':''}${sep(profilesFor(kayyum.elected_mayor,kayyum.elected_wiki))}</div>`:''}
      <div>${link(url,I18n.t('directory.source'))} ${maps(role,party)} ${profilesFor(name,article,role,url)}</div></article>`;
    box.innerHTML = `<p class="mute">${I18n.esc(I18n.t('directory.december_2026_snapshot_partial_coverage_'))}</p>`;
    if (!people.length && !matches.length) box.insertAdjacentHTML('beforeend',`<p>${I18n.esc(I18n.t('directory.no_representatives_matched_this_area'))}</p>`);
    if (people.length + matches.length > 3) {
      box.insertAdjacentHTML('beforeend', `<input type="search" aria-label="${I18n.esc(I18n.t('directory.search_representatives'))}" placeholder="${I18n.esc(I18n.t('directory.name_office_or_party'))}"><output aria-live="polite"></output>`);
      const input = box.querySelector('input'), previous = new Set();
      input.oninput = () => {
        const query = fold(input.value.trim());
        let shown = 0;
        for (const item of box.querySelectorAll('article')) {
          item.hidden = !fold(item.textContent).includes(query);
          if (!item.hidden) shown++;
        }
        for (const group of box.querySelectorAll('details')) {
          if (!input.dataset.active && group.open) previous.add(group);
          group.hidden = !group.querySelector('article:not([hidden])');
          group.open = query ? !group.hidden : previous.has(group);
        }
        if (!query) previous.clear();
        input.dataset.active = query;
        box.querySelector('output').textContent = query ? I18n.t('directory.matches',{count:I18n.n(shown)}) : '';
      };
    }
    const groups = new Map();
    for (const person of people) {
      const role = person.role.split(' · ');
      const title = role[1] === 'Metropolitan council' && !role[2]?.startsWith('Belediye Başkan')
        ? role.slice(0,2).join(' · ') : person.role;
      if (!groups.has(title)) groups.set(title, []);
      groups.get(title).push(person);
    }
    for (const [title, members] of groups) {
      const cards = members.map(card).join('');
      box.insertAdjacentHTML('beforeend', members.length > 3
        ? `<details${/party (chair|leader|secretary|co-spokesperson)/i.test(title) ? ' open' : ''}><summary>${text(title)} · ${I18n.n(members.length)}</summary>${cards}</details>` : cards);
    }
    if (matches.length) {
      box.insertAdjacentHTML('beforeend',`<p>${I18n.esc(I18n.t('directory.districts_by_approximate_area_overlap_sm'))}</p>`);
      const renderSeat = ([seat, share]) => card({...seats.seats[seat],
        role:`${seat} · ${share < 0.01 ? '<0.01' : share}%`});
      box.insertAdjacentHTML('beforeend', matches.filter(([,share])=>share>=1).map(renderSeat).join(''));
      const small = matches.filter(([,share])=>share<1);
      if (small.length) box.insertAdjacentHTML('beforeend',
        `<details><summary>${I18n.esc(I18n.t('directory.possible_overlaps_below_1'))} ${I18n.n(small.length)}</summary>${small.map(renderSeat).join('')}</details>`);
    }
    box.insertAdjacentHTML('beforeend', (data.sources || []).map(([name,url])=>link(url,text(name))).join(' · '));
  }
  function sectionArchive(box, archive, uid) {
    const district = uid.slice(5,7), current = Number(uid.slice(7));
    box.innerHTML = `<p>${I18n.esc(I18n.t('directory.original_results_for_district'))} ${text(district)}. ${text(I18n.t('controls.section'))}</p>
      <label>${I18n.esc(I18n.t('directory.election'))}<select aria-label="${I18n.esc(I18n.t('directory.historical_election'))}">${Object.keys(archive).map(name=>`<option>${text(name)}</option>`).join('')}</select></label>
      <label>${I18n.esc(I18n.t('directory.historical_section'))}<select aria-label="${I18n.esc(I18n.t('directory.historical_section'))}"></select></label>
      <div aria-live="polite"></div>`;
    const [election, section] = box.querySelectorAll('select');
    const result = box.querySelector('div');
    function render() {
      const {url, sections} = archive[election.value];
      const row = sections[section.value];
      if (!row) {
        result.innerHTML = `<p>${I18n.esc(I18n.t('directory.no_return_for_the_current_section_code_c'))}</p>`;
        return;
      }
      const [registered, cast, valid, parties] = row;
      const blank = valid - Object.values(parties).reduce((a,b)=>a+b,0);
      const share = (count, total) => total && count<=total ? I18n.pct(100*count/total,2) : '–';
      const warning = cast>registered || election.value.includes('partial source')
        ? `<p>${I18n.esc(I18n.t('directory.source_warning_incomplete_or_inconsisten'))}</p>` : '';
      const votes = [...Object.entries(parties), [I18n.t('directory.blank_or_unallocated'),blank]];
      result.innerHTML = `${warning}<p><b>${I18n.esc(I18n.t('directory.section'))} ${district}-${section.value.padStart(3,'0')}</b> · ${link(url,I18n.t('directory.municipal_source'))}</p>
        <p>${registered.toLocaleString(I18n.lang)} ${I18n.esc(I18n.t('directory.registered'))} ${cast.toLocaleString(I18n.lang)} ${I18n.esc(I18n.t('directory.cast'))} ${share(cast, registered)} ${I18n.esc(I18n.t('directory.turnout'))}<br>
        ${valid.toLocaleString(I18n.lang)} ${I18n.esc(I18n.t('directory.valid'))} ${(cast-valid).toLocaleString(I18n.lang)} ${I18n.esc(I18n.t('directory.invalid'))}</p>
        <table><thead><tr><th>${I18n.esc(I18n.t('directory.list'))}</th><th>${I18n.esc(I18n.t('directory.votes'))}</th><th>${I18n.esc(I18n.t('directory.valid_share'))}</th></tr></thead><tbody>
        ${votes.map(([name,count])=>`<tr><td>${text(name)}</td><td>${count.toLocaleString(I18n.lang)}</td><td>${share(count,valid)}</td></tr>`).join('')}</tbody></table>`;
    }
    election.onchange = () => {
      const previous = section.value || String(current);
      const ids = Object.keys(archive[election.value].sections);
      section.innerHTML = `<option value="">${I18n.esc(I18n.t('directory.select_a_section'))}</option>`+ids.map(n=>
        `<option value="${n}">${district}-${n.padStart(3,'0')}${Number(n)===current?' · current code':''}</option>`).join('');
      section.value = ids.includes(previous) ? previous : '';
      render();
    };
    section.onchange = render;
    election.onchange();
  }
  const DISTRICT_ARCHIVE = () => ({
    ankara: I18n.t('directory.historical_district_elections_1991_2007'),
    istanbul: I18n.t('directory.historical_district_elections_1991_2007'),
    izmir: I18n.t('directory.historical_district_elections_1991_2007'),
    bursa: I18n.t('directory.historical_district_elections_1991_2007'),
    adana: I18n.t('directory.historical_district_elections_1991_2007'),
    tokyo: I18n.t('directory.ward_election_results_2000_2026'),
    osaka: I18n.t('directory.ward_election_results_2011_2026'),
    stockholm: I18n.t('directory.historical_municipal_elections_1991_2009'),
  });
  function districtArchive(box, data, group) {
    const src = link(data.source_url, text(data.source_name || I18n.t('directory.source')));
    box.innerHTML = `<p><b>${text(group || '')}</b> · ${text(data.scope || '')} ${src}</p>
      <p class="mute">${text(data.note || '')}</p>`;
    const own = data.districts?.[group] || {};
    // Districts created in 2008 have no returns of their own before then: show the districts that held their area.
    const parents = (data.predecessors?.[group] || []).filter(n => data.districts?.[n]);
    const sources = Object.keys(own).length ? [[group, own]] : parents.map(n => [n, data.districts[n]]);
    const sections = sources.map(([name, results]) => [name, (data.elections || []).filter(e => results[e.id]).slice().reverse(), results]).filter(([, items]) => items.length);
    if (!sections.length) {
      box.insertAdjacentHTML('beforeend', `<p>${I18n.esc(I18n.t('directory.no_district_level_records_matched_this_d'))}</p>`);
      return;
    }
    if (!Object.keys(own).length) {
      box.insertAdjacentHTML('beforeend', `<p class="small"><b>${I18n.esc(I18n.t('directory.predecessor_note', {parents: I18n.list(sections.map(([n]) => n))}))}</b></p>`);
    }
    for (const [name, items, results] of sections) {
      if (!Object.keys(own).length) box.insertAdjacentHTML('beforeend', `<h3>${text(name)}</h3>`);
      const years = new Map();
      for (const e of items) {
        if (!years.has(e.year)) years.set(e.year, []);
        years.get(e.year).push(e);
      }
      box.insertAdjacentHTML('beforeend', [...years].map(([year, list]) => `<h4>${text(year)}</h4>${list.map(e => {
        const [turnout, registered, shares] = results[e.id];
        const counts = data.counts?.[name]?.[e.id];
        const meta = [turnout == null ? '' : `${I18n.esc(I18n.t('atlas.layer.turnout'))} ${I18n.pct(turnout,1)}`, registered == null ? '' : `${registered.toLocaleString(I18n.lang)} ${I18n.esc(I18n.t('directory.registered_44'))}`, link(e.url, I18n.t('directory.source'))].filter(Boolean).join(' · ');
        return `<details><summary>${text(e.label)}</summary>
          ${meta ? `<p class="mute">${meta}</p>` : ''}
          ${resultTable(shares,counts)}</details>`;
      }).join('')}`).join(''));
    }
  }
  function resultTable(shares, counts) {
    if (counts) {
      const base = counts.listed ?? counts.valid;
      shares = Object.fromEntries(Object.entries(counts.votes).map(([k,v])=>[k,100*v/base]));
    }
    const choices = Object.entries(shares).sort((a,b) => b[1]-a[1]);
    let summary = '';
    if (counts) {
      const {votes,valid,cast,boxes,listed} = counts;
      const numbers = [[boxes,'ballot boxes'],[cast,'cast'],[valid,'valid'],[listed,'listed votes'],[cast == null ? null : cast-valid,'invalid or blank']];
      summary = '<p>'+numbers.filter(([n])=>n != null && n>=0).map(([n,label])=>n.toLocaleString(I18n.lang)+' '+label).join(' · ')+'</p>';
      if (Object.values(votes).reduce((a,b)=>a+b,0)!==(listed ?? valid) || (cast!=null && cast<valid)) {
        summary += `<p>${I18n.esc(I18n.t('directory.source_warning_reported_vote_counts_do_n'))}</p>`;
      }
    }
    return summary + `<table><thead><tr><th>${I18n.esc(I18n.t('directory.choice'))}</th>`+(counts?`<th>${I18n.esc(I18n.t('directory.votes'))}</th>`:'')+`<th>${I18n.esc(I18n.t('directory.share'))}</th></tr></thead><tbody>`+
      choices.map(([name,v])=>`<tr><td>${text(name)}</td>${counts?'<td>'+counts.votes[name].toLocaleString(I18n.lang)+'</td>':''}<td>${I18n.pct(v,counts?2:1)}</td></tr>`).join('')+
      '</tbody></table>';
  }
  const cityNames = {
    boston:'Boston', chicago:'Chicago', losangeles:'Los Angeles', newyork:'New York City',
    philadelphia:'Philadelphia', sanfrancisco:'San Francisco', washington:'Washington, D.C.',
    london:'London', amsterdam:'Amsterdam', berlin:'Berlin', paris:'Paris', milan:'Milan',
    toronto:'Toronto', sydney:'Sydney', melbourne:'Melbourne', mexicocity:'Mexico City',
    tokyo:'Tokyo', osaka:'Osaka', astana:'Astana', almaty:'Almaty', shymkent:'Shymkent',
    madrid:'Madrid', barcelona:'Barcelona',
  };
  const cityNotes = () => ({
    boston:I18n.t('directory.massachusetts_election_statistics_shares'),
    chicago:I18n.t('directory.official_citywide_mayoral_returns_1991_2'),
    losangeles:I18n.t('directory.official_citywide_mayoral_returns_1993_2'),
    newyork:I18n.t('directory.official_citywide_mayoral_1993_2013_and_'),
    philadelphia:I18n.t('directory.official_citywide_mayoral_1991_2011_and_'),
    sanfrancisco:I18n.t('directory.official_citywide_mayoral_1991_2019_and_'),
    washington:I18n.t('directory.official_district_of_columbia_mayoral_19'),
    london:I18n.t('directory.greater_london_regional_totals_covering_'),
    amsterdam:I18n.t('directory.dutch_electoral_council_kiesraad_municip'),
    berlin:I18n.t('directory.berlin_state_level_historical_election_a'),
    paris:I18n.t('directory.paris_citywide_totals_covering_the_1992_'),
    milan:I18n.t('directory.comune_di_milano_mayoral_election_totals'),
    toronto:I18n.t('directory.metropolitan_and_amalgamated_city_of_tor'),
    sydney:I18n.t('directory.new_south_wales_house_of_representatives'),
    melbourne:I18n.t('directory.victoria_house_of_representatives_first_'),
    mexicocity:I18n.t('directory.federal_district_head_of_government_jefe'),
    tokyo:I18n.t('directory.tokyo_gubernatorial_totals_for_1991_1999'),
    osaka:I18n.t('directory.osaka_mayoral_1991_2007_and_osaka_prefec'),
  });
  function cityArchive(box, events, slug) {
    const note = cityNotes()[slug] || I18n.t('directory.election_commission_returns_shares_use_t');
    box.innerHTML = `<p>${cityNames[slug]} ${I18n.esc(I18n.t('directory.citywide_totals_these_figures_cover_the_'))} ${note}</p>`+
      `<label>${I18n.esc(I18n.t('directory.election'))}<select aria-label="${I18n.esc(I18n.t('directory.citywide_election'))}">`+events.map((e,i)=>`<option value="${i}">${text(e.label)}</option>`).reverse().join('')+'</select></label><div aria-live="polite"></div>';
    const select = box.querySelector('select');
    select.onchange = () => {
      const event = events[select.value];
      const shares = Object.fromEntries(Object.entries(event.votes).map(([key,n])=>[key,n*100/(event.listed ?? event.valid)]));
      box.querySelector('div').innerHTML = link(event.url,I18n.t('directory.official_results'))+resultTable(shares,event);
    };
    select.onchange();
  }
  document.addEventListener('input', event => {
    if (!event.target.matches('.directory [data-contest-search]')) return;
    const parent = event.target.closest('details');
    const query = fold(event.target.value.trim());
    let count = 0;
    for (const year of parent.querySelectorAll('[data-election-year]')) {
      let found = false;
      for (const race of year.querySelectorAll('details')) {
        race.hidden = !fold(race.textContent).includes(query);
        if (!race.hidden) { found = true; count++; }
      }
      year.hidden = !found;
    }
    parent.querySelector('output').textContent = I18n.t('directory.matches',{count:I18n.n(count)});
  });
  function mount(root, slug, p) {
    const section = document.createElement('div');
    section.className = 'directory small';
    // The Advanced profile puts the panels after its key figures; Discover passes an empty box.
    const anchor = root.querySelector('.kpis');
    if (anchor) anchor.after(section); else root.append(section);
    function panel(title, open) {
      const d = document.createElement('details');
      d.innerHTML = `<summary>${text(title)}</summary><div>${I18n.esc(I18n.t('directory.loading'))}</div>`;
      section.append(d);
      d.ontoggle = async () => {
        if (!d.open) return;
        const body = d.querySelector('div');
        try { await open(body); d.ontoggle = null; }
        catch { body.textContent = I18n.t('directory.could_not_load_this_directory_reopen_to_'); }
      };
    }
    panel(I18n.t('directory.representatives_party_chairs'), async box => {
      const [rosters, profiles, sites] = await Promise.all([
        load('../officials.json'), load('../profiles.json').catch(() => ({})),
        load('../official-sites.json').catch(() => ({}))
      ]);
      const data = rosters[slug] || {};
      officials(box, data, data.seats ? await load('../'+slug+'/seats.json') : {}, p, slug, profiles, sites);
    });
    if (slug==='barcelona' || slug==='madrid') {
      panel(I18n.t('directory.historical_election_returns_by_section'), async box =>
        sectionArchive(box, await load('archive/'+p.id.slice(5,7)+'.json'), p.id));
    }
    if (cityNames[slug]) {
      panel(I18n.t('directory.citywide_elections'), async box => cityArchive(box, await load('city_elections.json'), slug));
    }
    if (DISTRICT_ARCHIVE()[slug]) {
      panel(DISTRICT_ARCHIVE()[slug], async box =>
        districtArchive(box, await load('district_elections.json'), p.district || p.group));
    }
    panel(I18n.t('directory.places_maps'), async box => {
      const [listings, accounts, handles, websites] = await Promise.all([
        load('../'+slug+'/places.json'), load('../place-accounts.json').catch(() => ({})),
        load('../place-wikidata.json').catch(() => ({})), load('../'+slug+'/websites.json').catch(() => ({}))
      ]);
      places(box, listings[p.id] || [], accounts[slug]?.[p.id], handles, websites[p.id]);
    });
  }
  function history(el, id) {
    const results = el?.m?.[id] || {};
    const races = (el?.elections || []).filter(e=>results[e.id]).reverse();
    if (!races.length) return `<p class="small mute">${I18n.esc(I18n.t('directory.no_neighborhood_level_results_matched_fr'))}</p>`;
    const years = new Map();
    for (const race of races) {
      const year = race.date ? Math.floor(race.date) : race.label.match(/\b(?:19|20)\d{2}\b/)?.[0];
      if (!years.has(year)) years.set(year, []);
      years.get(year).push(race);
    }
    return `<div class="directory small"><details><summary>${I18n.esc(I18n.t('directory.detailed_results'))} ${I18n.n(races.length)} ${I18n.esc(I18n.t('directory.contests'))}</summary>
      <p class="mute">${I18n.esc(I18n.t('directory.earliest_match'))} ${text([...years.keys()].at(-1))}. ${text(I18n.t('controls.coverage'))} ${el.source?.startsWith('Results split')?text(I18n.t('controls.split')):''}</p>
      <input data-contest-search type="search" placeholder="${I18n.esc(I18n.t('directory.year_contest_or_choice'))}" aria-label="${I18n.esc(I18n.t('directory.search_election_results'))}"><output aria-live="polite"></output>
      ${[...years].map(([year,items])=>`<div data-election-year><h4>${text(year)}</h4>${items.map(e=>{
        const [turnout,registered,shares] = results[e.id];
        const counts = el.counts?.[id]?.[e.id];
        return `<details><summary>${text(e.label)}</summary>
          ${turnout==null?'':text(I18n.t('directory.turnout'))+' '+I18n.pct(turnout,1)+' '}${registered==null?'':' · '+registered.toLocaleString(I18n.lang)+' '+text(I18n.t('directory.registered_44'))}
          ${resultTable(shares,counts)}</details>`;
      }).join('')}</div>`).join('')}</details></div>`;
  }
  return {mount, history, placeCard, placeLabel, placeTerms, fold};
})();
