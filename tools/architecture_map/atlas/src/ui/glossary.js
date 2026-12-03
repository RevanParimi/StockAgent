// The product's words in the text: the first use of each is a button that shows its
// definition on hover, on focus and on a tap, until the reader leaves it or presses Escape.
// One tooltip for the page; the text itself is not changed, only wrapped.
import { splitTerms } from '../lib/glossary.js';
import { h, text } from './dom.js';

// where a word is left alone: what is already a control, a name of the code, a heading, a
// drawing, a table, a source line, or a list of names
const SKIP = 'a, button, code, h1, h2, h3, summary, label, textarea, input, output, svg, table, '
  + '.ltree, .flow, .source, .checked, .eyebrow, .crumbs, .touches, .gloss';
// what stands against a word without a space stays on its line: a quote or bracket before it,
// the stop, comma or ’s after it
const BEFORE = /[("'“‘[]+$/;
const AFTER = /^[^\s\u2013\u2014/-]+/;

export function setupGlossary(ctx) {
  const glossary = ctx.curated.glossary;
  const tip = h('div', { class: 'glosstip', id: 'glosstip', role: 'tooltip', hidden: true });
  const definitions = h('div', { hidden: true }, glossary.map((entry) => h('p', { id: `gloss-def-${entry.word}` }, entry.says)));
  document.body.append(tip, definitions);
  let owner = null;
  let leaving = 0;

  function place() {
    const word = owner.getBoundingClientRect();
    const wide = document.documentElement.clientWidth;
    tip.style.left = `${Math.max(8, Math.min(word.left, wide - tip.offsetWidth - 8))}px`;
    const under = word.bottom + 4;
    tip.style.top = `${under + tip.offsetHeight <= window.innerHeight - 8 ? under
      : Math.max(8, word.top - tip.offsetHeight - 4)}px`;
  }
  function show(button) {
    clearTimeout(leaving);
    owner = button;
    const entry = glossary.find((one) => one.word === button.dataset.term);
    tip.replaceChildren(h('strong', {}, `${entry.word[0].toUpperCase()}${entry.word.slice(1)}`), `: ${entry.says}`);
    tip.hidden = false;
    place();
  }
  function hide() {
    clearTimeout(leaving);
    owner = null;
    tip.hidden = true;
  }
  /** Soon, so that the pointer can cross from the word to its definition. */
  const hideSoon = () => {
    clearTimeout(leaving);
    leaving = setTimeout(() => { if (owner !== document.activeElement) hide(); }, 200);
  };
  const word = (event) => event.target.closest?.('.gloss');
  document.addEventListener('pointerover', (event) => { if (word(event)) show(word(event)); });
  document.addEventListener('pointerout', (event) => { if (word(event)) hideSoon(); });
  tip.addEventListener('pointerenter', () => clearTimeout(leaving));
  tip.addEventListener('pointerleave', hideSoon);
  document.addEventListener('focusin', (event) => { if (word(event)) show(word(event)); });
  document.addEventListener('focusout', (event) => { if (word(event) === owner) hide(); });
  document.addEventListener('click', (event) => { if (word(event)) show(word(event)); });
  // a browser that gives a tapped button no focus has no blur to close it by
  document.addEventListener('pointerdown', (event) => {
    if (owner && !word(event) && !tip.contains(event.target)) hide();
  });
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape' && owner) hide(); });
  window.addEventListener('scroll', () => {
    if (!owner) return;
    if (owner.isConnected) place();
    else hide();
  }, { passive: true, capture: true });

  function mark(node, used) {
    const pieces = splitTerms(node.textContent, glossary, used);
    if (!pieces.some((piece) => piece.entry)) return;
    const out = [];
    for (let i = 0; i < pieces.length; i += 1) {
      const { text: words, entry } = pieces[i];
      if (!entry) {
        if (words) out.push(text(words));
        continue;
      }
      const button = h('button', { type: 'button', class: 'gloss', 'data-term': entry.word,
        'aria-describedby': `gloss-def-${entry.word}` }, words);
      const last = out.at(-1);
      const opening = last?.nodeType === Node.TEXT_NODE ? BEFORE.exec(last.textContent)?.[0] : null;
      if (opening) last.textContent = last.textContent.slice(0, -opening.length);
      const after = pieces[i + 1];
      const closing = after && !after.entry ? AFTER.exec(after.text)?.[0] : null;
      if (closing) after.text = after.text.slice(closing.length);
      out.push(opening || closing ? h('span', { class: 'nowrap' }, opening, button, closing) : button);
    }
    node.replaceWith(...out);
  }

  function walk(element, used) {
    for (const child of [...element.childNodes]) {
      if (child.nodeType === Node.TEXT_NODE) {
        mark(child, used);
      } else if (child.nodeType === Node.ELEMENT_NODE) {
        // a new section starts again
        if (child.tagName === 'H2') used.clear();
        if (child.matches(SKIP) || child.hasAttribute('data-gloss')) continue;
        // each voice marks its own words: the other's are not on the screen
        walk(child, child.matches('.manager-only, .dev-only') ? new Set(used) : used);
      }
    }
  }

  return {
    hide,
    /** Marks the words in `root` and under it, wherever a text asks for it (`data-gloss`). */
    mark(root) {
      const asked = [...(root.matches?.('[data-gloss]') ? [root] : []), ...root.querySelectorAll('[data-gloss]')];
      for (const element of asked) walk(element, new Set());
    },
  };
}
