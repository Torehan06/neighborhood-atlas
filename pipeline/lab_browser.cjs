// NODE_PATH=<directory containing playwright-core> node pipeline/lab_browser.cjs
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'../dist');
const server=require('node:http').createServer((req,res)=>{
  let file=path.resolve(root,'.'+new URL(req.url,'http://localhost').pathname);
  if(!file.startsWith(root+path.sep))return res.writeHead(403).end();
  if(file.endsWith('/'))file+='index.html';
  const mime={js:'text/javascript',mjs:'text/javascript',json:'application/json',css:'text/css',html:'text/html'};
  res.setHeader('Content-Type',mime[file.split('.').pop()]||'application/octet-stream');
  fs.createReadStream(file).on('error',()=>res.writeHead(404).end()).pipe(res);
});
async function test(){
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try {
    const url='http://127.0.0.1:'+server.address().port+'/ui/lab.html';
    for(const width of [1280,375]){
      const page=await browser.newPage({viewport:{width,height:850},hasTouch:width<500,deviceScaleFactor:2});
      const errors=[];
      page.on('pageerror',err=>errors.push(err.message));
      page.on('console',m=>{if(m.type()==='error'&&!m.text().includes('Failed to load')) console.log(m.text())});
      await page.route('**/*',r=>r.request().url().startsWith('http://127.0.0.1:')?r.continue():r.abort());
      page.setDefaultTimeout(4500);
      const by=k=>page.locator('[data-key="'+k+'"]');
      const click=(a,v)=>page.locator('[data-act="'+a+'"]'+(v?'[value="'+v+'"]':'')).first().click();
      const fit=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'overflow '+page.url());
      await page.goto(url+'?city=berlin&ui='+(width===375?'classic':'new'));
      await page.waitForSelector('#plot');
      await fit();
      console.log(width,'px');
      page.on('dialog',d=>d.accept('sample'));
      await by('q').fill('park');
      await click('save');await click('reset');await by('saved').selectOption('0');
      assert.equal(await by('q').inputValue(),'park');
      await by('q').fill('');
      await page.click('#districts summary');
      await by('groups').first().check();await by('groups').first().uncheck();
      await page.click('#columns summary');await by('cols').last().check();
      await page.click('#math summary');await by('norm').selectOption('z');
      await by('mode').selectOption('pop');await by('denom').selectOption('area');
      await click('reset');
      await page.click('#filters summary');await click('add');
      await by('p-0').selectOption('p');
      await by('lo-0').fill('75');await by('lo-0').press('Tab');
      await click('add');await by('key-1').selectOption('green');
      await by('hi-1').fill('50');await by('hi-1').press('Tab');
      await page.click('#results tbody button');
      await page.click('#similar summary');await click('similar');
      assert(await page.locator('#results').innerText().then(v=>v.includes('Δz')));
      await click('similar');
      for(const view of ['box','matrix','scatter','map','history']){
        await click('view',view);
        await page.waitForSelector(view==='history'?'meter':view==='matrix'?'article table':'#plot');
        if(view==='matrix') {
          await by('rankCorr').check();
          assert((await page.innerText('article table')).includes('Spearman'));
        }
        if(view==='history') {
          await by('balanced').check();
          const file=page.waitForEvent('download');await click('historyCsv');
          assert(fs.readFileSync(await (await file).path(),'utf8').includes('excluded_from_selection'));
        }
        await fit();
      }
      await click('view','map');
      assert(await page.locator('#legend button').count());
      await page.locator('#legend button').first().click();
      await click('share');
      await page.reload();await page.waitForSelector('#comparison');
      assert.equal(await by('lo-0').inputValue(),'75');
      const dl=page.waitForEvent('download');await click('csv');
      const csv=fs.readFileSync(await (await dl).path(),'utf8');assert(csv.includes('berlin')&&csv.includes('density'));
      if(!await by('lo-0').isVisible())await page.click("#filters summary");while(await page.locator("[data-act=remove]").count())await click("remove");
      await by('level').selectOption('group');await click('pin');
      await by('city').selectOption('ankara');await page.waitForSelector('h1:text("Ankara")');
      await click('pin');await click('view','history');await page.waitForSelector('meter');
      assert.equal(await page.locator('#comparison tbody tr').count(),3);
      const compare=page.waitForEvent('download');await click('compareCsv');
      const pins=fs.readFileSync(await (await compare).path(),'utf8');
      assert(pins.includes('ankara')&&pins.includes('berlin')&&pins.includes('delta_pct'));
      await fit();
      if(width===375)for(const lang of fs.readdirSync(path.join(root,'i18n/locales')).filter(l=>!l.startsWith('.'))){
        await page.evaluate(l=>window.I18n.setLang(l),lang);
        await fit();
        assert(!(await page.innerText('main')).match(/atlas\.|lab\.|NaN|undefined/),lang);
      }
      if(width===1280) {
        await click('reset');
        await by('city').selectOption('paris');
        await page.waitForSelector('h1:text("Paris")');
        const elapsed=await page.evaluate(()=>{
          const start=performance.now();
          document.querySelector('[data-act=batch]').click();
          document.querySelector('#comparison').getBoundingClientRect();
          return performance.now()-start;
        });
        console.log('Paris select all and layout',Math.round(elapsed),'ms');
        assert.equal(await page.locator('#comparison tbody tr').count(),20);
        await click('reset');
        for(const {slug,name} of require('../dist/cities.json').cities){
          await by('city').selectOption(slug);
          await page.waitForFunction(n=>document.querySelector('h1').textContent.endsWith(n),name);
          await click('view','map');await page.waitForSelector('#legend button');
          if(await page.locator('[data-act=view][value=history]').count()){
            await click('view','history');await page.waitForSelector('article meter');
          }
          await fit();
        }
        console.log('Verified all cities');
      }
      assert.deepEqual(errors,[]);await page.close();
    }
  } finally {await browser.close()}
}
server.listen(0,'127.0.0.1',()=>test().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>server.close()));
