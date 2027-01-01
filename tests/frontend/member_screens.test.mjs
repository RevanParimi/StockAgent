/**
 * PR-040: members see three screens and load no operator code — in the real
 * browser, through the real app.
 *
 *   node --test tests/frontend/member_screens.test.mjs
 *
 * Serves the built client from a fake origin, as
 * no_invented_figures.test.mjs does: every API
 * path a test does not plan answered 503, everything else outside aborted.
 * Every same-origin file the page requests is recorded, so a test can say
 * which files a browser downloaded.
 *
 * The invariants do not mirror the implementation:
 *  - a member's navigation, at desktop and phone width, names exactly Today,
 *    Portfolio and Ask, with Settings and Sign out in the account menu, and
 *    no operator screen, Learn or Inbox anywhere;
 *  - from sign-in through every member screen, a member's browser requests
 *    none of the operator files (and no removed or demo-only file); the
 *    owner's browser requests every one, and each operator screen opens;
 *  - the service worker's list holds no operator file, and the new index.html
 *    still renders over the scripts of the version before it (scripts come
 *    from the service worker's cache first);
 *  - the removed sections stay removed even when the server sends their data;
 *    the analysis drawer's agent breakdown and conflicts are the owner's;
 *  - every member screen says "unavailable" when its API fails.
 */
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import path from 'node:path';
import { launch, stopAnimations, answerDelay, countRequests, answered, ORIGIN, REPO, FRONTEND, CDN_FILES, CONTENT_TYPES, SOURCE, assetOf, sourceOf } from './chat_harness.mjs';

const OPERATOR_FILES = ['agents-page.jsx', 'analytics.jsx', 'logs.jsx', 'rl-data.jsx', 'rl-monitor.jsx'];
const REMOVED_FILES = ['learn.jsx', 'tweaks-panel.jsx', 'prompt-lab.jsx'];
const OPERATOR_LABELS = ['Operator', 'Agents', 'Analytics', 'Logs', 'RL Monitor'];
const API_PREFIXES = ['/ui/', '/auth/', '/portfolio', '/history/', '/delivery/', '/discovery/',
                      '/analyse', '/ws/', '/ops/', '/scheduler', '/analytics', '/prompts', '/health'];

const MEMBER = { user_id: 'u-ravi', email: 'ravi@example.test', display_name: 'Ravi Kumar', role: 'member' };
const OWNER = { user_id: 'primary', email: 'owner@example.test', display_name: 'Meera Rao', role: 'owner' };

function json(body, status = 200) {
  return { status, contentType: 'application/json', body: JSON.stringify(body) };
}

const QWATCH = { sym: 'QWATCHX', name: 'Qwatch Industries', price: 1234.5, change: 2.51, score: 0.61,
                 verdict: 'BUY', trend: 'up', hasData: true };
const AGENT = { key: 'fundamentals', name: 'Fundamentals', icon: '📈', weight: 0.2, enabled: true,
                desc: 'Revenue and margins.', beginner: 'Whether the company makes more money.' };

function liveApi(overrides = {}) {
  return {
    '/ui/bootstrap': json({
      AGENTS: [AGENT], TICKERS: [QWATCH], WATCHLIST: ['QWATCHX'],
      MARKET_TODAY: { pulse: 'Mixed signals', oneLiner: 'Qwatch guided higher.', autoChange: 0.37,
                      drivers: [], sectorChange: [], freshness: { label: 'Updated 2h ago', runAt: null, isStale: false } },
      MARKET_MONTH: { pulse: 'Mixed signals', oneLiner: 'Quiet month.', drivers: [],
                      agentVotes: [{ n: 'Fundamentals', v: 0.71, k: 'good' }],
                      freshness: { label: 'No data yet', runAt: null, isStale: true } },
      NIFTY50: null, NIFTY_AUTO_HISTORY: [], TRENDING: [],
      // Sections removed by PR-040: sent by the server, never drawn.
      SUGGESTIONS: [{ sym: 'QSUGGEST', name: 'Qsuggest Ltd', reason: 'You watch autos.', score: 0.7,
                      verdict: 'BUY', price: 100, change: 1 }],
      CATEGORIES: [{ key: 'qcat', name: 'Qcategory', icon: '🚗', count: 3, tickers: ['QWATCHX'] }],
      CHAT_SEEDS: ['How is my portfolio doing?'], AGENT_TASK_FLAGS: {},
      _fetchedAt: '2026-10-13T03:30:00+00:00', _liveData: true,
    }),
    '/ui/watchlist': json({ watchlist: ['QWATCHX'], tickers: [QWATCH] }),
    '/ui/learnings': json({ items: [] }),
    '/ui/agents': json({ agents: [AGENT] }),
    ...overrides,
  };
}

// Files are asked for by their source names here; the built client holds each under its own.
const readIf = (file) => (existsSync(file) ? readFileSync(file) : null);
const fromCheckout = (name) => readIf(path.join(FRONTEND, assetOf(name)));
const fromSource = (name) => readIf(path.join(SOURCE, name));

/**
 * Open the app. plan.api maps an API path (no query) to a response or a
 * function; plan.user is the account (/auth/me and /auth/login answer it);
 * plan.staticFile(name) supplies every file but index.html (default: the
 * built checkout); plan.root is the folder index.html comes from (default: the
 * built one; SOURCE for the page a developer runs, with the previous version's
 * scripts).
 */
async function openApp(browser, plan = {}) {
  const context = await browser.newContext({
    serviceWorkers: 'block',
    viewport: plan.viewport || { width: 1280, height: 900 },
    timezoneId: 'Asia/Kolkata',
  });
  await stopAnimations(context);
  await countRequests(context);
  const requests = [];
  const calls = [];
  const user = plan.user || MEMBER;
  const staticFile = plan.staticFile || fromCheckout;
  const api = { '/auth/me': json({ user }), '/auth/login': json({ token: 'test-session', user }),
                '/auth/logout': json({ ok: true }), ...(plan.api || {}) };
  await context.route('**/*', async (route) => {
    const url = route.request().url();
    if (url.startsWith(ORIGIN + '/')) {
      const u = new URL(url);
      if (u.pathname === '/' || u.pathname === '/index.html') {
        return route.fulfill({ status: 200, contentType: 'text/html',
                               body: readFileSync(path.join(plan.root || FRONTEND, 'index.html')) });
      }
      const isStatic = /\.(jsx?|html|css|json|png|svg|ico)$/.test(u.pathname);
      if (!isStatic && API_PREFIXES.some(p => u.pathname.startsWith(p))) {
        calls.push(route.request().method() + ' ' + u.pathname);
        await answerDelay();
        const answer = api[u.pathname];
        if (answer === undefined) return route.fulfill(json({ detail: 'not in this test plan' }, 503));
        return route.fulfill(typeof answer === 'function' ? await answer(u, route.request()) : answer);
      }
      const name = sourceOf(decodeURIComponent(u.pathname.slice(1)));
      requests.push(name);
      const body = name && !name.includes('..') ? staticFile(name) : null;
      if (!body) return route.fulfill({ status: 404, body: 'not found' });
      return route.fulfill({ status: 200, body,
                             contentType: CONTENT_TYPES[path.extname(name)] || 'application/octet-stream' });
    }
    for (const [pattern, rel] of CDN_FILES) {
      if (pattern.test(url)) {
        return route.fulfill({ status: 200, body: readFileSync(path.join(REPO, 'node_modules', rel)),
                               contentType: 'text/javascript',
                               headers: { 'Access-Control-Allow-Origin': '*' } });
      }
    }
    return route.abort('blockedbyclient');
  });
  if (!plan.signedOut) {
    await context.addInitScript(() => { localStorage.setItem('sa_auth_token', 'test-session'); });
  }
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  page.on('dialog', (d) => d.dismiss());
  await page.goto(`${ORIGIN}/${plan.query || ''}`);
  if (plan.signedOut) await page.getByPlaceholder('you@example.com').waitFor({ timeout: 30000 });
  else await page.locator('h1').first().waitFor({ timeout: 30000 });
  return { context, page, requests, calls, errors };
}

async function signIn(page) {
  await page.getByPlaceholder('you@example.com').fill('someone@example.test');
  await page.locator('input[type="password"]').fill('a-password');
  await page.locator('button[type="submit"]').click();
  await page.locator('h1').first().waitFor({ timeout: 30000 });
}

async function settled(page) {
  await page.waitForFunction(() => window.__apiState && window.__apiState !== 'loading' && window.saUser,
                             null, { timeout: 8000 }).catch(() => {});
  await page.waitForTimeout(500);
  await answered(page);
}

async function operatorLoaded(page) {
  await page.waitForFunction(() => window.saOperatorState === 'ready', null, { timeout: 30000 });
  await page.waitForTimeout(200);
  await answered(page);
}

async function goTo(page, screen) {
  await page.evaluate((s) => window.__auditNav(s), screen);
  await page.waitForTimeout(600);
  await answered(page);
}

const text = (page) => page.evaluate(() => document.body.innerText);

// The page's text matches within the bound, else the assertion fails with the
// text it did show. A screen drawn late on a loaded box is not a missing one
// (BACKLOG B-36, OPS-003).
async function shown(page, pattern, timeout = 10000) {
  await page.waitForFunction(([src, flags]) => new RegExp(src, flags).test(document.body.innerText),
                             [pattern.source, pattern.flags], { timeout }).catch(() => {});
  assert.match(await text(page), pattern);
}

const labels = async (locator) => (await locator.allInnerTexts()).map(t => t.replace(/\s+/g, ' ').trim())
  .filter(t => t && t !== '☾' && t !== '☀');                        // the theme toggle is not a screen

let browser;
before(async () => { browser = await launch(); });
after(async () => { await browser?.close(); });

// -- Navigation ----------------------------------------------------------------

test("a member's navigation offers exactly Today, Portfolio, Ideas and Ask, and the account menu", async () => {
  const desk = await openApp(browser, { user: MEMBER, api: liveApi() });
  try {
    await settled(desk.page);
    assert.deepEqual(await labels(desk.page.locator('.nav-top-pill button')), ['Today', 'Portfolio', 'Ideas', 'Ask']);
    assert.equal(await desk.page.locator('.sa-operator-menu').count(), 0);
    await desk.page.getByRole('button', { name: 'Account' }).click();
    assert.deepEqual(await labels(desk.page.locator('.sa-account-menu button')), ['Settings', 'Sign out']);
    // the floating operator chips and the Tweaks panel are gone
    assert.equal(await desk.page.locator('.proto-nav').count(), 0);
    await desk.page.evaluate(() => window.postMessage({ type: '__activate_edit_mode' }, '*'));
    await desk.page.waitForTimeout(300);
    assert.equal(await desk.page.locator('.twk-panel').count(), 0);
    // Ask is the chat
    await desk.page.keyboard.press('Escape');
    await desk.page.locator('.nav-top-pill').getByRole('button', { name: 'Ask' }).click();
    await desk.page.getByPlaceholder('Ask about a stock or sector…').waitFor({ timeout: 5000 });
    const all = await text(desk.page);
    for (const gone of ['Learn', 'Inbox', ...OPERATOR_LABELS]) {
      assert.ok(!new RegExp(`(^|\\n)\\s*${gone}\\s*(\\n|$)`).test(all), `"${gone}" offered: ${all.slice(0, 400)}`);
    }
    assert.deepEqual(desk.errors, []);
  } finally { await desk.context.close(); }

  const phone = await openApp(browser, { user: MEMBER, api: liveApi(), viewport: { width: 390, height: 860 } });
  try {
    await settled(phone.page);
    assert.deepEqual(await labels(phone.page.locator('.mobile-bottom-nav button')), ['Today', 'Portfolio', 'Ideas', 'Ask']);
    await phone.page.locator('.nav-hamburger button').last().click();
    const menu = await labels(phone.page.locator('.mobile-menu button'));
    assert.deepEqual(menu, ['Today', 'Portfolio', 'Ideas', 'Ask', 'Settings', 'Sign out'], menu.join(' | '));
    const menuText = await phone.page.locator('.mobile-menu').innerText();
    for (const gone of ['Learn', 'Inbox', ...OPERATOR_LABELS]) assert.ok(!menuText.includes(gone), `menu: ${gone}`);
    assert.deepEqual(phone.errors, []);
  } finally { await phone.context.close(); }
});

test('the owner also has the Operator menu, and every operator screen opens from it', async () => {
  const headings = { Agents: 'Your AI agents', Analytics: 'RL Analytics', Logs: 'Server Logs',
                     'RL Monitor': 'Reinforcement Learning Monitor' };
  const app = await openApp(browser, { user: OWNER, api: liveApi() });
  try {
    await settled(app.page);
    await operatorLoaded(app.page);
    assert.deepEqual(await labels(app.page.locator('.nav-top-pill > button')), ['Today', 'Portfolio', 'Ideas', 'Ask']);
    for (const [label, heading] of Object.entries(headings)) {
      await app.page.locator('.sa-operator-menu').getByRole('button', { name: /Operator/ }).click();
      const items = await labels(app.page.locator('.sa-operator-menu [aria-label="Operator"] button'));
      assert.deepEqual(items, ['Agents', 'Analytics', 'Logs', 'RL Monitor']);
      await app.page.locator('.sa-operator-menu [aria-label="Operator"]').getByRole('button', { name: label }).click();
      await app.page.getByText(heading).first().waitFor({ timeout: 10000 });
      assert.equal(await app.page.getByRole('button', { name: "Today's market" }).count(), 0, `${label}: not Today`);
    }
    assert.deepEqual(app.errors, []);
  } finally { await app.context.close(); }

  const phone = await openApp(browser, { user: OWNER, api: liveApi(), viewport: { width: 390, height: 860 } });
  try {
    await settled(phone.page);
    assert.deepEqual(await labels(phone.page.locator('.mobile-bottom-nav button')), ['Today', 'Portfolio', 'Ideas', 'Ask']);
    await phone.page.locator('.nav-hamburger button').last().click();
    const menu = await labels(phone.page.locator('.mobile-menu button'));
    assert.deepEqual(menu, ['Today', 'Portfolio', 'Ideas', 'Ask', 'Settings', 'Agents', 'Analytics', 'Logs',
                                     'RL Monitor', 'Sign out'], menu.join(' | '));
    assert.match(await phone.page.locator('.mobile-menu').innerText(), /Operator/i);   // an eyebrow: CSS capitals
  } finally { await phone.context.close(); }
});

// -- What each browser downloads ---------------------------------------------

async function walkMemberScreens(page) {
  for (const tab of ['Brief', 'Digest', 'Weekly', 'Alerts']) {
    await page.getByRole('button', { name: tab, exact: true }).click();
    await page.waitForTimeout(300);
  }
  for (const tab of ["Today's market", 'This month', 'Watchlist', 'Trending']) {
    await page.getByRole('button', { name: tab }).first().click();
    await page.waitForTimeout(300);
  }
  await goTo(page, 'portfolio');
  await goTo(page, 'ideas');
  await goTo(page, 'settings');
  await goTo(page, 'home');
  await goTo(page, 'ask');
  await page.keyboard.press('Escape');
}

test('a member requests no operator file from sign-in through every screen; the owner requests each', async () => {
  const member = await openApp(browser, { user: MEMBER, api: liveApi(), signedOut: true });
  try {
    await signIn(member.page);
    await settled(member.page);
    await walkMemberScreens(member.page);
    for (const s of ['agents', 'analytics', 'logs', 'rl-monitor', 'learn', 'inbox']) await goTo(member.page, s);
    await member.page.waitForTimeout(800);
    assert.ok(member.requests.includes('home.jsx') && member.requests.includes('inbox.jsx'), member.requests.join(','));
    const fetched = member.requests.filter(r => OPERATOR_FILES.includes(r) || REMOVED_FILES.includes(r)
                                                || r === 'demo-fixtures.js' || r === 'UI_SPEC.md');
    assert.deepEqual(fetched, []);
    assert.equal(await member.page.evaluate(() => window.saOperatorState), 'none');
    assert.equal(await member.page.evaluate(() => typeof window.AgentsPage), 'undefined');
    assert.deepEqual(member.errors, []);
  } finally { await member.context.close(); }

  const owner = await openApp(browser, { user: OWNER, api: liveApi(), signedOut: true });
  try {
    await signIn(owner.page);
    await operatorLoaded(owner.page);
    for (const f of OPERATOR_FILES) assert.ok(owner.requests.includes(f), `${f}: ${owner.requests.join(',')}`);
    assert.deepEqual(owner.requests.filter(r => REMOVED_FILES.includes(r)), []);
    assert.deepEqual(owner.errors, []);
  } finally { await owner.context.close(); }
});

test("the service worker's list holds no operator, removed or demo-only file, and names real files", () => {
  const sw = readFileSync(path.join(FRONTEND, 'sw.js'), 'utf8');
  const block = sw.slice(sw.indexOf('const SHELL = ['), sw.indexOf('];', sw.indexOf('const SHELL = [')));
  const served = [...block.matchAll(/'\/([^']*)'/g)].map(m => m[1]).filter(Boolean);
  const listed = served.map(sourceOf);
  assert.ok(listed.includes('home.jsx') && listed.includes('inbox.jsx') && listed.includes('ideas.jsx'), listed.join(','));
  for (const f of [...OPERATOR_FILES, ...REMOVED_FILES, 'demo-fixtures.js']) {
    assert.ok(!listed.includes(f), `sw.js lists ${f}`);
  }
  for (const f of served) assert.ok(existsSync(path.join(FRONTEND, f)), `sw.js lists a missing file: ${f}`);
});

// -- The first open after an update ------------------------------------------

// The page a developer runs, unbuilt (a built page asks only for its own build's files, so it
// cannot meet older ones; client_build.test.mjs covers its updates).
// The scripts a browser may still hold when the new index.html arrives: the
// version in production before this change (origin/main at its writing) and
// the commit it was built on.
const PREVIOUS = { 'production before PR-040': '3f26ae5', 'the base of PR-040': '4fd3396',
                   'the base of PR-010': '3249b65' };

function hasRevision(rev) {
  try {
    execFileSync('git', ['cat-file', '-e', `${rev}^{commit}`], { cwd: REPO, stdio: 'ignore' });
    return true;
  } catch { return false; }
}

const filesAt = (rev) => (name) => {
  try {
    return execFileSync('git', ['show', `${rev}:src/frontend/prototypes/${name}`],
                        { cwd: REPO, stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 16 << 20 });
  } catch { return null; }
};

// An old revision has no ideas.jsx or portfolio-compare.jsx (PORT-UI-3), but the server that sends the new
// index.html sends those files too (the service worker's cache does not hold them yet, so it asks the network).
const NEW_FILES = ['ideas.jsx', 'portfolio-compare.jsx', 'record-view.jsx'];
const withNewIdeas = (older) => (name) => (NEW_FILES.includes(name) ? fromSource(name) : older(name));

// PR-020: the record's screen is its own file. Where that file did not load, the button that opens it
// must not show: opening a page that is not there would blank the app.
test('without record-view.jsx the Portfolio screen offers no record, and still renders', async () => {
  const held = { symbol: 'QHOLD', sector: 'metals', qty: 10, adj_qty: 10, avg_buy_price: 100, adj_avg_price: 100,
                 buy_date: '2026-11-01', last_close: 110, last_close_date: '2026-12-04', pnl_pct: 10 };
  const app = await openApp(browser, { user: MEMBER,
    api: liveApi({ '/portfolio': json({ holdings: [held], watchlist: [] }) }),
    staticFile: (name) => (name === 'record-view.jsx' ? null : fromCheckout(name)) });
  try {
    await settled(app.page);
    await goTo(app.page, 'portfolio');
    await app.page.getByText(/Your holdings/i).first().waitFor({ timeout: 10000 });
    assert.equal(await app.page.getByRole('button', { name: 'The record, on one page' }).count(), 0);
    assert.deepEqual(app.errors.filter(e => !/record-view\.jsx/.test(e)), []);
  } finally { await app.context.close(); }
});

for (const [label, rev] of Object.entries(PREVIOUS)) {
  test(`the new index.html renders over the scripts of ${label} (${rev})`, async (t) => {
    if (!hasRevision(rev)) { t.skip(`revision ${rev} is not in this clone`); return; }
    const member = await openApp(browser, { user: MEMBER, api: liveApi(), root: SOURCE, staticFile: withNewIdeas(filesAt(rev)) });
    try {
      await settled(member.page);
      assert.match(await member.page.locator('h1').first().innerText(), /Ravi/);
      for (const s of ['inbox', 'learn', 'agents', 'logs', 'portfolio', 'settings', 'home']) {
        await goTo(member.page, s);
        assert.ok((await text(member.page)).trim().length > 0, `${s}: blank`);
      }
      assert.equal(await member.page.locator('h1').count() > 0, true);
      assert.deepEqual(member.requests.filter(r => OPERATOR_FILES.includes(r)), []);
      assert.deepEqual(member.errors, []);
    } finally { await member.context.close(); }

    const owner = await openApp(browser, { user: OWNER, api: liveApi(), root: SOURCE, staticFile: withNewIdeas(filesAt(rev)) });
    try {
      await settled(owner.page);
      await operatorLoaded(owner.page);
      await goTo(owner.page, 'agents');
      await owner.page.getByText('Your AI agents').first().waitFor({ timeout: 10000 });
      assert.deepEqual(owner.errors, []);
    } finally { await owner.context.close(); }
  });
}

// -- What stays removed ------------------------------------------------------

const REPORT = {
  ticker: 'QWATCHX', company_name: 'Qwatch Industries', verdict: 'BUY', final_score: 0.66,
  executive_summary: 'Orders are ahead of plan.', investment_thesis: 'Demand is recovering.',
  conviction_drivers: ['Order book'], top_risks: ['Input costs'],
  weighted_agent_scores: { fundamentals: 0.7 }, conflicts_resolved: ['Valuation against momentum'],
};

async function analyse(page) {
  await page.getByRole('button', { name: 'Watchlist' }).first().click();
  await page.getByRole('button', { name: 'Analyze' }).first().click();
  await page.getByText('Investment thesis').waitFor({ timeout: 15000 });
  return page.locator('aside.drawer-panel').innerText();
}

test('removed sections stay removed; the agent breakdown and conflicts are the owner’s', async () => {
  const api = liveApi({ '/analyse': json(REPORT) });
  const member = await openApp(browser, { user: MEMBER, api });
  try {
    await settled(member.page);
    let all = await text(member.page);
    for (const gone of ['Browse by category', 'Suggested for you', 'Qcategory', 'QSUGGEST']) {
      assert.ok(!all.includes(gone), gone);
    }
    await member.page.getByRole('button', { name: 'This month' }).first().click();
    await member.page.waitForTimeout(300);
    await answered(member.page);
    assert.ok(!(await text(member.page)).includes('How agents are voting'));
    const drawer = await analyse(member.page);
    assert.match(drawer, /Demand is recovering/);
    assert.ok(!/Agent breakdown/i.test(drawer), drawer);
    assert.ok(!/Conflicts resolved/i.test(drawer), drawer);
    assert.deepEqual(member.errors, []);
  } finally { await member.context.close(); }

  const owner = await openApp(browser, { user: OWNER, api });
  try {
    await settled(owner.page);
    await owner.page.getByRole('button', { name: 'This month' }).first().click();
    await owner.page.waitForTimeout(300);
    await answered(owner.page);
    assert.ok(!(await text(owner.page)).includes('How agents are voting'));
    const drawer = await analyse(owner.page);
    assert.match(drawer, /Agent breakdown/i);
    assert.match(drawer, /Conflicts resolved/i);
    assert.match(drawer, /Valuation against momentum/);
  } finally { await owner.context.close(); }
});

// -- PR-010: the Ideas screen and plain words ---------------------------------

const INTERNAL_WORDS = /\b(verdicts?|convictions?|agent takes?|agent breakdown|conflicts resolved|shelf|shelved|regimes?)\b/i;


const idea = (over) => ({ symbol: 'QIDEAA', sector: 'autos', industry: 'Auto parts', added: '2026-11-14', conviction: 0.81,
  verdict: 'BUY', model_verdict: 'BUY', thesis: 'Order book covers two years of revenue; margins widening.',
  entry_low: 410, entry_high: 432.5, invalidation_level: 365, status: 'active', dived: '2026-11-28',
  source: 'discovery', ...over });
const SHELF = { updated_at: '2026-12-05T10:00:00+05:30', ideas: [
  idea({}),
  idea({ symbol: 'QIDEAB', conviction: 0.92, verdict: 'STRONG BUY', model_verdict: 'BUY', thesis: 'Share of the market is rising and the thesis was cut off mid',
         entry_low: 0, entry_high: 0, invalidation_level: 0 }),
  idea({ symbol: 'QNOMODEL', model_verdict: '' }),            // the model has not said BUY: nothing buys it
  idea({ symbol: 'QNEUTRAL', verdict: 'NEUTRAL' }),
  idea({ symbol: 'QDROPPED', status: 'dropped' }),
  idea({ symbol: 'QPROMOTED', status: 'promoted' }),
] };

test('Ideas lists what we would buy next, in plain words, and changes nothing', async () => {
  const app = await openApp(browser, { user: MEMBER, api: liveApi({ '/discovery/shelf': json(SHELF) }) });
  try {
    await settled(app.page);
    await goTo(app.page, 'ideas');
    await shown(app.page, /QIDEAB/);
    const all = await text(app.page);
    // only an active idea both the analysis and the model rate a buy, most confident first
    for (const gone of ['QNOMODEL', 'QNEUTRAL', 'QDROPPED', 'QPROMOTED']) assert.ok(!all.includes(gone), gone);
    assert.ok(all.indexOf('QIDEAB') < all.indexOf('QIDEAA'), all);
    const a = await app.page.locator('.sa-idea', { hasText: 'QIDEAA' }).innerText();
    assert.match(a, /Our view: Buy · confidence 81%/);
    assert.match(a, /Why: Order book covers two years of revenue; margins widening\./);
    assert.match(a, /Price we would pay\s*up to ₹432\.5 \(the planned range is ₹410 to ₹432\.5\)/i);
    assert.match(a, /We do not buy it at or below\s*a close of ₹365 or lower/i);
    assert.ok(!/we drop it/i.test(all), 'no screen text says the idea is dropped');
    assert.match(a, /Last researched 28 Nov 2026/);
    const b = await app.page.locator('.sa-idea', { hasText: 'QIDEAB' }).innerText();
    assert.match(b, /Our view: Strong buy · confidence 92%/);
    assert.match(b, /mid…/);                                   // a thesis cut mid-word says so
    assert.match(b, /Price we would pay\s*not set yet/i);       // no invented price
    assert.match(b, /We do not buy it at or below\s*no price line set yet/i);
    assert.match(all, /List updated 5 Dec 2026/);
    assert.ok(!INTERNAL_WORDS.test(all), all);
    // display only: nothing but the list was asked for
    assert.deepEqual(app.calls.filter(c => c.includes('/discovery/')), ['GET /discovery/shelf']);
    assert.deepEqual(app.errors, []);
  } finally { await app.context.close(); }
});

test('Ideas says so when no idea is ready, and when the server did not answer', async () => {
  const none = await openApp(browser, { user: MEMBER, api: liveApi({ '/discovery/shelf': json({ ideas: [idea({ status: 'dropped' })] }) }) });
  try {
    await settled(none.page);
    await goTo(none.page, 'ideas');
    await shown(none.page, /No idea is ready to buy right now/);
  } finally { await none.context.close(); }

  const down = await openApp(browser, { user: MEMBER, api: liveApi({ '/discovery/shelf': json({ detail: 'down' }, 500) }) });
  try {
    await settled(down.page);
    await goTo(down.page, 'ideas');
    await shown(down.page, /Ideas are unavailable right now/);
    assert.ok(!(await text(down.page)).includes('QIDEA'));
  } finally { await down.context.close(); }

  const odd = await openApp(browser, { user: MEMBER, api: liveApi({ '/discovery/shelf': json({ nothing: true }) }) });
  try {
    await settled(odd.page);
    await goTo(odd.page, 'ideas');
    await shown(odd.page, /Ideas are unavailable right now/);       // an answer without a list is not "no ideas"
  } finally { await odd.context.close(); }
});

test('Ideas fits a phone, and Ask why opens the chat with the question', async () => {
  const phone = await openApp(browser, { user: MEMBER, api: liveApi({ '/discovery/shelf': json(SHELF) }), viewport: { width: 390, height: 860 } });
  try {
    await settled(phone.page);
    await goTo(phone.page, 'ideas');
    await shown(phone.page, /QIDEAA/);
    assert.ok(await phone.page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), 'horizontal scroll');
    await phone.page.locator('.sa-idea', { hasText: 'QIDEAA' }).getByRole('button', { name: 'Ask why' }).click();
    await phone.page.getByPlaceholder('Ask about a stock or sector…').waitFor({ timeout: 5000 });
    assert.match(await text(phone.page), /Why is QIDEAA one of the ideas you would buy next\?/);
  } finally { await phone.context.close(); }
});

// Real delivery and portfolio answers (PR-010 review F3), each carrying the stored internal words
// the server still sends: a scorecard line, a brief line about a shelf idea, a review's reasons.
const WORDY = {
  '/delivery/weekly/latest': json({ date: '2026-12-05', kind: 'weekly_review', headline: 'A quiet week.',
    allocation: [], concentration_flags: [], laggards: [],
    scorecard: { week: '2026-W49', sessions: { count: 5, first: '2026-11-30', last: '2026-12-04' }, lines: [
      { kind: 'line', label: 'Shelf ideas against the Nifty', text: 'Ideas shelved this year made +4.0% against +3.0%.' },
      { kind: 'check', status: 'not_enough', text: 'Conviction check: only 2 ideas had a verdict, too few to judge.' },
      { kind: 'check', status: 'clear', text: 'The shelf\'s ideas kept their verdict.' }] },
    switch_suggestions: [{ symbol: 'QOLD', switch_candidate: 'QNEW', date: '2026-12-04',
      reason: 'a stronger shelf idea was available (conviction 0.90); a crisis regime turned the forecast down', candidate: { thesis: 'The shelf idea has a firmer verdict.' } }],
    switch_candidates: [{ symbol: 'QCAND', sector: 'metals', conviction: 0.8, thesis: 'Shelf ideas with a BUY verdict.', entry_low: 100, entry_high: 120 }] }),
  '/delivery/brief/latest': json({ date: '2026-12-05', headline: 'Markets steady.', sections: [],
    advisor_flags: [{ symbol: 'QFLAG', verdict: 'SELL', verdict_plain: 'Sell', reason: 'research verdict SELL (2026-12-04); market regime RISK_OFF' }],
    discovery_adds: [{ symbol: 'QADD', verdict: 'BUY', conviction: 0.9, reason: 'a shelf idea with conviction 0.90' }],
    your_stocks: { since_plain: '4 Dec', items: [{ head: 'QSHELF (shelf idea)', what: 'Results beat estimates.', case: 'conviction 90%' }], notes: [], earnings: [] } }),
  '/portfolio': json({ holdings: [{ symbol: 'QHOLD', sector: 'metals', qty: 10, adj_qty: 10, avg_buy_price: 100, adj_avg_price: 100,
                                    buy_date: '2026-11-01', last_close: 110, last_close_date: '2026-12-04', pnl_pct: 10 }], watchlist: [] }),
  '/portfolio/digest/latest': json({ date: '2026-12-04', escalations: [],
    holdings: [{ symbol: 'QRAW', verdict: 'HOLD', reason: 'a stronger shelf idea was available; market regime RISK_OFF: analysis verdict NEUTRAL' },
               { symbol: 'QHOLD', verdict: 'HOLD', reason: 'market regime RISK_OFF: analysis verdict NEUTRAL',
                 plain: { why: 'Our verdict is unchanged.', wrong_if: 'Conviction falls.', next: 'We check the shelf again.' } }] }),
  '/portfolio/performance': json({}), '/portfolio/transactions': json({ transactions: [] }),
  // the alerts tab: the discovery broadcast's own words (core/discovery/__init__.py), and a structured one
  '/delivery/alerts': json({ alerts: [
    { date: '2026-12-05', symbol: 'QNOTE', severity: 'info', message: 'added to the research shelf — tracking only, not a buy (conviction 0.82)' },
    { date: '2026-12-05', symbol: 'QCARD', severity: 'warning', title: 'Sell — shelf idea', headline: 'The verdict changed.',
      status: 'conviction 0.40', next_step: 'QSTEP: read why our shelf verdict moved in this market regime.' }] }),
};

test('on a phone the watchlist’s meanings follow the cards they explain', async () => {
  const phone = await openApp(browser, { user: MEMBER, api: liveApi(), viewport: { width: 390, height: 860 } });
  try {
    await settled(phone.page);
    await phone.page.getByRole('button', { name: 'Watchlist' }).first().click();
    const cards = phone.page.locator('.ticker-cards-wrap');
    await cards.getByText('QWATCHX').first().waitFor({ timeout: 5000 });
    const meanings = phone.page.locator('.sa-view-meanings');
    assert.ok((await meanings.boundingBox()).y >= (await cards.boundingBox()).y + (await cards.boundingBox()).height - 1,
              'the line sits below the last card');
    assert.deepEqual(phone.errors, []);
  } finally { await phone.context.close(); }
});

// FIX-054: the chat orb floats over the page. At the end of a page nothing a member can tap may lie
// under it or under the bottom bar, since no further scrolling would bring it out.
test('on a phone no control at the end of a page lies under the chat orb or the bottom bar', async () => {
  const api = liveApi({ ...WORDY, '/discovery/shelf': json(SHELF) });
  const phone = await openApp(browser, { user: MEMBER, api, viewport: { width: 390, height: 860 } });
  try {
    await settled(phone.page);
    for (const [screen, marker] of [['home', /Qwatch guided higher/], ['portfolio', /QHOLD/], ['ideas', /QIDEAA/]]) {
      await goTo(phone.page, screen);
      await shown(phone.page, marker);
      const found = await phone.page.evaluate(() => {
        window.scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' });
        const floating = ['.sphere-orb', '.mobile-bottom-nav'].map(s => document.querySelector(s).getBoundingClientRect());
        const meets = (a, b) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
        const controls = [...document.querySelectorAll('button, a[href], input, select, textarea, summary')]
          .filter(el => !el.closest('.sphere-orb, .mobile-bottom-nav') && el.getClientRects().length);
        return {
          heights: floating.map(r => r.height),
          askWhy: document.querySelectorAll('.sa-ask-why').length,
          covered: controls.filter(el => floating.some(r => meets(el.getBoundingClientRect(), r)))
            .map(el => (el.innerText || el.getAttribute('aria-label') || el.tagName).trim()),
        };
      });
      assert.ok(found.heights.every(h => h > 0), `${screen}: the orb and the bar are on screen`);
      if (screen === 'ideas') assert.equal(found.askWhy, 2, 'both ideas offer Ask why');
      assert.deepEqual(found.covered, [], `${screen}: covered at the end of the page`);
    }
  } finally { await phone.context.close(); }
});

test('no member screen shows an internal word', async () => {
  const app = await openApp(browser, { user: MEMBER, api: liveApi({ '/discovery/shelf': json(SHELF), '/analyse': json(REPORT), ...WORDY }) });
  try {
    await settled(app.page);
    const seen = [await text(app.page)];
    for (const tab of ['Brief', 'Digest', 'Weekly', 'Alerts']) {
      await app.page.getByRole('button', { name: tab, exact: true }).click();
      await app.page.waitForTimeout(300);
      await answered(app.page);
      // open every fold and detail the tab has, as a member would, before reading it
      // element handles, not locator.all(): each click takes its button out of this selector, so the
      // positional locators of all() would skip every second fold
      for (const b of await app.page.$$('button[aria-expanded="false"]:not([aria-label="Account"])')) {
        if (await b.isVisible()) await b.click({ timeout: 3000 }).catch(() => {});   // the assertions below prove the folds opened
      }
      for (const sum of await app.page.locator('summary').all()) {
        if (await sum.isVisible()) await sum.click({ timeout: 3000 }).catch(() => {});
      }
      seen.push(await text(app.page));
      // the folds really opened: what each carries is on screen, so a closed fold cannot pass silently
      const mustShow = { Brief: ['QFLAG', 'QADD', 'QSHELF'], Digest: ['QRAW', 'As recorded'], Weekly: ['Why leave', 'QCAND'], Alerts: ['QNOTE', 'QSTEP'] }[tab] || [];
      for (const w of mustShow) assert.ok(seen[seen.length - 1].toLowerCase().includes(w.toLowerCase()), `${tab}: ${w} not shown after opening every fold`);
    }
    for (const tab of ["Today's market", 'This month', 'Watchlist', 'Trending']) {
      await app.page.getByRole('button', { name: tab }).first().click();
      await app.page.waitForTimeout(300);
      await answered(app.page);
      seen.push(await text(app.page));
      // the watchlist shows research views, Neutral among them: each is explained
      if (tab === 'Watchlist') assert.match(seen[seen.length - 1], /Buy: our research favours owning it\. With autopilot on, a stock on your watchlist rated Buy may be bought.*Neutral: no clear case either way\. Sell: our research is against owning it\./);
    }
    seen.push(await analyse(app.page));                      // the analysis drawer, on Today's watchlist
    await app.page.keyboard.press('Escape');
    for (const screen of ['portfolio', 'ideas', 'settings']) {
      await goTo(app.page, screen);
      if (screen === 'portfolio') {
        // PORT-UI-1: the holdings and sections load folded; open each, as a member would, so the
        // written case and every section are read for internal words too
        for (const b of await app.page.$$('.pf-hold-row[aria-expanded="false"], .pf-fold-head[aria-expanded="false"]')) {
          if (await b.isVisible()) await b.click({ timeout: 3000 }).catch(() => {});
        }
        assert.equal(await app.page.locator('.pf-hold-row[aria-expanded="false"], .pf-fold-head[aria-expanded="false"]').count(), 0,
                     'every holding and section opened');
        assert.ok(await app.page.locator('.sa-holding-case').first().isVisible(), 'the written case is on screen');
      }
      seen.push(await text(app.page));
      // the review's actions carry their meanings where the holdings are, and say which of them trade
      if (screen === 'portfolio') assert.match(seen[seen.length - 1], /Hold: keep it as it is\..*Trim: sell part.*Exit: sell all of it\..*With autopilot on/);
    }
    for (const t of seen) assert.ok(!INTERNAL_WORDS.test(t), t.match(new RegExp(`.{0,60}${INTERNAL_WORDS.source}.{0,60}`, 'i'))?.[0]);
    assert.deepEqual(app.errors, []);
  } finally { await app.context.close(); }

  const signedOut = await openApp(browser, { signedOut: true, api: liveApi() });
  try { assert.ok(!INTERNAL_WORDS.test(await text(signedOut.page)), await text(signedOut.page)); }
  finally { await signedOut.context.close(); }
});

// -- Unavailable states --------------------------------------------------------

test('every member screen says unavailable when its API fails', async () => {
  const app = await openApp(browser, { user: MEMBER, api: { '/ui/bootstrap': json({ detail: 'down' }, 500) } });
  try {
    await settled(app.page);
    await shown(app.page, /Market data unavailable/);
    for (const tab of ['Brief', 'Digest', 'Weekly', 'Alerts']) {
      await app.page.getByRole('button', { name: tab, exact: true }).click();
      await app.page.waitForTimeout(400);           // the previous tab's message must not count
      await answered(app.page);
      await app.page.locator('.sa-inbox-panel .sa-unavailable').waitFor({ timeout: 5000 });
      assert.match(await app.page.locator('.sa-inbox-panel').innerText(), /Couldn't load this/, tab);
      assert.equal(await app.page.locator('.sa-inbox-panel [aria-pressed="true"]').innerText(), tab);
    }
    await app.page.getByRole('button', { name: 'Watchlist' }).first().click();
    await shown(app.page, /Your watchlist is unavailable right now/);
    await goTo(app.page, 'portfolio');
    await shown(app.page, /Your portfolio is unavailable right now/);
    await goTo(app.page, 'ideas');                  // PR-010: the shelf's route is not in this plan's answers
    await shown(app.page, /Ideas are unavailable right now/);
    assert.deepEqual(app.errors, []);
  } finally { await app.context.close(); }
});

test('the Agents page shows the learning mode beside the weight controls', async () => {
  const api = liveApi({
    '/ui/rl/tickers': json({ tickers: [{ sym: 'QWATCHX', name: 'Qwatch Industries' }] }),
    '/ui/rl/weights/QWATCHX': json({ available: true, ticker: 'QWATCHX', learning_mode: 'observe',
                                     learning_mode_reason: 'rl.learning_mode=observe' }),
  });
  const app = await openApp(browser, { user: OWNER, api });
  try {
    await settled(app.page);
    await operatorLoaded(app.page);
    await goTo(app.page, 'agents');
    const note = app.page.locator('.sa-learning-mode');
    await note.getByText(/Learning mode: observe/).waitFor({ timeout: 10000 });
    assert.match(await note.innerText(), /configured weights/);
    assert.match(await note.innerText(), /no analysis reads them yet/);
  } finally { await app.context.close(); }

  const down = await openApp(browser, { user: OWNER, api: { '/ui/bootstrap': json({}, 500) } });
  try {
    await settled(down.page);
    await operatorLoaded(down.page);
    await goTo(down.page, 'agents');
    await down.page.locator('.sa-learning-mode').getByText(/unavailable right now/).waitFor({ timeout: 10000 });
    assert.match(await text(down.page), /The agents are unavailable right now/);
    assert.deepEqual(down.errors, []);
  } finally { await down.context.close(); }
});

test('the Portfolio screen asks for its five reads together, not one after another', async () => {
  const PATHS = ['/portfolio', '/portfolio/digest/latest', '/portfolio/performance',
                 '/portfolio/transactions', '/portfolio/cases'];
  const base = WORDY;                      // answers that carry a holding, QHOLD
  const arrivals = {};
  let watching = false;
  const slow = (p) => async (u) => {
    if (watching) arrivals[p] = arrivals[p] || Date.now();
    await new Promise(r => setTimeout(r, 500));                 // each answer takes half a second
    return base[p] ? base[p] : json(p === '/portfolio/cases' ? { cases: [] } : {});
  };
  const api = liveApi(Object.fromEntries(PATHS.map(p => [p, slow(p)])));
  const app = await openApp(browser, { user: MEMBER, api });
  try {
    await settled(app.page);
    watching = true;
    await goTo(app.page, 'portfolio');
    await shown(app.page, /QHOLD/);
    assert.deepEqual(Object.keys(arrivals).sort(), [...PATHS].sort());
    const times = Object.values(arrivals);
    // One after another they would arrive 500 ms apart or more (2 s from first to last).
    assert.ok(Math.max(...times) - Math.min(...times) < 400, JSON.stringify(arrivals));
    assert.deepEqual(app.errors, []);
  } finally { await app.context.close(); }
});

// -- FIX-066: changing the password, and sign-in's reasons without a key prompt

test('Settings changes the password with the old one, and says why when it cannot', async () => {
  const sent = [];
  let answer = json({ detail: 'The old password is not right.' }, 400);
  const app = await openApp(browser, { user: MEMBER, api: { ...liveApi(),
    '/auth/password': async (u, req) => { sent.push(JSON.parse(req.postData() || '{}')); return answer; } } });
  const dialogs = [];
  app.page.on('dialog', (d) => dialogs.push(d.type()));
  try {
    await settled(app.page);
    await goTo(app.page, 'settings');
    await app.page.getByText('Change password', { exact: true }).click();
    const field = (i) => app.page.locator('input[type="password"]').nth(i);
    const submit = app.page.getByRole('button', { name: 'Change password' });
    await field(0).fill('the-old-one-1');
    await field(1).fill('a-new-password-1');
    await field(2).fill('a-new-password-2');
    await submit.click();
    await shown(app.page, /The two new passwords are not the same/);
    assert.equal(sent.length, 0, 'nothing is sent while the two new passwords differ');
    await field(2).fill('a-new-password-1');
    await submit.click();
    await shown(app.page, /The old password is not right/);
    assert.deepEqual(sent, [{ old_password: 'the-old-one-1', new_password: 'a-new-password-1' }]);
    answer = json({ ok: true });
    await submit.click();
    await shown(app.page, /Password changed/);
    assert.equal(sent.length, 2);
    assert.deepEqual(dialogs, [], 'no API key prompt');
    assert.ok(await app.page.evaluate(() => !!window.saGetToken()), 'still signed in');
    assert.deepEqual(app.errors, []);
  } finally { await app.context.close(); }
});

test("sign-in and sign-up show the server's reason and never ask for an API key", async () => {
  const app = await openApp(browser, { signedOut: true, api: {
    '/auth/login': json({ detail: 'Too many sign-in attempts. Try again in 15 minutes.' }, 429),
    '/auth/signup': json({ detail: 'Invalid or used invite code.' }, 403) } });
  const dialogs = [];
  app.page.on('dialog', (d) => dialogs.push(d.type()));
  try {
    await app.page.getByPlaceholder('you@example.com').fill('someone@example.test');
    await app.page.locator('input[type="password"]').fill('a-password-long');
    await app.page.locator('button[type="submit"]').click();
    await shown(app.page, /Too many sign-in attempts\. Try again in 15 minutes\./);
    await app.page.getByRole('button', { name: 'Sign up', exact: true }).click();
    await app.page.getByPlaceholder('Your name').fill('Someone');
    await app.page.getByPlaceholder(/inv_/).fill('own_not-a-real-code');
    await app.page.locator('input[type="checkbox"]').first().check();
    await app.page.locator('button[type="submit"]').click();
    await shown(app.page, /Invalid or used invite code\./);
    assert.deepEqual(dialogs, [], 'no API key prompt');
    assert.deepEqual(app.errors, []);
  } finally { await app.context.close(); }
});
