/**
 * SA-028 step 1: the compiled client in a real browser, and a returning visitor.
 *
 *   node --test tests/frontend/client_build.test.mjs
 *
 * A small server stands in for the app's: the files of one folder, the built ones or the source
 * ones (the app as it was, compiled in the browser), and every request written down. One browser
 * profile is kept across a "deploy", so the service worker and its cache are the ones a phone
 * would still hold.
 */
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { cpSync, existsSync, mkdtempSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { chromium } from 'playwright';
import { startDemoServer } from '../../scripts/ui/screens.mjs';
import { buildClient } from '../../scripts/frontend/build.mjs';
import { CDN_FILES, CONTENT_TYPES, REPO } from './chat_harness.mjs';

const SOURCE = path.join(REPO, 'src', 'frontend', 'prototypes');
const OLD_SW = path.join(REPO, 'tests', 'frontend', 'fixtures', 'sw-v25.js');
const OWNER = { user_id: 'primary', email: 'owner@example.test', display_name: 'Demo Owner', role: 'owner' };

let tmp;
before(() => { tmp = mkdtempSync(path.join(os.tmpdir(), 'sa028-')); });
after(() => rmSync(tmp, { recursive: true, force: true }));

async function build(name, edit) {
  const src = path.join(tmp, `${name}-src`);
  cpSync(SOURCE, src, { recursive: true });
  if (edit) edit(src);
  const out = path.join(tmp, `${name}-dist`);
  return { dir: out, ...(await buildClient({ src, out })) };
}

/** The source app as it was: its worker the one in production, its libraries from two other hosts. */
function sourceAsItWas() {
  const dir = path.join(tmp, 'as-it-was');
  cpSync(SOURCE, dir, { recursive: true });
  cpSync(OLD_SW, path.join(dir, 'sw.js'));
  return dir;
}

async function app(t, dir) {
  const site = { dir, down: false, broken: null, oldImage: false, tries: 300, asked: [] };
  const server = createServer((req, res) => {
    const { pathname } = new URL(req.url, 'http://x');
    site.asked.push(pathname);
    if (site.down) return req.socket.destroy();
    const answer = (status, type, body, headers = {}) => {
      res.writeHead(status, { 'Content-Type': type, 'Cache-Control': 'no-cache', ...headers });
      res.end(body);
    };
    if (site.broken && site.broken.test(pathname)) return answer(500, 'text/plain', 'broken');
    if (pathname === '/auth/me') return answer(200, 'application/json', JSON.stringify({ user: OWNER }));
    const name = decodeURIComponent(pathname.slice(1)) || 'index.html';
    if (name.startsWith('_cdn/')) {
      return answer(200, 'text/javascript', readFileSync(path.join(REPO, 'node_modules', name.slice(5))));
    }
    // The image before SA-028: a name it does not know is answered with its page, status 200.
    if (site.oldImage && name.startsWith('assets/')) return answer(200, 'text/html', '<!doctype html><p>the page</p>');
    const file = path.join(site.dir, name);
    if (!name.includes('..') && existsSync(file) && statSync(file).isFile()) {
      let body = readFileSync(file);
      if (name === 'index.html') {
        body = body.toString().replace(/https:\/\/(?:unpkg\.com|cdn\.jsdelivr\.net)\/[^"']+/g, (url) => {
          const hit = CDN_FILES.find(([pattern]) => pattern.test(url));
          return hit ? `/_cdn/${hit[1]}` : url;
        });
      }
      return answer(200, CONTENT_TYPES[path.extname(file)] || 'application/octet-stream', body,
                    name.startsWith('assets/') ? { 'Cache-Control': 'public, max-age=31536000, immutable' } : {});
    }
    if (name.startsWith('assets/')) return answer(404, 'text/plain', 'not found');
    return answer(503, 'application/json', '{}');
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const origin = `http://127.0.0.1:${server.address().port}`;
  const profile = mkdtempSync(path.join(tmp, 'profile-'));
  t.after(() => { server.closeAllConnections(); server.close(); });
  // One open of the installed app: start the browser, open Settings, read, close. `until` names
  // the version whose cache alone the phone should end up holding: the browser asks for a new
  // worker a little after the page has opened.
  site.open = async (until) => {
    const context = await chromium.launchPersistentContext(profile,
      { viewport: { width: 412, height: 915 }, args: ['--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'] });
    const outside = [];
    try {
      await context.addInitScript(() => localStorage.setItem('sa_auth_token', 'demo'));
      context.on('request', (r) => { if (!r.url().startsWith(origin)) outside.push(r.url()); });
      const page = await context.newPage();
      const errors = [];
      page.on('pageerror', (e) => errors.push(String(e)));
      site.asked.length = 0;
      await page.goto(`${origin}/?demo=1`);
      // A new version opens the app again by itself: wait until no worker is on its way in and
      // the page draws, twice over, then read.
      for (let i = 0, quiet = 0; i < site.tries && quiet < 10; i += 1) {
        const settled = await page.evaluate(async (version) => {
          const reg = await navigator.serviceWorker.ready;
          const shells = (await caches.keys()).filter((k) => k.startsWith('sa-shell-'));
          return !!window.__auditNav && ['ready', 'failed'].includes(window.saOperatorState)
            && !reg.installing && !reg.waiting && reg.active.state === 'activated'
            && (!version || shells.join() === `sa-shell-${version}`);
        }, until).catch(() => false);                       // a reopened page loses the question
        quiet = settled ? quiet + 1 : 0;
        await page.waitForTimeout(100);
      }
      await page.evaluate(() => window.__auditNav('settings'));
      await page.getByText('Appearance').first().waitFor({ timeout: 10000 });
      const seen = await page.evaluate(async () => ({
        text: document.body.innerText,
        operator: window.saOperatorState,
        babel: typeof window.Babel,
        scripts: [...document.querySelectorAll('script[src]')].map((s) => new URL(s.src).pathname),
        caches: (await caches.keys()).sort(),
        held: (await Promise.all((await caches.keys()).map(async (k) =>
          (await (await caches.open(k)).keys()).map((r) => new URL(r.url).pathname)))).flat(),
      }));
      return { ...seen, errors, outside, asked: [...site.asked] };
    } finally { await context.close(); }
  };
  return site;
}

// The compiled screens start long before the browser-compiled ones did, so a slow sample-data file
// can now arrive after them. It is read once, when a screen is first drawn: the page waits for it.
test('in demo mode the screens wait for the sample data, however late it comes', async () => {
  const built = await build('late');
  const server = await startDemoServer(built.dir);
  const browser = await chromium.launch();
  try {
    const context = await browser.newContext({ serviceWorkers: 'block' });
    await context.addInitScript(() => localStorage.setItem('sa_auth_token', 'demo'));
    await context.route(`**${built.assets['demo-fixtures.js']}`, async (route) => {
      await new Promise((r) => setTimeout(r, 1500));
      await route.continue();
    });
    const page = await context.newPage();
    await page.goto(`${server.url}?demo=1`);
    await page.getByText('Market pulse · today').waitFor({ timeout: 10000 });
    await page.waitForTimeout(500);
    const box = await page.locator('.sa-nifty-box').innerText();
    assert.match(box, /24,850/, box);
  } finally {
    await browser.close();
    await server.close();
  }
});

const code = (paths) => paths.filter((p) => /\.(jsx?|mjs)$/.test(p) && p !== '/sw.js');

test('the built app draws, and asks no other host for its code', async (t) => {
  const built = await build('plain');
  const site = await app(t, built.dir);
  const seen = await site.open();
  assert.deepEqual(seen.errors, []);
  assert.equal(seen.babel, 'undefined');
  assert.equal(seen.operator, 'ready', 'the owner\'s screens load without Babel');
  assert.deepEqual(seen.outside.filter((u) => !/^https:\/\/fonts\.(googleapis|gstatic)\.com\//.test(u)), []);
  assert.deepEqual(code(seen.asked).filter((p) => !p.startsWith('/assets/')), []);
});

test('a returning visitor gets the compiled app on the first open, and keeps it without a network', async (t) => {
  const built = await build('return');
  const site = await app(t, sourceAsItWas());
  await site.open();
  const old = await site.open();
  assert.equal(old.babel, 'object', 'the app as it was compiles in the browser');
  assert.ok(old.caches.includes('sa-shell-v25'), old.caches.join(' '));
  site.dir = built.dir;                                                 // the deploy
  const seen = await site.open(built.version);
  assert.deepEqual(seen.errors, []);
  assert.equal(seen.babel, 'undefined');
  assert.ok(seen.scripts.every((p) => p.startsWith('/assets/')), seen.scripts.join(' '));
  assert.deepEqual(seen.caches.filter((k) => k.startsWith('sa-shell-')), [`sa-shell-${built.version}`]);
  assert.deepEqual(seen.held.filter((p) => p.endsWith('.jsx')), [], 'nothing of the old app is kept');
  site.down = true;
  const offline = await site.open();
  assert.deepEqual(offline.errors, []);
  assert.equal(offline.babel, 'undefined');
  assert.match(offline.text, /Appearance/i);
});

const reword = (to) => (src) => {
  const file = path.join(src, 'settings.jsx');
  const before = readFileSync(file, 'utf8');
  assert.ok(before.includes('Appearance'));
  writeFileSync(file, before.replace(/Appearance/g, `Appearance ${to}`));
};

test('the next deploy of a built app shows at once; page and files are of one version', async (t) => {
  const one = await build('one', reword('one'));
  const two = await build('two', reword('two'));
  assert.notEqual(one.version, two.version, 'the worker changes with any file, VERSION raised or not');
  const site = await app(t, one.dir);
  await site.open();
  assert.match((await site.open()).text, /Appearance one/i);
  site.dir = two.dir;
  const seen = await site.open(two.version);
  assert.match(seen.text, /Appearance two/i);
  assert.deepEqual(seen.caches.filter((k) => k.startsWith('sa-shell-')), [`sa-shell-${two.version}`]);
  assert.deepEqual(seen.held.filter((p) => p === one.assets['settings.jsx']), []);
  site.down = true;
  assert.match((await site.open()).text, /Appearance two/i);
});

test('a deploy whose files do not all arrive leaves the last whole version for offline', async (t) => {
  const one = await build('whole', reword('one'));
  const two = await build('torn', reword('two'));
  const site = await app(t, one.dir);
  await site.open();
  await site.open();
  site.dir = two.dir;
  site.broken = new RegExp(`^${two.assets['settings.jsx']}$`);
  await site.open().catch(() => {});                                    // the new page cannot draw Settings
  site.down = true;
  const offline = await site.open();
  assert.deepEqual(offline.errors, []);
  assert.match(offline.text, /Appearance one/i);
});

// The review's R1: during a deploy the new page can come from the new image and its files from the
// old one, which answers their names with a page. That page must not be kept as a script.
for (const [who, start] of [['the app as it was', sourceAsItWas], ['a compiled app', null]]) {
  test(`a page answered in a script's place does not stay: a phone that held ${who}`, async (t) => {
    const name = start ? 'mixed-source' : 'mixed-built';
    const next = await build(name, reword('two'));
    const site = await app(t, start ? start() : (await build(`${name}-one`, reword('one'))).dir);
    await site.open();
    await site.open();
    site.dir = next.dir;
    site.oldImage = true;
    site.tries = 50;
    await site.open().catch(() => {});                                  // blank, or the old app
    site.oldImage = false;
    site.tries = 300;
    const seen = await site.open();
    assert.deepEqual(seen.errors, []);
    assert.match(seen.text, /Appearance two/i);
  });
}

// How to go back: the previous image serves the source files and its own worker again.
test('going back to the app as it was takes a phone off the compiled one', async (t) => {
  const built = await build('back');
  const site = await app(t, built.dir);
  await site.open();
  await site.open();
  site.dir = sourceAsItWas();
  await site.open('v25');                                              // the old worker installs
  const seen = await site.open('v25');
  assert.deepEqual(seen.errors, []);
  assert.equal(seen.babel, 'object');
  assert.deepEqual(seen.caches.filter((k) => k.startsWith('sa-shell-')), ['sa-shell-v25']);
  assert.deepEqual(seen.held.filter((p) => p.startsWith('/assets/')), []);
});
