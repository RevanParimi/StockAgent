// The Book: one chapter for each module and sub-module, and a page for the files no module
// owns. The sections and their order are ATLAS-SPEC.md section 4's: those read from the model
// are drawn here, the live logic tree in logic.js and the written ones in written.js.
import {
  codeRefs, filesOf, idsOf, jobTimes, jobsOwned, jobsReaching, moduleOf, nameOf, otherPaths,
  repoHref, routesOf, settingKeys, settingRows, storeRows, valueText,
} from '../lib/atlas.js';
import { code, h, s, text } from './dom.js';
import { leafCards } from './branch.js';
import { logicBody } from './logic.js';
import { askBody, checkBody, exampleBody, whyBody } from './written.js';
import { miniTree } from './tree.js';

const link = (file) => h('a', { href: repoHref(file), translate: 'no' }, file);
const partLink = (ctx, id) => (ctx.index.parts.has(id) || ctx.index.modules.has(id)
  ? h('a', { href: `#/book/${id}` }, nameOf(ctx.index, id))
  : h('span', {}, nameOf(ctx.index, id)));
const empty = (words) => h('p', { class: 'empty' }, words);

// -- 4. When it runs --------------------------------------------------------------------

/** A 24 hour ring with the job's time marked, the time in words on the side the hand is not. */
export function clockRing(time) {
  const [hours, minutes] = time.split(':').map(Number);
  const turn = ((hours + minutes / 60) / 24) * 2 * Math.PI;
  const at = (angle, radius) => [60 + radius * Math.sin(angle), 60 - radius * Math.cos(angle)];
  const marks = [s('circle', { cx: 60, cy: 60, r: 42, fill: 'none', stroke: 'var(--line)', 'stroke-width': 2 })];
  for (let i = 0; i < 24; i += 1) {
    const angle = (i / 24) * 2 * Math.PI;
    const [x1, y1] = at(angle, 42);
    const [x2, y2] = at(angle, i % 6 ? 38 : 35);
    marks.push(s('line', { x1, y1, x2, y2, stroke: 'var(--line)', 'stroke-width': i % 6 ? 1 : 2 }));
  }
  for (const hour of [0, 6, 12, 18]) {
    const [x, y] = at((hour / 24) * 2 * Math.PI, 53);
    marks.push(s('text', { x, y: y + 4, 'text-anchor': 'middle', 'font-size': 12, fill: 'var(--ink2)' },
      text(String(hour).padStart(2, '0'))));
  }
  const [x, y] = at(turn, 42);
  marks.push(s('line', { x1: 60, y1: 60, x2: x, y2: y, stroke: 'var(--litline)', 'stroke-width': 3 }),
    s('circle', { class: 'now', cx: x, cy: y, r: 7, fill: 'var(--lit)', stroke: 'var(--litline)', 'stroke-width': 2.5 }),
    s('text', { x: 60, y: Math.cos(turn) > 0 ? 82 : 46, 'text-anchor': 'middle', 'font-size': 13, 'font-weight': 700, fill: 'var(--ink)' },
      text(time)));
  return s('svg', { viewBox: '0 0 120 120', width: 132, height: 132, role: 'img',
    'aria-label': `A 24 hour clock with the job marked at ${time}`, 'data-time': time }, ...marks);
}

const switchWords = (gate) => (gate.startsWith('not ')
  ? ['only when ', code(gate.slice(4)), ' is off']
  : ['only when ', code(gate), ' is on']);

function jobBlock(ctx, job, showPart) {
  const gates = job.gates.flatMap((gate, i) => [i ? '; ' : '', ...switchWords(gate)]);
  return h('li', { class: 'whenbox', 'data-job': job.id },
    h('div', { class: 'rings' }, jobTimes(job).map(clockRing)),
    h('div', { class: 'about' },
      h('p', {}, h('strong', {}, job.name)),
      h('p', {}, `${job.schedule.time} IST, ${job.schedule.when}: ${job.does}.`),
      showPart ? h('p', {}, 'Part: ', partLink(ctx, job.module)) : null,
      h('p', { class: 'dev-only meta' }, 'Job ', code(job.id),
        gates.length ? [' · ', gates] : null)));
}

function whenSection(ctx, id, ids) {
  const own = jobsOwned(ctx.index, ids);
  const reach = jobsReaching(ctx.index, ids);
  const body = [];
  if (own.length) {
    body.push(h('ul', { class: 'jobs' }, own.map((job) => jobBlock(ctx, job, ctx.index.modules.has(id)))));
  } else {
    body.push(empty(reach.length
      ? 'No scheduled job of its own.'
      : 'The map lists no scheduled job for this part, its own or one that reaches it.'));
  }
  if (reach.length) {
    body.push(h('h3', {}, 'Scheduled runs that can reach it'),
      h('ul', { class: 'reach' }, reach.map((job) => h('li', { 'data-reach': job.id },
        `${job.schedule.time} IST, ${job.schedule.when}: ${job.name}, of `, partLink(ctx, job.module)))),
      h('p', { class: 'meta' }, 'This is what a run can reach; a quiet day or a switch inside the job can stop it earlier.'));
  }
  return body;
}

// -- 5. What it reads and writes ---------------------------------------------------------

function storeSection(ctx, ids) {
  const rows = storeRows(ctx.index, ids);
  if (!rows.length) return [empty('The map names no store this part reads or writes.')];
  return [h('ul', { class: 'cards' }, rows.map(({ store, reads, writes, others }) => {
    const how = writes && reads ? 'Reads and writes' : writes ? 'Writes' : 'Reads';
    const first = store.holds.split(';')[0];
    return h('li', { 'data-store': store.id },
      h('p', { class: 'how' }, how),
      h('p', {}, h('strong', {}, store.name)),
      store.holds.length > 160 && first.length < store.holds.length
        ? h('details', {}, h('summary', {}, `${first} …`), h('p', {}, store.holds))
        : h('p', {}, store.holds),
      h('p', { class: 'dev-only' }, code(store.path)),
      others.length
        ? [h('p', { class: 'meta' }, 'Also used by'),
          h('ul', { class: 'uses' }, others.map((who) => h('li', {}, partLink(ctx, who))))]
        : h('p', { class: 'meta' }, 'No other part uses it.'));
  }))];
}

// -- 6. Settings -------------------------------------------------------------------------

function settingSection(ctx, id) {
  const rows = settingRows(ctx.index, settingKeys(ctx.index, id));
  if (!rows.length) return [empty('The map names no setting for this part.')];
  const production = (row) => (row.production
    ? `${valueText(row.production.value)} (${row.production.source}, ${row.production.as_of})`
    : 'none stated in KT section 1');
  return [h('div', { class: 'tablewrap' }, h('table', { class: 'settings' },
    h('thead', {}, h('tr', {}, h('th', {}, 'Setting'), h('th', {}, 'Repository default'), h('th', {}, 'Production'))),
    h('tbody', {}, rows.map((row) => h('tr', { 'data-key': row.key },
      h('td', {}, code(row.key),
        row.env ? h('span', { class: 'dev-only meta' }, ' env ', code(row.env)) : null),
      h('td', {}, row.default),
      h('td', {}, production(row)))))))];
}

// -- 7. Code, for developers -------------------------------------------------------------

const fileList = (files, kind) => h('ul', { class: 'files', 'data-list': kind },
  files.map((file) => h('li', {}, link(file))));

function codeBody(ctx, id) {
  const body = [];
  const files = filesOf(ctx.index, id);
  if (ctx.index.modules.has(id)) {
    body.push(h('p', {}, 'Files of the module itself, outside its parts:'), fileList(files, 'python'));
    return body;
  }
  const refs = codeRefs(ctx.index, id);
  body.push(h('h3', {}, 'Functions the map names'), refs.length
    ? h('ul', { class: 'files', 'data-list': 'refs' }, refs.map(({ ref, file }) => h('li', {},
      h('a', { href: repoHref(file), translate: 'no' }, ref))))
    : empty('The map names no function for this part.'));
  body.push(h('h3', {}, `Python files (${files.length})`),
    files.length ? fileList(files, 'python') : empty('No Python file belongs to this part.'));
  const others = otherPaths(ctx.index, id);
  if (others.length) body.push(h('h3', {}, 'Other files and folders'), fileList(others, 'other'));
  const routes = routesOf(ctx.index, [id]);
  if (routes.length) {
    body.push(h('h3', {}, `Routes (${routes.length})`),
      h('ul', { class: 'files', 'data-list': 'routes' }, routes.map((route) => h('li', {},
        code(`${route.method} ${route.path}`), ` → ${route.handler} in `, link(route.file),
        route.mounted ? '' : ' (not mounted)'))));
  }
  return body;
}

// -- the page ---------------------------------------------------------------------------

export function voiceSwitch(ctx) {
  const make = (dev, words) => h('button', {
    type: 'button', 'aria-pressed': String(ctx.isDev() === dev), 'data-dev': String(dev),
    onclick: () => ctx.setVoice(dev),
  }, words);
  return h('div', { class: 'voice', role: 'group', 'aria-label': 'Who is reading' },
    make(false, 'Manager'), make(true, 'Developer'));
}

/** Every module, with the current one open; the current chapter is marked. */
function outline(ctx, current) {
  const open = current === 'shared' ? null : moduleOf(current);
  const mark = (id) => (current === id ? 'page' : null);
  const wide = window.matchMedia('(min-width: 901px)').matches;
  return h('nav', { class: 'outline', 'aria-label': 'Book outline' },
    h('details', { open: wide }, h('summary', {}, 'Outline'),
      h('ul', {}, ctx.model.modules.map((module) => h('li', {},
        h('a', { href: `#/book/${module.id}`, 'aria-current': mark(module.id) }, `${module.id} ${module.short}`),
        module.id === open
          ? h('ul', {}, module.submodules.map((part) => h('li', {},
            h('a', { href: `#/book/${part.id}`, 'aria-current': mark(part.id) }, `${part.id} ${part.name}`))))
          : null)),
      h('li', { class: 'dev-only' }, h('a', { href: '#/book/shared', 'aria-current': mark('shared') }, 'Files of no module')))));
}

const section = (name, title, ...body) => [h('h2', { id: `sec-${name}`, class: 'jump' }, title), body];

export function chapterView(ctx, id, asked) {
  const { index } = ctx;
  const isModule = index.modules.has(id);
  const module = index.modules.get(moduleOf(id));
  const part = isModule ? module : index.parts.get(id);
  const ids = idsOf(index, id);
  const crumbs = h('p', { class: 'crumbs' }, h('a', { href: '#/tree' }, 'Atlas'), ' › ',
    h('a', { href: `#/tree/${module.id}` }, `${module.id} ${module.short}`),
    isModule ? null : [' › ', `${id} ${part.name}`]);
  // a part has code; a module only where it holds files outside its parts
  const hasCode = !isModule || filesOf(index, id).length > 0;
  const reading = [
    h('h1', {}, `${id} ${part.name}`),
    h('p', { class: 'lead' }, part.summary),
    voiceSwitch(ctx),
    asked !== 'code' ? null : hasCode
      ? h('p', { class: 'callout manager-only' }, 'Code is shown to developers: choose Developer above.')
      : h('p', { class: 'callout' }, 'Every file of this module belongs to one of its parts: open a part to see its code.'),
    isModule && asked === 'how'
      ? h('p', { class: 'callout' }, 'A module has no logic tree of its own: open one of its parts to see how it decides.')
      : null,
    section('why', 'Why it exists', whyBody(ctx, id)),
    isModule ? section('parts', 'Its parts', leafCards(ctx, id))
      : section('how', 'How it decides', logicBody(ctx, id)),
    section('example', 'Worked example', exampleBody(ctx, id)),
    section('when', 'When it runs', whenSection(ctx, id, ids)),
    section('io', 'What it reads and writes', storeSection(ctx, ids)),
    section('settings', 'Settings', settingSection(ctx, id)),
  ];
  if (hasCode) {
    reading.push(h('section', { class: 'dev-only' }, section('code', 'Code', codeBody(ctx, id))));
  }
  reading.push(section('check', 'Check yourself', checkBody(ctx, id)),
    section('ask', 'Ask about this part', askBody(ctx, id)));
  return h('article', { class: 'chapter' }, crumbs, outline(ctx, id),
    h('div', { class: 'reading', 'data-gloss': 'page' }, reading), miniTree(ctx, module.id));
}

export function sharedView(ctx) {
  const files = ctx.model.shared.python_files;
  return h('article', { class: 'chapter' },
    h('p', { class: 'crumbs' }, h('a', { href: '#/tree' }, 'Atlas'), ' › Files of no module'),
    outline(ctx, 'shared'),
    h('div', { class: 'reading' },
      h('h1', {}, 'Files of no module'),
      h('p', { class: 'lead' }, 'The Python files the map counts as shared: no one module owns them.'),
      fileList(files, 'python')));
}
