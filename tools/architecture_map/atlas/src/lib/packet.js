// Tier 2 of "Ask the Atlas" (ATLAS-SPEC.md section 6): the context packet a developer pastes into
// Claude Code in the repository. Nothing leaves the page until it is pasted. No browser in here.
import { filesOf, idsOf, jobsOwned, moduleOf, otherPaths } from './atlas.js';
import { filesNamed, splitSource } from './written.js';

const unique = (list) => [...new Set(list)];
const line = (label, list) => (list.length ? `${label}: ${list.join(', ')}` : null);

/** What a chapter's own parts list: files, the functions the map names, settings and jobs. */
function ofChapter(index, id) {
  const ids = idsOf(index, id);
  const parts = ids.map((one) => index.parts.get(one)).filter(Boolean);
  return {
    files: unique([...ids.flatMap((one) => filesOf(index, one))]),
    others: unique(parts.flatMap((part) => otherPaths(index, part.id))),
    functions: unique(parts.flatMap((part) => part.code ?? [])),
    settings: unique(parts.flatMap((part) => part.config ?? [])),
    jobs: jobsOwned(index, ids).map((job) => job.id),
  };
}

/** What the found passages' sources name, for a question asked of the whole Atlas. */
function ofPassages(index, found) {
  const keys = unique(found.flatMap(({ passage }) => passage.keys));
  const files = keys.filter((key) => key.includes('::'));
  return {
    files: unique(files.map((key) => key.split('::')[0]).filter((file) => filesNamed(index.model, file).length)),
    others: [],
    functions: files,
    settings: keys.filter((key) => index.switches.has(key)),
    jobs: keys.filter((key) => index.jobs.has(key)),
  };
}

function partLine(index, scope) {
  if (index.modules.has(scope)) return `Part: ${scope} ${index.modules.get(scope).name} (the whole module)`;
  if (index.parts.has(scope)) {
    const module = index.modules.get(moduleOf(scope));
    return `Part: ${scope} ${index.parts.get(scope).name} (${module.id} ${module.name})`;
  }
  return 'Part: none chosen (asked of the whole Atlas)';
}

export function contextPacket(index, { question, scope = 'all', found = [] }) {
  const known = index.modules.has(scope) || index.parts.has(scope);
  const held = known ? ofChapter(index, scope) : ofPassages(index, found);
  const passages = found.map(({ passage }, i) => {
    const sources = passage.source ? splitSource(passage.source).join(' · ') : passage.place;
    // the developer's words, where a passage has one for each voice
    const words = typeof passage.text === 'string' ? passage.text : passage.text.developer;
    return `${i + 1}. ${words.replace(/\s+/g, ' ').trim()} [${sources}]`;
  });
  return [
    'Answer from this repository and cite file:line.',
    `Question: ${question.replace(/\s+/g, ' ').trim()}`,
    partLine(index, scope),
    line('Files', held.files),
    line('Other files and folders', held.others),
    line('Functions', held.functions),
    line('Settings', held.settings),
    line('Jobs', held.jobs),
    passages.length ? 'Passages the Atlas found (may be incomplete or stale):' : 'The Atlas found no passage that covers this.',
    ...passages,
  ].filter(Boolean).join('\n');
}
