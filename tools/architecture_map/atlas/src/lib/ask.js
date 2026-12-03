// Tier 0 of "Ask the Atlas" (ATLAS-SPEC.md section 6): keyword ranking (BM25) over the passages,
// the reader's own chapter first, and the asked questions' checked answers. Offline: no model,
// no network, no sentence that is in no passage. No browser in here.
import { moduleOf } from './atlas.js';
import { allWords } from './passages.js';
import { sameWords, synonymMap, terms } from './words.js';

export const TOP = 3;
const K1 = 1.2;
const B = 0.75;
/** How much a word of a passage's surroundings (chapter, lines above, source) counts. */
const AROUND = 0.35;
/** How much the whole chapter's score adds to each of its passages: a short line is then
 *  judged with what its chapter is about. */
const CHAPTER = 0.5;
/** A passage must hold this share of the question's weight (rarer words weigh more) ... */
export const MIN_COVERAGE = 0.33;
/** ... a question whose weight is mostly words found nowhere is not covered at all ... */
export const MAX_UNKNOWN = 0.5;
/** ... and it with its chapter at least this many of the words, or all when there are fewer. */
const MIN_WORDS = 2;
/** How much more a setting, job or store counts when the question asks for one. */
const ASKED_KIND = 1.8;
/** The reader's own chapter goes first among passages at least this close to the best one. */
const SCOPE_FLOOR = 0.4;
/** How alike (share of weighted words) an asked question must be to be offered. */
const SIMILAR = 0.45;
const SUGGESTIONS = 3;

// a checked answer or a chapter's own words over the long design text, which says a lot of things
const KIND_WEIGHT = { asked: 1.1, check: 1.05, why: 1, summary: 1, logic: 1, setting: 1,
  job: 1, store: 0.9, example: 0.85, kt: 0.7 };

const unique = (list) => [...new Set(list)];
const chapterOf = (passage) => (passage.scopes.length === 1 ? passage.scopes[0] : null);

/** The kinds of thing a question asks for by its own words. */
export const askedKinds = (question) => ({
  setting: /\bsettings?\b/i.test(question),
  job: /\b(?:when|what time|which day|what day|how often|schedule[ds]?|what runs)\b/i.test(question),
  store: /\bwhere\b.*\b(?:kept|keeps?|stored|saved|record|written)\b/i.test(question),
});

/** 0 is the reader's own chapter (a module's chapter holds its parts), 1 its module, 2 the
 *  rest of the Atlas; with no chapter, everything is 0. */
export function scopeRank(scopes, scope) {
  if (!scope || scope === 'all') return 0;
  const isModule = !scope.includes('.');
  if (scopes.includes(scope) || (isModule && scopes.some((id) => moduleOf(id) === scope))) return 0;
  if (!isModule && scopes.some((id) => moduleOf(id) === moduleOf(scope))) return 1;
  return 2;
}

/** BM25's weight of a word that `holding` of `total` texts hold. */
const rarity = (total, holding) => Math.log(1 + (total - holding + 0.5) / (holding + 0.5));
const saturate = (tf, length, average) => (tf * (K1 + 1)) / (tf + K1 * (1 - B + B * (length / average)));
const mean = (list) => list.reduce((sum, item) => sum + item.length, 0) / (list.length || 1);

export function buildGuide({ passages, asked, synonyms }) {
  const same = synonymMap(synonyms);
  const say = (text) => terms(text, same);

  // the index: each passage's weighted word counts, and the passages each word is in
  const docs = passages.map((passage) => {
    const body = say(allWords(passage.text));
    const around = say(`${passage.context} ${passage.source ?? ''}`);
    const tf = new Map();
    const add = (list, weight) => list.forEach((word) => tf.set(word, (tf.get(word) ?? 0) + weight));
    add(body, 1);
    add(around, AROUND);
    return { passage, tf, length: body.length + AROUND * around.length };
  });
  const average = mean(docs);
  const holding = new Map();
  docs.forEach((doc) => doc.tf.forEach((_, word) => {
    if (!holding.has(word)) holding.set(word, []);
    holding.get(word).push(doc);
  }));
  const idf = (word) => rarity(docs.length, holding.get(word)?.length ?? 0);
  const weight = (words) => words.reduce((sum, word) => sum + idf(word), 0);

  // each chapter's passages as one long text
  const chapters = new Map();
  for (const doc of docs) {
    const id = chapterOf(doc.passage);
    if (!id) continue;
    if (!chapters.has(id)) chapters.set(id, { tf: new Map(), length: 0 });
    const held = chapters.get(id);
    held.length += doc.length;
    doc.tf.forEach((count, word) => held.tf.set(word, (held.tf.get(word) ?? 0) + count));
  }
  const chapterAverage = mean([...chapters.values()]);
  const inChapters = new Map();
  chapters.forEach((held) => held.tf.forEach((_, word) => inChapters.set(word, (inChapters.get(word) ?? 0) + 1)));

  /** A chapter's own score for the words, and which of them it holds. */
  function chapterScore(id, wanted) {
    const held = chapters.get(id);
    if (!held) return { score: 0, words: [] };
    const words = wanted.filter((word) => held.tf.has(word));
    const score = words.reduce((sum, word) => sum + rarity(chapters.size, inChapters.get(word))
      * saturate(held.tf.get(word), held.length, chapterAverage), 0);
    return { score, words };
  }

  /** The passages that hold enough of the question, best first within the reader's reach. */
  function retrieve(question, scope = 'all', limit = TOP) {
    const wanted = unique(say(question));
    if (!wanted.length) return [];
    const total = weight(wanted);
    if (weight(wanted.filter((word) => !holding.has(word))) > MAX_UNKNOWN * total) return [];
    const kinds = askedKinds(question);
    const found = new Map();
    for (const word of wanted) {
      const rare = idf(word);
      for (const doc of holding.get(word) ?? []) {
        const hit = found.get(doc) ?? { score: 0, weight: 0, words: 0 };
        hit.score += rare * saturate(doc.tf.get(word), doc.length, average);
        hit.weight += rare;
        hit.words += 1;
        found.set(doc, hit);
      }
    }
    const scores = new Map();
    const chapterFor = (id) => {
      if (!scores.has(id)) scores.set(id, chapterScore(id, wanted));
      return scores.get(id);
    };
    const ranked = [...found.entries()].map(([doc, hit]) => {
      const chapter = chapterFor(chapterOf(doc.passage));
      const beyond = chapter.words.filter((word) => !doc.tf.has(word)).length;
      const coverage = hit.weight / total;
      return { passage: doc.passage, coverage, words: hit.words + beyond,
        score: (hit.score + CHAPTER * chapter.score) * KIND_WEIGHT[doc.passage.kind] * coverage
          * (kinds[doc.passage.kind] ? ASKED_KIND : 1) };
    }).filter((item) => item.coverage >= MIN_COVERAGE
      && item.words >= Math.min(MIN_WORDS, wanted.length));
    if (!ranked.length) return [];

    const best = Math.max(...ranked.map((item) => item.score));
    const place = (item) => (item.score >= SCOPE_FLOOR * best ? scopeRank(item.passage.scopes, scope) : 3);
    ranked.sort((a, b) => place(a) - place(b) || b.score - a.score
      || a.passage.id.localeCompare(b.passage.id));
    const picked = distinct(ranked, limit);
    // the reader's chapter goes first, and never hides the best passage of all
    const top = ranked.find((item) => item.score === best);
    if (picked.length === limit && !picked.includes(top)) {
      return distinct([...picked.slice(0, limit - 1), top, ...ranked], limit);
    }
    return picked;
  }

  /** The first `limit` passages: the same words once, and one claim of any written answer,
   *  never the whole of it. */
  function distinct(list, limit) {
    const said = new Set();
    const answered = new Set();
    const picked = [];
    for (const item of list) {
      const words = sameWords(allWords(item.passage.text));
      const answer = item.passage.asked?.id;
      if (said.has(words) || (answer && answered.has(answer))) continue;
      said.add(words);
      if (answer) answered.add(answer);
      picked.push(item);
      if (picked.length === limit) break;
    }
    return picked;
  }

  const voices = (item) => (typeof item.q === 'string' ? [item.q] : [item.q.manager, item.q.developer]);
  const exact = new Map();
  for (const item of asked) {
    for (const words of voices(item).map(sameWords)) {
      if (!exact.has(words)) exact.set(words, []);
      if (!exact.get(words).includes(item)) exact.get(words).push(item);
    }
  }
  const askedWords = asked.map((item) => ({ item, words: unique(say(allWords(item.q))) }));
  const nearest = (list, scope) => [...list]
    .sort((a, b) => scopeRank([a.at], scope) - scopeRank([b.at], scope))[0];

  /** The asked question the typed one is, word for word (case, punctuation and spaces aside). */
  const sameAsked = (question, scope = 'all') => {
    const list = exact.get(sameWords(question));
    return list ? nearest(list, scope) : null;
  };

  /** Asked questions a little like the typed one: offered to be tapped, never answered unasked. */
  function similar(question, scope = 'all') {
    const wanted = unique(say(question));
    if (!wanted.length) return [];
    return askedWords.map(({ item, words }) => {
      const both = wanted.filter((word) => words.includes(word));
      const either = unique([...wanted, ...words]);
      return { item, common: both.length, alike: weight(both) / (weight(either) || 1) };
    })
      .filter((hit) => hit.alike >= SIMILAR && hit.common >= Math.min(MIN_WORDS, wanted.length))
      .sort((a, b) => scopeRank([a.item.at], scope) - scopeRank([b.item.at], scope) || b.alike - a.alike)
      .slice(0, SUGGESTIONS)
      .map((hit) => hit.item);
  }

  /** What the guide says of the passages it found. This is the one place an answer is made from
   *  them: a live model (tier 1, not built: it spends, and waits for the owner's word) would
   *  take the same `found` passages as its input here. */
  const compose = (found, suggestions) => ({
    kind: found.length ? 'passages' : 'none', passages: found, suggestions });

  function answer(question, scope = 'all') {
    const written = sameAsked(question, scope);
    if (written) return { kind: 'asked', asked: written, passages: retrieve(question, scope), suggestions: [] };
    return compose(retrieve(question, scope), similar(question, scope));
  }

  return { answer, retrieve, similar, sameAsked, size: { passages: docs.length, words: holding.size } };
}
