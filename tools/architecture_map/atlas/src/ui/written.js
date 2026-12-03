// The written sections of a chapter (ATLAS-SPEC.md section 4: 1, 3, 8 and 9). Each is drawn
// from curated/atlas/<module>.yaml, or as a labelled empty slot while it is not written.
import { filesNamed, splitSource } from '../lib/written.js';
import { repoHref } from '../lib/atlas.js';
import { QUESTION, askAddress } from '../lib/route.js';
import { code, h } from './dom.js';

/** Words with `code names` in backticks. */
const inline = (words) => String(words).split('`').map((part, i) => (i % 2 ? code(part) : part));

/** A text for both voices, or one for each. */
export const voiced = (value) => (typeof value === 'string' ? inline(value) : [
  h('span', { class: 'manager-only' }, inline(value.manager)),
  h('span', { class: 'dev-only' }, inline(value.developer)),
]);

/** A source: a function links to its file; a setting, a job or a KT section is named. */
export function sourceLine(ctx, line) {
  const parts = splitSource(line).map((segment) => {
    const [file, symbol] = segment.split('::');
    const found = symbol === undefined ? [] : filesNamed(ctx.model, file);
    return found.length === 1
      ? h('a', { href: repoHref(found[0]), translate: 'no' }, segment)
      : h('code', { translate: 'no' }, segment);
  });
  return h('p', { class: 'meta source' }, 'Source: ',
    parts.flatMap((part, i) => (i ? [' · ', part] : [part])));
}

export const checkedLine = (checked) => h('p', { class: 'meta checked' },
  `Checked by ${checked.by} on ${checked.date}, against ${checked.revision}.`);

/** A part that is not written yet, said in words. */
const slot = (name, words) => h('p', { class: 'slot', 'data-slot': name },
  h('strong', {}, 'Not written yet. '), words);

const chapterEntry = (ctx, id) => ctx.written.chapters[id] ?? {};

export function whyBody(ctx, id) {
  const { why, checked } = chapterEntry(ctx, id);
  if (!why) return [slot('why', 'This is where two or three sentences say what would go wrong without this part.')];
  return [why.map((line) => h('p', {}, voiced(line))), checkedLine(checked)];
}

export function exampleBody(ctx, id) {
  const { example, checked } = chapterEntry(ctx, id);
  if (!example) {
    return [slot('example', 'This is where one case, made up or labelled, is followed through the part step by step.')];
  }
  return [
    h('h3', {}, voiced(example.title)),
    h('p', { class: 'meta' }, voiced(example.note)),
    h('ol', { class: 'steps' }, example.steps.map((step) => h('li', {},
      h('strong', {}, voiced(step.step)), ': ', voiced(step.text)))),
    example.table ? h('div', { class: 'tablewrap' }, h('table', { class: 'worked' },
      h('thead', {}, h('tr', {}, example.table.head.map((cell) => h('th', {}, voiced(cell))))),
      h('tbody', {}, example.table.rows.map((row) => h('tr', {},
        row.map((cell) => h('td', {}, voiced(cell)))))))) : null,
    (example.after ?? []).map((line) => h('p', {}, voiced(line))),
    checkedLine(checked),
  ];
}

export function checkBody(ctx, id) {
  const { check, checked } = chapterEntry(ctx, id);
  if (!check) {
    return [slot('check', 'This is where three questions test what you read, with the answers hidden and each with its source.')];
  }
  return [h('ol', { class: 'checks' }, check.map((item) => h('li', {},
    h('details', {}, h('summary', {}, voiced(item.q)),
      h('p', {}, voiced(item.a)), sourceLine(ctx, item.source))))),
  checkedLine(checked)];
}

export function askBody(ctx, id) {
  const asked = ctx.written.asked.filter((item) => item.at === id);
  const own = askForm(ctx, id, { label: `Ask a question about ${id}`, inputId: 'ask-here' });
  const more = h('p', {}, h('a', { href: askAddress(id) },
    'Open the guide for this part: its questions as chips, and Ask Claude Code'));
  if (!asked.length) {
    return [slot('ask', 'This is where checked answers to the questions people ask about this part will be.'), own, more];
  }
  return [own, asked.map((item) => h('details', { class: 'asked-question', 'data-question': item.id },
    h('summary', {}, voiced(item.q)),
    answerBody(ctx, item))),
  more];
}

/** A written answer: its claims, each with its source, then its note and who checked it. */
export const answerBody = (ctx, item) => [
  h('ol', { class: 'passages' }, item.passages.map((passage) => h('li', {},
    h('p', {}, voiced(passage.text)), sourceLine(ctx, passage.source)))),
  item.note ? h('p', { class: 'callout' }, voiced(item.note)) : null,
  checkedLine(item.checked),
];

/** A question typed anywhere is answered at its own address, so Back returns to it. */
export function askForm(ctx, scope, { label, inputId, value = '' }) {
  const input = h('input', { id: inputId, type: 'text', name: 'q', maxlength: String(QUESTION),
    autocomplete: 'off', value });
  return h('form', { class: 'askform', onsubmit: (event) => {
    event.preventDefault();
    if (!input.value.trim()) {
      input.focus();
      return;
    }
    ctx.go(askAddress(scope, { typed: input.value }));
  } },
  h('label', { for: inputId }, label),
  h('div', { class: 'askrow' }, input, h('button', { type: 'submit', class: 'btn' }, 'Ask')));
}
