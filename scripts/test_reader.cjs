// Optional browser regression tests. The generator itself only requires Python.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {execFileSync} = require('node:child_process');
const {tmpdir} = require('node:os');
const {join} = require('node:path');
const {pathToFileURL} = require('node:url');
const playwright = require('playwright-core');

async function run(browser) {
  const dir = fs.mkdtempSync(join(tmpdir(), 'readable-html-'));
  const page = await browser.newPage({viewport: {width: 375, height: 810}, reducedMotion: 'reduce'});
  const failures = [];
  page.on('pageerror', e => failures.push(e.message));
  page.on('request', r => { if (/^https?:/.test(r.url())) failures.push(r.url()); });
  page.setDefaultTimeout(4500);
  const report = join(dir, 'report.html');
  const url = pathToFileURL(report).href;
  const build = (input) => execFileSync('python3', ['-B', join(__dirname, 'assemble.py'),
    '--title', '测试文档', '--body', '-', '--out', report], {cwd: dir, input});
  const visibleRows = () => page.locator('tbody tr:visible').count();
  try {
    const task = key => '<label class="action-row"><input type="checkbox" id="' + key + '">' + key + '</label>';
    const checklist = '<div class="action-list" id="release">' + task('check') + task('send') + '</div>';
    const short = '<section class="section"><h2 id="start">开始</h2>' + checklist +
      '<h2 id="end">结束</h2></section>';
    build(short);
    await page.goto(url);
    assert.equal(await page.locator('.is-active').textContent(), '开始');
    await page.check('#check');
    await page.goto('about:blank');
    build(short.replace('开始', '准备工作').replace(task('check'), '').replace(task('send'), task('send') + task('check')));
    await page.goto(url);
    assert(await page.isChecked('#check'));
    assert(!await page.isChecked('#send'));

    const image = join(dir, 'wide.svg');
    fs.writeFileSync(image, '<svg xmlns="http://www.w3.org/2000/svg" width="2880" height="1920"><rect width="100%" height="100%"/></svg>');
    build(`<section class="section">
      <h2 id="system">组成</h2>
      <figure class="diagram"><svg viewBox="0 0 600 220"><a href="#broker">
        <rect width="250" height="80"/><text y="50">消息服务</text></a></svg><figcaption>指令下发</figcaption></figure>
      <details class="evidence" id="broker"><summary>详情</summary><p>唯一回执</p></details>
      <div class="filter-bar" data-filter-group="status">
        <button class="filter-pill" data-filter="all">全部</button>
        <button class="filter-pill" data-filter="ok">成功</button>
      </div>
      <table id="status"><tbody><tr data-status="ok"><td>正常</td></tr>
        <tr data-status="bad"><td>离线</td></tr></tbody></table>
      <div class="compare"><figure id="shot"><img src="wide.svg" alt="旧版"></figure>
        <figure><img src="wide.svg" alt="新版"></figure></div>
      <a href="#shot" data-region="18,28,27,33">查看按钮</a>
    </section>`);
    fs.unlinkSync(image);
    await page.goto('about:blank');
    await page.goto(url);
    assert.equal(await page.locator('.compare img').first().evaluate(el => el.naturalWidth), 2880);
    await page.click('[data-filter="ok"]');
    assert.equal(await visibleRows(), 1);
    await page.emulateMedia({media: 'print'});
    assert.equal(await visibleRows(), 2);
    await page.emulateMedia({media: 'screen'});
    assert.equal(await visibleRows(), 1);
    await page.click('#search-open');
    await page.fill('#search-query', '离线');
    await page.press('#search-query', 'Enter');
    assert.equal(await visibleRows(), 2);
    await page.click('#search-open');
    await page.fill('#search-query', '测试文档');
    assert.equal(await page.locator('#search-results button').count(), 1);
    await page.press('#search-query', 'Escape');
    assert(!await page.isVisible('#doc-search'));
    await page.click('#search-open');
    await page.fill('#search-query', '唯一回执');
    assert.equal(await page.locator('#search-results button').count(), 1);
    await page.press('#search-query', 'Enter');
    assert(await page.isVisible('details.evidence p'));
    await page.click('#broker summary');
    await page.click('.diagram svg a');
    assert(await page.isVisible('details.evidence p'));
    await page.click('#theme-toggle');
    await page.click('.reader-prefs summary');
    await page.click('#large-text');
    await page.keyboard.press('Escape');
    for (const width of [320, 375, 768, 1366]) {
      await page.setViewportSize({width, height: 840});
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth &&
        document.querySelector('.diagram').scrollWidth <= document.querySelector('.diagram').clientWidth));
      await page.click('[data-region]');
      assert(await page.evaluate(() => {
        const s = document.querySelector('#view-stage').getBoundingClientRect();
        const r = document.querySelector('.view-region').getBoundingClientRect();
        return r.width > 0 && r.left >= s.left - 1 && r.top >= s.top - 1 &&
          r.right <= s.right + 1 && r.bottom <= s.bottom + 1;
      }));
      await page.keyboard.press('ArrowLeft');
      assert.equal(await page.locator('#view-index').textContent(), '1 / 3');
      const size = () => page.locator('#view-canvas').evaluate(c => c.clientWidth);
      const before = await size();
      await page.click('[data-view="in"]');
      assert(await size() > before);
      if (width === 375) {
        const stage = page.locator('#view-stage');
        const top = (await stage.boundingBox()).y;
        const start = await stage.evaluate(s => s.scrollLeft);
        await page.mouse.move(250, top + 40);
        await page.mouse.down();
        await page.mouse.move(170, top + 40, {steps: 5});
        await page.mouse.up();
        assert(await stage.evaluate(s => s.scrollLeft) > start);
      }
      await page.keyboard.press('Escape');
      assert(!await page.isVisible('#image-viewer'));
    }
    assert.deepEqual(failures, []);
    console.log(browser.browserType().name(), 'passed');
  } finally {
    await page.close();
    fs.rmSync(dir, {recursive: true});
  }
}

(async () => {
  const name = process.argv[2] || 'chromium';
  const browser = await playwright[name].launch({executablePath: process.env[name.toUpperCase() + '_PATH']});
  try { await run(browser); } finally { await browser.close(); }
})().catch(err => { console.error(err); process.exitCode = 1; });
