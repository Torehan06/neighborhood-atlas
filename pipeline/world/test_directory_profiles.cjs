// Verify profile and place card rendering with Node against real site JSONs.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');

const envSite = process.env.ATLAS_SITE_DIR;
const distRoot = path.resolve(__dirname, '../../dist');
const root = envSite
  ? path.resolve(__dirname, '../..', envSite)
  : (fs.existsSync(path.join(distRoot, 'cities.json')) ? distRoot : path.resolve(__dirname, '../../site'));

function makeNode(tag = 'div') {
  const children = [];
  let html = '';
  const el = {
    tagName: tag.toUpperCase(),
    className: '',
    dataset: {},
    children,
    set innerHTML(v) {
      html = String(v);
      children.length = 0;
    },
    get innerHTML() {
      return html;
    },
    textContent: '',
    value: '',
    hidden: false,
    open: false,
    append(...nodes) {
      children.push(...nodes);
    },
    after(...nodes) {
      children.push(...nodes);
    },
    insertAdjacentHTML(_pos, chunk) {
      html += String(chunk);
    },
    querySelector(sel) {
      if (sel === '.kpis') return (el._kpis ??= makeNode('div'));
      if (sel === 'div') return (el._div ??= makeNode('div'));
      if (sel === 'input' || sel === 'select' || sel === 'button' || sel === 'output' || sel === '[aria-live]') {
        return (el['_' + sel] ??= makeNode(sel));
      }
      return null;
    },
    querySelectorAll() {
      return [];
    },
  };
  return el;
}

let currentSlug = 'ankara';
const context = vm.createContext({
  console,
  URL,
  Intl,
  encodeURIComponent,
  location: new URL('https://atlas.test/ankara/'),
  document: {
    currentScript: { src: 'https://atlas.test/i18n/i18n.js' },
    documentElement: {},
    head: { append() {} },
    createElement: tag => makeNode(tag),
    querySelectorAll: () => [],
    getElementById: () => null,
    addEventListener() {},
  },
  MutationObserver: class {},
  CustomEvent: class {},
  dispatchEvent() {},
  async fetch(url) {
    const resolved = new URL(url, `https://atlas.test/${currentSlug}/`);
    const file = path.join(root, resolved.pathname);
    if (!fs.existsSync(file)) return { ok: false, status: 404 };
    const data = JSON.parse(fs.readFileSync(file, 'utf8'));
    return { ok: true, json: async () => data };
  },
});
context.window = context;

for (const file of ['i18n/i18n.js', 'directory.js']) {
  vm.runInContext(fs.readFileSync(path.join(root, file), 'utf8'), context, { filename: file });
}

const { I18n } = context.window;
const Directory = vm.runInContext('Directory', context);

async function run() {
  await I18n.load(['common', 'directory', 'controls']);
  const profiles = JSON.parse(fs.readFileSync(path.join(root, 'profiles.json'), 'utf8'));
  const officials = JSON.parse(fs.readFileSync(path.join(root, 'officials.json'), 'utf8'));
  const placeAccounts = JSON.parse(fs.readFileSync(path.join(root, 'place-accounts.json'), 'utf8'));
  const placeWikidata = JSON.parse(fs.readFileSync(path.join(root, 'place-wikidata.json'), 'utf8'));

  async function renderOfficials(slug, props) {
    currentSlug = slug;
    const container = makeNode('div');
    Directory.mount(container, slug, props);
    const dirSection = container.querySelector('.kpis').children[0];
    const panel = dirSection.children[0];
    panel.open = true;
    await panel.ontoggle();
    return panel.querySelector('div').innerHTML;
  }

  // 1. Direct individual + office paired accounts (Ankara city mayor + governor)
  const ankaraAtlas = JSON.parse(fs.readFileSync(path.join(root, 'atlas.json'), 'utf8'));
  const ankProps = ankaraAtlas.mahalle.features[0].properties;
  const ankHtml = await renderOfficials('ankara', ankProps);
  assert.ok(ankHtml.includes('href="http://www.mansuryavas.com.tr/"'));
  assert.match(ankHtml, /https:\/\/x\.com\/mansuryavas06/);
  assert.match(ankHtml, /https:\/\/x\.com\/ankarabbld/);
  assert.match(ankHtml, /Individual · @mansuryavas06/);
  assert.match(ankHtml, /Office · @ankarabbld/);
  assert.doesNotMatch(ankHtml, /x\.com\/search/);
  assert.doesNotMatch(ankHtml, / ·  · /);

  // Party chairs stay visible: their group opens by default, and offices link to a map search
  assert.match(ankHtml, /<details open><summary>Provincial party chair · /);
  assert.match(ankHtml, /google\.com\/maps\/search\/\?api=1&amp;query=AK%20Parti%20Ankara%20/);
  assert.match(ankHtml, /Twitter\/X · /);
  assert.doesNotMatch(ankHtml, /X ?\/ ?Twitter/);

  // 2. Kayyum card separator check (Istanbul Esenyurt)
  const istAtlas = JSON.parse(fs.readFileSync(path.join(root, 'istanbul/atlas.json'), 'utf8'));
  const esenyurtProps = istAtlas.units.features.find(f => f.properties.group === 'Esenyurt').properties;
  const esenyurtHtml = await renderOfficials('istanbul', esenyurtProps);
  assert.match(esenyurtHtml, /\(CHP → Yeni Parti\) · <a href="https:\/\/tr\.wikipedia\.org\/wiki\/Ahmet_%C3%96zer_\(siyaset%C3%A7i\)"/);
  assert.doesNotMatch(esenyurtHtml, /x\.com\/search/);

  // 3. Direct handle without office handle, and office-only fallback without search link (Bursa)
  const bursaAtlas = JSON.parse(fs.readFileSync(path.join(root, 'bursa/atlas.json'), 'utf8'));
  const bursaProps = bursaAtlas.units.features[0].properties;
  const bursaHtml = await renderOfficials('bursa', bursaProps);
  assert.match(bursaHtml, /https:\/\/x\.com\/BursaValiligi/);
  assert.match(bursaHtml, /Office · @BursaValiligi/);
  assert.doesNotMatch(bursaHtml, /x\.com\/search/);

  // A vacant seat shows no profile links
  const laSeats = JSON.parse(fs.readFileSync(path.join(root, 'losangeles/seats.json'), 'utf8'));
  const laUnit = JSON.parse(fs.readFileSync(path.join(root, 'losangeles/atlas.json'), 'utf8')).units.features
    .find(f => laSeats.units[f.properties.id].some(([seat, share]) => share > 50 && laSeats.seats[seat].name === 'Vacant'));
  if (laUnit) {
    const laHtml = await renderOfficials('losangeles', laUnit.properties);
    assert.match(laHtml, /<b>Vacant<\/b>/);
    assert.doesNotMatch(laHtml, /search=Vacant/);
  }

  // 4. Exhaustive check across sample units from all 29 cities: zero x.com/search links
  for (const slug of Object.keys(officials).sort()) {
    const atlasPath = slug === 'ankara' ? path.join(root, 'atlas.json') : path.join(root, slug, 'atlas.json');
    const atlas = JSON.parse(fs.readFileSync(atlasPath, 'utf8'));
    const features = (slug === 'ankara' ? atlas.mahalle : atlas.units).features;
    const html = await renderOfficials(slug, features[0].properties);
    assert.ok(html.length > 0, slug);
    if (slug === 'losangeles') {
      assert.match(html, /Individual · @AdamSchiff/);
      assert.match(html, /Office · @SenAdamSchiff/);
    }
    for (const card of html.matchAll(/<article[^>]*>(.*?)<\/article>/gs)) {
      const accounts = card[1].toLowerCase().match(/https:\/\/x\.com\/\w+/g) || [];
      assert.equal(new Set(accounts).size, accounts.length, slug);
    }
    assert.doesNotMatch(html, /x\.com\/search/, slug);
    assert.doesNotMatch(html, /undefined|NaN/, slug);
  }

  // 5. Place accounts rendering (OSM + Wikidata + non-matched)
  currentSlug = 'boston';
  const container = makeNode('div');
  const bosAtlas = JSON.parse(fs.readFileSync(path.join(root, 'boston/atlas.json'), 'utf8'));
  const bosProps = bosAtlas.units.features.find(f => (placeAccounts.boston?.[f.properties.id] || []).length > 0).properties;
  Directory.mount(container, 'boston', bosProps);
  const dirSection = container.querySelector('.kpis').children[0];
  const placesPanel = dirSection.children[dirSection.children.length - 1];
  placesPanel.open = true;
  await placesPanel.ontoggle();
  const placeHtml = placesPanel.querySelector('div').querySelector('div').innerHTML;
  assert.ok(placeHtml.includes('https://www.google.com/maps/search/'));
  const allston = makeNode('div');
  Directory.mount(allston, 'boston', {id: 'allston'});
  const venues = allston.querySelector('.kpis').children[0].children.at(-1);
  venues.open = true;
  await venues.ontoggle();
  const body = venues.querySelector('div');
  body.querySelector('input').value = '@Union';
  body.querySelector('input').oninput();
  assert.ok(body.querySelector('div').innerHTML.includes('href="https://www.unioncafeboston.com"'));
  async function searchShops(slug, id, query, type) {
    currentSlug = slug;
    const profile = makeNode('div');
    Directory.mount(profile, slug, {id});
    const panel = profile.querySelector('.kpis').children[0].children.at(-1);
    panel.open = true;
    await panel.ontoggle();
    const box = panel.querySelector('div');
    box.querySelector('input').value = query;
    box.querySelector('select').value = type;
    box.querySelector('select').onchange();
    return box.querySelector('div').innerHTML;
  }
  const games = await searchShops('newyork', 'MN0502', 'video games', 'video_games');
  assert.match(games, /Nintendo NEW YORK/);
  assert.match(games, /en.wikipedia.org\/wiki\/Nintendo_New_York/);
  assert.ok(games.includes('https://www.nintendo.com/us/retail-locations/new-york/'));
  assert.ok(games.includes('query=40.757976%2C-73.979414'));
  assert.doesNotMatch(games, /Midtown Comics/);
  const hobby = await searchShops('chicago', 'edgewater', 'hobby', 'games');
  assert.ok(hobby.includes('https://x.com/DiceDojo'));
  const books = await searchShops('boston', 'back-bay', 'bookstore', 'books');
  assert.match(books, / · bookstores/);
  assert.doesNotMatch(placeHtml, /x\.com\/search/);
  assert.ok(Object.keys(placeWikidata).length > 0);
  assert.ok(Object.keys(profiles.accounts).length > 0);

  console.log('Verified profile and place rendering across all 29 cities (0 x.com/search links).');
}

run().catch(err => {
  console.error(err);
  process.exitCode = 1;
});
