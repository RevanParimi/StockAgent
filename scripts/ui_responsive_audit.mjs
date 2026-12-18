/**
 * Responsive audit — spec 2026-07-31 §6.
 *
 * Asserts no screen overflows its viewport horizontally, at four widths, and
 * writes screenshots for the human pass. The assertion is necessary but not
 * sufficient: it cannot catch a container that grows while its contents stay
 * fixed-width (that distributes badly without overflowing), so the 1280px
 * screenshots still need eyes.
 *
 * Tab traversal (Task 11): a SCREENS entry can be `{ name, tabs }` instead of
 * a bare string. `tabs` is a list of inner-tab button labels (the button's
 * accessible name — usually its visible text) to click, one at a time, after
 * landing on the screen; the same overflow assertion runs again after each
 * click and failures are reported as `screen/tab @ width`. This exists
 * because rl-monitor's "Agent weight drift" tab held a 474px-wide grid that
 * never showed up in any failure list — activeTab defaults to a different
 * tab, so the screen-level check alone never rendered it.
 *
 * After the width sweep, one behavioural guard runs: the hamburger menu's
 * search input must actually keep what you type into it (see the block at the
 * bottom). Layout assertions cannot see an input that discards keystrokes.
 *
 * Usage:
 *   python scripts/seed_fixture_ui.py --data-dir .uidev-data
 *   env -u RAILWAY_ENVIRONMENT_NAME -u RAILWAY_ENVIRONMENT \
 *     PORTFOLIO_DATA_DIR=.uidev-data python -m uvicorn services.api.server:app --port 8001
 *   node scripts/ui_responsive_audit.mjs --out .uidev-data/shots
 * (`env -u`: the build box's own Railway environment is named production, where
 * the app refuses to start with sign-in off; a local run is not production.)
 *
 * Fixture mode (PR-001): the app is opened with ?demo=1, so Today, Agents and
 * Portfolio render demo-fixtures.js's sample data whatever the server holds,
 * and the screenshots are the same run to run. Pass --live to audit the
 * server's real answers instead (screens with no data then show their
 * "unavailable" states). The app never falls back to samples on its own.
 *
 * Auth note: the SPA login gate is client-side on a stored bearer token
 * (index.html's saGetToken/saSetToken), independent of AUTH_REQUIRED. To
 * reach the authenticated screens this script logs in against the dev owner
 * account (data/users.db, seeded by earlier tasks: dev-verify@example.com /
 * testpass123) and seeds the returned token into localStorage via
 * context.addInitScript before the app boots in each browser context.
 */
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';
import path from 'node:path';

const arg = (k, d) => {
  const i = process.argv.indexOf(k);
  return i !== -1 && process.argv[i + 1] ? process.argv[i + 1] : d;
};
const BASE = arg('--base', 'http://localhost:8001');
const OUT = arg('--out', '.uidev-data/shots');
const APP_URL = process.argv.includes('--live') ? BASE : `${BASE}/?demo=1`;

const WIDTHS = [360, 390, 768, 1280];
// A screen entry is either a bare name, or { name, tabs } where `tabs` is the
// list of inner-tab button labels (visible accessible-name text) to click
// and re-assert. Task 9's screen-level harness never clicked into a
// non-default inner tab, so rl-monitor's "Agent weight drift" tab (474px
// grid, 496px measured overflow) went unasserted for two tasks. Every
// activeTab-driven screen gets a tabs list here so that class of bug cannot
// hide behind a tab again.
// PR-040: a member's screens are Today ('home'), Portfolio and Settings (Ask is
// the chat overlay); the Inbox is a panel on Today, reached as 'inbox'. The
// operator screens are the owner's (this script signs in as the dev owner)
// and their code loads after /auth/me, so the loop waits for it.
// PR-010: Ideas is the fourth member screen; in fixture mode it draws its unavailable state
// (the sample data holds no shelf), live it draws the shelf.
const SCREENS = ['home', 'portfolio', 'ideas',
                 // The brief panel defaults to Brief, so the other three tabs —
                 // Alerts above all, whose cards hold unbroken watchdog prose
                 // and doc paths — were never rendered by the screen-level check.
                 { name: 'inbox', tabs: ['Digest', 'Weekly', 'Alerts'] },
                 'agents',
                 { name: 'rl-monitor', tabs: ['Predictions vs actual', 'Direction calendar',
                                               'Miss attribution', 'Agent weight drift'] },
                 { name: 'analytics', tabs: ['overview', 'weights', 'sector'] },
                 'logs', 'settings'];
// Normalize to { name, tabs } so the loop below doesn't need to branch on shape.
const NORMALIZED_SCREENS = SCREENS.map(s => typeof s === 'string' ? { name: s, tabs: [] } : s);

const slugify = s => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

mkdirSync(OUT, { recursive: true });

// Log in as the dev owner account so the SPA's client-side token gate
// doesn't strand every screenshot on the login screen. AUTH_REQUIRED=false
// makes the *server* treat anonymous requests as owner-passthrough, but the
// React app decides which screen to show purely from a stored bearer token.
async function getDevToken() {
  const res = await fetch(`${BASE}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: 'dev-verify@example.com', password: 'testpass123' }),
  });
  if (!res.ok) {
    throw new Error(`/auth/login failed (${res.status}) — is the dev owner account `
      + `seeded in data/users.db? See task-4/6/7/8 reports for how it was created.`);
  }
  const body = await res.json();
  return body.token;
}

const token = await getDevToken();

const browser = await chromium.launch();
const failures = [];

for (const width of WIDTHS) {
  const ctx = await browser.newContext({
    viewport: { width, height: 900 }, deviceScaleFactor: 1 });
  // Seed the bearer token before any page script runs, so App() sees
  // hasToken===true on first render and skips the login screen.
  await ctx.addInitScript(tok => {
    localStorage.setItem('sa_auth_token', tok);
  }, token);
  const page = await ctx.newPage();

  // Shared assertion: same scrollWidth <= innerWidth check the screen-level
  // loop always used, parameterized by the failure label so tab checks can
  // report `screen/tab @ width` instead of just `screen @ width`.
  const checkOverflow = async (label) => {
    const overflow = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
    }));
    const ok = overflow.scrollWidth <= overflow.innerWidth;
    if (!ok) {
      failures.push(`${label} @ ${width}px — scrollWidth ${overflow.scrollWidth} > ${overflow.innerWidth}`);
    }
    return ok;
  };

  for (const { name: screen, tabs } of NORMALIZED_SCREENS) {
    await page.goto(APP_URL, { waitUntil: 'networkidle' });
    // The owner's operator code arrives after /auth/me (PR-040).
    await page.waitForFunction(() => window.saUser
      && (window.saUser.role !== 'owner' || ['ready', 'failed'].includes(window.saOperatorState)),
      null, { timeout: 30000 }).catch(() => {});
    // The prototype does no URL routing — drive it through the app's own nav
    // (window.__auditNav, index.html's test seam).
    const navigated = await page.evaluate(s => {
      if (typeof window.__auditNav !== 'function') return false;
      window.__auditNav(s);
      return true;
    }, screen);
    if (!navigated) {
      console.error(`FATAL: window.__auditNav missing — cannot navigate to "${screen}". ` +
                    'Every screenshot would be the same screen and results would be meaningless.');
      await browser.close();
      process.exit(2);
    }
    await page.waitForTimeout(600);

    const ok = await checkOverflow(screen);
    await page.screenshot({
      path: path.join(OUT, `${screen}-${width}${ok ? '' : '-FAIL'}.png`),
      fullPage: true });

    // Click into each inner tab and re-assert. Same instrument-broken vs
    // app-overflows distinction as the missing-nav-seam guard above: if a
    // tab button can't be found/clicked, the harness itself is unreliable
    // for this screen, so it's exit 2, not a scored failure.
    for (const tabLabel of tabs) {
      const tabButton = page.getByRole('button', { name: tabLabel }).first();
      try {
        await tabButton.click({ timeout: 5000 });
      } catch (e) {
        console.error(`FATAL: could not click tab "${tabLabel}" on screen "${screen}" — ` +
                      `tab traversal is unreliable, results would be meaningless. (${e.message})`);
        await browser.close();
        process.exit(2);
      }
      await page.waitForTimeout(300);

      const tabLabelPath = `${screen}/${tabLabel}`;
      const tabOk = await checkOverflow(tabLabelPath);
      await page.screenshot({
        path: path.join(OUT, `${screen}-${slugify(tabLabel)}-${width}${tabOk ? '' : '-FAIL'}.png`),
        fullPage: true });
    }
  }
  await ctx.close();
}

// ── Guard: the hamburger menu's search input must accept typed text ──────────
// The overflow assertion above structurally cannot see a control that renders
// at the right size but silently discards input. Five screens shipped
// `search="" setSearch={()=>{}}`, which made TopNav's controlled input reset
// after every keystroke — and since Task 13 the hamburger IS the only search
// below 1024px, so that input was the whole affordance. Assert on inbox: it's
// one of the five, and it's where a brief notification lands.
{
  const TYPED = 'MARUTI';
  const ctx = await browser.newContext({ viewport: { width: 390, height: 900 } });
  await ctx.addInitScript(tok => { localStorage.setItem('sa_auth_token', tok); }, token);
  const page = await ctx.newPage();
  await page.goto(APP_URL, { waitUntil: 'networkidle' });
  const navigated = await page.evaluate(() => {
    if (typeof window.__auditNav !== 'function') return false;
    window.__auditNav('inbox');
    return true;
  });
  if (!navigated) {
    console.error('FATAL: window.__auditNav missing — cannot reach inbox for the search-typing guard.');
    await browser.close();
    process.exit(2);
  }
  await page.waitForTimeout(600);

  // Instrument-broken (menu/input unreachable) is exit 2, same as the nav seam
  // and tab-click guards; only a wrong VALUE is a scored app failure.
  const input = page.locator('.mobile-menu input').first();
  try {
    await page.locator('.nav-hamburger button').last().click({ timeout: 5000 });
    await input.waitFor({ state: 'visible', timeout: 5000 });
    await input.pressSequentially(TYPED, { timeout: 5000 });
  } catch (e) {
    console.error('FATAL: could not open the hamburger menu / reach its search input on '
      + `inbox @ 390px — the typing guard proves nothing. (${e.message})`);
    await browser.close();
    process.exit(2);
  }
  const got = await input.inputValue();
  if (got !== TYPED) {
    failures.push(`inbox hamburger search @ 390px — typed "${TYPED}" but the input reads `
      + `"${got}" (controlled input discarding keystrokes)`);
  }
  await ctx.close();
}

/* Guard 2 (2026-08-20): the alert card's "Next step" fold must actually reveal
 * its remediation. A collapsed fold and a fold whose body renders empty look
 * identical to every layout assertion above — and the remediation is the only
 * part of a watchdog alert that tells you what to do. */
{
  const ctx = await browser.newContext({ viewport: { width: 390, height: 900 } });
  await ctx.addInitScript(tok => { localStorage.setItem('sa_auth_token', tok); }, token);
  const page = await ctx.newPage();
  await page.goto(APP_URL, { waitUntil: 'networkidle' });
  const navigated = await page.evaluate(() => {
    if (typeof window.__auditNav !== 'function') return false;
    window.__auditNav('inbox');
    return true;
  });
  if (!navigated) {
    console.error('FATAL: window.__auditNav missing — cannot reach inbox for the fold guard.');
    await browser.close();
    process.exit(2);
  }
  await page.waitForTimeout(600);

  const fold = page.getByRole('button', { name: 'Next step' }).first();
  try {
    await page.getByRole('button', { name: 'Alerts', exact: true }).click({ timeout: 5000 });
    await page.waitForTimeout(400);
    await fold.waitFor({ state: 'visible', timeout: 5000 });
    if (await fold.getAttribute('aria-expanded') !== 'false') {
      throw new Error('fold did not start collapsed');
    }
    await fold.click({ timeout: 5000 });
    await page.waitForTimeout(250);
  } catch (e) {
    console.error('FATAL: no collapsed "Next step" fold on the Alerts tab — seed alert '
      + `fixtures first (python scripts/seed_fixture_ui.py --with-alerts). (${e.message})`);
    await browser.close();
    process.exit(2);
  }
  const expanded = await fold.getAttribute('aria-expanded');
  const revealed = (await fold.evaluate(
    el => (el.parentElement.textContent || '').replace(el.textContent || '', '').trim()));
  if (expanded !== 'true' || revealed.length === 0) {
    failures.push('inbox alerts @ 390px — clicking "Next step" left aria-expanded='
      + `"${expanded}" and revealed ${revealed.length} chars of remediation`);
  }
  await ctx.close();
}

await browser.close();

if (failures.length) {
  console.error(`\n✗ ${failures.length} failure(s):`);
  for (const f of failures) console.error('  ' + f);
  console.error(`\nScreenshots in ${OUT}`);
  process.exit(1);
}
const totalTabs = NORMALIZED_SCREENS.reduce((n, s) => n + s.tabs.length, 0);
console.log(`✓ no horizontal overflow across ${SCREENS.length} screens `
  + `(+ ${totalTabs} inner tabs) × ${WIDTHS.length} widths`);
console.log('✓ hamburger search input accepts typed text (inbox @ 390px)');
console.log('✓ alert card "Next step" fold opens and reveals its remediation (inbox @ 390px)');
console.log(`Screenshots in ${OUT} — eyeball the 1280px set for under-distribution.`);
process.exit(0);
