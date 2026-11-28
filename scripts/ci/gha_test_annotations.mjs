/**
 * A node:test reporter for GitHub Actions: each failed test becomes an error annotation.
 *
 * A CI job's log needs repository admin to read through the API. Annotations do not, on a
 * public repository, so a red run names its failing tests to scripts/ci/check_github_ci.py.
 * Outside GitHub Actions this prints nothing. It runs beside the spec reporter
 * (package.json, `test:frontend:*`).
 */
import path from 'node:path';

const MESSAGE_LIMIT = 1500;
const STDERR_HELD = 4000;                        // per file, from its end
const STDERR_SHOWN = 800;

// GitHub's escaping for a workflow command's message and for its properties
const asMessage = (text) => text.replace(/%/g, '%25').replace(/\r/g, '%0D').replace(/\n/g, '%0A');
const asProperty = (text) => asMessage(text).replace(/:/g, '%3A').replace(/,/g, '%2C');
const plain = (text) => text.replace(/\u001b\[[0-9;]*m/g, '');

/** What a crashed file wrote, from its error line on: the end alone is mostly stack. */
function crash(text) {
  const lines = text.trimEnd().split('\n');
  const first = lines.findIndex((line) => /^\S*Error\b/.test(line));
  return (first < 0 ? text.slice(-STDERR_SHOWN) : lines.slice(first).join('\n')).slice(0, STDERR_SHOWN);
}

function reason(error) {
  const cause = error?.cause ?? error;
  if (typeof cause === 'string') return cause;
  const stack = cause?.stack ?? '';
  const message = cause?.message ?? String(cause);
  return stack.includes(message) ? stack : `${message}\n${stack}`.trim();
}

export default async function* annotations(source) {
  const inActions = process.env.GITHUB_ACTIONS === 'true';
  // a file's resolved path -> the end of what it wrote (the events name it both ways)
  const stderr = new Map();
  for await (const event of source) {
    if (!inActions) continue;                    // the events must still be read to the end
    const data = event.data ?? {};
    const file = data.file ? path.resolve(data.file) : '';
    if (event.type === 'test:stderr') {
      stderr.set(file, `${stderr.get(file) ?? ''}${data.message}`.slice(-STDERR_HELD));
    }
    // a failing test marked todo does not fail the run, so it is no error
    if (event.type !== 'test:fail' || data.todo) continue;
    const error = data.details?.error;
    if (error?.failureType === 'subtestsFailed') continue;     // each subtest has its own
    const took = Math.round(data.details?.duration_ms ?? 0);
    let text = `${error?.failureType ?? 'failed'} after ${took} ms\n${reason(error)}`;
    // a file that would not load or crashed says only "test failed"; its stderr says why
    const own = file && path.resolve(data.name) === file;
    if (own && stderr.has(file)) text += `\n${crash(stderr.get(file))}`;
    const where = file ? path.relative(process.cwd(), file) : '';
    const at = where ? `file=${asProperty(where)},line=${data.line ?? 1},` : '';
    const title = asProperty(plain(own ? where : data.name));
    yield `\n::error ${at}title=${title}::${asMessage(plain(text).slice(0, MESSAGE_LIMIT))}\n`;
  }
}
