// FIX-062: a deploy must reach a phone that already has the app, on the first open.
//
// The owner's phone kept the old Portfolio screen through fresh opens (10 Dec 2026). The server sent
// no Cache-Control, so the browser kept a file for a tenth of its age, and the new service worker
// refilled its cache from those copies. Each test here installs one version, deploys the next to the
// same address, and opens the app again in the same browser profile. Only the service workers are
// the real files; the app's other files are stand-ins that say which version they are.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import http from 'node:http';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const SW = readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)),
  '../../src/frontend/prototypes/sw.js'), 'utf8');
// The worker phones ran before FIX-062, as it was served (a frozen copy of v19).
const OLD_SW = readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)),
  'fixtures/sw-v19.js'), 'utf8');
const PAGE = (v) => `<!doctype html><title>app</title><meta name="page" content="${v}">
  <script src="/portfolio.jsx"></script><script>
  fetch('/auth/me').catch(() => {});
  window.addEventListener('load', () => navigator.serviceWorker.register('/sw.js'));</script>`;

async function phone(t) {
  const site = { version: 'one', sw: SW, down: false, error: 0, slow: 0, asked: [],
    fixed: false, unchanged: 0 };
  const server = http.createServer(async (req, res) => {
    const file = req.url.split('?')[0];
    site.asked.push(file);
    if (site.down) return req.socket.destroy();
    if (site.error) return res.writeHead(site.error).end('Application failed to respond');
    if (site.slow && file === '/portfolio.jsx') await new Promise((r) => setTimeout(r, site.slow));
    const isPage = file === '/' || file === '/index.html';
    const body = file === '/sw.js' ? site.sw : isPage ? PAGE(site.version)
      : file === '/auth/me' ? '{"email":"someone"}' : `window.SHOWN = '${site.version}';`;
    const type = isPage ? 'text/html' : 'application/javascript';
    // `fixed`: as production after the fix, "ask first" and a 304 for an unchanged file. Else as
    // before it: a file two days old and no word on caching, so a browser may keep it for hours.
    if (!site.fixed) {
      res.writeHead(200, { 'Content-Type': type,
        'Last-Modified': new Date(Date.now() - 2 * 86400e3).toUTCString() });
      return res.end(body);
    }
    const etag = `"${createHash('md5').update(body).digest('hex')}"`;
    const headers = { 'Cache-Control': 'no-cache', ETag: etag, Vary: 'Origin' };
    if (req.headers['if-none-match'] === etag) {
      site.unchanged += 1;
      return res.writeHead(304, headers).end();
    }
    res.writeHead(200, { 'Content-Type': type, ...headers });
    res.end(body);
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const profile = mkdtempSync(path.join(os.tmpdir(), 'fix062-'));
  t.after(() => { server.closeAllConnections(); server.close(); rmSync(profile, { recursive: true, force: true }); });
  const origin = `http://127.0.0.1:${server.address().port}`;
  // One open of the installed app: start the browser, open, wait for `until`, read, close.
  site.open = async (until, at = '/') => {
    const ctx = await chromium.launchPersistentContext(profile, { viewport: { width: 412, height: 915 } });
    try {
      const page = await ctx.newPage();
      await page.goto(origin + at);
      const [shown, cache] = until;
      const there = () => page.evaluate(async ([v, k]) => window.SHOWN === v
        && !!navigator.serviceWorker.controller && (await caches.keys()).includes(k), [shown, cache]);
      // A reopened app loses its page mid-question: ask again.
      for (let i = 0; i < 150 && !(await there().catch(() => false)); i++) await page.waitForTimeout(100);
      await page.waitForTimeout(300); // the worker writes its copies after it has answered
      return await page.evaluate(async () => {
        const held = [];
        for (const k of await caches.keys()) for (const r of await (await caches.open(k)).keys()) held.push(new URL(r.url).pathname);
        return { shown: window.SHOWN, page: document.querySelector('meta[name=page]')?.content,
          at: location.pathname + location.search + location.hash, held };
      });
    } finally { await ctx.close(); }
  };
  return site;
}
const VERSION = /const VERSION = '(v\d+)'/.exec(SW)[1];
const SHELL = `sa-shell-${VERSION}`;

test('a phone stuck on the old worker gets the new app on its first open, at the same link', async (t) => {
  const site = await phone(t);
  site.sw = OLD_SW;
  await site.open(['one', 'sa-shell-v19']);
  assert.equal((await site.open(['one', 'sa-runtime-v19'])).shown, 'one');
  Object.assign(site, { version: 'two', sw: SW, fixed: true });
  const seen = await site.open(['two', SHELL], '/?demo=1#/inbox/brief');
  assert.equal(seen.shown, 'two');
  assert.equal(seen.at, `/?demo=1&app=${VERSION}#/inbox/brief`, 'opened again once, the link kept');
  // The next open asks again, is told "unchanged", and still shows the app.
  site.unchanged = 0;
  const again = await site.open(['two', SHELL]);
  assert.deepEqual([again.page, again.shown, again.at], ['two', 'two', '/']);
  assert.ok(site.unchanged > 0, 'unchanged files were answered with a 304');
});

test('a later deploy shows on the first open even when VERSION was not raised', async (t) => {
  const site = await phone(t);
  await site.open(['one', SHELL]);
  await site.open(['one', SHELL]);
  site.version = 'two';
  const seen = await site.open(['two', SHELL]);
  assert.deepEqual([seen.page, seen.shown], ['two', 'two'], 'the page as well as its scripts');
  assert.equal(seen.at, '/', 'no reload when the worker did not change');
});

test('without a network the app still opens, and on a slow one the cached copy is used', async (t) => {
  const site = await phone(t);
  await site.open(['one', SHELL]);
  await site.open(['one', SHELL]);
  Object.assign(site, { version: 'two', slow: 12000 });
  assert.equal((await site.open(['one', SHELL])).shown, 'one', 'after four seconds, not twelve');
  site.down = true;
  assert.match((await site.open(['one', SHELL])).shown, /one|two/);
});

test('without a network the app shows the newest version it has had, page and scripts', async (t) => {
  const site = await phone(t);
  await site.open(['one', SHELL]);
  await site.open(['one', SHELL]);
  site.version = 'two'; // a deploy that did not raise VERSION
  await site.open(['two', SHELL]);
  site.down = true;
  const seen = await site.open(['two', SHELL]);
  assert.deepEqual([seen.page, seen.shown], ['two', 'two']);
});

test('while the server answers an error, as during a deploy, the app opens from its copy', async (t) => {
  const site = await phone(t);
  await site.open(['one', SHELL]);
  await site.open(['one', SHELL]);
  site.error = 502;
  const seen = await site.open(['one', SHELL]);
  assert.deepEqual([seen.page, seen.shown], ['one', 'one']);
});

test('account answers are never kept on the phone (B-179)', async (t) => {
  const site = await phone(t);
  await site.open(['one', SHELL]);
  const seen = await site.open(['one', SHELL]);
  assert.ok(site.asked.includes('/auth/me'));
  assert.ok(seen.held.includes('/portfolio.jsx'));
  assert.ok(!seen.held.some((p) => p.startsWith('/auth/')), seen.held.join(' '));
});
