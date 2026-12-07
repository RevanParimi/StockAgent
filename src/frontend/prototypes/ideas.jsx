// Ideas (PR-010): what we would buy next, from the discovery shelf (GET /discovery/shelf).
// Each idea says what it is, why, the price we would pay and the line that cancels it.
// Display only: no button here buys, promotes or drops anything. When the server does not
// answer the screen says so rather than show an old or sample list.
const { useState: useStateIdeas, useEffect: useEffectIdeas } = React;

const IDEA_VIEW = { 'STRONG BUY': 'Strong buy', 'BUY': 'Buy' };

const ideaPrice = (v) => '₹' + Number(v).toLocaleString('en-IN', { maximumFractionDigits: 2 });

// '2026-11-21' -> '21 Nov 2026'; '' when unreadable. A full timestamp (with a time and
// zone) is shown as its day in India, so a late-night UTC time does not read a day early.
function ideaDay(iso) {
  const raw = String(iso || '');
  const stamped = raw.length > 10 && /T\d\d:\d\d/.test(raw);
  const d = stamped ? new Date(/(Z|[+-]\d\d:?\d\d)$/.test(raw) ? raw : raw + 'Z') : new Date(raw.slice(0, 10) + 'T12:00:00Z');
  return isNaN(d) ? '' : d.toLocaleDateString('en-IN', { timeZone: stamped ? 'Asia/Kolkata' : 'UTC', day: 'numeric', month: 'short', year: 'numeric' });
}

// The buy doors trim and upper-case the band's verdict (shelf.py band_verdict) and the model's verdict
// ignoring case, underscores and extra spaces (plain_verdict). The screen reads both the same way, so
// a verdict a door would not read as a buy is not listed. A held or gated stock can still be listed:
// the intro says so.
const ideaBand = (v) => String(v || '').toUpperCase().trim();
const ideaVerdict = (v) => String(v || '').toUpperCase().replace(/[_\s]+/g, ' ').trim();

// The thesis is cut to a fixed length on the server and can stop mid-word: say so.
function ideaCut(text) {
  const t = window.saPlainWords(text).trim();
  return t && !/[.!?)"'’”]$/.test(t) ? t.replace(/[\s,;:–—-]+$/, '') + '…' : t;
}

// An idea is on the list when it is active and both the analysis's band and the
// model rate it a Buy (the rule every buy door applies, core/discovery/shelf.py).
function ideasToShow(shelf) {
  return (shelf?.ideas || [])
    .filter(i => i && i.status === 'active' && IDEA_VIEW[ideaBand(i.verdict)] && IDEA_VIEW[ideaVerdict(i.model_verdict)])
    .sort((a, b) => (b.conviction || 0) - (a.conviction || 0));
}

function IdeaCard({ idea, openChat }) {
  const low = Number(idea.entry_low), high = Number(idea.entry_high), cancel = Number(idea.invalidation_level);
  const dived = ideaDay(idea.dived || idea.source_screen_date || idea.added);
  const label = { fontSize: 11, fontWeight: 700, color: 'var(--ink-3)', textTransform: 'uppercase', letterSpacing: '.08em' };
  return (
    <div className="card sa-idea" style={{ padding: '18px 20px' }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 10, flexWrap: 'wrap', marginBottom: 6 }}>
        <span className="mono" style={{ fontSize: 17, fontWeight: 800 }}>{idea.symbol}</span>
        {idea.industry && <span style={{ fontSize: 12, color: 'var(--ink-3)' }}>{idea.industry}</span>}
        <span style={{ marginLeft: 'auto', fontSize: 11, fontWeight: 700, padding: '3px 9px', borderRadius: 999,
          background: 'var(--buy-soft)', color: 'var(--buy-strong)' }}>
          Our view: {IDEA_VIEW[ideaBand(idea.verdict)]} · confidence {Math.round((idea.conviction || 0) * 100)}%
        </span>
      </div>
      {idea.thesis && (
        <div style={{ fontSize: 13, lineHeight: 1.55, color: 'var(--ink-2)', marginBottom: 10 }}>
          <b>Why:</b> {ideaCut(idea.thesis)}
        </div>
      )}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 10 }}>
        <div>
          <div style={label}>Price we would pay</div>
          <div style={{ fontSize: 13, marginTop: 2 }}>
            {high > 0 ? <>up to <b className="mono">{ideaPrice(high)}</b>
              {low > 0 && <span style={{ color: 'var(--ink-3)' }}> (the planned range is {ideaPrice(low)} to {ideaPrice(high)})</span>}</>
              : <span style={{ color: 'var(--ink-3)' }}>not set yet</span>}
          </div>
        </div>
        <div>
          <div style={label}>We do not buy it at or below</div>
          <div style={{ fontSize: 13, marginTop: 2 }}>
            {cancel > 0 ? <>a close of <b className="mono">{ideaPrice(cancel)}</b> or lower <span style={{ color: 'var(--ink-3)' }}>(a line set from its usual price swings when it was researched)</span></>
              : <span style={{ color: 'var(--ink-3)' }}>no price line set yet</span>}
          </div>
        </div>
      </div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginTop: 12, flexWrap: 'wrap' }}>
        {dived && <span style={{ fontSize: 11, color: 'var(--ink-3)' }}>Last researched {dived}</span>}
        {openChat && (
          <button className="sa-ask-why" onClick={() => openChat(`Why is ${idea.symbol} one of the ideas you would buy next? Explain in plain words.`)}
            style={{ marginLeft: 'auto', background: 'none', border: 'none', padding: 0, cursor: 'pointer',
              fontSize: 11, fontWeight: 600, color: 'var(--violet)' }}>Ask why</button>
        )}
      </div>
    </div>
  );
}

function IdeasPage({ onNav, openChat }) {
  const [state, setState] = useStateIdeas({ status: 'loading', shelf: null });
  const load = async () => {
    setState({ status: 'loading', shelf: null });
    if (window.saDemoMode) { setState({ status: 'unavailable', shelf: null }); return; }
    try {
      const res = await fetch('/discovery/shelf');
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const shelf = await res.json();
      if (!shelf || !Array.isArray(shelf.ideas)) throw new Error('no ideas list');
      setState({ status: 'ready', shelf });
    } catch (e) { setState({ status: 'unavailable', shelf: null }); }
  };
  useEffectIdeas(() => { load(); }, []);

  const ideas = state.status === 'ready' ? ideasToShow(state.shelf) : [];
  const updated = state.status === 'ready' ? ideaDay(state.shelf.updated_at) : '';
  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg-base)' }}>
      <TopNav active="ideas" onNav={onNav}/>
      <main style={{ maxWidth: 860, margin: '0 auto', padding: 'var(--main-py) var(--main-px) 96px' }}>
        <h1 style={{ fontSize: 24, fontWeight: 800, margin: '0 0 4px' }}>Ideas</h1>
        <p style={{ fontSize: 13, color: 'var(--ink-3)', margin: '0 0 18px', lineHeight: 1.6 }}>
          What we would buy next. Each one is researched first. We buy only within the price shown, and not after a close at or below the line shown. An idea can still be passed over on the day: for a stock we already hold, or when our checks no longer pass.
          {updated && ` List updated ${updated}.`}
        </p>
        {state.status === 'loading' && (
          <div style={{ height: 160, borderRadius: 16, background: 'var(--bg-tinted)', animation: 'pulse 1.4s ease-in-out infinite' }}/>
        )}
        {state.status === 'unavailable' && (
          <div className="card sa-unavailable" style={{ padding: '40px 24px', textAlign: 'center' }}>
            <div style={{ fontSize: 17, fontWeight: 700, marginBottom: 6 }}>Ideas are unavailable right now</div>
            <p style={{ fontSize: 13, color: 'var(--ink-3)', margin: '0 auto 18px', maxWidth: 380, lineHeight: 1.6 }}>
              {window.saDemoMode ? 'The sample view has no live list.' : 'The server did not answer.'} Nothing is shown rather than an old or sample list.
            </p>
            {!window.saDemoMode && <button onClick={load} style={{ padding: '10px 18px', border: 'none', borderRadius: 10,
              background: 'linear-gradient(135deg, var(--cyan), var(--violet))', color: '#fff',
              fontSize: 13, fontWeight: 700, cursor: 'pointer' }}>Try again</button>}
          </div>
        )}
        {state.status === 'ready' && ideas.length === 0 && (
          <div className="card sa-ideas-empty" style={{ padding: '32px 24px', textAlign: 'center', fontSize: 14, color: 'var(--ink-2)' }}>
            No idea is ready to buy right now. The weekly search adds one when a stock passes our checks.
          </div>
        )}
        {ideas.length > 0 && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {ideas.map(i => <IdeaCard key={i.symbol} idea={i} openChat={openChat}/>)}
          </div>
        )}
      </main>
    </div>
  );
}
window.IdeasPage = IdeasPage;
window.ideasToShow = ideasToShow;
