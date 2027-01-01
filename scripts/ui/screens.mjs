/**
 * UI-1: every main screen of the app at phone and PC size, on demo data, with
 * design, accessibility (axe-core) and Lighthouse checks. Every UI story runs it
 * before and after its change; the reviewer reads the images.
 *
 *   node scripts/ui/screens.mjs                 # screenshots and scores
 *   node scripts/ui/screens.mjs --before <dir>  # compare with an earlier run
 *   node scripts/ui/screens.mjs --live          # open the deployed app as an installed phone would
 *
 * Options: --out <dir>, --sizes phone,pc, --screens <id,id>, --no-lighthouse,
 * --offline (no web fonts), --force (skip the busy-box check), --live [url].
 *
 * Exit: 0 every screen drew, 1 one or more did not, 2 bad arguments, 3 the box
 * is busy (a test suite or another browser is running).
 *
 * The app is built from this checkout (scripts/frontend/build.mjs, as the image
 * serves it) and served on 127.0.0.1, `?demo=1` sample data, and the invented API answers of
 * demo-api.json for what demo mode does not hold. The browser resolves no other host
 * than the two Google Fonts hosts the app itself loads (none with --offline).
 * Lighthouse's error reporting is never switched on; axe-core runs in the page.
 * Beyond those fonts only --live reaches the network: the app's address and what it loads.
 */
import { chromium, devices } from 'playwright';
import axe from 'axe-core';
import { execFileSync } from 'node:child_process';
import { createServer } from 'node:http';
import { createServer as netServer } from 'node:net';
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, statSync,
         writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { CDN_FILES, CONTENT_TYPES, FRONTEND, REPO, stopAnimations } from '../../tests/frontend/chat_harness.mjs';

export const LIVE_URL = 'https://stockagent-ai.up.railway.app/';
const OUT_ROOT = path.join(REPO, 'analysis_data', 'ui');
const GUIDELINES = 'scripts/ui/web-design-guidelines/command.md';
const FONT_HOSTS = ['fonts.googleapis.com', 'fonts.gstatic.com'];
const API_PREFIXES = ['/ui/', '/auth/', '/portfolio', '/history/', '/delivery/', '/discovery/',
                      '/analyse', '/ws/', '/ops/', '/scheduler', '/analytics', '/prompts', '/health'];
const DEMO_OWNER = { user_id: 'primary', email: 'owner@example.test', display_name: 'Demo Owner', role: 'owner' };
const TOKEN = 'demo-session';

export const SIZES = {
  phone: { ...devices['Pixel 7'] },
  pc: { viewport: { width: 1440, height: 900 } },
};

const byText = (text) => (page) => page.getByText(text).first();
/** The chosen inbox tab and a line only its own data holds (demo-api.json). */
const inbox = (tab, line) => [
  (page) => page.locator('.sa-inbox-panel button[aria-pressed="true"]', { hasText: tab }),
  (page) => page.locator('.sa-inbox-panel').getByText(line).first(),
];

/**
 * Each screen: how to reach it (the app's own navigation, window.__auditNav,
 * then a button on it) and what only that screen shows (`ready`, one or a list),
 * all of which must be visible for it to count as drawn; a screen that says it
 * could not load (`.sa-unavailable`) has not. `demo: false` opens the app
 * without `?demo=1`, for screens that demo mode leaves empty; they read
 * demo-api.json. `noData` says what the images cannot show.
 *
 * The inbox's Brief tab has no screen of its own: it is what Today opens on.
 */
export const SCREENS = [
  { id: 'sign-in', signedOut: true, ready: byText('Welcome back') },
  { id: 'today', nav: 'home', ready: [byText('Market pulse · today'), byText('Markets steady; autos lead.')] },
  { id: 'today-month', nav: 'home', click: 'This month', ready: byText('Themes shaping this month') },
  { id: 'today-watchlist', nav: 'home', click: 'Watchlist', ready: byText(/Your watchlist ·/) },
  { id: 'today-trending', nav: 'home', click: 'Trending', ready: (p) => p.getByRole('button', { name: 'Analyze' }).first() },
  { id: 'inbox-digest', nav: 'inbox', click: 'Digest', ready: inbox('Digest', /DEMOMETAL/) },
  { id: 'inbox-weekly', nav: 'inbox', click: 'Weekly', ready: inbox('Weekly', 'A quiet week.') },
  { id: 'inbox-alerts', nav: 'inbox', click: 'Alerts', ready: inbox('Alerts', 'Our view changed.') },
  { id: 'portfolio', nav: 'portfolio', ready: byText('Your holdings') },
  { id: 'record', nav: 'portfolio', demo: false, click: 'The record, on one page',
    ready: [(p) => p.getByRole('heading', { name: 'The record', exact: true }), byText('The book against the Nifty 50')] },
  { id: 'ideas', nav: 'ideas', demo: false, ready: byText('DEMOPARTS') },
  { id: 'settings', nav: 'settings', ready: byText('Appearance') },
  { id: 'ask', nav: 'ask', ready: (p) => p.getByPlaceholder('Ask about a stock or sector…') },
  { id: 'agents', nav: 'agents', ready: byText('Your AI agents') },
  { id: 'analytics', nav: 'analytics', ready: byText('RL Analytics'), noData: 'its charts are empty' },
  { id: 'logs', nav: 'logs', ready: byText('Server Logs'), noData: 'it shows no log line and a refused stream' },
  { id: 'rl-monitor', nav: 'rl-monitor', ready: byText('Reinforcement Learning Monitor') },
];

// -- The demo server -----------------------------------------------------------

const send = (res, status, type, body) => {
  res.writeHead(status, { 'Content-Type': type, 'Cache-Control': 'no-cache' });
  res.end(body);
};
const sendJson = (res, status, body) => send(res, status, 'application/json', JSON.stringify(body));

/** Serve the front end of `root`; an unbuilt page's CDN scripts come from node_modules. */
export async function startDemoServer(root = FRONTEND) {
  const base = path.resolve(root);
  const local = new Set(CDN_FILES.map(([, rel]) => rel));
  const answers = JSON.parse(readFileSync(path.join(REPO, 'scripts', 'ui', 'demo-api.json'), 'utf8'));
  const server = createServer((req, res) => {
    const { pathname } = new URL(req.url, 'http://demo');
    const name = decodeURIComponent(pathname.slice(1)) || 'index.html';
    if (name.startsWith('_cdn/') && local.has(name.slice(5))) {
      return send(res, 200, 'text/javascript', readFileSync(path.join(REPO, 'node_modules', name.slice(5))));
    }
    if (pathname === '/auth/me') return sendJson(res, 200, { user: DEMO_OWNER });
    if (answers[pathname]) return sendJson(res, 200, answers[pathname]);
    if (pathname === '/portfolio/record') {
      return send(res, 200, 'application/json',
                  readFileSync(path.join(REPO, 'tests', 'frontend', 'fixtures', 'record_page.json')));
    }
    const file = path.resolve(base, name);
    if (file.startsWith(base + path.sep) && existsSync(file) && statSync(file).isFile()) {
      let body = readFileSync(file);
      if (name === 'index.html') {
        body = body.toString('utf8').replace(/https:\/\/(?:unpkg\.com|cdn\.jsdelivr\.net)\/[^"']+/g, (url) => {
          const hit = CDN_FILES.find(([pattern]) => pattern.test(url));
          return hit ? `/_cdn/${hit[1]}` : url;
        });
      }
      return send(res, 200, CONTENT_TYPES[path.extname(file)] || 'application/octet-stream', body);
    }
    if (API_PREFIXES.some((p) => pathname.startsWith(p))) return sendJson(res, 503, { detail: 'no demo data' });
    return send(res, 404, 'text/plain', 'not found');
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  return {
    url: `http://127.0.0.1:${server.address().port}/`,
    close: () => new Promise((resolve) => { server.closeAllConnections(); server.close(resolve); }),
  };
}

/** Chromium resolves no host but the demo server and, online, the font hosts. */
const browserArgs = (offline) => [
  '--host-resolver-rules=' + ['MAP * ~NOTFOUND', 'EXCLUDE 127.0.0.1',
                              ...(offline ? [] : FONT_HOSTS.map((h) => `EXCLUDE ${h}`))].join(', '),
];

// -- Screenshots and axe -------------------------------------------------------

async function settle(page) {
  await page.waitForLoadState('networkidle', { timeout: 8000 }).catch(() => {});
  await page.evaluate(() => document.fonts.ready.then(() => true)).catch(() => {});
  await page.waitForTimeout(400);
}

/** A page on the app, signed in unless `screen` is the sign-in screen, its errors kept. */
async function openPage(context, url, screen, timeout) {
  const page = await context.newPage();
  page.saErrors = [];
  page.on('pageerror', (e) => page.saErrors.push(String(e.message || e)));
  page.on('dialog', (d) => d.dismiss());
  page.saDemo = screen.demo !== false;
  await page.goto(page.saDemo ? `${url}?demo=1` : url, { waitUntil: 'load', timeout: 60000 });
  if (!screen.signedOut) {
    // The owner's operator code arrives after /auth/me (PR-040).
    await page.waitForFunction(() => window.__auditNav && window.saUser
      && ['ready', 'failed'].includes(window.saOperatorState), null, { timeout }).catch(() => {});
  }
  return page;
}

/** The image of the whole page, with the fixed bars where a reader expects them. */
async function capture(page, file) {
  const view = page.viewportSize();
  const height = await page.evaluate(() => document.documentElement.scrollHeight);
  // A full-page image of a short viewport draws the bottom bar across the middle. A part sized
  // by the window's height grows with it, so the bar can end a little above the image's end.
  if (height > view.height) await page.setViewportSize({ width: view.width, height });
  await page.screenshot({ path: file, fullPage: true });
  if (height > view.height) await page.setViewportSize(view);
}

/** Reach one screen on `page`, judge it, check it and take its image. */
async function shootScreen(page, screen, file, { timeout }) {
  const result = { failure: null, overflow: 0, axe: [] };
  const failedFile = file.replace(/\.png$/, '-FAILED.png');
  const fail = (e) => { result.failure = result.failure || String(e.message).split('\n')[0]; };
  try {
    if (!screen.signedOut) {
      await page.evaluate((s) => window.__auditNav(s), screen.nav);
      if (screen.click) await page.getByRole('button', { name: screen.click }).first().click({ timeout });
    }
    for (const ready of [screen.ready].flat()) await ready(page).waitFor({ state: 'visible', timeout });
    await settle(page);
    if (await page.getByText('This operator screen could not load').count()) {
      throw new Error('the operator screen could not load');
    }
    const unavailable = page.locator('.sa-unavailable:visible');
    if (await unavailable.count()) {
      throw new Error(`shows it could not load: ${(await unavailable.first().innerText()).split('\n')[0]}`);
    }
  } catch (e) {
    fail(e);
  }
  if (page.saErrors.length) result.failure = `page error: ${page.saErrors[0].split('\n')[0]}`;
  try {
    if (!result.failure) {
      // The window's width as laid out: a phone's innerWidth grows with content that is too wide.
      result.overflow = await page.evaluate(() => Math.max(0,
        document.documentElement.scrollWidth - document.documentElement.clientWidth));
      if (!await page.evaluate(() => Boolean(window.axe))) await page.addScriptTag({ content: axe.source });
      result.axe = await page.evaluate(async () => (await window.axe.run(document, {
        runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] },
        resultTypes: ['violations'],
      })).violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.length,
                                   first: String(v.nodes[0]?.target?.[0] || '') })));
    }
  } catch (e) {
    fail(e);
  }
  try { await capture(page, result.failure ? failedFile : file); } catch (e) { fail(e); }
  return result;
}

/** The app draws its sample chart with Math.random: the same numbers every run, so runs compare. */
const steadyRandom = (context) => context.addInitScript(() => {
  let seed = 20261224;
  Math.random = () => { seed = (seed * 48271) % 2147483647; return seed / 2147483647; };
});

export async function shootScreens(url, out, { sizes, screens, offline, timeout = 20000 }) {
  const results = [];
  const browser = await chromium.launch({ args: browserArgs(offline) });
  try {
    for (const size of sizes) {
      for (const signedOut of [true, false]) {
        const group = screens.filter((s) => Boolean(s.signedOut) === signedOut);
        if (!group.length) continue;
        const context = await browser.newContext({ ...SIZES[size], serviceWorkers: 'block', timezoneId: 'Asia/Kolkata' });
        await stopAnimations(context);
        await steadyRandom(context);
        if (!signedOut) await context.addInitScript((t) => localStorage.setItem('sa_auth_token', t), TOKEN);
        // One load serves many screens; after a failure, a click, the chat
        // overlay or for the other data mode the next starts from a fresh one,
        // so no chosen tab or open view carries over.
        let page = null;
        for (const screen of group) {
          const file = path.join(out, `${screen.id}-${size}.png`);
          for (const old of [file, file.replace(/\.png$/, '-FAILED.png')]) rmSync(old, { force: true });
          let result;
          try {
            if (page && page.saDemo !== (screen.demo !== false)) { await page.close(); page = null; }
            page = page || await openPage(context, url, screen, timeout);
            result = await shootScreen(page, screen, file, { timeout });
          } catch (e) {
            result = { failure: String(e.message).split('\n')[0], overflow: 0, axe: [] };
          }
          results.push({ screen: screen.id, size, ...result });
          if (page && (result.failure || screen.click || screen.nav === 'ask')) {
            await page.close();
            page = null;
          }
        }
        await context.close();
      }
    }
  } finally {
    await browser.close();
  }
  return results;
}

// -- Lighthouse ----------------------------------------------------------------

const freePort = () => new Promise((resolve, reject) => {
  const s = netServer().once('error', reject);
  s.listen(0, '127.0.0.1', () => { const { port } = s.address(); s.close(() => resolve(port)); });
});

/**
 * Lighthouse on the two pages a load reaches (sign-in, and Today when signed
 * in), on a phone and a PC. Other screens have no address of their own.
 */
export async function lighthouseScores(url, { offline, pages = ['sign-in', 'today'], forms = ['mobile', 'desktop'] }) {
  const { default: lighthouse, desktopConfig } = await import('lighthouse');
  const port = await freePort();
  const profile = mkdtempSync(path.join(os.tmpdir(), 'ui-lighthouse-'));
  const context = await chromium.launchPersistentContext(profile,
    { args: [`--remote-debugging-port=${port}`, ...browserArgs(offline)] });
  const scores = {};
  try {
    const page = context.pages()[0] || await context.newPage();
    await page.goto(url, { waitUntil: 'load', timeout: 60000 });
    for (const name of pages) {
      await page.evaluate(([signedIn, t]) => (signedIn ? localStorage.setItem('sa_auth_token', t)
        : localStorage.removeItem('sa_auth_token')), [name !== 'sign-in', TOKEN]);
      // Leave the app, so its own requests do not run beside the measured load.
      await page.goto('about:blank');
      for (const form of forms) {
        const run = await lighthouse(`${url}?demo=1`, {
          port, output: 'json', logLevel: 'silent', disableStorageReset: true,
          onlyCategories: ['performance', 'accessibility', 'best-practices'],
        }, form === 'desktop' ? desktopConfig : undefined);
        if (!run || run.lhr.runtimeError) {
          throw new Error(`Lighthouse ${name}/${form}: ${run?.lhr.runtimeError?.message || 'no result'}`);
        }
        scores[`${name}/${form}`] = Object.fromEntries(Object.entries(run.lhr.categories).map(([key, c]) => {
          if (c.score === null) throw new Error(`Lighthouse ${name}/${form}: no ${key} score`);
          return [key, Math.round(c.score * 100)];
        }));
      }
      await page.goto(url, { waitUntil: 'load', timeout: 60000 });
    }
  } finally {
    await context.close();
    rmSync(profile, { recursive: true, force: true });
  }
  return scores;
}

// -- The deployed app, as an installed phone opens it (FIX-062) -----------------

/** Ask the page again if it reopens itself mid-question: the service worker does, on a new version. */
async function acrossReopen(ask, tries = 3) {
  for (let i = 1; ; i += 1) {
    try { return await ask(); } catch (e) {
      if (i >= tries || !/context was destroyed|navigat/i.test(String(e.message))) throw e;
    }
  }
}

/** Wait until the phone holds the app's files of `version`; one still on the old worker does not. */
async function holds(page, version, timeout) {
  const end = Date.now() + timeout;
  for (;;) {
    const held = await acrossReopen(() => page.evaluate(async () => {
      const names = [];
      for (const name of await caches.keys()) {
        if (name.startsWith('sa-shell-') && (await (await caches.open(name)).keys()).length) names.push(name.slice(9));
      }
      return names;
    }));
    if (held.includes(version)) return;
    if (Date.now() > end) {
      throw new Error(`the app serves ${version}, the phone still holds ${held.join(', ') || 'no version'}`);
    }
    await page.waitForTimeout(500);
  }
}

/**
 * Open the deployed app twice with a phone profile that is kept between runs, so
 * the service worker and its cache are the ones an installed phone would still
 * hold from before the deploy. By the second open the phone must hold the files
 * of the version the app serves. It checks that version's name and that its
 * cache holds files, not that each file is the new one (app_update.test.mjs
 * covers that in CI). Signed out: it reads the app, nothing else.
 */
export async function liveCheck(url, out,
                                { profile = path.join(OUT_ROOT, 'phone-profile'), timeout = 45000, offline = false } = {}) {
  mkdirSync(out, { recursive: true });
  mkdirSync(profile, { recursive: true });
  // offline is for a test on 127.0.0.1: no other host, the web fonts included, is resolved.
  const context = await chromium.launchPersistentContext(profile,
    { ...SIZES.phone, timezoneId: 'Asia/Kolkata', args: offline ? browserArgs(true) : [] });
  const failures = [];
  let liveVersion = null;
  try {
    for (const open of ['first open', 'second open']) {
      const page = await context.newPage();
      const errors = [];
      page.on('pageerror', (e) => errors.push(String(e.message || e)));
      try {
        const response = await page.goto(url, { waitUntil: 'load', timeout: 60000 });
        if (response && !response.ok()) throw new Error(`HTTP ${response.status()}`);
        await page.getByText('Welcome back').first().waitFor({ state: 'visible', timeout });
        await acrossReopen(() => page.evaluate((ms) => Promise.race([navigator.serviceWorker.ready.then(() => true),
          new Promise((_, no) => setTimeout(() => no(new Error('no active service worker')), ms))]), timeout));
        liveVersion = await acrossReopen(() => page.evaluate(async () => ((await (await fetch('/sw.js')).text())
          .match(/VERSION = '([^']+)'/) || [])[1] || null));
        if (!liveVersion) throw new Error('the version in /sw.js could not be read');
        if (open === 'second open') await holds(page, liveVersion, timeout);
        await settle(page);
      } catch (e) {
        failures.push(`${open}: ${String(e.message).split('\n')[0]}`);
      }
      if (errors.length) failures.push(`${open}: page error: ${errors[0].split('\n')[0]}`);
      await page.screenshot({ path: path.join(out, `live-${open.split(' ')[0]}-phone.png`) }).catch(() => {});
      await page.close();
    }
  } finally {
    await context.close();
  }
  return { failures, liveVersion };
}

// -- The box, the report, the comparison --------------------------------------

/** Why a browser must not be started now, or null. */
export function boxBusy(processes, tasks) {
  if (/pytest -p tests\.guard_plugin/.test(processes)) return 'a test suite is running';
  if (/(chrome-headless-shell|headless_shell|chrome-linux(64)?\/chrome)(\s|$)/m.test(processes)) {
    return 'another browser is open';
  }
  if (tasks > 500) return `the box already runs ${tasks} tasks`;
  return null;
}

function busyNow() {
  let processes;
  try {
    processes = execFileSync('ps', ['-eo', 'args'], { encoding: 'utf8', maxBuffer: 16 << 20 });
  } catch {
    return 'the process list cannot be read, so a running suite cannot be ruled out (--force skips this)';
  }
  let tasks = 0;
  try { tasks = Number(readFileSync('/sys/fs/cgroup/pids.current', 'utf8')); } catch { /* not a cgroup box */ }
  return boxBusy(processes, tasks);
}

const delta = (a, b) => (a === null || b === null || a === undefined || b === undefined
  ? `${a ?? '—'} → ${b ?? '—'}` : `${a} → ${b}${a === b ? '' : ` (${b > a ? '+' : ''}${b - a})`}`);

/** Failing elements per screen, size and rule, of the screens that drew. */
function axeNodes(screens) {
  return new Map(screens.filter((r) => !r.failure)
    .map((r) => [`${r.screen}/${r.size}`, new Map(r.axe.map((v) => [v.id, v.nodes]))]));
}

/** Lines saying what moved between two runs' scores.json. */
export function compareScores(before, after) {
  const lines = [];
  for (const [page, scores] of Object.entries(after.lighthouse || {})) {
    for (const [category, score] of Object.entries(scores)) {
      lines.push(`Lighthouse ${page} ${category}: ${delta(before.lighthouse?.[page]?.[category], score)}`);
    }
  }
  const was = axeNodes(before.screens || []);
  for (const [key, now] of axeNodes(after.screens || [])) {
    const old = was.get(key);
    if (!old) { lines.push(`axe ${key}: not in the earlier run`); continue; }
    for (const rule of [...new Set([...old.keys(), ...now.keys()])].sort()) {
      const [a, b] = [old.get(rule) || 0, now.get(rule) || 0];
      if (a !== b) lines.push(`axe ${key} ${rule}: ${delta(a, b)}`);
    }
  }
  return lines;
}

export function report(result, comparedWith, lighthouseError = null) {
  const lines = ['# UI check', ''];
  const failed = result.screens.filter((r) => r.failure);
  lines.push(`Screens drawn: ${result.screens.length - failed.length} of ${result.screens.length}.`);
  for (const r of failed) lines.push(`- **FAILED** ${r.screen} (${r.size}): ${r.failure}`);
  const drew = result.screens.length > failed.length;
  const unchecked = 'Not checked: no screen drew.';
  for (const s of SCREENS.filter((s) => s.noData && result.screens.some((r) => r.screen === s.id))) {
    lines.push(`- ${s.id} is drawn without data: ${s.noData}.`);
  }
  const wide = result.screens.filter((r) => r.overflow > 0);
  lines.push('', '## Sideways scroll', '');
  lines.push(...(wide.length ? wide.map((r) => `- ${r.screen} (${r.size}): ${r.overflow} px too wide`)
    : [drew ? 'None.' : unchecked]));
  lines.push('', '## Accessibility (axe-core), by rule', '');
  const rules = new Map();
  for (const r of result.screens) {
    for (const v of r.axe) {
      const rule = rules.get(v.id) || { ...v, nodes: 0, where: [] };
      rule.nodes += v.nodes;
      rule.where.push(`${r.screen}/${r.size}`);
      rules.set(v.id, rule);
    }
  }
  lines.push(...([...rules.values()].sort((a, b) => b.nodes - a.nodes).map((v) =>
    `- \`${v.id}\` (${v.impact}) ${v.help}: ${v.nodes} elements on ${v.where.length} screens, `
    + `first \`${v.first}\` on ${v.where[0]}`)));
  if (!rules.size) lines.push(drew ? 'No violations.' : unchecked);
  lines.push('', '## Lighthouse (0 to 100; simulated throttling, so performance moves a few points run to run)', '');
  lines.push(...Object.entries(result.lighthouse || {}).map(([page, s]) =>
    `- ${page}: ${Object.entries(s).map(([k, v]) => `${k} ${v ?? '—'}`).join(', ')}`));
  if (!result.lighthouse) lines.push(lighthouseError ? `**FAILED** ${lighthouseError}` : 'Not run.');
  if (comparedWith) lines.push('', `## Against ${comparedWith.dir}`, '', ...comparedWith.lines.map((l) => `- ${l}`));
  lines.push('', '## What the reviewer does', '',
             `Read every image, then check the changed screens' code against \`${GUIDELINES}\`.`, '');
  return lines.join('\n');
}

const stamp = () => new Date(Date.now() + 330 * 60000).toISOString().slice(0, 19).replace(/[-:]/g, '').replace('T', '-');

/**
 * The newest earlier run under `root` to compare with: every screen drew,
 * Lighthouse ran, and it holds each screen and size of this run.
 */
export function lastRun(root, current, screens = []) {
  if (!existsSync(root)) return null;
  return readdirSync(root).filter((d) => /^\d{8}-\d{6}$/.test(d)).sort().reverse()
    .map((d) => path.join(root, d))
    .find((d) => {
      if (d === path.resolve(current) || !existsSync(path.join(d, 'scores.json'))) return false;
      let run;
      try { run = JSON.parse(readFileSync(path.join(d, 'scores.json'), 'utf8')); } catch { return false; }
      const held = new Set(run.screens.map((r) => `${r.screen}/${r.size}`));
      return Boolean(run.lighthouse) && run.screens.every((r) => !r.failure)
        && screens.every((r) => held.has(`${r.screen}/${r.size}`));
    }) || null;
}

// -- Command line --------------------------------------------------------------

function parse(argv) {
  const opts = { sizes: ['phone', 'pc'], screens: SCREENS, lighthouse: true, offline: false, force: false };
  const value = (i) => {
    if (i >= argv.length || argv[i].startsWith('--')) throw new Error(`${argv[i - 1]} needs a value`);
    return argv[i];
  };
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === '--out') opts.out = path.resolve(value(++i));
    else if (a === '--before') opts.before = path.resolve(value(++i));
    else if (a === '--sizes') {
      opts.sizes = value(++i).split(',');
      const bad = opts.sizes.filter((s) => !SIZES[s]);
      if (bad.length) throw new Error(`unknown size: ${bad.join(', ')}`);
    } else if (a === '--screens') {
      const ids = value(++i).split(',');
      const bad = ids.filter((id) => !SCREENS.some((s) => s.id === id));
      if (bad.length) throw new Error(`unknown screen: ${bad.join(', ')}`);
      opts.screens = SCREENS.filter((s) => ids.includes(s.id));
    } else if (a === '--no-lighthouse') opts.lighthouse = false;
    else if (a === '--offline') opts.offline = true;
    else if (a === '--force') opts.force = true;
    else if (a === '--live') opts.live = argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[++i] : LIVE_URL;
    else throw new Error(`unknown option: ${a}`);
  }
  if (opts.before && !existsSync(path.join(opts.before, 'scores.json'))) {
    throw new Error(`no scores.json in ${opts.before}`);
  }
  return opts;
}

async function main(argv) {
  let opts;
  try { opts = parse(argv); } catch (e) { console.error(e.message); return 2; }
  const busy = opts.force ? null : busyNow();
  if (busy) { console.error(`Not started: ${busy}. One browser at a time on this box; try again later.`); return 3; }
  const out = opts.out || path.join(OUT_ROOT, opts.live ? `live-${stamp()}` : stamp());
  mkdirSync(out, { recursive: true });

  if (opts.live) {
    const { failures, liveVersion } = await liveCheck(opts.live, out);
    const local = (readFileSync(path.join(FRONTEND, 'sw.js'), 'utf8').match(/VERSION = '([^']+)'/) || [])[1];
    console.log(`Live app: service worker ${liveVersion ?? 'unread'} (this checkout: ${local}). Images: ${out}`);
    for (const f of failures) console.error(`FAILED live ${f}`);
    return failures.length ? 1 : 0;
  }

  const server = await startDemoServer();
  const result = { screens: [], lighthouse: null };
  let lighthouseError = null;
  try {
    result.screens = await shootScreens(server.url, out, opts);
    if (opts.lighthouse) {
      try { result.lighthouse = await lighthouseScores(server.url, opts); }
      catch (e) { lighthouseError = String(e.message).split('\n')[0]; }
    }
  } finally {
    await server.close();
  }
  writeFileSync(path.join(out, 'scores.json'), JSON.stringify(result, null, 1));
  const before = opts.before || (opts.out ? null : lastRun(OUT_ROOT, out, result.screens));
  const compared = before && {
    dir: before,
    lines: compareScores(JSON.parse(readFileSync(path.join(before, 'scores.json'), 'utf8')), result),
  };
  writeFileSync(path.join(out, 'REPORT.md'), report(result, compared, lighthouseError));
  const failed = result.screens.filter((r) => r.failure);
  console.log(`${result.screens.length - failed.length} of ${result.screens.length} screens drawn. Images and REPORT.md: ${out}`);
  for (const r of failed) console.error(`FAILED ${r.screen} (${r.size}): ${r.failure}`);
  if (lighthouseError) console.error(`FAILED ${lighthouseError}`);
  return failed.length || lighthouseError ? 1 : 0;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  process.exitCode = await main(process.argv.slice(2));
}
