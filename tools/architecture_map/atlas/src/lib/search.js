// Search (Ctrl-K) over modules, sub-modules, settings, jobs, routes and files. Each result
// ends on an address of the Atlas that shows what was searched for. No browser in here.
import { valueText } from './atlas.js';

export const KINDS = ['module', 'part', 'setting', 'job', 'route', 'file'];
export const KIND_LABEL = {
  module: 'Module', part: 'Part', setting: 'Setting', job: 'Job', route: 'Route', file: 'File',
};

export const normalise = (text) => String(text).toLowerCase().replace(/\s+/g, ' ').trim();

/** Routes and files are shown in the developer voice only, so their addresses ask for it. */
const dev = (address) => `${address}?v=dev`;

export function buildIndex(model) {
  const entries = [];
  // `name` is a part's name without its ID, so that the bare name finds it first
  const add = (kind, id, title, detail, href, also = '', name = title) => entries.push({
    kind, id, title, name, detail, href, text: normalise(`${title} ${id} ${detail} ${also}`),
  });
  const firstUse = new Map();
  for (const module of model.modules) {
    add('module', module.id, `${module.id} ${module.name}`, module.summary,
      `#/book/${module.id}`, module.short, module.name);
    for (const part of module.submodules) {
      add('part', part.id, `${part.id} ${part.name}`, part.summary, `#/book/${part.id}`,
        '', part.name);
      for (const key of part.config ?? []) {
        if (!firstUse.has(key)) firstUse.set(key, part.id);
      }
    }
  }
  for (const setting of model.switches) {
    let at = firstUse.get(setting.key);
    let href = at && `#/book/${at}/settings`;
    if (!href) {
      // a setting no part lists is still a job's switch, which the job's part shows
      const job = model.jobs.find((j) => j.gates.some((g) => g.replace(/^not /, '') === setting.key));
      if (!job) continue;
      at = job.module;
      href = dev(`#/book/${at}/when`);
    }
    const env = setting.env ? ` · env ${setting.env}` : '';
    add('setting', setting.key, setting.key, `default ${valueText(setting.default)} · ${at}${env}`, href);
  }
  for (const job of model.jobs) {
    add('job', job.id, job.name, `${job.schedule.time} IST, ${job.schedule.when} · ${job.module}`,
      `#/book/${job.module}/when`, job.does);
  }
  for (const route of model.routes) {
    const call = `${route.method} ${route.path}`;
    add('route', call, call, `${route.handler} in ${route.file} · ${route.module}`,
      dev(`#/book/${route.module}/code`));
  }
  for (const file of model.files) {
    const owner = file.owner === 'shared' ? 'no module' : file.owner;
    add('file', file.path, file.path.split('/').pop(), `${file.path} · ${owner}`,
      dev(file.owner === 'shared' ? '#/book/shared' : `#/book/${file.owner}/code`));
  }
  // a part's folders and other files that are not Python files
  for (const module of model.modules) {
    for (const part of module.submodules) {
      for (const path of part.files.filter((f) => !f.endsWith('.py') && !f.includes('*'))) {
        add('file', path, path.split('/').pop(), `${path} · ${part.id}`,
          dev(`#/book/${part.id}/code`));
      }
    }
  }
  return entries;
}

/** 0 is the best: the whole name or id, then its start, then inside it, then elsewhere. */
function rank(entry, query, words) {
  const id = normalise(entry.id);
  const title = normalise(entry.title);
  const name = normalise(entry.name);
  if (id === query || title === query || name === query) return 0;
  if (id.startsWith(query) || title.startsWith(query) || name.startsWith(query)) return 1;
  if (title.includes(query)) return 2;
  return words.every((word) => title.includes(word)) ? 3 : 4;
}

/** Entries holding every word of the query, best first. */
export function search(entries, query, limit = 30) {
  const wanted = normalise(query);
  if (!wanted) return { total: 0, results: [] };
  const words = wanted.split(' ');
  const found = entries
    .filter((entry) => words.every((word) => entry.text.includes(word)))
    .map((entry) => ({ entry, rank: rank(entry, wanted, words) }))
    .sort((a, b) => a.rank - b.rank
      || KINDS.indexOf(a.entry.kind) - KINDS.indexOf(b.entry.kind)
      || a.entry.title.localeCompare(b.entry.title, 'en', { numeric: true }));
  return { total: found.length, results: found.slice(0, limit).map((item) => item.entry) };
}
