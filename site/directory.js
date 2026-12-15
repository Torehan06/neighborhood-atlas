// Shared by the Ankara and world profiles. Keep city-sized directories off the map's load path.
const Directory = (() => {
  const cache = new Map();
  const text = value => String(value).replace(/[&<>"']/g, c =>
    ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
  const link = (url, label) => /^https?:\/\//i.test(url)
    ? `<a href="${text(url)}" target="_blank" rel="noopener noreferrer">${label}</a>` : '';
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
  function places(box, rows) {
    const counts = new Map();
    for (const [,type] of rows) counts.set(type, (counts.get(type) || 0) + 1);
    const types = [...counts.keys()].sort();
    const label = type => text(type.replaceAll('_',' '));
    box.innerHTML = `<p class="mute">Named places inside this boundary from © ${link('https://www.openstreetmap.org/copyright','OpenStreetMap contributors')} (ODbL). Coverage varies and can differ from amenity counts.</p>`;
    if (!rows.length) {
      box.insertAdjacentHTML('beforeend','<p>No named places matched this area.</p>');
      return;
    }
    box.insertAdjacentHTML('beforeend', `<input type="search" aria-label="Search places" placeholder="Search name or category">
      <select aria-label="Place category"><option value="">All categories</option>${types.map(t=>`<option value="${text(t)}">${label(t)} (${counts.get(t)})</option>`).join('')}</select>
      <p aria-live="polite"></p><div></div><button>Show more</button>`);
    const input = box.querySelector('input'), select = box.querySelector('select'), more = box.querySelector('button');
    let limit = 20;
    function render() {
      const query = fold(input.value.trim());
      const matches = rows.filter(([name,type]) => (!select.value || select.value === type) && fold(name+' '+type.replaceAll('_',' ')).includes(query));
      box.querySelector('[aria-live]').textContent = `Showing ${Math.min(matches.length,limit)} of ${matches.length} places`;
      box.querySelector('div').innerHTML = matches.slice(0,limit).map(([name,type,lat,lon,article,item]) =>
        `<article><b>${text(name)}</b> · ${label(type)}<br>${link('https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(lat+','+lon),'Google Maps')} ${wiki(article)} ${/^Q[1-9]\d*$/.test(item) ? link('https://www.wikidata.org/wiki/'+item,'Wikidata') : ''}</article>`).join('');
      more.hidden = limit >= matches.length;
    }
    input.oninput = select.onchange = () => { limit = 20; render(); };
    more.onclick = () => { limit += 20; render(); };
    render();
  }
  function officials(box, data, seats, p) {
    const group = p.district || p.group;
    const people = [...(data.units?.[p.id] || []), ...(data.city || []), ...(seats.city || []), ...(data.groups?.[group] || [])];
    const matches = seats.units?.[p.id] || [];
    const card = ({role,name,party,position,party_switch,kayyum,url,wiki:article}) =>
      `<article><span class="mute">${text(role)}</span><br><b>${text(name || 'Member unavailable')}</b>${party?' · '+text(party):''}
      ${position?`<div class="mute">${text(position)}</div>`:''}
      ${party_switch?`<div class="mute">Party switch: ${text(party_switch)}</div>`:''}
      ${kayyum?`<div class="mute">Previous role: ${text(kayyum.previous_role)}</div><div class="mute">Elected mayor (suspended): <b>${text(kayyum.elected_mayor)}</b> · ${text(kayyum.elected_party)}${kayyum.elected_party_switch?' ('+text(kayyum.elected_party_switch)+')':''}${kayyum.elected_wiki?' · '+wiki(kayyum.elected_wiki):''}</div>`:''}
      <div>${link(url,'Source')} ${wiki(article)}</div></article>`;
    box.innerHTML = '<p class="mute">December 2026 snapshot · Partial coverage. Offices, parties and local chairs without a verified match are omitted.</p>';
    if (!people.length && !matches.length) box.insertAdjacentHTML('beforeend','<p>No representatives matched this area.</p>');
    if (people.length + matches.length > 3) {
      box.insertAdjacentHTML('beforeend', '<input type="search" aria-label="Search representatives" placeholder="Name, office or party"><output aria-live="polite"></output>');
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
        box.querySelector('output').textContent = query ? shown+' matches' : '';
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
        ? `<details><summary>${text(title)} · ${members.length}</summary>${cards}</details>` : cards);
    }
    if (matches.length) {
      box.insertAdjacentHTML('beforeend','<p>Districts by approximate area overlap. Small overlaps may reflect boundary differences. Confirm your seat by address.</p>');
      const renderSeat = ([seat, share]) => card({...seats.seats[seat],
        role:`${seat} · ${share < 0.01 ? '<0.01' : share}%`});
      box.insertAdjacentHTML('beforeend', matches.filter(([,share])=>share>=1).map(renderSeat).join(''));
      const small = matches.filter(([,share])=>share<1);
      if (small.length) box.insertAdjacentHTML('beforeend',
        `<details><summary>Possible overlaps below 1% · ${small.length}</summary>${small.map(renderSeat).join('')}</details>`);
    }
    box.insertAdjacentHTML('beforeend', (data.sources || []).map(([name,url])=>link(url,text(name))).join(' · '));
  }
  function sectionArchive(box, archive, uid) {
    const district = uid.slice(5,7), current = Number(uid.slice(7));
    box.innerHTML = `<p>Original results for district ${text(district)}. Section numbers can be reused when boundaries change. A matching code alone does not establish the same territory or voters.</p>
      <label>Election<select aria-label="Historical election">${Object.keys(archive).map(name=>`<option>${text(name)}</option>`).join('')}</select></label>
      <label>Historical section<select aria-label="Historical section"></select></label>
      <div aria-live="polite"></div>`;
    const [election, section] = box.querySelectorAll('select');
    const result = box.querySelector('div');
    function render() {
      const {url, sections} = archive[election.value];
      const row = sections[section.value];
      if (!row) {
        result.innerHTML = '<p>No return for the current section code. Choose a historical section above.</p>';
        return;
      }
      const [registered, cast, valid, parties] = row;
      const blank = valid - Object.values(parties).reduce((a,b)=>a+b,0);
      const share = (count, total) => total && count<=total ? (100*count/total).toFixed(2)+'%' : '–';
      const warning = cast>registered || election.value.includes('partial source')
        ? '<p>Source warning · incomplete or inconsistent figures. Check the original table before comparing turnout.</p>' : '';
      const votes = [...Object.entries(parties), ['Blank or unallocated',blank]];
      result.innerHTML = `${warning}<p><b>Section ${district}-${section.value.padStart(3,'0')}</b> · ${link(url,'Municipal source')}</p>
        <p>${registered.toLocaleString()} registered · ${cast.toLocaleString()} cast · ${share(cast, registered)} turnout<br>
        ${valid.toLocaleString()} valid · ${(cast-valid).toLocaleString()} invalid</p>
        <table><thead><tr><th>List</th><th>Votes</th><th>Valid share</th></tr></thead><tbody>
        ${votes.map(([name,count])=>`<tr><td>${text(name)}</td><td>${count.toLocaleString()}</td><td>${share(count,valid)}</td></tr>`).join('')}</tbody></table>`;
    }
    election.onchange = () => {
      const previous = section.value || String(current);
      const ids = Object.keys(archive[election.value].sections);
      section.innerHTML = '<option value="">Select a section</option>'+ids.map(n=>
        `<option value="${n}">${district}-${n.padStart(3,'0')}${Number(n)===current?' · current code':''}</option>`).join('');
      section.value = ids.includes(previous) ? previous : '';
      render();
    };
    section.onchange = render;
    election.onchange();
  }
  const DISTRICT_ARCHIVE = {
    ankara: 'Historical district elections (1991–2007)',
    istanbul: 'Historical district elections (1991–2007)',
    izmir: 'Historical district elections (1991–2007)',
    bursa: 'Historical district elections (1991–2007)',
    adana: 'Historical district elections (1991–2007)',
    tokyo: 'Ward election results (2000–2026)',
    osaka: 'Ward election results (2011–2026)',
    stockholm: 'Historical municipal elections (1991–2009)',
  };
  function districtArchive(box, data, group) {
    const src = link(data.source_url, text(data.source_name || 'Source'));
    box.innerHTML = `<p><b>${text(group || '')}</b> · ${text(data.scope || '')} ${src}</p>
      <p class="mute">${text(data.note || '')}</p>`;
    const results = data.districts?.[group] || {};
    const items = (data.elections || []).filter(e => results[e.id]).slice().reverse();
    if (!items.length) {
      box.insertAdjacentHTML('beforeend', '<p>No district-level records matched this district — districts formed after this archive window appear in the main election panel.</p>');
      return;
    }
    const years = new Map();
    for (const e of items) {
      if (!years.has(e.year)) years.set(e.year, []);
      years.get(e.year).push(e);
    }
    box.insertAdjacentHTML('beforeend', [...years].map(([year, list]) => `<h4>${text(year)}</h4>${list.map(e => {
      const [turnout, registered, shares] = results[e.id];
      const counts = data.counts?.[group]?.[e.id];
      const meta = [turnout == null ? '' : `Turnout ${turnout}%`, registered == null ? '' : `${registered.toLocaleString()} registered`, link(e.url, 'Source')].filter(Boolean).join(' · ');
      return `<details><summary>${text(e.label)}</summary>
        ${meta ? `<p class="mute">${meta}</p>` : ''}
        ${resultTable(shares,counts)}</details>`;
    }).join('')}`).join(''));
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
      summary = '<p>'+numbers.filter(([n])=>n != null && n>=0).map(([n,label])=>n.toLocaleString()+' '+label).join(' · ')+'</p>';
      if (Object.values(votes).reduce((a,b)=>a+b,0)!==(listed ?? valid) || (cast!=null && cast<valid)) {
        summary += '<p>Source warning · reported vote counts do not reconcile with the totals.</p>';
      }
    }
    return summary + '<table><thead><tr><th>Choice</th>'+(counts?'<th>Votes</th>':'')+'<th>Share</th></tr></thead><tbody>'+
      choices.map(([name,v])=>`<tr><td>${text(name)}</td>${counts?'<td>'+counts.votes[name].toLocaleString()+'</td>':''}<td>${v.toFixed(counts?2:1)}%</td></tr>`).join('')+
      '</tbody></table>';
  }
  const cityNames = {
    boston:'Boston', chicago:'Chicago', losangeles:'Los Angeles', newyork:'New York City',
    philadelphia:'Philadelphia', sanfrancisco:'San Francisco', washington:'Washington, D.C.',
    london:'London', amsterdam:'Amsterdam', berlin:'Berlin', paris:'Paris', milan:'Milan',
    toronto:'Toronto', sydney:'Sydney', melbourne:'Melbourne', mexicocity:'Mexico City',
    tokyo:'Tokyo', osaka:'Osaka', astana:'Astana', almaty:'Almaty', shymkent:'Shymkent',
  };
  const cityNotes = {
    boston:'Massachusetts Election Statistics. Shares exclude blanks.',
    chicago:'Official citywide mayoral returns (1991–2023).',
    losangeles:'Official citywide mayoral returns (1993–2022).',
    newyork:'Official citywide mayoral (1993–2013) and five-borough U.S. presidential (1992–2012) returns.',
    philadelphia:'Official citywide mayoral (1991–2011) and U.S. presidential (1992–2012) returns.',
    sanfrancisco:'Official citywide mayoral (1991–2019) and U.S. presidential (1992–2000) returns.',
    washington:'Official District of Columbia mayoral (1990–2014) and U.S. presidential (1992–2012) returns.',
    london:'Greater London regional totals covering UK General Elections and London Borough Council elections.',
    amsterdam:'Dutch Electoral Council (Kiesraad) municipal totals for 1990–2005.',
    berlin:'Berlin state-level historical election and referendum totals (1990–2014).',
    paris:'Paris citywide totals covering the 1992 Maastricht Treaty referendum and 1995 and 2001 municipal lists.',
    milan:'Comune di Milano mayoral election totals for 1993 and 1997 (First round and Runoff).',
    toronto:'Metropolitan and amalgamated City of Toronto mayoral totals for 1991–2006.',
    sydney:'New South Wales House of Representatives first-preference totals for 1990–2004 (statewide prior to 2007 polling-place data).',
    melbourne:'Victoria House of Representatives first-preference totals for 1990–2004 (statewide prior to 2007 polling-place data).',
    mexicocity:'Federal District Head of Government (Jefe de Gobierno) citywide totals for 1997–2012.',
    tokyo:'Tokyo gubernatorial totals for 1991–1999 prior to 2000–2026 special-ward returns.',
    osaka:'Osaka mayoral (1991–2007) and Osaka Prefecture gubernatorial (1995–2008) totals.',
  };
  function cityArchive(box, events, slug) {
    const note = cityNotes[slug] || 'Election commission returns. Shares use the sum of listed choices, including “Against all” where published. Majilis and Maslikhat returns cover party lists only.';
    box.innerHTML = `<p>${cityNames[slug]} citywide totals. These figures cover the whole city. ${note}</p>`+
      '<label>Election<select aria-label="Citywide election">'+events.map((e,i)=>`<option value="${i}">${text(e.label)}</option>`).reverse().join('')+'</select></label><div aria-live="polite"></div>';
    const select = box.querySelector('select');
    select.onchange = () => {
      const event = events[select.value];
      const shares = Object.fromEntries(Object.entries(event.votes).map(([key,n])=>[key,n*100/(event.listed ?? event.valid)]));
      box.querySelector('div').innerHTML = link(event.url,'Official results')+resultTable(shares,event);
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
    parent.querySelector('output').textContent = count+' matches';
  });
  function mount(root, slug, p) {
    const section = document.createElement('div');
    section.className = 'directory small';
    root.querySelector('.kpis').after(section);
    function panel(title, open) {
      const d = document.createElement('details');
      d.innerHTML = `<summary>${title}</summary><div>Loading…</div>`;
      section.append(d);
      d.ontoggle = async () => {
        if (!d.open) return;
        const body = d.querySelector('div');
        try { await open(body); d.ontoggle = null; }
        catch { body.textContent = 'Could not load this directory. Reopen to retry.'; }
      };
    }
    panel('Representatives & party chairs', async box => {
      const data = (await load('../officials.json'))[slug] || {};
      officials(box, data, data.seats ? await load('seats.json') : {}, p);
    });
    if (slug==='barcelona' || slug==='madrid') {
      panel('Historical election returns by section', async box =>
        sectionArchive(box, await load('archive/'+p.id.slice(5,7)+'.json'), p.id));
    }
    if (cityNames[slug]) {
      panel('Citywide elections', async box => cityArchive(box, await load('city_elections.json'), slug));
    }
    if (DISTRICT_ARCHIVE[slug]) {
      panel(DISTRICT_ARCHIVE[slug], async box =>
        districtArchive(box, await load('district_elections.json'), p.district || p.group));
    }
    panel('Places & maps', async box => places(box, (await load('places.json'))[p.id] || []));
  }
  function history(el, id) {
    const results = el?.m?.[id] || {};
    const races = (el?.elections || []).filter(e=>results[e.id]).reverse();
    if (!races.length) return '<p class="small mute">No neighborhood-level results matched from 1990 onward.</p>';
    const years = new Map();
    for (const race of races) {
      const year = race.date ? Math.floor(race.date) : race.label.match(/\b(?:19|20)\d{2}\b/)?.[0];
      if (!years.has(year)) years.set(year, []);
      years.get(year).push(race);
    }
    return `<div class="directory small"><details><summary>Detailed results · ${races.length} contests</summary>
      <p class="mute">Earliest match · ${text([...years.keys()].at(-1))}. Coverage back to 1990 is incomplete. Shares may be rounded or grouped. ${el.source?.startsWith('Results split')?'Neighbourhood shares are estimated by area.':''}</p>
      <input data-contest-search type="search" placeholder="Year, contest or choice" aria-label="Search election results"><output aria-live="polite"></output>
      ${[...years].map(([year,items])=>`<div data-election-year><h4>${text(year)}</h4>${items.map(e=>{
        const [turnout,registered,shares] = results[e.id];
        const counts = el.counts?.[id]?.[e.id];
        return `<details><summary>${text(e.label)}</summary>
          ${turnout==null?'':'Turnout '+turnout+'% '}${registered==null?'':' · '+registered.toLocaleString()+' registered'}
          ${resultTable(shares,counts)}</details>`;
      }).join('')}</div>`).join('')}</details></div>`;
  }
  return {mount, history};
})();
