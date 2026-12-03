// Section 2 of a part's chapter: its logic tree, live (ATLAS-SPEC.md section 4). The owner's
// indentation and branching, with connectors drawn by CSS so that a wrapped line keeps its
// guides; "Copy as text" gives TREES.md's own form. A toggle draws the same nodes as a
// flowchart.
import { MARK_WORD, allCodeRefs, countBelow, marksOf, namedCode, renderTree } from '../lib/logic.js';
import { repoHref } from '../lib/atlas.js';
import { h } from './dom.js';
import { flowchart } from './flowchart.js';

const short = (words) => {
  const first = words.split('\n')[0].replace(/\s{2,}/g, ' ').trim();
  return first.length > 60 ? `${first.slice(0, 59)}…` : first;
};

function setFolded(item, folded) {
  const button = item.querySelector(':scope > .lrow > .fold');
  if (!button) return;
  button.setAttribute('aria-expanded', String(!folded));
  item.classList.toggle('folded', folded);
  item.querySelector(':scope > ul').hidden = folded;
}

/** Puts a row's code hint away until the pointer or the focus has left it and come back. */
function putAway(row) {
  row.classList.remove('pinned');
  row.classList.add('dismissed');
  row.querySelector('.codemark').setAttribute('aria-expanded', 'false');
}

let escapeHeard = false;
/** Escape puts away the hint a reader is pointing at or standing in, wherever the focus is. */
function hearEscape() {
  if (escapeHeard) return;
  escapeHeard = true;
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    for (const row of document.querySelectorAll('.lrow.hascode')) {
      if (row.matches(':hover') || row.contains(document.activeElement)) putAway(row);
    }
  });
}

/** The names of the code a line holds, and the button that opens them. Pointing at the line
 *  shows them over the tree without catching the pointer, so the lines below stay usable;
 *  pointing at the button, or standing on it with the keyboard, lets them be followed; a
 *  click or a tap opens them within the tree, which moves the lines below down. */
function codeAt(refs) {
  const hint = h('span', { class: 'codehint' }, 'Code: ', refs.flatMap((ref, i) => [i ? ', ' : '',
    h('a', { href: repoHref(ref.split('::')[0]), translate: 'no' }, ref)]));
  const button = h('button', { type: 'button', class: 'codemark', 'aria-expanded': 'false',
    'aria-label': `Code named here: ${refs.join(', ')}`,
    onclick: (event) => {
      const row = event.currentTarget.closest('.lrow');
      if (row.classList.contains('pinned')) {
        putAway(row);
      } else {
        row.classList.remove('dismissed');
        row.classList.add('pinned');
        button.setAttribute('aria-expanded', 'true');
      }
      // a tap does not give a button the focus everywhere
      button.focus();
    } }, '‹/› code');
  return h('span', { class: 'codeat' }, button, hint);
}

function treeItem(node, branch, refsOf) {
  const marks = marksOf(node);
  const refs = refsOf(node.text);
  const children = node.children.length
    ? h('ul', {}, node.children.map((child) => treeItem(child, node.kind === 'decision', refsOf)))
    : null;
  // the strongest of its marks colours the words
  const tone = marks.find((mark) => mark !== 'then');
  const item = h('li', { class: ['lnode', branch ? 'branch' : '', tone ? `tone-${tone}` : ''].filter(Boolean).join(' '),
    'data-marks': marks.join(' ') });
  const toggle = children
    ? h('button', { type: 'button', class: 'fold', 'aria-expanded': 'true',
      'aria-label': `Lines under “${short(node.text)}”`,
      onclick: () => setFolded(item, !item.classList.contains('folded')) })
    : h('span', { class: 'nofold', 'aria-hidden': 'true' });
  const row = h('div', { class: refs.length ? 'lrow hascode' : 'lrow' }, toggle,
    h('div', { class: 'lbody' },
      marks.length ? marks.map((name) => h('span', { class: `mark mark-${name}` }, MARK_WORD[name])) : null,
      h('span', { class: 'lwords' }, node.text),
      children ? h('span', { class: 'foldednote meta' }, ` · ${countBelow(node)} more ${countBelow(node) === 1 ? 'line' : 'lines'} folded`) : null,
      refs.length ? codeAt(refs) : null));
  if (refs.length) {
    const restore = () => row.classList.remove('dismissed');
    row.addEventListener('mouseleave', restore);
    row.addEventListener('focusout', (event) => { if (!row.contains(event.relatedTarget)) restore(); });
  }
  item.append(row, ...(children ? [children] : []));
  return item;
}

/** The arrows move among the tree's folds and code marks: up and down by line, left to fold or
 *  go to the line above, right to open or go on. Tab works as it does everywhere. */
function arrowKeys(tree, event) {
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
  const at = event.target;
  if (!at.matches('.fold, .codemark')) return;
  const stops = [...tree.querySelectorAll('.fold, .codemark')].filter((el) => el.getClientRects().length);
  const here = stops.indexOf(at);
  const item = at.closest('.lnode');
  const fold = at.matches('.fold');
  const open = at.getAttribute('aria-expanded') === 'true';
  let to = null;
  switch (event.key) {
    case 'ArrowDown': to = stops[here + 1]; break;
    case 'ArrowUp': to = stops[here - 1]; break;
    case 'Home': to = stops[0]; break;
    case 'End': to = stops.at(-1); break;
    case 'ArrowRight':
      if (fold && !open) setFolded(item, false);
      else to = stops[here + 1];
      break;
    case 'ArrowLeft':
      if (fold && open) setFolded(item, true);
      else to = item.parentElement.closest('.lnode')?.querySelector(':scope > .lrow > .fold');
      break;
    default: return;
  }
  event.preventDefault();
  to?.focus();
}

/** One line of a part's tree with what is under it, drawn as the chapter draws it: a rule of
 *  "Where money is decided". */
export function ruleTree(ctx, partId, node) {
  hearEscape();
  const own = ctx.index.parts.get(partId).code ?? [];
  const all = allCodeRefs(ctx.model);
  const tree = h('ul', { class: 'ltree', 'aria-label': `A rule of ${partId}` },
    treeItem(node, false, (words) => namedCode(words, own, all)));
  tree.addEventListener('keydown', (event) => arrowKeys(tree, event));
  return h('div', { class: 'ltreebox' }, tree);
}

const legend = () => h('p', { class: 'legend meta' },
  Object.entries({ then: 'follows the line above it', if: 'a decision',
    stop: 'a decision that ends the path', outcome: 'what comes of it' })
    .flatMap(([mark, words], i) => [i ? '. ' : '', h('span', { class: `mark mark-${mark}` }, MARK_WORD[mark]), ` ${words}`]),
  '. A dashed guide leads to a branch of a decision.');

export function logicBody(ctx, id) {
  hearEscape();
  const part = ctx.index.parts.get(id);
  const own = part.code ?? [];
  const all = allCodeRefs(ctx.model);
  const refsOf = (words) => namedCode(words, own, all);
  const tree = h('ul', { class: 'ltree', 'aria-label': `Logic of ${id}` },
    part.logic.map((root) => treeItem(root, false, refsOf)));
  tree.addEventListener('keydown', (event) => arrowKeys(tree, event));
  const treeBox = h('div', { class: 'ltreebox' }, tree);
  const said = h('p', { class: 'meta copysaid', role: 'status' });
  const byHand = h('textarea', { readonly: true, rows: '10', 'aria-label': 'The tree as text' });
  const copyBox = h('div', { class: 'copybox', hidden: true }, byHand);
  const words = () => renderTree(part.logic).join('\n');

  async function copy() {
    copyBox.hidden = true;
    try {
      await navigator.clipboard.writeText(words());
      said.textContent = 'Copied the tree as text.';
    } catch {
      byHand.value = words();
      copyBox.hidden = false;
      byHand.focus();
      byHand.select();
      said.textContent = 'This browser did not allow copying. The text is selected below: copy it by hand.';
    }
  }
  const foldAll = (folded) => tree.querySelectorAll('.lnode').forEach((item) => setFolded(item, folded));
  const treeTools = h('div', { class: 'treetools', role: 'group', 'aria-label': 'The tree' },
    h('button', { type: 'button', class: 'btn', onclick: () => foldAll(true) }, 'Fold all'),
    h('button', { type: 'button', class: 'btn', onclick: () => foldAll(false) }, 'Unfold all'),
    h('button', { type: 'button', class: 'btn', onclick: copy }, 'Copy as text'));
  const key = legend();
  const chart = flowchart(id, part.logic, own, all);
  chart.node.hidden = true;

  const choose = (flow) => {
    for (const button of seg.querySelectorAll('button')) {
      button.setAttribute('aria-pressed', String(button.dataset.flow === String(flow)));
    }
    for (const el of [treeTools, treeBox, key, said]) el.hidden = flow;
    if (flow) copyBox.hidden = true;
    chart.node.hidden = !flow;
    if (flow) chart.show();
  };
  const way = (flow, label) => h('button', { type: 'button', 'data-flow': String(flow),
    'aria-pressed': String(!flow), onclick: () => choose(flow) }, label);
  const seg = h('div', { class: 'seg', role: 'group', 'aria-label': 'How the logic is drawn' },
    way(false, 'Tree'), way(true, 'Flowchart'));

  return [h('div', { class: 'logic', 'data-logic': id },
    h('div', { class: 'logictools' }, seg, treeTools),
    key, said, copyBox, treeBox, chart.node)];
}
