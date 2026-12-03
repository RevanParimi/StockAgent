// "Ask the Atlas" (ATLAS-SPEC.md section 6): tier 0 answers from the passages in the page, tier 2
// copies a packet to paste into Claude Code. Nothing here sends anything anywhere.
import { nameOf } from '../lib/atlas.js';
import { buildGuide } from '../lib/ask.js';
import { contextPacket } from '../lib/packet.js';
import { cutPassages } from '../lib/passages.js';
import { askAddress } from '../lib/route.js';
import { voiceSwitch } from './chapter.js';
import { h } from './dom.js';
import { answerBody, askForm, sourceLine, voiced } from './written.js';

/** The index is built when the first question is asked, once. */
function guideOf(ctx) {
  ctx.built ??= (() => {
    const passages = cutPassages(ctx.model, ctx.written, ctx.kt);
    return { passages, guide: buildGuide({ passages, asked: ctx.written.asked,
      synonyms: ctx.curated.synonyms }) };
  })();
  return ctx.built;
}

const askedIn = (ctx, id) => ctx.written.asked.filter((item) => item.at === id);

const chips = (ctx, scope, list) => h('ul', { class: 'askchips' }, list.map((item) => h('li', {},
  h('a', { class: 'askchip', 'data-asked': item.id, href: askAddress(scope, { question: item.id }) },
    voiced(item.q)))));

/** "Questions people ask": a part's chips, a module's by chapter, or a branch to choose. */
function questionsOf(ctx, scope) {
  const title = h('h2', {}, 'Questions people ask');
  if (ctx.index.parts.has(scope)) {
    const own = askedIn(ctx, scope);
    return [title, own.length ? chips(ctx, scope, own)
      : h('p', { class: 'empty' }, 'No question is written for this part yet.')];
  }
  if (ctx.index.modules.has(scope)) {
    const ids = [scope, ...ctx.index.modules.get(scope).submodules.map((part) => part.id)];
    return [title, ids.filter((id) => askedIn(ctx, id).length)
      .map((id) => [h('h3', {}, nameOf(ctx.index, id)), chips(ctx, scope, askedIn(ctx, id))])];
  }
  return [title, h('p', {}, 'Choose a branch to see its questions.'),
    h('ul', { class: 'askchips' }, ctx.model.modules.map((module) => h('li', {},
      h('a', { class: 'askchip', href: askAddress(module.id) }, `${module.id} ${module.short}`))))];
}

/** Tier 2: the packet on the clipboard, or in a box to copy by hand where that is refused. */
function claudeButton(ctx, request) {
  const said = h('p', { class: 'meta', role: 'status' });
  const byHand = h('textarea', { readonly: true, rows: '12', 'aria-label': 'The packet for Claude Code' });
  const box = h('div', { class: 'copybox', hidden: true }, byHand);
  async function copy() {
    const packet = contextPacket(ctx.index, request());
    box.hidden = true;
    try {
      await navigator.clipboard.writeText(packet);
      said.textContent = 'Copied. Paste it into Claude Code, in the repository.';
    } catch {
      byHand.value = packet;
      box.hidden = false;
      byHand.focus();
      byHand.select();
      said.textContent = 'This browser did not allow copying. The packet is selected below: copy it by hand.';
    }
  }
  return h('div', { class: 'tier2' },
    h('button', { type: 'button', class: 'btn', onclick: copy }, 'Ask Claude Code'),
    h('p', { class: 'meta' }, 'Copies the part’s files, functions, settings and jobs with your question. Nothing leaves this page until you paste it.'),
    said, box);
}

const didYouMean = (ctx, scope, list) => (list.length
  ? [h('h3', {}, 'Did you mean …?'), chips(ctx, scope, list)] : null);

/** One passage: where it stands, its words, and what it rests on. */
function passageItem(ctx, { passage }) {
  return h('li', { class: 'found', 'data-passage': passage.id },
    h('p', { class: 'where' }, passage.href ? h('a', { href: passage.href }, passage.place) : passage.place),
    passage.above?.length ? h('p', { class: 'meta' }, `Under: ${passage.above.at(-1).split('\n')[0]}`) : null,
    h('p', {}, voiced(passage.text)),
    passage.asked ? h('p', { class: 'meta' }, 'One claim of the written answer to “', voiced(passage.asked.q), '”') : null,
    passage.source ? sourceLine(ctx, passage.source) : null);
}

/** A checked answer, whole. */
function writtenAnswer(ctx, item, intro) {
  return [
    h('h2', { class: 'answer-title', tabindex: '-1' }, voiced(item.q)),
    h('p', { class: 'meta' }, intro, ' ', h('a', { href: `#/book/${item.at}` }, `Read ${nameOf(ctx.index, item.at)}`)),
    h('div', { class: 'answer', 'data-kind': 'asked', 'data-answered': item.id }, answerBody(ctx, item)),
  ];
}

/** The claims of a checked answer as passages, for the packet. */
const passagesOfAsked = (ctx, id) => guideOf(ctx).passages
  .filter((passage) => passage.asked?.id === id).slice(0, 3).map((passage) => ({ passage }));

/** What an address asks of the guide: `{nodes, focus}`. */
function answerFor(ctx, address) {
  const { id: scope, question, typed } = address;
  if (question) {
    const item = ctx.written.asked.find((one) => one.id === question);
    if (!item) {
      return { nodes: [h('p', { class: 'callout', role: 'status' }, 'That question was not found. Choose one below.')] };
    }
    const nodes = writtenAnswer(ctx, item, 'A written answer, checked against the code.');
    // the packet is of the question's own part, wherever its chip was tapped
    nodes.push(claudeButton(ctx, () => ({ question: item.q.developer ?? item.q, scope: item.at,
      found: passagesOfAsked(ctx, item.id) })));
    return { nodes, focus: nodes[0] };
  }
  if (!typed) return { nodes: [] };
  const result = guideOf(ctx).guide.answer(typed, scope);
  const request = () => ({ question: typed, scope, found: result.passages });
  if (result.kind === 'asked') {
    const nodes = writtenAnswer(ctx, result.asked, 'This is a written question, answered whole.');
    nodes.push(claudeButton(ctx, request));
    return { nodes, focus: nodes[0] };
  }
  const title = h('h2', { class: 'answer-title', tabindex: '-1' },
    result.kind === 'passages' ? 'From passages, not a written answer' : 'Not covered');
  const nodes = [title, h('p', { class: 'meta' }, 'You asked: ', h('q', {}, typed))];
  // a checked answer to a question like this one is offered first, to be tapped
  nodes.push(didYouMean(ctx, scope, result.suggestions));
  if (result.kind === 'passages') {
    nodes.push(h('ol', { class: 'answer found-list', 'data-kind': 'passages' },
      result.passages.map((item) => passageItem(ctx, item))));
  } else {
    nodes.push(h('p', { class: 'callout answer', role: 'status', 'data-kind': 'none' },
      'No passage in the Atlas covers this. Ask Claude Code, which reads the code itself.'));
  }
  nodes.push(claudeButton(ctx, request));
  return { nodes, focus: title };
}

export function askView(ctx, address) {
  const scope = address.id;
  const asked = address.question && ctx.written.asked.find((one) => one.id === address.question);
  const wide = scope === 'all';
  const crumbs = h('p', { class: 'crumbs' }, h('a', { href: '#/tree' }, 'Atlas'), ' › ',
    wide ? 'Ask' : [h('a', { href: askAddress('all') }, 'Ask'), ' › ', scope]);
  const where = wide
    ? h('p', { class: 'scope' }, 'Asking the whole Atlas. Open a chapter and choose Ask to ask about one part first.')
    : h('p', { class: 'scope' }, `Asking about ${nameOf(ctx.index, scope)} first, then the whole Atlas. `,
      h('a', { href: `#/book/${scope}` }, 'Read the chapter'), ' · ',
      h('a', { href: askAddress('all', { typed: address.typed }) }, 'Ask the whole Atlas instead'));
  // the box is for the reader's own words: a chip's page shows its question as the heading, which
  // follows the voice, where a filled box would not
  const value = asked ? '' : address.typed;
  const { nodes, focus } = answerFor(ctx, address);
  const view = h('article', { class: 'ask', 'data-scope': scope },
    crumbs,
    h('h1', {}, 'Ask the Atlas'),
    h('p', { class: 'lead' }, 'Answers come from the written chapters and the map of the code. No model writes them, and nothing is sent anywhere.'),
    where,
    voiceSwitch(ctx),
    askForm(ctx, scope, { label: 'Your question', inputId: 'ask-input', value }),
    nodes,
    questionsOf(ctx, scope));
  return { node: view, focus };
}
