// Checks the mockup as someone double-clicking it would see it (offline, from disk), then
// takes the phone screenshots in shots/.
//
//   node docs/architecture-map/atlas-mockup/build.mjs
//   node docs/architecture-map/atlas-mockup/shots.mjs
//
// One browser, one page at a time. Throwaway with the mockup (ATLAS-1).
import assert from 'node:assert/strict';
import { mkdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { chromium } from 'playwright';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const PAGE = pathToFileURL(path.join(HERE, 'index.html')).href;
const SHOTS = path.join(HERE, 'shots');
const model = JSON.parse(readFileSync(path.join(HERE, '..', 'model.json'), 'utf8'));
const content = JSON.parse(readFileSync(path.join(HERE, 'content.json'), 'utf8'));
const mod = (id) => model.modules.find((m) => m.id === id);
const squash = (text) => text.replace(/\s+/g, ' ').trim();

const PHONE = { width: 390, height: 844 };
const SIZES = [PHONE, { width: 320, height: 700 }, { width: 1280, height: 800 }];
const ROUTES = ['#/tree', ...model.modules.map((m) => `#/tree/${m.id}`), '#/book/M4.1', '#/book/M5.2', '#/ask/M5',
  '#/story/one-stocks-life/1', '#/story/one-stocks-life/2', '#/story/one-stocks-life/3', '#/ask/M4.1/price-feed',
  '#/ask/M4/changes-trades', '#/nowhere'];

const browser = await chromium.launch();
let checks = 0;

async function open(hash, { size = PHONE, theme = 'light', dpr = 1, motion = 'reduce' } = {}) {
  const context = await browser.newContext({ viewport: size, deviceScaleFactor: dpr, offline: true, reducedMotion: motion });
  const page = await context.newPage();
  const wrong = [];
  page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') wrong.push(m.text()); });
  page.on('pageerror', (e) => wrong.push(`page error: ${e.message}`));
  page.on('request', (r) => { if (r.url().split(/[?#]/)[0] !== PAGE) wrong.push(`request: ${r.url()}`); });
  await page.goto(`${PAGE}?theme=${theme}${hash}`);
  await page.waitForSelector('html[data-ready="true"]');
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(150);
  return { page, done: async () => { assert.deepEqual(wrong, [], `${hash}: errors or requests`); checks += 1; await context.close(); } };
}

/* nothing reaches past the screen, and no label is wider than its box */
const fits = (page) => page.evaluate(() => {
  const bad = [];
  const width = document.documentElement.clientWidth;
  if (document.documentElement.scrollWidth > width) bad.push(`page is ${document.documentElement.scrollWidth} px wide in ${width}`);
  for (const el of document.querySelectorAll('.pill, .chip, .leafcard, .btn, .asked button, .lt .txt')) {
    if (el.getClientRects().length && el.scrollWidth > el.clientWidth + 1) bad.push(`${el.className}: "${el.textContent.slice(0, 40)}" overflows`);
  }
  return bad;
});

/* WCAG 2.2's 24 px, for every control that is not a link inside a line of text */
const small = (page) => page.evaluate(() => [...document.querySelectorAll('main button, main summary, main .pill, main .chip, main .leafcard, .top a, .top button, .outline a')]
  .filter((el) => el.getClientRects().length && !el.classList.contains('skip'))
  .map((el) => ({ what: el.textContent.slice(0, 30), r: el.getBoundingClientRect() }))
  .filter(({ r }) => r.width < 24 || r.height < 24)
  .map(({ what, r }) => `${what} ${Math.round(r.width)}x${Math.round(r.height)}`));

// 1. every route, at three widths, in both themes, and in a wider font (CI's is wider: FIX-035)
for (const size of SIZES) {
  for (const theme of ['light', 'dark']) {
    for (const hash of ROUTES) {
      const { page, done } = await open(hash, { size, theme });
      assert.deepEqual(await fits(page), [], `${hash} ${size.width} ${theme}`);
      assert.deepEqual(await small(page), [], `${hash} ${size.width}: small targets`);
      if (theme === 'light') {
        await page.addStyleTag({ content: '* { letter-spacing: 0.06em !important; }' });
        await page.setViewportSize({ width: size.width, height: size.height - 1 }); // redraws
        await page.waitForTimeout(150);
        assert.deepEqual(await fits(page), [], `${hash} ${size.width} wider font`);
      }
      await done();
    }
  }
}

// 2. the content is the model's
{
  const { page, done } = await open('#/tree');
  const pills = await page.$$eval('.tree .pill', (els) => els.map((e) => [e.dataset.id, e.querySelector('.pnm').textContent, e.querySelectorAll('.dots i').length]));
  assert.deepEqual(pills.map((p) => p.join('|')).sort(),
    model.modules.map((m) => [m.id, m.short, m.submodules.length].join('|')).sort(), 'one branch a module, one leaf a sub-module');
  assert.ok(await page.$$eval('.tree > svg.wood path', (p) => p.length) > 15, 'the wood is drawn');
  await done();
}
{
  const { page, done } = await open('#/tree', { motion: 'no-preference' });
  const drawn = new Set(model.modules.map((m) => m.id));
  const moving = await page.$$eval('.tree > svg.flows circle.drift', (c) => c.map((e) => e.dataset.flow));
  assert.deepEqual(moving.sort(), model.flows.filter((f) => drawn.has(f.from) && drawn.has(f.to)).map((f) => `${f.from}>${f.to}`).sort(),
    'sap along every flow of the model between two branches');
  assert.equal(await page.$$eval('.tree > svg.flows path[data-flow]', (p) => p.length), 0, 'and no flow lines on the home tree');
  assert.equal(await page.isVisible('#motion'), true);
  await done();
}
{
  const { page, done } = await open('#/book/M4.1', { motion: 'no-preference' });
  assert.equal(await page.isVisible('#motion'), false, 'nothing moves in a chapter, so no Pause');
  await done();
}
{
  const { page, done } = await open('#/tree/M4');
  const cards = await page.$$eval('.leafcard', (els) => els.map((e) => [e.querySelector('.pid').textContent, e.querySelector('.nm').textContent, e.querySelector('.sum').textContent].join('|')));
  assert.deepEqual(cards, mod('M4').submodules.map((x) => [x.id, x.name, x.summary].join('|')));
  const told = await page.$$eval('.flowlist .what', (els) => els.map((e) => e.textContent));
  assert.deepEqual(told, model.flows.filter((f) => f.from === 'M4' || f.to === 'M4').map((f) => f.what));
  await done();
}
{
  const { page, done } = await open('#/book/M4.1');
  const flat = (nodes) => nodes.flatMap((n) => [squash(n.text), ...flat(n.children ?? [])]);
  const shown = await page.$$eval('.lt .txt', (els) => els.map((e) => {
    const copy = e.cloneNode(true);
    copy.querySelector('.mark')?.remove();
    return copy.textContent;
  }));
  assert.deepEqual(shown.map(squash), flat(mod('M4').submodules[0].logic), 'every node of the logic tree, in order');
  const table = await page.$$eval('.example-table tbody tr', (rows) => rows.map((r) => [...r.cells].map((c) => c.textContent)));
  assert.deepEqual(table, content.chapters['M4.1'].example.table.rows, 'the worked example, row by row');
  assert.match(await page.textContent('.reading'), /RL monthly forecast generation/);
  assert.match(await page.textContent('.reading'), /rl\.forecast_horizon_days/);
  assert.equal(await page.isVisible('#code'), false, 'the manager view hides code');
  await page.click('.voice button:has-text("Developer")');
  assert.equal(await page.isVisible('#code'), true);
  // folding hides a branch's lines and says so to a screen reader
  const lines = () => page.$$eval('.lt .txt', (els) => els.filter((e) => e.getClientRects().length).length);
  const all = await lines();
  await page.click('button:has-text("Fold all")');
  assert.equal(await lines(), 1, 'folded to the first line');
  assert.equal(await page.getAttribute('.lt .fold', 'aria-expanded'), 'false');
  await page.click('button:has-text("Unfold all")');
  assert.equal(await lines(), all);
  // a check's answer is hidden until asked for
  assert.equal(await page.isVisible('.check details p'), false);
  await page.click('.check summary');
  assert.equal(await page.isVisible('.check details p'), true);
  await done();
}
for (let n = 1; n <= 3; n += 1) {
  const { page, done } = await open(`#/story/one-stocks-life/${n}`);
  const step = model.traces[0].steps[n - 1];
  assert.equal(await page.textContent(`#stop-${n} .told`), step.text);
  assert.equal(await page.getAttribute('.stop.on', 'data-n'), String(n), 'the stop in the address is the one lit');
  const drawn = await page.$$eval('.stage svg.flows path[data-flow]', (els) => els.map((e) => e.dataset.flow));
  assert.deepEqual(drawn.sort(), [...(step.flows ?? [])].sort(), `stop ${n} draws the flows it names`);
  const lit = await page.$$eval('.stage .pill.lit', (els) => els.map((e) => e.dataset.id));
  const named = [...new Set(step.refs.filter((r) => /^M\d/.test(r)).map((r) => r.split('.')[0]))];
  assert.deepEqual(lit.sort(), named.sort(), `stop ${n} lights the modules it names`);
  await done();
}
{
  const { page, done } = await open('#/story/one-stocks-life/1');
  await page.click('.controls button:has-text("Next")');
  assert.equal(await page.getAttribute('.stop.on', 'data-n'), '2');
  assert.match(page.url(), /#\/story\/one-stocks-life\/2$/);
  await page.evaluate(() => document.getElementById('stop-3').scrollIntoView());
  await page.waitForFunction(() => document.querySelector('.stop.on')?.dataset.n === '3');
  await done();
}

// 3. the guide answers its two questions and no other
{
  const { page, done } = await open('#/ask/M4.1');
  for (const item of content.asked) {
    await page.click(`.asked button:has-text("${item.q}")`);
    assert.deepEqual(await page.$$eval('.answer li', (els) => els.map((e) => e.firstChild.textContent)), item.passages.map((p) => p.text));
    assert.deepEqual(await page.$$eval('.answer li .src', (els) => els.map((e) => e.textContent)), item.passages.map((p) => p.source), 'every passage names its source');
  }
  await page.fill('.askform input', 'what happens IF the price feed is down on the 1st');
  await page.press('.askform input', 'Enter');
  assert.equal(await page.$$eval('.answer li', (els) => els.length), content.asked[0].passages.length);
  // near misses of a written question are not that question
  for (const near of ['Is the price feed ever wrong?', 'What happens if the price feed is wrong on the 1st?',
    'What happens if the price feed is down on the 2nd?', 'price feed down']) {
    await page.fill('.askform input', near);
    await page.press('.askform input', 'Enter');
    assert.equal(await page.$$eval('.answer li', (els) => els.length), 0, `no guessed answer to "${near}"`);
    assert.match(await page.textContent('.answer'), /does not guess/);
  }
  await done();
}
{
  const { page, done } = await open('#/ask/M4/changes-trades');
  const item = content.asked.find((q) => q.id === 'changes-trades');
  assert.match(await page.textContent('main .lead'), /M4 Learning/, 'scoped to the module in the address');
  assert.deepEqual(await page.$$eval('.answer li', (els) => els.map((e) => e.firstChild.textContent)), item.passages.map((p) => p.text));
  await done();
}

// addresses: no dead end, and the address says what is shown
for (const hash of ['#/nowhere', '#/tree/M99', '#/book/M99.9']) {
  const { page, done } = await open(hash);
  assert.match(await page.textContent('main [role="status"]'), /not in this mockup/, hash);
  assert.equal(await page.$$eval('.tree .pill', (p) => p.length), 12, `${hash} still offers the tree`);
  assert.match(await page.title(), /^Not found/);
  await done();
}
{
  const { page, done } = await open('#/story/one-stocks-life/9');
  assert.match(page.url(), /#\/story\/one-stocks-life\/3$/, 'a stop past the end is the last one drawn, in the address too');
  assert.equal(await page.getAttribute('.stop.on', 'data-n'), '3');
  await done();
}
{
  const { page, done } = await open('#/tree/M4.1');
  assert.equal(await page.$$eval('.leafcard', (c) => c.length), mod('M4').submodules.length, 'a leaf under /tree opens its branch');
  await done();
}

// 4. keyboard, links, theme and motion
{
  const { page, done } = await open('#/tree', { size: SIZES[2] });
  await page.focus('.pill[data-id="M4"]');
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => location.hash === '#/tree/M4' && document.querySelector('.leafcard'));
  assert.equal(await page.evaluate(() => document.activeElement.id), 'main', 'focus moves to the new page');
  await page.click('.leafcard >> nth=0');
  await page.waitForFunction(() => location.hash === '#/book/M4.1' && document.querySelector('.lt'));
  await page.goBack();
  await page.waitForFunction(() => location.hash === '#/tree/M4' && document.querySelector('.leafcard'));
  assert.match(await page.title(), /^M4 Learning/);
  await page.click('#theme');
  assert.equal(await page.getAttribute('html', 'data-theme'), 'dark');
  assert.deepEqual([await page.textContent('#theme'), await page.getAttribute('#theme', 'aria-pressed')], ['Dark', 'true'], 'the toggle keeps its name and says it is on');
  assert.equal(await page.isVisible('#motion'), false, 'reduce motion: nothing to pause');
  assert.equal(await page.$$eval('circle.sap, animate, animateMotion', (a) => a.length), 0, 'reduce motion: no dot moves');
  await done();
}
{
  const { page, done } = await open('#/story/one-stocks-life/1');
  assert.ok(await page.$$eval('.stage svg.flows path[data-flow]', (p) => p.length) > 0);
  assert.equal(await page.$$eval('circle.sap', (c) => c.length), 0, 'reduce motion: no dot is left lying in a corner');
  await done();
}
{
  const { page, done } = await open('#/tree/M4', { motion: 'no-preference' });
  assert.ok(await page.$$eval('circle.sap > animate', (a) => a.length) === 3, 'sap moves along each flow of the branch');
  await page.click('#motion');
  assert.equal(await page.getAttribute('#motion', 'aria-pressed'), 'true');
  assert.equal(await page.$$eval('.flowlist svg', (els) => els.every((e) => e.animationsPaused())), true);
  await done();
}

// 5. the screenshots: a phone, twice the pixels, both themes
mkdirSync(SHOTS, { recursive: true });
const VIEWS = [
  ['1-tree', '#/tree', true],
  ['2-branch-m4', '#/tree/M4', true],
  ['3-chapter-m4-1', '#/book/M4.1', true],
  ['4-story-stop', '#/story/one-stocks-life/1', false],
  ['5-guide', '#/ask/M4.1/price-feed', true],
];
for (const theme of ['light', 'dark']) {
  for (const [name, hash, fullPage] of VIEWS) {
    // the dots of sap are shown stopped at one moment, so a picture holds them
    const { page, done } = await open(hash, { theme, dpr: 2, motion: 'no-preference' });
    await page.evaluate(() => document.querySelectorAll('svg').forEach((svg) => { svg.pauseAnimations(); svg.setCurrentTime(1.8); }));
    await page.screenshot({ path: path.join(SHOTS, `${name}-${theme}.png`), fullPage });
    await done();
  }
}

await browser.close();
console.log(`ok: ${checks} page checks passed, ${VIEWS.length * 2} screenshots in ${path.relative(process.cwd(), SHOTS)}`);
