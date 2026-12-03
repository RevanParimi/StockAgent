// The product's own words, defined once in curated/atlas.yaml (ATLAS-8). The build holds each
// definition and its source to the model, as it does the written parts. No browser in here.
import { checkClaims } from './written.js';

const isText = (value) => typeof value === 'string' && value.trim() !== '';
/** The words the card asks for: the glossary may hold more, never fewer. */
export const ASKED_WORDS = ['conviction', 'envelope', 'shelf', 'regime', 'band', 'invalidation'];

const formsOf = (entry) => [entry.word, ...(entry.also ?? [])];
const listOfWords = (value) => value === undefined || (Array.isArray(value) && value.every(isText));
/** The phrases in which an entry's word means something else: it is not marked in them. */
const phrasesOf = (entry) => (entry.not ?? []).map((phrase) => phrase.toLowerCase());

export function checkGlossary(model, glossary, reading) {
  if (!Array.isArray(glossary) || !glossary.length) return ['glossary must be a list'];
  const problems = [];
  const seen = new Set();
  const claims = [];
  for (const entry of glossary) {
    const label = `glossary ${entry?.word}`;
    if (!isText(entry?.word) || !isText(entry?.says) || !isText(entry?.source)
      || !listOfWords(entry.also) || !listOfWords(entry.not)) {
      problems.push(`${label}: needs a word, what it says, a source, and "also" and "not" only as lists of words`);
      continue;
    }
    for (const phrase of phrasesOf(entry)) {
      if (!formsOf(entry).some((form) => phrase !== form && phrase.split(' ').includes(form))) {
        problems.push(`${label}: "not" phrase "${phrase}" must be the word among others`);
      }
    }
    for (const form of formsOf(entry)) {
      if (!/^[a-z]+$/.test(form)) problems.push(`${label}: "${form}" must be one lower-case word`);
      if (seen.has(form)) problems.push(`${label}: "${form}" is listed twice`);
      seen.add(form);
    }
    claims.push({ label, words: entry.says, source: entry.source });
  }
  for (const word of ASKED_WORDS) {
    if (!glossary.some((entry) => entry?.word === word)) problems.push(`glossary lacks ${word}`);
  }
  return problems.length ? problems : checkClaims(model, claims, reading);
}

/** A text cut where it uses a glossary word: `{text}` pieces, those of a word with `entry`.
 *  Only the first use of an entry is marked; `used` holds those already marked. */
export function splitTerms(words, glossary, used = new Set()) {
  const entries = new Map(glossary.flatMap((entry) => formsOf(entry).map((form) => [form, entry])));
  // a whole word: not part of a longer word, a name of the code or a file's name
  const pattern = new RegExp(`(?<![\\w./-])(${[...entries.keys()].join('|')})(?![\\w/]|\\.\\w|-\\w)`, 'giu');
  const pieces = [];
  let from = 0;
  const lower = words.toLowerCase();
  /** Whether the word at `at` stands in a phrase of its entry that means something else. */
  const elsewhere = (entry, at) => phrasesOf(entry).some((phrase) => {
    for (let from_ = lower.indexOf(phrase); from_ >= 0; from_ = lower.indexOf(phrase, from_ + 1)) {
      if (at >= from_ && at < from_ + phrase.length) return true;
    }
    return false;
  });
  for (const match of words.matchAll(pattern)) {
    const entry = entries.get(match[0].toLowerCase());
    if (used.has(entry.word) || elsewhere(entry, match.index)) continue;
    used.add(entry.word);
    if (match.index > from) pieces.push({ text: words.slice(from, match.index) });
    pieces.push({ text: match[0], entry });
    from = match.index + match[0].length;
  }
  if (from < words.length) pieces.push({ text: words.slice(from) });
  return pieces;
}
