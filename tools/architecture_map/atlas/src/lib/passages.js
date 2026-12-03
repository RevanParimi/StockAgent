// What the guide searches (ATLAS-SPEC.md section 6): every written paragraph, example step and
// asked answer, every logic line with the lines above it, every setting, job and store, each
// chapter's summary, and the technical design's cited sections (cut by the build, kt.js). A
// passage is text the Atlas already holds: nothing here writes a sentence. No browser in here.
import { allCodeRefs, namedCode } from './logic.js';
import { moduleOf, repoHref, valueText } from './atlas.js';
import { filesNamed, splitSource } from './written.js';
import { rawWords } from './words.js';

const KT_FILE = 'docs/TECHNICAL_DESIGN.md';

const isMap = (value) => value !== null && typeof value === 'object';
/** Both voices' words, for the ranking. */
export const allWords = (value) => (isMap(value) ? `${value.manager} ${value.developer}` : String(value ?? ''));
/** Two voiced texts joined with a separator, staying voiced where either is. */
const join = (a, sep, b) => (isMap(a) || isMap(b)
  ? { manager: `${isMap(a) ? a.manager : a}${sep}${isMap(b) ? b.manager : b}`,
    developer: `${isMap(a) ? a.developer : a}${sep}${isMap(b) ? b.developer : b}` }
  : `${a}${sep}${b}`);

/** One name for a source however it is written: a file by its full path, a setting without
 *  its stated value. `KT section N`, job ids and store ids stand as they are. */
export function sourceKey(model, segment) {
  const text = String(segment).trim();
  const at = text.indexOf('::');
  if (at >= 0) {
    const file = text.slice(0, at);
    const found = filesNamed(model, file);
    return `${found.length === 1 ? found[0] : file}${text.slice(at)}`;
  }
  const setting = /^([A-Za-z0-9_.]+)\s*=/.exec(text);
  return setting ? setting[1] : text;
}

const asWord = (text, name) => new RegExp(
  `(?<![A-Za-z0-9_.])${name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?![A-Za-z0-9_])`).test(text);

export function cutPassages(model, written, kt = []) {
  const out = [];
  const parts = new Map(model.modules.flatMap((m) => m.submodules.map((s) => [s.id, s])));
  const modules = new Map(model.modules.map((m) => [m.id, m]));
  const label = (id) => (modules.has(id) ? `${id} ${modules.get(id).name}` : `${id} ${parts.get(id).name}`);
  const names = (id) => (modules.has(id) ? modules.get(id).name
    : `${parts.get(id).name} ${modules.get(moduleOf(id)).name}`);
  const add = ({ kind, id, scopes, text, context = '', place, href, sources = [], extra }) => {
    const segments = sources.flatMap(splitSource);
    out.push({
      id: `${kind}:${id}`, kind, scopes, text, context, place, href,
      source: segments.length ? segments.join(' · ') : null,
      keys: [...new Set(segments.map((segment) => sourceKey(model, segment)))],
      ...extra,
    });
  };

  for (const id of [...modules.keys(), ...parts.keys()]) {
    const chapter = written.chapters[id];
    const part = modules.get(id) ?? parts.get(id);
    add({ kind: 'summary', id, scopes: [id], text: part.summary, context: names(id),
      place: `${label(id)} · Summary`, href: `#/book/${id}` });
    if (!chapter) continue;
    (chapter.why ?? []).forEach((line, i) => add({ kind: 'why', id: `${id}/${i}`, scopes: [id],
      text: line, context: names(id), place: `${label(id)} · Why it exists`, href: `#/book/${id}/why` }));
    const example = chapter.example;
    if (example) {
      const note = { context: `${names(id)} ${allWords(example.title)}`,
        place: `${label(id)} · Worked example`, href: `#/book/${id}/example`, scopes: [id] };
      example.steps.forEach((step, i) => add({ kind: 'example', id: `${id}/s${i}`,
        text: join(step.step, ': ', step.text), ...note }));
      (example.after ?? []).forEach((line, i) => add({ kind: 'example', id: `${id}/a${i}`, text: line, ...note }));
    }
    (chapter.check ?? []).forEach((item, i) => add({ kind: 'check', id: `${id}/${i}`, scopes: [id],
      text: join(item.q, ' ', item.a), context: names(id), place: `${label(id)} · Check yourself`,
      href: `#/book/${id}/check`, sources: [item.source] }));
  }

  for (const item of written.asked) {
    item.passages.forEach((passage, i) => add({ kind: 'asked', id: `${item.id}/${i}`,
      scopes: [item.at], text: passage.text,
      // an answer is about its question: its words count with the surroundings
      context: `${names(item.at)} ${allWords(item.q)}`,
      place: `${label(item.at)} · Written answer`, href: `#/ask/${item.at}/${item.id}`,
      sources: [passage.source], extra: { asked: { id: item.id, q: item.q } } }));
  }

  const everyRef = allCodeRefs(model);
  for (const part of parts.values()) {
    let n = 0;
    const walk = (nodes, above) => nodes.forEach((node) => {
      const keys = model.switches.map((s) => s.key).filter((key) => asWord(node.text, key));
      // a bare heading of a few words says its meaning in the lines under it
      const heading = node.children.length && rawWords(node.text).length < 4;
      const words = heading
        ? `${node.text}: ${node.children.map((child) => child.text.split('\n')[0]).join(' · ')}` : node.text;
      add({ kind: 'logic', id: `${part.id}/${n++}`, scopes: [part.id], text: words,
        context: `${names(part.id)} ${above.join(' ')}`, place: `${label(part.id)} · How it decides`,
        href: `#/book/${part.id}/how`,
        sources: [...namedCode(node.text, part.code ?? [], everyRef), ...keys],
        extra: { above } });
      walk(node.children, [...above, node.text]);
    });
    walk(part.logic, []);
  }

  const production = new Map(model.production.filter((p) => p.key).map((p) => [p.key, p]));
  for (const setting of model.switches) {
    const users = [...parts.values()].filter((p) => (p.config ?? []).includes(setting.key)).map((p) => p.id);
    const job = model.jobs.find((j) => j.gates.some((g) => g.replace(/^not /, '') === setting.key));
    const scopes = users.length ? users : job ? [job.module] : [];
    const live = production.get(setting.key);
    const words = `Setting \`${setting.key}\`: the repository default is ${valueText(setting.default)}`
      + (live ? `; production runs ${valueText(live.value)} (${live.source}, ${live.as_of})` : '')
      + (setting.env ? `; the variable \`${setting.env}\` overrides it` : '') + '.';
    add({ kind: 'setting', id: setting.key, scopes, text: words,
      context: scopes.map(names).join(' '), place: 'Setting',
      href: users.length ? `#/book/${users[0]}/settings` : job ? `#/book/${job.module}/when?v=dev` : null,
      sources: [setting.key, ...(live ? [live.source] : [])] });
  }

  for (const job of model.jobs) {
    add({ kind: 'job', id: job.id, scopes: [...new Set([job.module, ...job.lights])].filter((id) => parts.has(id)),
      text: `Job \`${job.id}\` (${job.name}) runs at ${job.schedule.time} IST, ${job.schedule.when}: ${job.does}.`,
      context: names(job.module), place: `Scheduled job · ${label(job.module)}`,
      href: `#/book/${job.module}/when`, sources: [job.id] });
  }

  for (const store of model.stores) {
    const users = [...new Set([...store.writers, ...store.readers])].filter((id) => parts.has(id));
    add({ kind: 'store', id: store.id, scopes: users,
      text: `${store.name} (\`${store.path}\`): ${store.holds}`,
      context: users.map(names).join(' '), place: 'Store', href: users.length ? `#/book/${users[0]}/io` : null,
      sources: [store.id] });
  }

  kt.forEach((block, i) => add({ kind: 'kt', id: `${block.section}/${i}`, scopes: [], text: block.text,
    context: block.heading, place: `Technical design, section ${block.section}: ${block.heading}`,
    href: repoHref(KT_FILE), sources: [`KT section ${block.section}`] }));
  return out;
}
