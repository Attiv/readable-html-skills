// node scripts/test_slides.cjs report.html [chromium|webkit]: checks a document built with --slides.
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const {resolve} = require('node:path');
const playwright = require('playwright-core');

(async () => {
  const name = process.argv[3] || 'chromium';
  const browser = await playwright[name].launch({executablePath: process.env[name.toUpperCase() + '_PATH']});
  try {
    const page = await browser.newPage({viewport: {width: 1280, height: 800}});
    page.setDefaultTimeout(8000);
    const failures = [];
    page.on('pageerror', e => failures.push(e.message));
    page.on('console', m => { if (m.type() === 'error') failures.push(m.text()); });
    page.on('request', r => { if (/^https?:/.test(r.url())) failures.push(r.url()); });
    await page.goto(pathToFileURL(resolve(process.argv[2])).href);
    await page.click('.reader-prefs summary');
    await page.click('#deck-open');
    const looks = await page.locator('.look').count();
    const total = await page.locator('.look:not([hidden]) .slide').count();
    const index = () => page.locator('#deck-index').textContent();
    const seen = new Set();
    for (let l = 0; l < looks; l++) {
     const look = await page.getAttribute('#deck', 'data-look');
     seen.add(look);
     await page.keyboard.press('Home');
     for (let i = 0; i < total; i++) {
      assert.equal(await index(), (i + 1) + ' / ' + total);
      const spill = await page.evaluate(() => {
        const slide = document.querySelector('.look:not([hidden]) .slide:not([hidden])');
        const texts = [...slide.querySelectorAll('.t')].filter(box => {
          const used = [...box.children].reduce((sum, p) => sum + p.offsetHeight + parseFloat(getComputedStyle(p).marginTop), 0);
          return used > box.offsetHeight + 1 || box.scrollWidth > box.offsetWidth + 1;
        });
        const tables = [...slide.querySelectorAll('table')].filter(t =>
          t.offsetHeight > parseFloat(t.style.height) + 2 || t.scrollWidth > t.offsetWidth + 1);
        return [...texts, ...tables].map(el => el.textContent.slice(0, 40));
      });
      assert.deepEqual(spill, [], look + ' 第 ' + (i + 1) + ' 页文字溢出');
      await page.keyboard.press('ArrowRight');
     }
     assert.equal(await index(), total + ' / ' + total);
     await page.click('[data-deck="look"]');
     assert.equal(await index(), total + ' / ' + total);
    }
    assert.equal(seen.size, looks);
    await page.keyboard.press('Home');
    await page.click('#deck-stage');
    assert.equal(await index(), Math.min(2, total) + ' / ' + total);
    const [download] = await Promise.all([page.waitForEvent('download'), page.click('#deck a[download]:visible')]);
    assert(download.suggestedFilename().endsWith('.pptx'));
    for (const [width, height] of [[375, 740], [844, 390], [1920, 1080]]) {
      await page.setViewportSize({width, height});
      await page.waitForTimeout(80);
      assert(await page.evaluate(() => {
        const s = document.getElementById('deck-stage').getBoundingClientRect();
        const c = document.getElementById('deck-canvas').getBoundingClientRect();
        const bar = document.querySelector('#deck .dialog-tools');
        return c.width > 300 && c.left >= s.left - 1 && c.right <= s.right + 1 && c.top >= s.top - 1 &&
          c.bottom <= s.bottom + 1 && bar.scrollWidth <= bar.clientWidth;
      }), width + ' 宽度下没有完整显示');
    }
    const currencies = await page.locator('[data-set-currency]').evaluateAll(all => all.map(el => el.dataset.setCurrency));
    if (currencies.length) assert.equal(await page.locator('#deck a[download]:visible').getAttribute('data-currency'), currencies[0]);
    await page.emulateMedia({media: 'print'});
    assert(!await page.isVisible('#deck'));
    await page.emulateMedia({media: 'screen'});
    await page.keyboard.press('Escape');
    assert(!await page.isVisible('#deck'));
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    assert.deepEqual(failures, []);
    console.log(name, 'passed', total, 'slides');
  } finally { await browser.close(); }
})().catch(err => { console.error(err); process.exitCode = 1; });
