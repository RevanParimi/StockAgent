/**
 * ATLAS-2: the Atlas's pure logic, and the committed page against its source and the model.
 * No browser, no build packages: Node alone, so CI runs it after a root `npm ci`.
 *
 *   node --test tests/frontend/atlas_logic.test.mjs
 *
 * The checks state what must hold, from the model, in their own arithmetic, rather than
 * repeating the page's code.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  FAMILY, checkTiers, chapterIds, codeRefs, filesOf, indexModel, jobTimes, jobsOwned,
  jobsReaching, nameOf, otherPaths, repoHref, routesOf, settingKeys, settingRows, storeRows,
} from '../../tools/architecture_map/atlas/src/lib/atlas.js';
import { pageTitle, parseAddress, withVoice } from '../../tools/architecture_map/atlas/src/lib/route.js';
import { buildIndex, search } from '../../tools/architecture_map/atlas/src/lib/search.js';
import { bestCurve, edgeOf } from '../../tools/architecture_map/atlas/src/lib/geometry.js';
import { sourceHash } from '../../tools/architecture_map/atlas/scripts/source-hash.mjs';

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const read = (...p) => readFileSync(path.join(REPO, ...p), 'utf8').replace(/\r\n/g, '\n');
const MODEL = JSON.parse(read('docs', 'architecture-map', 'model.json'));
const PAGE = read('docs', 'architecture-map', 'atlas.html');
const INDEX = indexModel(MODEL);
const SUBS = MODEL.modules.flatMap((m) => m.submodules);
const embedded = (id) => JSON.parse(
  new RegExp(`<script type="application/json" id="${id}">([\\s\\S]*?)</script>`).exec(PAGE)[1]);
/** The tiers the page was built with: the build read them from curated/atlas.yaml. */
const CURATED = embedded('atlas');
const sorted = (list) => [...list].sort();

// -- the curated tiers ------------------------------------------------------------------

test('the tiers draw this model: every module in one, every fruit a sub-module', () => {
  assert.deepEqual(checkTiers(MODEL, CURATED), []);
  // the same rule said a second way
  assert.deepEqual(sorted(CURATED.tiers.flatMap((t) => t.modules)),
    sorted(MODEL.modules.map((m) => m.id)));
  for (const id of CURATED.fruit) assert.ok(SUBS.some((s) => s.id === id), id);
  assert.equal(CURATED.tiers.at(-1).id, 'roots');
  for (const tier of CURATED.tiers) assert.ok(FAMILY[tier.id], `${tier.id} has a colour family`);
});

const broken = (change) => {
  const curated = structuredClone(CURATED);
  change(curated);
  return checkTiers(MODEL, curated).join(' | ');
};
const tier = (curated, id) => curated.tiers.find((t) => t.id === id);

test('the build refuses tiers that cannot draw the model', () => {
  assert.match(broken((c) => tier(c, 'trunk').modules.pop()), /module M4 is in 0 tiers/);
  assert.match(broken((c) => tier(c, 'base').modules.push('M4')), /module M4 is in 2 tiers/);
  assert.match(broken((c) => tier(c, 'base').modules.push('M13')), /M13, which is not a module/);
  assert.match(broken((c) => { c.fruit[0] = 'M9.99'; }), /fruit M9\.99 is not a sub-module/);
  assert.match(broken((c) => { c.fruit.push('M1.1'); }), /one vine/);
  assert.match(broken((c) => { c.fruit = []; }), /fruit must be a list/);
  assert.match(broken((c) => { c.tiers.reverse(); }), /in that order/);
  assert.match(broken((c) => { tier(c, 'roots').modules.push('M12'); tier(c, 'base').modules.pop(); }),
    /exactly one module, the data/);
  assert.match(broken((c) => { tier(c, 'canopy').label = ' '; }), /label must be text/);
  assert.match(checkTiers(MODEL, {}).join(), /tiers must be a list/);
});

test('a module the model gains cannot be drawn nowhere', () => {
  const grown = structuredClone(MODEL);
  grown.modules.push({ ...structuredClone(grown.modules[0]), id: 'M13', submodules: [] });
  assert.match(checkTiers(grown, CURATED).join(), /module M13 is in 0 tiers/);
});

// -- addresses --------------------------------------------------------------------------

const EVERY_CHAPTER = [...MODEL.modules.map((m) => m.id), ...SUBS.map((s) => s.id)];

test('every module and sub-module has a chapter with an address of its own', () => {
  assert.equal(EVERY_CHAPTER.length, 12 + 52);
  assert.deepEqual(sorted(chapterIds(MODEL)), sorted(EVERY_CHAPTER));
  for (const id of EVERY_CHAPTER) {
    const at = parseAddress(`#/book/${id}`, INDEX);
    assert.equal(at.view, 'chapter', id);
    assert.equal(at.id, id);
    assert.equal(pageTitle(at, INDEX).endsWith(' · StockAgent Atlas'), true);
    assert.ok(pageTitle(at, INDEX).startsWith(`${id} `), id);
  }
});

test('addresses say what is shown, with the spec’s own title', () => {
  const at = (hash) => parseAddress(hash, INDEX);
  assert.equal(at('').view, 'tree');
  assert.equal(at('#/tree').view, 'tree');
  assert.deepEqual([at('#/tree/M4').view, at('#/tree/M4').id], ['branch', 'M4']);
  assert.deepEqual([at('#/tree/M4.1').view, at('#/tree/M4.1').id, at('#/tree/M4.1').leaf],
    ['branch', 'M4', 'M4.1']);
  assert.equal(at('#/book').view, 'chapter');
  assert.equal(at('#/book/shared').view, 'shared');
  assert.deepEqual([at('#/book/M4.1/settings').id, at('#/book/M4.1/settings').section],
    ['M4.1', 'settings']);
  // every section of the chapter template has an address, drawn or not
  for (const name of ['why', 'how', 'example', 'when', 'io', 'settings', 'code', 'check', 'ask']) {
    assert.equal(at(`#/book/M4.1/${name}`).section, name);
  }
  for (const hash of ['#/story/one-stocks-life/3', '#/ask/M4', '#/ask/M4.1/price-feed', '#/story/x/y/z/w']) {
    assert.equal(at(hash).view, 'later', hash);
  }
  for (const hash of ['#/nowhere', '#/tree/M99', '#/tree/M4/extra', '#/book/M99', '#/book/M4.99',
    '#/book/M4.1/nonsense', '#/book/M4.1/when/more', '#/book/shared/x', '#/%E0%A4%A']) {
    assert.equal(at(hash).view, 'lost', hash);
  }
  assert.equal(pageTitle(at('#/book/M4.1'), INDEX), 'M4.1 Monthly forecast · StockAgent Atlas');
  assert.equal(pageTitle(at('#/nowhere'), INDEX), 'Not found · StockAgent Atlas');
});

test('?v=dev chooses the developer voice, and nothing else in an address does', () => {
  const at = (hash) => parseAddress(hash, INDEX);
  assert.equal(at('#/book/M4.1?v=dev').dev, true);
  assert.equal(at('#/book/M4.1/code?v=dev').section, 'code');
  for (const hash of ['#/book/M4.1', '#/book/M4.1?v=manager', '#/tree?overlay=money', '#/book/M4.1?v=developer']) {
    assert.equal(at(hash).dev, false, hash);
  }
  assert.equal(at('#/tree?overlay=money').view, 'tree');
  assert.equal(withVoice('#/book/M4.1', true), '#/book/M4.1?v=dev');
  assert.equal(withVoice('#/book/M4.1?v=dev', false), '#/book/M4.1');
  assert.equal(withVoice('#/book/M4.1?v=dev', true), '#/book/M4.1?v=dev');
  assert.equal(withVoice('#/tree?overlay=money', true), '#/tree?overlay=money&v=dev');
  assert.equal(withVoice('', true), '#/tree?v=dev');
});

// -- what a chapter holds -------------------------------------------------------------------

const idsHeld = (id) => (id.includes('.') ? [id]
  : [id, ...MODEL.modules.find((m) => m.id === id).submodules.map((s) => s.id)]);

test('a chapter holds the stores, jobs, settings and routes the model gives its parts', () => {
  for (const id of EVERY_CHAPTER) {
    const ids = new Set(idsHeld(id));
    const stores = MODEL.stores.filter((s) => [...s.readers, ...s.writers].some((w) => ids.has(w)));
    const rows = storeRows(INDEX, idsHeld(id));
    assert.deepEqual(rows.map((r) => r.store.id), stores.map((s) => s.id), id);
    for (const row of rows) {
      assert.equal(row.reads, row.store.readers.some((w) => ids.has(w)), `${id} ${row.store.id}`);
      assert.equal(row.writes, row.store.writers.some((w) => ids.has(w)), `${id} ${row.store.id}`);
      const others = new Set([...row.store.readers, ...row.store.writers].filter((w) => !ids.has(w)));
      assert.deepEqual(sorted(row.others), sorted(others), `${id} ${row.store.id}`);
    }
    assert.deepEqual(sorted(jobsOwned(INDEX, idsHeld(id)).map((j) => j.id)),
      sorted(MODEL.jobs.filter((j) => ids.has(j.module)).map((j) => j.id)), id);
    assert.deepEqual(sorted(jobsReaching(INDEX, idsHeld(id)).map((j) => j.id)),
      sorted(MODEL.jobs.filter((j) => !ids.has(j.module) && j.lights.some((l) => ids.has(l)))
        .map((j) => j.id)), id);
    const config = new Set(MODEL.modules.flatMap((m) => m.submodules)
      .filter((s) => ids.has(s.id)).flatMap((s) => s.config));
    assert.deepEqual(sorted(settingKeys(INDEX, id)), sorted(config), id);
    assert.deepEqual(routesOf(INDEX, [id]).map((r) => `${r.method} ${r.path}`),
      MODEL.routes.filter((r) => r.module === id).map((r) => `${r.method} ${r.path}`), id);
  }
});

test('every job has a time its ring can mark', () => {
  for (const job of MODEL.jobs) {
    const times = jobTimes(job);
    assert.equal(times.length, job.schedule.time.split(',').length, `${job.id}: ${job.schedule.time}`);
    assert.ok(times.every((t) => job.schedule.time.includes(t)), job.id);
  }
});

test('a production value is shown only where the model states one', () => {
  const stated = new Map(MODEL.production.filter((p) => p.key).map((p) => [p.key, p]));
  const rows = settingRows(INDEX, MODEL.switches.map((s) => s.key));
  for (const row of rows) {
    assert.deepEqual(row.production, stated.get(row.key) ?? null, row.key);
    const source = MODEL.switches.find((s) => s.key === row.key);
    const want = source.default === null ? 'none'
      : typeof source.default === 'string' ? source.default : JSON.stringify(source.default);
    assert.equal(row.default, want, row.key);
  }
  assert.equal(rows.filter((r) => r.production).length, stated.size);
});

test('every link to a file of the repository leads to a file or folder that is there', () => {
  // the links the committed page draws come from the model inside it, not from model.json
  const held = embedded('model');
  const index = indexModel(held);
  const links = new Set();
  for (const id of EVERY_CHAPTER) {
    for (const file of filesOf(index, id)) links.add(file);
    if (index.parts.has(id)) {
      for (const file of otherPaths(index, id)) links.add(file);
      for (const { file } of codeRefs(index, id)) links.add(file);
    }
    for (const route of routesOf(index, [id])) links.add(route.file);
  }
  for (const file of held.shared.python_files) links.add(file);
  assert.ok(links.size > 300, `found ${links.size}`);
  const from = path.join(REPO, 'docs', 'architecture-map');
  for (const file of links) {
    assert.ok(existsSync(path.join(REPO, file)),
      `broken link to ${file}; rebuild: cd tools/architecture_map/atlas && npm ci && npm run build`);
    assert.equal(path.resolve(from, decodeURIComponent(repoHref(file))), path.join(REPO, file), file);
  }
});

// -- search ---------------------------------------------------------------------------------

const ENTRIES = buildIndex(MODEL);
const ownAddress = (entry) => parseAddress(entry.href, INDEX);
const first = (query) => search(ENTRIES, query).results[0];

/** The part or module chapter a file belongs to, from the model's own lists. */
const holders = (file) => [...MODEL.modules, ...SUBS].filter((x) => x.python_files.includes(file));

test('every result of the search leads to a page the Atlas has', () => {
  for (const entry of ENTRIES) {
    const at = ownAddress(entry);
    assert.ok(['chapter', 'shared'].includes(at.view), `${entry.id} ${entry.href}`);
  }
});

test('every module and sub-module is found by its name, and opens its chapter', () => {
  for (const item of [...MODEL.modules, ...SUBS]) {
    const hit = first(`${item.id} ${item.name}`);
    assert.equal(hit.id, item.id);
    assert.equal(hit.href, `#/book/${item.id}`);
  }
  assert.equal(first('m4').id, 'M4', 'the module itself before its parts');
});

test('every setting is found by its key, and opens a part that lists it', () => {
  for (const { key } of MODEL.switches) {
    const hit = search(ENTRIES, key).results.find((r) => r.kind === 'setting' && r.id === key);
    assert.ok(hit, key);
    assert.equal(first(key).id, key, `${key} comes first`);
    const part = SUBS.find((s) => s.id === ownAddress(hit).id);
    assert.ok(part.config.includes(key), `${key} -> ${hit.href}`);
    assert.equal(ownAddress(hit).section, 'settings');
  }
});

test('every job is found by its name, and opens the part that owns it', () => {
  for (const job of MODEL.jobs) {
    const hit = search(ENTRIES, job.name).results.find((r) => r.kind === 'job' && r.id === job.id);
    assert.ok(hit, job.id);
    assert.deepEqual([ownAddress(hit).id, ownAddress(hit).section], [job.module, 'when']);
  }
});

test('every route is found by its method and path, and opens the code that lists it', () => {
  for (const route of MODEL.routes) {
    const call = `${route.method} ${route.path}`;
    const hit = search(ENTRIES, call, 200).results.find((r) => r.kind === 'route' && r.id === call);
    assert.ok(hit, call);
    assert.deepEqual([ownAddress(hit).id, ownAddress(hit).section, ownAddress(hit).dev],
      [route.module, 'code', true]);
  }
});

test('every Python file is found by its path, and opens the chapter that lists it', () => {
  for (const file of MODEL.files) {
    const hit = search(ENTRIES, file.path, 200).results.find((r) => r.kind === 'file' && r.id === file.path);
    assert.ok(hit, file.path);
    const at = ownAddress(hit);
    assert.equal(at.dev, true, file.path);
    if (MODEL.shared.python_files.includes(file.path)) {
      assert.equal(at.view, 'shared', file.path);
    } else {
      assert.deepEqual(holders(file.path).map((x) => x.id), [at.id], file.path);
      assert.equal(at.section, 'code');
    }
  }
});

test('search wants every word, ignores case, counts all it found and shows the first', () => {
  assert.equal(search(ENTRIES, '').total, 0);
  assert.equal(search(ENTRIES, '   ').total, 0);
  assert.equal(search(ENTRIES, 'qqqq-not-there').total, 0);
  // a part's bare name finds the part before the job that has the same name
  assert.deepEqual([first('MORNING   brief').kind, first('morning brief').id], ['part', 'M9.1']);
  const wide = search(ENTRIES, 'py', 5);
  assert.equal(wide.results.length, 5);
  assert.ok(wide.total > 5);
  for (const result of search(ENTRIES, 'daily review').results) {
    assert.ok(result.text.includes('daily') && result.text.includes('review'), result.id);
  }
});

// -- drawing arithmetic ----------------------------------------------------------------------

const square = (cx, cy, half = 10) => ({ l: cx - half, r: cx + half, t: cy - half, b: cy + half, cx, cy });

test('a line leaves a box on its edge, and a flow bends round what is in its way', () => {
  const a = square(0, 0);
  const b = square(100, 0);
  assert.deepEqual(edgeOf(a, b), { x: 10, y: 0 });
  assert.deepEqual(edgeOf(a, square(0, 100)), { x: 0, y: 10 });
  // nothing in the way: either bend will do, so the first of the four is taken
  assert.match(bestCurve({ x: 0, y: 0 }, { x: 200, y: 0 }, []), /^M 0 0 Q 100 36 200 0$/);
  // a box in the way of the first bend: the curve goes the other way
  const blocking = { l: 20, r: 180, t: 5, b: 60 };
  assert.match(bestCurve({ x: 0, y: 0 }, { x: 200, y: 0 }, [blocking]), /^M 0 0 Q 100 -36 200 0$/);
});

// -- the Atlas’s look: DESIGN.md section 11 --------------------------------------------------

const SOURCE = path.join('tools', 'architecture_map', 'atlas', 'src');
const STYLES = read(SOURCE, 'styles.css');
const SCRIPTS = readdirSync(path.join(REPO, SOURCE), { recursive: true })
  .filter((name) => String(name).endsWith('.js'))
  .map((name) => read(SOURCE, String(name))).join('\n');
const DESIGN = read('docs', 'architecture-map', 'DESIGN.md');

const stated = [...DESIGN.matchAll(/^\| `--([a-z0-9-]+)` [^|\n]*\| `(#[0-9a-f]{6})` \| `(#[0-9a-f]{6})` \|$/gm)];
const documented = {
  light: Object.fromEntries(stated.map((m) => [m[1], m[2]])),
  dark: Object.fromEntries(stated.map((m) => [m[1], m[3]])),
};
// The colour variables of one CSS rule; the selector must open exactly one rule that holds them.
const colours = (selector) => {
  const rules = [...STYLES.matchAll(/^([^\n{}]+) \{\n((?:\s+--[a-z0-9-]+: #[0-9a-f]{6};\n)+)\}/gm)]
    .filter((m) => m[1] === selector);
  assert.equal(rules.length, 1, `one rule of colours for ${selector}`);
  return Object.fromEntries([...rules[0][2].matchAll(/--([a-z0-9-]+): (#[0-9a-f]{6});/g)]
    .map((m) => [m[1], m[2]]));
};

test('DESIGN.md and the Atlas page state the same colours, light and dark', () => {
  assert.ok(stated.length >= 21, `section 11 lists the tokens (${stated.length})`);
  assert.deepEqual(colours(':root'), documented.light);
  assert.deepEqual(colours(':root[data-theme="dark"]'), documented.dark);
  // the page's two theme-color values are the two papers
  assert.ok(SCRIPTS.includes(`'${documented.dark.paper}' : '${documented.light.paper}'`));
});

const ATLAS_WORDS = ['ink', 'ink2', 'muted', 'link', 'cond', 'outcome', 'stop'];

test('the Atlas sets words only in the colours held to the text floor', () => {
  // every `color:` of a style rule, and the fill of every word drawn in SVG
  const set = [...STYLES.matchAll(/(?<![-a-z])color:\s*([^;}]+)/g)].map((m) => m[1].trim());
  const drawn = [...SCRIPTS.matchAll(/s\('text', \{[^}]*?fill: '([^']+)'/g)].map((m) => m[1]);
  assert.ok(set.length > 20 && drawn.length >= 3, `found them (${set.length}, ${drawn.length})`);
  const readable = new Set([...ATLAS_WORDS.map((w) => `var(--${w})`), 'inherit', 'currentColor']);
  assert.deepEqual([...set, ...drawn].filter((value) => !readable.has(value)), [],
    'a rule, a family colour or a raw colour is not a text colour');
});

function luminance(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
const contrast = (a, b) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
};

test('the Atlas’s words can be read and its lines seen, in both themes', () => {
  assert.ok(Math.abs(contrast('#000000', '#ffffff') - 21) < 0.01);
  const marks = ['line', 'bark', 'focus', 'litline', 'g-platform', 'g-data', 'g-trunk', 'g-money', 'g-people'];
  for (const [theme, token] of Object.entries(documented)) {
    for (const surface of ['paper', 'sheet', 'sunk']) {
      for (const ink of ATLAS_WORDS) {
        assert.ok(contrast(token[ink], token[surface]) >= 4.5, `${theme}: ${ink} on ${surface}`);
      }
    }
    for (const ink of ['ink', 'ink2']) {
      assert.ok(contrast(token[ink], token.lit) >= 4.5, `${theme}: ${ink} on lit`);
    }
    for (const surface of ['paper', 'sheet']) {
      for (const mark of marks) {
        assert.ok(contrast(token[mark], token[surface]) >= 3, `${theme}: ${mark} on ${surface}`);
      }
    }
  }
});

// -- the committed page ----------------------------------------------------------------------

test('the committed page was built from the committed source and tiers', () => {
  const stamp = /<meta name="atlas-source" content="(sha256:[0-9a-f]{64})"/.exec(PAGE)?.[1];
  assert.equal(stamp, sourceHash(path.join(REPO, 'tools', 'architecture_map', 'atlas')),
    'rebuild it: cd tools/architecture_map/atlas && npm ci && npm run build');
});

// What the page says that a person wrote, or that a setting or the clock states. File lists,
// line counts, routes and the commit stamp are left to the next rebuild, as for the 3D map.
const meaning = (m) => ({
  product: m.product, externals: m.externals, flows: m.flows, stores: m.stores, jobs: m.jobs,
  switches: m.switches, production: m.production, traces: m.traces, tours: m.tours,
  modules: m.modules.map(({ python_files: _f, submodules, ...module }) => ({
    ...module, submodules: submodules.map(({ python_files: _p, ...part }) => part) })),
});

test('the page shows the model as it is now', () => {
  assert.deepEqual(meaning(embedded('model')), meaning(MODEL),
    'rebuild it: cd tools/architecture_map/atlas && npm ci && npm run build');
});

test('the committed page is one file that asks for nothing', () => {
  assert.ok(!/<script[^>]*\ssrc=/i.test(PAGE), 'no outside script');
  assert.ok(!/<link[^>]*\shref=/i.test(PAGE), 'no outside stylesheet');
  assert.match(PAGE, /default-src 'none'/);
  assert.match(PAGE, /connect-src 'none'/);
  assert.match(PAGE, /form-action 'none'/);
  assert.equal(embedded('model').schema, 1);
});

test('the names a reader sees come from the model', () => {
  assert.equal(nameOf(INDEX, 'M4'), 'M4 Learning');
  assert.equal(nameOf(INDEX, 'M4.1'), 'M4.1 Monthly forecast');
  assert.equal(nameOf(INDEX, 'ext.user'), 'The account holders');
});
