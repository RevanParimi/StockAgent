// The data the member screens read. Market data comes only from the API (see
// "Market data" below); sample values for demo mode live in demo-fixtures.js.
// The agents' task catalogue is the owner's Agents page's own (agents-page.jsx,
// PR-040), and the Learn course went with the Learn page.

// ─── Market data ───────────────────────────────────────────────────────────
// Every market global starts empty. /ui/bootstrap fills them; until it
// answers a screen shows "Loading…", and if it fails the screen says the data
// is unavailable. Nothing falls back to sample values (PR-001). Demo mode
// (?demo=1, index.html) is the one exception: it installs demo-fixtures.js's
// sample values instead and makes no market API call.
//
// window.__apiState: 'loading' | 'ready' | 'failed' | 'demo'. App() re-renders
// through window.__onApiReady when it settles either way.
// PR-010: member copy has no internal words (verdict, conviction, shelf, regime, agent take).
// Server text kept for the audit trail (a reason, a rule note) reaches the screen through
// this, so the stored words stay as they are and a member reads ours. Case is kept:
// "Verdict" -> "View", "analysis verdict NEUTRAL" -> "our view NEUTRAL".
// The market mood's plain words (core/delivery/brief.py _REGIME_PLAIN).
// What each word a table shows means, under that table (PR-010). Two vocabularies: the research
// view of a stock (the watchlist; a holding with no daily review) and the daily review's action on
// a holding (core/portfolio/advisor.py; autopilot.execute_advice trades Add, Trim, Exit, Switch).
// A watchlist BUY is itself a buy candidate under autopilot (core/discovery/candidates.py
// buy_candidates, discovery.watchlist_buys), so the Buy line says so.
window.SA_VIEW_MEANINGS = 'Buy: our research favours owning it. With autopilot on, a stock on your watchlist rated '
                        + 'Buy may be bought with paper money if it passes our checks. Neutral: no clear case either '
                        + 'way. Sell: our research is against owning it. Strong: the same view, held more firmly.';
window.SA_ACTION_MEANINGS = 'Hold: keep it as it is. Add: buy more. Trim: sell part (a holding of one share is sold in full). '
                          + 'Exit: sell all of it. Switch: sell all of it and move the money into another stock, if '
                          + 'that one passes our checks. Not reviewed: the daily review made no call. With autopilot on, '
                          + 'Add, Trim, Exit and Switch become paper trades, within our limits; with it off they are advice only.';
window.SA_MOOD = { MACRO_CRISIS: 'Crisis', RISK_OFF: 'Cautious', MOMENTUM_EXTENDED: 'Overextended',
                   RISK_ON: 'Constructive', OVERSOLD: 'Oversold', NORMAL: 'Steady' };
window.saPlainWords = function saPlainWords(text) {
  const keep = (to) => (m) => (m[0] === m[0].toUpperCase() && m[0] !== m[0].toLowerCase()
    ? to[0].toUpperCase() + to.slice(1) : to);
  // The rules are narrow on purpose: this also runs on a model's thesis, where "a new tax
  // regime", "off-the-shelf", "shelf life" and "the Supreme Court's verdict" are ordinary words.
  return String(text == null ? '' : text)
    .replace(/\bshelf verdicts\b/gi, keep('views'))
    .replace(/\bshelf verdict\b/gi, keep('view'))
    .replace(/\banalysis verdicts?\b/gi, keep('our view'))
    .replace(/\bverdictless\b/gi, keep('without a view'))
    .replace(/(?<!\b(?:court|courts|tribunal|nclt|nclat|sc|jury|judges?)['’]?s?\s)\bverdicts\b/gi, keep('views'))
    .replace(/(?<!\b(?:court|courts|tribunal|nclt|nclat|sc|jury|judges?)['’]?s?\s)\bverdict\b/gi, keep('view'))
    .replace(/\bconvictions?\b/gi, keep('confidence'))
    .replace(/(?<![-\w])(?:market\s+)?crisis regimes?\b/gi, keep('market crisis'))
    .replace(/\bresearch shelf\b/gi, keep('idea list'))
    .replace(/\b(?:([Mm])arket\s+)?regimes?\s+([A-Z][A-Z_]{2,})\b/g, (m, c, code) =>
      (c ? c + 'arket mood ' : (m[0] === 'R' ? 'Market mood ' : 'market mood ')) + (window.SA_MOOD[code] || code.replace(/_/g, ' ').toLowerCase()))
    .replace(/\bmarket regimes?\b/gi, keep('market mood'))
    .replace(/\bshelf ideas\b/gi, keep('ideas'))
    .replace(/\bshelf idea\b/gi, keep('idea'))
    .replace(/\b(the|our)\s+shelf['’]s\b/gi, (m, w) => w + " idea list's")
    .replace(/\b(the|our|discovery)\s+shelf\b(?!\s*(?:life|space|prospectus|registration|offer))/gi, (m, w) => w + ' idea list')
    .replace(/\b(ideas?|were|was|been|being)\s+shelved\b/gi, (m, w) => w + ' listed')
    .replace(/\bagent takes?\b/gi, keep('why'));
};

Object.assign(window, {
  AGENTS: [], TICKERS: [], WATCHLIST: [], TRENDING: [], SUGGESTIONS: [], CATEGORIES: [],
  MARKET_TODAY: null, MARKET_MONTH: null, NIFTY50: null, NIFTY_AUTO_HISTORY: [],
  PORTFOLIO_LEARNINGS: null, AGENT_TASK_FLAGS: {},
  // Questions only, never a claim about a stock (same list as the server's).
  CHAT_SEEDS: [
    'How is my portfolio doing?',
    'What moved the market today?',
    'What should I watch in my holdings this week?',
    'Explain our latest view on one of my stocks',
  ],
});
window.__apiReady = false;
window.__apiState = 'loading';

function saApiSettled(state) {
  window.__apiState = state;
  window.__apiReady = state === 'ready' || state === 'demo';
  if (typeof window.__onApiReady === 'function') window.__onApiReady();
}

function saApplyDemoFixtures() {
  Object.assign(window, window.saDemoFixtures || {});
  window.__learningsLive = false;
  saApiSettled('demo');
}

if (window.saDemoMode) {
  // index.html requests demo-fixtures.js only in demo mode, without blocking
  // the page: apply it now if it has run, else when it has (PR-040).
  if (window.saDemoFixtures) saApplyDemoFixtures();
  else window.addEventListener('sa-demo-fixtures', saApplyDemoFixtures, { once: true });
} else {
  // FIX-101: the server answers from stored prices. When it says a newer reading is on
  // its way, the market's figures are read again, a few times at most.
  let rereads = 0;
  const readAgain = (d) => {
    if (!d._refreshing || rereads >= 3) return;
    rereads += 1;
    setTimeout(async () => {
      try {
        const res = await fetch('/ui/bootstrap');
        if (!res.ok) return;
        const next = await res.json();
        for (const key of ['TICKERS', 'TRENDING', 'SUGGESTIONS']) {
          if (Array.isArray(next[key])) window[key] = next[key];
        }
        if (next.MARKET_TODAY) window.MARKET_TODAY = next.MARKET_TODAY;
        if (next.MARKET_MONTH) window.MARKET_MONTH = next.MARKET_MONTH;
        window.NIFTY50 = next.NIFTY50 || null;
        if (Array.isArray(next.NIFTY_AUTO_HISTORY)) window.NIFTY_AUTO_HISTORY = next.NIFTY_AUTO_HISTORY;
        window.__apiFetchedAt = next._fetchedAt;
        saApiSettled('ready');
        readAgain(next);
      } catch (e) { /* what is on the screen stays, with its dates */ }
    }, 4000);
  };

  (async function loadFromAPI() {
    try {
      const res = await fetch('/ui/bootstrap');
      if (!res.ok) throw new Error('bootstrap HTTP ' + res.status);
      const d = await res.json();

      if (Array.isArray(d.AGENTS))      window.AGENTS      = d.AGENTS;
      if (Array.isArray(d.TICKERS))     window.TICKERS     = d.TICKERS;
      if (Array.isArray(d.WATCHLIST))   window.WATCHLIST   = d.WATCHLIST;
      if (Array.isArray(d.TRENDING))    window.TRENDING    = d.TRENDING;
      if (Array.isArray(d.SUGGESTIONS)) window.SUGGESTIONS = d.SUGGESTIONS;
      if (Array.isArray(d.CATEGORIES))  window.CATEGORIES  = d.CATEGORIES;
      if (d.MARKET_TODAY)               window.MARKET_TODAY = d.MARKET_TODAY;
      if (d.MARKET_MONTH)               window.MARKET_MONTH = d.MARKET_MONTH;
      window.NIFTY50 = d.NIFTY50 || null;
      if (Array.isArray(d.NIFTY_AUTO_HISTORY)) window.NIFTY_AUTO_HISTORY = d.NIFTY_AUTO_HISTORY;
      if (d.CHAT_SEEDS?.length)         window.CHAT_SEEDS  = d.CHAT_SEEDS;

      // T2.2 — the persisted agent task flags; the owner's Agents page applies
      // them to its catalogue (agents-page.jsx).
      window.AGENT_TASK_FLAGS = (d.AGENT_TASK_FLAGS && typeof d.AGENT_TASK_FLAGS === 'object')
        ? d.AGENT_TASK_FLAGS : {};

      window.__apiLive      = d._liveData ?? false;
      window.__apiFetchedAt = d._fetchedAt;
      saApiSettled('ready');
      readAgain(d);
    } catch (e) {
      console.warn('[StockAgent] Bootstrap API unavailable — market data shown as unavailable.', e);
      saApiSettled('failed');
    }

    await saLoadLearnings();
  })();
}

// T2.5 — recent verdict changes, fetched separately (not in bootstrap to keep it
// fast). They depend on the viewer: the viewer's own stocks join the shared ones
// (FIX-010). So a sign-in after this page loaded fetches them again
// (window.saSetToken in index.html calls this).
//
// The list names the viewer's own holdings, so it never outlives its viewer:
// every change of account passes through sign-out (window.saClearToken: the
// button, an expired session, a deleted account), which drops it, so the next
// account's failed fetch shows no list; and an answer that arrives after a
// sign-out is discarded.
let saLearningsViewer = 0;
function saForgetLearnings() {
  if (window.saDemoMode) return;
  saLearningsViewer += 1;
  window.PORTFOLIO_LEARNINGS = null;
  window.__learningsLive = false;
  if (typeof window.__onApiReady === 'function') window.__onApiReady();
}
async function saLoadLearnings() {
  if (window.saDemoMode) return;
  const viewer = saLearningsViewer;
  try {
    const lr = await fetch('/ui/learnings');
    if (!lr.ok) return;
    const learnings = await lr.json();
    if (viewer !== saLearningsViewer) return;   // signed out meanwhile
    const live = (learnings.items?.length || 0) > 0;
    window.PORTFOLIO_LEARNINGS = live ? learnings : null;
    window.__learningsLive = live;
    if (typeof window.__onApiReady === 'function') window.__onApiReady();
  } catch {
    // no section: there is nothing real to show
  }
}
window.saLoadLearnings = saLoadLearnings;
window.saForgetLearnings = saForgetLearnings;
