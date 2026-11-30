// A part's logic tree as the Atlas draws it: what a line is marked with, which code it names,
// and the same tree as text, in TREES.md's own form. No browser in here.

/** The words that mark a line; the colour only repeats them (ATLAS-SPEC.md section 4). */
export const MARK_WORD = { then: 'Then', if: 'If', stop: 'Stops here', outcome: 'Outcome' };

/** From the model's `then`, `kind` and `ends` (tools/architecture_map/model/tree.py). */
export function marksOf(node) {
  const marks = [];
  if (node.then) marks.push('then');
  if (node.kind === 'decision') marks.push(node.ends ? 'stop' : 'if');
  if (node.kind === 'end') marks.push('outcome');
  return marks;
}

const BRANCH = { first: '├── ', last: '└── ', guide: '│   ', blank: '    ' };

function renderChildren(children, prefix, lines) {
  children.forEach((node, position) => {
    const last = position === children.length - 1;
    const [first, ...more] = node.text.split('\n');
    lines.push(prefix + (last ? BRANCH.last : BRANCH.first) + first);
    const below = prefix + (last ? BRANCH.blank : BRANCH.guide);
    for (const part of more) lines.push(below + (node.children.length ? BRANCH.guide : '') + part);
    renderChildren(node.children, below, lines);
  });
}

/** The tree with branch characters, one string a line: what TREES.md shows (tree.py's
 *  `render_tree`, said again so that "Copy as text" gives exactly that). */
export function renderTree(roots) {
  const lines = [];
  for (const root of roots) {
    const [first, ...more] = root.text.split('\n');
    lines.push(first);
    for (const part of more) lines.push((root.children.length ? BRANCH.guide : BRANCH.blank) + part);
    renderChildren(root.children, '', lines);
  }
  return lines;
}

export const countBelow = (node) => node.children
  .reduce((total, child) => total + 1 + countBelow(child), 0);

const symbolOf = (ref) => ref.slice(ref.indexOf('::') + 2);
const escaped = (words) => words.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
// as a whole word: `cfg(` names cfg, `rl.learning_mode` does not name learning_mode
const asWord = (text, name) => new RegExp(`(?<![A-Za-z0-9_.])${escaped(name)}(?![A-Za-z0-9_])`)
  .test(text);
// unmistakably a name of the code, not a word of the sentence
const distinct = (name) => name.includes('_') || /[a-z][A-Z]/.test(name);

/** The `file::function` references a line names: those of its own part by any name, those of
 *  other parts only by a name that cannot be an ordinary word. */
export function namedCode(text, ownRefs, allRefs) {
  const own = ownRefs.filter((ref) => asWord(text, symbolOf(ref)));
  const others = allRefs.filter((ref) => !ownRefs.includes(ref) && distinct(symbolOf(ref))
    && asWord(text, symbolOf(ref)));
  return [...new Set([...own, ...others])];
}

export const allCodeRefs = (model) => [...new Set(model.modules
  .flatMap((m) => m.submodules.flatMap((part) => part.code ?? [])))];
