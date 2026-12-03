// The written parts of the chapters: why a part exists, a worked example, three questions to
// check yourself and the asked questions. They are written by hand in
// tools/architecture_map/model/curated/atlas/<module>.yaml (ATLAS-SPEC.md section 5), and this
// is the guard that holds them to the model: a part that names a file, function, setting or
// job the model lacks stops the build. No browser and no packages in here, so Node tests it.
import { chapterIds, moduleOf, valueText } from './atlas.js';

/** A file in the folder that is not a chapter file: ATLAS-7 puts its golden questions there. */
export const NOT_CHAPTERS = ['golden.yaml'];

const isMap = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
const isText = (value) => typeof value === 'string' && value.trim() !== '';
/** A text for both voices, or one for each. */
const isVoiced = (value) => isText(value) || (isMap(value)
  && Object.keys(value).sort().join() === 'developer,manager'
  && isText(value.manager) && isText(value.developer));

// -- the shape of a file -----------------------------------------------------------------

/** `value` is a map with only the `allowed` keys, and all of the `needed` ones. */
function shaped(value, allowed, needed, label, problems) {
  if (!isMap(value)) {
    problems.push(`${label} must be a map`);
    return false;
  }
  const unknown = Object.keys(value).filter((key) => !allowed.includes(key));
  const missing = needed.filter((key) => !(key in value));
  if (unknown.length) problems.push(`${label} has unknown keys ${unknown.join(', ')}`);
  if (missing.length) problems.push(`${label} lacks ${missing.join(', ')}`);
  return !unknown.length && !missing.length;
}

function voiced(value, label, problems) {
  if (!isVoiced(value)) {
    problems.push(`${label} must be text, or {manager, developer} with both texts${
      typeof value === 'number' || typeof value === 'boolean' ? ': quote it' : ''}`);
  }
}

function text(value, label, problems) {
  if (!isText(value)) problems.push(`${label} must be text`);
}

/** A list of `at least` entries, each judged by `judge(entry, label)`. */
function list(value, label, problems, judge, least = 1, most = Infinity) {
  if (!Array.isArray(value) || value.length < least || value.length > most) {
    const wanted = least === most ? `exactly ${least}`
      : most === Infinity ? `at least ${least}` : `${least} to ${most}`;
    problems.push(`${label} must be a list of ${wanted}`);
    return;
  }
  value.forEach((entry, i) => judge(entry, `${label}[${i}]`));
}

function exampleShape(example, label, problems) {
  if (!shaped(example, ['title', 'note', 'steps', 'table', 'after'], ['title', 'note', 'steps'],
    label, problems)) return;
  voiced(example.title, `${label}.title`, problems);
  voiced(example.note, `${label}.note`, problems);
  list(example.steps, `${label}.steps`, problems, (step, at) => {
    if (!shaped(step, ['step', 'text'], ['step', 'text'], at, problems)) return;
    voiced(step.step, `${at}.step`, problems);
    voiced(step.text, `${at}.text`, problems);
  });
  if (example.table !== undefined
    && shaped(example.table, ['head', 'rows'], ['head', 'rows'], `${label}.table`, problems)) {
    list(example.table.head, `${label}.table.head`, problems, (cell, at) => voiced(cell, at, problems));
    const width = Array.isArray(example.table.head) ? example.table.head.length : 0;
    // a bad head is said once: its rows are not then held to a width of nothing
    list(example.table.rows, `${label}.table.rows`, problems, (row, at) => {
      list(row, at, problems, (cell, where) => voiced(cell, where, problems),
        width || 1, width || Infinity);
    });
  }
  if (example.after !== undefined) {
    list(example.after, `${label}.after`, problems, (line, at) => voiced(line, at, problems));
  }
}

function chapterShape(chapter, label, problems) {
  if (!shaped(chapter, ['why', 'example', 'check'], [], label, problems)) return;
  if (!Object.keys(chapter).length) problems.push(`${label} has no written part`);
  // two or three plain sentences, each a paragraph or sharing one
  if (chapter.why !== undefined) {
    list(chapter.why, `${label}.why`, problems, (line, at) => voiced(line, at, problems), 1, 3);
  }
  if (chapter.example !== undefined) exampleShape(chapter.example, `${label}.example`, problems);
  if (chapter.check !== undefined) {
    list(chapter.check, `${label}.check`, problems, (item, at) => {
      if (!shaped(item, ['q', 'a', 'source'], ['q', 'a', 'source'], at, problems)) return;
      voiced(item.q, `${at}.q`, problems);
      voiced(item.a, `${at}.a`, problems);
      text(item.source, `${at}.source`, problems);
    }, 3, 3);
  }
}

function askedShape(item, label, problems) {
  if (!shaped(item, ['id', 'at', 'q', 'passages', 'note'], ['id', 'at', 'q', 'passages'],
    label, problems)) return;
  if (!isText(item.id) || !/^[a-z0-9]+(-[a-z0-9]+)*$/.test(item.id)) {
    problems.push(`${label}.id must be lower-case words joined by dashes`);
  }
  text(item.at, `${label}.at`, problems);
  voiced(item.q, `${label}.q`, problems);
  list(item.passages, `${label}.passages`, problems, (passage, at) => {
    if (!shaped(passage, ['text', 'source'], ['text', 'source'], at, problems)) return;
    voiced(passage.text, `${at}.text`, problems);
    text(passage.source, `${at}.source`, problems);
  });
  if (item.note !== undefined) voiced(item.note, `${label}.note`, problems);
}

function checkedShape(checked, label, problems) {
  if (!shaped(checked, ['by', 'date', 'revision'], ['by', 'date', 'revision'], label, problems)) return;
  text(checked.by, `${label}.by`, problems);
  if (!isText(checked.date) || !/^\d{4}-\d{2}-\d{2}$/.test(checked.date)) {
    problems.push(`${label}.date must be YYYY-MM-DD`);
  }
  // a commit such as 4403e52 would be read as a number unless it is quoted
  if (!isText(checked.revision)) problems.push(`${label}.revision must be text: quote it`);
}

/** The files merged into what the page holds: `{chapters: {id: …}, asked: […]}`, each entry
 *  with the `checked` line of its file. `files` is `[{name, data}]`. */
export function mergeWritten(model, files) {
  const written = { chapters: {}, asked: [] };
  const problems = [];
  const chapters = new Set(chapterIds(model));
  const modules = new Set(model.modules.map((m) => m.id));
  const ids = new Set();
  for (const { name, data } of [...files].sort((a, b) => a.name.localeCompare(b.name))) {
    const module = /^(M\d+)\.yaml$/.exec(name)?.[1];
    if (!module || !modules.has(module)) {
      problems.push(`${name}: a chapter file is <module>.yaml, for a module of the model`);
      continue;
    }
    if (!shaped(data, ['chapters', 'asked', 'checked'], ['checked'], name, problems)) continue;
    checkedShape(data.checked, `${name}: checked`, problems);
    if (data.chapters !== undefined && !isMap(data.chapters)) {
      problems.push(`${name}: chapters must be a map`);
    }
    for (const [id, chapter] of Object.entries(isMap(data.chapters) ? data.chapters : {})) {
      const label = `${name}: chapters.${id}`;
      if (!chapters.has(id) || moduleOf(id) !== module) {
        problems.push(`${label} is not ${module} or one of its parts`);
        continue;
      }
      chapterShape(chapter, label, problems);
      written.chapters[id] = { ...chapter, checked: data.checked };
    }
    if (data.asked !== undefined && !Array.isArray(data.asked)) {
      problems.push(`${name}: asked must be a list`);
    }
    (Array.isArray(data.asked) ? data.asked : []).forEach((item, i) => {
      const label = `${name}: asked[${i}]`;
      askedShape(item, label, problems);
      if (!isMap(item)) return;
      if (!chapters.has(item.at) || moduleOf(String(item.at)) !== module) {
        problems.push(`${label}.at is not ${module} or one of its parts`);
      }
      if (ids.has(item.id)) problems.push(`${label}.id ${item.id} is used twice`);
      ids.add(item.id);
      written.asked.push({ ...item, checked: data.checked });
    });
    if (!isMap(data.chapters) && !Array.isArray(data.asked)) {
      problems.push(`${name}: holds no chapter and no asked question`);
    }
  }
  return { written, problems };
}

// -- the reference guard -------------------------------------------------------------------

/** The files of the model that a name could mean: the whole path, or the end of one. */
export const filesNamed = (model, name) => model.files.map((f) => f.path)
  .filter((file) => file === name || file.endsWith(`/${name}`));

/** The source's logical lines: strings and comments taken out, and the lines inside brackets
 *  or after a backslash joined, so that a word in a docstring or a keyword in a call is never
 *  read as a definition. */
export function logicalLines(source) {
  const text = String(source).replace(/^﻿/, '').replace(/\r\n?/g, '\n');
  const lines = [];
  let line = '';
  let depth = 0;
  let i = 0;
  while (i < text.length) {
    const c = text[i];
    if (c === '#') {
      while (i < text.length && text[i] !== '\n') i += 1;
      continue;
    }
    if (c === '"' || c === "'") {
      const triple = text.startsWith(c.repeat(3), i);
      const quote = triple ? c.repeat(3) : c;
      i += quote.length;
      while (i < text.length && !text.startsWith(quote, i) && (triple || text[i] !== '\n')) {
        i += text[i] === '\\' ? 2 : 1;
      }
      if (text.startsWith(quote, i)) i += quote.length;
      line += '""';
      continue;
    }
    if (c === '\\' && text[i + 1] === '\n') {
      line += ' ';
      i += 2;
      continue;
    }
    if (c === '(' || c === '[' || c === '{') depth += 1;
    else if (c === ')' || c === ']' || c === '}') depth = Math.max(0, depth - 1);
    if (c === '\n' && !depth) {
      lines.push(line);
      line = '';
    } else {
      line += c === '\n' ? ' ' : c;
    }
    i += 1;
  }
  if (line) lines.push(line);
  return lines;
}

const DEFINITION = /^(?:async\s+)?(def|class)\s+([A-Za-z_]\w*)/;
const WORDS_THAT_OPEN_BLOCKS = new Set(['if', 'else', 'elif', 'try', 'except', 'finally', 'for',
  'while', 'with', 'class', 'def', 'async', 'return', 'lambda', 'match', 'case', 'pass', 'yield']);

/** The names an assignment line binds: `a = …`, `a = b = …`, `a, b = …`, `a: int = …`
 *  or `a: int`. */
function boundNames(line) {
  const annotated = /^([A-Za-z_]\w*)\s*:(?!=)\s*[^\s:]/.exec(line);
  if (annotated) return WORDS_THAT_OPEN_BLOCKS.has(annotated[1]) ? [] : [annotated[1]];
  const names = [];
  const next = /^((?:[A-Za-z_]\w*\s*,\s*)*[A-Za-z_]\w*)\s*=(?!=)\s*/;
  for (let rest = line, found = next.exec(rest); found; found = next.exec(rest)) {
    names.push(...found[1].split(',').map((name) => name.trim()));
    rest = rest.slice(found[0].length);
  }
  return names;
}

/** What Python source defines. `qualified` is what the map's own check accepts
 *  (tools/architecture_map/model/validate.py, `defined_names`): functions, classes and
 *  assigned names, with `Class.name` for what a class holds, nothing from inside a function.
 *  `bare` adds every function and class by its own name, at any depth: a text may name a
 *  method without its class. */
export function symbolsOf(source) {
  const bare = new Set();
  const qualified = new Set();
  const open = []; // the blocks the line stands in: {indent, kind, name}
  for (const raw of logicalLines(source)) {
    const line = raw.trimStart();
    if (!line.trim()) continue;
    const indent = raw.length - line.length;
    while (open.length && open.at(-1).indent >= indent) open.pop();
    const inFunction = open.some((block) => block.kind === 'def');
    const classes = open.filter((block) => block.kind === 'class').map((block) => block.name);
    const definition = DEFINITION.exec(line);
    if (definition) {
      const [, kind, name] = definition;
      bare.add(name);
      if (!inFunction) qualified.add([...classes, name].join('.'));
      open.push({ indent, kind, name });
      continue;
    }
    if (!inFunction) {
      for (const name of boundNames(line)) {
        qualified.add([...classes, name].join('.'));
        if (!classes.length) bare.add(name);
      }
    }
    if (line.trimEnd().endsWith(':')) open.push({ indent, kind: 'block' });
  }
  return { bare, qualified };
}

const holds = (symbols, name) => (name.includes('.')
  ? symbols.qualified.has(name) : symbols.bare.has(name) || symbols.qualified.has(name));

/** Whether Python `source` defines `symbol`: a function, class or module-level name, a method
 *  by its own name, or `Class.name` as the map writes it. */
export const defines = (source, symbol) => holds(symbolsOf(source), symbol);

const FILE_ENDINGS = /\.(py|json|jsonl|ndjson|ya?ml|md|csv|db|log|html|txt|parquet|js|mjs|css|toml|ini|env|sqlite)$/;
const IDENT = /^[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*$/;
// What plain words name (outside backticks). A Python file, perhaps after ./ or ../ and its
// folders, perhaps with `::name`; `docs.python.org` is not one
const PY_MENTION = /(?<![\w./-])((?:\.{1,2}\/)*(?:[\w.-]+\/)*[\w-]+\.py)(?!\w)(?:::([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*))?/g;
// a dotted word that begins as a setting key does; judged only when it looks like a key (an
// underscore, or three parts or more), so that `logging.warning` stays an ordinary word
const SETTING_MENTION = /(?<![\w./-])([a-z_]+(?:\.[a-z0-9_]+)+)(?![\w/-])(\()?/g;
// a call: `name()`, or `name_with_underscores(arguments)`
const CALL_MENTION = /(?<![\w.])([A-Za-z_]\w*)\((\))?/g;
// a name written as a class is
const CLASS_MENTION = /(?<![\w./-])([A-Z][a-z0-9]+(?:[A-Z][A-Za-z0-9]*)+)(?![\w/-])/g;
// `job some_name` or `some_name job`
const JOB_MENTION = /\bjobs?\s+([a-z]+(?:_[a-z0-9]+)+)\b|(?<![\w.])([a-z]+(?:_[a-z0-9]+)+)\s+jobs?\b/g;

/** Names written as classes are that belong to others: products, and Python's own errors. A
 *  new one is added here when a text needs it. */
export const NOT_OUR_CLASSES = new Set(['StockAgent', 'OpenRouter', 'OpenAI', 'DeepSeek',
  'GitHub', 'FastAPI', 'JavaScript', 'TypeScript', 'WebGL', 'YouTube', 'WhatsApp', 'LinkedIn',
  'DuckDB', 'PostgreSQL', 'NumPy', 'TradingView', 'MacOS', 'InvIT', 'NaN', 'ErrorType',
  'RuntimeError', 'ValueError', 'KeyError', 'TypeError', 'OSError', 'PermissionError',
  'TimeoutError', 'FileNotFoundError', 'ConnectionError', 'NotImplementedError']);
const PYTHON_BUILTINS = new Set(['abs', 'all', 'any', 'bool', 'dict', 'enumerate', 'float',
  'int', 'isinstance', 'len', 'list', 'max', 'min', 'open', 'print', 'range', 'repr', 'round',
  'set', 'sorted', 'str', 'sum', 'tuple', 'zip']);

function guardFor(model, { readSource, ktSections, exists = () => false }) {
  const keys = new Set(model.switches.map((s) => s.key));
  const sections = new Set([...keys].map((key) => key.split('.')[0]));
  const jobs = new Set(model.jobs.map((j) => j.id));
  const symbols = new Map();
  /** What a file of the model defines; null where it cannot be read. */
  const symbolsIn = (file) => {
    if (!symbols.has(file)) {
      let held = null;
      try { held = symbolsOf(readSource(file)); } catch { held = null; }
      symbols.set(file, held);
    }
    return symbols.get(file);
  };
  // other files and folders the model names: the stores, the parts' own lists, the code map
  const named = new Set([...model.stores.map((s) => s.path),
    ...model.modules.flatMap((m) => m.submodules.flatMap((part) => part.files ?? [])),
    ...(function paths(entries = []) {
      return entries.flatMap((entry) => [entry.path, ...paths(entry.children)]);
    }(model.code_map))]);

  /** Why `name` (and `symbol` in it) is not in the model; null when it is. */
  const fileProblem = (name, symbol) => {
    const found = filesNamed(model, name);
    if (!found.length) return `no file ${name} in the model`;
    if (found.length > 1) return `${name} could be ${found.join(' or ')}: name more of its path`;
    const held = symbolsIn(found[0]);
    if (held === null) return `${found[0]} cannot be read`;
    if (symbol && !holds(held, symbol)) return `${found[0]} defines no ${symbol}`;
    return null;
  };

  const anywhere = (name) => model.files.some((f) => {
    const held = symbolsIn(f.path);
    return held !== null && holds(held, name);
  });

  /** A setting by its key, or a group of settings by what their keys begin with. */
  const isSetting = (name) => keys.has(name) || [...keys].some((key) => key.startsWith(`${name}.`));

  const backtickProblem = (token) => {
    const reference = /^([\w./-]+\.py)(?:::(.+?)(?:\(\))?)?$/.exec(token);
    if (reference) {
      if (reference[2] !== undefined && !IDENT.test(reference[2])) return `${token} is not file.py::function`;
      return fileProblem(reference[1], reference[2]);
    }
    if (isSetting(token) || jobs.has(token)) return null;
    const name = token.replace(/\(\)$/, '');
    if (IDENT.test(name) && (anywhere(name) || NOT_OUR_CLASSES.has(name))) return null;
    // a store or another file the model names, or any path there is in the repository
    if (named.has(token) || (token.includes('/') && exists(token))) return null;
    return `\`${token}\` is in backticks but is not a file, function, setting or job of the model `
      + '(another file is named by its path from the top of the repository)';
  };

  /** What the words of a written text name that the model lacks. */
  const mentionProblems = (words) => {
    const problems = [];
    const rest = words.replace(/`([^`]*)`/g, (_, token) => {
      const problem = backtickProblem(token.trim());
      if (problem) problems.push(problem);
      return ' ';
    });
    if (rest.includes('`')) problems.push('a backtick is not closed');
    for (const [, name, symbol] of rest.matchAll(PY_MENTION)) {
      const problem = fileProblem(name.replace(/^(?:\.{1,2}\/)+/, ''), symbol);
      if (problem) problems.push(problem);
    }
    // what is left once the files are judged: a name in `file.py::name(…)` is not judged twice
    const plain = rest.replace(PY_MENTION, ' ');
    for (const [, token, call] of plain.matchAll(SETTING_MENTION)) {
      if (call || FILE_ENDINGS.test(token) || !sections.has(token.split('.')[0])) continue;
      if (!token.includes('_') && token.split('.').length < 3) continue;
      if (!isSetting(token)) problems.push(`no setting ${token} in the model`);
    }
    for (const [, name, closed] of plain.matchAll(CALL_MENTION)) {
      if ((!closed && !name.includes('_')) || PYTHON_BUILTINS.has(name)) continue;
      if (!anywhere(name)) problems.push(`${name}() is no function of the model`);
    }
    for (const [, name] of plain.matchAll(CLASS_MENTION)) {
      if (!NOT_OUR_CLASSES.has(name) && !anywhere(name)) {
        problems.push(`${name} is written as a class is, and the model has none (a product’s `
          + 'name goes in NOT_OUR_CLASSES, atlas/src/lib/written.js)');
      }
    }
    for (const [, after, before] of plain.matchAll(JOB_MENTION)) {
      const name = after ?? before;
      if (!jobs.has(name) && !anywhere(name)) problems.push(`no job ${name} in the model`);
    }
    return problems;
  };

  /** `key = value` in a source says what the setting is: its default, or production's. */
  const valueHolds = (key, stated) => {
    const setting = model.switches.find((s) => s.key === key);
    const production = model.production.filter((p) => p.key === key);
    return [setting.default, ...production.map((p) => p.value)].some((value) => {
      if (typeof value === 'number') return Number(stated) === value;
      return stated === valueText(value);
    });
  };

  const segmentProblem = (segment) => {
    const kt = /^KT section (\d+)$/.exec(segment);
    if (kt) {
      return ktSections && !ktSections.has(kt[1]) ? `the technical design has no section ${kt[1]}` : null;
    }
    if (segment.includes('::')) {
      const reference = /^([\w./-]+\.py)::(.+)$/.exec(segment);
      if (!reference || !IDENT.test(reference[2])) return `${segment} is not file.py::function`;
      return fileProblem(reference[1], reference[2]);
    }
    const setting = /^([A-Za-z0-9_.]+)(?:\s*=\s*(.+))?$/.exec(segment);
    if (setting && keys.has(setting[1])) {
      return setting[2] === undefined || valueHolds(setting[1], setting[2].trim()) ? null
        : `${setting[1]} is not ${setting[2].trim()}, by its default or by KT section 1`;
    }
    if (jobs.has(segment)) return null;
    return `"${segment}" is not a source: file.py::function, a setting, a job id or KT section N`;
  };

  const sourceProblems = (line) => {
    const segments = splitSource(line);
    if (!segments.length) return ['the source is empty'];
    return segments.map(segmentProblem).filter(Boolean);
  };

  return { mentionProblems, sourceProblems };
}

/** The sources of a claim, written with a middle dot between them. */
export const splitSource = (line) => String(line).split('·').map((part) => part.trim())
  .filter(Boolean);

const wordsOf = (value) => (isMap(value) ? [value.manager, value.developer] : [value])
  .filter(isText);

/** Every text and every source in the written parts, each with where it stands. */
export function writtenTexts(written) {
  const texts = [];
  const sources = [];
  const say = (label, ...values) => values.flatMap(wordsOf)
    .forEach((words) => texts.push({ label, words }));
  const cite = (label, line) => sources.push({ label, line });
  for (const [id, chapter] of Object.entries(written.chapters ?? {})) {
    say(`${id} why`, ...(chapter.why ?? []));
    const example = chapter.example;
    if (example) {
      say(`${id} example`, example.title, example.note,
        ...(example.steps ?? []).flatMap((s) => [s.step, s.text]),
        ...(example.table?.head ?? []), ...(example.table?.rows ?? []).flat(),
        ...(example.after ?? []));
    }
    (chapter.check ?? []).forEach((item, i) => {
      say(`${id} check ${i + 1}`, item.q, item.a);
      cite(`${id} check ${i + 1}`, item.source);
    });
  }
  for (const item of written.asked ?? []) {
    const label = `asked ${item.id}`;
    say(label, item.q, item.note);
    (item.passages ?? []).forEach((passage) => {
      say(label, passage.text);
      cite(label, passage.source);
    });
  }
  return { texts, sources };
}

/** What the written parts name that the model, the code or the technical design lacks.
 *  `readSource(path)` reads a file of the repository; `ktSections` is a set of the technical
 *  design's section numbers. */
export function checkWritten(model, written, reading) {
  const guard = guardFor(model, reading);
  const { texts, sources } = writtenTexts(written);
  return [
    ...texts.flatMap(({ label, words }) => guard.mentionProblems(words)
      .map((problem) => `${label}: ${problem}`)),
    ...sources.flatMap(({ label, line }) => guard.sourceProblems(line)
      .map((problem) => `${label}: ${problem}`)),
  ];
}

/** The same hold for a list of claims written elsewhere (the glossary): each `{label, words,
 *  source}`. */
export function checkClaims(model, claims, reading) {
  const guard = guardFor(model, reading);
  return claims.flatMap(({ label, words, source }) => [...guard.mentionProblems(words),
    ...guard.sourceProblems(source)].map((problem) => `${label}: ${problem}`));
}

/** The build's whole step: the files merged, then held to the model. */
export function loadWritten(model, files, reading) {
  const { written, problems } = mergeWritten(model, files);
  // a file with a broken shape is not searched for names: its fault is said first
  if (problems.length) return { written, problems };
  return { written, problems: checkWritten(model, written, reading) };
}

/** The technical design's numbered sections, from its `## N. Title` headings. */
export const sectionNumbers = (markdown) => new Set(
  [...markdown.matchAll(/^## (\d+)\. /gm)].map((match) => match[1]));
