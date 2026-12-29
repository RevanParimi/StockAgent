/**
 * How a part's logic tree becomes a flowchart (MAP-002, MAP-005; kept by ATLAS-9): which boxes
 * and arrows it has, that no word of the tree is lost, and that the charts of the money path
 * keep the order of the code. No browser and no packages: Node alone.
 *
 *   node --test tests/frontend/atlas_flow.test.mjs
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { buildFlow } from '../../tools/architecture_map/atlas/src/lib/flow.js';

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const MODEL = JSON.parse(readFileSync(path.join(REPO, 'docs', 'architecture-map', 'model.json'), 'utf8'));
const MONEY_PATH = ['M3.1', 'M3.2', 'M3.3', 'M3.4', 'M3.5', 'M4.2', 'M5.2', 'M5.3',
  'M6.1', 'M6.2', 'M6.3', 'M6.4', 'M6.5'];
const PARTS = new Map(MODEL.modules.flatMap((m) => m.submodules.map((part) => [part.id, part])));
const logicOf = (id) => PARTS.get(id).logic;

// -- flowcharts -------------------------------------------------------------------------

const tree = (text, extra = {}, children = []) => ({ text, children, ...extra });
const kinds = (graph) => graph.nodes.map((n) => n.kind);
const edge = (graph, from, to) => graph.edges.find((e) => nodeText(graph, e.from).includes(from)
  && nodeText(graph, e.to).includes(to));
const nodeText = (graph, id) => graph.nodes.find((n) => n.id === id).text;

test('a decision that ends a path says yes to the end and no to what follows', () => {
  const [g] = buildFlow([tree('run', {}, [
    tree('empty ─► stop here', { kind: 'decision', ends: true }),
    tree('carry on', { then: true }),
  ])]);
  assert.deepEqual(kinds(g), ['start', 'decision', 'end', 'step']);
  assert.equal(edge(g, 'empty', 'stop here').label, 'yes');
  assert.equal(edge(g, 'empty', 'carry on').label, 'no');
  assert.equal(edge(g, 'empty', 'carry on').type, 'then');
});

test('a decision whose paths join again does not call the continuation no', () => {
  const [g] = buildFlow([tree('run', {}, [
    tree('big miss ─► review the thesis', { kind: 'decision' }),
    tree('carry on', { then: true }),
  ])]);
  assert.deepEqual(kinds(g), ['start', 'decision', 'step', 'step']);
  assert.equal(edge(g, 'big miss', 'review').label, 'yes');
  assert.equal(edge(g, 'big miss', 'carry on').label, '');
});

test('an "else" check is the no path of the check before it', () => {
  const [g] = buildFlow([tree('decide', {}, [
    tree('sell if any', { kind: 'decision' }),
    tree('else trim if', { kind: 'decision', then: true }),
    tree('else hold', { kind: 'end', then: true }),
  ])]);
  assert.equal(edge(g, 'sell', 'trim').label, 'no');
  assert.equal(edge(g, 'trim', 'hold').label, 'no');
});

test('a short condition under a decision becomes the arrow, a long one stays in its box', () => {
  const [g] = buildFlow([tree('by mode', { kind: 'decision' }, [
    tree('record ─► log only'),
    tree('direction right and the error under half a percent ─► reuse'),
  ])]);
  assert.equal(edge(g, 'by mode', 'log only').label, 'record');
  const long = g.nodes.find((n) => n.text.includes('half a percent'));
  assert.ok(long.text.includes('reuse'));
});

test('lines of detail share one box, unless the flow goes on from one of them', () => {
  const [g] = buildFlow([tree('check', {}, [tree('a'), tree('b'), tree('c'),
    tree('d'), tree('e', { then: true })])]);
  const list = g.nodes.find((n) => n.kind === 'list');
  assert.deepEqual(list.items, ['a', 'b', 'c']);
  assert.deepEqual(g.nodes.filter((n) => n.kind === 'step').map((n) => n.text), ['d', 'e']);
  assert.equal(edge(g, 'd', 'e').type, 'then');
});

test('wrapped lines are joined, dot leaders made a dash and ellipses kept', () => {
  const texts = ['automobile (9) ....... sales,\nraw materials', 'renewable (6) . business',
    'stop_breach .. below', 'metals ... 18 in all'];
  assert.deepEqual(buildFlow(texts.map((t) => tree(t))).map((g) => g.nodes[0].text),
    ['automobile (9) — sales, raw materials', 'renewable (6) — business', 'stop_breach — below',
      'metals … 18 in all']);
});

test('under a decision even one line of detail is not drawn as a branch', () => {
  const [g] = buildFlow([tree('wait', { kind: 'decision' }, [tree('only a note')])]);
  assert.deepEqual(kinds(g), ['decision', 'list']);
});

test('from a decision every arrow to a box says what leads there', () => {
  for (const module of MODEL.modules) {
    for (const part of module.submodules) {
      for (const g of buildFlow(part.logic)) {
        const kind = new Map(g.nodes.map((n) => [n.id, n.kind]));
        for (const e of g.edges) {
          if (e.type === 'part' && kind.get(e.from) === 'decision' && kind.get(e.to) !== 'list') {
            assert.ok(e.label, `${part.id}: unlabelled arrow to “${nodeText(g, e.to).slice(0, 60)}”`);
          }
        }
      }
    }
  }
});

// Every word of the tree is in the chart, once: nothing lost, nothing invented. The
// arrows and the dot leaders are drawn, not written; "yes" and "no" are the chart's.
function words(text) {
  return text.split(/\s+/).map((w) => w.trim()).filter((w) => w && !['─►', '—', '…'].includes(w)
    && !/^\.+$/.test(w));
}
const treeWords = (nodes) => nodes.flatMap((n) => [...words(n.text.replace(/─►/g, ' ─► ')),
  ...treeWords(n.children)]);

test('every part of the model draws a chart that holds all of its words', () => {
  for (const module of MODEL.modules) {
    for (const part of module.submodules) {
      const graphs = buildFlow(part.logic);
      const drawn = graphs.flatMap((g) => [
        ...g.nodes.flatMap((n) => words((n.items ?? [n.text]).join(' ').replace(/─►/g, ' ─► '))),
        // a "no" on a "then" arrow is the chart's own; every other label is the tree's
        // (or the chart's "yes", left out below)
        ...g.edges.filter((e) => e.type !== 'then').flatMap((e) => words(e.label)),
      ]);
      const wanted = treeWords(part.logic).filter((w) => w !== 'yes');
      assert.deepEqual(drawn.filter((w) => w !== 'yes').sort(), wanted.sort(), part.id);
    }
  }
});

test('every chart is one connected drawing per tree, and nothing leaves an end', () => {
  for (const module of MODEL.modules) {
    for (const part of module.submodules) {
      const graphs = buildFlow(part.logic);
      assert.equal(graphs.length, part.logic.length, part.id);
      for (const g of graphs) {
        const ids = new Set(g.nodes.map((n) => n.id));
        assert.equal(ids.size, g.nodes.length, `${part.id}: one id each`);
        const reached = new Set([g.nodes[0].id]);
        for (let grew = true; grew;) {
          grew = false;
          for (const e of g.edges) {
            assert.ok(ids.has(e.from) && ids.has(e.to), `${part.id}: ${e.id}`);
            if (reached.has(e.from) && !reached.has(e.to)) { reached.add(e.to); grew = true; }
          }
        }
        assert.equal(reached.size, ids.size, `${part.id}: every box is reached`);
        assert.equal(g.edges.length, ids.size - 1, `${part.id}: one way into each box`);
        for (const n of g.nodes.filter((x) => x.kind === 'end')) {
          assert.ok(!g.edges.some((e) => e.from === n.id), `${part.id}: ${n.text} is an end`);
        }
      }
    }
  }
});

test('every money-path part is drawn with decisions or an order, not as a bare list', () => {
  const plain = MONEY_PATH.filter((id) => {
    const graphs = buildFlow(logicOf(id));
    return !graphs.some((g) => g.sequential || g.nodes.some((n) => n.kind === 'decision'));
  });
  assert.deepEqual(plain, []);
});

// The order along the "then" arrows, from the first box that holds `from`.
function along(id, from) {
  for (const g of buildFlow(logicOf(id))) {
    let node = g.nodes.find((n) => n.text.includes(from));
    if (!node) continue;
    const seen = [node.text];
    for (;;) {
      const next = g.edges.find((e) => e.from === node.id && e.type === 'then');
      if (!next) return seen;
      node = g.nodes.find((n) => n.id === next.to);
      seen.push(node.text);
    }
  }
  return [];
}
const inOrder = (texts, expected, what) => {
  assert.equal(texts.length, expected.length, `${what}: ${texts.join(' | ')}`);
  expected.forEach((part, i) => assert.ok(texts[i].includes(part), `${what}: ${texts[i]}`));
};

test('the advisor chart checks identity, then unread share actions, then exit, trim and add, and holds otherwise', () => {
  inOrder(along('M5.2', 'identity changed'),
    ['identity changed', 'nobody could say whether a bonus', 'EXIT if any', 'else TRIM', 'else ADD', 'else HOLD'], 'M5.2');
});

test('the daily review chart gates in the order the code returns', () => {
  inOrder(along('M4.2', 'no envelope'),
    ['no envelope', 'no row for D', 'non-actionable', 'identity or price basis',
      'shares changed with no ratio'], 'M4.2 step 1');
  inOrder(along('M4.2', 'Step 0').slice(0, 4),
    ['Step 0', 'Step 1', 'Step 2', 'Step 3'], 'M4.2 steps');
});

test('the analysis chart stops an unscored run before the aggregator', () => {
  const [g] = buildFlow(logicOf('M3.1'));
  assert.equal(edge(g, 'no dimension scored', 'AnalysisUnavailable').label, 'yes');
  assert.equal(edge(g, 'no dimension scored', '6 aggregator').label, 'no');
});

test('a buy that fails a check is skipped; the costs are paid on every trade', () => {
  const [g] = buildFlow(logicOf('M5.3'));
  assert.equal(edge(g, 'any check fails', 'skipped').label, 'yes');
  // sells pay them too, so the costs do not hang on the buy checks
  assert.equal(edge(g, 'execute_advice', 'pays its costs').type, 'part');
});

test('the advisor chart names the verdict each check ends in, and adjusts it afterwards', () => {
  const [decide, after] = buildFlow(logicOf('M5.2'));
  for (const [check, verdict] of [['EXIT if any', 'verdict EXIT'], ['else TRIM', 'verdict TRIM'],
    ['else ADD', 'verdict ADD']]) {
    assert.equal(edge(decide, check, verdict).label, 'yes');
  }
  assert.ok(!decide.nodes.some((n) => n.text.includes('SWITCH')),
    'switching comes after the checks, in a drawing of its own');
  assert.ok(after.nodes.some((n) => (n.items ?? [n.text]).some((t) => t.includes('SWITCH'))));
});

test('the daily review re-runs only after a miss, and asks why in both cases', () => {
  const [g] = buildFlow(logicOf('M4.2'));
  assert.equal(edge(g, 'direction right', 'reuse').label, 'yes');
  assert.equal(edge(g, 'direction right', 're-run today').label, 'no');
  const why = edge(g, 'direction right', 'FeedbackAgent');
  assert.deepEqual([why.type, why.label], ['then', '']);
});

test('the weekly funnel dives its re-dives first, as the code calls them', () => {
  const order = along('M6.1', 're-dives first');
  inOrder(order, ['re-dives first', 'then the IPO candidates', 'then the screen', 'leftover'],
    'M6.1 dives');
});

// -- every module’s logic ---------------------------------------------------------------

// The parts that are lists of things, not an order of events or a choice. M12.3 (ops
// alerts) left the list on 29 Nov 2026: its 06:25 balance read (SA-035) decides dark, no
// limit, nothing left or low, in order. M1.5 (LLM access) left it the same day: each
// failed call is classified, logged, then alerted on when it is the day's first credits
// refusal (SA-035 step B). M12.5 (logs) left it with LOG-1: the console archive decides
// whether a day has ended before gzipping it, and what a failed write does. M11.4
// (shadows) left it with SHADOW-1 (2 Dec 2026): the shadow shelves' monthly read decides
// whether a shelf may replace the live choice.
const LISTS = ['M1.4', 'M2.4', 'M5.7', 'M10.1', 'M10.3', 'M11.3'];

test('every part that is a process is drawn with an order or a decision', () => {
  const every = MODEL.modules.flatMap((m) => m.submodules.map((s) => s.id));
  const plain = every.filter((id) => !buildFlow(logicOf(id))
    .some((g) => g.sequential || g.nodes.some((n) => n.kind === 'decision')));
  assert.deepEqual(plain.sort(), [...LISTS].sort());
});

test('the regime chart tries each label in the detector’s order and ends in one', () => {
  inOrder(along('M4.5', 'VIX > 22 and FII'), ['VIX > 22 and FII', 'else VIX > 22', 'VIX < 14',
    'VIX < 22', 'RSI < 30', 'NORMAL'], 'M4.5');
  const [g] = buildFlow(logicOf('M4.5'));
  assert.equal(edge(g, 'VIX > 22 and FII', 'MACRO_CRISIS').label, 'yes');
});

test('the sign-in chart answers a token first, then the switch, then refuses', () => {
  inOrder(along('M10.2', 'valid bearer token'), ['valid bearer token', 'invalid or expired',
    'auth.required off', 'else 401'], 'M10.2');
});

test('the watchdog chart climbs its ladder in the engine’s order', () => {
  inOrder(along('M12.1', 'satisfied'), ['satisfied', 'unknown', 'past its deadline',
    'window open', 'window near', 'silent'], 'M12.1');
});

test('no job’s name on the map ends in an old plan’s code', () => {
  assert.deepEqual(MODEL.jobs.map((j) => j.name).filter((n) => /\((M|BP|P)\d/.test(n)), []);
});
