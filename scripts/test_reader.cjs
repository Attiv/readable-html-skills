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
  const openSearch = async () => { await page.click('.reader-prefs summary'); await page.click('#search-open'); };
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

    build('<div class="doc-tab" id="plan" data-tab="方案"><section class="section"><h2 id="p1">概览</h2><a href="#t2">看细节</a></section></div>' +
      '<div class="doc-tab" id="tech" data-tab="技术"><section class="section"><h2 id="t1">组成</h2><p>独有词</p><h2 id="t2">接口</h2></section></div>');
    await page.goto('about:blank');
    await page.goto(url);
    const shown = async () => [await page.isVisible('#p1'), await page.isVisible('#t2')];
    assert.deepEqual(await shown(), [true, false]);
    await page.click('[role="tab"]:has-text("技术")');
    assert.deepEqual(await shown(), [false, true]);
    assert.equal(await page.locator('.toc-list li:not([hidden])').count(), 2);
    await page.keyboard.press('ArrowRight');
    assert.deepEqual(await shown(), [true, false]);
    await page.click('main a[href="#t2"]');
    assert.deepEqual(await shown(), [false, true]);
    await page.click('[role="tab"]:has-text("方案")');
    await openSearch();
    await page.fill('#search-query', '独有词');
    await page.keyboard.press('Enter');
    assert.deepEqual(await shown(), [false, true]);
    await page.emulateMedia({media: 'print'});
    assert.deepEqual(await shown(), [true, true]);
    await page.emulateMedia({media: 'screen'});
    await page.goto('about:blank');
    await page.goto(url + '#t1');
    assert.deepEqual(await shown(), [false, true]);

    // Picture page: full width, no contents list; its diagrams stack on a phone and run across on a desktop.
    build('<div class="doc-tab" id="home" data-tab="总览" data-board><section class="section"><h2 id="b1">分工</h2><div class="handoff"><ol>' +
      '<li id="r1"><div class="scene"></div><b>设计</b><p>排菜单</p><p class="by">核对</p><i>图</i></li><li id="r2"><div class="scene"></div><b>运营</b><p>选门店</p><p class="by">同意</p></li></ol>' +
      '<div class="handoff-loop"><b id="src">资料</b><span>反馈</span><b id="dst">门店</b></div></div>' +
      '<div class="track"><ol><li class="in"><span class="dot"></span><b>拿到</b>价格</li><li class="ai" id="s1"><span class="dot"></span><b>AI</b>排版</li><li class="me" id="s2"><span class="dot"></span><b>人工</b>核对</li></ol></div></section></div>' +
      '<div class="doc-tab" id="more" data-tab="资料"><section class="section"><h2 id="b2">细节</h2></section></div>');
    await page.goto('about:blank');
    await page.goto(url);
    const box = (id) => page.locator(id).boundingBox();
    for (const [width, across] of [[375, false], [1280, true]]) {
      await page.setViewportSize({width, height: 810});
      const [r1, r2, src, dst, s1, s2] = await Promise.all(['#r1', '#r2', '#src', '#dst', '#s1 .dot', '#s2 .dot'].map(box));
      assert.equal(r2.x >= r1.x + r1.width, across);
      assert.equal(dst.x > src.x + src.width, across);
      assert.equal(Math.abs(s1.y - s2.y) < 1, across);
      assert.equal(Math.abs(s1.x - s2.x) < 1, !across);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0);
    }
    assert(!await page.isVisible('#toc-sidebar'));
    await page.click('[role="tab"]:has-text("资料")');
    assert(await page.isVisible('#toc-sidebar'));
    await page.setViewportSize({width: 375, height: 810});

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
    await openSearch();
    await page.fill('#search-query', '离线');
    await page.press('#search-query', 'Enter');
    assert.equal(await visibleRows(), 2);
    await openSearch();
    await page.fill('#search-query', '测试文档');
    assert.equal(await page.locator('#search-results button').count(), 1);
    await page.press('#search-query', 'Escape');
    assert(!await page.isVisible('#doc-search'));
    await openSearch();
    await page.fill('#search-query', '唯一回执');
    assert.equal(await page.locator('#search-results button').count(), 1);
    await page.press('#search-query', 'Enter');
    assert(await page.isVisible('details.evidence p'));
    await page.click('#broker summary');
    await page.click('.diagram svg a');
    assert(await page.isVisible('details.evidence p'));
    await page.click('.reader-prefs summary');
    await page.click('#theme-toggle');
    assert.equal(await page.locator('.topbar-actions > *').count(), 1);
    for (const style of ['clear menu', 'clear line', 'clear claude', 'clear', 'paper', 'tech', 'clear menu']) {
      await page.click(`[data-set-style="${style}"]`);
      assert.equal(await page.getAttribute('html', 'data-style'), style);
      assert.equal(await page.locator('[data-set-style][aria-pressed="true"]').getAttribute('data-set-style'), style);
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    }
    await page.reload();
    assert.equal(await page.getAttribute('html', 'data-style'), 'clear menu');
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

    // Language switch: same section, same checklist, translated interface, and back again.
    const tall = '<div style="height:1500px"></div>';
    const bilingual = (a, b) => `<section class="section"><h2 id="one">${a}</h2>${checklist}${tall}<h2 id="two">${b}</h2>${tall}</section>`;
    fs.writeFileSync(join(dir, 'en.html'), bilingual('First', 'Second'));
    fs.writeFileSync(join(dir, 'en.json'), JSON.stringify({lang: 'en', label: 'EN', title: 'Test document', body: 'en.html'}));
    execFileSync('python3', ['-B', join(__dirname, 'assemble.py'), '--title', '测试文档', '--body', '-',
      '--translation', join(dir, 'en.json'), '--out', report], {cwd: dir, input: bilingual('第一', '第二')});
    await page.setViewportSize({width: 1366, height: 800});
    await page.goto('about:blank');
    await page.goto(url);
    await page.check('#check');
    await page.click('.toc-link[href="#two"]');
    await page.waitForFunction(() => document.querySelector('.is-active')?.textContent === '第二');
    await page.click('#lang-toggle');
    await page.waitForFunction(() => document.querySelector('.is-active')?.textContent === 'Second');
    assert.equal(await page.title(), 'Test document');
    assert(await page.isChecked('#check'));
    assert.equal(await page.getAttribute('html', 'lang'), 'en');
    assert.equal(await page.evaluate(() => {
      const copy = document.body.cloneNode(true);
      copy.querySelectorAll('script, template, main, #lang-toggle').forEach(n => n.remove());
      return (copy.innerHTML.match(/[\u4e00-\u9fff]+/g) || []).join();
    }), '');
    await openSearch();
    await page.fill('#search-query', 'second');
    assert.equal(await page.textContent('#search-count'), 'Matches: 1');
    await page.press('#search-query', 'Escape');
    await page.click('#lang-toggle');
    await page.waitForFunction(() => document.querySelector('.is-active')?.textContent === '第二');
    assert.equal(await page.title(), '测试文档');

    // Currency: the default, a switch that returns to the exact original, calculator input, contents list, and the saved choice.
    fs.writeFileSync(join(dir, 'rates.json'), JSON.stringify({default: 'SGD', date: '2026-12-28', rates: {USD: 1, SGD: 1.3, CNY: 6.68}}));
    execFileSync('python3', ['-B', join(__dirname, 'assemble.py'), '--title', '费用', '--body', '-', '--currency', join(dir, 'rates.json'), '--out', report],
      {cwd: dir, input: '<section class="section"><h2 id="cost">每月 US$241</h2><p id="p">US$93.69，US$8–16，S$0.03</p>' +
        '<div class="table-wrap responsive-cards"><table><tbody><tr><td class="col-key">合计</td><td data-label="钱花在哪里" id="mix">广告 US$50，工具 US$24</td></tr></tbody></table></div>' +
        '<label><span class="money-symbol">US$</span><input data-money="USD" type="number" value="15"></label><data class="money" id="twice" value="30" data-in="USD"></data>' +
        '<script>document.addEventListener("input", e => { document.getElementById("twice").setAttribute("value", e.target.dataset.base * 2); document.dispatchEvent(new Event("money")); });</script></section>'});
    await page.goto('about:blank');
    await page.goto(url);
    const priced = () => page.evaluate(() => [document.getElementById('p').textContent, document.querySelector('.toc-list a').textContent,
      document.querySelector('.money-symbol').textContent + document.querySelector('[data-money]').value, document.getElementById('twice').textContent]);
    const sgd = ['S$122，S$10–21，S$0.03', '每月 S$313', 'S$19.5', 'S$39'];
    assert.deepEqual(await priced(), sgd);
    await page.click('.reader-prefs summary');
    await page.click('[data-set-currency="USD"]');
    assert.deepEqual(await priced(), ['US$93.69，US$8–16，US$0.023', '每月 US$241', 'US$15', 'US$30']);
    await page.click('[data-set-currency="CNY"]');
    await page.click('[data-set-currency="SGD"]');
    assert.deepEqual(await priced(), sgd);
    await page.fill('[data-money]', '26');
    assert.equal((await priced())[3], 'S$52');
    await page.click('.reader-prefs summary');
    await page.click('[data-set-currency="USD"]');
    assert.deepEqual((await priced()).slice(2), ['US$20', 'US$40']);
    await page.reload();
    assert.equal((await priced())[1], '每月 US$241');
    await page.setViewportSize({width: 390, height: 800});
    assert.equal(await page.evaluate(() => {
      const range = document.createRange();
      range.selectNodeContents(document.getElementById('mix'));
      return new Set([...range.getClientRects()].map(box => Math.round(box.bottom))).size;
    }), 1);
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
