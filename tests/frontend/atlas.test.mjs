/**
 * ATLAS-2: the committed Atlas in a real browser, opened from disk with the network off, as
 * someone double-clicking the file would. Every page records its console errors and every
 * request; a test that leaves either behind fails.
 *
 *   node --test tests/frontend/atlas.test.mjs
 *
 * What the page should say is worked out here from the model inside it.
 */
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { chromium } from 'playwright';

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const PAGE = pathToFileURL(path.join(REPO, 'docs', 'architecture-map', 'atlas.html')).href;
const DESIGN = readFileSync(path.join(REPO, 'docs', 'architecture-map', 'DESIGN.md'), 'utf8');
const SLOW = { timeout: 180_000 };
const PHONE = [390, 844];
const NARROW = [320, 700];
const WIDE = [1280, 800];
const WIDEST = [2200, 1200];

let browser;
before(async () => { browser = await chromium.launch(); });
after(async () => { await browser?.close(); });

async function open(t, { hash = '#/tree', size = PHONE, motion = false } = {}) {
  const context = await browser.newContext({
    viewport: { width: size[0], height: size[1] }, offline: true,
    reducedMotion: motion ? 'no-preference' : 'reduce',
  });
  const page = await context.newPage();
  const wrong = [];
  const asked = [];
  page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) wrong.push(m.text().slice(0, 300)); });
  page.on('pageerror', (e) => wrong.push(`page error: ${e.message}`));
  page.on('request', (r) => asked.push(r.url()));
  t.after(async () => { await context.close(); });
  await page.goto(PAGE + hash);
  await page.waitForSelector('html[data-ready="true"]', { timeout: 60_000 });
  const clean = () => {
    assert.deepEqual(wrong, [], 'console errors');
    assert.deepEqual(asked.filter((u) => u.split(/[?#]/)[0] !== PAGE), [],
      'the page asks for nothing but itself');
  };
  return { page, clean };
}

const renders = (page) => page.evaluate(() => Number(document.documentElement.dataset.renders));
const drawnAfter = (page, count) => page.waitForFunction(
  (n) => Number(document.documentElement.dataset.renders) > n, count, { timeout: 30_000 });
/** Goes to another address and waits until it is drawn. */
async function go(page, hash) {
  const count = await renders(page);
  await page.evaluate((to) => { window.location.hash = to; }, hash);
  await drawnAfter(page, count);
}
const view = (page) => page.evaluate(() => document.documentElement.dataset.view);
const hashNow = (page) => page.evaluate(() => window.location.hash);
const model = (page) => page.evaluate(() => JSON.parse(document.getElementById('model').textContent));
const squash = (text) => text.replace(/\s+/g, ' ').trim();
const sorted = (list) => [...list].sort();
const partsOf = (inside) => inside.modules.flatMap((m) => m.submodules);
const chaptersOf = (inside) => [...inside.modules.map((m) => m.id), ...partsOf(inside).map((s) => s.id)];

// -- the tree ---------------------------------------------------------------------------------

test('it opens from disk, offline: one tree with every branch, leaf, fruit and root', SLOW, async (t) => {
  const { page, clean } = await open(t, { size: WIDE });
  const inside = await model(page);
  assert.equal(await page.title(), 'Tree · StockAgent Atlas');
  const pills = await page.$$eval('.tree .pill', (els) => els.map((e) => [
    e.dataset.id, e.querySelector('.pnm').textContent, e.querySelectorAll('.dots i').length,
    e.getAttribute('href')]));
  assert.deepEqual(sorted(pills.map((p) => p.join('|'))), sorted(inside.modules
    .map((m) => [m.id, m.short, m.submodules.length, `#/tree/${m.id}`].join('|'))));
  assert.equal(await page.locator('.tree .pill .dots i').count(), partsOf(inside).length);
  assert.equal(partsOf(inside).length, 52, '52 leaves');
  assert.equal(inside.modules.length, 12, '12 branches');
  // the fruit and the root tips are leaves: each opens its own chapter
  const curated = await page.evaluate(() => JSON.parse(document.getElementById('atlas').textContent));
  assert.deepEqual(await page.$$eval('[data-fruit]', (els) => els.map((e) => [e.textContent, e.getAttribute('href')])),
    curated.fruit.map((id) => [partsOf(inside).find((s) => s.id === id).name, `#/book/${id}`]));
  const data = inside.modules.find((m) => m.id === 'M2');
  assert.deepEqual(await page.$$eval('[data-root]', (els) => els.map((e) => [e.textContent, e.getAttribute('href')])),
    data.submodules.map((s) => [s.name, `#/book/${s.id}`]));
  assert.ok(await page.locator('.tree > svg.wood path').count() > 15, 'the wood is drawn');
  // the tiers stand as the curated file lists them: top first, each label above the next
  const labels = await page.$$eval('.tierlabel', (els) => els.map((e) => [e.textContent, e.getBoundingClientRect().top]));
  assert.deepEqual(labels.map((l) => l[0]), curated.tiers.map((tier) => tier.label));
  labels.slice(1).forEach(([, top], i) => assert.ok(top > labels[i][1]));
  assert.match(await page.locator('.stamp').textContent(), new RegExp(`read at ${inside.stamp.commit.slice(0, 7)}`));
  clean();
});

test('unfold a branch, open a leaf, and Back and Forward move through them', SLOW, async (t) => {
  const { page, clean } = await open(t);
  const inside = await model(page);
  const m4 = inside.modules.find((m) => m.id === 'M4');
  let count = await renders(page);
  await page.click('.pill[data-id="M4"]');
  await drawnAfter(page, count);
  assert.equal(await hashNow(page), '#/tree/M4');
  assert.equal(await page.title(), 'M4 Learning branch · StockAgent Atlas');
  // the branch is shown alone, the rest only in the faded thumbnail
  assert.equal(await page.locator('.tree').count(), 0);
  assert.equal(await page.locator('.thumb svg').getAttribute('aria-label'), 'Where you are in the tree: M4 Learning');
  // the thumbnail stands at the top right, on a phone and on a wide screen
  for (const size of [PHONE, WIDE]) {
    await page.setViewportSize({ width: size[0], height: size[1] });
    const [thumb, eyebrow] = await Promise.all(['.unfold-top .thumb', '.unfold-top .eyebrow']
      .map((q) => page.locator(q).boundingBox()));
    assert.ok(Math.abs(thumb.y - eyebrow.y) < 24, `${size[0]}: beside the top line (${thumb.y} vs ${eyebrow.y})`);
    assert.ok(thumb.x > eyebrow.x + 150, `${size[0]}: on the right`);
  }
  await page.setViewportSize({ width: PHONE[0], height: PHONE[1] });
  const cards = await page.$$eval('.leafcard', (els) => els.map((e) => [
    e.querySelector('.pid').textContent, e.querySelector('.nm').textContent,
    e.querySelector('.sum').textContent, e.getAttribute('href')].join('|')));
  assert.deepEqual(cards, m4.submodules.map((s) => [s.id, s.name, s.summary, `#/book/${s.id}`].join('|')));
  const told = await page.$$eval('.flowlist .what', (els) => els.map((e) => e.textContent));
  assert.deepEqual(told, inside.flows.filter((f) => f.from === 'M4' || f.to === 'M4').map((f) => f.what));
  assert.ok(await page.locator('.branch > svg path').count() > m4.submodules.length, 'the stem and its twigs');
  assert.equal(await page.locator('.flowlist li path.arrow').count(), told.length, 'each flow has its arrowhead');
  // and its two ends are named from its own ends, in order
  assert.deepEqual(await page.$$eval('.flowlist li', (els) => els.map((e) => e.dataset.flow)),
    inside.flows.filter((f) => f.from === 'M4' || f.to === 'M4').map((f) => `${f.from}>${f.to}`));
  count = await renders(page);
  await page.click('.leafcard >> text=Monthly forecast');
  await drawnAfter(page, count);
  assert.equal(await hashNow(page), '#/book/M4.1');
  assert.equal(await page.title(), 'M4.1 Monthly forecast · StockAgent Atlas');
  assert.equal(await page.locator('.outline a[aria-current="page"]').textContent(), 'M4.1 Monthly forecast');
  count = await renders(page);
  await page.goBack();
  await drawnAfter(page, count);
  assert.equal(await view(page), 'branch');
  count = await renders(page);
  await page.goForward();
  await drawnAfter(page, count);
  assert.equal(await hashNow(page), '#/book/M4.1');
  // the module's own chapter is reached from the branch and lists its leaves
  await go(page, '#/tree/M4');
  count = await renders(page);
  await page.click('text=Read the M4 chapter');
  await drawnAfter(page, count);
  assert.equal(await hashNow(page), '#/book/M4');
  assert.equal(await page.locator('.reading .leafcard').count(), m4.submodules.length);
  // a leaf's own address lights it on its branch
  await go(page, '#/tree/M4.3');
  assert.equal(await page.locator('.leafcard.lit .pid').textContent(), 'M4.3');
  clean();
});

// -- the Book ----------------------------------------------------------------------------------

test('every module and sub-module has a chapter, and no link in the Atlas leads nowhere', SLOW, async (t) => {
  const { page, clean } = await open(t, { hash: '#/tree?v=dev' });
  const inside = await model(page);
  const chapters = chaptersOf(inside);
  assert.equal(chapters.length, 64);
  const hashes = new Set();
  const files = new Set();
  const gather = async () => {
    for (const href of await page.$$eval('a[href]', (els) => els.map((e) => e.getAttribute('href')))) {
      if (href.startsWith('#')) hashes.add(href);
      else files.add(href);
    }
  };
  const name = (id) => inside.modules.find((m) => m.id === id)?.name
    ?? partsOf(inside).find((s) => s.id === id).name;
  await gather();
  for (const id of chapters) {
    await go(page, `#/book/${id}`);
    assert.equal(await view(page), 'chapter', id);
    assert.equal(await page.locator('main h1').textContent(), `${id} ${name(id)}`);
    assert.equal(await page.locator('.outline a[aria-current="page"]').count(), 1, `${id}: you are here`);
    assert.equal(await page.locator('.thumb').count(), 1, id);
    await gather();
  }
  for (const hash of ['#/book/shared', ...inside.modules.map((m) => `#/tree/${m.id}`)]) {
    await go(page, hash);
    await gather();
  }
  // no link leaves the repository, and each one into it names a file or folder the model knows
  const known = new Set([...inside.files.map((f) => f.path), ...partsOf(inside).flatMap((s) => s.files),
    ...inside.routes.map((r) => r.file), ...partsOf(inside).flatMap((s) => s.code.map((c) => c.split('::')[0]))]);
  for (const href of files) {
    assert.ok(href.startsWith('../../'), href);
    const file = decodeURIComponent(href.slice('../../'.length));
    assert.ok(known.has(file), href);
    assert.ok(existsSync(path.join(REPO, file)),
      `broken link ${href}; rebuild: cd tools/architecture_map/atlas && npm ci && npm run build`);
  }
  assert.ok(files.size > 250, `${files.size} links to files`);
  // only the skip link is not an address of the Atlas; every other one opens something
  assert.deepEqual([...hashes].filter((h) => !h.startsWith('#/')), ['#main']);
  const addresses = [...hashes].filter((h) => h.startsWith('#/'));
  assert.ok(addresses.length > 70, `${addresses.length} addresses`);
  for (const id of chapters) assert.ok(hashes.has(`#/book/${id}`), `no link opens the chapter ${id}`);
  for (const hash of addresses) {
    if (hash === (await hashNow(page)).replace('?v=dev', '')) continue;
    await go(page, hash);
    assert.ok(['tree', 'branch', 'chapter', 'shared'].includes(await view(page)), hash);
  }
  clean();
});

test('a chapter shows what the model says: when, stores, settings and code', SLOW, async (t) => {
  const { page, clean } = await open(t, { hash: '#/tree?v=dev' });
  const inside = await model(page);
  const production = new Map(inside.production.filter((p) => p.key).map((p) => [p.key, p]));
  const asText = (v) => (v === null ? 'none' : typeof v === 'string' ? v : JSON.stringify(v));
  for (const id of chaptersOf(inside)) {
    const module = inside.modules.find((m) => m.id === id);
    const part = module ?? partsOf(inside).find((s) => s.id === id);
    const ids = new Set(module ? [id, ...module.submodules.map((s) => s.id)] : [id]);
    await go(page, `#/book/${id}`);
    const shown = await page.evaluate(() => ({
      lead: document.querySelector('.reading .lead').textContent,
      jobs: [...document.querySelectorAll('.whenbox')].map((e) => [e.dataset.job,
        [...e.querySelectorAll('.rings svg')].map((r) => r.dataset.time).join(',')]),
      reach: [...document.querySelectorAll('[data-reach]')].map((e) => e.dataset.reach),
      stores: [...document.querySelectorAll('.cards > li')].map((li) => [li.dataset.store,
        li.querySelector('.how').textContent, [...li.querySelectorAll('.uses li > *')]
          .map((a) => a.getAttribute('href') ?? a.textContent)]),
      settings: [...document.querySelectorAll('.settings tbody tr')].map((tr) => [tr.dataset.key,
        tr.cells[1].textContent, tr.cells[2].textContent]),
      python: [...document.querySelectorAll('[data-list="python"] a')].map((a) => a.textContent),
      refs: [...document.querySelectorAll('[data-list="refs"] a')].map((a) => a.textContent),
      routes: [...document.querySelectorAll('[data-list="routes"] code')].map((c) => c.textContent),
    }));
    assert.equal(shown.lead, part.summary, id);
    const jobs = inside.jobs.filter((j) => ids.has(j.module));
    assert.deepEqual(sorted(shown.jobs.map((j) => j.join(' '))),
      sorted(jobs.map((j) => `${j.id} ${j.schedule.time.split(',').map((x) => x.trim()).join(',')}`)), `${id} jobs`);
    assert.deepEqual(sorted(shown.reach), sorted(inside.jobs
      .filter((j) => !ids.has(j.module) && j.lights.some((l) => ids.has(l))).map((j) => j.id)), `${id} reach`);
    const stores = inside.stores.filter((s) => [...s.readers, ...s.writers].some((w) => ids.has(w)));
    assert.deepEqual(shown.stores.map((s) => s[0]), stores.map((s) => s.id), `${id} stores`);
    for (const [storeId, how, uses] of shown.stores) {
      const store = stores.find((s) => s.id === storeId);
      const reads = store.readers.some((w) => ids.has(w));
      const writes = store.writers.some((w) => ids.has(w));
      assert.equal(how, reads && writes ? 'Reads and writes' : writes ? 'Writes' : 'Reads', `${id} ${storeId}`);
      // a part links to its chapter; an outside party has none, so it is only named
      const outside = new Map(inside.externals.map((e) => [e.id, e.name]));
      assert.deepEqual(sorted(uses), sorted([...new Set([...store.readers, ...store.writers])]
        .filter((w) => !ids.has(w)).map((w) => outside.get(w) ?? `#/book/${w}`)), `${id} ${storeId}`);
    }
    const keys = new Set(partsOf(inside).filter((s) => ids.has(s.id)).flatMap((s) => s.config));
    assert.deepEqual(sorted(shown.settings.map((s) => s[0])), sorted(keys), `${id} settings`);
    for (const [key, standard, live] of shown.settings) {
      assert.equal(standard, asText(inside.switches.find((s) => s.key === key).default), `${id} ${key}`);
      const stated = production.get(key);
      assert.equal(live, stated ? `${asText(stated.value)} (${stated.source}, ${stated.as_of})`
        : 'none stated in KT section 1', `${id} ${key}`);
    }
    assert.deepEqual(shown.python, part.python_files, `${id} files`);
    assert.deepEqual(shown.refs, module ? [] : part.code, `${id} functions`);
    assert.deepEqual(shown.routes, module ? [] : inside.routes.filter((r) => r.module === id)
      .map((r) => `${r.method} ${r.path}`), `${id} routes`);
    // words are said where there is nothing to list
    if (!jobs.length) assert.match(await page.locator('.reading').textContent(), /No scheduled job of its own|lists no scheduled job/, id);
    if (!stores.length) assert.match(await page.locator('.reading').textContent(), /names no store/, id);
    if (!keys.size) assert.match(await page.locator('.reading').textContent(), /names no setting/, id);
  }
  clean();
});

test('a deep link opens its section, and the voice follows the address and is kept', SLOW, async (t) => {
  const { page, clean } = await open(t, { hash: '#/book/M4/io', size: WIDE });
  const bar = await page.locator('.top').evaluate((el) => el.getBoundingClientRect().bottom);
  const place = (selector) => page.locator(selector).evaluate((el) => ({
    top: el.getBoundingClientRect().top, scrolled: window.scrollY,
    left: document.scrollingElement.scrollHeight - window.innerHeight - window.scrollY }));
  const long = await place('#sec-io');
  assert.ok(long.top >= bar - 1 && long.top < bar + 80, `the heading stands under the bar (${long.top}, bar ${bar})`);
  // a section near the end of a page scrolls as far as the page goes, and is on the screen
  await go(page, '#/book/M4.2/settings');
  const end = await place('#sec-settings');
  assert.ok(end.top >= bar - 1 && end.top < 800 && end.scrolled > 0 && (end.top < bar + 80 || end.left <= 1),
    `the heading is shown (${JSON.stringify(end)})`);
  // manager voice: no code, and it says how to see it
  await go(page, '#/book/M4.1/code');
  assert.equal(await page.locator('#sec-code').isVisible(), false);
  assert.match(await page.locator('.manager-only').textContent(), /choose Developer/);
  // a module with no files outside its parts says where its code is, in either voice
  await go(page, '#/book/M1/code');
  assert.equal(await page.locator('#sec-code').count(), 0);
  assert.match(await page.locator('.reading').textContent(), /belongs to one of its parts: open a part/);
  await go(page, '#/book/M4.1/why');
  assert.ok(await page.locator('.later.asked').isVisible(), 'a part not written yet says so');
  // the developer address shows the code, and the choice is kept for the next page
  await go(page, '#/book/M4.1/code?v=dev');
  assert.equal(await page.locator('#sec-code').isVisible(), true);
  assert.equal(await page.locator('.voice button[aria-pressed="true"]').textContent(), 'Developer');
  assert.equal(await page.locator('.manager-only').count() ? await page.locator('.manager-only').isVisible() : false, false);
  await go(page, '#/book/M4.2');
  assert.equal(await hashNow(page), '#/book/M4.2?v=dev', 'the address says the voice it is shown in');
  assert.equal(await page.locator('#sec-code').isVisible(), true);
  await page.click('.voice button:has-text("Manager")');
  assert.equal(await hashNow(page), '#/book/M4.2');
  assert.equal(await page.locator('#sec-code').isVisible(), false);
  // Back to an address that says developer shows it so, and the reader's own choice stays
  // kept; Forward shows the page as the manager left it
  const voice = () => page.evaluate(() => [document.documentElement.dataset.voice, window.location.hash]);
  let count = await renders(page);
  await page.goBack();
  await drawnAfter(page, count);
  assert.equal((await voice())[0], 'developer');
  assert.equal(await page.evaluate(() => localStorage.getItem('atlas-voice')), 'manager');
  count = await renders(page);
  await page.goForward();
  await drawnAfter(page, count);
  assert.deepEqual(await voice(), ['manager', '#/book/M4.2']);
  await page.reload();
  await page.waitForSelector('html[data-ready="true"]');
  assert.equal(await page.evaluate(() => document.documentElement.dataset.voice), 'manager');
  // a developer address shows the developer voice without keeping it for the reader
  await go(page, '#/book/M4.3?v=dev');
  await page.evaluate(() => history.replaceState(null, '', '#/book/M4.3'));
  await page.reload();
  await page.waitForSelector('html[data-ready="true"]');
  assert.equal(await page.evaluate(() => document.documentElement.dataset.voice), 'manager');
  // the developer voice the reader chose survives a reload on an address without it
  await page.click('.voice button:has-text("Developer")');
  await page.evaluate(() => history.replaceState(null, '', '#/book/M4.1'));
  await page.reload();
  await page.waitForSelector('html[data-ready="true"]');
  assert.equal(await page.evaluate(() => document.documentElement.dataset.voice), 'developer');
  assert.equal(await hashNow(page), '#/book/M4.1?v=dev');
  clean();
});

test('a blocked store loses only the choice', SLOW, async (t) => {
  const context = await browser.newContext({ offline: true, reducedMotion: 'reduce' });
  await context.addInitScript(() => {
    Object.defineProperty(window, 'localStorage', { get() { throw new Error('blocked'); } });
  });
  const page = await context.newPage();
  const wrong = [];
  page.on('pageerror', (e) => wrong.push(e.message));
  t.after(async () => { await context.close(); });
  await page.goto(`${PAGE}#/book/M4.1?v=dev`);
  await page.waitForSelector('html[data-ready="true"]');
  await page.click('#theme');
  await page.click('.voice button:has-text("Manager")');
  assert.equal(await page.evaluate(() => document.documentElement.dataset.theme), 'dark');
  assert.deepEqual(wrong, []);
});

test('there is no dead end: an unknown address or an unbuilt part shows the tree and says so', SLOW, async (t) => {
  const { page, clean } = await open(t, { hash: '#/nowhere' });
  for (const hash of ['#/nowhere', '#/tree/M99', '#/book/M99.9', '#/book/M4.1/bogus']) {
    if (hash !== '#/nowhere') await go(page, hash);
    assert.match(await page.locator('main [role="status"]').textContent(), /was not found/, hash);
    assert.equal(await page.locator('.tree .pill').count(), 12, `${hash} still offers the tree`);
    assert.equal(await page.title(), 'Not found · StockAgent Atlas', hash);
  }
  await go(page, '#/story/one-stocks-life/3');
  assert.match(await page.locator('main [role="status"]').textContent(), /Stories are not built yet/);
  await go(page, '#/ask/M4.1');
  assert.match(await page.locator('main [role="status"]').textContent(), /guide is not built yet/);
  assert.equal(await page.locator('.tree .pill').count(), 12);
  clean();
});

// -- keyboard and search ----------------------------------------------------------------------

const focused = (page) => page.evaluate(() => {
  const el = document.activeElement;
  const style = getComputedStyle(el);
  return {
    id: el.id, tag: el.tagName, cls: String(el.getAttribute('class') ?? ''),
    text: el.textContent.trim().replace(/\s+/g, ' ').slice(0, 60),
    ring: (style.outlineStyle !== 'none' && parseFloat(style.outlineWidth) >= 2)
      || style.boxShadow !== 'none',
  };
});

/** Tabs until the focus is on what `wanted` says, with a visible ring at each step. */
async function tabTo(page, wanted, limit = 60) {
  for (let i = 0; i < limit; i += 1) {
    await page.keyboard.press('Tab');
    const now = await focused(page);
    assert.ok(now.ring, `focus is visible on ${now.tag} ${now.text}`);
    if (wanted(now)) return now;
  }
  throw new Error('the keyboard never reached it');
}

test('the sticky bar never hides what the keyboard focuses', SLOW, async (t) => {
  for (const size of [PHONE, WIDE]) {
    const { page, clean } = await open(t, { hash: '#/book/M4.1?v=dev', size });
    const bar = () => page.locator('.top').evaluate((el) => el.getBoundingClientRect().bottom);
    await page.evaluate(() => window.scrollTo(0, document.scrollingElement.scrollHeight));
    await page.locator('.stamp').click();
    let seen = 0;
    for (let i = 0; i < 60; i += 1) {
      await page.keyboard.press('Shift+Tab');
      const at = await page.evaluate(() => {
        const el = document.activeElement;
        return { inBar: Boolean(el.closest('.top, .skip')) || el.tagName === 'BODY',
          main: el.id === 'main', top: el.getBoundingClientRect().top,
          what: el.textContent.trim().slice(0, 40) };
      });
      if (at.inBar || at.main) break;
      seen += 1;
      assert.ok(at.top >= await bar() - 1, `${size[0]}: "${at.what}" is under the bar (${at.top})`);
    }
    assert.ok(seen > 20, `only ${seen} stops`);
    // focusing a control of the bar leaves the page where it is
    await page.evaluate(() => window.scrollTo(0, 600));
    const before_ = await page.evaluate(() => window.scrollY);
    await page.evaluate(() => document.getElementById('theme').focus());
    await page.waitForTimeout(100);
    assert.equal(await page.evaluate(() => window.scrollY), before_, `${size[0]}: the bar moved the page`);
    clean();
  }
});

test('after a deep link, the next Tab goes on from that section', SLOW, async (t) => {
  // the stores are followed by links to the parts that use them
  const { page, clean } = await open(t, { hash: '#/book/M4/io', size: PHONE });
  const focusedIs = (id) => page.evaluate((to) => document.activeElement.id === to, id);
  assert.ok(await focusedIs('sec-io'), 'the section takes the focus');
  const before_ = await page.evaluate(() => window.scrollY);
  await page.keyboard.press('Tab');
  const next = await page.evaluate(() => {
    const el = document.activeElement;
    const heading = document.getElementById('sec-io');
    return { follows: Boolean(heading.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING),
      scrolled: window.scrollY };
  });
  assert.ok(next.follows, 'Tab moved on, not back to the top');
  assert.ok(next.scrolled >= before_ - 1, `the page jumped from ${before_} to ${next.scrolled}`);
  // a leaf's own address focuses its card
  await go(page, '#/tree/M5.4');
  assert.match(await page.evaluate(() => document.activeElement.textContent), /^M5\.4/);
  clean();
});

test('the keyboard reaches every way in: skip link, a branch, a leaf and the voice', SLOW, async (t) => {
  const { page, clean } = await open(t, { size: WIDE });
  await page.keyboard.press('Tab');
  assert.equal((await focused(page)).text, 'Skip to the page');
  await page.keyboard.press('Enter');
  assert.equal((await focused(page)).id, 'main');
  assert.equal(await view(page), 'tree', 'the skip link keeps the address');
  await tabTo(page, (f) => f.cls.includes('pill') && f.text.startsWith('M5'));
  let count = await renders(page);
  await page.keyboard.press('Enter');
  await drawnAfter(page, count);
  assert.equal(await hashNow(page), '#/tree/M5');
  assert.equal((await focused(page)).id, 'main', 'the new page takes the focus');
  await tabTo(page, (f) => f.cls.includes('leafcard') && f.text.startsWith('M5.2'));
  count = await renders(page);
  await page.keyboard.press('Enter');
  await drawnAfter(page, count);
  assert.equal(await hashNow(page), '#/book/M5.2');
  const developer = await tabTo(page, (f) => f.text === 'Developer');
  assert.equal(developer.tag, 'BUTTON');
  await page.keyboard.press('Enter');
  assert.equal(await page.evaluate(() => document.documentElement.dataset.voice), 'developer');
  clean();
});

test('Ctrl-K searches each kind of thing and opens it where it is shown', SLOW, async (t) => {
  const { page, clean } = await open(t, { size: WIDE });
  const inside = await model(page);
  const openSearch = async () => {
    await page.keyboard.press('Control+k');
    await page.waitForSelector('dialog#search[open]');
    assert.equal((await focused(page)).id, 'search-input');
  };
  const choose = async (query, kind) => {
    await openSearch();
    await page.fill('#search-input', query);
    const count = await renders(page);
    await page.locator(`.results a[data-kind="${kind}"]`).first().click();
    await drawnAfter(page, count);
    assert.equal(await page.locator('dialog#search[open]').count(), 0, 'the dialog closes');
  };
  await openSearch();
  await page.fill('#search-input', 'zzzz-nothing');
  assert.match(await page.locator('.count').textContent(), /Nothing matches/);
  await page.keyboard.press('Escape');
  // a module and a sub-module
  await choose('Portfolio', 'module');
  assert.equal(await hashNow(page), '#/book/M5');
  await choose('Monthly forecast', 'part');
  assert.equal(await hashNow(page), '#/book/M4.1');
  // a setting is on its part's chapter
  await choose('advisor.exit_rule', 'setting');
  assert.ok(await page.locator('.settings tr[data-key="advisor.exit_rule"]').isVisible());
  // a job
  const job = inside.jobs.find((j) => j.id === 'rl_daily_review');
  await choose(job.name, 'job');
  assert.ok(await page.locator('.whenbox[data-job="rl_daily_review"]').isVisible());
  // a route and a file are code: they open in the developer voice, where they are shown
  const route = inside.routes.find((r) => r.method === 'POST');
  await choose(`${route.method} ${route.path}`, 'route');
  assert.equal(await page.evaluate(() => document.documentElement.dataset.voice), 'developer');
  assert.ok(await page.locator(`[data-list="routes"] code`, { hasText: `${route.method} ${route.path}` }).first().isVisible());
  const file = partsOf(inside).find((s) => s.python_files.length > 2).python_files[2];
  await choose(file, 'file');
  assert.ok(await page.locator('[data-list="python"] a', { hasText: file }).first().isVisible());
  const shared = inside.shared.python_files.find((f) => f.includes('check_'));
  await choose(shared, 'file');
  assert.equal(await view(page), 'shared');
  assert.ok(await page.locator('[data-list="python"] a', { hasText: shared }).first().isVisible());
  // Enter takes the first result, the arrows move among them
  await openSearch();
  await page.fill('#search-input', 'daily review');
  const results = await page.locator('.results a').allTextContents();
  assert.ok(results.length > 1);
  assert.match(await page.locator('.count').textContent(), /result/);
  await page.keyboard.press('ArrowDown');
  assert.equal(squash((await focused(page)).text), squash(results[0]).slice(0, 60));
  await page.keyboard.press('ArrowDown');
  assert.equal(squash((await focused(page)).text), squash(results[1]).slice(0, 60));
  await page.keyboard.press('ArrowUp');
  await page.keyboard.press('ArrowUp');
  assert.equal((await focused(page)).id, 'search-input');
  await page.fill('#search-input', 'M9.1');
  let count = await renders(page);
  await page.keyboard.press('Enter');
  await drawnAfter(page, count);
  assert.match(await hashNow(page), /^#\/book\/M9\.1/);
  // the same address chosen again is drawn again, and the dialog still closes
  count = await renders(page);
  await openSearch();
  await page.fill('#search-input', 'M9.1');
  await page.keyboard.press('Enter');
  await drawnAfter(page, count);
  assert.equal(await page.locator('dialog#search[open]').count(), 0);
  // Escape gives the focus back to what opened it; so does Close
  await page.locator('#search-open').focus();
  await page.keyboard.press('Enter');
  await page.waitForSelector('dialog#search[open]');
  await page.keyboard.press('Escape');
  await page.waitForSelector('dialog#search[open]', { state: 'detached' }).catch(() => {});
  assert.equal(await page.locator('dialog#search[open]').count(), 0);
  assert.equal((await focused(page)).id, 'search-open');
  await page.click('#search-open');
  await page.click('dialog .btn');
  assert.equal(await page.locator('dialog#search[open]').count(), 0);
  // a click on the box's own edge keeps it open; one on the dimmed page closes it
  await page.click('#search-open');
  const box = await page.locator('dialog#search').boundingBox();
  await page.mouse.click(box.x + 5, box.y + 5);
  assert.equal(await page.locator('dialog#search[open]').count(), 1);
  await page.mouse.click(5, 790);
  assert.equal(await page.locator('dialog#search[open]').count(), 0);
  // a setting found by its variable shows the variable, in either voice
  const withEnv = inside.switches.find((s) => s.env);
  await openSearch();
  await page.fill('#search-input', withEnv.env);
  assert.match(await page.locator(`.results a[data-id="${withEnv.key}"]`).textContent(), new RegExp(`env ${withEnv.env}`));
  await page.keyboard.press('Escape');
  clean();
});

// -- themes and motion --------------------------------------------------------------------

const paper = (theme) => {
  const [, light, dark] = /^\| `--paper` [^|\n]*\| `(#[0-9a-f]{6})` \| `(#[0-9a-f]{6})` \|$/m.exec(DESIGN);
  const hex = theme === 'dark' ? dark : light;
  return `rgb(${[1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)).join(', ')})`;
};

test('light first; Dark takes DESIGN.md’s colours, and the choice is kept', SLOW, async (t) => {
  const { page, clean } = await open(t);
  const background = () => page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  assert.equal(await background(), paper('light'));
  await page.click('#theme');
  assert.equal(await background(), paper('dark'));
  assert.equal(await page.locator('#theme').getAttribute('aria-pressed'), 'true');
  assert.equal(await page.locator('meta[name="color-scheme"]').getAttribute('content'), 'dark');
  await page.reload();
  await page.waitForSelector('html[data-ready="true"]');
  assert.equal(await background(), paper('dark'));
  await page.click('#theme');
  assert.equal(await background(), paper('light'));
  clean();
});

test('with motion, sap moves along the flows and Pause stops it', SLOW, async (t) => {
  const { page, clean } = await open(t, { motion: true, size: WIDE });
  const inside = await model(page);
  const drawn = new Set(inside.modules.map((m) => m.id));
  const moving = await page.$$eval('.tree > svg.flows circle.drift', (els) => els.map((e) => e.dataset.flow));
  assert.deepEqual(sorted(moving), sorted(inside.flows.filter((f) => drawn.has(f.from) && drawn.has(f.to))
    .map((f) => `${f.from}>${f.to}`)), 'sap along every flow between two branches');
  assert.equal(await page.locator('.tree > svg.flows path').count(), 0, 'and no flow lines on the home tree');
  assert.match(await page.locator('.hint').textContent(), /moving dots/);
  const where = () => page.evaluate(() => [...document.querySelectorAll('circle.sap')]
    .map((c) => { const r = c.getBoundingClientRect(); return `${r.x.toFixed(1)},${r.y.toFixed(1)}`; }).join(' '));
  const first = await where();
  await page.waitForTimeout(700);
  assert.notEqual(await where(), first, 'the dots travel');
  assert.equal(await page.locator('#motion').isVisible(), true);
  await page.click('#motion');
  assert.equal(await page.locator('#motion').getAttribute('aria-pressed'), 'true');
  await page.waitForTimeout(200);
  const held = await where();
  await page.waitForTimeout(700);
  assert.equal(await where(), held, 'paused, nothing moves');
  // Pause holds on the next view too, and is not offered where nothing moves
  await go(page, '#/tree/M4');
  assert.ok(await page.evaluate(() => [...document.querySelectorAll('main svg')]
    .filter((s) => s.querySelector('animate')).every((s) => s.animationsPaused())));
  assert.equal(await page.locator('#motion').isVisible(), true);
  await page.click('#motion');
  assert.equal(await page.locator('#motion').getAttribute('aria-pressed'), 'false');
  assert.equal(await page.locator('.flowlist circle.sap').count(),
    inside.flows.filter((f) => f.from === 'M4' || f.to === 'M4').length);
  await go(page, '#/book/M4.1');
  assert.equal(await page.locator('#motion').isVisible(), false, 'nothing moves in a chapter');
  clean();
});

test('with “reduce motion” nothing moves and no dot is left lying', SLOW, async (t) => {
  const { page, clean } = await open(t, { motion: false });
  const none = () => page.$$eval('circle.sap, animate, animateMotion', (els) => els.length);
  assert.equal(await none(), 0);
  assert.equal(await page.locator('#motion').isVisible(), false);
  assert.doesNotMatch(await page.locator('.hint').textContent(), /dots/);
  await go(page, '#/tree/M4');
  assert.equal(await none(), 0);
  assert.ok(await page.locator('.flowlist li').count() > 0, 'the flows are still told');
  // the setting changed while the page is open is followed
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.waitForFunction(() => document.querySelectorAll('circle.sap').length > 0);
  assert.equal(await page.locator('#motion').isVisible(), true);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.waitForFunction(() => !document.querySelector('circle.sap, animate, animateMotion'));
  clean();
});

// -- fitting --------------------------------------------------------------------------------

/** Nothing reaches past the screen, and no label is wider than its box. */
const fits = (page) => page.evaluate(() => {
  const bad = [];
  const width = document.documentElement.clientWidth;
  if (document.documentElement.scrollWidth > width) bad.push(`page is ${document.documentElement.scrollWidth} px wide in ${width}`);
  for (const el of document.querySelectorAll('.pill, .chip, .leafcard, .btn, .voice button, .cards > li, .whenbox, .results a, .uses a')) {
    if (el.getClientRects().length && el.scrollWidth > el.clientWidth + 1) {
      bad.push(`${el.className}: "${el.textContent.slice(0, 40)}" overflows by ${el.scrollWidth - el.clientWidth}`);
    }
  }
  // and no name breaks inside a word (a hyphen or a slash is a place a line may break)
  for (const el of document.querySelectorAll('h1, .pill .pnm, .leafcard .nm, .chip, .outline a, .cards strong, .voice button, .nav a, .btn')) {
    if (!el.getClientRects().length) continue;
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      for (const word of node.textContent.matchAll(/[^\s/\u2013\u2014-]+/g)) {
        const range = document.createRange();
        range.setStart(node, word.index);
        range.setEnd(node, word.index + word[0].length);
        const lines = new Set([...range.getClientRects()].map((r) => Math.round(r.top)));
        if (lines.size > 1) bad.push(`"${word[0]}" is split across lines in ${el.className || el.tagName}`);
      }
    }
  }
  return bad;
});

/** WCAG 2.2's 24 px, for every control that is not a link inside a line of text. */
const small = (page) => page.evaluate(() => [...document.querySelectorAll(
  '.top a, .top button, main button, main summary, .pill, .chip, .leafcard, .outline a, .uses a, .files a, .reach a, .whenbox .about a, .results a, dialog button, .btn')]
  .filter((el) => el.getClientRects().length && !el.classList.contains('skip'))
  .map((el) => ({ what: el.textContent.slice(0, 30), r: el.getBoundingClientRect() }))
  .filter(({ r }) => r.width < 24 || r.height < 24)
  .map(({ what, r }) => `${what} ${Math.round(r.width)}x${Math.round(r.height)}`));

const everyView = (inside) => ['#/tree', ...inside.modules.map((m) => `#/tree/${m.id}`),
  ...chaptersOf(inside).map((id) => `#/book/${id}`), '#/book/shared'];

for (const [size, theme] of [[NARROW, 'light'], [PHONE, 'dark'], [WIDE, 'light'], [WIDEST, 'dark']]) {
  test(`every view fits ${size[0]} px in ${theme}, and in a wider font`, SLOW, async (t) => {
    const { page, clean } = await open(t, { hash: '#/tree?v=dev', size });
    if (theme === 'dark') await page.click('#theme');
    const views = everyView(await model(page));
    const check = async (label) => {
      for (const hash of views) {
        const now = (await hashNow(page)).replace('?v=dev', '');
        if (hash !== now) await go(page, hash);
        assert.deepEqual(await fits(page), [], `${hash} ${size[0]} ${label}`);
        assert.deepEqual(await small(page), [], `${hash} ${size[0]} ${label}: small targets`);
      }
    };
    await check(theme);
    // CI's font draws wider than the author's (FIX-035)
    await page.addStyleTag({ content: '* { letter-spacing: 0.06em !important; }' });
    await go(page, '#/tree');
    await check('wider font');
    // the search box fits too, with long results in it
    await page.keyboard.press('Control+k');
    await page.fill('#search-input', 'core');
    assert.ok(await page.locator('.results a').count() > 5);
    const box = await page.locator('dialog#search').boundingBox();
    assert.ok(box.x >= 0 && box.x + box.width <= size[0] + 1 && box.y >= 0 && box.y + box.height <= size[1] + 1,
      `the dialog stays on the screen: ${JSON.stringify(box)}`);
    assert.deepEqual(await fits(page), [], 'search');
    assert.deepEqual(await small(page), [], 'search targets');
    assert.equal(await page.locator('.results').evaluate((el) => el.scrollWidth > el.clientWidth + 1), false);
    clean();
  });
}
