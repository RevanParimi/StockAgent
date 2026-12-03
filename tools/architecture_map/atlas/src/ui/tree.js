// The Tree: the home view and the thumbnail. ATLAS-SPEC.md section 3 and DESIGN.md 11.4.
import { FAMILY, moduleOf } from '../lib/atlas.js';
import { arrowAt, bentCurve, bestCurve, edgeOf } from '../lib/geometry.js';
import { h, s, text } from './dom.js';
import { applyPause, sapAlong } from './motion.js';

export const familyOf = (ctx, moduleId) => FAMILY[ctx.curated.tiers
  .find((tier) => tier.modules.includes(moduleId)).id];

/** A tier's modules left to right: in id order, however the curated file lists them. */
const inOrder = (tier) => [...tier.modules].sort((a, b) => a.localeCompare(b, 'en', { numeric: true }));

/** One branch: its ID, short name and a small leaf for each sub-module. */
function pill(ctx, id, tier) {
  const module = ctx.index.modules.get(id);
  return h('li', {}, h('a', {
    class: `pill ${FAMILY[tier.id]}`, href: `#/tree/${id}`, 'data-id': id, 'data-tier': tier.id,
    'aria-label': `${id} ${module.short}: ${module.submodules.length} parts`,
  },
  h('span', { class: 'pid' }, id),
  h('span', { class: 'pnm' }, module.short),
  h('span', { class: 'dots', 'aria-hidden': 'true' },
    module.submodules.map((part) => h('i', { 'data-part': part.id }))),
  h('span', { class: 'litids', 'aria-hidden': 'true' })));
}

/** The whole product as one tree. Heights: fruit, the tiers, the ground, the roots. A compact
 *  tree (a Story's, and the two moving overlays') is the branches alone, one row a tier. */
export function treeView(ctx, { compact = false } = {}) {
  const { tiers, fruit } = ctx.curated;
  const roots = tiers.find((tier) => tier.id === 'roots').modules[0];
  const tree = h('div', {
    class: compact ? 'tree compact' : 'tree', 'data-vine': fruit[0].split('.')[0],
    'data-drift': JSON.stringify(ctx.model.flows.map((f) => [f.from, f.to])),
  });
  if (!compact) {
    tree.append(h('ul', { class: 'tier fruit', 'aria-label': 'What people receive' },
      fruit.map((id) => h('li', {}, h('a', { class: 'chip', href: `#/book/${id}`, 'data-fruit': id },
        ctx.index.parts.get(id).name)))));
  }
  for (const tier of tiers) {
    if (tier.id === 'roots') {
      tree.append(h('div', { class: 'ground' }, h('span', {}, 'data rises from the roots')));
    }
    const modules = inOrder(tier);
    const across = ['', '', 'two', 'three', 'four'][modules.length] ?? '';
    tree.append(h('div', { class: `band ${tier.id}` },
      h('p', { class: 'tierlabel' }, tier.label),
      h('ul', { class: `tier ${across}`, 'aria-label': tier.label },
        modules.map((id) => pill(ctx, id, tier)))));
  }
  if (!compact) {
    tree.append(h('ul', { class: 'tier roottips', 'aria-label': 'The data branch’s leaves' },
      ctx.index.modules.get(roots).submodules.map((part) => h('li', {},
        h('a', { class: `chip ${FAMILY.roots}`, href: `#/book/${part.id}`, 'data-root': part.id },
          part.name)))));
  }
  tree.prepend(s('svg', { class: 'wood', 'aria-hidden': 'true' }),
    s('svg', { class: 'flows', 'aria-hidden': 'true' }));
  return tree;
}

export const shown = (node) => node.getClientRects().length > 0;

export function rectIn(node, box) {
  const r = node.getBoundingClientRect();
  return {
    l: r.left - box.left, t: r.top - box.top, r: r.right - box.left, b: r.bottom - box.top,
    cx: (r.left + r.right) / 2 - box.left, cy: (r.top + r.bottom) / 2 - box.top,
  };
}

/** On the home tree, sap alone: a soft dot along each flow whose two ends are drawn, no lines. */
function drift(tree, box) {
  return JSON.parse(tree.dataset.drift).flatMap(([from, to], i) => {
    const a = tree.querySelector(`.pill[data-id="${from}"]`);
    const b = tree.querySelector(`.pill[data-id="${to}"]`);
    if (!a || !b || !shown(a) || !shown(b)) return [];
    const ra = rectIn(a, box);
    const rb = rectIn(b, box);
    const others = [...tree.querySelectorAll('.pill, .chip')]
      .filter((node) => node !== a && node !== b && shown(node)).map((node) => rectIn(node, box));
    const dot = sapAlong(bestCurve(edgeOf(ra, rb), edgeOf(rb, ra), others), {
      class: 'sap drift', r: 3.5, fill: 'var(--litline)', opacity: 0.75, 'data-flow': `${from}>${to}`,
    }, `-${((i * 0.73) % 4).toFixed(2)}s`);
    return dot ? [dot] : [];
  });
}

/** What is lit on a tree: a dashed line with an arrowhead and a dot of sap for each flow
 *  between two drawn branches. */
function litFlows(tree, box, lines) {
  return lines.flatMap(([from, to]) => {
    const a = tree.querySelector(`.pill[data-id="${from}"]`);
    const b = tree.querySelector(`.pill[data-id="${to}"]`);
    if (!a || !b || !shown(a) || !shown(b)) return [];
    const ra = rectIn(a, box);
    const rb = rectIn(b, box);
    const others = [...tree.querySelectorAll('.pill, .chip')]
      .filter((node) => node !== a && node !== b && shown(node)).map((node) => rectIn(node, box));
    const p = edgeOf(ra, rb);
    const q = edgeOf(rb, ra);
    const curve = bentCurve(p, q, others);
    const head = arrowAt(curve.c, q).map((point) => `${point.x},${point.y}`).join(' ');
    return [
      s('path', { class: 'flowline', d: curve.d, 'data-flow': `${from}>${to}`, fill: 'none',
        stroke: 'var(--litline)', 'stroke-width': 2.5, 'stroke-dasharray': '7 4' }),
      s('polygon', { class: 'arrow', points: head, fill: 'var(--litline)' }),
      sapAlong(curve.d, { class: 'sap', r: 4.5, fill: 'var(--litline)', stroke: 'var(--sheet)', 'stroke-width': 1.5 }),
    ].filter(Boolean);
  });
}

/** The seed of "Follow a stock" stands on the leaf of the part its stop is at (the branch
 *  itself when the stop names no one part), and moves there when the stop changes. */
function placeSeed(tree, box) {
  const seed = tree.querySelector(':scope > .seed');
  if (!seed) return;
  const at = seed.dataset.at ?? '';
  const leaf = tree.querySelector(`.pill i[data-part="${at}"]`)
    ?? tree.querySelector(`.pill[data-id="${moduleOf(at)}"] .dots`);
  seed.hidden = !leaf || !shown(leaf);
  if (seed.hidden) return;
  const r = rectIn(leaf, box);
  seed.style.transform = `translate(${r.cx}px, ${r.cy}px)`;
  // the first placing is a jump: only a later one is a journey
  if (!seed.classList.contains('settled')) requestAnimationFrame(() => seed.classList.add('settled'));
}

/* Every branch is drawn from where flex put the labels, so a wider font moves the wood with them. */
export function drawWood(tree) {
  const wood = tree.querySelector(':scope > svg.wood');
  const box = tree.getBoundingClientRect();
  const cx = tree.clientWidth / 2;
  const thin = tree.classList.contains('compact') ? 0.6 : 1;
  const ground = rectIn(tree.querySelector('.ground'), box).t + 1.5;
  const above = [...tree.querySelectorAll('.pill')].filter((p) => p.dataset.tier !== 'roots')
    .map((p) => ({ tier: p.dataset.tier, ...rectIn(p, box) }));
  const crown = Math.min(...above.map((p) => p.cy));
  const bough = (d, width) => s('path', {
    d, fill: 'none', stroke: 'var(--bark)', 'stroke-width': width * thin, 'stroke-linecap': 'round',
  });
  // the trunk tapers from 26 px at the ground to 6 px at the canopy
  const w = (offset) => offset * thin;
  const paths = [s('path', {
    d: `M ${cx - w(13)} ${ground} C ${cx - w(9)} ${(ground + crown) / 2}, ${cx - w(5)} ${crown + 60}, ${cx - w(3)} ${crown} `
      + `L ${cx + w(3)} ${crown} C ${cx + w(5)} ${crown + 60}, ${cx + w(9)} ${(ground + crown) / 2}, ${cx + w(13)} ${ground} Z`,
    fill: 'var(--bark)',
  })];
  const width = { base: 9, trunk: 9, branches: 6, canopy: 5 };
  for (const p of above) {
    if (Math.abs(p.cx - cx) < 8) continue;
    const start = Math.min(ground - 4, p.cy + 46);
    const end = p.cx < cx ? p.r - 8 : p.l + 8;
    paths.push(bough(`M ${cx} ${start} C ${cx} ${start - 22}, ${cx + (end - cx) * 0.35} ${p.cy}, ${end} ${p.cy}`,
      width[p.tier]));
  }
  const data = rectIn(tree.querySelector('.pill[data-tier="roots"]'), box);
  paths.push(bough(`M ${cx} ${ground} C ${cx} ${ground + 16}, ${data.cx} ${data.t - 14}, ${data.cx} ${data.t + 4}`, 13));
  for (const tip of [...tree.querySelectorAll('[data-root]')].filter(shown)) {
    const t = rectIn(tip, box);
    paths.push(bough(`M ${data.cx} ${data.b - 4} C ${data.cx} ${data.b + 24}, ${t.cx} ${t.t - 24}, ${t.cx} ${t.t + 4}`, 4));
  }
  const chips = [...tree.querySelectorAll('[data-fruit]')].filter(shown).map((c) => rectIn(c, box));
  if (chips.length) {
    const from = rectIn(tree.querySelector(`.pill[data-id="${tree.dataset.vine}"]`), box);
    const rail = Math.max(...chips.map((c) => c.b)) + 8;
    const left = Math.min(from.cx, ...chips.map((c) => c.cx));
    const right = Math.max(from.cx, ...chips.map((c) => c.cx));
    paths.push(bough(`M ${from.cx} ${from.t + 4} L ${from.cx} ${rail}`, 2.5),
      bough(`M ${left} ${rail} L ${right} ${rail}`, 2.5));
    for (const c of chips) paths.push(bough(`M ${c.cx} ${rail} L ${c.cx} ${c.b - 4}`, 2.5));
  }
  wood.replaceChildren(...paths);
  const flows = tree.querySelector(':scope > svg.flows');
  // a tree that is lit shows what is lit, and nothing drifts on it
  flows.replaceChildren(...(tree.dataset.lines === undefined ? drift(tree, box)
    : litFlows(tree, box, JSON.parse(tree.dataset.lines))));
  placeSeed(tree, box);
  applyPause(flows);
}

/** Lights some branches of a tree and the parts on them, and sets the flows it draws. The rest
 *  is faded. `drawWood` draws what this sets. */
export function lightTree(ctx, tree, { modules = [], parts = [], flows = [] }) {
  const branches = new Set(modules);
  const lit = new Set(parts);
  tree.classList.toggle('lighting', branches.size > 0 || lit.size > 0);
  tree.dataset.lines = JSON.stringify(flows.filter(([from, to]) => ctx.index.modules.has(from)
    && ctx.index.modules.has(to)));
  for (const pill of tree.querySelectorAll('.pill')) {
    const module = ctx.index.modules.get(pill.dataset.id);
    const mine = module.submodules.map((part) => part.id).filter((id) => lit.has(id));
    const on = branches.has(module.id) || mine.length > 0;
    pill.classList.toggle('lit', on);
    pill.querySelector('.litids').textContent = mine.map((id) => id.slice(1)).join(' ');
    for (const leaf of pill.querySelectorAll('.dots i')) leaf.classList.toggle('on', lit.has(leaf.dataset.part));
    pill.setAttribute('aria-label', `${module.id} ${module.short}: ${module.submodules.length} parts${
      on ? `. Lit${mine.length ? `: ${mine.join(', ')}` : ''}` : ''}`);
  }
  for (const chip of tree.querySelectorAll('[data-fruit], [data-root]')) {
    chip.classList.toggle('lit', lit.has(chip.dataset.fruit ?? chip.dataset.root));
  }
}

/** The thumbnail: where you are, as the tree in miniature. The rest is faded. */
export function miniTree(ctx, litId) {
  const W = 150;
  const ys = { canopy: 20, branches: 50, trunk: 84, base: 114, roots: 152 };
  const mid = W / 2;
  const lines = [
    s('line', { x1: 8, x2: W - 8, y1: 134, y2: 134, stroke: 'var(--bark)', 'stroke-width': 2 }),
    s('line', { x1: mid, x2: mid, y1: 20, y2: 134, stroke: 'var(--bark)', 'stroke-width': 4, 'stroke-linecap': 'round' }),
    s('line', { x1: mid, x2: mid, y1: 134, y2: 152, stroke: 'var(--bark)', 'stroke-width': 3 })];
  const dots = [];
  for (const tier of ctx.curated.tiers) {
    const count = tier.modules.length;
    inOrder(tier).forEach((id, i) => {
      const x = count === 1 ? mid : 22 + (i * (W - 44)) / (count - 1);
      const y = ys[tier.id];
      if (count > 1) {
        lines.push(s('path', { d: `M ${mid} ${y + 10} Q ${mid} ${y} ${x} ${y}`, fill: 'none', stroke: 'var(--bark)', 'stroke-width': 1.5 }));
      }
      const on = id === litId;
      dots.push(s('circle', { cx: x, cy: y, r: on ? 11 : 7, fill: on ? 'var(--lit)' : 'var(--sheet)',
        stroke: on ? 'var(--litline)' : 'var(--line)', 'stroke-width': on ? 3 : 1.5, opacity: on ? 1 : 0.6 }));
      if (on) {
        dots.push(s('text', { x, y: y + 24, 'text-anchor': 'middle', 'font-size': 13, 'font-weight': 700, fill: 'var(--ink)' },
          text(id)));
      }
    });
  }
  const drawing = s('svg', {
    viewBox: `0 0 ${W} 170`, role: 'img',
    'aria-label': `Where you are in the tree: ${litId} ${ctx.index.modules.get(litId).short}`,
  }, ...lines, ...dots);
  return h('figure', { class: 'thumb' }, drawing, h('figcaption', {}, 'You are here'));
}
