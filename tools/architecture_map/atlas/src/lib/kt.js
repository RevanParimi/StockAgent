// The parts of the technical design the guide searches (ATLAS-SPEC.md section 6): the sections
// a written source cites, cut into short passages at build time. The page holds no production
// data (the Atlas's first rule), and the design tells much of its history in what production
// showed. So the cut leaves out: section 1's dated production state; every example; and any
// block with a calendar date, a money figure, the word "production" or "measured", the owner's
// book, a told incident or an email address. The list items and table rows that follow a
// left-out paragraph go with it. It errs towards leaving out; it is no proof. No browser here.
import { splitSource, writtenTexts } from './written.js';

const LEFT_OUT_HEADINGS = /^Production state\b|\bexamples?\b/i;
const EXAMPLE = /^(?:\(?(?:for|worked|an?)\s+)?example\b/i;
/** Where an example begins inside a block: it and what follows it are left out. */
const EXAMPLE_INSIDE = /(?<=[.!?:])\s+(?=\(?(?:(?:for|worked)\s+)?example\b)/i;
const MONTH = '(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?'
  + '|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)';
const PRODUCTION_DATA = [
  // what happened on a day is what was seen on it
  new RegExp(`\\b\\d{1,2}(?:st|nd|rd|th)?\\s+${MONTH}\\b`),
  new RegExp(`\\b${MONTH}\\s+(?:\\d{1,2}|20\\d\\d)\\b`),
  /\b20\d\d-\d\d-\d\d\b/,
  /₹|\$\s?\d|\bRs\.?\s?\d|\bcrores?\b|\blakhs?\b/i,
  /\bproduction\b/i,
  /\bmeasured\b/i,
  /\bowner['’]s (?:screen|book|portfolio|holdings?|watchlist|figures)\b/i,
  /\bon a day when\b/i,
  /[\w.+-]+@[\w-]+\.\w+/,
];
const leftOut = (text) => EXAMPLE.test(text) || PRODUCTION_DATA.some((rule) => rule.test(text));
const LIMIT = 520;
const SHORTEST = 40;

/** The section numbers the written parts name as `KT section N`, in order. */
export function citedSections(written) {
  const numbers = writtenTexts(written).sources.flatMap(({ line }) => splitSource(line)
    .map((segment) => /^KT section (\d+)$/.exec(segment)?.[1]).filter(Boolean));
  return [...new Set(numbers)].sort((a, b) => Number(a) - Number(b));
}

const plain = (text) => text
  .replace(/!?\[([^\]]*)\]\((?:[^()]|\([^()]*\))*\)/g, '$1')
  .replace(/\*\*([^*]+)\*\*/g, '$1')
  .replace(/<br\s*\/?>/gi, ' ')
  .replace(/\s+/g, ' ')
  .trim();

const cells = (row) => row.trim().replace(/^\||\|$/g, '').split(/(?<!\\)\|/).map((c) => plain(c.replace(/\\\|/g, '|')));

/** A block that is too long, in pieces that end where sentences do. */
export function pieces(text, limit = LIMIT) {
  if (text.length <= limit) return [text];
  const sentences = text.split(/(?<=[.!?])\s+(?=[A-Z`*(])/);
  const out = [''];
  for (const sentence of sentences) {
    const held = out.at(-1);
    if (held && held.length + sentence.length + 1 > limit) out.push(sentence);
    else out[out.length - 1] = held ? `${held} ${sentence}` : sentence;
  }
  return out;
}

/** The blocks of one section's lines that the page may hold: paragraphs, list items and table
 *  rows. A left-out paragraph takes the items and rows under it; a left-out item, its sub-items. */
function blocksOf(lines) {
  const blocks = [];
  let heading = '';
  let open = null;
  let indent = null; // of the open list item; null for a paragraph
  let head = null;
  let fenced = false;
  let skipping = false;
  let dropped = false; // the last paragraph was left out
  let under = null; // the indent of a left-out item
  const take = (whole, at) => {
    const out = leftOut(whole);
    const [text, ...example] = whole.split(EXAMPLE_INSIDE);
    if (at === null) {
      dropped = out || example.length > 0;
      under = null;
    } else {
      if (under !== null && at > under) return;
      under = out || example.length > 0 ? at : null;
      if (dropped) return;
    }
    if (!out && !skipping) blocks.push({ heading, text });
  };
  const close = () => {
    if (open !== null) take(plain(open), indent);
    open = null;
    indent = null;
  };
  for (const line of lines) {
    if (/^\s*(```|~~~)/.test(line)) {
      close();
      fenced = !fenced;
      continue;
    }
    if (fenced) continue;
    const title = /^#{3,}\s+(.*)$/.exec(line);
    if (title) {
      close();
      head = null;
      const words = plain(title[1]);
      skipping = LEFT_OUT_HEADINGS.test(words);
      // a dated or told heading names no passage: the section's own title does
      heading = leftOut(words) ? '' : words;
      dropped = false;
      under = null;
      continue;
    }
    if (/^\s*\|/.test(line)) {
      close();
      if (/^\s*\|?\s*:?-{2,}/.test(line)) continue;
      if (!head) head = cells(line);
      else {
        take(cells(line).map((cell, i) => (head[i] && cell ? `${head[i]}: ${cell}` : cell))
          .filter(Boolean).join(' · '), 0);
      }
      continue;
    }
    head = null;
    if (!line.trim()) {
      close();
      continue;
    }
    const item = /^(\s*)(?:[-*+]|\d+\.)\s+(.*)$/.exec(line);
    if (item) {
      close();
      [indent, open] = [item[1].length, item[2]];
      continue;
    }
    open = open === null ? line.trim() : `${open} ${line.trim()}`;
  }
  close();
  return blocks;
}

/** `[{section, heading, text}]` of the numbered sections asked for. */
export function cutKt(markdown, sections) {
  const wanted = new Set(sections.map(String));
  const lines = String(markdown).replace(/\r\n/g, '\n').split('\n');
  const found = [];
  let number = null;
  let title = '';
  let held = [];
  const flush = () => {
    if (number === null) return;
    for (const block of blocksOf(held)) {
      if (block.text.length < SHORTEST) continue;
      for (const text of pieces(block.text)) {
        found.push({ section: number, heading: block.heading || title, text });
      }
    }
  };
  for (const line of lines) {
    const top = /^##\s+(?:(\d+)\.\s+)?(.*)$/.exec(line);
    if (top) {
      flush();
      held = [];
      number = top[1] && wanted.has(top[1]) ? top[1] : null;
      title = plain(top[2]);
      continue;
    }
    if (number !== null) held.push(line);
  }
  flush();
  return found;
}
