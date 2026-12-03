// The three Stories and what a stop or an overlay lights (ATLAS-SPEC.md section 7). Everything
// is read from the model, and the money rules from curated/atlas.yaml. No browser in here.
import { jobTimes, moduleOf, nameOf } from './atlas.js';
import { moneyRules } from './money.js';

export const STORY_IDS = ['one-stocks-life', 'day-on-the-clock', 'money'];

/** The trace the first Story and "Follow a stock" walk. */
export const TRACE = 'one-stocks-life';

export function storyList(model) {
  const trace = model.traces.find((t) => t.id === TRACE);
  return [
    { id: TRACE, title: trace.title,
      lead: 'One made-up stock, XYZ, from the Saturday it is found to the Sunday its sale is reported. The steps are the map’s own.' },
    { id: 'day-on-the-clock', title: 'A day on the clock',
      lead: 'Every scheduled job in the order the clock reaches it, in Indian time: the daily ones first, then the weekly, monthly and yearly ones.' },
    { id: 'money', title: 'Where money is decided',
      lead: 'The rules of the logic trees that decide a buy, a sale or a size, price or book money, make a forecast or grade a call, or say who may see an account: picked by hand from every part’s tree, each shown word for word.' },
  ];
}

const unique = (list) => [...new Set(list)];

/** The part or module a reference stands on in the tree; null for a store or an outside party. */
export function placeOf(index, ref) {
  if (index.parts.has(ref) || index.modules.has(ref)) return ref;
  return index.jobs.get(ref)?.module ?? null;
}

/** What to light for some references and flows: the branches, and the parts named on them. */
export function lightOf(index, refs, flows = []) {
  const places = refs.map((ref) => placeOf(index, ref)).filter(Boolean);
  const ends = flows.flat().filter((end) => index.modules.has(end));
  return {
    modules: unique([...places.map(moduleOf), ...ends]),
    parts: unique(places.filter((id) => index.parts.has(id))),
  };
}

const KINDS = [['modules', 'module'], ['parts', 'part'], ['jobs', 'job'], ['stores', 'store'], ['externals', 'outside']];

/** One thing a stop touches: its name in words, and where it can be read. */
export function touchOf(index, id) {
  const kind = KINDS.find(([map]) => index[map].has(id))?.[1] ?? 'other';
  const href = kind === 'part' || kind === 'module' ? `#/book/${id}`
    : kind === 'job' ? `#/book/${index.jobs.get(id).module}/when` : null;
  return { id, kind, label: nameOf(index, id), href };
}

const pairs = (flows = []) => flows.map((flow) => flow.split('>'));

/** What the map says each flow carries, said in words with both ends named. */
export function toldFlows(index, flows) {
  return flows.map(([from, to]) => ({
    from, to,
    words: `${nameOf(index, from)} to ${nameOf(index, to)}: ${index.model.flows
      .find((f) => f.from === from && f.to === to)?.what ?? 'no words in the map'}`,
  }));
}

function stopOf(index, n, refs, flows, rest) {
  return {
    n, ...lightOf(index, refs, flows), flows,
    primary: refs.map((ref) => placeOf(index, ref)).find(Boolean) ?? null,
    touches: unique(refs).map((ref) => touchOf(index, ref)),
    ...rest,
  };
}

export function traceStops(index) {
  const trace = index.model.traces.find((t) => t.id === TRACE);
  return trace.steps.map((step, i) => stopOf(index, i + 1, step.refs, pairs(step.flows),
    { when: step.when, words: step.text }));
}

// -- the clock --------------------------------------------------------------------------

export const minutesOf = (time) => {
  const [hours, minutes] = time.split(':').map(Number);
  return hours * 60 + minutes;
};
export const clockWords = (minute) => `${String(Math.floor(minute / 60)).padStart(2, '0')}:${String(minute % 60).padStart(2, '0')}`;

const GROUP_ORDER = ['daily', 'weekly', 'calendar'];
const bySort = (a, b) => {
  const [x, y] = [a.job.schedule.sort, b.job.schedule.sort];
  for (let i = 0; i < Math.max(x.length, y.length); i += 1) {
    if ((x[i] ?? 0) !== (y[i] ?? 0)) return (x[i] ?? 0) - (y[i] ?? 0);
  }
  return 0;
};

/** Every time of every job: the daily ones in clock order (a job with three times is there
 *  three times), then the weekly ones through the week, then the monthly and yearly ones. */
export function jobStarts(model) {
  const all = model.jobs.flatMap((job) => jobTimes(job).map((time) => ({ job, time, minute: minutesOf(time) })));
  return GROUP_ORDER.flatMap((group) => {
    const mine = all.filter((start) => start.job.schedule.group === group);
    return mine.sort((a, b) => (group === 'daily' ? a.minute - b.minute : bySort(a, b))
      || a.job.name.localeCompare(b.job.name));
  });
}

export function clockStops(index) {
  return jobStarts(index.model).map(({ job, time }, i) => {
    // the job itself is the stop's words; what it touches is where it runs and can reach
    const refs = unique([job.module, ...job.lights]);
    return stopOf(index, i + 1, refs, pairs(job.flows), {
      when: `${time} IST · ${job.schedule.when}`,
      words: `${job.name}: ${job.does}.`,
      job, time,
    });
  });
}

export function ruleStops(index, money) {
  return moneyRules(index.model, money).map(({ group, part, node }, i) => stopOf(index, i + 1, [part.id], [], {
    when: `${group.label} · ${part.id} ${part.name}`, group, part: part.id, node, words: null,
  }));
}

export function stopsOf(index, curated, id) {
  if (id === TRACE) return traceStops(index);
  if (id === 'day-on-the-clock') return clockStops(index);
  return ruleStops(index, curated.money);
}

// -- the day overlay: the sun moves by half hours ------------------------------------------

export const HALF = 30;
export const HALVES = (24 * 60) / HALF;
export const halfOf = (minute) => Math.floor(minute / HALF) * HALF;
export const halfWords = (from) => `${clockWords(from)} to ${clockWords(from + HALF - 1)}`;

/** What starts in the half hour from `from`, in clock order, whatever day it runs on. */
export const startsIn = (model, from) => jobStarts(model)
  .filter((start) => start.minute >= from && start.minute < from + HALF)
  .sort((a, b) => a.minute - b.minute || a.job.name.localeCompare(b.job.name));

/** The nearest half hour after (`way` 1) or before (-1) `from` in which something starts,
 *  going round midnight. */
export function busyHalf(model, from, way = 1) {
  const busy = new Set(jobStarts(model).map((start) => halfOf(start.minute)));
  for (let step = 1; step <= HALVES; step += 1) {
    const at = (((from + way * step * HALF) % (24 * 60)) + 24 * 60) % (24 * 60);
    if (busy.has(at)) return at;
  }
  return from;
}
