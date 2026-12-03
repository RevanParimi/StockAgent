/**
 * ATLAS-2 and ATLAS-3: the Atlas's pure logic (addresses, search, the logic trees and the
 * guard of the written parts), and the committed page against its source and the model.
 * No browser, no build packages: Node alone, so CI runs it after a root `npm ci`.
 *
 *   node --test tests/frontend/atlas_logic.test.mjs
 *
 * The checks state what must hold, from the model, in their own arithmetic, rather than
 * repeating the page's code.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  FAMILY, checkTiers, chapterIds, codeRefs, filesOf, indexModel, jobTimes, jobsOwned,
  jobsReaching, nameOf, otherPaths, repoHref, routesOf, settingKeys, settingRows, storeRows,
} from '../../tools/architecture_map/atlas/src/lib/atlas.js';
import { pageTitle, parseAddress, withVoice } from '../../tools/architecture_map/atlas/src/lib/route.js';
import { buildIndex, search } from '../../tools/architecture_map/atlas/src/lib/search.js';
import { bestCurve, edgeOf } from '../../tools/architecture_map/atlas/src/lib/geometry.js';
import { allCodeRefs, countBelow, marksOf, namedCode, renderTree } from '../../tools/architecture_map/atlas/src/lib/logic.js';
import {
  checkWritten, defines, filesNamed, loadWritten, logicalLines, mergeWritten, splitSource,
} from '../../tools/architecture_map/atlas/src/lib/written.js';
import { readingOf, writtenParts } from '../../tools/architecture_map/atlas/scripts/written-parts.mjs';
import { sourceHash, writtenFiles } from '../../tools/architecture_map/atlas/scripts/source-hash.mjs';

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

// -- ATLAS-3: the logic trees -----------------------------------------------------------------

const flat = (nodes) => nodes.flatMap((node) => [node, ...flat(node.children)]);

/** The block TREES.md draws under a part's heading: written by the map's Python generator. */
const treesBlocks = () => {
  const text = read('docs', 'architecture-map', 'TREES.md');
  return new Map(SUBS.map((part) => {
    const heading = `\n### ${part.id.slice(1)} ${part.name}\n`;
    const at = text.indexOf(heading);
    assert.ok(at >= 0, `TREES.md has no heading for ${part.id}`);
    const opened = text.indexOf('```\n', at) + 4;
    return [part.id, text.slice(opened, text.indexOf('\n```', opened))];
  }));
};

test('Copy as text gives TREES.md’s own form, for every part', () => {
  const blocks = treesBlocks();
  assert.equal(blocks.size, 52);
  for (const part of SUBS) {
    assert.equal(renderTree(part.logic).join('\n'), blocks.get(part.id), part.id);
  }
});

test('a line is marked as the model marks it: Then, If, Stops here, Outcome', () => {
  assert.deepEqual(marksOf({ text: 'a' }), []);
  assert.deepEqual(marksOf({ text: 'a', then: true }), ['then']);
  assert.deepEqual(marksOf({ text: 'a', kind: 'decision' }), ['if']);
  assert.deepEqual(marksOf({ text: 'a', kind: 'decision', ends: true }), ['stop']);
  assert.deepEqual(marksOf({ text: 'a', kind: 'decision', ends: true, then: true }), ['then', 'stop']);
  assert.deepEqual(marksOf({ text: 'a', kind: 'end', then: true }), ['then', 'outcome']);
  const all = SUBS.flatMap((part) => flat(part.logic));
  const count = (mark) => all.filter((node) => marksOf(node).includes(mark)).length;
  assert.equal(count('then'), all.filter((n) => n.then).length);
  assert.equal(count('if') + count('stop'), all.filter((n) => n.kind === 'decision').length);
  assert.equal(count('outcome'), all.filter((n) => n.kind === 'end').length);
  assert.equal(countBelow({ children: [{ children: [{ children: [] }] }, { children: [] }] }), 3);
});

test('a line names code only by a whole name, and another part’s only by one that is no word', () => {
  const own = ['a/own.py::cfg', 'a/own.py::Thing.run', 'a/own.py::plan'];
  const others = ['b/far.py::run_daily_review', 'b/far.py::decide', 'b/far.py::SendResult',
    'b/far.py::learning_mode'];
  const all = [...own, ...others];
  assert.deepEqual(namedCode('x = cfg("k")', own, all), ['a/own.py::cfg']);
  assert.deepEqual(namedCode('then Thing.run, with a plan', own, all),
    ['a/own.py::Thing.run', 'a/own.py::plan']);
  // another part’s name counts when it has an underscore or a capital inside, never a plain word
  assert.deepEqual(namedCode('calls run_daily_review() and decide, returns SendResult', own, all),
    ['b/far.py::run_daily_review', 'b/far.py::SendResult']);
  // part of a longer name, or a key’s tail, is not that name
  for (const words of ['rl.learning_mode: observe', 'my_cfg and cfgs', 'planning', 'xrun_daily_review']) {
    assert.deepEqual(namedCode(words, own, all), [], words);
  }
  assert.deepEqual(namedCode('plan, plan again', own, all), ['a/own.py::plan'], 'once');
});

test('every line that names code in the real trees names it in its words, and the root does', () => {
  const all = allCodeRefs(MODEL);
  let naming = 0;
  for (const part of SUBS) {
    for (const node of flat(part.logic)) {
      for (const ref of namedCode(node.text, part.code, all)) {
        assert.ok(all.includes(ref), ref);
        assert.ok(node.text.includes(ref.split('::')[1]), `${part.id}: ${ref} in "${node.text}"`);
        naming += 1;
      }
    }
  }
  assert.ok(naming >= 40, `${naming} names`);
  const forecast = SUBS.find((s) => s.id === 'M4.1');
  assert.deepEqual(namedCode(forecast.logic[0].text, forecast.code, all).map((r) => r.split('::')[1]),
    ['generate_forecast']);
});

// -- ATLAS-3: the guard of the written parts -------------------------------------------------

const readRepo = (file) => readFileSync(path.join(REPO, file), 'utf8');
const READING = readingOf(REPO);
const KT = READING.ktSections;

test('the finder accepts every function the map’s own Python check accepts', () => {
  const refs = SUBS.flatMap((s) => s.code);
  assert.ok(refs.length > 100);
  for (const ref of refs) {
    const [file, symbol] = ref.split('::');
    assert.ok(defines(readRepo(file), symbol), ref);
  }
  assert.ok(KT.has('1') && KT.has('5') && !KT.has('99'));
});

test('a name is a definition only where Python defines it', () => {
  const source = [
    '﻿"""A module.', 'class Phantom:', 'def ghost():', '"""',
    'LIMIT: int = 3', 'app = FastAPI()', 'WIDTH: float', 'A, B = 1, 2', 'if LIMIT:', '    TOTAL = 1', '',
    'build(name="x",', 'keyword=2,', ')', 'x = "def quoted(): pass"', "y = 'class Quoted: pass'",
    'class First(Base,', '            Other):', '    """def hidden is only words.', 'def margin():',
    '    """', '    SIZE = 2', '    kind: str = "k"',
    '    def method(self):', '        local = 1', '        pass', '',
    '# a note at the margin', '    def late(self):', '        pass', '',
    'def free():', '    def inner():', '        pass', '    in_free = 2',
    'class Second:', '    async def other(self):', '        pass',
    'if TYPE_CHECKING:', '    class Third:', '        def deep(self):', '            pass',
    'value = [1,', '  2]', 'long = 1 + \\', '    2', 'first = second = third == 4', '# def commented():',
  ].join('\r\n');
  for (const name of ['LIMIT', 'app', 'WIDTH', 'A', 'B', 'TOTAL', 'x', 'y', 'value', 'long', 'first', 'second', 'First', 'free',
    'inner', 'method', 'late', 'other', 'First.method', 'First.late', 'First.SIZE', 'First.kind',
    'Second.other', 'Third', 'Third.deep']) assert.ok(defines(source, name), name);
  for (const name of ['Phantom', 'ghost', 'margin', 'hidden', 'commented', 'quoted', 'Quoted', 'keyword',
    'name', 'local', 'in_free', 'SIZE', 'kind', 'First.other', 'Second.method', 'First.free',
    'First.inner', 'free.inner', 'Missing.method', 'First.method.more', 'metho', 'Fir', 'if', 'else', 'third']) {
    assert.ok(!defines(source, name), name);
  }
  assert.deepEqual(logicalLines('a = (1,\n 2)  # two\nb = "#"'), ['a = (1,  2)  ', 'b = ""']);
});

/** A good file, made from names the model holds now, so a rename shows as a fault in it. */
function goodFile() {
  const part = SUBS.find((s) => s.id === 'M4.1');
  const [file, symbol] = part.code[0].split('::');
  const key = MODEL.production.find((p) => p.key && MODEL.switches.some((s) => s.key === p.key)).key;
  const job = MODEL.jobs[0].id;
  const base = file.split('/').pop();
  return {
    part, file, symbol, key, job, base,
    data: {
      checked: { by: 'a test', date: '2026-12-01', revision: '4403c52' },
      chapters: {
        'M4.1': {
          why: [`Without it nothing could be graded: ${base} writes it.`,
            { manager: 'A manager’s words.', developer: `See \`${base}::${symbol}\` and \`${key}\`.` }],
          example: {
            title: 'A made-up stock', note: 'Made-up inputs.',
            steps: [{ step: 'One', text: `The job \`${job}\` calls \`${symbol}()\`.` }],
            table: { head: ['Row', 'Close'], rows: [['1', '₹1']] },
            after: [`Set by ${key}.`],
          },
          check: [1, 2, 3].map((n) => ({ q: `Question ${n}?`, a: 'Answer.',
            source: `${base}::${symbol} · ${key} · ${job} · KT section 1` })),
        },
      },
      asked: [{ id: 'what-then', at: 'M4', q: 'What then?', note: 'A note.',
        passages: [{ text: 'A claim.', source: `${file}::${symbol}` }] }],
    },
  };
}

const guarded = (data, name = 'M4.yaml') => loadWritten(MODEL, [{ name, data }], READING);

test('written parts that name only what exists pass, and keep who checked them', () => {
  const { data } = goodFile();
  const { written, problems } = guarded(data);
  assert.deepEqual(problems, []);
  assert.deepEqual(Object.keys(written.chapters), ['M4.1']);
  assert.equal(written.chapters['M4.1'].checked.revision, '4403c52');
  assert.equal(written.asked[0].checked.by, 'a test');
});

test('a written part that names what the model lacks fails the guard, saying which', () => {
  const good = goodFile();
  const faults = (change) => {
    const data = structuredClone(good.data);
    change(data.chapters['M4.1'], data);
    return guarded(data).problems.join(' | ');
  };
  const source = (line) => faults((chapter) => { chapter.check[0].source = line; });
  assert.match(source('core/nowhere/gone.py::run'), /no file core\/nowhere\/gone\.py in the model/);
  assert.match(source(`${good.base}::not_a_function`), /defines no not_a_function/);
  assert.match(source('__init__.py::main'), /could be .* or .*: name more of its path/);
  assert.match(source(`${good.base}`), /is not a source/);
  assert.match(source('rl.not_a_setting'), /is not a source/);
  assert.match(source('not_a_job_nightly'), /is not a source/);
  assert.match(source('KT section 99'), /no section 99/);
  assert.match(source(`${good.key} = 123456`), /is not 123456/);
  assert.match(source(' · '), /the source is empty/);
  assert.match(source(`${good.base}::${good.symbol} · gone.py::x`), /no file gone\.py/);
  // the same faults said in the words of a text, with or without backticks
  const said = (words) => faults((chapter) => { chapter.why = [words]; });
  assert.match(said('Read gone_module.py first.'), /no file gone_module\.py/);
  assert.match(said(`It calls ${good.base}::nothing_here.`), /defines no nothing_here/);
  assert.match(said('The setting rl.not_a_setting decides.'), /no setting rl\.not_a_setting/);
  assert.match(said('The job `not_a_job_nightly` runs.'), /`not_a_job_nightly` is in backticks/);
  assert.match(said('It calls `no_such_function()`.'), /`no_such_function\(\)` is in backticks/);
  assert.match(said('A `backtick left open.'), /backtick is not closed/);
  assert.match(faults((chapter) => { chapter.example.steps[0].text = 'See gone.py.'; }), /gone\.py/);
  assert.match(faults((chapter) => { chapter.example.table.rows[0][0] = 'gone.py'; }), /gone\.py/);
  assert.match(faults((chapter) => { chapter.check[2].a = { manager: 'Fine.', developer: 'gone.py' }; }),
    /gone\.py/);
  assert.match(faults((_, data) => { data.asked[0].passages[0].source = 'gone.py::x'; }), /asked what-then/);
  assert.match(faults((_, data) => { data.asked[0].note = 'See gone.py.'; }), /asked what-then/);
});

test('a name of code written in plain words must exist too', () => {
  const said = (words) => {
    const data = structuredClone(goodFile().data);
    data.chapters['M4.1'].why = [words];
    return guarded(data).problems.join(' | ');
  };
  assert.match(said('It calls compute_nothing_at_all() first.'), /compute_nothing_at_all\(\) is no function/);
  assert.match(said('It calls nothing_at_all(stock, day) first.'), /nothing_at_all\(\) is no function/);
  assert.match(said('It calls nothing().'), /nothing\(\) is no function/);
  assert.match(said('The job nightly_gone_job runs it.'), /no job nightly_gone_job/);
  assert.match(said('The gone_nightly job runs it.'), /no job gone_nightly/);
  assert.match(said('It returns a ForecastResultThatIsGone.'), /ForecastResultThatIsGone is written as a class/);
  assert.match(said('See ./core/gone_entirely.py for it.'), /no file core\/gone_entirely\.py/);
  assert.match(said('See tools/v1.2/gone.py now.'), /no file tools\/v1\.2\/gone\.py/);
  assert.match(said('The rl.gone_setting decides.'), /no setting rl\.gone_setting/);
  assert.match(said('The portfolio.autopilot.gone key.'), /no setting portfolio\.autopilot\.gone/);
});

test('words that name no code of ours, and the code that is there, pass', () => {
  const part = SUBS.find((s) => s.id === 'M4.1');
  const [file, symbol] = part.code[0].split('::');
  const store = MODEL.stores.find((s) => s.path.includes('/')).path;
  const job = MODEL.jobs[0].id;
  const data = structuredClone(goodFile().data);
  data.chapters['M4.1'].why = [
    'See docs.python.org, logging.warning, portfolio.executable, events.ndjson and the chat.',
    'OpenRouter, FastAPI, StockAgent and a RuntimeError; print() it; each stock(s) has a day(s).',
    `${symbol}() and ${symbol}(stock) run, the job ${job} runs, and InsufficientDataError is raised.`,
  ];
  data.chapters['M4.1'].example.steps[0].text = `The store \`${store}\`, the page `
    + `\`docs/architecture-map/model.json\`, \`${file}::${symbol}()\` and \`OpenRouter\`.`;
  assert.deepEqual(guarded(data).problems, []);
  // a path the repository does not have, or one the guard must not ask about, is refused
  for (const token of ['docs/architecture-map/gone.json', '../outside.txt', '.env', 'analysis_data/.secret',
    '/etc/hostname', 'gone.json']) {
    const other = structuredClone(goodFile().data);
    other.chapters['M4.1'].why = [`It reads \`${token}\`.`];
    assert.match(guarded(other).problems.join(), /is in backticks but is not/, token);
  }
});

test('the build’s own step stops on a bad written file, and says which', () => {
  const folder = mkdtempSync(path.join(tmpdir(), 'atlas-written-parts-'));
  try {
    const atlasDir = path.join(folder, 'atlas');
    const written = path.join(folder, 'model', 'curated', 'atlas');
    mkdirSync(written, { recursive: true });
    mkdirSync(atlasDir);
    // JSON is YAML, so the build's own step runs here without the build's YAML package
    const build = () => writtenParts({ atlasDir, repo: REPO, model: MODEL, parse: JSON.parse });
    assert.deepEqual(build(), { chapters: {}, asked: [] }, 'no files, nothing written');
    writeFileSync(path.join(written, 'README.md'), 'not a chapter file');
    writeFileSync(path.join(written, 'golden.yaml'), '[]');
    assert.deepEqual(build(), { chapters: {}, asked: [] }, 'the golden questions are not chapters');
    const file = path.join(written, 'M4.yaml');
    writeFileSync(file, JSON.stringify(goodFile().data));
    assert.equal(Object.keys(build().chapters).join(), 'M4.1');
    const bad = goodFile().data;
    bad.chapters['M4.1'].check[0].source = 'close_verifier.py::gone_function';
    writeFileSync(file, JSON.stringify(bad));
    assert.throws(build, /curated\/atlas: .*defines no gone_function/);
    writeFileSync(file, '{ not json');
    assert.throws(build, /curated\/atlas\/M4\.yaml cannot be read/);
    rmSync(file);
    writeFileSync(path.join(written, 'M4.yml'), JSON.stringify(goodFile().data));
    assert.throws(build, /a chapter file is <module>\.yaml/, 'a wrong ending is not passed over');
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
  // and the page's build takes its written parts from that step
  const config = read('tools', 'architecture_map', 'atlas', 'vite.config.mjs');
  assert.match(config, /const written = writtenParts\(\{ atlasDir: here, repo: REPO, model, parse \}\);/);
});

test('ordinary words and file names that are not code pass', () => {
  const { data } = goodFile();
  data.chapters['M4.1'].why = ['E.g. TREES.md, events.jsonl and config.yaml, v2.5, 15 s, M4.1.',
    'The rows come from the code, and `rl.learning_mode` with it.'];
  assert.deepEqual(guarded(data).problems, []);
});

test('a setting may be named by a value it has, or by the group its keys begin with', () => {
  const setting = MODEL.switches.find((s) => typeof s.default === 'number' && s.key.includes('.'));
  const { data } = goodFile();
  data.chapters['M4.1'].check[0].source = `${setting.key} = ${setting.default.toFixed(1)}`;
  data.chapters['M4.1'].why = [`The \`${setting.key.split('.')[0]}\` settings.`];
  assert.deepEqual(guarded(data).problems, []);
});

test('a file with a broken shape is refused', () => {
  const shapeOf = (change, name = 'M4.yaml') => {
    const data = structuredClone(goodFile().data);
    change(data);
    return mergeWritten(MODEL, [{ name, data }]).problems.join(' | ');
  };
  const chapter = (data) => data.chapters['M4.1'];
  assert.match(shapeOf(() => {}, 'notes.yaml'), /a chapter file is <module>\.yaml/);
  assert.match(shapeOf(() => {}, 'M99.yaml'), /a chapter file is <module>\.yaml/);
  assert.match(shapeOf(() => {}, 'M5.yaml'), /chapters\.M4\.1 is not M5 or one of its parts/);
  assert.match(shapeOf((d) => { d.chapters = { 'M4.99': chapter(d) }; }), /is not M4 or one of its parts/);
  assert.match(shapeOf((d) => { delete d.checked; }), /lacks checked/);
  assert.match(shapeOf((d) => { d.checked.revision = 4403; }), /revision must be text: quote it/);
  assert.match(shapeOf((d) => { d.checked.date = '1 Dec'; }), /date must be YYYY-MM-DD/);
  assert.match(shapeOf((d) => { d.extra = 1; }), /unknown keys extra/);
  assert.match(shapeOf((d) => { chapter(d).check.pop(); }), /check must be a list of exactly 3/);
  assert.match(shapeOf((d) => { chapter(d).why = []; }), /why must be a list of 1 to 3/);
  assert.match(shapeOf((d) => { chapter(d).why = ['a', 'b', 'c', 'd']; }), /why must be a list of 1 to 3/);
  assert.match(shapeOf((d) => { chapter(d).why = [{ manager: 'only' }]; }), /must be text, or \{manager, developer\}/);
  assert.match(shapeOf((d) => { chapter(d).why = [{ manager: 'a', developer: ' ' }]; }), /both texts/);
  assert.match(shapeOf((d) => { chapter(d).story = 'x'; }), /unknown keys story/);
  assert.match(shapeOf((d) => { d.chapters['M4.1'] = {}; }), /has no written part/);
  assert.match(shapeOf((d) => { chapter(d).example.table.rows = [['1']]; }), /rows\[0\] must be a list of exactly 2/);
  assert.match(shapeOf((d) => { delete chapter(d).example.note; }), /example lacks note/);
  assert.match(shapeOf((d) => { delete chapter(d).check[1].source; }), /check\[1\] lacks source/);
  assert.match(shapeOf((d) => { d.asked.push(structuredClone(d.asked[0])); }), /id what-then is used twice/);
  assert.match(shapeOf((d) => { d.asked[0].id = 'Two Words'; }), /lower-case words joined by dashes/);
  assert.match(shapeOf((d) => { d.asked[0].at = 'M5'; }), /at is not M4 or one of its parts/);
  assert.match(shapeOf((d) => { d.asked[0].passages = []; }), /passages must be a list of at least 1/);
  assert.match(shapeOf((d) => { delete d.chapters; delete d.asked; }), /holds no chapter and no asked question/);
  assert.match(mergeWritten(MODEL, [{ name: 'M4.yaml', data: null }]).problems.join(), /must be a map/);
  // the same question id in two files is also used twice
  const two = [{ name: 'M4.yaml', data: goodFile().data },
    { name: 'M5.yaml', data: { checked: goodFile().data.checked,
      asked: [{ ...structuredClone(goodFile().data.asked[0]), at: 'M5' }] } }];
  assert.match(mergeWritten(MODEL, two).problems.join(), /id what-then is used twice/);
  assert.deepEqual(mergeWritten(MODEL, []), { written: { chapters: {}, asked: [] }, problems: [] });
});

test('a source is split at its middle dots', () => {
  assert.deepEqual(splitSource('a.py::b · rl.x = 1.0 · KT section 5'),
    ['a.py::b', 'rl.x = 1.0', 'KT section 5']);
  assert.deepEqual(filesNamed(MODEL, 'services/api/server.py'), ['services/api/server.py']);
});

test('ATLAS-4: M1 to M4 and each of their parts have all four written parts', () => {
  // the card's acceptance, held on the built page: why, a worked example, three checks and
  // five to ten asked questions, each chapter checked against a commit
  const held = embedded('written');
  const wanted = ['M1', 'M2', 'M3', 'M4']
    .flatMap((id) => [id, ...MODEL.modules.find((m) => m.id === id).submodules.map((s) => s.id)]);
  assert.equal(wanted.length, 23);
  for (const id of wanted) {
    const chapter = held.chapters[id];
    assert.ok(chapter, `${id} is written`);
    assert.ok(chapter.why?.length >= 2 && chapter.why.length <= 3, `${id}: two or three reasons`);
    assert.ok(chapter.example?.steps?.length > 0, `${id}: a worked example with steps`);
    assert.equal(chapter.check?.length, 3, `${id}: three questions to check yourself`);
    const asked = held.asked.filter((q) => q.at === id);
    assert.ok(asked.length >= 5 && asked.length <= 10, `${id}: ${asked.length} asked questions`);
    assert.match(chapter.checked.revision, /^[0-9a-f]{7,40}$/, id);
  }
});

test('ATLAS-5: M5 to M8 and each of their parts have all four written parts', () => {
  // the card's acceptance, held on the built page: every sub-module has why, a worked example,
  // three checks and five to ten asked questions, for a module as for a part
  const held = embedded('written');
  const modules = ['M5', 'M6', 'M7', 'M8'];
  const parts = modules.flatMap((id) => MODEL.modules.find((m) => m.id === id).submodules.map((s) => s.id));
  assert.equal(parts.length, 15, 'the 15 sub-modules of the card');
  for (const id of [...modules, ...parts]) {
    const chapter = held.chapters[id];
    assert.ok(chapter, `${id} is written`);
    assert.ok(chapter.why?.length >= 2 && chapter.why.length <= 3, `${id}: two or three reasons`);
    assert.ok(chapter.example?.steps?.length > 0, `${id}: a worked example with steps`);
    assert.equal(chapter.check?.length, 3, `${id}: three questions to check yourself`);
    const asked = held.asked.filter((q) => q.at === id);
    assert.ok(asked.length >= 5 && asked.length <= 10, `${id}: ${asked.length} asked questions`);
    for (const q of asked) {
      assert.ok(q.passages.length > 0 && q.passages.every((p) => p.source), `${q.id}: a source for every passage`);
    }
    assert.match(chapter.checked.revision, /^[0-9a-f]{7,40}$/, id);
  }
  const ids = held.asked.map((q) => q.id);
  assert.equal(new Set(ids).size, ids.length, 'asked ids are unique across the whole Atlas');
});

test('ATLAS-6: M9 to M12 and each of their parts have all four written parts', () => {
  // the card's acceptance, held on the built page: why, a worked example, three checks and
  // five to ten asked questions, every passage with its source
  const held = embedded('written');
  const modules = ['M9', 'M10', 'M11', 'M12'];
  const parts = modules.flatMap((id) => MODEL.modules.find((m) => m.id === id).submodules.map((s) => s.id));
  assert.equal(parts.length, 18, 'the 18 sub-modules of the card');
  for (const id of [...modules, ...parts]) {
    const chapter = held.chapters[id];
    assert.ok(chapter, `${id} is written`);
    assert.ok(chapter.why?.length >= 2 && chapter.why.length <= 3, `${id}: two or three reasons`);
    assert.ok(chapter.example?.steps?.length > 0, `${id}: a worked example with steps`);
    assert.equal(chapter.check?.length, 3, `${id}: three questions to check yourself`);
    for (const one of chapter.check) assert.ok(one.q && one.a && one.source, `${id}: a question, an answer, a source`);
    const asked = held.asked.filter((q) => q.at === id);
    assert.ok(asked.length >= 5 && asked.length <= 10, `${id}: ${asked.length} asked questions`);
    for (const q of asked) {
      assert.ok(q.passages.length > 0 && q.passages.every((p) => p.source), `${q.id}: a source for every passage`);
    }
    assert.match(chapter.checked.revision, /^[0-9a-f]{7,40}$/, id);
  }
  const ids = held.asked.map((q) => q.id);
  assert.equal(new Set(ids).size, ids.length, 'asked ids are unique across the whole Atlas');
});

test('the page’s written parts still name only what the code and the model have', () => {
  // after a rename this fails until the writing, and then the page, are put right
  assert.deepEqual(checkWritten(MODEL, embedded('written'), READING), []);
  const folder = path.join(REPO, 'tools', 'architecture_map', 'atlas');
  const files = writtenFiles(folder);
  const held = embedded('written');
  assert.equal(files.length > 0, Object.keys(held.chapters).length + held.asked.length > 0,
    'the page holds writing exactly when the folder has chapter files');
});
