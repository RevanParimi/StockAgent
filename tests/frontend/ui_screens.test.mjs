/**
 * UI-1: the screenshot and check script draws every main screen, and fails
 * loudly when one does not render.
 *
 *   node --test tests/frontend/ui_screens.test.mjs
 */
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { createServer } from 'node:http';
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { REPO, SOURCE } from './chat_harness.mjs';
import { SCREENS, boxBusy, compareScores, lastRun, lighthouseScores, liveCheck, report, shootScreens,
         startDemoServer } from '../../scripts/ui/screens.mjs';

const SCRIPT = path.join(REPO, 'scripts', 'ui', 'screens.mjs');
let tmp;
let server;
before(async () => {
  tmp = mkdtempSync(path.join(os.tmpdir(), 'ui-screens-'));
  server = await startDemoServer();
});
after(async () => {
  await server?.close();
  rmSync(tmp, { recursive: true, force: true });
});

const run = (args, env = {}) => new Promise((resolve) => {
  const child = spawn(process.execPath, [SCRIPT, ...args], { env: { ...process.env, ...env } });
  let out = '';
  let err = '';
  child.stdout.on('data', (d) => { out += d; });
  child.stderr.on('data', (d) => { err += d; });
  child.on('close', (code) => resolve({ code, out, err }));
});

test('every main screen is drawn on demo data at phone and PC size', async () => {
  const results = await shootScreens(server.url, tmp, { sizes: ['phone', 'pc'], screens: SCREENS, offline: true });
  assert.deepEqual(results.filter((r) => r.failure).map((r) => `${r.screen}/${r.size}: ${r.failure}`), []);
  assert.equal(results.length, SCREENS.length * 2);
  for (const r of results) assert.ok(statSync(path.join(tmp, `${r.screen}-${r.size}.png`)).size > 5000, r.screen);
  // The images are of different screens, not one screen over and over, at each size.
  for (const size of ['phone', 'pc']) {
    const digest = (id) => createHash('sha256').update(readFileSync(path.join(tmp, `${id}-${size}.png`))).digest('hex');
    assert.equal(new Set(SCREENS.map((s) => digest(s.id))).size, SCREENS.length, size);
  }
});

/** A copy of the front end with one file changed, served as the demo app is. */
async function planted(name, file, edit) {
  const dir = path.join(tmp, name);
  cpSync(SOURCE, dir, { recursive: true });
  const before = readFileSync(path.join(dir, file), 'utf8');
  const after_ = edit(before);
  assert.notEqual(after_, before, `${file}: nothing planted`);
  writeFileSync(path.join(dir, file), after_);
  return { dir, server: await startDemoServer(dir) };
}
const only = (...ids) => SCREENS.filter((s) => ids.includes(s.id));

test('a screen that shows it could not load its data fails', async () => {
  const app = await planted('bad-route', 'inbox.jsx', (s) => s.replace('/portfolio/digest/latest', '/portfolio/digest/newest'));
  try {
    // Judged by its pressed tab alone, so only the screen's own error says it did not draw.
    const screens = only('inbox-digest').map((s) => ({ ...s, ready: s.ready[0] }));
    const [digest] = await shootScreens(app.server.url, path.join(tmp, 'bad-route'),
                                        { sizes: ['phone'], offline: true, screens });
    assert.match(String(digest.failure), /^shows it could not load/);
  } finally {
    await app.server.close();
  }
});

test('a screen too wide for its window is reported, on the phone too', async () => {
  const app = await planted('wide', 'styles.css', (s) => `${s}\nbody { min-width: 1700px; }\n`);
  try {
    const results = await shootScreens(app.server.url, path.join(tmp, 'wide'),
                                       { sizes: ['phone', 'pc'], offline: true, screens: only('settings') });
    for (const r of results) assert.ok(r.overflow > 200, `${r.size}: ${r.overflow}`);
  } finally {
    await app.server.close();
  }
});

test('each screen is judged by what only it shows', async () => {
  // The Today tabs and the inbox tabs share a screen: without its own click, a tab must not pass.
  const unclicked = SCREENS.filter((s) => ['today-month', 'inbox-digest', 'record'].includes(s.id))
    .map((s) => ({ ...s, click: undefined }));
  const results = await shootScreens(server.url, tmp, { sizes: ['phone'], offline: true, timeout: 1500, screens: unclicked });
  assert.deepEqual(results.filter((r) => !r.failure).map((r) => r.screen), []);
});

test('the command fails loudly, naming the screen, when a screen does not render', async () => {
  const broken = path.join(tmp, 'broken-app');
  cpSync(SOURCE, broken, { recursive: true });
  writeFileSync(path.join(broken, 'portfolio.jsx'),
                'function PortfolioPage() { throw new Error("portfolio is broken"); }\nwindow.PortfolioPage = PortfolioPage;\n');
  const out = path.join(tmp, 'broken-out');
  const { code, err } = await run(['--screens', 'settings,portfolio', '--sizes', 'phone', '--no-lighthouse',
                                   '--offline', '--force', '--out', out], { SA_FRONTEND_ROOT: broken });
  assert.equal(code, 1, err);
  assert.match(err, /FAILED portfolio \(phone\): page error: .*portfolio is broken/);
  assert.doesNotMatch(err, /FAILED settings/);
  assert.ok(existsSync(path.join(out, 'portfolio-phone-FAILED.png')));
  assert.match(readFileSync(path.join(out, 'REPORT.md'), 'utf8'), /\*\*FAILED\*\* portfolio \(phone\)/);
});

test('a screen whose own part is missing fails even with no script error', async () => {
  const [sync] = await shootScreens(server.url, tmp, {
    sizes: ['phone'], offline: true, timeout: 5000,
    screens: [{ id: 'absent', nav: 'home', ready: (p) => p.getByText('no screen says this') }],
  });
  assert.match(sync.failure, /Timeout/);
});

test('axe-core and Lighthouse give scores', async () => {
  const app = await planted('no-alt', 'index.html', (s) => s.replace('</body>', '<img src="/icons/favicon-32x32.png"></body>'));
  try {
    const [signIn] = await shootScreens(app.server.url, path.join(tmp, 'no-alt'),
                                        { sizes: ['phone'], offline: true, screens: only('sign-in') });
    assert.ok(signIn.axe.some((v) => v.id === 'image-alt' && v.nodes === 1), JSON.stringify(signIn.axe.map((v) => v.id)));
  } finally {
    await app.server.close();
  }
  const scores = await lighthouseScores(server.url, { offline: true, pages: ['today'], forms: ['mobile'] });
  assert.deepEqual(Object.keys(scores), ['today/mobile']);
  for (const page of Object.values(scores)) {
    for (const key of ['performance', 'accessibility', 'best-practices']) {
      assert.ok(Number.isInteger(page[key]) && page[key] >= 0 && page[key] <= 100, `${key}: ${page[key]}`);
    }
  }
});

test('the deployed-app check passes on a working app and fails on one that does not draw', async () => {
  const good = await liveCheck(server.url, path.join(tmp, 'live'), { profile: path.join(tmp, 'phone'), timeout: 30000, offline: true });
  assert.deepEqual(good.failures, []);
  assert.match(good.liveVersion, /^v\d+-[0-9a-f]{8}$/);        // the built worker
  const blank = createServer((req, res) => { res.writeHead(200, { 'Content-Type': 'text/html' }); res.end('<p></p>'); });
  await new Promise((resolve) => blank.listen(0, '127.0.0.1', resolve));
  try {
    const bad = await liveCheck(`http://127.0.0.1:${blank.address().port}/`, path.join(tmp, 'blank'),
                                { profile: path.join(tmp, 'phone-blank'), timeout: 2000, offline: true });
    assert.equal(bad.failures.length, 2);
  } finally {
    blank.closeAllConnections();
    blank.close();
  }
});

test('a phone left on the old version fails the deployed-app check, an updated one passes', async () => {
  const sw = readFileSync(path.join(SOURCE, 'sw.js'), 'utf8');
  const app = await planted('upgrade', 'sw.js', () => readFileSync(path.join(REPO, 'tests', 'frontend', 'fixtures', 'sw-v19.js'), 'utf8'));
  const options = { profile: path.join(tmp, 'phone-upgrade'), timeout: 15000, offline: true };
  try {
    assert.deepEqual((await liveCheck(app.server.url, path.join(tmp, 'v19'), options)).failures, []);
    writeFileSync(path.join(app.dir, 'sw.js'), sw);                          // the deploy
    assert.deepEqual((await liveCheck(app.server.url, path.join(tmp, 'v-now'), options)).failures, []);
    // A next version whose worker does not parse: the browser keeps the old worker and its cache.
    const now = sw.match(/VERSION = '(v\d+)'/)[1];
    writeFileSync(path.join(app.dir, 'sw.js'), "const VERSION = 'v9999';\nthis is not a script\n");
    // The limit is the page's too, and this folder is compiled in the browser: 6 s was too short on a busy box.
    const stuck = await liveCheck(app.server.url, path.join(tmp, 'stuck'), { ...options, timeout: 20000 });
    assert.deepEqual(stuck.failures, [`second open: the app serves v9999, the phone still holds ${now}`]);
  } finally {
    await app.server.close();
  }
});

test('the command starts no browser while a suite runs, or when it cannot tell', async () => {
  const bin = path.join(tmp, 'bin');
  mkdirSync(bin);
  const out = path.join(tmp, 'busy-out');
  for (const [body, why] of [['echo "python -m pytest -p tests.guard_plugin"', /a test suite is running/],
                             ['exit 1', /cannot be read/]]) {
    writeFileSync(path.join(bin, 'ps'), `#!/bin/sh\n${body}\n`, { mode: 0o755 });
    const { code, err } = await run(['--out', out, '--offline'], { PATH: `${bin}${path.delimiter}${process.env.PATH}` });
    assert.equal(code, 3, err);
    assert.match(err, why);
    assert.equal(existsSync(out), false);
  }
});

test('the run compared with is the last complete one', () => {
  const root = path.join(tmp, 'runs');
  const put = (name, result) => {
    mkdirSync(path.join(root, name), { recursive: true });
    writeFileSync(path.join(root, name, 'scores.json'), JSON.stringify(result));
  };
  const shot = (screen, failure = null) => ({ screen, size: 'phone', failure });
  const both = [shot('today'), shot('ask')];
  put('20260101-000000', { screens: both, lighthouse: {} });
  put('20260102-000000', { screens: [shot('today'), shot('ask', 'x')], lighthouse: {} });
  put('20260103-000000', { screens: both, lighthouse: null });
  put('20260104-000000', { screens: [shot('today')], lighthouse: {} });       // only some screens
  mkdirSync(path.join(root, '20260105-000000'));
  writeFileSync(path.join(root, '20260105-000000', 'scores.json'), '{"screens": [');     // cut short
  assert.equal(lastRun(root, path.join(root, '20260106-000000'), both), path.join(root, '20260101-000000'));
});

test('no browser is started beside a suite, another browser or a full box', () => {
  assert.equal(boxBusy('python -m pytest -p tests.guard_plugin tests', 100), 'a test suite is running');
  assert.equal(boxBusy('/c/chrome-headless-shell-linux64/chrome-headless-shell --headless', 100),
               'another browser is open');
  assert.equal(boxBusy('/c/chromium-1234/chrome-linux64/chrome --type=renderer', 100), 'another browser is open');
  assert.match(boxBusy('bash', 501), /501 tasks/);
  assert.equal(boxBusy('node /t/chrome-devtools-mcp/build/index.js\nchrome-devtools-mcp', 200), null);
});

test('two runs are compared: what moved in the scores and in the failing elements', () => {
  const screen = (nodes) => ({ screen: 'today', size: 'phone', failure: null, overflow: 0,
                               axe: [{ id: 'color-contrast', impact: 'serious', help: 'x', nodes, first: '.a' }] });
  const before = { lighthouse: { 'today/mobile': { performance: 40 } }, screens: [screen(5)] };
  const after_ = { lighthouse: { 'today/mobile': { performance: 46 } }, screens: [screen(2)] };
  assert.deepEqual(compareScores(before, after_), [
    'Lighthouse today/mobile performance: 40 → 46 (+6)',
    'axe today/phone color-contrast: 5 → 2 (-3)',
  ]);
  // One rule fixed and another broken, the same total: both are named.
  const other = { ...after_, screens: [{ ...screen(5), axe: [{ id: 'button-name', impact: 'x', help: 'x', nodes: 5, first: '.b' }] }] };
  assert.deepEqual(compareScores({ ...before, lighthouse: null }, { ...other, lighthouse: null }), [
    'axe today/phone button-name: 0 → 5 (+5)',
    'axe today/phone color-contrast: 5 → 0 (-5)',
  ]);
  assert.match(report(after_, { dir: 'earlier', lines: ['x'] }), /## Against earlier\n\n- x/);
});

test('the design guidelines are the pinned copy', () => {
  const dir = path.join(REPO, 'scripts', 'ui', 'web-design-guidelines');
  const sha = createHash('sha256').update(readFileSync(path.join(dir, 'command.md'))).digest('hex');
  assert.ok(readFileSync(path.join(dir, 'SOURCE.md'), 'utf8').includes(sha), sha);
  assert.match(readFileSync(path.join(dir, 'LICENSE'), 'utf8'), /MIT License/);
});
