// A branch unfolded: one stem, a leaf card for each sub-module, and the module's flows.
import { nameOf } from '../lib/atlas.js';
import { h, s } from './dom.js';
import { REDUCED } from './motion.js';
import { familyOf, miniTree, rectIn } from './tree.js';

/** The leaf cards of a module, each a link to its chapter. `lit` marks one. */
export function leafCards(ctx, moduleId, lit = null) {
  const module = ctx.index.modules.get(moduleId);
  return h('ol', { class: 'leaflist' }, module.submodules.map((part) => h('li', {},
    h('a', {
      class: `leafcard ${familyOf(ctx, moduleId)}${part.id === lit ? ' lit' : ''}`,
      href: `#/book/${part.id}`,
    },
    h('span', { class: 'pid' }, part.id),
    h('span', { class: 'nm' }, part.name),
    h('span', { class: 'sum' }, part.summary)))));
}

function flowItem(ctx, flow) {
  // no viewBox: a stretched one would squash the dot, so the line and dot use percentages
  const drawing = s('svg', { 'aria-hidden': 'true' },
    s('line', { x1: '3%', x2: '94%', y1: '50%', y2: '50%', stroke: 'var(--litline)', 'stroke-width': 2.5, 'stroke-dasharray': '7 4' }),
    // the arrowhead, so the direction is said without any motion
    s('svg', { x: '97%', y: '50%', overflow: 'visible' }, s('path', { class: 'arrow', d: 'M -10 -6 L 2 0 L -10 6 z', fill: 'var(--litline)' })),
    REDUCED.matches ? null : s('circle', { class: 'sap', cy: '50%', r: 4.5, fill: 'var(--litline)', stroke: 'var(--sheet)', 'stroke-width': 1.5 },
      s('animate', { attributeName: 'cx', from: '3%', to: '97%', dur: '4s', repeatCount: 'indefinite' })));
  return h('li', { 'data-flow': `${flow.from}>${flow.to}` },
    h('div', { class: 'ends' }, h('span', {}, nameOf(ctx.index, flow.from)), drawing,
      h('span', { class: 'sr' }, 'to'), h('span', {}, nameOf(ctx.index, flow.to))),
    h('p', { class: 'what' }, flow.what));
}

export function branchView(ctx, id, lit) {
  const module = ctx.index.modules.get(id);
  const tier = ctx.curated.tiers.find((t) => t.modules.includes(id));
  const flows = ctx.model.flows.filter((f) => f.from === id || f.to === id);
  return h('section', { 'data-gloss': 'page' },
    h('a', { class: 'back', href: '#/tree' }, '← The whole tree'),
    h('div', { class: 'unfold-top' },
      // first, so that on a narrow screen it floats at the top right and the text runs beside it
      miniTree(ctx, id),
      h('div', {},
        h('p', { class: 'eyebrow' }, `Branch · ${tier.label}`),
        h('h1', {}, `${id} ${module.name}`),
        h('p', { class: 'lead' }, module.summary),
        h('p', {}, h('a', { class: 'btn', href: `#/book/${id}` }, `Read the ${id} chapter`)))),
    h('h2', { class: 'sr' }, 'Its leaves'),
    h('div', { class: 'branch' }, s('svg', { class: 'stem', 'aria-hidden': 'true' }),
      leafCards(ctx, id, lit)),
    h('h2', {}, 'What flows through this branch'),
    flows.length
      ? h('ul', { class: 'flowlist' }, flows.map((flow) => flowItem(ctx, flow)))
      : h('p', {}, 'The map draws no flow to or from this branch.'));
}

/** One stem and a twig to each leaf, thick where it leaves the trunk at the bottom. */
export function drawStem(branch) {
  const drawing = branch.querySelector(':scope > svg');
  const box = branch.getBoundingClientRect();
  const cards = [...branch.querySelectorAll('.leafcard')].map((card) => rectIn(card, box));
  if (!cards.length) return;
  const x = 18;
  const top = cards[0].cy;
  const bottom = branch.clientHeight + 14;
  const paths = [s('path', {
    d: `M ${x - 7} ${bottom} C ${x - 2} ${bottom - 60}, ${x - 2} ${top + 60}, ${x - 1.5} ${top} `
      + `L ${x + 1.5} ${top} C ${x + 3} ${top + 60}, ${x + 4} ${bottom - 60}, ${x + 9} ${bottom} Z`,
    fill: 'var(--bark)',
  })];
  for (const card of cards) {
    paths.push(s('path', { d: `M ${x} ${card.cy + 26} C ${x} ${card.cy + 6}, ${x + 14} ${card.cy}, ${card.l + 4} ${card.cy}`,
      stroke: 'var(--bark)', 'stroke-width': 4, fill: 'none', 'stroke-linecap': 'round' }));
    paths.push(s('path', { d: `M ${card.l - 18} ${card.cy - 2} q 9 -14 18 2 q -11 8 -18 -2 z`,
      fill: 'var(--g-trunk)', transform: 'translate(0 -6)' }));
  }
  drawing.replaceChildren(...paths);
}
