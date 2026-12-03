// The StockAgent Atlas: a developer documentation page, drawn from the model inside it.
// ATLAS-SPEC.md is its design. Nothing here ships in the app, and the app reads none of it.
import './styles.css';
import { checkTiers, indexModel } from './lib/atlas.js';
import { askAddress, pageTitle, parseAddress, withVoice } from './lib/route.js';
import { h } from './ui/dom.js';
import { REDUCED, applyPause, offerPause, togglePause } from './ui/motion.js';
import { drawWood, treeView } from './ui/tree.js';
import { branchView, drawStem } from './ui/branch.js';
import { chapterView, sharedView } from './ui/chapter.js';
import { setupSearch } from './ui/search.js';
import { askView } from './ui/ask.js';
import { storiesView, storyView } from './ui/story.js';
import { overlayBar, overlayView } from './ui/overlay.js';
import { setupGlossary } from './ui/glossary.js';

const embedded = (id) => JSON.parse(document.getElementById(id).textContent);
const model = embedded('model');
const curated = embedded('atlas');
const written = embedded('written');
const kt = embedded('kt');
const problems = checkTiers(model, curated);
if (problems.length) throw new Error(`curated/atlas.yaml cannot draw this model: ${problems.join('; ')}`);

const root = document.documentElement;
const main = document.getElementById('main');
const motionButton = document.getElementById('motion');
const themeButton = document.getElementById('theme');
const askLink = document.querySelector('[data-nav="ask"]');

// what the reader chose is kept for them; a blocked store only loses the choice
const keep = (name, value) => { try { localStorage.setItem(name, value); } catch { /* blocked */ } };
const kept = (name) => { try { return localStorage.getItem(name); } catch { return null; } };

function showVoice(dev) {
  root.dataset.voice = dev ? 'developer' : 'manager';
  for (const button of document.querySelectorAll('.voice button')) {
    button.setAttribute('aria-pressed', String(button.dataset.dev === String(dev)));
  }
}

const ctx = {
  model,
  curated,
  written,
  kt,
  index: indexModel(model),
  isDev: () => root.dataset.voice === 'developer',
  // the reader's own switch: the one thing about the voice that is kept
  setVoice(dev) {
    showVoice(dev);
    keep('atlas-voice', root.dataset.voice);
    noteAddress(withVoice(window.location.hash, dev));
    root.dataset.rendered = window.location.hash;
  },
  render: () => render(),
  /** The address follows what is shown on the same page, without drawing it again. */
  replace(hash) {
    noteAddress(ctx.isDev() ? withVoice(hash, true) : hash);
    root.dataset.rendered = window.location.hash;
  },
  offerPause: () => offerPause(motionButton),
  gloss: (element) => words.mark(element),
  /** To an address: the same one again changes no hash, so it is drawn again by hand. */
  go(hash) {
    if (withVoice(window.location.hash, false) === hash) render();
    else window.location.hash = hash;
  },
};

const words = setupGlossary(ctx);

/** The address of the page shown, marked as shown, so Back and Forward restore its voice. */
function noteAddress(hash) {
  try {
    history.replaceState({ shown: true }, '', hash || window.location.href);
  } catch { /* a browser that limits how often: the next one carries the address */ }
}

function viewFor(address) {
  const treeSection = (notice) => ({
    nav: 'tree',
    node: h('section', {},
      notice ? h('p', { class: 'callout', role: 'status' }, notice) : null,
      h('div', { class: 'hero' },
        h('p', { class: 'eyebrow' }, `${model.modules.length} branches · ${ctx.index.parts.size} leaves`),
        h('h1', {}, 'One product, one tree'),
        h('p', { class: 'lead' }, model.product)),
      overlayBar(null),
      treeView(ctx),
      h('p', { class: 'hint' }, 'Choose a branch to unfold it. Each small leaf on a branch is one chapter of the Book.',
        REDUCED.matches ? null : ' The moving dots show which way data flows.')),
  });
  switch (address.view) {
    case 'tree': return address.overlay ? { nav: 'tree', ...overlayView(ctx, address) } : treeSection();
    case 'branch': return { nav: 'tree', node: branchView(ctx, address.id, address.leaf) };
    case 'chapter': return { nav: 'book', node: chapterView(ctx, address.id, address.section) };
    case 'shared': return { nav: 'book', node: sharedView(ctx) };
    case 'ask': return { nav: 'ask', ...askView(ctx, address) };
    case 'stories': return { nav: 'stories', node: storiesView(ctx) };
    case 'story': return { nav: 'stories', ...storyView(ctx, address) };
    default: return treeSection('That address was not found. Here is the whole tree.');
  }
}

let shown = null; // the view on the screen
function redraw() {
  root.style.setProperty('--top-h', `${document.querySelector('.top').offsetHeight}px`);
  document.querySelectorAll('.tree').forEach(drawWood);
  document.querySelectorAll('div.branch').forEach(drawStem);
  shown?.settle?.();
  applyPause();
}

// the wood and the stem are drawn from where the labels are: draw again when their box changes
// (a new width, a larger font or a zoom)
const watcher = new ResizeObserver(() => redraw());
function watch(drawings) {
  watcher.disconnect();
  drawings.forEach((drawing) => watcher.observe(drawing));
}

let first = true;
let renders = 0;
function render() {
  const address = parseAddress(window.location.hash, ctx.index);
  // `?v=dev` shows the developer voice. An address without it that was shown before (Back,
  // Forward, a reload) was shown to a manager, or it would carry it. A new one keeps the
  // voice the reader is in.
  const dev = address.dev || (history.state?.shown ? false : ctx.isDev());
  showVoice(dev);
  // the address says what is shown, so that it can be shared
  noteAddress(dev && !address.dev ? withVoice(window.location.hash, true) : window.location.hash);
  shown?.dispose?.();
  shown = null;
  words.hide();
  const view = viewFor(address);
  document.getElementById('search').close();
  main.replaceChildren(view.node);
  words.mark(main);
  document.title = pageTitle(address, ctx.index);
  // Ask is asked of where the reader stands
  const here = { branch: address.id, chapter: address.id, ask: address.id }[address.view] ?? 'all';
  askLink.href = askAddress(here);
  for (const way of document.querySelectorAll('[data-nav]')) {
    if (way.dataset.nav === view.nav) way.setAttribute('aria-current', 'page');
    else way.removeAttribute('aria-current');
  }
  window.scrollTo(0, 0);
  redraw();
  watch(main.querySelectorAll('.tree, div.branch'));
  offerPause(motionButton);
  // a deep link's section or leaf takes the focus, so the next Tab goes on from there
  const heading = address.section && document.getElementById(`sec-${address.section}`);
  const target = view.focus || heading || (address.leaf && main.querySelector('.leafcard.lit'));
  if (target && target.getClientRects().length) {
    if (heading) heading.setAttribute('tabindex', '-1');
    target.scrollIntoView({ block: heading || view.focus ? 'start' : 'center' });
    target.focus({ preventScroll: true });
  } else if (!first) {
    main.focus({ preventScroll: true });
  }
  first = false;
  // after the page's own focus and scroll: a Story and an overlay place themselves
  shown = view;
  view.mount?.();
  renders += 1;
  root.dataset.view = address.view;
  root.dataset.rendered = window.location.hash;
  root.dataset.renders = String(renders);
  root.dataset.ready = 'true';
}

function setTheme(theme) {
  root.dataset.theme = theme;
  document.querySelector('meta[name="color-scheme"]').content = theme;
  document.querySelector('meta[name="theme-color"]').content = theme === 'dark' ? '#17140f' : '#f6f1e6';
  themeButton.setAttribute('aria-pressed', String(theme === 'dark'));
}

setTheme(kept('atlas-theme') === 'dark' ? 'dark' : 'light');
showVoice(kept('atlas-voice') === 'developer');
themeButton.addEventListener('click', () => {
  const to = root.dataset.theme === 'dark' ? 'light' : 'dark';
  setTheme(to);
  keep('atlas-theme', to);
});
motionButton.addEventListener('click', () => togglePause(motionButton));
document.getElementById('skip').addEventListener('click', (event) => {
  event.preventDefault();
  main.focus();
});
setupSearch(ctx, document.getElementById('search-open'));
document.getElementById('stamp').append(h('p', {},
  'Developer documentation: not part of the app. It works offline and sends nothing. '
  + `Drawn from the map of the code, read at ${model.stamp.commit.slice(0, 7)}. File lists and routes are as of that reading; a production value is shown only where KT section 1 states one.`));
window.addEventListener('hashchange', render);
REDUCED.addEventListener('change', render);
window.addEventListener('resize', () => root.style.setProperty('--top-h', `${document.querySelector('.top').offsetHeight}px`));
render();
document.fonts?.ready.then(redraw);
