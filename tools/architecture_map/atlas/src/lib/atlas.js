// What the Atlas reads out of the model. No browser in here: Node imports it for the tests.

export const TIER_IDS = ['canopy', 'branches', 'trunk', 'base', 'roots'];

// DESIGN.md section 11.2: which group a module's colour family says it belongs to.
export const FAMILY = {
  canopy: 'g-people', branches: 'g-money', trunk: 'g-trunk', base: 'g-platform', roots: 'g-data',
};

const isText = (value) => typeof value === 'string' && value.trim() !== '';

/** ATLAS-SPEC.md section 3: why curated/atlas.yaml cannot draw the model; empty when it can. */
export function checkTiers(model, curated) {
  const tiers = curated?.tiers;
  if (!Array.isArray(tiers)) return ['tiers must be a list'];
  const problems = [];
  const ids = tiers.map((t) => t?.id);
  if (ids.join() !== TIER_IDS.join()) {
    problems.push(`tiers must be ${TIER_IDS.join(', ')} in that order, found ${ids.join(', ')}`);
  }
  const modules = new Set(model.modules.map((m) => m.id));
  const placed = new Map();
  for (const tier of tiers) {
    if (!isText(tier?.label)) problems.push(`tier ${tier?.id}: label must be text`);
    if (!Array.isArray(tier?.modules) || !tier.modules.length) {
      problems.push(`tier ${tier?.id} has no modules`);
      continue;
    }
    for (const id of tier.modules) {
      if (!modules.has(id)) problems.push(`tier ${tier.id} names ${id}, which is not a module`);
      placed.set(id, (placed.get(id) ?? 0) + 1);
    }
  }
  for (const id of modules) {
    const times = placed.get(id) ?? 0;
    if (times !== 1) problems.push(`module ${id} is in ${times} tiers: each is in exactly one`);
  }
  const roots = tiers.find((t) => t?.id === 'roots');
  if (roots?.modules?.length !== 1) problems.push('the roots hold exactly one module, the data');
  const parts = new Set(model.modules.flatMap((m) => m.submodules.map((s) => s.id)));
  const fruit = curated.fruit;
  if (!Array.isArray(fruit) || !fruit.length) {
    problems.push('fruit must be a list of sub-module ids');
  } else {
    for (const id of fruit) {
      if (!parts.has(id)) problems.push(`fruit ${id} is not a sub-module of the model`);
    }
    if (new Set(fruit.map((id) => String(id).split('.')[0])).size > 1) {
      problems.push('the fruit hang from one vine: they belong to one module');
    }
  }
  return problems;
}

export const moduleOf = (id) => id.split('.')[0];
const byNumbers = (a, b) => a.localeCompare(b, 'en', { numeric: true });

export function indexModel(model) {
  const by = (list, key = 'id') => new Map(list.map((item) => [item[key], item]));
  return {
    model,
    first: model.modules[0].id,
    modules: by(model.modules),
    parts: by(model.modules.flatMap((m) => m.submodules)),
    stores: by(model.stores),
    externals: by(model.externals),
    jobs: by(model.jobs),
    switches: by(model.switches, 'key'),
    production: by(model.production.filter((p) => p.key), 'key'),
  };
}

/** Every chapter of the Book: one for each module and each sub-module. */
export const chapterIds = (model) => model.modules
  .flatMap((m) => [m.id, ...m.submodules.map((s) => s.id)]);

export function nameOf(index, id) {
  if (index.modules.has(id)) return `${id} ${index.modules.get(id).short}`;
  if (index.parts.has(id)) return `${id} ${index.parts.get(id).name}`;
  if (index.externals.has(id)) return index.externals.get(id).name;
  if (index.stores.has(id)) return `Store: ${index.stores.get(id).name}`;
  if (index.jobs.has(id)) return `Job: ${index.jobs.get(id).name}`;
  return id;
}

/** What a chapter stands for: a sub-module is itself, a module is itself and its parts. */
export function idsOf(index, id) {
  const module = index.modules.get(id);
  return module ? [id, ...module.submodules.map((s) => s.id)] : [id];
}

/** The stores a chapter reads or writes, each with the other parts that use it. */
export function storeRows(index, ids) {
  const mine = new Set(ids);
  return index.model.stores.flatMap((store) => {
    const reads = store.readers.some((who) => mine.has(who));
    const writes = store.writers.some((who) => mine.has(who));
    if (!reads && !writes) return [];
    const others = [...new Set([...store.writers, ...store.readers])]
      .filter((who) => !mine.has(who)).sort(byNumbers);
    return [{ store, reads, writes, others }];
  });
}

/** The clock times of a job, "HH:MM": one ring each. */
export const jobTimes = (job) => String(job.schedule.time).split(',')
  .map((time) => time.trim()).filter((time) => /^([01]\d|2[0-3]):[0-5]\d$/.test(time));

const byClock = (a, b) => String(a.schedule.time).localeCompare(String(b.schedule.time))
  || a.name.localeCompare(b.name);

export function jobsOwned(index, ids) {
  const mine = new Set(ids);
  return index.model.jobs.filter((job) => mine.has(job.module)).sort(byClock);
}

/** Jobs of other parts whose run the map says can reach this chapter. */
export function jobsReaching(index, ids) {
  const mine = new Set(ids);
  return index.model.jobs
    .filter((job) => !mine.has(job.module) && job.lights.some((lit) => mine.has(lit)))
    .sort(byClock);
}

export function settingKeys(index, id) {
  const parts = index.modules.get(id)?.submodules ?? [index.parts.get(id)];
  return [...new Set(parts.flatMap((part) => part.config ?? []))];
}

export function valueText(value) {
  if (value === null || value === undefined) return 'none';
  return typeof value === 'string' ? value : JSON.stringify(value);
}

/** A setting's repository default, and its production value only where the model states one. */
export function settingRows(index, keys) {
  return keys.map((key) => {
    const setting = index.switches.get(key);
    const production = index.production.get(key) ?? null;
    return {
      key,
      default: setting ? valueText(setting.default) : 'not in the model',
      defaultSource: setting?.default_source ?? null,
      env: setting?.env ?? null,
      production,
    };
  });
}

export function routesOf(index, ids) {
  const mine = new Set(ids);
  return index.model.routes.filter((route) => mine.has(route.module));
}

/** A chapter's Python files: a sub-module's own, or those a module holds outside its parts. */
export const filesOf = (index, id) => (index.modules.get(id) ?? index.parts.get(id))
  .python_files ?? [];

/** Folders and other files a part's curated list names that are not Python files. */
export const otherPaths = (index, id) => (index.parts.get(id)?.files ?? [])
  .filter((file) => !file.endsWith('.py') && !file.includes('*'));

export const codeRefs = (index, id) => (index.parts.get(id)?.code ?? [])
  .map((ref) => ({ ref, file: ref.split('::')[0] }));

/** A link to a file of the repository from docs/architecture-map/atlas.html. */
export const repoHref = (file) => `../../${file.split('/').map(encodeURIComponent).join('/')}`;
