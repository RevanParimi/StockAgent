/**
 * PR-001: real figures only, and operator tools for the owner only — in the
 * real browser, through the real app.
 *
 *   node --test tests/frontend/no_invented_figures.test.mjs
 *
 * Serves src/frontend/prototypes/index.html itself (every screen, the global
 * fetch wrapper, demo-fixtures.js) from a fake origin. Each test answers the
 * API from its own plan; any API path the plan does not name gets a 503, so a
 * screen that silently invents data instead of asking (or after a failed ask)
 * is caught. Same no-network rules as chat_harness.mjs: CDN scripts come from
 * node_modules, every other outside request is aborted.
 *
 * The invariants do not mirror the implementation:
 *  - with every market API failing, the visible text holds no percentage, no
 *    rupee figure, no index level, no ticker or company from the sample set
 *    (read from demo-fixtures.js itself) and no "Aditi";
 *  - with the APIs answering, every percentage and rupee figure on screen is
 *    one the API sent, formatted the way any reader would;
 *  - the greeting follows the IST clock even on a device in another zone;
 *  - the verdict-changes heading states the number of change cards it lists;
 *  - the weekly review opens with its results scorecard (PR-002): red flags,
 *    then what could not be checked, then the lines, every figure one the row
 *    sent, and never the scoreboard it replaced;
 *  - the brief's "Before the open" (PR-003) shows each market figure the
 *    server wrote with its as-of date, names the failed ones and gives them
 *    no number;
 *  - the portfolio screen (SA-051) says "Capital added", "In stocks" and
 *    "Cash" with shares adding to 100, dates every share price it shows, and
 *    draws the same money in the Nifty only through values the server sent:
 *    a missing one breaks the line, and an unavailable Nifty reads so;
 *  - the watchlist (FIX-032) sends only the stock added or removed, never its
 *    whole list, and then shows the list the server answers.
 */
import { describe, it, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import path from 'node:path';
import { launch, stopAnimations, answerDelay, countRequests, answered, ORIGIN, REPO, FRONTEND, CDN_FILES, CONTENT_TYPES } from './chat_harness.mjs';

const API_PREFIXES = ['/ui/', '/auth/', '/portfolio', '/history/', '/delivery/', '/discovery/',
                      '/analyse', '/ws/', '/ops/', '/scheduler', '/analytics', '/prompts', '/health'];

// The sample tickers and company names, read from the repository's fixture
// module (not SA_FRONTEND_ROOT's) so the test cannot drift from what demo mode
// shows, and an older copy of the screens is checked against the same set.
const FIXTURE_SRC = readFileSync(path.join(REPO, 'src', 'frontend', 'prototypes', 'demo-fixtures.js'), 'utf8');
const SAMPLE_SYMS = [...new Set([...FIXTURE_SRC.matchAll(/sym:'([A-Z&-]+)'/g)].map(m => m[1]))];
const SAMPLE_NAMES = [...new Set([...FIXTURE_SRC.matchAll(/name:'([^']+)'/g)].map(m => m[1]))]
  .filter(n => /\s/.test(n));   // company names ("Tata Motors"), not single words

const PCT = /[+\-−]?\d[\d,]*(?:\.\d+)?\s?%/g;
const RUPEE = /₹\s?\d[\d,]*(?:\.\d+)?/g;
const INDEX_LEVEL = /\b\d{1,2},\d{3}(?:\.\d+)?\b/g;   // 22,847 · 24,850.10

function json(body, status = 200) {
  return { status, contentType: 'application/json', body: JSON.stringify(body) };
}

// An answer a case holds back until it calls open(): the case decides what has
// happened by then, however slow the machine is.
function gate() {
  let open;
  const opened = new Promise((resolve) => { open = resolve; });
  return { open, opened };
}

const MEMBER = { user_id: 'u-ravi', email: 'ravi@example.test', display_name: 'Ravi Kumar', role: 'member' };
const OWNER = { user_id: 'primary', email: 'owner@example.test', display_name: 'Meera Rao', role: 'owner' };

/**
 * Open the app. plan.api maps an API path (no query) to a response object or
 * a function (url) -> response; plan.user is /auth/me's user; plan.query is
 * the page's query string; plan.time / plan.timezoneId fix the clock.
 */
async function openApp(browser, plan = {}) {
  const context = await browser.newContext({
    serviceWorkers: 'block',
    viewport: plan.viewport || { width: 1280, height: 900 },
    timezoneId: plan.timezoneId || 'Asia/Kolkata',
  });
  await stopAnimations(context);
  await countRequests(context);
  if (plan.time) await context.clock.setFixedTime(new Date(plan.time));
  const calls = [];
  const unplanned = [];
  const api = { '/auth/me': json({ user: plan.user || MEMBER }), ...(plan.api || {}) };
  await context.route('**/*', async (route) => {
    const url = route.request().url();
    if (url.startsWith(ORIGIN + '/')) {
      const u = new URL(url);
      if (u.pathname === '/' || u.pathname === '/index.html') {
        return route.fulfill({ status: 200, contentType: 'text/html',
                               body: readFileSync(path.join(FRONTEND, 'index.html')) });
      }
      const isStatic = /\.(jsx?|html|css|json|png|svg|ico)$/.test(u.pathname);   // portfolio.jsx is not /portfolio
      if (!isStatic && API_PREFIXES.some(p => u.pathname.startsWith(p))) {
        calls.push(u.pathname + u.search);
        await answerDelay();
        const answer = api[u.pathname];
        if (answer === undefined) {
          unplanned.push(u.pathname);
          return route.fulfill(json({ detail: 'not in this test plan' }, 503));
        }
        return route.fulfill(typeof answer === 'function' ? await answer(u, route.request()) : answer);
      }
      const name = decodeURIComponent(u.pathname.slice(1));
      const file = path.join(FRONTEND, name);
      if (!name || name.includes('..') || !existsSync(file)) return route.fulfill({ status: 404, body: 'not found' });
      return route.fulfill({ status: 200, body: readFileSync(file),
                             contentType: CONTENT_TYPES[path.extname(file)] || 'application/octet-stream' });
    }
    for (const [pattern, rel] of CDN_FILES) {
      if (pattern.test(url)) {
        return route.fulfill({ status: 200, body: readFileSync(path.join(REPO, 'node_modules', rel)),
                               contentType: 'text/javascript',
                               headers: { 'Access-Control-Allow-Origin': '*' } });
      }
    }
    return route.abort('blockedbyclient');   // fonts and anything else outside
  });
  if (!plan.signedOut) {
    await context.addInitScript(() => { localStorage.setItem('sa_auth_token', 'test-session'); });
  }
  // PORT-UI-1: the portfolio's holdings rows and sections are folded until tapped. The older
  // cases read what those hold, so every fold that appears is opened, as a member would tap it;
  // `plan.keepFolded` leaves them as they load, for the cases about the folding itself.
  if (!plan.keepFolded) {
    await context.addInitScript(() => {
      const openAll = () => document.querySelectorAll(
        '.pf-fold-head[aria-expanded="false"], .pf-hold-row[aria-expanded="false"]').forEach(b => b.click());
      new MutationObserver(openAll).observe(document, { childList: true, subtree: true });
    });
  }
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  page.on('dialog', (d) => d.dismiss());
  await page.goto(`${ORIGIN}/${plan.query || ''}`);
  if (plan.signedOut) await page.getByPlaceholder('you@example.com').waitFor({ timeout: 30000 });
  else await page.locator('h1').first().waitFor({ timeout: 30000 });   // the hero: React and Babel are up
  // OPS-003: a page left animating holds a CPU for as long as its case waits.
  const animating = await page.evaluate(() => document.getAnimations().length);
  if (animating) {
    await context.close();   // not left running beside the other cases
    assert.fail(`${animating} animations still run on the page (OPS-003)`);
  }
  return { context, page, calls, unplanned, errors };
}

// Wait until bootstrap settled (either way) and the user is known. Bounded
// and not itself an assertion, so an older copy of the screens (which has
// neither flag) still reaches the checks that matter.
async function settled(page) {
  await page.waitForFunction(() => window.__apiState && window.__apiState !== 'loading' && window.saUser,
                             null, { timeout: 8000 }).catch(() => {});
  await page.waitForTimeout(600);
  await answered(page);
}

async function greeting(page) {
  return (await page.locator('h1').first().innerText()).split('\n')[0].trim();
}

async function visibleText(page) {
  return page.evaluate(() => document.body.innerText);
}

async function goTo(page, screen) {
  await page.evaluate((s) => window.__auditNav(s), screen);
  await page.waitForTimeout(700);
  await answered(page);
}

// Every view a member can reach (PR-040: Today, Portfolio, Ask, and Settings
// in the account menu), with the text each one shows.
async function memberViews(page) {
  const views = {};
  for (const tab of ['Digest', 'Weekly', 'Alerts', 'Brief']) {     // the brief panel on Today
    await page.getByRole('button', { name: tab, exact: true }).click();
    await page.waitForTimeout(600);
    await answered(page);
    views[`today/${tab}`] = await visibleText(page);
  }
  for (const tab of ["Today's market", 'This month', 'Watchlist', 'Trending']) {
    await page.getByRole('button', { name: tab }).first().click();
    await page.waitForTimeout(600);
    await answered(page);
    views[`home/${tab}`] = await visibleText(page);
  }
  await page.getByRole('button', { name: 'Open assistant' }).click();
  await page.waitForTimeout(400);
  views['home/chat'] = await visibleText(page);
  await page.keyboard.press('Escape');
  for (const screen of ['portfolio', 'settings']) {
    await goTo(page, 'home');
    await goTo(page, screen);
    views[screen] = await visibleText(page);
  }
  return views;
}

let browser;
before(async () => { browser = await launch(); });
after(async () => { await browser?.close(); });

// Two cases run at a time (OPS-003): each has its own browser context, nothing a
// case changes is shared, most of a case is waiting, and the build box has two
// CPUs. test() collects them; the suite at the end of this file runs them.
const CASES = [];
let suiteBuilt = false;
function test(name, ...rest) {   // name, node:test's options if any, the body
  assert.ok(!suiteBuilt, `"${name}" would not run: add it above the suite at the end of this file`);
  assert.equal(typeof rest.at(-1), 'function', `"${name}" has no body to run`);
  CASES.push([name, ...rest]);
}

test('the fixture module is read: the invariants below have sample values to look for', () => {
  assert.ok(SAMPLE_SYMS.length >= 8, SAMPLE_SYMS.join(','));
  assert.ok(SAMPLE_SYMS.includes('MARUTI'));
  assert.ok(SAMPLE_NAMES.includes('Tata Motors'), SAMPLE_NAMES.join(','));
});

test('with every market API failing, no figure, ticker, company or invented name is shown', async () => {
  const { context, page, errors } = await openApp(browser, {
    user: MEMBER,
    api: { '/ui/bootstrap': json({ detail: 'down' }, 500) },   // every other market API: 503
  });
  try {
    await settled(page);
    const home = await visibleText(page);
    const views = await memberViews(page);
    views.home = home;
    for (const [view, text] of Object.entries(views)) {
      assert.deepEqual(text.match(PCT) || [], [], `${view}: a percentage no API sent`);
      assert.deepEqual(text.match(RUPEE) || [], [], `${view}: a rupee figure no API sent`);
      assert.deepEqual(text.match(INDEX_LEVEL) || [], [], `${view}: an index level no API sent`);
      for (const sym of SAMPLE_SYMS) {
        assert.ok(!new RegExp(`(^|[^A-Z])${sym.replace(/[-&]/g, '\\$&')}([^A-Z]|$)`).test(text),
                  `${view}: sample ticker ${sym}`);
      }
      for (const name of SAMPLE_NAMES) assert.ok(!text.includes(name), `${view}: sample company ${name}`);
      assert.ok(!/Aditi/.test(text), `${view}: Aditi`);
    }
    // ...and each screen says so instead of going blank.
    assert.match(home, /Market data unavailable/);
    assert.match(views["home/Today's market"], /Today's market is unavailable right now/);
    assert.match(views["home/Today's market"], /Nifty 50\s+Unavailable right now/i);
    assert.match(views['home/This month'], /This month's market is unavailable right now/);
    assert.match(views['home/Watchlist'], /Your watchlist is unavailable right now/);
    assert.match(views['home/Trending'], /Trending is unavailable right now/);
    assert.match(views.portfolio, /Your portfolio is unavailable right now/);
    for (const tab of ['Digest', 'Weekly', 'Alerts', 'Brief']) {
      assert.match(views[`today/${tab}`], /Couldn't load this/, tab);
    }
    // The Agents page (the owner's since PR-040) and Learn (removed) are in
    // member_screens.test.mjs.
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

// A day of real-looking API answers, each value distinct so the page's
// figures can be traced back to one.
const N50 = { name: 'Nifty 50', value: 25123.45, changePct: -0.42, asOf: '2026-10-12' };
const RANGE_1M = { index: 'Nifty 50', range: '1M', label: '1 month', points: [24210.5, 24660.25, 25123.45],
                   change: 3.77, value: 25123.45, asOf: '2026-10-12', from: '2026-09-12' };
const QWATCH = { sym: 'QWATCHX', name: 'Qwatch Industries', price: 1234.5, change: 2.51, score: 0.61,
                 verdict: 'BUY', trend: 'up', hasData: true };
const QUNPRICED = { sym: 'QNOPRICE', name: 'Qnoprice Ltd', price: 0.0, change: 0.0, score: 0.5,
                    verdict: 'NEUTRAL', trend: 'flat', hasData: false };
const AGENT = { key: 'fundamentals', name: 'Fundamentals', icon: '📈', weight: 0.2, enabled: true,
                desc: 'Revenue and margins.', beginner: 'Whether the company makes more money.' };

function liveApi(overrides = {}) {
  return {
    '/ui/bootstrap': json({
      AGENTS: [AGENT], TICKERS: [QWATCH, QUNPRICED], WATCHLIST: ['QWATCHX', 'QNOPRICE'],
      MARKET_TODAY: { pulse: 'Mixed signals', oneLiner: 'Qwatch guided higher.', autoChange: 0.37,
                      drivers: [], sectorChange: [{ name: 'Auto', pct: 0.37 }],
                      freshness: { label: 'Updated 2h ago', runAt: null, isStale: false } },
      MARKET_MONTH: { pulse: 'Mixed signals', oneLiner: 'No analyses this month yet.', drivers: [],
                      agentVotes: [], freshness: { label: 'No data yet', runAt: null, isStale: true } },
      NIFTY50: N50, NIFTY_AUTO_HISTORY: [], TRENDING: [], SUGGESTIONS: [], CATEGORIES: [],
      CHAT_SEEDS: ['How is my portfolio doing?'], AGENT_TASK_FLAGS: {},
      _fetchedAt: '2026-10-13T03:30:00+00:00', _liveData: true,
    }),
    '/ui/nifty-ranges': json(RANGE_1M),
    '/ui/watchlist': json({ watchlist: ['QWATCHX', 'QNOPRICE'], tickers: [QWATCH, QUNPRICED] }),
    '/ui/trending': json({ trending: [], all: [] }),
    '/ui/learnings': json({ items: [] }),
    '/ui/agents': json({ agents: [AGENT] }),
    ...overrides,
  };
}

test('with the APIs answering, every figure on screen is one an API sent', async () => {
  // ...including a sector index whose fetch failed (pct null since PR-001)
  const boot = JSON.parse(liveApi()['/ui/bootstrap'].body);
  boot.MARKET_TODAY.sectorChange.push({ name: 'IT', pct: null });
  const { context, page, errors } = await openApp(browser, {
    user: MEMBER, api: liveApi({ '/ui/bootstrap': json(boot) }) });
  try {
    await settled(page);
    const allowed = await page.evaluate(({ n50, range, q, agent }) => {
      const pct = (v) => (v >= 0 ? '+' : '') + v.toFixed(2) + '%';
      return {
        // the sector move, and the agent's weight as the Agents page states it
        pct: [pct(n50.changePct), pct(range.change), pct(q.change), pct(0.37),
              (agent.weight * 100).toFixed(0) + '%'],
        rupee: ['₹' + q.price.toLocaleString('en-IN', { minimumFractionDigits: 2 })],
        level: [range.value.toLocaleString('en-IN', { maximumFractionDigits: 2 }),
                q.price.toLocaleString('en-IN', { minimumFractionDigits: 2 })],
      };
    }, { n50: N50, range: RANGE_1M, q: QWATCH, agent: AGENT });
    const views = await memberViews(page);
    const seen = new Set();
    for (const [view, text] of Object.entries(views)) {
      for (const m of text.match(PCT) || []) {
        assert.ok(allowed.pct.includes(m.replace('−', '-').replace(/\s/g, '')), `${view}: ${m} was not sent`);
        seen.add(m);
      }
      for (const m of text.match(RUPEE) || []) assert.ok(allowed.rupee.includes(m), `${view}: ${m} was not sent`);
      for (const m of text.match(INDEX_LEVEL) || []) assert.ok(allowed.level.includes(m), `${view}: ${m} was not sent`);
      assert.ok(!/Aditi/.test(text), view);
    }
    // the screens did render the API's figures (the check above is not vacuous)
    assert.ok(seen.has('-0.42%') && seen.has('+3.77%') && seen.has('+2.51%'), [...seen].join(' '));
    // the hero's market line names its date; the index box its level and date
    const home = views["home/Today's market"];
    assert.match(home, /Nifty 50 -0\.42% on 12 Oct\./);
    assert.match(home, /25,123\.45/);
    assert.match(home, /as of 12 Oct/);
    // a stock whose price fetch failed and that was never analysed shows dashes
    const watch = views['home/Watchlist'];
    const row = watch.split('\n').findIndex(l => l.includes('QNOPRICE'));
    assert.ok(row >= 0, watch);
    assert.ok(!/0\.50/.test(watch), 'no default 0.50 score for an unanalysed stock');
    assert.match(watch, /Not analysed/);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('a bootstrap that lands after the watchlist opens still fills it; a missing section is unavailable', async () => {
  // /ui/watchlist fails, and bootstrap's answer is held until the tab is open.
  // Bootstrap also leaves out MARKET_MONTH: that pane says unavailable, not "Loading".
  const boot = JSON.parse(liveApi()['/ui/bootstrap'].body);
  delete boot.MARKET_MONTH;
  const held = gate();
  const { context, page, errors } = await openApp(browser, {
    user: MEMBER,
    api: liveApi({
      '/ui/bootstrap': async () => { await held.opened; return json(boot); },
      '/ui/watchlist': json({ detail: 'down' }, 503),
    }),
  });
  try {
    await page.getByRole('button', { name: 'Watchlist' }).first().click();
    assert.equal(await page.evaluate(() => window.__apiState), 'loading',
                 'bootstrap is still in flight when the tab is open');
    held.open();
    await page.waitForFunction(() => window.__apiState === 'ready', null, { timeout: 15000 });
    await page.waitForTimeout(800);
    const watch = await visibleText(page);
    assert.match(watch, /QWATCHX/, 'the watchlist shows bootstrap\'s stocks once it lands');
    assert.match(watch, /₹1,234\.50/);
    await page.getByRole('button', { name: 'This month' }).first().click();
    await page.waitForTimeout(500);
    const month = await visibleText(page);
    assert.match(month, /This month's market is unavailable right now/);
    assert.ok(!/Loading this month/.test(month), month);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('the watchlist sends only the change and shows the list the server answers (FIX-032)', async () => {
  // The server's list gains QNEWCO after the page read its own (a shelf idea
  // promoted elsewhere). A whole list from the page would not carry it; the
  // change does not need to. The page then shows the server's list.
  const QNEWCO = { sym: 'QNEWCO', name: 'Qnewco Ltd', price: 0.0, change: 0.0, score: 0.5,
                   verdict: 'NEUTRAL', trend: 'flat', hasData: false };
  const rows = { QWATCHX: QWATCH, QNOPRICE: QUNPRICED, QNEWCO };
  let server = ['QWATCHX', 'QNOPRICE'];
  const puts = [];
  const { context, page, errors } = await openApp(browser, {
    user: MEMBER,
    api: liveApi({
      '/ui/watchlist': (u, req) => {
        if (req.method() === 'PUT') {
          const body = JSON.parse(req.postData() || '{}');
          puts.push(body);
          const add = body.add || [], remove = body.remove || [];
          server = server.filter(s => !remove.includes(s)).concat(add.filter(s => !server.includes(s)));
          return json({ watchlist: server });
        }
        return json({ watchlist: server, tickers: server.map(s => rows[s]) });
      },
    }),
  });
  const table = (sym) => page.locator('.ticker-table-wrap tbody tr', { hasText: sym });
  try {
    await settled(page);
    await page.getByRole('button', { name: 'Watchlist' }).first().click();
    await table('QNOPRICE').waitFor({ timeout: 10000 });
    await answered(page);     // the tab's own read of the list is in before the list changes
    server = [...server, 'QNEWCO'];
    await table('QNOPRICE').getByTitle('Remove from watchlist').click();
    await table('QNEWCO').waitFor({ timeout: 10000 });
    assert.deepEqual(puts, [{ remove: ['QNOPRICE'] }]);
    assert.equal(await table('QNOPRICE').count(), 0);
    assert.equal(await table('QWATCHX').count(), 1);

    await page.getByRole('button', { name: 'Add ticker' }).click();
    await page.getByPlaceholder('e.g. TVSMOTORS').fill('qnoprice');
    await page.getByRole('button', { name: 'Add', exact: true }).click();
    await table('QNOPRICE').waitFor({ timeout: 10000 });
    assert.deepEqual(puts[1], { add: ['QNOPRICE'] });
    for (const sym of ['QWATCHX', 'QNEWCO']) assert.equal(await table(sym).count(), 1, sym);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('the greeting uses the signed-in name and the IST clock, never "Aditi"', async () => {
  for (const [time, zone, expected] of [
    ['2026-10-13T09:00:00+05:30', 'America/New_York', 'Good morning, Ravi.'],      // 23:30 there
    ['2026-10-13T13:00:00+05:30', 'America/Los_Angeles', 'Good afternoon, Ravi.'], // 00:30 there
    ['2026-10-13T19:30:00+05:30', 'Asia/Tokyo', 'Good evening, Ravi.'],
  ]) {
    const { context, page, errors } = await openApp(browser, { user: MEMBER, api: liveApi(), time, timezoneId: zone });
    try {
      await settled(page);
      assert.equal(await greeting(page), expected, `${time} in ${zone}`);
      assert.ok(!(await visibleText(page)).includes('Aditi'));
      assert.equal((await page.locator('.nav-avatar').textContent()).trim(), 'RK');
      assert.deepEqual(errors, []);
    } finally { await context.close(); }
  }
  const { context, page } = await openApp(browser, {
    user: { ...MEMBER, display_name: '' }, api: liveApi(), time: '2026-10-13T09:00:00+05:30' });
  try {
    await settled(page);
    assert.equal(await greeting(page), 'Good morning.');
  } finally { await context.close(); }
});

const OPERATOR = ['Operator', 'Agents', 'Analytics', 'Logs', 'RL Monitor'];

async function operatorSurface(page) {
  const out = {};
  out.topNav = await page.locator('.nav-top-pill button').allTextContents();
  out.operatorMenu = await page.locator('.sa-operator-menu').count();
  // the Tweaks panel used to open when a host page sent this message (gone, PR-040)
  await page.evaluate(() => window.postMessage({ type: '__activate_edit_mode' }, '*'));
  await page.waitForTimeout(300);
  out.tweaks = await page.locator('.twk-panel').count();
  // the owner's operator code arrives after /auth/me; a member's never does
  await page.waitForFunction(() => window.saOperatorState !== 'loading', null, { timeout: 30000 });
  await goTo(page, 'agents');
  out.cardControls = await page.locator('.sa-tune-control').count();
  const card = page.locator('.card', { hasText: 'Fundamentals' }).first();
  if (await card.count()) {
    await card.click();
    await page.waitForTimeout(400);
  }
  // controls any version of the drawer has: the weight slider and the plug button
  out.slider = await page.locator('aside input[type="range"]').count();
  out.plugButton = await page.getByRole('button', { name: /^(Unplug|Plug in)$/ }).count();
  out.drawerControls = await page.locator('aside .sa-tune-control').count();
  await goTo(page, 'logs');
  // Today's tab bar is on screen only when the app fell back to Today
  out.screenAfterLogs = await page.getByRole('button', { name: "Today's market" }).count();
  return out;
}

test('a member sees no operator menu, screen, tuning control or Tweaks', async () => {
  const { context, page, errors } = await openApp(browser, { user: MEMBER, api: liveApi() });
  try {
    await settled(page);
    const s = await operatorSurface(page);
    for (const label of OPERATOR) {
      assert.ok(!s.topNav.some(t => t.includes(label)), `nav ${label}: ${s.topNav}`);
    }
    assert.equal(s.operatorMenu, 0);
    assert.equal(s.tweaks, 0);
    assert.equal(s.slider, 0, 'weight slider');
    assert.equal(s.plugButton, 0, 'plug button');
    assert.equal(s.cardControls, 0, 'plug toggles on the cards');
    assert.equal(s.drawerControls, 0, 'task toggles in the drawer');
    assert.equal(s.screenAfterLogs, 1, 'navigating a member to logs lands on Today');
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
  // the phone menu, where the operator entries used to be listed
  const phone = await openApp(browser, { user: MEMBER, api: liveApi(), viewport: { width: 390, height: 860 } });
  try {
    await settled(phone.page);
    await phone.page.locator('.nav-hamburger button').last().click();
    const menu = await phone.page.locator('.mobile-menu').innerText();
    for (const label of OPERATOR) assert.ok(!menu.toLowerCase().includes(label.toLowerCase()), `menu ${label}`);
    assert.match(menu, /Settings/);
    const bottom = await phone.page.locator('.mobile-bottom-nav').innerText();
    for (const label of OPERATOR) assert.ok(!bottom.includes(label), bottom);
  } finally { await phone.context.close(); }
});

test('the owner sees the Operator menu and the tuning controls; no Tweaks for anyone', async () => {
  const { context, page, errors } = await openApp(browser, {
    user: OWNER, api: liveApi({ '/ui/logs/stream': json({ detail: 'Owner only.' }, 403) }) });
  try {
    await settled(page);
    const s = await operatorSurface(page);
    assert.equal(s.operatorMenu, 1);
    assert.ok(s.topNav.some(t => t.includes('Operator')), s.topNav);
    assert.equal(s.tweaks, 0);
    assert.equal(s.slider, 1, 'weight slider');
    assert.equal(s.plugButton, 1, 'plug button');
    assert.equal(s.screenAfterLogs, 0, 'the owner reaches the logs screen');
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
  const phone = await openApp(browser, { user: OWNER, api: liveApi(), viewport: { width: 390, height: 860 } });
  try {
    await settled(phone.page);
    await phone.page.locator('.nav-hamburger button').last().click();
    const menu = await phone.page.locator('.mobile-menu').innerText();
    for (const label of ['Agents', 'Analytics', 'Logs', 'RL Monitor']) assert.ok(menu.includes(label), `menu ${label}`);
  } finally { await phone.context.close(); }
});

test('the learnings section shows dated verdict changes and no money figure, even from an old server', async () => {
  const legacy = {
    // what /ui/learnings sent before PR-001: a server not yet redeployed
    summary: { missedGain: 18420, avoidedLoss: 6180, realizedLoss: 0, accuracyVsAgent: 0.62, actionsReviewed: 2 },
    patterns: [{ id: 'p1', label: 'Correct verdict calls this period', rate: 0.5, kind: 'good', detail: '1 of 2' }],
    items: [{ id: 'turned-bullish-qwatchx', kind: 'turned-bullish', severity: 'low', sym: 'QWATCHX',
              title: 'QWATCHX: SELL → BUY', when: '2026-10-10', what: 'Orders picked up.',
              detail: 'Score moved +0.21 → now BUY', cost: 'Score moved +0.21 → now BUY', costValue: 2100,
              lesson: 'When score crosses 0.70+, QWATCHX has shown sustained upside. Watch agent weights.',
              action: 'Review agent details', agentSnapshot: [{ n: 'Fundamentals', v: 0.72 }] }],
  };
  const { context, page, errors } = await openApp(browser, {
    user: MEMBER, api: liveApi({ '/ui/learnings': json(legacy),
                                 '/portfolio': json({ holdings: [] }) }) });
  try {
    await settled(page);
    await page.waitForFunction(() => window.__learningsLive === true);
    await goTo(page, 'portfolio');
    const text = await visibleText(page);       // innerText applies CSS capitals
    assert.match(text, /Recent changes of view/i);
    assert.match(text, /QWATCHX: SELL → BUY/);
    assert.match(text, /2026-10-10/);
    for (const gone of ['Missed gain', 'Avoided loss', 'Realized loss', 'agent agreement', 'Your patterns',
                        'Watch agent weights', 'Review agent details', '18,420', '6,180', '62%']) {
      assert.ok(!text.toLowerCase().includes(gone.toLowerCase()), gone);
    }
    // the only rupee figures are the empty portfolio's own zeros from /portfolio
    assert.deepEqual((text.match(RUPEE) || []).filter(m => m !== '₹0'), []);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

// The section's heading counts verdict changes only: its number is the change
// cards shown, a full list (the server's cap) is called the most recent, and a
// forecast miss is listed under its own heading and never counted.
const vChange = (sym, prev, cur, when, kind) => ({
  id: `${kind}-${sym.toLowerCase()}-${when}`, kind, severity: 'low', sym, title: `${sym}: ${prev} → ${cur}`,
  when, what: 'Orders picked up.', detail: `Score moved +0.10 → now ${cur}`, agentSnapshot: [] });
const fMiss = (sym, when) => ({
  id: `rl-${sym.toLowerCase()}-${when}`, kind: 'forecast-miss', severity: 'high', sym,
  title: `RL flag: model bias on ${sym}`, when, what: 'Agent fundamentals flagged as primary miss.',
  detail: 'Miss type: model_bias', agentSnapshot: [] });
const QSYMS = ['QALPHA', 'QBRAVO', 'QCHARLIE', 'QDELTA', 'QECHO', 'QFOXTROT', 'QGOLF', 'QHOTEL', 'QINDIA', 'QJULIET'];

async function learningsSection(items, since = null) {
  const { context, page, errors } = await openApp(browser, {
    user: MEMBER, api: liveApi({ '/ui/learnings': json({ items, since }), '/portfolio': json({ holdings: [] }) }) });
  try {
    await settled(page);
    await page.waitForFunction(() => window.__learningsLive === true);
    await goTo(page, 'portfolio');
    const text = await page.locator('.sa-learnings').innerText();   // CSS capitals on the eyebrows
    const [before, after = ''] = text.split(/latest forecast misses/i);
    const titles = (s) => s.split('\n').map(l => l.trim()).filter(l => /^Q[A-Z]+: [A-Z ]+ → [A-Z ]+$/.test(l));
    const flags = (s) => s.split('\n').filter(l => /^RL flag: /.test(l.trim()));
    return { text, changeCards: titles(before), missesBefore: flags(before), missCards: flags(after),
             missHeading: text.length !== before.length, errors };
  } finally { await context.close(); }
}

test('the verdict-changes heading counts the change cards it lists, never a forecast miss', async () => {
  const mixed = await learningsSection([
    vChange('QALPHA', 'NEUTRAL', 'BUY', '2026-10-13', 'bullish'),
    vChange('QBRAVO', 'BUY', 'SELL', '2026-10-10', 'turned-bearish'),
    vChange('QCHARLIE', 'SELL', 'BUY', '2026-10-09', 'turned-bullish'),
    fMiss('QDELTA', '2026-10-11'), fMiss('QECHO', '2026-10-08')]);
  const stated = Number(mixed.text.match(/(\d+) changes? in the analysed stocks/)?.[1]);
  assert.equal(stated, mixed.changeCards.length, mixed.text);
  assert.equal(stated, 3);
  assert.deepEqual(mixed.missesBefore, [], 'no forecast miss among the changes');
  assert.equal(mixed.missCards.length, 2);
  assert.deepEqual(mixed.errors, []);

  const full = await learningsSection(QSYMS.map((s, i) =>
    vChange(s, 'NEUTRAL', 'BUY', `2026-10-${String(13 - i).padStart(2, '0')}`, 'bullish')));
  assert.match(full.text, /The 10 most recent changes in the analysed stocks/);
  assert.ok(!/^10 changes/m.test(full.text), 'a full list is the newest ten, not all of them');
  assert.equal(full.changeCards.length, 10);
  assert.equal(full.missHeading, false);

  const one = await learningsSection([vChange('QALPHA', 'BUY', 'NEUTRAL', '2026-10-13', 'neutral')]);
  assert.match(one.text, /1 change in the analysed stocks/);
  assert.equal(one.changeCards.length, 1);

  // With no change the heading says since when the analyses have been looking (FIX-010)
  const missesOnly = await learningsSection([fMiss('QDELTA', '2026-10-11'), fMiss('QECHO', '2026-10-08')],
                                            '2026-09-16');
  assert.match(missesOnly.text, /No changes of view since 16 Sept?/);
  assert.ok(!/in the analysed stocks/.test(missesOnly.text), 'no bare claim about every analysed stock');
  assert.equal(missesOnly.changeCards.length, 0);
  assert.equal(missesOnly.missCards.length, 2);
  const noHistory = await learningsSection([fMiss('QDELTA', '2026-10-11')]);
  assert.match(noHistory.text, /No changes of view recorded yet/);
});

// The verdict changes depend on the viewer (FIX-010): signed out, the page
// loads the shared stocks' changes; signing in fetches them again as the
// member, whose own holding then appears without a reload.
test('signing in fetches the verdict changes again as the new viewer', async () => {
  const shared = vChange('QSHARED', 'SELL', 'BUY', '2026-10-12', 'turned-bullish');
  const own = vChange('QMYOWN', 'BUY', 'SELL', '2026-10-13', 'turned-bearish');
  const asked = [];
  const { context, page, errors } = await openApp(browser, { user: MEMBER, signedOut: true, api: liveApi({
    '/auth/login': json({ token: 'fresh-session', user: MEMBER }),
    '/portfolio': json({ holdings: [] }),
    '/ui/learnings': (_u, req) => {
      const signedIn = /^Bearer fresh-session$/.test(req.headers()['authorization'] || '');
      asked.push(signedIn);
      return json({ items: signedIn ? [own, shared] : [shared], since: '2026-09-16' });
    } }) });
  try {
    await page.getByPlaceholder('you@example.com').fill(MEMBER.email);
    await page.locator('input[type=password]').first().fill('pw-for-the-test');
    await page.locator('form button[type=submit]').first().click();
    await page.locator('h1').first().waitFor({ timeout: 30000 });
    await settled(page);
    await page.waitForFunction(() => (window.PORTFOLIO_LEARNINGS?.items || []).length === 2, null,
                               { timeout: 8000 });
    await goTo(page, 'portfolio');
    const text = await page.locator('.sa-learnings').innerText();
    assert.match(text, /QMYOWN: BUY → SELL/, 'the member\'s own change, after sign-in');
    assert.match(text, /2 changes in the analysed stocks/);
    assert.deepEqual(asked, [false, true], 'once signed out at load, once as the member');
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

// The verdict changes name the viewer's own holdings (FIX-010), so they never
// outlive the viewer on a shared tab: not after sign-out, not when the next
// account's own fetch fails, not when the previous viewer's answer comes late.
const SECOND = { user_id: 'u-second', email: 'second@example.test', display_name: 'Second Member', role: 'member' };

async function signOutThenIn(page, user) {
  await page.getByRole('button', { name: 'Account' }).click();     // Sign out is in the account menu (PR-040)
  await page.getByRole('button', { name: 'Sign out' }).first().click();
  await page.getByPlaceholder('you@example.com').waitFor({ timeout: 30000 });
  const atLogin = await page.evaluate(() => window.PORTFOLIO_LEARNINGS);
  await page.getByPlaceholder('you@example.com').fill(user.email);
  await page.locator('input[type=password]').first().fill('pw-for-the-test');
  await page.locator('form button[type=submit]').first().click();
  await page.locator('h1').first().waitFor({ timeout: 30000 });
  return atLogin;
}

test('signing out drops the verdict changes; a failed fetch for the next account shows none', async () => {
  const own = vChange('QMYOWN', 'BUY', 'SELL', '2026-10-13', 'turned-bearish');
  const asked = [];
  const { context, page, errors } = await openApp(browser, { user: MEMBER, api: liveApi({
    '/auth/logout': json({ ok: true }),
    '/auth/login': json({ token: 'second-session', user: SECOND }),
    '/portfolio': json({ holdings: [] }),
    '/ui/learnings': (_u, req) => {
      const first = (req.headers()['authorization'] || '') === 'Bearer test-session';
      asked.push(first ? 'first viewer' : 'next viewer');
      return first ? json({ items: [own], since: '2026-09-16' }) : json({ detail: 'unavailable' }, 503);
    } }) });
  try {
    await settled(page);
    await page.waitForFunction(() => window.__learningsLive === true);
    await goTo(page, 'portfolio');
    assert.match(await page.locator('.sa-learnings').innerText(), /QMYOWN: BUY → SELL/);
    const atLogin = await signOutThenIn(page, SECOND);
    assert.equal(atLogin, null, 'the list is dropped at sign-out');
    for (let i = 0; i < 40 && asked.length < 2; i++) await page.waitForTimeout(100);
    await page.waitForTimeout(400);
    await goTo(page, 'portfolio');
    assert.ok(!(await visibleText(page)).includes('QMYOWN'), 'the previous viewer\'s holding is not shown');
    assert.equal(await page.locator('.sa-learnings').count(), 0);
    assert.deepEqual(asked, ['first viewer', 'next viewer']);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('an answer for the previous viewer that arrives after the next sign-in is discarded', async () => {
  const own = vChange('QMYOWN', 'BUY', 'SELL', '2026-10-13', 'turned-bearish');
  const held = gate();
  let lateAnswerAsked = false;
  let lateAnswerSent = false;
  const { context, page, errors } = await openApp(browser, { user: MEMBER, api: liveApi({
    '/auth/logout': json({ ok: true }),
    '/auth/login': json({ token: 'second-session', user: SECOND }),
    '/portfolio': json({ holdings: [] }),
    '/ui/learnings': async (_u, req) => {
      if ((req.headers()['authorization'] || '') !== 'Bearer test-session') {
        return json({ detail: 'unavailable' }, 503);
      }
      lateAnswerAsked = true;
      await held.opened;                              // in flight until after the next sign-in
      lateAnswerSent = true;
      return json({ items: [own], since: '2026-09-16' });
    } }) });
  try {
    await settled(page);
    for (let i = 0; i < 80 && !lateAnswerAsked; i++) await page.waitForTimeout(100);
    assert.ok(lateAnswerAsked, 'the first viewer\'s answer is in flight at sign-out');
    await signOutThenIn(page, SECOND);
    held.open();
    for (let i = 0; i < 80 && !lateAnswerSent; i++) await page.waitForTimeout(100);
    assert.ok(lateAnswerSent, 'the slow answer was delivered during the test');
    await page.waitForTimeout(800);
    await goTo(page, 'portfolio');
    assert.equal(await page.evaluate(() => window.PORTFOLIO_LEARNINGS), null);
    assert.ok(!(await visibleText(page)).includes('QMYOWN'), 'the previous viewer\'s holding is not shown');
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('demo mode is explicit: ?demo=1 shows the samples under a banner and asks no market API', async () => {
  const { context, page, calls, errors } = await openApp(browser, { user: MEMBER, query: '?demo=1' });
  try {
    await settled(page);
    assert.equal(await page.evaluate(() => window.__apiState), 'demo');
    const text = await visibleText(page);
    assert.match(text, /Sample data — the market figures and portfolio here are not live/);
    assert.match(text, /24,850/);                       // the fixture's Nifty 50 level
    for (const p of ['/ui/bootstrap', '/ui/nifty-ranges', '/ui/learnings']) {
      assert.ok(!calls.some(c => c.startsWith(p)), `${p} called in demo mode`);
    }
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
  // ...and without the switch the samples are not even defined
  const plain = await openApp(browser, { user: MEMBER, api: { '/ui/bootstrap': json({}, 500) } });
  try {
    await settled(plain.page);
    assert.equal(await plain.page.evaluate(() => window.saDemoFixtures), undefined);
    assert.equal(await plain.page.locator('.sa-demo-banner').count(), 0);
  } finally { await plain.context.close(); }
});

// -- PR-002: the weekly review opens with the results scorecard ------------------

// A real row's sessions and sentences, printed by the Python builder
// (core/portfolio/results.py) for idle cash in a rising Nifty, ten sales of
// which three have no grade, and one sale this week; one line of each kind.
const SCORECARD = {
  week: '2026-W10', sessions: { count: 5, first: '2026-03-02', last: '2026-03-06' },
  lines: [
    { kind: 'red_flag', text: 'Behind the Nifty: over the last 4 weeks the portfolio made +0.0% against +10.0% for the same money in the Nifty (10.0 points behind; red line 3).' },
    { kind: 'unchecked', text: 'Selling too early: could not check. 3 of 10 sales have no 30-session grade; the share is between 40% and 70% (red line 60%).' },
    { kind: 'line', label: 'Closed trades', text: 'This week: 1 trade · 1 won (100%) · average win +12.0% · expectancy +12.0% per trade, before costs.' },
    { kind: 'check', status: 'clear', text: 'Holding period: positions closed this week were held a median of 12 sessions (red line: under 10).' },
  ],
};
const WEEKLY = {
  date: '2026-03-08', kind: 'weekly_review', headline: 'Idle cash cost ten points against the Nifty.',
  allocation: [], concentration_flags: [], laggards: [], switch_candidates: [], switch_suggestions: [],
  scoreboard: { counts: { EXIT: 2 }, checked: 9, correct: 7 },   // the replaced scoreboard: never shown
  scorecard: SCORECARD,
};

async function openWeekly(review) {
  const app = await openApp(browser, { user: MEMBER,
                                       api: { '/delivery/weekly/latest': json(review) } });
  await settled(app.page);
  await goTo(app.page, 'inbox');
  await app.page.getByRole('button', { name: 'Weekly', exact: true }).click();
  await app.page.getByText(review.headline).waitFor({ timeout: 10000 });
  return app;
}

test('the weekly review opens with its scorecard: red flags, then what could not be checked', async () => {
  const { context, page, errors } = await openWeekly(WEEKLY);
  try {
    const text = await visibleText(page);
    const at = (s) => { const i = text.indexOf(s); assert.ok(i >= 0, `missing "${s}" in:\n${text}`); return i; };
    assert.ok(at('Red flag · Behind the Nifty') < at('Could not check · Selling too early'));
    assert.ok(at('Could not check · Selling too early') < at('This week: 1 trade'));
    assert.ok(at('This week: 1 trade') < at(WEEKLY.headline), 'the results come before the headline');
    assert.ok(at('red line: under 10') > at('This week: 1 trade'), 'clear checks come last');
    assert.ok(!/judged calls right|7\/9/.test(text), 'the old scoreboard is not shown');
    const sent = JSON.stringify(SCORECARD);
    for (const m of text.match(PCT) || []) assert.ok(sent.includes(m), `${m} was not sent`);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('a weekly review whose scorecard failed says so; one stored before it shows none', async () => {
  let app = await openWeekly({ ...WEEKLY, scorecard: null });
  try {
    assert.match(await visibleText(app.page), /Results could not be computed this week\./);
  } finally { await app.context.close(); }
  const before = { ...WEEKLY };
  delete before.scorecard;
  app = await openWeekly(before);
  try {
    const text = await visibleText(app.page);
    assert.ok(!/results ·|could not be computed|judged calls right/i.test(text), text);
    assert.deepEqual(app.errors, []);
  } finally { await app.context.close(); }
});

// -- SA-050: the weekly allocation is a share of total equity, cash included ------

test('the weekly allocation shows each sector and cash as shares of total equity', async () => {
  // core.delivery.weekly for the 11 Oct shape (tests/unit/test_sizing_rule_sa050.py)
  const review = { ...WEEKLY, cash_pct: 81.0,
                   allocation: [{ sector: 'banking', weight_pct: 13.4 },
                                { sector: 'capital_goods', weight_pct: 5.6 }] };
  const openFold = async (app) => {
    await app.page.getByRole('button', { name: /Sector allocation/ }).click();
    return visibleText(app.page);
  };
  let app = await openWeekly(review);
  try {
    const text = await openFold(app);
    assert.match(text, /banking\s*13\.4%/);
    assert.match(text, /capital_goods\s*5\.6%/);
    assert.match(text, /cash\s*81\.0%/);
    assert.ok(!/over-concentrated/.test(text), text);
    assert.deepEqual(app.errors, []);
  } finally { await app.context.close(); }
  const before = { ...review };              // stored before SA-050: no cash share
  delete before.cash_pct;
  app = await openWeekly(before);
  try {
    const text = await openFold(app);
    assert.match(text, /banking\s*13\.4%/);
    assert.ok(!/cash\s*\d/.test(text), text);
    assert.deepEqual(app.errors, []);
  } finally { await app.context.close(); }
});

// -- PR-003: the brief's "Before the open" ---------------------------------------

// The sentences core.delivery.brief writes for the fixture Yahoo frames in
// tests/unit/test_overnight_freshness_pr003.py (brief of Tue 13 Oct): Nasdaq's
// fetch failed and USD/INR had one session, so both are only named.
const BRIEF = {
  date: '2026-10-13', kind: 'morning_brief', headline: 'Markets steady before the open.',
  advisor_flags: [], overnight: [], earnings_soon: [], discovery_adds: [], ipo_watch: [], lockin_flags: [],
  before_the_open: [
    { label: 'Nasdaq Composite', ticker: '^IXIC', status: 'unavailable', reason: 'fetch failed' },
    { label: 'Hang Seng', ticker: '^HSI', status: 'closed', as_of: '2026-10-12' },
  ],
  before_the_open_lines: [
    'S&P 500 5,829.00 (+0.50%), as of Mon 12 Oct',
    'Nikkei 225 38,805.00 (-0.50%), as of Tue 13 Oct',
    'Brent crude $75.11 (+1.50%), as of Tue 13 Oct',
    'US 10-year yield 4.13% (+3 bp), as of Mon 12 Oct',
  ],
  before_the_open_unavailable: ['Nasdaq Composite', 'USD/INR'],
};

async function openBrief(brief) {
  const app = await openApp(browser, { user: MEMBER,
                                       api: { '/delivery/brief/latest': json(brief) } });
  await settled(app.page);
  await goTo(app.page, 'inbox');
  await app.page.getByText(brief.headline).waitFor({ timeout: 10000 });
  return app;
}

test('the brief lists each overnight market figure with its date and names the failed ones', async () => {
  const { context, page, errors } = await openBrief(BRIEF);
  try {
    await page.getByRole('button', { name: /Before the open/ }).click();
    const text = await visibleText(page);
    for (const line of BRIEF.before_the_open_lines) assert.ok(text.includes(line), `missing "${line}" in:\n${text}`);
    assert.match(text, /Unavailable: Nasdaq Composite, USD\/INR\./);
    assert.ok(!/Hang Seng/.test(text), 'a market closed today is neither shown nor called unavailable');
    assert.ok(!/(Nasdaq Composite|USD\/INR)[^\n,.]*\d/.test(text), 'no number for a failed figure');
    const sent = JSON.stringify(BRIEF.before_the_open_lines);
    for (const m of text.match(PCT) || []) assert.ok(sent.includes(m), `${m} was not sent`);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

// FIX-088: the total on both screens says whether it is the whole book or only
// the open holdings; one stored before the server said counted holdings only.
test('the brief and the digest say what their gain covers', async () => {
  for (const [basis, whole] of [['equity', true], ['holdings', false], [undefined, false]]) {
    const total = { portfolio_value: 420000, total_pnl_pct: 5, basis };
    const { context, page, errors } = await openApp(browser, { user: MEMBER, api: {
      '/delivery/brief/latest': json({ ...BRIEF, portfolio: total }),
      '/portfolio/digest/latest': json({ ...DIGEST, ...total }),
    } });
    try {
      await settled(page);
      await goTo(page, 'inbox');
      await page.getByText(BRIEF.headline).waitFor({ timeout: 10000 });
      let text = await visibleText(page);
      assert.equal(/since inception/i.test(text), whole, `brief, ${basis}:\n${text}`);
      assert.equal(/open holdings/i.test(text), !whole, `brief, ${basis}:\n${text}`);
      await page.getByRole('button', { name: 'Digest', exact: true }).click();
      await page.getByText(/EOD digest/i).first().waitFor({ timeout: 10000 });
      text = await visibleText(page);
      assert.equal(/total P&L/i.test(text), whole, `digest, ${basis}:\n${text}`);
      assert.equal(/open holdings/i.test(text), !whole, `digest, ${basis}:\n${text}`);
      assert.deepEqual(errors, []);
    } finally { await context.close(); }
  }
});

// FIX-100: each tab draws its own answer. The panel used to draw the newly
// tapped tab's view with the data of the tab before, once, ahead of "Loading…":
// an "EOD digest" with the brief's date and "0 holdings". Every node the panel
// adds is recorded, since that drawing does not last.
test('a tab just tapped shows only "Loading…" until its own answer arrives', async () => {
  const holds = {};
  const held = (answer) => () => new Promise((resolve) => { holds.release = () => resolve(json(answer)); });
  const { context, page, errors } = await openApp(browser, { user: MEMBER, api: {
    '/delivery/brief/latest': json(BRIEF),
    '/portfolio/digest/latest': held(DIGEST),
    '/delivery/weekly/latest': held({}),
    '/delivery/alerts': held({ alerts: [] }),
  } });
  try {
    await settled(page);
    await goTo(page, 'inbox');
    await page.getByText(BRIEF.headline).waitFor({ timeout: 10000 });
    await page.evaluate(() => {
      window.__drawn = [];
      new MutationObserver((changes) => {
        for (const change of changes) for (const node of change.addedNodes) window.__drawn.push(node.textContent);
      }).observe(document.querySelector('.sa-inbox-panel'), { childList: true, subtree: true });
    });
    const panel = page.locator('.sa-inbox-panel');   // the market box below says "Loading…" too
    // "Weekly review" is the view's heading; "Weekly" alone is also the tab's own button
    for (const [tab, arrived] of [['Digest', /EOD digest/], ['Weekly', /Weekly review/], ['Alerts', /No alerts recorded yet/]]) {
      await page.evaluate(() => { window.__drawn = []; });
      holds.release = null;
      await page.getByRole('button', { name: tab, exact: true }).click();
      await panel.getByText('Loading…', { exact: true }).waitFor({ timeout: 10000 });
      assert.deepEqual(await page.evaluate(() => window.__drawn), ['Loading…'], `drawn on the tap of ${tab}`);
      // the request reaches this process after the screen says "Loading…"
      for (let i = 0; i < 100 && !holds.release; i++) await page.waitForTimeout(100);
      assert.ok(holds.release, `${tab} asked for its own answer`);
      holds.release();
      await panel.getByText(arrived).waitFor({ timeout: 10000 });
    }
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('a brief stored before the market line shows no "Before the open"', async () => {
  const before = { ...BRIEF };
  delete before.before_the_open;
  delete before.before_the_open_lines;
  delete before.before_the_open_unavailable;
  const { context, page, errors } = await openBrief(before);
  try {
    assert.ok(!/Before the open/.test(await visibleText(page)));
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

// -- PR-008: the brief opens with "Your stocks", in the text brief's order --------

// The brief as GET /delivery/brief/latest sends it. tests/unit/
// test_brief_your_stocks_pr008.py renders this same file as text and HTML,
// checks their order, and checks the server writes these heads and notes.
const BRIEF_STOCKS = JSON.parse(readFileSync(path.join(REPO, 'tests', 'fixtures', 'pr008_brief.json'), 'utf8'));

test('the brief opens with "Your stocks", then the market, in the text brief\'s order', async () => {
  const { context, page, errors } = await openBrief(BRIEF_STOCKS);
  try {
    const text = await visibleText(page);
    // core.delivery.brief.SECTION_ORDER after the hero: the user's companies, then the market.
    const titles = [/Your stocks/i, /Needs attention/i, /Before the open/, /Market news/,
                    /Market conditions/, /Ideas being researched/, /IPOs open now/, /Lock-in expiries/];
    const at = titles.map((re) => {
      const i = text.search(re);
      assert.ok(i >= 0, `${re} missing in:\n${text}`);
      return i;
    });
    assert.deepEqual(at, [...at].sort((a, b) => a - b), `out of order:\n${text}`);
    assert.ok(text.indexOf(BRIEF_STOCKS.headline.slice(0, 40)) < at[0], 'the headline comes first');
    // Inside "Your stocks", open: each line's head, what happened and the case
    // clause in the server's order, then its note, then the results due.
    const ys = BRIEF_STOCKS.your_stocks;
    const seg = text.slice(at[0], at[1]);
    const marks = [...ys.items.flatMap((i) => [i.head, i.what, i.case].filter(Boolean)),
                   ...ys.notes, 'Results due'];
    let from = 0;
    for (const m of marks) {
      const i = seg.indexOf(m, from);
      assert.ok(i >= from, `"${m}" missing or out of order in:\n${seg}`);
      from = i + m.length;
    }
    assert.ok(!/Earnings this week|Overnight news/.test(text), 'the old section names are gone');
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

// -- SA-051: the portfolio against the Nifty, with honest labels -------------------

// /portfolio/performance for the card's two-deposit example
// (tests/unit/test_portfolio_vs_nifty_sa051.py): ₹10,00,000 on 5 Jan at Nifty
// 100, ₹2,00,000 on 19 Jan at 125, valued on 6 Feb at Nifty 110.
const SINCE = { available: true, from: null, to: '2026-02-06', portfolio_pct: 3.33, nifty_pct: 6.33,
                gap_points: -3.0, portfolio_value: 1240000.0, nifty_value: 1276000.0, deposits: 1200000.0,
                first_deposit: '2026-01-05', gap_inr: -36000.0 };
// PORT-UI-3: the server's comparison (core/portfolio/compare_view.py), figures worked in
// tests/unit/test_compare_view_portui3.py: since the start you +3.33%, the Nifty 50 +6.33%, the Sensex
// +19.17%; the same-size line needs lists the server has not stored. The week and the other periods are
// longer than this book's three valuations.
const cmpLine = (pct, reason = null) => ({ available: pct != null && pct[pct.length - 1] != null, pct: pct || [], reason });
const cmpGaps = (you, other) => other.map((v, i) => (v == null || you[i] == null ? null : Number((you[i] - v).toFixed(4))));
function cmpPeriod(dates, lines) {
  const out = { available: true, from: dates[0], to: dates[dates.length - 1], dates, lines: {}, gaps: {} };
  for (const [k, v] of Object.entries(lines)) out.lines[k] = Array.isArray(v) ? cmpLine(v) : v;
  for (const k of ['nifty', 'sensex', 'size']) out.gaps[k] = cmpGaps(out.lines.you.pct, out.lines[k].pct);
  return out;
}
function cmpMatrix(periods) {
  const m = { you: {}, nifty: {}, sensex: {}, size: {} };
  for (const [name, per] of Object.entries(periods)) {
    for (const k of Object.keys(m)) {
      if (!per.available) { m[k][name] = { available: false, reason: per.reason }; continue; }
      const ln = per.lines[k];
      m[k][name] = ln.available
        ? { available: true, pct: ln.pct[ln.pct.length - 1], gap_points: k === 'you' ? null : per.gaps[k][per.gaps[k].length - 1] }
        : { available: false, reason: ln.reason };
    }
  }
  return m;
}
const NO_SIZE = { available: false, pct: [0, null, null], reason: 'the size index lists are not stored yet' };
const YOUNGER = { available: false, reason: 'younger' };
const COMPARE_PERIODS = {
  '1W': YOUNGER, '1M': YOUNGER, '3M': YOUNGER,
  Start: cmpPeriod(['2026-01-05', '2026-01-19', '2026-02-06'], {
    you: [0, 0.8333, 3.3333], nifty: [0, 20.8333, 6.3333], sensex: [0, 8.3333, 19.1667], size: NO_SIZE }),
};
const COMPARE = { lines: ['you', 'nifty', 'sensex', 'size'], periods: COMPARE_PERIODS, matrix: cmpMatrix(COMPARE_PERIODS) };
const PERF = {
  cash: 1009600.0, capital_in: 1200000.0, market_value: 230400.0, total_equity: 1240000.0,
  in_stocks_pct: 18.6, cash_pct: 81.4, realized_pnl: 0.0, unrealized_pnl: 40000.0, total_return_pct: 3.33,
  day_change_pct: 0.25, as_of: '2026-02-06', autopilot: true, benchmark: 'Nifty 50',
  history: [
    { date: '2026-01-05', total_equity: 1000000.0, capital_in: 1000000.0, nifty_value: 1000000.0 },
    { date: '2026-01-19', total_equity: 1210000.0, capital_in: 1200000.0, nifty_value: 1450000.0 },
    { date: '2026-02-06', total_equity: 1240000.0, capital_in: 1200000.0, nifty_value: 1276000.0 },
  ],
  vs_nifty: SINCE,
  compare: COMPARE,
  ranges: Object.fromEntries(['1W', '1M', '3M', '6M', '1Y', 'All'].map(k => [k, { ...SINCE, from: '2026-01-05' }])),
  range_points: { '1W': 5, '1M': 22, '3M': 66, '6M': 132, '1Y': 252, 'All': 1000000 },
  closed_trades: { count: 10, known: 10, unknown: 0, wins: 6, losses: 4, win_rate_pct: 60.0,
                   avg_win_pct: 3.0, avg_loss_pct: -10.0, expectancy_pct: -2.2, basis: 'before costs' },
};

const HELD = { symbol: 'WELCORP', sector: 'metals', qty: 80, adj_qty: 80, avg_buy_price: 2600.0,
               adj_avg_price: 2600.0, buy_date: '2026-01-19', last_close: 2880.0,
               last_close_date: '2026-02-06', pnl_pct: 10.77 };
const DIGEST = { date: '2026-02-06', escalations: [],
                 holdings: [{ symbol: 'WELCORP', verdict: 'HOLD', reason: 'WELCORP closed at ₹2,880.00, inside its band.' }] };
const BOUGHT = { txn_id: 'b1', date: '2026-01-19', ts: '2026-01-19T11:10:00+00:00', user_id: 'primary',
                 symbol: 'WELCORP', side: 'BUY', qty: 80, price: 2600.0, value: 208000.0, cash_before: 1217600.0,
                 cash_after: 1009600.0, holding_qty_after: 80, source: 'autopilot', verdict: 'ADD' };

// FIX-102: the pause in goTo() is 0.7 s; these answers take 2 s and the screen is still read whole.
test('a screen is read once its answers are in, however late they come', async () => {
  const late = (answer) => async () => { await new Promise((resolve) => setTimeout(resolve, 2000)); return answer; };
  const { context, page, errors } = await openApp(browser, { user: OWNER, api: liveApi({
    '/ui/watchlist': late(json({ detail: 'down' }, 503)),
    '/portfolio': late(json({ holdings: [HELD], watchlist: [] })),
    '/portfolio/digest/latest': json(DIGEST),
    '/portfolio/performance': json(PERF),
    '/portfolio/transactions': json({ transactions: [BOUGHT] }),
  }) });
  try {
    await settled(page);
    await goTo(page, 'portfolio');
    assert.match(await visibleText(page), /Your holdings/i);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

async function openPortfolio(perf, txns = [BOUGHT]) {
  const app = await openApp(browser, { user: OWNER, api: {
    '/portfolio': json({ holdings: [HELD], watchlist: [] }),
    '/portfolio/digest/latest': json(DIGEST),
    '/portfolio/performance': json(perf),
    '/portfolio/transactions': json({ transactions: txns }),
  } });
  await settled(app.page);
  await goTo(app.page, 'portfolio');
  await app.page.getByText(/Your holdings/i).first().waitFor({ timeout: 10000 });
  return app;
}

test('the portfolio opens with "are we beating the Nifty?", then says where the money is', async () => {
  const { context, page, errors } = await openPortfolio(PERF);
  try {
    const text = await visibleText(page);
    assert.ok(!/Invested/i.test(text), 'no "Invested"');
    // one sentence first (3.3333 - 6.3333 = 3.0 points behind), then the value and the date of the prices
    assert.match(await page.locator('.pf-cmp-headline').innerText(), /^You are 3\.0 points behind the Nifty 50 since the start\.$/);
    assert.match(await page.locator('.pf-cmp-value').innerText(), /Worth ₹12,40,000\s+·\s+\+3\.3% for you, \+6\.3% for the Nifty 50\s+·\s+prices of 6 Feb 2026/);
    // where the money is: shares adding to 100, the profit and costs folded in
    assert.match(text, /Where the money is/);
    assert.match(text, /1 stock\s*₹2,30,400 · 18\.6%/);
    assert.match(text, /Cash\s*₹10,09,600 · 81\.4%/);
    assert.match(text, /Money put in\s*₹12,00,000/);
    assert.match(text, /Total return\s*\+₹40,000 \(\+3\.3%\)/);
    assert.equal(await page.locator('.pf-hero-section').count(), 0, 'the dark hero is gone');
    // the same money in the Nifty is a line on the chart, and the old sentence is gone
    assert.equal(await page.locator('polyline.pf-cmp-line-nifty').count(), 1);
    assert.equal(await page.locator('polyline.pf-cmp-line-you').count(), 1);
    assert.ok(!/If this had been in the Nifty/.test(text));
    // the closed-trade record: a majority of winners and a negative expectancy
    assert.match(text, /Closed trades · before costs/i);
    assert.match(text, /Win rate\s*60%\s*6 won, 4 lost/i);
    assert.match(text, /Average win\s*\+3\.0%/i);
    assert.match(text, /Average loss\s*-10\.0%/i);
    assert.match(text, /Expectancy\s*-2\.2%\s*per trade/i);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

// PORT-UI-4: every buy by month against the Nifty 50 (GET /portfolio/buys, asked for on the first tap)
const BUYS = { as_of: '2026-02-06', benchmark: 'Nifty 50', n: 3, unpriced: 1,
  verdict: { state: 'too_early', matured: 1, needed: 30, sessions: 30, pct: null, nifty_pct: null, gap: null },
  months: [
    { month: '2026-01', n: 2, unpriced: 1, sold: 0, ahead: 1, matured: 0, pct: 18.25, nifty_pct: 6.5, gap: 11.75, buys: [
      { symbol: 'QHELD', bought: '2026-01-19', status: 'held', sold_on: null, matured: false, pct: 18.25, nifty_pct: 6.5, gap: 11.75, reason: null },
      { symbol: 'QBLIND', bought: '2026-01-12', status: 'held', sold_on: null, matured: false, pct: null, nifty_pct: null, gap: null, reason: 'no recent price' } ] },
    { month: '2025-12', n: 1, unpriced: 0, sold: 1, ahead: 0, matured: 1, pct: -12.4, nifty_pct: 2.1, gap: -14.5, buys: [
      { symbol: 'QSOLD', bought: '2025-12-03', status: 'sold', sold_on: '2026-01-07', matured: true, pct: -12.4, nifty_pct: 2.1, gap: -14.5, reason: null } ] },
  ] };

async function openBuys(answer) {
  const asked = [];
  const { context, page, errors } = await openApp(browser, {
    user: OWNER, keepFolded: true,
    api: {
      '/portfolio': json({ holdings: [HELD], watchlist: [] }),
      '/portfolio/digest/latest': json(DIGEST),
      '/portfolio/performance': json(PERF),
      '/portfolio/transactions': json({ transactions: [BOUGHT] }),
      '/portfolio/buys': (url) => { asked.push(url); return answer(asked.length); },
    },
  });
  await settled(page);
  await goTo(page, 'portfolio');
  await page.getByText(/Your holdings/i).first().waitFor({ timeout: 10000 });
  return { context, page, errors, asked, fold: page.locator('.pf-fold-buys') };
}

test('the newer-picks row asks for nothing until it is tapped, then says too early and opens to the stocks', async () => {
  const { context, page, errors, asked, fold } = await openBuys(() => json(BUYS));
  try {
    assert.equal(asked.length, 0);
    await fold.locator('.pf-fold-head').click();
    await fold.locator('.pf-buys-verdict').waitFor();
    const text = await fold.innerText();
    assert.match(text, /Too early to judge/);
    assert.match(text, /It takes 30 buys made at least 30 trading days ago\. 1 so far/);
    assert.match(text, /January 2026/);
    assert.match(text, /2 buys · 1 not counted/);
    assert.match(text, /11\.8 points ahead/);
    assert.match(text, /QHELD/);                                  // the newest month is open
    assert.match(text, /not counted: no recent price/);
    assert.doesNotMatch(text, /QSOLD/);                           // the older one waits for a tap
    assert.match(text, /could not be valued and is in none of the figures/);
    assert.match(text, /Dividends are added to the stocks; the Nifty 50 figure is without them/);
    // a buy too young to judge is not coloured as a win or a loss
    assert.equal(await fold.locator('.pf-buys-row').first().locator('.pf-buys-gap').getAttribute('data-tone'), null);
    await fold.locator('.pf-buys-head').nth(1).click();
    const open = await fold.innerText();
    assert.match(open, /QSOLD/);
    assert.match(open, /sold 7 Jan/);
    assert.match(open, /-12\.4%/);
    assert.match(open, /14\.5 points behind/);
    assert.equal(await fold.locator('.pf-buys-row', { hasText: 'QSOLD' }).locator('.pf-buys-gap').getAttribute('data-tone'), 'behind');
    // closing and opening again does not ask twice
    await fold.locator('.pf-fold-head').click();
    await fold.locator('.pf-fold-head').click();
    assert.equal(asked.length, 1);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('the newer-picks verdict speaks in points once the server judged', async () => {
  const judged = { ...BUYS, verdict: { state: 'behind', matured: 34, needed: 30, sessions: 30, pct: 1.2, nifty_pct: 4.3, gap: -3.1 } };
  const { context, fold } = await openBuys(() => json(judged));
  try {
    await fold.locator('.pf-fold-head').click();
    await fold.locator('.pf-buys-verdict').waitFor();
    const text = await fold.locator('.pf-buys-verdict').innerText();
    assert.match(text, /The picks are 3\.1 points behind the Nifty 50/);
    assert.match(text, /Over the 34 buys made at least 30 trading days ago: \+1\.2%, the Nifty 50 \+4\.3%/);
    assert.doesNotMatch(text, /Too early/);
    assert.doesNotMatch(text, /left out/);
  } finally { await context.close(); }
});

test('the newer-picks verdict says how many old enough buys it had to leave out', async () => {
  const judged = { ...BUYS, verdict: { state: 'ahead', matured: 31, left_out: 2, needed: 30, sessions: 30, pct: 5.2, nifty_pct: 3.1, gap: 2.1 } };
  const { context, fold } = await openBuys(() => json(judged));
  try {
    await fold.locator('.pf-fold-head').click();
    await fold.locator('.pf-buys-verdict').waitFor();
    assert.match(await fold.locator('.pf-buys-verdict').innerText(), /2 more could not be valued and are left out/);
  } finally { await context.close(); }
});

test('with no Nifty 50 to compare with the newer-picks verdict says so and gives no points', async () => {
  const none = { ...BUYS, verdict: { state: 'unavailable', matured: 0, left_out: 40, needed: 30, sessions: 30, pct: null, nifty_pct: null, gap: null },
    months: [{ month: '2026-01', n: 1, unpriced: 1, sold: 0, ahead: 0, matured: 0, pct: null, nifty_pct: null, gap: null, buys: [
      { symbol: 'QHELD', bought: '2026-01-19', status: 'held', sold_on: null, matured: true, pct: null, nifty_pct: null, gap: null, reason: 'no Nifty 50 price for a needed day' } ] }] };
  const { context, errors, fold } = await openBuys(() => json(none));
  try {
    await fold.locator('.pf-fold-head').click();
    await fold.locator('.pf-buys-verdict').waitFor();
    const text = await fold.innerText();
    assert.match(text, /The Nifty 50 could not be read/);
    assert.doesNotMatch(text, /Too early|points/);
    assert.match(text, /not counted: no Nifty 50 price for a needed day/);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('a newer-picks stock valued at an older close says that day, one valued today does not', async () => {
  const old = JSON.parse(JSON.stringify(BUYS));
  old.months[0].buys[0].priced_on = '2026-01-27';
  old.months[0].buys.push({ symbol: 'QFRESH', bought: '2026-01-05', status: 'held', sold_on: null, matured: false, priced_on: null, pct: 2.0, nifty_pct: 1.0, gap: 1.0, reason: null });
  const { context, fold } = await openBuys(() => json(old));
  try {
    await fold.locator('.pf-fold-head').click();
    await fold.locator('.pf-buys-verdict').waitFor();
    assert.match(await fold.locator('.pf-buys-row', { hasText: 'QHELD' }).innerText(), /priced at the close of 27 Jan/);
    assert.doesNotMatch(await fold.locator('.pf-buys-row', { hasText: 'QFRESH' }).innerText(), /priced at/);
  } finally { await context.close(); }
});

test('a newer-picks answer that fails shows no figure and can be asked for again', async () => {
  const { context, fold } = await openBuys((n) => (n === 1 ? json({ detail: 'boom' }, 500) : json(BUYS)));
  try {
    await fold.locator('.pf-fold-head').click();
    await fold.getByRole('button', { name: 'Try again' }).waitFor();
    assert.doesNotMatch(await fold.innerText(), /%|points|QHELD/);
    await fold.getByRole('button', { name: 'Try again' }).click();
    await fold.locator('.pf-buys-verdict').waitFor();
    assert.match(await fold.innerText(), /QHELD/);
  } finally { await context.close(); }
});

test('the side-by-side matrix shows each line, the points ahead or behind, and why a figure is missing', async () => {
  const { context, page, errors } = await openPortfolio(PERF);
  try {
    const rows = await page.locator('.pf-cmp-table tbody tr').evaluateAll(
      trs => trs.map(tr => [...tr.children].map(c => c.innerText.replace(/\s+/g, ' ').trim())));
    assert.deepEqual(rows.map(r => r[0]), ['You', 'Nifty 50', 'Sensex', 'Same-size companies']);
    assert.deepEqual(rows[0].slice(1), ['— too new', '— too new', '— too new', '+3.3%']);
    assert.equal(rows[1][4], '+6.3% you -3.0');                        // 3.3333 - 6.3333
    assert.equal(rows[2][4], '+19.2% you -15.8');                      // 3.3333 - 19.1667
    assert.equal(rows[3][4], '— unavailable');                         // no size lists stored: no figure
    assert.equal(await page.locator('.pf-cmp-table td.pf-cmp-na').last().getAttribute('title'), 'the size index lists are not stored yet');
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('the holdings table explains the words it shows: the review’s actions, or the research view', async () => {
  // A holding the daily review decided: its actions are explained, with what autopilot does with them.
  const reviewed = await openPortfolio(PERF);
  try {
    const text = await visibleText(reviewed.page);
    for (const word of [/Hold: keep it/, /Add: buy more/, /Trim: sell part/, /Exit: sell all/, /Switch: sell all of it/,
                        /Not reviewed:/, /With autopilot on, Add, Trim, Exit and Switch become paper trades/]) assert.match(text, word);
    assert.ok(!/Neutral: no clear case/.test(text), 'no research view is on screen, so none is explained');
  } finally { await reviewed.context.close(); }
  // No review row for the holding: the table shows the research view, so that is what is explained.
  const app = await openApp(browser, { user: OWNER, api: {
    '/ui/bootstrap': json({ TICKERS: [{ sym: 'WELCORP', name: 'Welspun Corp', hasData: true, verdict: 'NEUTRAL',
                                        score: 0.5, price: 2880, change: 0 }] }),
    '/portfolio': json({ holdings: [HELD], watchlist: [] }),
    '/portfolio/digest/latest': json({ date: '2026-02-06', escalations: [], holdings: [] }),
    '/portfolio/performance': json(PERF),
    '/portfolio/transactions': json({ transactions: [] }),
  } });
  try {
    await settled(app.page);
    await goTo(app.page, 'portfolio');
    await app.page.getByText(/Your holdings/i).first().waitFor({ timeout: 10000 });
    const text = await visibleText(app.page);
    assert.match(await app.page.locator('.pf-hold', { hasText: 'WELCORP' }).first().innerText(), /NEUTRAL/);
    assert.match(text, /Neutral: no clear case either way\./);
    assert.ok(!/Trim: sell part/.test(text), 'no review action is on screen, so none is explained');
  } finally { await app.context.close(); }
});

test('every price on the portfolio screen shows its date', async () => {
  const { context, page, errors } = await openPortfolio(PERF);
  try {
    const text = await visibleText(page);
    // PORT-UI-3: the answer says the date of the prices it worked from; the cash and the other money figures are live
    assert.match(text, /prices of 6 Feb 2026/);
    const row = await page.locator('.pf-hold', { hasText: 'WELCORP' }).innerText();
    assert.match(row, /₹2,600\.00\s*first bought 19 Jan 2026/);
    assert.match(row, /₹2,880\.00\s*on 6 Feb 2026/);
    assert.match(text, /From the review of 6 Feb 2026: its prices are that day's closes\./);
    assert.match(text, /80 @ ₹2,600\.00 on 19 Jan 2026/);
    // every share price shown (₹ with paise) is dated on its own line or the
    // one under it, or sits in the review card its date heads
    const dated = /\d{1,2} [A-Z][a-z]{2} 20\d\d|review of/;
    const lines = text.split('\n');
    for (const [i, line] of lines.entries()) {
      if (!/₹[\d,]+\.\d\d/.test(line)) continue;
      const near = lines.slice(Math.max(0, i - 3), i + 2).join(' ');
      assert.ok(dated.test(near), `undated price: ${line}`);
    }
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('an unavailable Nifty reads unavailable: no line, no gap, no figure', async () => {
  const bad = { available: false, pct: [0, null, null], reason: 'no Nifty 50 close for a needed day' };
  const periods = { ...COMPARE_PERIODS, Start: cmpPeriod(['2026-01-05', '2026-01-19', '2026-02-06'], {
    you: [0, 0.8333, 3.3333], nifty: bad, sensex: [0, 8.3333, 19.1667], size: NO_SIZE }) };
  const { context, page, errors } = await openPortfolio({ ...PERF, compare: { ...COMPARE, periods, matrix: cmpMatrix(periods) } });
  try {
    assert.match(await page.locator('.pf-cmp-headline').innerText(),
                 /The Nifty 50 comparison since the start is unavailable \(no Nifty 50 close for a needed day\)\./);
    const value = await page.locator('.pf-cmp-value').innerText();
    assert.ok(!/for the Nifty 50/.test(value), value);
    assert.equal(await page.locator('polyline.pf-cmp-line-nifty').count(), 0);
    assert.equal(await page.locator('polyline.pf-cmp-line-you').count(), 1);
    const chip = page.locator('.pf-cmp-chip', { hasText: 'Nifty 50' });
    assert.equal(await chip.isDisabled(), true);
    assert.match(await chip.innerText(), /unavailable/);
    assert.ok(!/behind|ahead/.test(await page.locator('.pf-cmp-headline').innerText()));
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('a missing Nifty value breaks the line; it is never bridged', async () => {
  const dates = ['2026-01-05', '2026-01-12', '2026-01-19', '2026-01-26', '2026-02-02'];
  const periods = { ...COMPARE_PERIODS, Start: cmpPeriod(dates, {
    you: [0, 0.1, 0.2, 0.3, 0.4], nifty: { available: true, pct: [0, 1.0, null, 3.0, 4.0], reason: null },
    sensex: NO_SIZE, size: NO_SIZE }) };
  const { context, page, errors } = await openPortfolio({ ...PERF, compare: { ...COMPARE, periods, matrix: cmpMatrix(periods) } });
  try {
    const lines = page.locator('polyline.pf-cmp-line-nifty');
    assert.equal(await lines.count(), 2);
    const xs = async (k) => (await lines.nth(k).getAttribute('points')).split(' ').map(p => Number(p.split(',')[0]));
    const [first, second] = [await xs(0), await xs(1)];
    const step = first[1] - first[0];
    assert.ok(step > 10, 'the points are spread over the plot');
    assert.ok(Math.abs((second[0] - first[1]) - 2 * step) < 0.5, 'the gap spans the missing point: no segment over it');
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

// -- SA-048: realized P&L net of trading costs, and the tax estimate apart ---------

// The ACMESOLAR round trip of tests/unit/test_trading_costs_sa048.py: +₹37,548.93
// before ₹476.42 of costs, +₹37,072.51 after; tax ₹7,797.82 for FY 2026-27.
const PERF_COSTS = { ...PERF, realized_pnl: 37548.93,
  realized: { gross: 37548.93, costs: 476.42, net_of_costs: 37072.51, estimated_costs: 15.35 },
  costs: { charged: 476.42, estimated: 15.35, on_open_positions: 0.0, rates_as_of: '2026-10-31' },
  tax_estimate: { years: [{ year: '2026-27', tax: 7497.9, cess: 299.92, total: 7797.82 }],
                  total: 7797.82, rates_as_of: '2026-10-31', basis: 'estimate' } };
const TRIMMED = { txn_id: 's1', date: '2026-01-26', ts: '2026-01-26T10:00:00+00:00', user_id: 'primary',
                  symbol: 'WELCORP', side: 'SELL', qty: 10, price: 2700.0, value: 27000.0,
                  cash_before: 1009600.0, cash_after: 1036584.65, holding_qty_after: 80,
                  realized_pnl: 1000.0, cost_basis: 2600.0, pnl_pct: 3.85, source: 'autopilot',
                  verdict: 'TRIM', costs: { total: 15.35, estimated: true } };

test('realized P&L reads after costs, with the gain before them and the tax estimate apart', async () => {
  const bought = { ...BOUGHT, costs: { total: 246.68, estimated: false } };
  const { context, page, errors } = await openPortfolio(PERF_COSTS, [TRIMMED, bought]);
  try {
    const text = await visibleText(page);
    assert.match(text, /From sold stocks, after costs\s*\+₹37,549 before ₹476 of costs, partly estimated\s*\+₹37,073/i);
    assert.match(text, /Tax estimate\s*FY 2026-27, not taken from cash\s*₹7,798/i);
    assert.match(text, /costs ₹15 \(estimated\)/);
    assert.match(text, /costs ₹247(?! \(estimated\))/);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('a performance answer from before costs still shows its realized P&L and no tax', async () => {
  const { context, page, errors } = await openPortfolio({ ...PERF, realized_pnl: 1200.0 });
  try {
    const text = await visibleText(page);
    assert.match(text, /Realized P&L\s*\+₹1,200/i);
    assert.ok(!/Tax estimate|before ₹/i.test(text), text);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

// -- PR-045: the trades, the last review's buying, and verdicts that are not trades --

// The 16:30 run of Fri 20 Nov reviews Thu 19 Nov and books at its close.
const DEPLOYMENT = {
  date: '2026-11-19', regime: 'NORMAL', target_share_pct: 80, target_inr: 8000000.0, target_pct: 80.0,
  min_holdings: 20, target_holdings: 25, max_holdings: 30, position_inr: 320000.0, equity: 10000000.0,
  invested_before_pct: 46.1, invested_after_pct: 46.1, holdings_before: 9, holdings_after: 9,
  cash_after: 5390000.0, bought: [], qualifying: 0,
  reasons: ['no further qualifying idea', '9 holdings, below the 20 aimed for: no qualifying idea',
            '4 ideas above entry band', '3 ideas not rated a BUY by the analysis'],
  ideas: [
    { symbol: 'QALPHA', conviction: 0.9, source: 'discovery', outcome: 'band',
      why: '12.4% above entry band (₹410–₹432); needs a fresh deep dive' },
    { symbol: 'QBETA', conviction: 0.88, source: 'discovery', outcome: 'verdict', why: 'analysis verdict NEUTRAL' },
    { symbol: 'QGAMMA', conviction: 0.85, source: 'watchlist', outcome: 'band', why: 'above entry band' },
    { symbol: 'QDELTA', conviction: 0.8, source: 'discovery', outcome: 'verdict', why: 'analysis verdict SELL' },
    { symbol: 'QEPS', conviction: 0.78, source: 'discovery', outcome: 'band', why: 'above entry band' },
    { symbol: 'QZETA', conviction: 0.75, source: 'discovery', outcome: 'band', why: 'above entry band' },
    { symbol: 'QETA', conviction: 0.7, source: 'discovery', outcome: 'verdict', why: 'analysis verdict NEUTRAL' },
  ],
};
const THESIS_BUY = 'Order book of ₹4,000 Cr covers two years of revenue; margins widening.';
const WHY_SOLD = 'WELCORP closed at ₹2,700.00, 5% under its trailing stop.';
const SOLD = { ...TRIMMED, txn_id: 's2', verdict: 'EXIT', holding_qty_after: 0, reason: WHY_SOLD,
               costs: { total: 15.35, estimated: false } };
const DEPLOYED = { ...BOUGHT, txn_id: 'b2', verdict: 'DEPLOY', reason: THESIS_BUY,
                   note: 'deploy_idle_cash: discovery idea, conviction 0.90' };
const OTHER_BUY = { ...BOUGHT, txn_id: 'b3', symbol: 'QOTHER', date: '2026-01-20', ts: '2026-01-20T11:10:00+00:00',
                    verdict: 'DEPLOY', reason: '' };
const HAND_SALE = { ...TRIMMED, txn_id: 's3', symbol: 'QOTHER', date: '2026-01-27', ts: '2026-01-27T10:00:00+00:00',
                    source: 'manual', verdict: '', realized_pnl: -500.0, cost_basis: 2600.0, pnl_pct: -1.92,
                    reason: '', holding_qty_after: 0 };
const VERDICT_BUY = { id: 'bullish-qverd-7', kind: 'bullish', severity: 'low', sym: 'QVERD',
                      title: 'QVERD: NEUTRAL → BUY', when: '2026-11-20', what: 'Composite score 0.58, verdict BUY',
                      detail: 'Score moved +0.02 → now BUY', agentSnapshot: [] };

async function openTrades({ digest = { ...DIGEST, deployment: DEPLOYMENT },
                            txns = [HAND_SALE, OTHER_BUY, SOLD, DEPLOYED], viewport, cases, held = HELD, keepFolded } = {}) {
  const app = await openApp(browser, { user: OWNER, viewport, keepFolded, api: liveApi({
    '/ui/learnings': json({ items: [VERDICT_BUY], since: '2026-10-01' }),
    '/portfolio': json({ holdings: [held], watchlist: [] }),
    '/portfolio/digest/latest': json(digest),
    '/portfolio/performance': json(PERF),
    '/portfolio/transactions': json({ transactions: txns }),
    ...(cases ? { '/portfolio/cases': json({ cases, count: cases.length }) } : {}),
  }) });
  await settled(app.page);
  await app.page.waitForFunction(() => window.__learningsLive === true, null, { timeout: 8000 }).catch(() => {});
  await goTo(app.page, 'portfolio');
  await app.page.getByText(/Your holdings/i).first().waitFor({ timeout: 10000 });
  return app;
}

test('the last review says what it bought, how far from the target, and why it stopped', async () => {
  const { context, page, errors } = await openTrades();
  try {
    const card = await page.locator('.sa-last-buys').innerText();
    // the section's name is on its fold row (PORT-UI-1), the card holds the rest
    assert.match(await page.locator('.pf-fold', { has: page.locator('.sa-last-buys') }).innerText(), /New buys at the last review/i);
    assert.match(card, /The review of 19 Nov 2026: its buys are booked at that day's close\./);
    assert.match(card, /Bought nothing/);
    assert.match(card, /In stocks 46\.1% → 46\.1% of total equity,\s*against a target of 80\.0% \(market mood: Steady\)\. Holdings 9 → 9\./);
    for (const r of DEPLOYMENT.reasons) assert.ok(card.includes(r), r);
    assert.match(card, /QALPHA\s*above its entry band\s*12\.4% above entry band \(₹410–₹432\); needs a fresh deep dive/);
    assert.match(card, /QBETA\s*not rated BUY\s*our view NEUTRAL/);
    // six shown, the seventh behind the button
    assert.ok(!card.includes('QETA'), card);
    await page.getByRole('button', { name: 'Show all 7 ideas' }).click();
    assert.match(await page.locator('.sa-last-buys').innerText(), /QETA\s*not rated BUY/);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('a review that bought names the stocks; a failed one says so; none recorded shows no card', async () => {
  const bought = { ...DEPLOYMENT, bought: ['QALPHA', 'QGAMMA'], invested_after_pct: 52.5, holdings_after: 11,
                   reasons: ['no further qualifying idea'],
                   ideas: [{ ...DEPLOYMENT.ideas[0], outcome: 'bought', why: 'deploy_idle_cash: conviction 0.90' },
                           { ...DEPLOYMENT.ideas[2], outcome: 'bought', why: 'deploy_idle_cash: conviction 0.85' }] };
  let app = await openTrades({ digest: { ...DIGEST, deployment: bought } });
  try {
    const card = await app.page.locator('.sa-last-buys').innerText();
    assert.match(card, /Bought 2: QALPHA, QGAMMA/);
    assert.match(card, /In stocks 46\.1% → 52\.5%/);
    assert.match(card, /Holdings 9 → 11\./);
    assert.ok(!/deploy_idle_cash/.test(card), 'a bought idea shows its label, not the rule note');
    assert.deepEqual(app.errors, []);
  } finally { await app.context.close(); }
  app = await openTrades({ digest: { ...DIGEST, deployment: { date: '2026-11-19', bought: [],
    error: 'deployment failed: boom', reasons: ['deployment failed: boom'] } } });
  try {
    const card = await app.page.locator('.sa-last-buys').innerText();
    assert.match(card, /Nothing bought: deployment failed: boom/);
    assert.ok(!/Why it stopped/i.test(card), card);
    assert.deepEqual(app.errors, []);
  } finally { await app.context.close(); }
  // FIX-097: the step that failed opens new positions; the day's top-up was made before it
  app = await openTrades({ digest: { ...DIGEST, trades: [{ side: 'BUY', symbol: 'QMORE', qty: 9, verdict: 'ADD' }],
    deployment: { date: '2026-11-19', bought: [], error: 'deployment failed: boom', reasons: [] } } });
  try {
    assert.match(await app.page.locator('.sa-last-buys').innerText(),
                 /No new stock\. Bought more of QMORE \(9 shares\): deployment failed: boom/);
    assert.deepEqual(app.errors, []);
  } finally { await app.context.close(); }
  app = await openTrades({ digest: DIGEST });
  try {
    assert.equal(await app.page.locator('.sa-last-buys').count(), 0);
    assert.deepEqual(app.errors, []);
  } finally { await app.context.close(); }
});

test('the trade history shows each trade price, result and reason, ahead of the verdict changes', async () => {
  const { context, page, errors } = await openTrades({ viewport: { width: 390, height: 844 } });
  try {
    const hist = await page.locator('.sa-trade-history').innerText();
    assert.match(await page.locator('.pf-fold', { has: page.locator('.sa-trade-history') }).innerText(), /Trade history/i);
    // the sale: both prices, the result in rupees and per cent, and why
    assert.match(hist, /Sold WELCORP · 10 @ ₹2,700\.00 on 26 Jan 2026 \(average cost ₹2,600\)/);
    assert.match(hist, /Profit \+₹1,000 \(\+3\.9%\) before costs/);
    assert.match(hist, /exit · costs ₹15(?! \(estimated\))/);
    assert.ok(hist.includes(`Why sold: ${WHY_SOLD}`), hist);
    // the purchase and its thesis
    assert.match(hist, /Bought WELCORP · 80 @ ₹2,600\.00 on 19 Jan 2026/);
    assert.match(hist, /new position from idle cash/);
    assert.ok(hist.includes(`Why bought: ${THESIS_BUY}`), hist);
    // a loss, a hand sale, and an autopilot trade with no reason kept
    assert.match(hist, /Sold QOTHER · 10 @ ₹2,700\.00 on 27 Jan 2026 \(average cost ₹2,600\)\s*Loss -₹500 \(-1\.9%\) before costs\s*by you/);
    assert.match(hist, /Why sold: Your own trade\./);
    assert.match(hist, /Why bought: No reason was recorded with this trade\./);
    // the rule note is behind "more"
    assert.ok(!/Rule notes/.test(hist), hist);
    // on a phone the trades come before the verdict changes, and those say they are not trades
    const y = async (sel) => (await page.locator(sel).boundingBox()).y;
    assert.ok(await y('.sa-last-buys') < await y('.sa-trade-history'));
    assert.ok(await y('.sa-trade-history') < await y('.sa-learnings'));
    const learn = await page.locator('.sa-learnings').innerText();
    assert.match(learn, /Our view of a stock is not a trade: a BUY here buys nothing by itself\./);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('tapping a stock in the trade history lists only its trades and what its sales made', async () => {
  const { context, page, errors } = await openTrades();
  try {
    await page.locator('.sa-trade-history').getByRole('button', { name: 'QOTHER' }).first().click();
    let hist = await page.locator('.sa-trade-history').innerText();
    assert.match(hist, /Only QOTHER: 2 trades; 1 sale listed here, -₹500 before costs/);
    assert.ok(!/WELCORP/.test(hist), hist);
    await page.getByRole('button', { name: 'Show every stock' }).click();
    hist = await page.locator('.sa-trade-history').innerText();
    assert.match(hist, /WELCORP/);
    assert.match(hist, /QOTHER/);
    // the full reason and the rule note open on "more"
    await page.locator('.sa-trade-history').getByRole('button', { name: 'more' }).first().click();
    assert.match(await page.locator('.sa-trade-history').innerText(),
                 /Rule notes: a new position from idle cash: discovery idea, confidence 0\.90/);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

// -- PR-046: "Ask why" asks the card's own question; text cut short says so --------

test("a verdict card's Ask why opens the chat with that card's question; Open assistant asks nothing", async () => {
  const asked = [];
  const stream = async (u, req) => {
    asked.push(JSON.parse(req.postData() || '{}').message);
    return { status: 200, contentType: 'text/event-stream',
             body: 'data: {"event":"token","text":"The analysis now weighs the slower demand."}\n\n'
                 + 'data: {"event":"done"}\n\n' };
  };
  const cut = { ...VERDICT_BUY, what: 'Ola Electric hinges on whether the dealer-led pivot can reverse a' };
  const app = await openApp(browser, { user: OWNER, api: liveApi({
    '/ui/learnings': json({ items: [cut], since: '2026-10-01' }),
    '/ui/chat/stream': stream,
    '/portfolio': json({ holdings: [HELD], watchlist: [] }),
    '/portfolio/digest/latest': json(DIGEST),
    '/portfolio/performance': json(PERF),
    '/portfolio/transactions': json({ transactions: [{ ...DEPLOYED, reason: 'Margins widen while the stock trades at 55x, so the' }] }),
  }) });
  const { context, page, errors } = app;
  try {
    await settled(page);
    await page.waitForFunction(() => window.__learningsLive === true, null, { timeout: 8000 }).catch(() => {});
    await goTo(page, 'portfolio');
    await page.locator('.sa-learnings').waitFor({ timeout: 10000 });
    // text the server cut short ends with an ellipsis, not mid-sentence
    assert.match(await page.locator('.sa-learnings').innerText(), /can reverse a…/);
    assert.match(await page.locator('.sa-trade-history').innerText(), /trades at 55x, so the…/);
    // "Open assistant" opens an empty chat
    await page.getByRole('button', { name: 'Open assistant' }).click();
    await page.waitForTimeout(500);
    assert.deepEqual(asked, []);
    await page.locator('.chat-overlay button').first().click();   // close
    await page.waitForTimeout(300);
    // Ask why sends the card's question once, and the answer streams in
    await page.locator('.sa-learnings .sa-ask-why').first().click();
    await page.getByText('The analysis now weighs the slower demand.').waitFor({ timeout: 8000 });
    assert.deepEqual(asked, ['Why did our view of QVERD change from NEUTRAL to BUY on 20 Nov 2026? '
                             + 'Explain in plain words what changed.']);
    assert.match(await page.locator('.chat-overlay').innerText(), /Why did our view of QVERD change from NEUTRAL to BUY/);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

// -- PR-007: the plain words, with the audit text one tap away -------------------

const PLAIN_SALE = {
  did: 'We sold all 10 shares of WELCORP at ₹2,700.00 (review of 26 Jan 2026).',
  why: 'We sold because the price fell to or below our safety limit of ₹2,650.00, the most we let a holding lose.',
  wrong_if: 'We would only buy it back after new research, done after this sale, rates it a buy again.',
  next: 'The money goes back to cash.', source: 'template' };
const PLAIN_REVIEW = {
  did: 'At the review of 19 Nov 2026 we bought nothing new.',
  why: 'No other idea passed all our checks. 4 ideas were priced above the range we planned to pay.',
  wrong_if: 'We buy more once an idea is priced within the range we planned to pay.',
  next: 'We wait rather than chase.', source: 'template' };
const PLAIN_ROW = { ...PLAIN_SALE, why: 'The review supports buying more of it. No shares were bought, because the exchange\'s watch list did not clear it.' };

test('a review whose only buys were top-ups names them, and no code reaches the page (FIX-097)', async () => {
  const day = { date: DEPLOYMENT.date, side: 'BUY', source: 'autopilot', price: 100, value: 100 };
  const codes = { ...DEPLOYMENT, ideas: [{ symbol: 'QOTHERCO', conviction: 0.9, source: 'discovery',
    outcome: 'other_company', why: 'the analysis is of another company' }, { symbol: 'QNEW', conviction: 0.8,
    source: 'discovery', outcome: 'an_outcome_with_no_words', why: '' }] };
  const { context, page, errors } = await openTrades({
    txns: [{ ...SOLD, note: 'exit_full' }, { ...BOUGHT, txn_id: 'b9', verdict: 'ADD', note: 'add_tranche', reason: 'More of it.' }],
    digest: { ...DIGEST, deployment: codes, trades: [
      { ...day, symbol: 'NITINSPIN', qty: 29, verdict: 'ADD' }, { ...day, symbol: 'COFORGE', qty: 9, verdict: 'ADD' },
      { ...day, symbol: 'NIFTYBEES', qty: 40, verdict: 'PARK' }] } });
  try {
    const fold = await page.locator('.pf-fold', { has: page.locator('.sa-last-buys') }).innerText();
    assert.match(fold, /0 bought, 2 topped up/);
    const card = await page.locator('.sa-last-buys').innerText();
    assert.ok(card.includes('No new stock. Bought more of NITINSPIN (29 shares), COFORGE (9 shares)'), card);
    assert.ok(!/Bought nothing|NIFTYBEES/.test(card), card);
    assert.match(card, /QOTHERCO\s*researched as another company/);
    assert.match(card, /QNEW\s*not bought/);
    const history = page.locator('.sa-trade-history');
    for (let i = await history.getByRole('button', { name: 'more', exact: true }).count(); i > 0; i--)
      await history.getByRole('button', { name: 'more', exact: true }).first().click();
    const hist = await history.innerText();
    assert.match(hist, /Rule notes: the whole holding was sold/);
    assert.match(hist, /Rule notes: a top-up of a stock already held/);
    assert.ok(!/[a-z]+_[a-z]+/.test(card + hist), card + hist);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('a trade and the last review show plain words, the recorded text only under details', async () => {
  const { context, page, errors } = await openTrades({
    txns: [{ ...SOLD, plain: PLAIN_SALE }, DEPLOYED],
    digest: { ...DIGEST, deployment: DEPLOYMENT, plain_review: PLAIN_REVIEW,
              holdings: [{ symbol: 'WELCORP', verdict: 'ADD', reason: 'ADD code text',
                           top_up_skipped: 'top-up skipped: under LT-ASM', plain: PLAIN_ROW }] } });
  try {
    const history = page.locator('.sa-trade-history');
    let hist = await history.innerText();
    assert.ok(hist.includes(`Why sold: ${PLAIN_SALE.why}`), hist);
    assert.ok(!hist.includes(WHY_SOLD), hist);
    // a trade stored before the plain words keeps its recorded reason
    assert.ok(hist.includes(`Why bought: ${THESIS_BUY}`), hist);
    await history.getByRole('button', { name: 'more' }).first().click();
    hist = await history.innerText();
    for (const [label, key] of [['What we did', 'did'], ['Why', 'why'],
                                ['What would change our mind', 'wrong_if'], ['What happens next', 'next']]) {
      assert.ok(hist.includes(`${label}: ${PLAIN_SALE[key]}`), `${label}\n${hist}`);
    }
    assert.ok(!hist.includes(WHY_SOLD), hist);
    await history.getByRole('button', { name: 'details', exact: true }).click();
    assert.ok((await history.innerText()).includes(`As recorded: ${WHY_SOLD}`));

    const buys = page.locator('.sa-last-buys');
    let card = await buys.innerText();
    assert.ok(card.includes(`Why: ${PLAIN_REVIEW.why}`), card);
    assert.ok(card.includes(`What happens next: ${PLAIN_REVIEW.next}`), card);
    assert.ok(!/Why it stopped there|market regime|analysis verdict/i.test(card), card);
    await buys.getByRole('button', { name: 'details', exact: true }).click();
    card = await buys.innerText();
    assert.match(card, /Why it stopped there/i);

    // FIX-025 L3: the holdings table says no shares were bought, and why
    const note = page.locator('.sa-row-note');
    assert.match(await note.innerText(), /No shares bought: why/);
    await note.locator('summary').click();
    assert.ok((await note.innerText()).includes(PLAIN_ROW.why));

    // PR-010: each holding shows its written case: why, what would change our mind, what next
    const kase = page.locator('.sa-holding-case');
    assert.equal(await kase.count(), 1);
    const caseText = await kase.innerText();
    for (const [label, key] of [['Why', 'why'], ['What would change our mind', 'wrong_if'], ['What happens next', 'next']]) {
      assert.ok(caseText.includes(`${label}: ${PLAIN_ROW[key]}`), `${label}\n${caseText}`);
    }
    assert.ok(!caseText.includes('What we did'), caseText);   // a holding's case is not a trade's line
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

// -- PR-010: plain words in member copy ---------------------------------------------

// The internal words of the owner's list, and the plain word each gives way to.
const INTERNAL_WORDS = /\b(verdicts?|convictions?|agent takes?|agent breakdown|conflicts resolved|shelf|shelved|regimes?)\b/i;

test('a holding whose review has no written case shows none (no invented words)', async () => {
  const { context, page, errors } = await openTrades();     // DIGEST's row has no `plain`
  try {
    assert.equal(await page.locator('.sa-holding-case').count(), 0);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

// -- PORT-UI-1: holdings as rows that open; the other sections folded with a count ----------------

test('on a phone the holdings are compact rows and the sections folded; a tap opens each, and nothing scrolls sideways', async () => {
  const { context, page, errors } = await openTrades({ viewport: { width: 390, height: 844 }, keepFolded: true,
    digest: { ...DIGEST, deployment: DEPLOYMENT,
              holdings: [{ symbol: 'WELCORP', verdict: 'HOLD', reason: 'r', plain: PLAIN_ROW }] } });
  try {
    // closed as it loads: the row says name, value, P&L % and view; the detail is not on screen
    const row = page.locator('.pf-hold', { hasText: 'WELCORP' });
    assert.equal(await row.locator('.pf-hold-row').getAttribute('aria-expanded'), 'false');
    assert.ok(!(await row.locator('.pf-hold-detail').isVisible()), 'the holding opens only when tapped');
    assert.ok(!(await row.locator('.sa-holding-case').isVisible()));
    const heads = await page.locator('.pf-fold-head').evaluateAll(els => els.map(e => ({
      text: e.innerText.replace(/\s+/g, ' ').trim(), open: e.getAttribute('aria-expanded') })));
    const trades = heads.find(h => /^TRADE HISTORY/i.test(h.text));
    assert.ok(trades, JSON.stringify(heads));
    assert.match(trades.text, /\d+ trades?/i);                       // its count is on the row
    assert.equal(trades.open, 'false');
    assert.ok(!(await page.locator('.sa-trade-history').isVisible()));
    // no sideways scroll: the page is no wider than the phone
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
              'the Portfolio screen scrolls sideways');
    // a tap opens the holding: its figures, its written case, Ask why and Remove
    await row.locator('.pf-hold-row').click();
    assert.equal(await row.locator('.pf-hold-row').getAttribute('aria-expanded'), 'true');
    const detail = await row.locator('.pf-hold-detail').innerText();
    for (const label of ['Qty', 'Avg buy', 'Current', 'Profit / loss', 'Our view']) assert.ok(detail.toLowerCase().includes(label.toLowerCase()), `${label}\n${detail}`);   // the CSS capitals the labels
    assert.match(await row.locator('.sa-holding-case').innerText(), /Why: /);
    assert.ok(await row.getByRole('button', { name: 'Ask why' }).isVisible());
    assert.ok(await row.getByRole('button', { name: 'Remove' }).isVisible());
    // a second tap closes it again
    await row.locator('.pf-hold-row').click();
    assert.ok(!(await row.locator('.pf-hold-detail').isVisible()));
    // a section opens on a tap and shows the card as before
    await page.locator('.pf-fold-head', { hasText: /Trade history/i }).click();
    assert.ok(await page.locator('.sa-trade-history').isVisible());
    assert.match(await page.locator('.sa-trade-history').innerText(), /Sold WELCORP/);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test("a holding's Ask why sends the chat that holding's own question, once", async () => {
  const asked = [];
  const stream = async (u, req) => {
    asked.push(JSON.parse(req.postData() || '{}').message);
    return { status: 200, contentType: 'text/event-stream',
             body: 'data: {"event":"token","text":"We hold it for the order book."}\n\ndata: {"event":"done"}\n\n' };
  };
  const { context, page, errors } = await openApp(browser, { user: OWNER, keepFolded: true, api: liveApi({
    '/ui/learnings': json({ items: [VERDICT_BUY], since: '2026-10-01' }),
    '/ui/chat/stream': stream,
    '/portfolio': json({ holdings: [HELD], watchlist: [] }),
    '/portfolio/digest/latest': json({ ...DIGEST, deployment: DEPLOYMENT }),
    '/portfolio/performance': json(PERF),
    '/portfolio/transactions': json({ transactions: [SOLD] }),
  }) });
  try {
    await settled(page);
    await goTo(page, 'portfolio');
    const row = page.locator('.pf-hold', { hasText: 'WELCORP' });
    await row.locator('.pf-hold-row').click();
    await row.getByRole('button', { name: 'Ask why' }).click();
    await page.getByText('We hold it for the order book.').waitFor({ timeout: 8000 });
    assert.deepEqual(asked, ['Why do we hold WELCORP, and what would change our mind?']);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('a closed holding row says name, value, P&L % and our view; the alerts load open, the other sections shut', async () => {
  const { context, page, errors } = await openTrades({ keepFolded: true });
  try {
    const row = (await page.locator('.pf-hold', { hasText: 'WELCORP' }).locator('.pf-hold-row').innerText()).replace(/\s+/g, ' ');
    assert.match(row, /WELCORP/);
    assert.match(row, /₹2,30,400/);      // 80 shares at the 6 Feb close of 2,880
    assert.match(row, /\+10\.8%/);
    assert.match(row, /HOLD/);
    const heads = await page.locator('.pf-fold-head').evaluateAll(els => els.map(e => ({
      text: e.innerText.replace(/\s+/g, ' ').trim(), open: e.getAttribute('aria-expanded') })));
    assert.match(heads.find(h => /^TRADE HISTORY/i.test(h.text)).text, /4 trades/);
    for (const h of heads) {
      // the alerts are the one section that stays open; every other one is shut
      assert.equal(h.open, /flagging/i.test(h.text) ? 'true' : 'false', JSON.stringify(h));
    }
    assert.ok(heads.some(h => /flagging/i.test(h.text)), 'the alerts section is on screen');
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('a top-up that bought nothing says so on the closed row', async () => {
  const { context, page, errors } = await openTrades({ keepFolded: true,
    digest: { ...DIGEST, deployment: DEPLOYMENT,
              holdings: [{ symbol: 'WELCORP', verdict: 'ADD', reason: 'ADD code text',
                           top_up_skipped: 'top-up skipped: under LT-ASM', plain: PLAIN_ROW }] } });
  try {
    const row = page.locator('.pf-hold', { hasText: 'WELCORP' }).locator('.pf-hold-row');
    assert.equal(await row.getAttribute('aria-expanded'), 'false');
    assert.ok(await row.locator('.pf-hold-note').isVisible());
    assert.match(await row.innerText(), /ADD[\s\S]*no shares bought/i);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

// Each cell's text must fit inside its own box: the boxes alone cannot overlap, text that is too wide spills out.
async function cellsFit(row) {
  return row.evaluate(el => ['.pf-hold-name', '.pf-hold-sym', '.pf-hold-value', '.pf-hold-pl', '.pf-hold-view']
    .map(s => { const c = el.querySelector(s); return { s, fits: c.scrollWidth <= c.clientWidth + 1, w: c.clientWidth }; }));
}

for (const width of [360, 768]) {
  test(`at ${width} px a large holding with a long symbol keeps every cell's text whole and apart`, async () => {
    const big = { ...HELD, symbol: 'TATAMOTORS', qty: 400, adj_qty: 400, avg_buy_price: 1000, adj_avg_price: 1000,
                  last_close: 308690.9, pnl_pct: 123.4 };      // 400 x 3,08,690.9 = ₹12,34,76,360
    const { context, page, errors } = await openTrades({ viewport: { width, height: 900 }, keepFolded: true, held: big,
      digest: { ...DIGEST, holdings: [{ symbol: 'TATAMOTORS', verdict: 'HOLD', reason: 'r' }] } });
    try {
      const row = page.locator('.pf-hold', { hasText: 'TATAMOTORS' }).locator('.pf-hold-row');
      const text = await row.innerText();
      assert.match(text, /TATAMOTORS/);                  // the whole symbol, not "TATA…"
      assert.match(text, /₹12,34,76,360/);
      assert.match(text, /\+123\.4%/);
      const cells = await cellsFit(row);
      for (const c of cells) assert.ok(c.fits, `${c.s} is cut: ${JSON.stringify(cells)}`);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
                `the Portfolio screen scrolls sideways at ${width} px`);
      // the opened holding names the stock in full as well
      await row.click();
      assert.match(await page.locator('.pf-hold-title').innerText(), /^TATAMOTORS/);
      assert.deepEqual(errors, []);
    } finally { await context.close(); }
  });
}

test('the Trade history row counts trades, not capital deposits', async () => {
  const deposit = { txn_id: 'd1', date: '2026-01-05', ts: '2026-01-05T09:00:00+00:00', user_id: 'primary',
                    symbol: '', side: 'DEPOSIT', qty: 0, price: 0, value: 1000000, source: 'owner', note: 'Paper capital' };
  const { context, page, errors } = await openTrades({ keepFolded: true,
    txns: [HAND_SALE, OTHER_BUY, SOLD, DEPLOYED, deposit] });
  try {
    const heads = await page.locator('.pf-fold-head').evaluateAll(els => els.map(e => e.innerText.replace(/\s+/g, ' ').trim()));
    assert.match(heads.find(h => /^TRADE HISTORY/i.test(h)), /4 trades/);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('Remove asks first: a no sends nothing, a yes sends one DELETE for that holding', async () => {
  const deletes = [];
  const del = async (u, req) => { deletes.push(req.method()); return json({ ok: true }); };
  const { context, page, errors } = await openApp(browser, { user: OWNER, keepFolded: true, api: liveApi({
    '/ui/learnings': json({ items: [VERDICT_BUY], since: '2026-10-01' }),
    '/portfolio': (u, req) => req.method() === 'DELETE' ? json({ ok: true }) : json({ holdings: [HELD], watchlist: [] }),
    '/portfolio/holdings/WELCORP': del,
    '/portfolio/digest/latest': json({ ...DIGEST, deployment: DEPLOYMENT }),
    '/portfolio/performance': json(PERF),
    '/portfolio/transactions': json({ transactions: [SOLD] }),
  }) });
  try {
    await settled(page);
    await goTo(page, 'portfolio');
    const row = page.locator('.pf-hold', { hasText: 'WELCORP' });
    await row.locator('.pf-hold-row').click();
    const remove = row.getByRole('button', { name: 'Remove' });
    await page.evaluate(() => { window.confirm = () => false; });
    await remove.click();
    assert.deepEqual(deletes, [], 'a dismissed confirm sends nothing');
    await page.evaluate(() => { window.confirm = () => true; });
    await remove.click();
    await page.waitForTimeout(500);
    await answered(page);
    assert.deepEqual(deletes, ['DELETE']);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('a refused Remove shows the reason the server gives, and the status when it gives none (FIX-079)', async () => {
  const WHY = 'WELCORP was not removed: NSE\u2019s list could not be read. Try again in a few minutes.';
  const answers = [
    json({ detail: WHY }, 503),
    { status: 502, contentType: 'text/html', body: '<html>Bad gateway</html>' },
    json({ detail: [{ msg: 'not a sentence for a member' }] }, 422),
    json({ removed: 'WELCORP' }),
  ];
  const { context, page, errors } = await openApp(browser, { user: OWNER, keepFolded: true, api: liveApi({
    '/ui/learnings': json({ items: [VERDICT_BUY], since: '2026-10-01' }),
    '/portfolio': json({ holdings: [HELD], watchlist: [] }),
    '/portfolio/holdings/WELCORP': () => answers.shift(),
    '/portfolio/digest/latest': json({ ...DIGEST, deployment: DEPLOYMENT }),
    '/portfolio/performance': json(PERF),
    '/portfolio/transactions': json({ transactions: [SOLD] }),
  }) });
  try {
    await settled(page);
    await goTo(page, 'portfolio');
    const row = page.locator('.pf-hold', { hasText: 'WELCORP' });
    await row.locator('.pf-hold-row').click();
    await page.evaluate(() => { window.confirm = () => true; window.said = []; window.alert = (t) => { window.said.push(t); }; });
    const remove = row.getByRole('button', { name: 'Remove' });
    const said = [WHY, 'Could not remove WELCORP: HTTP 502', 'Could not remove WELCORP: HTTP 422'];
    for (let i = 1; i <= said.length; i++) {
      await remove.click();                       // waits until the button is enabled again
      await page.waitForFunction((n) => window.said.length === n, i);
      assert.deepEqual(await page.evaluate(() => window.said), said.slice(0, i));
    }
    await remove.click();
    await page.waitForTimeout(500);
    await answered(page);
    assert.equal(answers.length, 0);
    assert.deepEqual(await page.evaluate(() => window.said), said, 'a removal that worked says nothing');
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('the portfolio screen has no internal word, with every fold open', async () => {
  const { context, page, errors } = await openTrades({
    txns: [{ ...SOLD, plain: PLAIN_SALE }, DEPLOYED, { ...DEPLOYED, txn_id: 'b9', note: 'deploy_idle_cash: discovery idea, conviction 0.90' }],
    digest: { ...DIGEST, deployment: { ...DEPLOYMENT, error: '', reasons: [...DEPLOYMENT.reasons,
                'market regime MACRO_CRISIS: no new positions, cash held on purpose'] },
              holdings: [{ symbol: 'WELCORP', verdict: 'HOLD', reason: 'closed under its verdict band', plain: PLAIN_ROW }] } });
  try {
    for (const name of ['more', 'details', 'Show all 7 ideas']) {          // open every fold there is
      for (const b of await page.getByRole('button', { name, exact: true }).all()) await b.click().catch(() => {});
    }
    for (const sum of await page.locator('summary').all()) await sum.click().catch(() => {});
    const all = await visibleText(page);
    assert.ok(!INTERNAL_WORDS.test(all), all.match(new RegExp(`.{0,60}${INTERNAL_WORDS.source}.{0,60}`, 'i'))?.[0]);
    assert.match(all, /Our view/i);                                           // the holdings column's head
    assert.match(all, /market mood: Steady/);
    assert.match(all, /Recent changes of view/i);
    assert.match(all, /our view NEUTRAL/);                                   // a stored reason, in our words
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

// -- PR-010 review F3 to F6: the case's own words, the scorecard's sign, plain-word rules ----------

const WCASE = { symbol: 'WELCORP', user_id: 'primary', opened_on: '2026-01-19', entry_price: 2600, version: 2, written: 'at_purchase',
  one_line: 'A steel maker with a two-year order book and falling debt.',
  invalidation: { price: 2310.5, business: ['order book falls below one year of revenue'] },
  watch_next: [{ what: 'Quarterly results', date: '2026-02-12' }, { what: 'Debt repayment update', date: '' }, { what: 'third not shown', date: '' }] };
const reviewRow = (plain) => ({ ...DIGEST, deployment: DEPLOYMENT,
  holdings: [{ symbol: 'WELCORP', verdict: 'HOLD', reason: 'r', plain }] });
const REVIEW_WORDS = { why: 'REVIEW WHY', wrong_if: 'REVIEW WRONG', next: 'REVIEW NEXT' };
const caseText = async (opts) => {
  const app = await openTrades(opts);
  try { return { text: await app.page.locator('.sa-holding-case').innerText().catch(() => ''), errors: app.errors,
                 count: await app.page.locator('.sa-holding-case').count() }; }
  finally { await app.context.close(); }
};

test("a holding's case: the investment case's why and price line, the review's next, and a caption saying so", async () => {
  const r = await caseText({ cases: [WCASE], digest: reviewRow(REVIEW_WORDS) });
  assert.match(r.text, /Why: A steel maker with a two-year order book and falling debt\./);
  assert.match(r.text, /What would change our mind: it closes at or below ₹2,310\.5; order book falls below one year of revenue/);
  assert.match(r.text, /What happens next: REVIEW NEXT/);       // the review's words are current; the case's list was written at the buy
  assert.ok(!/third not shown|REVIEW WHY|REVIEW WRONG|Quarterly results/.test(r.text), r.text);
  assert.match(r.text, /From the case written when we bought it, and the latest review\./);
  assert.deepEqual(r.errors, []);
});

test("a holding's case falls back part by part: the case's list when the review has no next; a later case says so", async () => {
  const r = await caseText({ cases: [{ ...WCASE, written: 'after_purchase', invalidation: {} }],
                             digest: reviewRow({ why: 'REVIEW WHY', wrong_if: 'REVIEW WRONG' }) });
  assert.match(r.text, /Why: A steel maker/);
  assert.match(r.text, /What would change our mind: REVIEW WRONG/);
  assert.match(r.text, /What happens next: Quarterly results \(12 Feb 2026\); Debt repayment update/);
  assert.ok(!/third not shown/.test(r.text), r.text);
  assert.match(r.text, /From the case written after we bought it, and the latest review\./);
  // every part from the case: no mention of the review
  const all = await caseText({ cases: [WCASE], digest: reviewRow(null) });
  assert.match(all.text, /From the case written when we bought it\.$/);
  assert.match(all.text, /Quarterly results/);
});

test("a case's price line is in the buy day's rupees: after a split it is not shown; another buy's case is not used", async () => {
  // adj_avg_price 2600 against a raw 5200: a 1:1 bonus since the buy; the line would read as past
  const split = await caseText({ cases: [WCASE], held: { ...HELD, avg_buy_price: 5200.0 }, digest: reviewRow(REVIEW_WORDS) });
  assert.ok(!/2,310/.test(split.text), split.text);
  assert.match(split.text, /What would change our mind: order book falls below one year of revenue/);
  // a case opened on another buy date belongs to an earlier position in the stock
  const old = await caseText({ cases: [{ ...WCASE, opened_on: '2025-06-02' }], digest: reviewRow(REVIEW_WORDS) });
  assert.ok(!/steel maker|2,310/.test(old.text), old.text);
  assert.match(old.text, /Why: REVIEW WHY/);
  assert.match(old.text, /From the latest daily review\./);
  // no case for this stock and no review words: no row
  const none = await caseText({ cases: [{ ...WCASE, symbol: 'OTHERCO' }] });
  assert.equal(none.count, 0);
});

test('a check with too few cases reads "Too few to judge", only a clear check keeps its tick; server words are ours', async () => {
  const { context, page, errors } = await openWeekly({ ...WEEKLY, scorecard: { ...SCORECARD, lines: [
    ...SCORECARD.lines,
    { kind: 'check', status: 'not_enough', text: 'Conviction check: only 2 ideas had a shelf verdict, too few to judge.' },
    { kind: 'line', label: 'Shelf ideas against the Nifty', text: 'Ideas shelved this year made +4.0% against +3.0%.' },
  ] } });
  try {
    const text = await visibleText(page);
    assert.match(text, /– Too few to judge: Confidence check: only 2 ideas had a view, too few to judge\./);
    assert.match(text, /✓ Holding period/);
    assert.ok(!/✓ Confidence|✓ Conviction/.test(text), 'a not-enough check has no tick');
    assert.match(text, /Ideas against the Nifty/i);        // the label is upper-cased by the page's own style
    assert.ok(!/\b(shelf|shelved|conviction|verdict)\b/i.test(text), text.match(/.{0,50}\b(shelf|shelved|conviction|verdict)\b.{0,50}/i)?.[0]);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('the brief\'s "Your stocks" has no internal word from the server (a "shelf idea" line)', async () => {
  const brief = { ...BRIEF_STOCKS, your_stocks: { ...BRIEF_STOCKS.your_stocks, items: [
    { head: 'QSHELF (shelf idea)', what: 'Results beat estimates.', case: 'conviction 90%' },
    ...BRIEF_STOCKS.your_stocks.items] } };
  const { context, page, errors } = await openBrief(brief);
  try {
    const text = await visibleText(page);
    assert.match(text, /QSHELF \(idea\)/);
    assert.ok(!/\b(shelf|verdict|conviction)\b/i.test(text), text.match(/.{0,50}\b(shelf|verdict|conviction)\b.{0,50}/i)?.[0]);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('the plain-words rules: phrases first, no doubled words, mood codes, case kept', async () => {
  const { context, page } = await openPortfolio({}, []);
  try {
    const words = await page.evaluate(() => [
      'shelf idea', 'the shelf\'s size', 'Shelf ideas against the Nifty', 'Verdictless call', 'had a shelf verdict', 'two shelf verdicts', 'the new tax regime', 'Regime change at the RBI', 'Supreme Court verdict on AGR', 'Off-the-shelf shelf life', 'a shelf prospectus', 'regime NORMAL', 'Ideas shelved this year', 'a crisis regime turned the forecast down', 'the post-crisis regime of bank capital', 'the market crisis regime', 'added to the research shelf',
      'market regime MACRO_CRISIS: no new positions', 'Market regime NORMAL', 'market regime changed',
      'Conviction check', 'analysis verdict NEUTRAL', 'agent take', 'on the shelf', null,
    ].map(t => window.saPlainWords(t)));
    assert.deepEqual(words, ['idea', "the idea list's size", 'Ideas against the Nifty', 'Without a view call', 'had a view', 'two views', 'the new tax regime', 'Regime change at the RBI', 'Supreme Court verdict on AGR', 'Off-the-shelf shelf life', 'a shelf prospectus', 'market mood Steady', 'Ideas listed this year', 'a market crisis turned the forecast down', 'the post-crisis regime of bank capital', 'the market crisis', 'added to the idea list',
      'market mood Crisis: no new positions', 'Market mood Steady', 'market mood changed',
      'Confidence check', 'our view NEUTRAL', 'why', 'on the idea list', '']);
    assert.ok(!words.join(' ').includes('ideas idea'), words.join(' | '));
  } finally { await context.close(); }
});

// -- PORT-UI-2: period chips, the size-matched yardstick, markers, before vs after ----

const SIDE = (pct, nifty, closed, known) => ({
  portfolio_vs_nifty: pct == null ? { available: false, reason: 'no valuation since this change' }
    : { available: true, portfolio_pct: pct, nifty_pct: nifty },
  trades: { closed, known, win_rate_pct: known ? 66.7 : null, expectancy_pct: known ? 1.2 : null } });
const PERIOD = {
  min_trades: 10,
  changes: [
    { id: 'FLOOR-1', date: '2026-01-19', label: 'Idle cash held in an ETF' },
    { id: 'FIX-043', date: '2026-01-19', label: 'A dimension with no data is left out' },
    { id: 'OLD-1', date: '2025-12-01', label: 'before the curve starts' },
  ],
  yardstick: {
    '1M': { available: true, from: '2026-01-05', to: '2026-02-06', pct: 4.2,
            basis: "same deposits in the size mix of today's holdings; stocks only, cash not counted" },
    'All': { available: false, from: '2026-01-05', to: '2026-02-06',
             reason: 'the NIFTY 100 close for 2026-01-05 is not stored yet' },
  },
  before_after: [
    { id: 'FLOOR-1', date: '2026-01-19', label: 'Idle cash held in an ETF', min_trades: 10, verdict: 'too_early',
      before: SIDE(0.0, 0.0, 3, 3), after: SIDE(null, null, 0, 0) },
    { id: 'FIX-043', date: '2026-01-19', label: 'A dimension with no data is left out', min_trades: 10, verdict: 'enough',
      before: SIDE(1.0, 0.5, 12, 11), after: SIDE(2.0, 1.5, 14, 13) },
  ],
};

async function openPeriod(perf, opts = {}) {
  const app = await openApp(browser, { user: OWNER, viewport: opts.viewport, keepFolded: opts.keepFolded, api: {
    '/portfolio': json({ holdings: [HELD], watchlist: [] }),
    '/portfolio/digest/latest': json(DIGEST),
    '/portfolio/performance': json(perf),
    '/portfolio/transactions': json({ transactions: [BOUGHT] }),
  } });
  await settled(app.page);
  await goTo(app.page, 'portfolio');
  await app.page.getByText(/Your holdings/i).first().waitFor({ timeout: 10000 });
  return app;
}

// Six valuations, so the week (five points) and the whole life both have a chart. Figures worked by hand:
// you   0, +1, +2, +1.5, +2.5, +3        (money-weighted, deposits never counted as growth)
// Nifty 0, +0.5, +1, +2, +2, +2.5
// Sensex 0, +1, +1, +1, +2, +2
// the week starts at the second valuation: you  +1 -> +3 = 0, +1, +0.5, +1.5, +2 against the Nifty 0, +0.5, +1.5, +1.5, +2
const DAYS6 = ['2026-01-05', '2026-01-12', '2026-01-19', '2026-01-26', '2026-02-02', '2026-02-06'];
const WEEK = cmpPeriod(DAYS6.slice(1), {
  you: [0, 1, 0.5, 1.5, 2], nifty: [0, 0.5, 1.5, 1.5, 2], sensex: [0, 0, 0, 1, 1], size: NO_SIZE });
const LIFE = cmpPeriod(DAYS6, {
  you: [0, 1, 2, 1.5, 2.5, 3], nifty: [0, 0.5, 1, 2, 2, 2.5], sensex: [0, 1, 1, 1, 2, 2], size: NO_SIZE });
const SIX = { '1W': WEEK, '1M': YOUNGER, '3M': YOUNGER, Start: LIFE };
const PERF6 = { ...PERF, compare: { ...COMPARE, periods: SIX, matrix: cmpMatrix(SIX) } };

test('on a phone the periods and the lines are buttons, one is pressed, the chart shows, and nothing scrolls sideways', async () => {
  const { context, page, errors } = await openPeriod({ ...PERF6, period_view: PERIOD }, { viewport: { width: 390, height: 844 } });
  try {
    const seg = page.locator('.pf-cmp-chartcard [aria-label="Period"] button');
    assert.deepEqual(await seg.allInnerTexts(), ['1W', '1M', '3M', 'Start']);
    const info = await seg.evaluateAll(bs => bs.map(b => [b.type, b.getAttribute('aria-pressed'), b.disabled, b.getBoundingClientRect().height >= 36]));
    assert.deepEqual(info.map(x => x[0]), Array(4).fill('button'));
    assert.equal(info.filter(x => x[1] === 'true').length, 1, 'one period is pressed');
    assert.deepEqual(info.map(x => x[2]), [false, true, true, false], 'a period longer than the book is not offered');
    assert.ok(info.every(x => x[3]), 'each is at least 36 px tall');
    assert.ok(await page.locator('.pf-cmp-svg').isVisible(), 'the chart is on a phone too');
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), 'sideways scroll');
    // the matrix header sets the chart: the week's gap is 2 - 2 = level; the life's is 3 - 2.5 = 0.5 ahead
    assert.match(await page.locator('.pf-cmp-headline').innerText(), /0\.5 points ahead of the Nifty 50 since the start/);
    await page.locator('.pf-cmp-table th button', { hasText: '1W' }).click();
    assert.match(await page.locator('.pf-cmp-headline').innerText(), /level with the Nifty 50 in the last week/);
    assert.equal(await seg.first().getAttribute('aria-pressed'), 'true');
    assert.match(await page.locator('.pf-cmp-sub').first().innerText(), /Every line starts from the same money on 12 Jan 2026/);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('touching the chart reads one day; the last day is the matrix figure; the gap view is in points', async () => {
  const { context, page, errors } = await openPeriod(PERF6);
  try {
    const svg = page.locator('.pf-cmp-svg');
    const box = await svg.boundingBox();
    await page.mouse.move(box.x + box.width - 16, box.y + 100);              // the right edge: the last day
    const tip = page.locator('.pf-cmp-tip');
    await tip.waitFor();
    const t = await tip.innerText();
    assert.match(t, /6 Feb 2026/);
    assert.match(t, /\+3\.0%\s+You/);
    assert.match(t, /\+2\.5%\s+Nifty 50/);
    assert.ok(!/Sensex/.test(t), 'a line that is switched off is not read');
    await page.mouse.move(box.x + 46, box.y + 100);                           // the left edge: the first day, 0%
    assert.match(await tip.innerText(), /5 Jan 2026[\s\S]*\+?0\.0%\s/);
    // the matrix cell for the same line and period is the same figure
    assert.match(await page.locator('.pf-cmp-table tbody tr').nth(1).innerText(), /\+2\.5%/);
    // switch the Sensex on, then the gap view: you minus each line, in points; no "you" chip
    await page.locator('.pf-cmp-chip', { hasText: 'Sensex' }).click();
    await page.locator('.pf-cmp-seg button', { hasText: 'Gap' }).click();
    assert.equal(await page.locator('.pf-cmp-chip', { hasText: 'Your portfolio' }).count(), 0);
    assert.match(await page.locator('.pf-cmp-title').first().innerText(), /How far ahead or behind you are/);
    await page.mouse.move(box.x + box.width - 16, box.y + 100);
    const g = await tip.innerText();
    assert.match(g, /\+0\.5 pts\s+Nifty 50/);         // 3.0 - 2.5
    assert.match(g, /\+1\.0 pts\s+Sensex/);           // 3.0 - 2.0
    assert.equal(await page.locator('polyline.pf-cmp-line-you').count(), 0);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('the lines switch on and off; the same-size line says why when the server has none', async () => {
  const size = { available: true, pct: [0, 0.5, 1.5, 1.0, 2.0, 2.25], reason: null };
  const periods = { ...SIX, Start: cmpPeriod(DAYS6, { you: LIFE.lines.you.pct, nifty: LIFE.lines.nifty.pct, sensex: LIFE.lines.sensex.pct, size }) };
  const withSize = { ...PERF6, compare: { ...COMPARE, periods, matrix: cmpMatrix(periods) } };
  const { context, page, errors } = await openPeriod(withSize);
  try {
    assert.equal(await page.locator('polyline.pf-cmp-line-size').count(), 0, 'off until switched on');
    await page.locator('.pf-cmp-chip', { hasText: 'Same-size companies' }).click();
    assert.equal(await page.locator('polyline.pf-cmp-line-size').count(), 1);
    await page.locator('.pf-cmp-chip', { hasText: 'Nifty 50' }).click();
    assert.equal(await page.locator('polyline.pf-cmp-line-nifty').count(), 0);
    assert.equal(await page.locator('.pf-cmp-chip', { hasText: 'Nifty 50' }).getAttribute('aria-pressed'), 'false');
  } finally { await context.close(); }
  const none = await openPeriod(PERF6);
  try {
    const chip = none.page.locator('.pf-cmp-chip', { hasText: 'Same-size companies' });
    assert.equal(await chip.isDisabled(), true);
    assert.equal(await chip.getAttribute('title'), 'the size index lists are not stored yet');
    assert.equal(await none.page.locator('polyline.pf-cmp-line-size').count(), 0, 'no carried figure');
    assert.deepEqual(none.errors, []);
    assert.deepEqual(errors, []);
  } finally { await none.context.close(); }
});

test('a number on the chart for the day a change went live, in plain words, only where the period covers it', async () => {
  const { context, page, errors } = await openPeriod({ ...PERF6, period_view: PERIOD });
  try {
    assert.equal(await page.locator('.pf-cmp-mark').count(), 1);                // two changes the same day: one number
    const ev = await page.locator('.pf-cmp-events').innerText();
    assert.match(ev, /What we changed/);
    assert.match(ev, /1\. 19 Jan: Idle cash held in an ETF; A dimension with no data is left out/);
    assert.ok(!/OLD-1|before the curve starts/.test(ev), 'a day before the period has no number');
    const text = await visibleText(page);
    assert.ok(!/FLOOR-1|FIX-043|OLD-1/.test(text.split('Did a change work')[0]), 'no story id outside the before-and-after row');
    // the dot sits on the third valuation (19 Jan) of six: two fifths along the plot
    const svg = await page.locator('.pf-cmp-svg').boundingBox();
    const dot = await page.locator('.pf-cmp-mark circle').boundingBox();
    const frac = (dot.x + dot.width / 2 - svg.x - 46) / (svg.width - 46 - 16);
    assert.ok(Math.abs(frac - 0.4) < 0.01, `at ${frac}`);
    // tapping the dot marks its line in the list
    await page.locator('.pf-cmp-mark circle').click();
    assert.equal(await page.locator('.pf-cmp-event.on').count(), 1);
    // the week starts on 12 Jan: still covers the 19th
    await page.locator('.pf-cmp-chartcard [aria-label="Period"] button', { hasText: '1W' }).click();
    assert.equal(await page.locator('.pf-cmp-mark').count(), 1);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('with no period view from the server there are no numbers on the chart and no before-vs-after row', async () => {
  const { context, page, errors } = await openPeriod(PERF6);
  try {
    assert.equal(await page.locator('.pf-cmp-mark').count(), 0);
    assert.equal(await page.locator('.pf-cmp-events').count(), 0);
    assert.equal(await page.locator('.pf-fold-beforeafter').count(), 0);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('a server with no comparison leaves the old hero and its Nifty line; no comparison figure is invented', async () => {
  const { context, page, errors } = await openPeriod({ ...PERF, compare: null });
  try {
    const text = await visibleText(page);
    assert.equal(await page.locator('.pf-cmp-headline').count(), 0);
    assert.equal(await page.locator('.pf-cmp-svg').count(), 0);
    assert.equal(await page.locator('.pf-cmp-table').count(), 0);
    // the server's own comparison since the first deposit (vs_nifty) still answers the question
    assert.match(await page.locator('.pf-vs-nifty').innerText(), /If this had been in the Nifty 50: ₹12,76,000/);
    assert.match(text, /3\.0 points\)/);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('a Nifty figure with no figure of ours claims no "level" and no gap', async () => {
  const periods = { ...COMPARE_PERIODS, Start: cmpPeriod(['2026-01-05', '2026-01-19', '2026-02-06'], {
    you: { available: false, pct: [0, null, null], reason: 'no money invested yet' },
    nifty: [0, 20.8333, 6.3333], sensex: [0, 8.3333, 19.1667], size: NO_SIZE }) };
  const { context, page, errors } = await openPeriod({ ...PERF, compare: { ...COMPARE, periods, matrix: cmpMatrix(periods) } });
  try {
    const head = await page.locator('.pf-cmp-headline').innerText();
    assert.ok(!/level with|points ahead|points behind/.test(head), head);
    assert.match(head, /gap to the Nifty 50 since the start is unavailable \(no money invested yet\)/);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('why a line has no figure is written under the table, where a phone can read it', async () => {
  const { context, page, errors } = await openPeriod(PERF, { viewport: { width: 390, height: 844 } });
  try {
    const why = await page.locator('.pf-cmp-reasons').innerText();
    assert.match(why, /Same-size companies:\s*the size index lists are not stored yet/);
    assert.ok(!/too new|younger/.test(why), 'a period the book is too young for is not an unavailable line');
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('before vs after is a shut row; a change says too early below the minimum, with the numbers, and shows both sides', async () => {
  const { context, page, errors } = await openPeriod({ ...PERF, period_view: PERIOD },
                                                     { viewport: { width: 390, height: 844 }, keepFolded: true });
  try {
    const head = page.locator('.pf-fold-beforeafter .pf-fold-head');
    assert.equal(await head.getAttribute('aria-expanded'), 'false');
    assert.match(await head.innerText(), /DID A CHANGE WORK\? · BEFORE VS AFTER\s*2 changes/i);
    await head.click();
    // the latest change by order is shown first, with enough trades on both sides
    const card = page.locator('.pf-ba');
    assert.match(await card.innerText(), /Live from 19 Jan 2026: A dimension with no data is left out\./);
    assert.ok(!/FIX-043|FLOOR-1/.test(await card.innerText()), 'no story id on the screen');
    assert.match(await card.innerText(), /Both sides have at least 10 closed trades/);
    assert.ok(!/Too early to judge/i.test(await card.innerText()));
    // pick the idle-cash change: nothing after it yet
    await card.getByRole('button', { name: 'Idle cash held in an ETF' }).click();
    const t = await card.innerText();
    assert.match(t, /Too early to judge: it needs 10 closed trades on each side with a recorded cost, there are 3 before and 0 after\./);
    assert.match(t, /\+0\.0%\s*· Nifty 50 \+0\.0%/);                                 // before
    assert.match(t, /Return: unavailable \(no valuation since this change\)/);       // after: no figure invented
    assert.match(t, /3 closed trades · win rate 67% · expectancy \+1\.2% per trade/);
    assert.match(t, /0 closed trades/);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), 'sideways scroll');
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

// PR-020: the record on one page. The fixture is what core/portfolio/record_page.py answers for the
// book of tests/unit/test_record_page_pr020.py, which also holds the two to one shape.
const RECORD = JSON.parse(readFileSync(path.join(REPO, 'tests', 'frontend', 'fixtures', 'record_page.json'), 'utf8'));

async function openRecord(answer, viewport) {
  const asked = [];
  const { context, page, errors } = await openApp(browser, {
    user: OWNER, keepFolded: true, ...(viewport ? { viewport } : {}),
    api: {
      '/portfolio': json({ holdings: [HELD], watchlist: [] }),
      '/portfolio/digest/latest': json(DIGEST),
      '/portfolio/performance': json(PERF),
      '/portfolio/transactions': json({ transactions: [BOUGHT] }),
      '/portfolio/record': (url) => { asked.push(url); return answer(asked.length); },
    },
  });
  await settled(page);
  await goTo(page, 'portfolio');
  await page.getByText(/Your holdings/i).first().waitFor({ timeout: 10000 });
  assert.equal(asked.length, 0, 'the record is asked for only when opened');
  await page.getByRole('button', { name: 'The record, on one page' }).click();
  return { context, page, errors, rec: page.locator('.rec-page') };
}

test('the record shows the server figures with their dates and n, fits a phone and prints without the app around it', async () => {
  const { context, page, errors, rec } = await openRecord(() => json(RECORD), { width: 390, height: 844 });
  try {
    await rec.locator('.rec-section').first().waitFor({ timeout: 10000 });
    const text = await rec.innerText();
    assert.match(text, /Paper portfolio/i);
    assert.match(text, /From 16 Nov 2026 to 13 Dec 2026\. Last valued 11 Dec 2026\./);
    assert.match(text, /Research only, never advice/);
    assert.match(text, /Since 16 Nov 2026\s+too few to judge\s+\+21\.0%\s+\+10\.0%\s+\+11\.0 points\s+4/);
    assert.match(text, /Since the first deposit \(6 Nov 2026\)\s+too few to judge\s+\+8\.9%\s+\+10\.0%\s+−1\.1 points/);
    assert.match(text, /Whole life\s+too few to judge\s+10\.9%\s+6 Nov 2026 to 4 Dec 2026\s+At its peak\s+6/);
    assert.match(text, /By exit reason, since 16 Nov 2026/);
    assert.match(text, /Since 16 Nov 2026\s+too few to judge\s+1\s+0\u00a0\/\u00a01/);
    assert.match(text, /Whole life, from the first deposit on 6 Nov 2026\. n = 2 sales\./);
    assert.match(text, /CCC\s+bought 1 Dec 2026\s+\+20\.0% at 11 Dec 2026\s+Orders rose\./);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), 'sideways scroll');
    await page.emulateMedia({ media: 'print' });
    for (const hidden of ['.rec-actions', 'header:not(.rec-head)', '.mobile-bottom-nav', '.sa-orb-button']) {
      assert.equal(await page.locator(hidden).first().isVisible(), false, `${hidden} is printed`);
    }
    assert.equal(await rec.locator('.rec-head').isVisible(), true);
    await page.emulateMedia({ media: 'screen' });
    await rec.getByRole('button', { name: /Portfolio/ }).click();
    await page.getByText(/Your holdings/i).first().waitFor({ timeout: 10000 });
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('a record that cannot be loaded shows no figure, and a figure it lacks says why', async () => {
  const lacking = JSON.parse(JSON.stringify(RECORD));
  lacking.vs_nifty.period = { available: false, reason: 'no Nifty close for a needed day', n: 4 };
  lacking.closed_trades = null;
  lacking.costs = null;
  lacking.tax_estimate = null;
  lacking.executable = null;
  lacking.ideas = null;
  lacking.positions = [];
  Object.assign(lacking.worst_fall.all, { unread: 2 });
  lacking.vs_nifty.months = [];
  const { context, page, errors, rec } = await openRecord((n) => (n === 1 ? json({ detail: 'down' }, 503) : json(lacking)));
  try {
    await rec.getByText('The record could not be loaded.').waitFor({ timeout: 10000 });
    assert.ok(!/[%₹]/.test(await rec.innerText()), 'a figure with no record behind it');
    await rec.getByRole('button', { name: 'Try again' }).click();
    await rec.locator('.rec-section').first().waitFor({ timeout: 10000 });
    const text = await rec.innerText();
    assert.match(text, /Since 16 Nov 2026\s+Not available: no Nifty close for a needed day\s+—\s+—\s+4/);
    assert.match(text, /Not recorded: cash accounting is not on for this account\./);
    assert.match(text, /Not kept for this account/);
    assert.match(text, /No stock is held\./);
    assert.match(text, /Whole life: the moves of 2 days are left out/);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test('a record whose money starts after its first day says from when', async () => {
  // Nothing valued before 16 Nov: the server's period starts at the first deposit, with no
  // earlier valuation to name (`from` is null).
  const later = JSON.parse(JSON.stringify(RECORD));
  later.first_deposit = '2026-11-20';
  later.vs_nifty.period.from = null;
  const { context, rec } = await openRecord(() => json(later));
  try {
    await rec.locator('.rec-section').first().waitFor({ timeout: 10000 });
    assert.match(await rec.innerText(), /Since 16 Nov 2026\s+from 20 Nov 2026\s+too few to judge/);
  } finally { await context.close(); }
});

describe('PR-001 screens', { concurrency: 2 }, () => {
  for (const testCase of CASES) it(...testCase);
});
suiteBuilt = true;

