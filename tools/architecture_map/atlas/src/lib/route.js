// The Atlas's addresses (docs/architecture-map/ATLAS-SPEC.md section 2). No browser in here.
import { moduleOf, nameOf } from './atlas.js';
import { STORY_IDS, minutesOf, storyList } from './story.js';

// The sections an address may name, in the chapter's order. A module has no `how` of its own.
export const SECTIONS = ['why', 'how', 'example', 'when', 'io', 'settings', 'code', 'check', 'ask'];
/** The longest typed question an address keeps. */
export const QUESTION = 300;
/** The overlays of the home tree, one at a time (ATLAS-SPEC.md section 7). */
export const OVERLAYS = ['money', 'day', 'follow'];

const CLOCK = /^([01]\d|2[0-3]):[0-5]\d$/;
const COUNT = /^[1-9]\d{0,3}$/;

/** The home tree, with what is shown on it. A time or a stop the address gets wrong is left
 *  out, so that the page picks one and corrects the address. */
function treeAddress(query, dev) {
  const asked = new URLSearchParams(query);
  const overlay = asked.get('overlay');
  if (overlay === null) return { view: 'tree', dev };
  if (!OVERLAYS.includes(overlay)) return { view: 'lost', dev };
  const t = asked.get('t');
  const n = asked.get('n');
  return {
    view: 'tree', overlay, dev,
    t: t !== null && CLOCK.test(t) ? minutesOf(t) : null,
    n: n !== null && COUNT.test(n) ? Number(n) : null,
  };
}

const split = (hash) => {
  const text = String(hash ?? '');
  const at = text.indexOf('?');
  return at < 0 ? [text, ''] : [text.slice(0, at), text.slice(at + 1)];
};

/** What an address asks for. An address the Atlas does not know is `lost`. */
export function parseAddress(hash, index) {
  const [path, query] = split(String(hash ?? '').replace(/^#/, ''));
  const dev = new URLSearchParams(query).get('v') === 'dev';
  const lost = { view: 'lost', dev };
  let steps;
  try {
    steps = path.split('/').filter(Boolean).map(decodeURIComponent);
  } catch {
    return lost;
  }
  const [first, second, third, ...rest] = steps;
  if (rest.length) return lost;
  if (first === 'story') {
    if (second === undefined) return { view: 'stories', dev };
    if (!STORY_IDS.includes(second) || (third !== undefined && !COUNT.test(third))) return lost;
    // a stop past the Story's end is the last one: the page says which and corrects the address
    return { view: 'story', id: second, stop: Number(third ?? 1), dev };
  }
  if (first === 'ask') {
    const scope = second ?? 'all';
    if (scope !== 'all' && !index.modules.has(scope) && !index.parts.has(scope)) return lost;
    const typed = (new URLSearchParams(query).get('q') ?? '').slice(0, QUESTION).trim();
    return { view: 'ask', id: scope, question: third ?? null, typed, dev };
  }
  if (first === undefined) return { view: 'tree', dev };
  if (first === 'tree') {
    if (third !== undefined) return lost;
    if (second === undefined) return treeAddress(query, dev);
    if (index.modules.has(second)) return { view: 'branch', id: second, dev };
    if (index.parts.has(second)) return { view: 'branch', id: moduleOf(second), leaf: second, dev };
    return lost;
  }
  if (first === 'book') {
    if (second === undefined) return { view: 'chapter', id: index.first, section: null, dev };
    if (second === 'shared') return third === undefined ? { view: 'shared', dev } : lost;
    if (!index.modules.has(second) && !index.parts.has(second)) return lost;
    if (third !== undefined && !SECTIONS.includes(third)) return lost;
    return { view: 'chapter', id: second, section: third ?? null, dev };
  }
  return lost;
}

/** The guide's address: a chapter (or `all`), with an asked question's id or a typed one. */
export function askAddress(scope, { question = null, typed = '' } = {}) {
  const path = `#/ask/${scope}${question ? `/${encodeURIComponent(question)}` : ''}`;
  const words = typed.trim().slice(0, QUESTION);
  return words ? `${path}?${new URLSearchParams({ q: words })}` : path;
}

/** The same address in the developer voice or without it (`?v=dev` follows the address). */
export function withVoice(hash, dev) {
  const [path, query] = split(hash || '#/tree');
  const kept = new URLSearchParams(query);
  kept.delete('v');
  if (dev) kept.set('v', 'dev');
  const tail = kept.toString().replace(/%3A/g, ':'); // a time reads as one: t=17:00
  return tail ? `${path}?${tail}` : path;
}

const OVERLAY_TITLE = {
  money: 'Tree: where money is decided', day: 'Tree: the day', follow: 'Tree: follow a stock',
};

export function pageTitle(address, index) {
  const what = {
    tree: () => OVERLAY_TITLE[address.overlay] ?? 'Tree',
    stories: () => 'Stories',
    story: () => storyList(index.model).find((story) => story.id === address.id).title,
    branch: () => `${nameOf(index, address.id)} branch`,
    chapter: () => (index.modules.has(address.id)
      ? `${address.id} ${index.modules.get(address.id).name}` : nameOf(index, address.id)),
    shared: () => 'Files of no module',
    ask: () => (address.id === 'all' ? 'Ask the Atlas' : `Ask about ${nameOf(index, address.id)}`),
    lost: () => 'Not found',
  }[address.view]();
  return `${what} · StockAgent Atlas`;
}
