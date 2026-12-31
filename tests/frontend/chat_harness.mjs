/**
 * Browser harness for the chat Markdown boundary (SA-001).
 *
 * Serves the built client (scripts/frontend/build.mjs, as the image holds it)
 * from a fake origin and mounts the real ChatOverlay (sphere.jsx, compiled)
 * under the built index.html's own <head>, so the same libraries, integrity
 * hashes and chat-markdown.js run as in production; the browser enforces the
 * hashes, so a byte mismatch fails the test instead of passing silently.
 * Every other request is aborted and recorded: no real network.
 *
 * The chat transport is replaced in the page: /ui/chat/stream becomes a
 * ReadableStream that emits the planned SSE token events with a gap between
 * them, so each partial text reaches the sink as its own React render.
 *
 * SA_FRONTEND_ROOT=<dir> points the harness at another copy of the source
 * files, served unbuilt, as the app ran before SA-028 (used to show the
 * fixtures execute on the pre-fix revision). The CDN URLs of such a page are
 * answered from node_modules.
 */
import { chromium } from 'playwright';
import { mkdtempSync, readFileSync, existsSync, rmSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildClient } from '../../scripts/frontend/build.mjs';

export const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
export const SOURCE = path.join(REPO, 'src', 'frontend', 'prototypes');

/** What a user is served: the build of this checkout, made once per test process. */
function built() {
  const tmp = mkdtempSync(path.join(os.tmpdir(), 'sa-client-'));
  process.on('exit', () => rmSync(tmp, { recursive: true, force: true }));
  const dir = path.join(tmp, 'dist');
  return { dir, assets: buildClient({ src: SOURCE, out: dir }).assets };
}
const client = process.env.SA_FRONTEND_ROOT ? { dir: process.env.SA_FRONTEND_ROOT, assets: {} } : built();
export const FRONTEND = client.dir;
/** The name a source file is served under: 'home.jsx' -> 'assets/home.<hash>.js'. */
export const assetOf = (file) => (client.assets[file] ? client.assets[file].slice(1) : file);
/** And back, for a request's path without its leading slash. */
export const sourceOf = (name) => Object.keys(client.assets).find((f) => client.assets[f] === `/${name}`) || name;
/** The tag that runs a source file, as the served page would. */
export const scriptTag = (file) => (client.assets[file] ? `<script src="${client.assets[file]}"></script>`
  : `<script type="text/babel" src="${file}"></script>`);
/** A test's own lines after the screens' files: plain JavaScript, so both pages run it. */
export const inlineTag = (code) => (client.assets['app.jsx'] ? `<script>${code}</script>`
  : `<script type="text/babel">${code}</script>`);
export const ORIGIN = 'http://sa.test';
export const PAGE_URL = `${ORIGIN}/harness.html`;
export const LINK_ORIGIN = 'https://example.test';

// A CDN script URL of an unbuilt page -> node_modules file. Version-agnostic on purpose: the SRI
// hash in index.html, not this table, decides whether the bytes are right.
export const CDN_FILES = [
  [/^https:\/\/unpkg\.com\/react@[^/]+\/umd\/react\.development\.js$/, 'react/umd/react.development.js'],
  [/^https:\/\/unpkg\.com\/react-dom@[^/]+\/umd\/react-dom\.development\.js$/, 'react-dom/umd/react-dom.development.js'],
  [/^https:\/\/unpkg\.com\/@babel\/standalone@[^/]+\/babel\.min\.js$/, '@babel/standalone/babel.min.js'],
  [/^https:\/\/cdn\.jsdelivr\.net\/npm\/marked@[^/]+\/marked\.min\.js$/, 'marked/marked.min.js'],
  [/^https:\/\/cdn\.jsdelivr\.net\/npm\/dompurify@[^/]+\/dist\/purify\.min\.js$/, 'dompurify/dist/purify.min.js'],
];

// The built page's libraries, by the source name the build lists them under.
const LIBRARY_FILES = { 'marked/marked.min.js': 'marked', 'dompurify/dist/purify.min.js': 'dompurify' };

export const CONTENT_TYPES = { '.js': 'text/javascript', '.jsx': 'text/babel', '.css': 'text/css',
                        '.html': 'text/html', '.json': 'application/json' };

// FIX-102: a screen is read once its answers are in, not after a fixed pause. The two app
// files (no_invented_figures, member_screens) paused 0.5 to 0.7 s and then read; on a busy box an
// answer took longer, and one case of 71 failed a full suite on code that had just passed.
//
// To find a case that still reads too early, make every answer late:
//   ANSWER_DELAY_MS=1500 node --test tests/frontend/no_invented_figures.test.mjs
const ANSWER_DELAY_MS = Number(process.env.ANSWER_DELAY_MS || 0);
export async function answerDelay() {
  if (ANSWER_DELAY_MS) await new Promise((resolve) => setTimeout(resolve, ANSWER_DELAY_MS));
}

// Counts, in the page, the requests its scripts are still waiting for, body included.
export async function countRequests(context) {
  await context.addInitScript(() => {
    const realFetch = window.fetch.bind(window);
    window.__asking = 0;
    window.fetch = async (...request) => {
      window.__asking += 1;
      try {
        const response = await realFetch(...request);
        await response.clone().arrayBuffer().catch(() => {});
        return response;
      } finally { window.__asking -= 1; }
    };
  });
}

// Waits until the page waits for no answer and has drawn a few frames since, so what an answer
// started (the next request, the new screen) has begun. Bounded and not itself a check: a case
// that holds an answer back goes on, and an answer that never comes fails what the case reads.
export async function answered(page, timeout = 8000) {
  await page.evaluate(() => { window.__quietFrames = 0; });
  await page.waitForFunction(() => {
    window.__quietFrames = window.__asking ? 0 : window.__quietFrames + 1;
    return window.__quietFrames > 3;
  }, null, { timeout }).catch(() => {});
}

function harnessHtml() {
  const index = readFileSync(path.join(FRONTEND, 'index.html'), 'utf8');
  const head = index.slice(0, index.indexOf('<body>'));
  return head + `<body><div id="root"></div>
${scriptTag('icons.jsx')}
${scriptTag('sphere.jsx')}
${inlineTag("ReactDOM.createRoot(document.getElementById('root')).render(React.createElement(ChatOverlay, { open: true, onClose() {} }));")}
</body></html>`;
}

// Runs in every page before any page script.
function pageInit() {
  window.__xssHits = [];
  window.__xss = (id) => { window.__xssHits.push(String(id)); };
  window.__chatPlan = { tokens: [], gapMs: 20, streamFails: false, reply: '' };
  window.__chatDone = false;

  const originalFetch = window.fetch.bind(window);
  const sse = (obj) => new TextEncoder().encode('data: ' + JSON.stringify(obj) + '\n\n');
  window.fetch = async (input, init) => {
    const url = typeof input === 'string' ? input : ((input && input.url) || '');
    const plan = window.__chatPlan;
    if (url === '/ui/chat/stream') {
      if (plan.streamFails) throw new TypeError('stream unavailable (test)');
      const body = new ReadableStream({
        async start(ctrl) {
          ctrl.enqueue(sse({ event: 'intent', session_id: 's-test', tier: 'active', query: 'q' }));
          for (const text of plan.tokens) {
            await new Promise((r) => setTimeout(r, plan.gapMs));
            ctrl.enqueue(sse({ event: 'token', text }));
          }
          ctrl.enqueue(sse({ event: 'done' }));
          ctrl.close();
          window.__chatDone = true;
        },
      });
      return new Response(body, { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
    }
    if (url === '/ui/chat') {
      window.__chatDone = true;
      return new Response(JSON.stringify({ reply: plan.reply, session_id: 's-test' }),
                          { status: 200, headers: { 'Content-Type': 'application/json' } });
    }
    return originalFetch(input, init);
  };

  // Safety invariants for rendered chat HTML. Deliberately independent of the
  // sanitizer's configuration: they state what must never reach the page.
  const MARKDOWN_TAGS = new Set(['P', 'BR', 'HR', 'STRONG', 'EM', 'DEL', 'CODE', 'PRE',
    'BLOCKQUOTE', 'UL', 'OL', 'LI', 'A', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6',
    'TABLE', 'THEAD', 'TBODY', 'TR', 'TH', 'TD']);
  const PLAIN_ATTRS = new Set(['href', 'title', 'align', 'start', 'target', 'rel']);
  window.__inspect = (root, { allowCursor = false } = {}) => {
    const out = [];
    for (const el of root.querySelectorAll('*')) {
      const tag = el.tagName.toUpperCase();
      const isCursor = allowCursor && tag === 'SPAN' && el.getAttribute('class') === 'chat-cursor';
      if (!MARKDOWN_TAGS.has(tag) && !isCursor) out.push(`element <${tag.toLowerCase()}>`);
      for (const attr of el.attributes) {
        const name = attr.name.toLowerCase();
        if (name.startsWith('on')) out.push(`event attribute ${name}`);
        else if (!PLAIN_ATTRS.has(name) && !(isCursor && name === 'class')) out.push(`attribute ${name}`);
      }
      if (el.hasAttribute('href')) {
        let protocol = null;
        try { protocol = new URL(el.getAttribute('href'), document.baseURI).protocol; } catch (e) {}
        if (protocol !== 'http:' && protocol !== 'https:') out.push(`href protocol ${protocol}`);
        if (tag === 'A') {
          const rel = (el.getAttribute('rel') || '').split(/\s+/);
          if (el.getAttribute('target') !== '_blank') out.push('link target is not _blank');
          if (!rel.includes('noopener') || !rel.includes('noreferrer')) out.push('link rel lacks noopener noreferrer');
        }
      }
    }
    return out;
  };
}

/**
 * Open the harness in a fresh browser context.
 * options.cdn: { [packageName]: 'missing' | 'tampered' } breaks one library.
 * options.missing: source file names to answer with 404.
 */
export async function openChat(browser, options = {}) {
  const context = await browser.newContext({ serviceWorkers: 'block' });
  const blocked = [];
  await context.route('**/*', async (route) => {
    const url = route.request().url();
    if (url === PAGE_URL) {
      return route.fulfill({ status: 200, contentType: 'text/html', body: harnessHtml() });
    }
    if (url.startsWith(ORIGIN + '/')) {
      const name = decodeURIComponent(new URL(url).pathname.slice(1));
      const file = path.join(FRONTEND, name);
      if ((options.missing || []).map(assetOf).includes(name) || !name || name.includes('..') || !existsSync(file)) {
        return route.fulfill({ status: 404, body: 'not found' });
      }
      let body = readFileSync(file);
      const library = LIBRARY_FILES[sourceOf(name)];
      const mode = library && (options.cdn || {})[library];
      if (mode === 'missing') return route.fulfill({ status: 404, body: 'not found' });
      if (mode === 'tampered') body = Buffer.concat([body, Buffer.from('\n/* tampered */\n')]);
      return route.fulfill({ status: 200, body,
                             contentType: CONTENT_TYPES[path.extname(file)] || 'application/octet-stream' });
    }
    for (const [pattern, rel] of CDN_FILES) {
      if (!pattern.test(url)) continue;
      const pkg = rel.split('/')[0] === '@babel' ? '@babel/standalone' : rel.split('/')[0];
      const mode = (options.cdn || {})[pkg];
      if (mode === 'missing') return route.fulfill({ status: 404, body: 'not found' });
      let body = readFileSync(path.join(REPO, 'node_modules', rel));
      if (mode === 'tampered') body = Buffer.concat([body, Buffer.from('\n/* tampered */\n')]);
      return route.fulfill({ status: 200, body, contentType: 'text/javascript',
                             headers: { 'Access-Control-Allow-Origin': '*' } });
    }
    if (url.startsWith(LINK_ORIGIN + '/')) {
      return route.fulfill({ status: 200, contentType: 'text/html',
                             body: '<!doctype html><title>landing</title><p>landing</p>' });
    }
    blocked.push(url);
    return route.abort('blockedbyclient');
  });
  await context.addInitScript(pageInit);

  const page = await context.newPage();
  const dialogs = [];
  page.on('dialog', async (d) => { dialogs.push(d.message()); await d.dismiss(); });
  await page.goto(PAGE_URL);
  await page.waitForSelector('.chat-md');   // greeting bubble: React + Babel are up

  // Record every committed state of every bot bubble, not only the final one.
  await page.evaluate(() => {
    window.__sinkRenders = 0;
    window.__sinkViolations = [];
    const seen = new Set();
    const check = () => {
      window.__sinkRenders += 1;
      for (const el of document.querySelectorAll('.chat-md')) {
        for (const v of window.__inspect(el, { allowCursor: true })) {
          if (!seen.has(v)) { seen.add(v); window.__sinkViolations.push(v); }
        }
      }
    };
    new MutationObserver(check).observe(document.getElementById('root'),
      { subtree: true, childList: true, characterData: true, attributes: true });
  });
  return { context, page, blocked, dialogs };
}

/** Split text the way the server's _chunk_for_stream does (3-word groups). */
export function serverChunks(text) {
  const words = text.split(' ');
  const out = [];
  for (let i = 0; i < words.length; i += 3) {
    const piece = words.slice(i, i + 3).join(' ');
    out.push(i + 3 >= words.length ? piece : piece + ' ');
  }
  return out;
}

/**
 * Send one user message through the real ChatOverlay form and wait until the
 * bot reply is complete. plan: { tokens } for the stream, or
 * { streamFails: true, reply } for the blocking /ui/chat fallback.
 * Returns the last bot bubble's element handle.
 */
export async function sendChat(page, plan, settleMs = 1200) {
  await page.evaluate((p) => {
    window.__chatDone = false;
    Object.assign(window.__chatPlan, { gapMs: 20, streamFails: false, tokens: [], reply: '' }, p);
  }, plan);
  const before = await page.locator('.chat-md').count();
  await page.fill('input[placeholder^="Ask"]', 'test question');
  await page.press('input[placeholder^="Ask"]', 'Enter');
  await page.waitForFunction(() => window.__chatDone === true);
  await page.waitForFunction((n) => {
    const bubbles = document.querySelectorAll('.chat-md');
    return bubbles.length > n && !document.querySelector('.chat-cursor')
      && bubbles[bubbles.length - 1].textContent !== '…';
  }, before);
  await page.waitForTimeout(settleMs);   // let async handlers (onerror, onbegin, ontoggle) fire
  return page.locator('.chat-md').last();
}

export async function launch() {
  return chromium.launch({ headless: true });
}

/**
 * Stop CSS animations and transitions in every page of a context (OPS-003).
 *
 * The app's rotating sphere and pulsing dots repaint on every frame, and
 * headless Chromium draws them in software: on the two-CPU build box one open
 * page held about one CPU while its test only waited. The screen suites read
 * text, the DOM and clicks, none of which an animation changes, and no screen
 * waits for an animation event. The chat Markdown suite does not use this: a
 * security suite should not switch off anything a hostile fixture could run on.
 */
export async function stopAnimations(context) {
  await context.addInitScript(() => {
    document.addEventListener('DOMContentLoaded', () => {
      const style = document.createElement('style');
      style.textContent = '*, *::before, *::after { animation: none !important; transition: none !important; }';
      document.documentElement.appendChild(style);
    }, { once: true });
  });
}
