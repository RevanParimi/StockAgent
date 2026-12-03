// The three Stories (ATLAS-SPEC.md section 7): a list of stops beside a tree that stays on
// screen and lights each stop's parts. Scrolling picks the stop and so do Back and Next; the
// stop is in the address. Nothing moves by itself, and scrolling is never taken over.
import { STORY_IDS, stopsOf, storyList, toldFlows } from '../lib/story.js';
import { code, h } from './dom.js';
import { ruleTree } from './logic.js';
import { drawWood, lightTree, treeView } from './tree.js';

/** What a stop touches, in words: parts and jobs as links, the rest named. */
export const touches = (stop) => h('ul', { class: 'uses touches', 'aria-label': 'What this stop touches' },
  stop.touches.map((touch) => h('li', { 'data-touch': touch.id },
    touch.href ? h('a', { href: touch.href }, touch.label) : h('span', {}, touch.label))));

/** The flows of a stop, in words: the ones to a person have no branch to be drawn to. */
export const told = (ctx, stop) => (stop.flows.length
  ? h('ul', { class: 'told meta', 'aria-label': 'What flows at this stop' },
    toldFlows(ctx.index, stop.flows).map((flow) => h('li', { 'data-flow': `${flow.from}>${flow.to}` }, flow.words)))
  : null);

function gates(job) {
  if (!job.gates.length) return null;
  return h('p', { class: 'meta' }, h('span', { class: 'manager-only' }, 'A switch can turn this job off.'),
    h('span', { class: 'dev-only' }, 'Only when: ', job.gates.flatMap((gate, i) => [i ? ', ' : '', code(gate)])));
}

function stopBody(ctx, stop) {
  if (stop.node) return ruleTree(ctx, stop.part, stop.node);
  return [h('p', { class: 'words' }, stop.words), stop.job ? gates(stop.job) : null];
}

function stopItem(ctx, stop, newGroup) {
  return h('li', { class: 'stop', id: `stop-${stop.n}`, 'data-stop': stop.n, tabindex: '-1', 'data-gloss': 'block' },
    newGroup ? h('h2', {}, stop.group.label) : null,
    h('p', { class: 'eyebrow' }, `Stop ${stop.n} · ${stop.when}`),
    stopBody(ctx, stop),
    touches(stop),
    told(ctx, stop));
}

export function storiesView(ctx) {
  return h('section', {},
    h('h1', {}, 'Stories'),
    h('p', { class: 'lead' }, 'Three walks over the tree. Scroll, or use Back and Next: each stop lights the branches it is about.'),
    h('ul', { class: 'storylist' }, storyList(ctx.model).map((story) => h('li', {},
      h('a', { class: 'storycard', href: `#/story/${story.id}` },
        h('span', { class: 'nm' }, story.title),
        h('span', { class: 'sum' }, story.lead),
        h('span', { class: 'meta' }, `${stopsOf(ctx.index, ctx.curated, story.id).length} stops`))))));
}

export function storyView(ctx, address) {
  const meta = storyList(ctx.model).find((story) => story.id === address.id);
  const stops = stopsOf(ctx.index, ctx.curated, address.id);
  const count = stops.length;
  const tree = treeView(ctx, { compact: true });
  const panel = h('div', { class: 'storytree' }, tree);
  const where = h('p', { class: 'where', role: 'status' });
  // aria-disabled, not disabled: the button keeps the keyboard's focus at the Story's ends
  const way = (step, words) => h('button', { type: 'button', class: 'btn', 'data-way': step, onclick: () => move(step) }, words);
  const back = way(-1, 'Back');
  const next = way(1, 'Next');
  const side = h('div', { class: 'storyside' },
    h('div', { class: 'storynav', role: 'group', 'aria-label': 'Stops' }, back, where, next), panel);
  const items = stops.map((stop, i) => stopItem(ctx, stop,
    Boolean(stop.group) && stop.group.id !== stops[i - 1]?.group.id));
  const list = h('ol', { class: 'stops' }, items);
  const groups = stops.filter((stop, i) => stop.group && stop.group.id !== stops[i - 1]?.group.id);
  const node = h('section', { class: 'story', 'data-story': address.id },
    h('a', { class: 'back', href: '#/story' }, '← All stories'),
    h('p', { class: 'eyebrow' }, `Story · ${count} stops`),
    h('h1', {}, meta.title),
    h('p', { class: 'lead' }, meta.lead),
    groups.length ? h('nav', { 'aria-label': 'The Story’s groups' },
      h('ul', { class: 'askchips' }, groups.map((stop) => h('li', {},
        h('a', { class: 'askchip', href: `#/story/${address.id}/${stop.n}` }, stop.group.label))))) : null,
    h('p', { class: 'meta' }, 'Other stories: ', STORY_IDS.filter((id) => id !== address.id)
      .flatMap((id, i) => [i ? ', ' : '', h('a', { href: `#/story/${id}` },
        storyList(ctx.model).find((story) => story.id === id).title)])),
    h('div', { class: 'storygrid' }, side, h('div', { class: 'stopcolumn' }, list,
      // room under the last stop, so that scrolling can reach it
      h('div', { class: 'tail', 'aria-hidden': 'true' }))));

  let current = 1;
  let held = null; // where a jump left the page: until the reader scrolls on, its stop stands
  let frame = 0;
  let timer = 0;
  let measured = 0;
  const topHeight = () => document.querySelector('.top').offsetHeight;
  const beside = () => list.getBoundingClientRect().left >= side.getBoundingClientRect().right - 1;
  const stuck = () => getComputedStyle(side).position === 'sticky';
  /** The height a stop's top must reach to be the one: just under what stays on the screen. */
  const line = () => topHeight() + (!beside() && stuck() ? side.offsetHeight : 0) + 24;

  function paint(n) {
    current = n;
    items.forEach((item, i) => {
      item.classList.toggle('current', i === n - 1);
      if (i === n - 1) item.setAttribute('aria-current', 'step');
      else item.removeAttribute('aria-current');
    });
    lightTree(ctx, tree, stops[n - 1]);
    drawWood(tree);
    where.textContent = `Stop ${n} of ${count}`;
    back.setAttribute('aria-disabled', String(n === 1));
    next.setAttribute('aria-disabled', String(n === count));
    node.dataset.stop = String(n);
    ctx.offerPause();
  }

  const address_ = () => `#/story/${address.id}/${current}`;
  /** The stop goes into the address when it has settled: a scroll passes many. */
  function noteStop() {
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (window.location.hash.startsWith(`#/story/${address.id}`)) ctx.replace(address_());
    }, 120);
  }

  function jump(n) {
    paint(n);
    window.scrollTo(0, items[n - 1].getBoundingClientRect().top + window.scrollY - line() + 8);
    held = window.scrollY;
  }

  function move(step) {
    const to = Math.min(count, Math.max(1, current + step));
    if (to === current) return;
    jump(to);
    noteStop();
  }

  function reached() {
    // at the foot of the page the last stop, however tall the screen
    if (window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2) return count;
    const under = line() + 2;
    let found = 1;
    for (let i = 0; i < count && items[i].getBoundingClientRect().top <= under; i += 1) found = i + 1;
    return found;
  }

  function onScroll() {
    if (frame) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      if (held !== null) {
        if (Math.abs(window.scrollY - held) < 2) return;
        held = null;
      }
      const n = reached();
      if (n !== current) {
        paint(n);
        noteStop();
      }
    });
  }

  /** The tree's box is as tall as its tallest stop, so that the stops do not move under the
   *  reader when a branch's lit parts take another line. Measured again for a new width. */
  function settle() {
    const width = panel.clientWidth;
    if (width !== measured) {
      measured = width;
      panel.style.minHeight = '';
      let tallest = 0;
      for (const stop of stops) {
        lightTree(ctx, tree, stop);
        tallest = Math.max(tallest, tree.offsetHeight);
      }
      panel.style.minHeight = `${tallest}px`;
      paint(current);
    } else if (tree.offsetHeight > parseFloat(panel.style.minHeight || '0')) {
      panel.style.minHeight = `${tree.offsetHeight}px`; // a larger font arrived
    }
    // the tree stays only where it fits: beside the stops it needs the screen's height, above
    // them it leaves a quarter of it to them
    const room = (window.innerHeight - topHeight()) * (beside() ? 1 : 0.75);
    node.classList.toggle('loose', side.offsetHeight > room);
    // what stays on the screen above the stops, so that the keyboard's focus is not under it
    node.style.setProperty('--panel-h', !beside() && stuck() ? `${side.offsetHeight}px` : '0px');
  }

  return {
    node,
    settle,
    mount() {
      const n = Math.min(count, address.stop);
      current = n;
      settle();
      paint(n);
      if (n !== address.stop) ctx.replace(address_());
      if (n > 1) {
        jump(n);
        items[n - 1].focus({ preventScroll: true });
      }
      window.addEventListener('scroll', onScroll, { passive: true });
      window.addEventListener('resize', settle);
    },
    dispose() {
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', settle);
      cancelAnimationFrame(frame);
      clearTimeout(timer);
    },
  };
}
