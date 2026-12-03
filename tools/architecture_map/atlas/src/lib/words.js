// The words the guide ranks by (ATLAS-SPEC.md section 6): lower-cased, code names opened into
// their words, lightly stemmed, the commonest words dropped, and the curated synonyms read as
// one word. No browser in here.

const STOP = new Set(('a an the is are was were be been being am do does did doing done how what '
  + 'why when where which who whom whose can could will would shall should may might must of in '
  + 'on at to for from by with without about into over under after before between through during '
  + 'than then so such as if or and but not no yes it its this that these those there here i you '
  + 'he she we they me my your our their his her them us any all some each every much many more '
  + 'most less very just also only even still ever get gets got getting make makes made making '
  + 'take takes taken give gives given have has had having one ones thing things happen happens '
  + 'happened tell tells told say says said use used uses using work works working out up again '
  + 'please own other others same py two once twice ever away straight quite afterwards afterward '
  + 'back really actually someone somebody anyone anything something way need needs needed '
  + 'against too go goes going gone went come comes came while until once both few further now '
  + 'will being behind happening taking giving getting making saying telling needing').split(' '));

/** `stopped` becomes `stop`; `add`, `fall` and `miss` keep their double letter. */
const undouble = (word) => (word.length > 3 && /([bdfgmnprt])\1$/.test(word) ? word.slice(0, -1) : word);

// words the light stem would turn into another word of the product: the news is not what is
// new, a filing is not a file, a rating is not a rate, what is shared is no share, a setting is
// not a set and a holding is not the verdict HOLD
const KEPT = new Map(Object.entries({ news: 'news', filing: 'filing', filings: 'filing',
  rating: 'rating', ratings: 'rating', shared: 'shared', listing: 'listing', listings: 'listing',
  setting: 'setting', settings: 'setting', holding: 'holding', holdings: 'holding' }));

// English's own irregular forms, which no ending shows
const IRREGULAR = new Map(Object.entries({ bought: 'buy', sold: 'sell', held: 'hold',
  kept: 'keep', ran: 'run', paid: 'pay', left: 'leave', lost: 'lose', found: 'find', sent: 'send',
  built: 'build', wrote: 'write', written: 'write', chose: 'choose', chosen: 'choose',
  fell: 'fall', fallen: 'fall', rose: 'rise', risen: 'rise', grew: 'grow', grown: 'grow',
  seen: 'see', saw: 'see', spent: 'spend', brought: 'bring', stood: 'stand' }));

/** A light stem: enough that `graded`, `grades` and `grading` are one word. */
export function stem(word) {
  if (/^\d/.test(word)) return word;
  if (KEPT.has(word)) return KEPT.get(word);
  let s = IRREGULAR.get(word) ?? word;
  if (s.length > 4 && s.endsWith('ies')) s = `${s.slice(0, -3)}y`;
  else if (s.length > 4 && /(ss|ch|sh|x|zz)es$/.test(s)) s = s.slice(0, -2);
  else if (s.length > 3 && s.endsWith('s') && !/(ss|us|is)$/.test(s)) s = s.slice(0, -1);
  if (s.length > 5 && s.endsWith('ing')) s = undouble(s.slice(0, -3));
  else if (s.length > 4 && s.endsWith('ed')) s = undouble(s.slice(0, -2));
  // generation is generate, protection is protect
  if (s.length > 6 && s.endsWith('tion')) s = s.slice(0, -3);
  if (s.length > 3 && s.endsWith('e')) s = s.slice(0, -1);
  return s;
}

/** Text as plain lower-case words: backticks gone, `a_name.py::do_it` and `CamelCase` opened. */
export function rawWords(text) {
  return String(text)
    .replace(/[’‘]/g, "'")
    .replace(/'s\b/g, '')
    .replace(/n't\b/g, ' not')
    .replace(/([a-z0-9])([A-Z])/g, '$1 $2')
    .replace(/([A-Z]+)([A-Z][a-z])/g, '$1 $2')
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter((word) => word.length > 1 || /\d/.test(word));
}

/** The synonym lists (`curated/atlas.yaml`) as a map of each stemmed word to its list's first. */
export function synonymMap(lists = []) {
  const map = new Map();
  for (const list of lists) {
    const first = stem(String(list[0]).toLowerCase());
    for (const word of list) map.set(stem(String(word).toLowerCase()), first);
  }
  return map;
}

/** Why the curated synonyms cannot be read; empty when they can. */
export function checkSynonyms(lists) {
  if (lists === undefined) return [];
  if (!Array.isArray(lists)) return ['synonyms must be a list of lists'];
  const problems = [];
  const seen = new Map();
  lists.forEach((list, i) => {
    if (!Array.isArray(list) || list.length < 2
      || !list.every((word) => typeof word === 'string' && /^[a-z0-9]+$/.test(word))) {
      problems.push(`synonyms[${i}] must be two or more single lower-case words`);
      return;
    }
    for (const word of list) {
      const key = stem(word);
      if (seen.has(key) && seen.get(key) !== i) problems.push(`${word} is in two synonym lists`);
      seen.set(key, i);
    }
  });
  return problems;
}

/** The words of a text as the ranking counts them, in order (repeats kept). The commonest are
 *  dropped as written: a stem that looks like one of them (`note` becomes `not`) stays. */
export function terms(text, synonyms = new Map()) {
  return rawWords(text).filter((word) => !STOP.has(word)).map((word) => {
    const stemmed = stem(word);
    return synonyms.get(stemmed) ?? stemmed;
  });
}

/** A question as it is compared with an asked one: case, punctuation and spaces aside, and
 *  nothing else. Every letter and digit counts, and so do the signs that change a meaning
 *  (`+5%` is not `-5%`, account A is not account B). */
export const sameWords = (text) => (String(text).toLowerCase().replace(/[’‘']/g, '')
  .match(/[\p{L}\p{N}]+|[+%<>=≥≤−]|-(?=\d)/gu) ?? []).join(' ');
