// The overlays of the home tree, one at a time (ATLAS-SPEC.md section 7): where money is
// decided, the day, and a stock followed stop by stop. Each is in the address.
import { nameOf } from '../lib/atlas.js';
import { moneyParts } from '../lib/money.js';
import {
  HALF, HALVES, TRACE, busyHalf, clockWords, halfOf, halfWords, jobStarts, lightOf, minutesOf,
  startsIn, traceStops,
} from '../lib/story.js';
import { h } from './dom.js';
import { told, touches } from './story.js';
import { drawWood, lightTree, treeView } from './tree.js';

const NAMES = [[null, 'Plain tree'], ['money', 'Where money is decided'], ['day', 'The day'],
  ['follow', 'Follow a stock']];

/** The ways to look at the tree: real links, the one shown marked. */
export function overlayBar(current) {
  return h('nav', { class: 'overlaybar', 'aria-label': 'Show on the tree' },
    h('ul', { class: 'askchips' }, NAMES.map(([id, words]) => h('li', {},
      h('a', { class: 'askchip', href: id ? `#/tree?overlay=${id}` : '#/tree',
        'aria-current': id === current ? 'true' : null }, words)))));
}

const heading = (title, lead) => h('div', { class: 'hero' },
  h('p', { class: 'eyebrow' }, 'The tree'), h('h1', {}, title), h('p', { class: 'lead' }, lead));

/** An address that follows what the reader does: written once it settles, and only while the
 *  tree with this overlay is still the page. */
function follower(ctx, overlay) {
  let timer = 0;
  const still = () => window.location.hash.includes(`overlay=${overlay}`);
  return {
    now: (query) => { if (still()) ctx.replace(`#/tree?overlay=${overlay}&${query}`); },
    soon(query) {
      clearTimeout(timer);
      timer = setTimeout(() => this.now(query), 120);
    },
    stop: () => clearTimeout(timer),
  };
}

function money(ctx) {
  const parts = moneyParts(ctx.model, ctx.curated.money);
  const rules = ctx.curated.money.rules.length;
  const tree = treeView(ctx);
  lightTree(ctx, tree, lightOf(ctx.index, parts.map((part) => part.id)));
  return {
    title: 'Where money is decided',
    lead: `${parts.length} of the leaves, ringed in gold, hold the ${rules} rules picked out as deciding a buy, a sale or a size, money in the books, a forecast or its grade, or who may see an account.`,
    body: [tree,
      h('p', {}, h('a', { class: 'btn', href: '#/story/money' }, 'Walk every rule: the Story')),
      h('h2', {}, 'The leaves that hold a rule'),
      h('ul', { class: 'moneyparts' }, parts.map((part) => h('li', { 'data-part': part.id },
        h('a', { href: `#/book/${part.id}/how` }, nameOf(ctx.index, part.id)),
        h('span', { class: 'meta' }, ` ${part.rules} ${part.rules === 1 ? 'rule' : 'rules'}`))))],
  };
}

function day(ctx, address) {
  let from = halfOf(address.t ?? minutesOf('16:30'));
  const tree = treeView(ctx, { compact: true });
  const busy = new Set(jobStarts(ctx.model).map((start) => halfOf(start.minute)));
  const sun = h('input', { id: 'sun', type: 'range', min: '0', max: String(HALVES - 1), step: '1',
    value: String(from / HALF) });
  const says = h('output', { for: 'sun', class: 'sunsays' });
  const count = h('p', { class: 'startcount', role: 'status' });
  const list = h('ul', { class: 'starting' });
  const writer = follower(ctx, 'day');
  const at = (index) => `calc(var(--thumb) / 2 + (100% - var(--thumb)) * ${index / (HALVES - 1)})`;
  const marks = h('div', { class: 'sunmarks', 'aria-hidden': 'true' },
    [...busy].sort((a, b) => a - b).map((minute) => h('i', { style: `left: ${at(minute / HALF)}`, 'data-busy': clockWords(minute) })));
  const hours = h('div', { class: 'sunhours', 'aria-hidden': 'true' },
    [0, 6, 12, 18].map((hour) => h('span', { style: `left: ${at(hour * 2)}` }, clockWords(hour * 60))));

  function show() {
    const starts = startsIn(ctx.model, from);
    says.textContent = halfWords(from);
    sun.setAttribute('aria-valuetext', halfWords(from));
    lightTree(ctx, tree, lightOf(ctx.index, starts.map((start) => start.job.module)));
    drawWood(tree);
    if (starts.length) {
      count.textContent = `${starts.length} ${starts.length === 1 ? 'job starts' : 'jobs start'} from ${halfWords(from)}.`;
    } else {
      const later = startsIn(ctx.model, busyHalf(ctx.model, from))[0];
      count.textContent = `Nothing starts from ${halfWords(from)}. The next start is at ${later.time}.`;
    }
    list.replaceChildren(...starts.map(({ job, time }) => {
      const reach = job.lights.filter((id) => ctx.index.parts.has(id) && id !== job.module);
      return h('li', { 'data-job': job.id },
        h('p', {}, h('strong', {}, `${time} · ${job.schedule.when}: ${job.name}`)),
        h('p', {}, h('a', { href: `#/book/${job.module}/when` }, nameOf(ctx.index, job.module)), `: ${job.does}.`),
        reach.length ? h('p', { class: 'meta' }, `A run can reach: ${reach.map((id) => nameOf(ctx.index, id)).join(', ')}.`) : null);
    }));
  }

  function set(minute) {
    from = minute;
    sun.value = String(from / HALF);
    show();
    writer.soon(`t=${clockWords(from)}`);
  }
  sun.addEventListener('input', () => set(Number(sun.value) * HALF));
  const hop = (way, words) => h('button', { type: 'button', class: 'btn', 'data-hop': way,
    onclick: () => set(busyHalf(ctx.model, from, way)) }, words);

  return {
    title: 'The day',
    lead: 'Move the sun across the clock, in Indian time. A leaf lights when a job of its own starts in that half hour, whatever day it runs on.',
    body: [h('div', { class: 'daybar' },
      h('p', { class: 'sunline' }, h('label', { for: 'sun' }, 'Time of day (IST)'), says),
      h('div', { class: 'suntrack' }, marks, sun, hours),
      h('div', { class: 'hops' }, hop(-1, 'Earlier start'), hop(1, 'Later start'))),
    tree, count, list],
    mount() {
      show();
      if (/[?&]t=/.test(window.location.hash)) writer.now(`t=${clockWords(from)}`);
    },
    dispose: writer.stop,
  };
}

function followStock(ctx, address) {
  const stops = traceStops(ctx.index);
  const count = stops.length;
  let n = Math.min(count, address.n ?? 1);
  const tree = treeView(ctx, { compact: true });
  tree.classList.add('seeded');
  const seed = h('span', { class: 'seed', 'aria-hidden': 'true' });
  tree.append(seed);
  const where = h('p', { class: 'where', role: 'status' });
  const card = h('div', { class: 'stop current followcard', 'data-gloss': 'block' });
  const story = h('a', { class: 'readstory' }, 'Read this stop in the Story');
  const writer = follower(ctx, 'follow');
  const way = (step, words) => h('button', { type: 'button', class: 'btn', 'data-way': step,
    onclick: () => {
      const to = Math.min(count, Math.max(1, n + step));
      if (to === n) return;
      n = to;
      show();
      writer.soon(`n=${n}`);
    } }, words);
  const back = way(-1, 'Back');
  const next = way(1, 'Next');

  function show() {
    const stop = stops[n - 1];
    lightTree(ctx, tree, stop);
    seed.dataset.at = stop.primary ?? '';
    drawWood(tree);
    where.textContent = `Stop ${n} of ${count}`;
    back.setAttribute('aria-disabled', String(n === 1));
    next.setAttribute('aria-disabled', String(n === count));
    card.dataset.stop = String(n);
    card.replaceChildren(h('p', { class: 'eyebrow' }, `Stop ${n} · ${stop.when}`),
      h('p', { class: 'words' }, stop.words), touches(stop), ...[told(ctx, stop)].filter(Boolean));
    story.href = `#/story/${TRACE}/${n}`;
    ctx.gloss(card);
    ctx.offerPause();
  }

  return {
    title: 'Follow a stock',
    lead: 'The made-up stock XYZ, stop by stop: the gold seed stands on the part it has reached.',
    body: [h('div', { class: 'storynav', role: 'group', 'aria-label': 'Stops' }, back, where, next),
      tree, card, h('p', {}, story)],
    mount() {
      show();
      if (/[?&]n=/.test(window.location.hash)) writer.now(`n=${n}`);
    },
    dispose: writer.stop,
  };
}

const OVERLAY = { money, day, follow: followStock };

/** The home tree with an overlay on it. */
export function overlayView(ctx, address) {
  const shown = OVERLAY[address.overlay](ctx, address);
  return {
    node: h('section', { class: 'overlay', 'data-overlay': address.overlay },
      heading(shown.title, shown.lead), overlayBar(address.overlay), shown.body),
    mount: shown.mount,
    dispose: shown.dispose,
  };
}
