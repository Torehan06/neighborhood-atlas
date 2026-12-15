// Optional refresh. Run with playwright-core and Chrome installed.
const {chromium} = require('playwright-core');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');

async function collect() {
  const browser = await chromium.launch({channel:'chrome', headless:true});
  try {
    const page = await browser.newPage();
    await page.goto('https://ibb.istanbul/ibb/buyuksehir-belediye-meclisi/meclis-uyeleri/', {waitUntil:'domcontentloaded'});
    const cards = page.locator('a[href*="/ibb/kisiler/"]:has(h4)');
    await cards.first().waitFor();
    const counts = await page.locator('.ais-RefinementList').first().locator('.ais-RefinementList-count').allTextContents();
    const total = counts.reduce((a, n) => a + Number(n), 0);
    assert.equal(counts.length, 39);
    const members = new Map();
    while (members.size < total) {
      const rows = await cards.evaluateAll(nodes => nodes.map(a => [
        a.href, a.querySelector('h4').textContent.trim(),
        ...Array.from(a.querySelectorAll('p span'), s => s.textContent.trim())
      ]));
      assert.ok(rows.length);
      for (const row of rows) {
        assert.equal(row.length, 5);
        assert.ok(!members.has(row[0]), row[0]);
        members.set(row[0], row);
      }
      console.log(members.size, total);
      if (members.size === total) break;
      await page.locator('a[aria-label="Next Page"]').click();
      await page.waitForFunction(first => {
        const card = document.querySelector('a[href*="/ibb/kisiler/"]:has(h4)');
        return card && card.href !== first;
      }, rows[0][0]);
    }
    assert.equal(members.size, total);
    fs.writeFileSync(path.resolve(__dirname, '../../data/raw/directory/istanbul-council.json'), JSON.stringify([...members.values()]));
  } finally { await browser.close(); }
}
collect().catch(e => { console.error(e); process.exitCode = 1; });
