/* Browser behaviour on a product-generated, invented library. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { chromium } = require('playwright');

const source = path.resolve(__dirname, '..');
const root = fs.mkdtempSync(path.join(process.env.BRAIN_TEST_TMPDIR || os.tmpdir(), 'nebula-behaviour-'));
const vault = path.join(root, 'vault');
fs.mkdirSync(path.join(vault, '_registry'), { recursive: true });
fs.mkdirSync(path.join(vault, 'concepts'), { recursive: true });
fs.writeFileSync(path.join(root, 'brain.json'), JSON.stringify({ vault: 'vault' }));
fs.writeFileSync(path.join(vault, '_registry', 'sources.jsonl'), '');
for (const title of ['Alpha', 'Beta', 'Gamma']) {
  fs.writeFileSync(path.join(vault, 'concepts', title + '.md'), `---\ntitle: ${title}\nconcept_status: graph_node\n---\n\n## 一句話\nExample ${title}\n`);
}
const build = spawnSync(process.env.BRAIN_TEST_PYTHON || 'python', ['-B', path.join(source, 'runtime/workspace/tools/knowledge_nebula.py'), '--root', root, '--output', 'vault/outcome-pages/nebula.html'], { encoding: 'utf8', windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
if (build.status !== 0) throw new Error('fixture build failed: ' + build.stderr);
const html = fs.readFileSync(path.join(vault, 'outcome-pages/nebula.html'), 'utf8').replace('const LOCAL_SYNC=null;', 'const LOCAL_SYNC={token:"fixture"};');

async function main() {
  const browser = await chromium.launch({ headless: true, args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  async function open({ reduced = 'no-preference', saved = false, mobile = false, star = '', fail = false, entrance = true } = {}) {
    const context = await browser.newContext({ reducedMotion: reduced, viewport: mobile ? { width: 390, height: 844 } : { width: 1280, height: 800 } });
    const writes = [];
    let preference = saved;
    await context.route('**/*', route => {
      const url = new URL(route.request().url());
      if (url.hostname !== 'nebula.test') return route.abort();
      if (url.pathname === '/api/preferences') {
        if (fail) return route.fulfill({ status: 500, json: {} });
        if (route.request().method() === 'POST') { const body = route.request().postDataJSON(); writes.push(body); preference = body.reduced_motion; }
        return route.fulfill({ json: { preferences: { palette: 'violet', reduced_motion: preference, entrance_enabled: entrance } } });
      }
      if (url.pathname.startsWith('/api/')) return route.fulfill({ json: { constellations: [], jobs: [] } });
      return route.fulfill({ contentType: 'text/html; charset=utf-8', body: html });
    });
    const page = await context.newPage();
    await page.goto('http://nebula.test/nebula.html' + (star ? '?star=' + encodeURIComponent(star) : ''));
    await page.waitForFunction(failed => typeof preferencesReady !== 'undefined' && (failed || preferencesReady) && state.gpu && state.frames > 2, fail);
    if (fail) await page.getByText('星雲偏好未能讀取；目前只依系統減少動態設定。').waitFor();
    return { context, page, writes };
  }
  try {
    for (const saved of [false, true]) {
      const { context, page } = await open({ reduced: 'reduce', saved });
      const before = await page.evaluate(() => ({ clock: state.motionClock, yaw: state.yaw, tour: state.cameraTour, reduced: state.reduced, preference: state.reducedPreference }));
      const frames = await page.evaluate(() => state.frames);
      await page.waitForFunction(n => state.frames > n + 3, frames);
      const after = await page.evaluate(() => ({ clock: state.motionClock, yaw: state.yaw, tour: state.cameraTour, reduced: state.reduced, preference: state.reducedPreference }));
      assert.deepEqual(after, before);
      assert.equal(after.reduced, true); assert.equal(after.preference, saved);
      assert.equal(await page.locator('#motion').getAttribute('aria-label'), '系統已減少動態');
      assert.equal(await page.locator('#motion').isDisabled(), true);
      await context.close();
    }
    for (const reduced of ['reduce', 'no-preference']) {
      const { context, page } = await open({ fail: true, reduced });
      assert.equal(await page.evaluate(() => state.reduced), reduced === 'reduce');
      assert.match(await page.locator('body').innerText(), /星雲偏好未能讀取；目前只依系統減少動態設定。/);
      await context.close();
    }
    {
      const { context, page, writes } = await open();
      const posted = page.waitForResponse(response => response.url().endsWith('/api/preferences') && response.request().method() === 'POST');
      await page.locator('#motion').click();
      await posted;
      await page.waitForFunction(() => state.reducedPreference);
      await page.waitForFunction(() => !state.cameraTour);
      await page.waitForFunction(() => state.reduced);
      await page.evaluate(() => { remember(); const record = JSON.parse(sessionStorage.getItem(memoryKey)); record.reduced = false; sessionStorage.setItem(memoryKey, JSON.stringify(record)); history.replaceState({nebula: record}, ''); });
      await page.reload();
      await page.waitForFunction(() => preferencesReady && state.gpu);
      assert.equal(await page.evaluate(() => state.reducedPreference), true);
      assert.equal(writes.at(-1).reduced_motion, true);
      assert.equal(await page.evaluate(() => state.cameraTour), null);
      await context.close();
    }
    {
      const { context, page, writes } = await open({ reduced: 'reduce' });
      assert.equal(await page.locator('#motion').isDisabled(), true);
      await page.locator('#motion').evaluate(button => button.click());
      assert.equal(writes.length, 0);
      await context.close();
    }
    for (const options of [{ saved: true }, { entrance: false }]) {
      const { context, page } = await open(options);
      assert.equal(await page.evaluate(() => state.cameraTour), null);
      await context.close();
    }
    {
      const { context, page } = await open();
      await page.locator('#list-toggle').click();   // the open list is the only reason here: a selected star would stop the flight by itself
      await page.waitForFunction(() => state.list);
      await page.evaluate(() => remember());
      await page.reload();
      await page.waitForFunction(() => preferencesReady && state.gpu && state.list && state.frames > 2);
      assert.equal(await page.evaluate(() => state.cameraTour), null);
      await context.close();
    }
    {
      const { context, page } = await open({ saved: true });
      assert.equal(await page.evaluate(() => state.reduced), true);
      assert.equal(await page.locator('#motion').getAttribute('aria-pressed'), 'true');
      await context.close();
    }
    {
      const { context, page } = await open();
      await page.waitForFunction(() => state.cameraTour !== null);
      await page.waitForFunction(() => state.cameraTour === null, null, { timeout: 7000 });
      await context.close();
    }
    for (const action of ['click', 'drag', 'wheel', 'zoom']) {
      const { context, page } = await open();
      await page.waitForFunction(() => state.cameraTour !== null);
      if (action === 'click') await page.mouse.click(600, 400);
      if (action === 'drag') { await page.mouse.move(600, 400); await page.mouse.down(); await page.mouse.move(640, 420); await page.mouse.up(); }
      if (action === 'wheel') { await page.mouse.move(600, 400); await page.mouse.wheel(0, 100); }
      if (action === 'zoom') await page.locator('#zoom-in').click();
      await page.waitForFunction(() => state.cameraTour === null);
      await context.close();
    }
    {
      const first = await open();
      const id = await first.page.evaluate(() => allNodes[0].id);
      await first.context.close();
      const { context, page } = await open({ star: id });
      assert.deepEqual(await page.evaluate(() => [state.selected, state.cameraTour]), [id, null]);
      await context.close();
    }
    {
      const { context, page } = await open({ mobile: true });
      for (const selector of ['#overview', '#list-toggle', '#motion', '#ambient-toggle', '#refresh-data', '#basket-open', '#search', '#filter-toggle', '#nebula-palette', '#zoom-out', '#zoom-in', '#reset']) {
        const element = page.locator(selector);
        assert.equal(await element.isVisible(), true, selector + ' is not reachable');
        const box = await element.boundingBox();
        assert.ok(box && box.x >= 0 && box.y >= 0 && box.x + box.width <= 390 && box.y + box.height <= 844, selector + ' is outside the screen');
        if (selector !== '#search') assert.ok(box.width >= 40 && box.height >= 40, selector + ' is too small');
      }
      await page.locator('#filter-toggle').click();
      assert.equal(await page.locator('#scene-group').isVisible(), true);
      assert.equal(await page.locator('#scene-kind [data-kind="idea"]').isVisible(), true);
      await page.locator('#filter-toggle').click();
      await page.locator('#palette-home button').first().click();
      assert.equal(await page.locator('.palette-pop button').first().isVisible(), true);
      await page.locator('#search').fill('Alpha');
      assert.equal(await page.locator('#clear-search').isVisible(), true);
      await context.close();
    }
  } finally { await browser.close(); }
}

main().then(() => console.log('nebula behaviour: passed')).catch(error => { console.error(error); process.exitCode = 1; }).finally(() => fs.rmSync(root, { recursive: true, force: true }));
