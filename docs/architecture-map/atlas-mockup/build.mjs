// Builds the mockup's one self-contained page from ../model.json and content.json.
//
//   node docs/architecture-map/atlas-mockup/build.mjs
//
// Throwaway (ATLAS-1): ATLAS-2 builds the real page. Nothing the app runs reads it.
import { readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const read = (...p) => readFileSync(path.join(HERE, ...p), 'utf8');

const model = JSON.parse(read('..', 'model.json'));
const content = JSON.parse(read('content.json'));

// ATLAS-SPEC.md "The tree layout rule": the one thing the model cannot give. In ATLAS-2
// this is the curated file tools/architecture_map/model/curated/atlas.yaml.
const TIERS = [
  { id: 'canopy', label: 'What people meet', modules: ['M9', 'M10', 'M11'] },
  { id: 'branches', label: 'Where money moves', modules: ['M5', 'M6', 'M7', 'M8'] },
  { id: 'trunk', label: 'Research & learning', modules: ['M3', 'M4'] },
  { id: 'base', label: 'The platform', modules: ['M1', 'M12'] },
  { id: 'roots', label: 'Data', modules: ['M2'] },
];
const FRUIT_FROM = ['M9.1', 'M9.2', 'M9.3'];
const STORY_STOPS = 3;

const listed = TIERS.flatMap((t) => t.modules).sort();
const known = model.modules.map((m) => m.id).sort();
if (JSON.stringify(listed) !== JSON.stringify(known)) {
  throw new Error(`tiers list ${listed} but the model has ${known}: fix TIERS`);
}

const modules = model.modules.map((m) => ({
  id: m.id, name: m.name, short: m.short, summary: m.summary,
  submodules: m.submodules.map((s) => ({
    id: s.id, name: s.name, summary: s.summary,
    // Only M4 is drawn end to end in the mockup.
    ...(m.id === 'M4'
      ? { code: s.code ?? [], config: s.config ?? [], files: s.python_files ?? [], logic: s.logic ?? [] }
      : {}),
  })),
}));

const m4 = modules.find((m) => m.id === 'M4');
const keys = new Set(m4.submodules.flatMap((s) => s.config));
const switches = model.switches.filter((s) => keys.has(s.key));
const trace = model.traces.find((t) => t.id === 'one-stocks-life');

const data = {
  stamp: model.stamp,
  product: model.product,
  tiers: TIERS,
  fruitFrom: FRUIT_FROM,
  modules,
  externals: model.externals,
  flows: model.flows,
  stores: model.stores,
  jobs: model.jobs.map(({ id, module, name, schedule, does }) => (
    { id, module, name, schedule, does })),
  switches,
  production: model.production.filter((p) => p.key),
  story: {
    id: trace.id, title: trace.title, total: trace.steps.length,
    steps: trace.steps.slice(0, STORY_STOPS),
  },
  chapters: content.chapters,
  asked: content.asked,
  checked: content.checked,
};

// The data sits in a <script> block: "<" is escaped so no text in it can close the block.
const json = JSON.stringify(data).replace(/</g, '\\u003c');
const page = read('template.html');
const slot = '__ATLAS_DATA__';
if (page.split(slot).length !== 2) throw new Error(`template.html must hold ${slot} once`);
writeFileSync(path.join(HERE, 'index.html'), page.replace(slot, () => json), 'utf8');
console.log(`index.html written (${modules.length} modules, `
  + `${modules.reduce((n, m) => n + m.submodules.length, 0)} sub-modules, `
  + `model read at ${model.stamp.commit.slice(0, 7)})`);
