/**
 * ATLAS-2 and ATLAS-3: the committed Atlas in a real browser, opened from disk with the network off, as
 * someone double-clicking the file would. Every page records its console errors and every
 * request; a test that leaves either behind fails.
 *
 *   node --test tests/frontend/atlas.test.mjs
 *
 * What the page should say is worked out here from the model inside it.
 */
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { chromium } from 'playwright';
// the viewer's own tested pure function: which boxes and arrows a logic tree has
import { buildFlow } from '../../tools/architecture_map/viewer/src/lib/flow.js';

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

async function open(t, { hash = '#/tree', size = PHONE, motion = false, url = PAGE } = {}) {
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
  await page.goto(url + hash);
  await page.waitForSelector('html[data-ready="true"]', { timeout: 60_000 });
  const clean = () => {
    assert.deepEqual(wrong, [], 'console errors');
    assert.deepEqual(asked.filter((u) => u.split(/[?#]/)[0] !== url), [],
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
const writtenOf = (page) => page.evaluate(() => JSON.parse(document.getElementById('written').textContent));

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
    assert.ok(['tree', 'branch', 'chapter', 'shared', 'ask'].includes(await view(page)), hash);
    // an address of one question shows that question's answer
    const question = /^#\/ask\/[^/?]+\/([^?]+)/.exec(hash)?.[1];
    if (question) assert.equal(await page.locator('[data-kind="asked"]').getAttribute('data-answered'), question, hash);
  }
  assert.ok(addresses.some((h) => h.startsWith('#/ask/')), 'the chapters lead to the guide');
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
  assert.equal(await page.evaluate(() => document.activeElement.id), 'sec-why');
  await go(page, '#/book/M4/how');
  assert.match(await page.locator('.reading .callout').first().textContent(),
    /A module has no logic tree of its own/);
  await go(page, '#/book/M4.1/how');
  assert.equal(await page.evaluate(() => document.activeElement.id), 'sec-how');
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
  await go(page, '#/ask/M99');
  assert.match(await page.locator('main [role="status"]').textContent(), /was not found/);
  await go(page, '#/ask/M4.1/no-such-question');
  assert.match(await page.locator('main [role="status"]').textContent(), /question was not found/);
  assert.ok(await page.locator('.askchip').count() > 0, 'the part’s questions are still offered');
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
  for (const el of document.querySelectorAll('.pill, .chip, .leafcard, .btn, .voice button, .seg button, .cards > li, .whenbox, .results a, .uses a, .ltreebox, .lrow, .slot, .asked-question, .askchip, .found, .askform')) {
    if (el.getClientRects().length && el.scrollWidth > el.clientWidth + 1) {
      bad.push(`${el.className}: "${el.textContent.slice(0, 40)}" overflows by ${el.scrollWidth - el.clientWidth}`);
    }
  }
  // and no name breaks inside a word (a hyphen or a slash is a place a line may break)
  for (const el of document.querySelectorAll('h1, .pill .pnm, .leafcard .nm, .chip, .outline a, .cards strong, .voice button, .seg button, .mark, .nav a, .btn, table.worked th, table.worked td')) {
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
  '.top a, .top button, main button, main summary, main input, .pill, .chip, .leafcard, .outline a, .uses a, .files a, .reach a, .whenbox .about a, .results a, dialog button, .btn, .askchip, .found .where a, .ask .scope a')]
  .filter((el) => el.getClientRects().length && !el.classList.contains('skip'))
  .map((el) => ({ what: el.textContent.slice(0, 30), r: el.getBoundingClientRect() }))
  .filter(({ r }) => r.width < 24 || r.height < 24)
  .map(({ what, r }) => `${what} ${Math.round(r.width)}x${Math.round(r.height)}`));

const everyView = (inside) => ['#/tree', ...inside.modules.map((m) => `#/tree/${m.id}`),
  ...chaptersOf(inside).map((id) => `#/book/${id}`), '#/book/shared', '#/ask/all', '#/ask/M4', '#/ask/M4.1',
  '#/ask/M4.1/price-feed', '#/ask/M2.1?q=Yahoo+and+NSE+closes+differ', '#/ask/all?q=How+do+I+bake+sourdough+bread%3F'];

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

// -- ATLAS-3: the live logic tree --------------------------------------------------------------

const walk = (nodes, parent = null, depth = 0) => nodes
  .flatMap((node) => [{ node, parent, depth }, ...walk(node.children, node, depth + 1)]);
const below = (node) => node.children.reduce((n, child) => n + 1 + below(child), 0);
/** The marks the model's own flags stand for, said here and not taken from the page's code. */
const marksFor = (node) => [node.then && 'then',
  node.kind === 'decision' && (node.ends ? 'stop' : 'if'), node.kind === 'end' && 'outcome']
  .filter(Boolean);
const MARKS = { then: 'Then', if: 'If', stop: 'Stops here', outcome: 'Outcome' };
const rowsShown = (page) => page.evaluate(() => [...document.querySelectorAll('.ltree .lrow')]
  .filter((row) => row.getClientRects().length).length);

test('every part’s chapter shows its whole logic tree, line for line, marked as the model says', SLOW, async (t) => {
  const { page, clean } = await open(t, { size: WIDE });
  const inside = await model(page);
  let lines = 0;
  for (const part of partsOf(inside)) {
    await go(page, `#/book/${part.id}`);
    const shown = await page.evaluate(() => [...document.querySelectorAll('.ltree .lnode')].map((li) => {
      const row = li.querySelector(':scope > .lrow');
      return {
        words: row.querySelector('.lwords').textContent,
        marks: li.dataset.marks,
        said: [...row.querySelectorAll('.mark')].map((m) => m.textContent),
        branch: li.classList.contains('branch'),
        fold: Boolean(row.querySelector(':scope > .fold')),
        seen: Boolean(row.getClientRects().length),
        depth: (() => { let d = 0; for (let up = li.parentElement.closest('.lnode'); up; up = up.parentElement.closest('.lnode')) d += 1; return d; })(),
      };
    }));
    const want = walk(part.logic).map(({ node, parent, depth }) => ({
      words: node.text, marks: marksFor(node).join(' '), said: marksFor(node).map((m) => MARKS[m]),
      branch: parent?.kind === 'decision', fold: node.children.length > 0, seen: true, depth,
    }));
    assert.deepEqual(shown, want, part.id);
    lines += want.length;
  }
  assert.ok(lines > 700, `${lines} lines`);
  // a module has no tree of its own
  await go(page, '#/book/M4');
  assert.equal(await page.locator('.ltree, .logic').count(), 0);
  clean();
});

test('a line folds what is under it; Fold all and Unfold all do it for every line', SLOW, async (t) => {
  const { page, clean } = await open(t, { hash: '#/book/M5.2', size: WIDE });
  const inside = await model(page);
  const part = partsOf(inside).find((s) => s.id === 'M5.2');
  const all = walk(part.logic);
  const total = all.length;
  assert.equal(await rowsShown(page), total);
  const target = all.findIndex((e) => e.depth > 0 && e.node.children.length > 1);
  const hidden = below(all[target].node);
  const row = page.locator('.ltree .lrow').nth(target);
  const fold = row.locator(':scope > .fold');
  assert.equal(await fold.getAttribute('aria-expanded'), 'true');
  assert.equal(await row.locator('.foldednote').isVisible(), false);
  await fold.click();
  assert.equal(await fold.getAttribute('aria-expanded'), 'false');
  assert.equal(await rowsShown(page), total - hidden);
  assert.match(await row.locator('.foldednote').textContent(), new RegExp(`${hidden} more lines? folded`));
  assert.equal(await row.locator('.foldednote').isVisible(), true);
  await fold.click();
  assert.equal(await rowsShown(page), total);
  await page.click('.treetools button:has-text("Fold all")');
  assert.equal(await rowsShown(page), part.logic.length, 'only the first line of each tree is left');
  assert.equal(await page.locator('.ltree .fold[aria-expanded="true"]').count(), 0);
  // a folded line opens again without its parts' own folds having been lost: they stay folded
  await page.locator('.ltree .lrow .fold').first().click();
  assert.equal(await rowsShown(page), part.logic.length + part.logic[0].children.length);
  await page.click('.treetools button:has-text("Unfold all")');
  assert.equal(await rowsShown(page), total);
  assert.equal(await page.locator('.ltree .fold[aria-expanded="false"]').count(), 0);
  clean();
});

test('the keyboard moves through the tree: Tab, the arrows, Home and End', SLOW, async (t) => {
  const { page, clean } = await open(t, { hash: '#/book/M5.2/how', size: WIDE });
  const inside = await model(page);
  const part = partsOf(inside).find((s) => s.id === 'M5.2');
  await tabTo(page, (f) => f.cls === 'fold');
  const at = () => page.evaluate(() => {
    const el = document.activeElement;
    const items = [...document.querySelectorAll('.ltree .lnode')];
    return { line: items.indexOf(el.closest('.lnode')), cls: el.className,
      open: el.getAttribute('aria-expanded') };
  });
  // the first stop of the tree is its first line's fold
  assert.deepEqual(await at(), { line: 0, cls: 'fold', open: 'true' });
  // End is the last control, Home the first
  await page.keyboard.press('End');
  const last = await at();
  assert.ok(last.line > 0);
  await page.keyboard.press('ArrowDown');
  assert.deepEqual(await at(), last, 'there is nothing below the last');
  await page.keyboard.press('Home');
  assert.deepEqual(await at(), { line: 0, cls: 'fold', open: 'true' });
  await page.keyboard.press('ArrowUp');
  assert.equal((await at()).line, 0, 'there is nothing above the first');
  // Left folds an open line; Right opens it; Right again goes on
  await page.keyboard.press('ArrowLeft');
  assert.deepEqual(await at(), { line: 0, cls: 'fold', open: 'false' });
  assert.equal(await rowsShown(page), walk(part.logic).length - below(part.logic[0]));
  await page.keyboard.press('ArrowRight');
  assert.deepEqual(await at(), { line: 0, cls: 'fold', open: 'true' });
  assert.equal(await rowsShown(page), walk(part.logic).length);
  await page.keyboard.press('ArrowRight');
  const next = await at();
  assert.ok(next.line > 0 || next.cls === 'codemark', JSON.stringify(next));
  await page.keyboard.press('ArrowUp');
  assert.deepEqual(await at(), { line: 0, cls: 'fold', open: 'true' });
  // on a folded or closed line, Left goes to the line above it
  const inner = walk(part.logic).findIndex((e) => e.depth === 1 && e.node.children.length);
  const innerFold = page.locator('.ltree .lrow').nth(inner).locator(':scope > .fold');
  await innerFold.focus();
  await page.keyboard.press('ArrowLeft');
  assert.deepEqual(await at(), { line: inner, cls: 'fold', open: 'false' });
  await page.keyboard.press('ArrowLeft');
  assert.deepEqual(await at(), { line: 0, cls: 'fold', open: 'true' });
  // a key with a modifier is the browser's, not the tree's
  for (const keys of ['Alt+ArrowDown', 'Control+ArrowDown', 'Shift+ArrowDown', 'Meta+ArrowDown', 'Shift+End']) {
    await page.keyboard.press(keys);
    assert.equal((await at()).line, 0, keys);
  }
  // Enter and Space fold, as on any button
  await page.keyboard.press('Enter');
  assert.equal((await at()).open, 'false');
  await page.keyboard.press(' ');
  assert.equal((await at()).open, 'true');
  clean();
});

test('a line that names code shows its file and function on hover and on focus', SLOW, async (t) => {
  const { page, clean } = await open(t, { hash: '#/book/M4.1', size: WIDE });
  const inside = await model(page);
  const part = partsOf(inside).find((s) => s.id === 'M4.1');
  const row = page.locator('.ltree .lrow').first();
  const hint = row.locator('.codehint');
  const mark = row.locator('.codemark');
  const ref = part.code.find((r) => r.endsWith('::generate_forecast'));
  assert.equal(await hint.isVisible(), false, 'nothing is shown until asked');
  // mid-screen: the hint opens under its line, and the written text above (ATLAS-4) would
  // otherwise leave the line at the screen's foot, where the pointer cannot reach the hint
  await row.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await row.hover({ position: { x: 100, y: 10 } });
  assert.equal(await hint.isVisible(), true, 'pointing at the line shows it');
  assert.equal(squash(await hint.textContent()), `Code: ${ref}`);
  const link = hint.locator('a').first();
  assert.ok(existsSync(path.join(REPO, decodeURIComponent((await link.getAttribute('href')).slice(6)))));
  await page.mouse.move(5, 5);
  assert.equal(await hint.isVisible(), false);
  // on the button, the names can be reached and followed: the pointer keeps the hint on its way
  await mark.hover();
  assert.equal(await hint.isVisible(), true);
  const target = await link.boundingBox();
  const aim = [target.x + target.width / 2, target.y + target.height / 2];
  await page.mouse.move(...aim, { steps: 25 });
  assert.equal(await hint.isVisible(), true, 'it stayed while the pointer crossed to it');
  assert.equal(await page.evaluate(([x, y]) => document.elementFromPoint(x, y)?.closest('a')?.textContent,
    aim), ref, 'and the link takes the click');
  // Escape puts it away wherever the focus is (here: nowhere in the tree)
  await page.evaluate(() => document.activeElement.blur());
  await page.keyboard.press('Escape');
  assert.equal(await hint.isVisible(), false, 'Escape, with the pointer still on it');
  await page.mouse.move(5, 5);
  await mark.hover();
  assert.equal(await hint.isVisible(), true, 'it comes back the next time');
  // a click opens it in the tree: nothing is covered, and the lines below move down
  await mark.click();
  await page.mouse.move(5, 5);
  assert.equal(await mark.getAttribute('aria-expanded'), 'true');
  assert.equal(await hint.isVisible(), true, 'it stays open without the pointer');
  const next = await page.locator('.ltree .lrow').nth(1).boundingBox();
  const opened = await hint.boundingBox();
  assert.ok(next.y >= opened.y + opened.height - 1,
    `the next line is under it (${next.y} vs ${opened.y + opened.height})`);
  await mark.click();
  assert.equal(await mark.getAttribute('aria-expanded'), 'false');
  assert.equal(await hint.isVisible(), false, 'a second click closes it, pointer on it or not');
  await page.mouse.move(5, 5);
  await page.evaluate(() => document.activeElement.blur());
  // the keyboard: Tab to the button shows it, Tab again reaches the link, Escape puts it away
  await page.locator('.treetools button:has-text("Copy as text")').focus();
  await tabTo(page, (f) => f.cls === 'codemark');
  assert.equal(await hint.isVisible(), true, 'on focus');
  assert.equal(await mark.getAttribute('aria-label'), `Code named here: ${ref}`);
  await page.keyboard.press('Tab');
  assert.equal(await page.evaluate(() => document.activeElement.textContent), ref);
  assert.equal(await hint.isVisible(), true, 'while the link has the focus');
  await page.keyboard.press('Shift+Tab');
  await page.keyboard.press('Escape');
  assert.equal(await hint.isVisible(), false);
  assert.equal(await page.evaluate(() => document.activeElement.classList.contains('codemark')), true,
    'the focus stayed where it was');
  // Enter opens it in the tree, and Enter closes it
  await page.keyboard.press('Enter');
  assert.equal(await mark.getAttribute('aria-expanded'), 'true');
  assert.equal(await hint.isVisible(), true);
  await page.keyboard.press('Enter');
  assert.equal(await hint.isVisible(), false);
  // on the narrowest phone the hint, with its long path, stays on the screen, shown either way
  await page.setViewportSize({ width: NARROW[0], height: NARROW[1] });
  for (const how of ['hover', 'opened']) {
    await page.evaluate(() => document.activeElement.blur());
    await page.mouse.move(5, 5);
    if (how === 'hover') await mark.hover();
    else await mark.click();
    assert.equal(await hint.isVisible(), true, how);
    assert.deepEqual(await fits(page), [], `the hint at 320 px, ${how}`);
    const shown = await hint.boundingBox();
    assert.ok(shown.x >= 0 && shown.x + shown.width <= NARROW[0] + 1, `${how}: ${JSON.stringify(shown)}`);
  }
  // a line that names no code has no mark and no hint
  assert.ok(await page.evaluate(() => [...document.querySelectorAll('.ltree .lrow')]
    .filter((r) => !r.querySelector('.codemark')).every((r) => !r.querySelector('.codehint'))));
  clean();
});

test('a hint shown by pointing at its line never takes a click meant for the line below', SLOW, async (t) => {
  // found by the review: line 0's hint covered line 1's fold and caught its click
  const { page, clean } = await open(t, { size: WIDE });
  const inside = await model(page);
  let covered = 0;
  for (const part of partsOf(inside)) {
    await go(page, `#/book/${part.id}`);
    const rows = await page.locator('.ltree .lrow.hascode').count();
    for (let n = 0; n < rows; n += 1) {
      const row = page.locator('.ltree .lrow.hascode').nth(n);
      await row.evaluate((el) => el.scrollIntoView({ block: 'center' }));
      await row.hover({ position: { x: 80, y: 8 } });
      // the folds that lie under the open hint, and what the pointer would hit at each
      const under = await page.evaluate((at) => {
        const hint = document.querySelectorAll('.ltree .lrow.hascode')[at]
          .querySelector('.codehint').getBoundingClientRect();
        return [...document.querySelectorAll('.ltree .fold')].flatMap((fold) => {
          const box = fold.getBoundingClientRect();
          const [x, y] = [box.x + box.width / 2, box.y + box.height / 2];
          const overlaps = box.height && x >= hint.left && x <= hint.right && y >= hint.top && y <= hint.bottom;
          return overlaps ? [document.elementFromPoint(x, y) === fold] : [];
        });
      }, n);
      covered += under.length;
      assert.ok(under.every(Boolean), `${part.id}: a fold under the hint cannot be clicked`);
      await page.mouse.move(5, 5);
    }
  }
  assert.ok(covered >= 5, `the check met folds under hints (${covered}), so it is a real one`);
  clean();
});

test('Copy as text puts TREES.md’s form on the clipboard, or hands it over to be copied', SLOW, async (t) => {
  const { page, clean } = await open(t, { hash: '#/book/M4.1', size: PHONE });
  const trees = readFileSync(path.join(REPO, 'docs', 'architecture-map', 'TREES.md'), 'utf8').replace(/\r\n/g, '\n');
  const block = (heading) => {
    const opened = trees.indexOf('```\n', trees.indexOf(`\n### ${heading}\n`)) + 4;
    return trees.slice(opened, trees.indexOf('\n```', opened));
  };
  await page.evaluate(() => Object.defineProperty(navigator, 'clipboard', { configurable: true,
    value: { writeText: async (words) => { window.copied = words; } } }));
  await page.click('.treetools button:has-text("Copy as text")');
  await page.waitForFunction(() => window.copied !== undefined);
  assert.equal(await page.evaluate(() => window.copied), block('4.1 Monthly forecast'));
  assert.equal(await page.locator('.copysaid').textContent(), 'Copied the tree as text.');
  assert.equal(await page.locator('.copybox').isVisible(), false);
  // a browser that refuses: the same text, selected, in a box
  await page.evaluate(() => Object.defineProperty(navigator, 'clipboard', { configurable: true,
    value: { writeText: async () => { throw new Error('not allowed'); } } }));
  await page.click('.treetools button:has-text("Copy as text")');
  await page.waitForSelector('.copybox textarea', { state: 'visible' });
  const box = await page.evaluate(() => {
    const area = document.querySelector('.copybox textarea');
    return { words: area.value, selected: area.value.slice(area.selectionStart, area.selectionEnd),
      focused: document.activeElement === area };
  });
  assert.deepEqual(box, { words: block('4.1 Monthly forecast'), selected: box.words, focused: true });
  assert.match(await page.locator('.copysaid').textContent(), /copy it by hand/);
  assert.deepEqual(await fits(page), []);
  clean();
});

// -- ATLAS-3: the flowchart ---------------------------------------------------------------------

const drawnChart = (page) => page.waitForSelector('.flow[data-ready="true"]', { timeout: 60_000 });
const toFlow = (page) => page.click('.seg button:has-text("Flowchart")');
/** What every box and arrow label of the chart says, spaces taken out. */
const chartWords = (page) => page.evaluate(() => [
  ...[...document.querySelectorAll('.flow .fnode text')].map((el) => [...el.querySelectorAll('tspan.row')]
    .map((row) => row.textContent).join('')),
  ...[...document.querySelectorAll('.flow .fedge text')].map((el) => el.textContent),
].join('\u0000').replace(/\s+/g, ''));
/** A line's own words as the chart may split them: at its arrows and its dot leaders. */
const piecesOf = (text) => text.replace(/(^|\s)\.{3}(?=\s|$)/g, '$1…')
  .split(/\s*─►\s*|\s+(?:\.{1,2}|\.{4,})\s+/)
  .flatMap((piece) => piece.split('\n')).map((piece) => piece.replace(/\s+/g, '')).filter(Boolean);
/** Boxes whose words spill out of their shape. */
const spills = (page) => page.evaluate(() => [...document.querySelectorAll('.flow .fnode')].flatMap((node) => {
  const shape = node.querySelector('.shape').getBBox();
  const words = node.querySelector('text').getBBox();
  const out = words.x < shape.x - 1 || words.y < shape.y - 1
    || words.x + words.width > shape.x + shape.width + 1 || words.y + words.height > shape.y + shape.height + 1;
  return out ? [`${node.dataset.node}: ${JSON.stringify([words.width, shape.width, words.height, shape.height])}`] : [];
}));

test('the toggle draws each part’s tree as flowcharts: every line’s words, in boxes that hold them', SLOW, async (t) => {
  const { page, clean } = await open(t, { size: WIDE });
  const inside = await model(page);
  for (const part of partsOf(inside)) {
    await go(page, `#/book/${part.id}`);
    assert.equal(await page.locator('.flow').isVisible(), false);
    await toFlow(page);
    await drawnChart(page);
    assert.equal(await page.locator('.ltreebox').isVisible(), false, part.id);
    assert.equal(await page.locator('.treetools').isVisible(), false, part.id);
    assert.equal(await page.locator('.flowscroll svg').count(), part.logic.length, `${part.id}: a chart a tree`);
    // as many boxes and arrows in each chart as the tree has by the viewer's rules
    assert.deepEqual(await page.$$eval('.flowscroll svg', (all) => all.map((svg) => [
      svg.querySelectorAll('.fnode').length, svg.querySelectorAll('.fedge path').length])),
    buildFlow(part.logic).map((graph) => [graph.nodes.length, graph.edges.length]), `${part.id}: boxes and arrows`);
    const words = await chartWords(page);
    for (const { node } of walk(part.logic)) {
      // a long run of words may wrap into several rows; the chart joins them
      for (const piece of piecesOf(node.text)) {
        assert.ok(words.includes(piece), `${part.id}: "${piece}" is not in the chart`);
      }
    }
    assert.deepEqual(await spills(page), [], `${part.id}: words outside a box`);
    // arrows join boxes the chart draws
    assert.deepEqual(await page.evaluate(() => {
      const ids = new Set([...document.querySelectorAll('.flow .fnode')].map((n) => n.dataset.node));
      return [...document.querySelectorAll('.flow .fedge')]
        .filter((e) => !ids.has(e.dataset.from) || !ids.has(e.dataset.to)).length;
    }), 0, part.id);
  }
  // back to the tree: it is there as before, and the chart is not drawn a second time
  await page.click('.seg button:has-text("Tree")');
  assert.equal(await page.locator('.ltreebox').isVisible(), true);
  assert.equal(await page.locator('.flow').isVisible(), false);
  const boxes = await page.locator('.flow .fnode').count();
  await toFlow(page);
  assert.equal(await page.locator('.flow .fnode').count(), boxes);
  clean();
});

test('the flowchart works by keyboard: the toggle, a box that names code and the zoom', SLOW, async (t) => {
  const { page, clean } = await open(t, { hash: '#/book/M4.1/how', size: PHONE });
  const toggle = await tabTo(page, (f) => f.text === 'Flowchart');
  assert.equal(toggle.tag, 'BUTTON');
  await page.keyboard.press('Enter');
  await drawnChart(page);
  assert.equal(await page.locator('.seg button[aria-pressed="true"]').textContent(), 'Flowchart');
  // a chart wider than the screen opens on its first box
  const start = await page.evaluate(() => {
    const box = document.querySelector('.flow .fnode').getBoundingClientRect();
    const frame = document.querySelector('.flowscroll').getBoundingClientRect();
    return { left: box.left - frame.left, right: frame.right - box.right };
  });
  assert.ok(start.left >= -1 && start.right >= -1, `the first box is on the screen (${JSON.stringify(start)})`);
  const inside = await model(page);
  const ref = partsOf(inside).find((s) => s.id === 'M4.1').code.find((r) => r.endsWith('::generate_forecast'));
  const code = page.locator('.flow .fnode.hascode').first();
  assert.equal(await code.getAttribute('data-refs'), ref);
  assert.match(await code.getAttribute('aria-label'), new RegExp(`Code named here: .*${ref.split('::')[1]}`));
  assert.doesNotMatch(await page.locator('.flowcode').textContent(), /::/);
  await tabTo(page, (f) => f.cls.includes('hascode'));
  assert.equal(squash(await page.locator('.flowcode').textContent()), `Code named in that box: ${ref}`);
  const file = (await page.locator('.flowcode a').first().getAttribute('href')).slice(6);
  assert.ok(existsSync(path.join(REPO, decodeURIComponent(file))));
  const stroke = await code.locator('.shape').evaluate((el) => getComputedStyle(el).strokeWidth);
  assert.equal(stroke, '3px', 'the focused box shows a ring');
  // pointing does the same, on a fresh chart
  await go(page, '#/book/M4.3');
  await toFlow(page);
  await drawnChart(page);
  await page.locator('.flow .fnode.hascode').first().hover();
  assert.match(await page.locator('.flowcode').textContent(), /Code named in that box: .+::.+/);
  // the zoom: smaller, larger, full size, and fit again
  const width = () => page.locator('.flowscroll svg').first().evaluate((el) => Number(el.getAttribute('width')));
  const fitted = await width();
  await page.click('.flowtools button[aria-label="Larger"]');
  assert.ok(await width() > fitted);
  await page.click('.flowtools button[aria-label="Smaller"]');
  await page.click('.flowtools button[aria-label="Smaller"]');
  assert.ok(await width() < fitted);
  await page.click('.flowtools button[aria-label="Full size"]');
  const full = await width();
  assert.equal(full, await page.locator('.flowscroll svg').first().evaluate((el) => el.viewBox.baseVal.width));
  assert.equal(await page.locator('.flowtools button[aria-label="Full size"]').getAttribute('aria-pressed'), 'true');
  await page.click('.flowtools button[aria-label="Fit to the width"]');
  assert.equal(await width(), fitted);
  // words stay inside their boxes at every zoom, in the longest charts too
  await go(page, '#/book/M5.2');
  await toFlow(page);
  await drawnChart(page);
  for (const label of ['Fit to the width', 'Larger', 'Larger', 'Full size', 'Smaller', 'Smaller', 'Smaller']) {
    await page.click(`.flowtools button[aria-label="${label}"]`);
    assert.deepEqual(await spills(page), [], `after ${label}`);
  }
  await page.click('.flowtools button[aria-label="Fit to the width"]');
  assert.deepEqual(await fits(page), []);
  assert.deepEqual(await small(page), []);
  clean();
});

// -- ATLAS-3: the chapter template and the written parts ---------------------------------------

test('every chapter has the template’s sections in order, each unwritten one labelled as such', SLOW, async (t) => {
  const { page, clean } = await open(t, { hash: '#/tree?v=dev' });
  const inside = await model(page);
  const titles = { why: 'Why it exists', parts: 'Its parts', how: 'How it decides', example: 'Worked example',
    when: 'When it runs', io: 'What it reads and writes', settings: 'Settings', code: 'Code',
    check: 'Check yourself', ask: 'Ask about this part' };
  const written = await writtenOf(page);
  for (const id of chaptersOf(inside)) {
    await go(page, `#/book/${id}`);
    const module = inside.modules.find((m) => m.id === id);
    const shown = await page.$$eval('.reading h2', (els) => els.map((e) => [e.id, e.textContent]));
    const hasCode = !module || module.python_files.length > 0;
    const order = ['why', module ? 'parts' : 'how', 'example', 'when', 'io', 'settings',
      ...(hasCode ? ['code'] : []), 'check', 'ask'];
    assert.deepEqual(shown, order.map((name) => [`sec-${name}`, titles[name]]), id);
    // a slot stands for exactly each written part the chapter does not have, and says so
    const entry = written.chapters[id] ?? {};
    const asked = written.asked.filter((q) => q.at === id);
    const missing = [...['why', 'example', 'check'].filter((name) => !entry[name]),
      ...(asked.length ? [] : ['ask'])];
    assert.deepEqual(await page.$$eval('.slot', (els) => els.map((e) => e.dataset.slot)), missing, id);
    for (const words of await page.$$eval('.slot', (els) => els.map((e) => e.textContent))) {
      assert.match(words, /^Not written yet\. This is where /, id);
    }
    // what is written is what the page shows: every check question and every asked question
    if (entry.check) assert.equal(await page.locator('.checks li').count(), entry.check.length, id);
    assert.deepEqual(await page.$$eval('.asked-question', (els) => els.map((e) => e.dataset.question)),
      asked.map((q) => q.id), id);
  }
  clean();
});

test('every written chapter fits a 320 px screen with its answers and sources opened', SLOW, async (t) => {
  const { page, clean } = await open(t, { hash: '#/tree?v=dev', size: NARROW });
  const written = await writtenOf(page);
  const ids = Object.keys(written.chapters);
  assert.ok(ids.length > 0, 'some chapters are written');
  // CI's font draws wider than the author's (FIX-035), so the check is made with wider letters
  await page.addStyleTag({ content: '* { letter-spacing: 0.06em !important; }' });
  for (const id of ids) {
    await go(page, `#/book/${id}`);
    await page.evaluate(() => document.querySelectorAll('.reading details').forEach((d) => { d.open = true; }));
    assert.deepEqual(await fits(page), [], id);
    assert.deepEqual(await small(page), [], id);
  }
  clean();
});

test('written parts are drawn: both voices, a table, hidden answers, sources and who checked', SLOW, async (t) => {
  const committed = readFileSync(path.join(REPO, 'docs', 'architecture-map', 'atlas.html'), 'utf8');
  const embedded = /(<script type="application\/json" id="written">)([\s\S]*?)(<\/script>)/;
  const pageModel = JSON.parse(/<script type="application\/json" id="model">([\s\S]*?)<\/script>/.exec(committed)[1]);
  const part = partsOf(pageModel).find((s) => s.id === 'M4.1');
  const [file, symbol] = part.code[0].split('::');
  const source = `${file.split('/').pop()}::${symbol} · rl.learning_mode · KT section 1`;
  const checked = { by: 'a test reader', date: '2026-12-01', revision: 'abc1234' };
  const fixture = {
    chapters: { 'M4.1': {
      why: ['A first reason with `a_code_name` and <b>no markup</b>.',
        { manager: 'The manager’s words.', developer: 'The developer’s words.' }],
      example: { title: 'XYZ on a made-up day', note: 'Made-up inputs.',
        steps: [{ step: 'Weights', text: 'The defaults.' }, { step: 'Save', text: 'A_very_long_made_up_file_name_with_no_spaces_at_all_2026-12_prediction_envelope.json' }],
        table: { head: ['Row · date', 'Predicted close', 'Range (P10 to P90)', 'Confidence'],
          rows: [['1 · 2 Dec', '₹1,001.56', '₹988.98 – ₹1,012.75', '0.70'], ['2 · 3 Dec', '₹1,004.05', '₹986.63 – ₹1,019.91', '0.69']] },
        after: ['What follows.'] },
      check: [1, 2, 3].map((n) => ({ q: `Question ${n}?`, a: `Answer ${n}.`, source })),
      checked,
    } },
    asked: [{ id: 'a-question', at: 'M4.1', q: 'What happens then?', note: 'Before any of it.',
      passages: [{ text: 'One claim.', source }], checked },
    { id: 'module-question', at: 'M4', q: 'And the module?', passages: [{ text: 'A claim.', source }], checked }],
  };
  const folder = mkdtempSync(path.join(tmpdir(), 'atlas-written-'));
  t.after(() => rmSync(folder, { recursive: true, force: true }));
  const copy = path.join(folder, 'atlas.html');
  writeFileSync(copy, committed.replace(embedded, (_, a, __, c) => a + JSON.stringify(fixture).replace(/</g, '\\u003c') + c));
  const url = pathToFileURL(copy).href;
  const { page, clean } = await open(t, { hash: '#/book/M4.1', size: NARROW, url });
  const section = (name) => page.evaluate((id) => {
    const parts = [];
    for (let el = document.getElementById(id).nextElementSibling; el && el.tagName !== 'H2' && el.tagName !== 'SECTION'; el = el.nextElementSibling) {
      parts.push(el.innerText);
    }
    return parts.join('\n');
  }, `sec-${name}`);
  assert.match(await section('why'), /A first reason with a_code_name and <b>no markup<\/b>\./);
  assert.equal(await page.locator('.reading b').count(), 0, 'written words are never markup');
  assert.equal(await page.locator('.reading code', { hasText: 'a_code_name' }).count(), 1);
  assert.match(await section('why'), /The manager’s words\./);
  assert.doesNotMatch(await section('why'), /developer’s words/);
  await page.click('.voice button:has-text("Developer")');
  assert.match(await section('why'), /The developer’s words\./);
  assert.doesNotMatch(await section('why'), /manager’s words/);
  assert.match(await section('why'), /Checked by a test reader on 2026-12-01, against abc1234\./);
  assert.equal(await page.locator('.reading h3', { hasText: 'XYZ on a made-up day' }).count(), 1);
  assert.deepEqual(await page.$$eval('table.worked th', (els) => els.map((e) => e.textContent)),
    fixture.chapters['M4.1'].example.table.head);
  assert.equal(await page.locator('table.worked tbody tr').count(), 2);
  assert.equal(await page.locator('.steps li').count(), 2);
  // the answers are hidden until asked, and the keyboard opens one
  assert.equal(await page.locator('.checks li').count(), 3);
  assert.equal(await page.locator('.checks details[open]').count(), 0);
  assert.equal(await page.getByText('Answer 2.').isVisible(), false);
  await page.locator('.checks summary').nth(1).focus();
  await page.keyboard.press('Enter');
  assert.equal(await page.getByText('Answer 2.').isVisible(), true);
  // a function in a source is a link to its file; a setting and KT section are named
  const sources = page.locator('.checks details').nth(1).locator('.source');
  assert.equal(squash(await sources.textContent()), `Source: ${source}`);
  assert.equal(await sources.locator('a').count(), 1);
  assert.equal(await sources.locator('a').getAttribute('href'), `../../${file}`);
  // the asked questions of this chapter only, folded, with their passages and the note
  assert.deepEqual(await page.$$eval('.asked-question', (els) => els.map((e) => e.dataset.question)), ['a-question']);
  assert.equal(await page.getByText('One claim.').isVisible(), false);
  await page.click('.asked-question summary');
  assert.equal(await page.getByText('One claim.').isVisible(), true);
  assert.equal(await page.getByText('Before any of it.').isVisible(), true);
  assert.equal(await page.locator('.slot').count(), 0, 'what is written leaves no empty slot');
  for (const el of await page.$$('.checks summary')) await el.click().catch(() => {});
  await page.evaluate(() => document.querySelectorAll('details').forEach((d) => { d.open = true; }));
  assert.deepEqual(await fits(page), [], 'written parts fit 320 px');
  assert.deepEqual(await small(page), []);
  // the module chapter holds its own asked question, and its other parts are still slots
  await go(page, '#/book/M4');
  assert.deepEqual(await page.$$eval('.asked-question', (els) => els.map((e) => e.dataset.question)), ['module-question']);
  assert.deepEqual(await page.$$eval('.slot', (els) => els.map((e) => e.dataset.slot)), ['why', 'example', 'check']);
  // a part nothing is written for says so in each of its four places
  await go(page, '#/book/M4.2');
  const empty = await page.$$eval('.slot', (els) => els.map((e) => [e.dataset.slot, e.textContent]));
  assert.deepEqual(empty.map(([name]) => name), ['why', 'example', 'check', 'ask']);
  for (const [name, words] of empty) assert.match(words, /^Not written yet\. This is where /, name);
  clean();
});

// -- ATLAS-7: Ask the Atlas ---------------------------------------------------------------------

const askedOf = (written, id) => written.asked.filter((q) => q.at === id);
const developerWords = (value) => (typeof value === 'string' ? value : value.developer);
const shownWords = (value) => (typeof value === 'string' ? value : value.manager);
/** Backticks are drawn as code, so the text on the page has none. */
const unticked = (words) => squash(words.replace(/`/g, ''));

test('a part’s questions are chips; tapping one shows its checked answer whole, offline', SLOW, async (t) => {
  const { page, clean } = await open(t, { hash: '#/book/M4.1' });
  const written = await writtenOf(page);
  const own = askedOf(written, 'M4.1');
  // the header's Ask is asked of where the reader stands
  assert.equal(await page.locator('[data-nav="ask"]').getAttribute('href'), '#/ask/M4.1');
  let count = await renders(page);
  await page.click('[data-nav="ask"]');
  await drawnAfter(page, count);
  assert.equal(await page.title(), 'Ask about M4.1 Monthly forecast · StockAgent Atlas');
  assert.equal(await page.locator('[data-nav="ask"]').getAttribute('aria-current'), 'page');
  assert.deepEqual(await page.$$eval('.askchip', (els) => els.map((e) => [e.dataset.asked, e.getAttribute('href')])),
    own.map((q) => [q.id, `#/ask/M4.1/${q.id}`]));
  const picked = own[0];
  count = await renders(page);
  await page.click(`.askchip[data-asked="${picked.id}"]`);
  await drawnAfter(page, count);
  assert.equal(await hashNow(page), `#/ask/M4.1/${picked.id}`);
  assert.equal(await page.locator('[data-kind="asked"]').getAttribute('data-answered'), picked.id);
  assert.equal(await page.locator('[data-kind="asked"] .passages li').count(), picked.passages.length);
  const shown = await page.$$eval('[data-kind="asked"] .passages li > p:first-child', (els) => els.map((e) => e.textContent));
  assert.deepEqual(shown.map(squash), picked.passages.map((p) => unticked(shownWords(p.text))));
  assert.equal(await page.evaluate(() => document.activeElement.className), 'answer-title', 'the answer takes the focus');
  // a module asks about its parts, grouped, and the whole Atlas about its branches
  await go(page, '#/ask/M4');
  const m4 = (await model(page)).modules.find((m) => m.id === 'M4');
  const ids = ['M4', ...m4.submodules.map((s) => s.id)];
  assert.deepEqual(sorted(await page.$$eval('.askchip', (els) => els.map((e) => e.dataset.asked))),
    sorted(ids.flatMap((id) => askedOf(written, id).map((q) => q.id))));
  await go(page, '#/ask/all');
  assert.deepEqual(await page.$$eval('.askchip', (els) => els.map((e) => e.getAttribute('href'))),
    (await model(page)).modules.map((m) => `#/ask/${m.id}`));
  assert.equal(await page.locator('[data-kind]').count(), 0, 'nothing is answered before a question');
  clean();
});

test('a typed question: its own written answer, a near miss only offered, an unknown one said uncovered', SLOW, async (t) => {
  const { page, clean } = await open(t, { hash: '#/ask/M4.1', size: WIDE });
  const written = await writtenOf(page);
  const feed = written.asked.find((q) => q.id === 'price-feed');
  const type = async (words) => {
    const count = await renders(page);
    await page.fill('#ask-input', words);
    await page.press('#ask-input', 'Enter');
    await drawnAfter(page, count);
  };
  // word for word, in capitals and without its mark: the checked answer, whole
  await type(shownWords(feed.q).toUpperCase().replace(/\?/g, ''));
  assert.equal(await page.locator('[data-kind="asked"]').getAttribute('data-answered'), 'price-feed');
  assert.equal(await page.locator('[data-kind="asked"] .passages li').count(), feed.passages.length);
  assert.match(await page.locator('main').textContent(), /This is a written question, answered whole\./);
  // one word changed: never the answer, only the offer of it
  await type('What happens if the price feed is wrong on the 1st?');
  assert.equal(await page.locator('[data-kind="asked"]').count(), 0);
  assert.equal(await page.locator('[data-kind="passages"] .found').count(), 3);
  assert.match(await page.locator('.answer-title').textContent(), /From passages, not a written answer/);
  assert.match(await page.locator('main').textContent(), /Did you mean/);
  assert.equal(await page.locator('.askchip[data-asked="price-feed"]').count() >= 1, true);
  // every passage shown says where it stands, links there, and names its source or its place
  for (const item of await page.locator('.found').all()) {
    assert.ok((await item.locator('.where a').getAttribute('href')).length > 1);
    assert.ok((await item.locator('p').count()) >= 2);
  }
  // Back returns to the earlier question, still typed and answered
  let count = await renders(page);
  await page.goBack();
  await drawnAfter(page, count);
  assert.equal(await page.locator('[data-kind="asked"]').getAttribute('data-answered'), 'price-feed');
  assert.match(await page.locator('#ask-input').inputValue(), /PRICE FEED/);
  // nothing covers this
  await type('How do I bake sourdough bread?');
  assert.equal(await page.locator('[data-kind="none"]').count(), 1);
  assert.match(await page.locator('[data-kind="none"]').textContent(), /No passage in the Atlas covers this/);
  assert.equal(await page.locator('[data-kind="none"]').getAttribute('role'), 'status');
  assert.equal(await page.locator('.tier2 button').count(), 1, 'and Ask Claude Code is offered');
  // an empty question asks nothing and keeps the focus on the box
  const before = await hashNow(page);
  await page.fill('#ask-input', '   ');
  await page.press('#ask-input', 'Enter');
  assert.equal(await hashNow(page), before);
  assert.equal(await page.evaluate(() => document.activeElement.id), 'ask-input');
  // a typed question is only ever text
  await type('<img src=x onerror=alert(1)> price feed');
  assert.equal(await page.locator('main img').count(), 0);
  clean();
});

test('a chapter’s own box asks about that part, and the same question again is answered again', SLOW, async (t) => {
  const { page, clean } = await open(t, { hash: '#/book/M4.2' });
  let count = await renders(page);
  await page.fill('#ask-here', 'How is the previous session graded?');
  await page.press('#ask-here', 'Enter');
  await drawnAfter(page, count);
  assert.match(await hashNow(page), /^#\/ask\/M4\.2\?q=How\+is\+the/);
  assert.equal(await page.locator('.ask').getAttribute('data-scope'), 'M4.2');
  assert.ok(await page.locator('.found').count() > 0);
  count = await renders(page);
  await page.click('.askform button');
  await drawnAfter(page, count);
  assert.ok(await page.locator('.found').count() > 0);
  // the developer voice follows the question's address
  await page.click('.voice button:has-text("Developer")');
  assert.match(await hashNow(page), /v=dev/);
  count = await renders(page);
  await page.click('.askform button');
  await drawnAfter(page, count);
  assert.match(await hashNow(page), /v=dev/);
  clean();
});

test('Ask Claude Code copies the files and settings the model lists for the part, or hands the packet over', SLOW, async (t) => {
  const { page, clean } = await open(t, { hash: '#/ask/M4.1?q=What+if+the+price+feed+is+wrong%3F', size: WIDE });
  const part = partsOf(await model(page)).find((s) => s.id === 'M4.1');
  await page.evaluate(() => {
    window.copied = [];
    Object.defineProperty(navigator, 'clipboard', { configurable: true,
      value: { writeText: async (words) => { window.copied.push(words); } } });
  });
  await page.click('.tier2 button');
  await page.waitForFunction(() => window.copied.length === 1);
  const packet = await page.evaluate(() => window.copied[0]);
  assert.match(packet, /^Answer from this repository and cite file:line\.\nQuestion: What if the price feed is wrong\?\nPart: M4\.1 Monthly forecast/);
  for (const file of part.python_files) assert.ok(packet.includes(file), file);
  for (const key of part.config) assert.ok(packet.includes(key), key);
  assert.match(packet, /\nJobs: rl_monthly_forecast\n/);
  assert.match(packet, /Passages the Atlas found \(may be incomplete or stale\):\n1\. /);
  assert.match(await page.locator('.tier2 [role="status"]').textContent(), /Copied/);
  // a chip's packet carries the question in the developer's words and the answer's claims
  const written = await writtenOf(page);
  const feed = written.asked.find((q) => q.id === 'price-feed');
  await go(page, '#/ask/M4.1/price-feed');
  await page.click('.tier2 button');
  await page.waitForFunction(() => window.copied.length === 2);
  const asked = await page.evaluate(() => window.copied[1]);
  assert.ok(asked.includes(`Question: ${developerWords(feed.q)}`), asked.slice(0, 200));
  assert.ok(asked.includes(developerWords(feed.passages[0].text).slice(0, 40)));
  // tapped on the module's page, the packet is still of the question's own part; the box stays the
  // reader's own
  await go(page, '#/ask/M4/price-feed?q=hello');
  assert.equal(await page.locator('#ask-input').inputValue(), '');
  await page.click('.tier2 button');
  await page.waitForFunction(() => window.copied.length === 3);
  assert.match(await page.evaluate(() => window.copied[2]), /\nPart: M4\.1 Monthly forecast/);
  // where the clipboard is refused the packet is selected in a box
  await page.evaluate(() => Object.defineProperty(navigator, 'clipboard', { configurable: true,
    value: { writeText: async () => { throw new Error('refused'); } } }));
  await go(page, '#/ask/M4.1?q=again');
  await page.click('.tier2 button');
  await page.waitForSelector('.tier2 textarea', { state: 'visible' });
  const box = await page.locator('.tier2 textarea').evaluate((el) => [el.value, el.selectionStart, el.selectionEnd]);
  assert.match(box[0], /^Answer from this repository/);
  assert.deepEqual(box.slice(1), [0, box[0].length], 'selected, ready to copy');
  assert.match(await page.locator('.tier2 [role="status"]').textContent(), /did not allow copying/);
  clean();
});

test('the guide by keyboard: the box, Ask, the answer and a chip', SLOW, async (t) => {
  const { page, clean } = await open(t, { hash: '#/ask/M4.1', size: WIDE });
  await tabTo(page, (now) => now.id === 'ask-input');
  let count = await renders(page);
  await page.keyboard.type('Can a forecast be redrawn during the month?');
  await page.keyboard.press('Enter');
  await drawnAfter(page, count);
  assert.equal((await focused(page)).cls, 'answer-title');
  await tabTo(page, (now) => now.cls === 'askchip');
  count = await renders(page);
  await page.keyboard.press('Enter');
  await drawnAfter(page, count);
  assert.equal((await focused(page)).cls, 'answer-title');
  clean();
});
