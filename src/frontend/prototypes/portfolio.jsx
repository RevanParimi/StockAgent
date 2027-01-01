// Portfolio page — beginner-friendly view of holdings, P/L, agent take, trade history, learnings
const { useState: useStatePf, useEffect: useEffectPf, useRef: useRefPf } = React;

// ── Live data ──────────────────────────────────────────────────────────────
// GET /portfolio (+ digest). status: 'loading' | 'live' | 'unavailable' | 'demo'.
// Sample data renders ONLY in demo mode (?demo=1, demo-fixtures.js). When the
// API is unreachable the page says the portfolio is unavailable (PR-001).

function fmtIST(ts, dateStr) {
  try {
    if (ts) {
      const d = new Date(ts);
      if (!isNaN(d)) return d.toLocaleString('en-IN', {
        timeZone: 'Asia/Kolkata', day: '2-digit', month: 'short',
        hour: '2-digit', minute: '2-digit', hour12: false });
    }
  } catch (e) { /* fall through */ }
  return dateStr || '';
}

// '2026-10-17' -> '17 Oct' ('17 Oct 2025' with the year); '' when unreadable.
function fmtDay(isoDate, withYear) {
  const d = new Date(String(isoDate || '').slice(0, 10) + 'T12:00:00Z');
  return isNaN(d) ? '' : d.toLocaleDateString('en-IN', { timeZone: 'UTC', day: 'numeric', month: 'short',
                                                        ...(withYear ? { year: 'numeric' } : {}) });
}

const fmtInr = (v) => '₹' + Math.round(Math.abs(v)).toLocaleString('en-IN');
const fmtSignedInr = (v) => (Math.round(v) >= 0 ? '+' : '-') + fmtInr(v);
const fmtSigned = (v, digits = 1) => {
  const r = Number(v.toFixed(digits));     // a tiny negative rounds to zero, signed '+'
  return (r >= 0 ? '+' : '-') + Math.abs(r).toFixed(digits) + '%';
};

function adaptHolding(h) {
  return {
    sym: h.symbol,
    sector: h.sector,
    qty: h.adj_qty,               // corp-action-adjusted — all math uses adj_*
    avgPrice: h.adj_avg_price,
    currentPrice: h.last_close,   // null when mark-to-market failed
    closeDate: h.last_close_date, // the date of that price's bar (SA-051)
    pnlPct: h.pnl_pct,            // null when mark-to-market failed
    buyDate: h.buy_date,
    rawAvgPrice: h.avg_buy_price, // before splits and bonuses: the basis a case's price line is in
  };
}

// PORT-UI-1: a fold's count says what the card inside lists. The history also holds capital
// deposits and dividends, which are not trades; the card's own "View all" counts transactions.
function tradeCountLabel(txns) {
  const n = txns.filter(t => t.side === 'BUY' || t.side === 'SELL').length;
  return n + (n === 1 ? ' trade' : ' trades');
}
function learningsCountLabel(items) {
  const misses = items.filter(it => it.kind === 'forecast-miss').length;
  const changes = items.length - misses;
  return misses ? `${changes} ${changes === 1 ? 'change' : 'changes'} · ${misses} ${misses === 1 ? 'miss' : 'misses'}` : changes;
}

function digestAlerts(digest) {
  if (!digest?.holdings?.length) return [];
  const esc = new Set(digest.escalations || []);
  return digest.holdings
    .filter(r => r.verdict && r.verdict !== 'NO_DATA' && r.reason)
    .sort((a, b) => (esc.has(b.symbol) ? 1 : 0) - (esc.has(a.symbol) ? 1 : 0))
    .slice(0, 4)
    .map(r => ({
      sym:  r.symbol,
      kind: esc.has(r.symbol) ? 'warn' : 'good',
      text: window.saPlainWords(r.plain?.why || r.reason),
    }));
}

function usePortfolioLive() {
  const [state, setState] = useStatePf({ status: 'loading', holdings: [], digest: null, perf: null, txns: [], cases: {} });
  const aliveRef = useRefPf(false);
  const wasLiveRef = useRefPf(false); // once true, a later reload failure must not downgrade live -> demo
  const rereads = useRefPf(0);        // FIX-101: how often a refreshing answer was read again

  const load = async () => {
    if (window.saDemoMode && window.PORTFOLIO) {
      if (aliveRef.current) setState({ status: 'demo', holdings: window.PORTFOLIO.holdings, digest: null });
      return;
    }
    try {
      // The five reads go out together (they used to wait on each other: the holdings
      // first, then four more one by one). Only /portfolio must succeed; the others are
      // optional and a failed one leaves its part empty. The screen paints once all five
      // have settled: the headline total needs the cash account, so painting the holdings
      // alone would show a wrong total for a moment.
      const optional = (url) => fetch(url).then(r => (r.ok ? r.json() : null)).catch(() => null);
      const [res, digest, perf, txnBody, caseBody] = await Promise.all([
        fetch('/portfolio'),
        optional('/portfolio/digest/latest'),            // 404 until the first advisor run
        optional('/portfolio/performance'),              // absent until cash accounting is on
        optional('/portfolio/transactions?limit=500'),
        optional('/portfolio/cases'),                    // PR-005: each holding's investment case
      ]);
      if (!res.ok) throw new Error('portfolio HTTP ' + res.status);
      const p = await res.json();
      const txns = (txnBody && txnBody.transactions) || [];
      const cases = {};
      for (const c of ((caseBody && caseBody.cases) || [])) if (c && c.symbol) cases[String(c.symbol).toUpperCase()] = c;
      wasLiveRef.current = true;
      // FIX-101: the server answered from stored prices and is fetching a newer one: read again.
      if (p.refreshing && rereads.current < 3) {
        rereads.current += 1;
        setTimeout(() => { if (aliveRef.current) load(); }, 4000);
      }
      if (aliveRef.current) setState({ status: 'live', holdings: (p.holdings || []).map(adaptHolding), digest, perf, txns, cases });
    } catch (e) {
      if (wasLiveRef.current) {
        console.warn('[Portfolio] reload failed — keeping last live data.', e);
        return;
      }
      console.warn('[Portfolio] live fetch failed — shown as unavailable.', e);
      if (aliveRef.current) setState({ status: 'unavailable', holdings: [], digest: null, perf: null, txns: [], cases: {} });
    }
  };

  useEffectPf(() => { aliveRef.current = true; load(); return () => { aliveRef.current = false; }; }, []);
  return { ...state, reload: load };
}

function AddHoldingModal({ onClose, onAdded }) {
  const [sym, setSym] = useStatePf('');
  const [results, setResults] = useStatePf([]);
  const [qty, setQty] = useStatePf('');
  const [buyDate, setBuyDate] = useStatePf(new Date().toISOString().slice(0,10));
  const [price, setPrice] = useStatePf('');
  const [err, setErr] = useStatePf('');
  const [saving, setSaving] = useStatePf(false);
  const timerRef = useRefPf(null);
  const aliveRef = useRefPf(true);
  useEffectPf(() => { aliveRef.current = true; return () => { aliveRef.current = false; clearTimeout(timerRef.current); }; }, []);

  const searchSym = (val) => {
    setSym(val.toUpperCase());
    setErr('');
    clearTimeout(timerRef.current);
    if (val.length < 2) { setResults([]); return; }
    timerRef.current = setTimeout(async () => {
      try {
        const res = await fetch(`/ui/search?q=${encodeURIComponent(val)}`);
        if (res.ok) {
          const d = await res.json();
          if (aliveRef.current) setResults(d.results || []);
        }
      } catch {}
    }, 350);
  };

  const submit = async () => {
    const q = parseFloat(qty);
    if (!sym.trim())        { setErr('Pick a stock symbol.'); return; }
    if (!(q > 0))           { setErr('Quantity must be a positive number.'); return; }
    setSaving(true); setErr('');
    const body = { symbol: sym.trim(), qty: q, buy_date: buyDate };
    if (price.trim() !== '') body.price = parseFloat(price);
    try {
      const res = await fetch('/portfolio/holdings', {
        method:'POST', headers:{ 'Content-Type':'application/json' }, body: JSON.stringify(body),
      });
      if (!res.ok) {
        const d = await res.json().catch(()=>({}));
        if (aliveRef.current) setErr(typeof d.detail === 'string' ? d.detail : `HTTP ${res.status}`);
        return;
      }
      onAdded();
    } catch (e) {
      if (aliveRef.current) setErr('Network error: ' + e.message);
    } finally {
      if (aliveRef.current) setSaving(false);
    }
  };

  const field = { width:'100%', padding:'10px 12px', borderRadius:9, border:'1px solid var(--border-strong)',
    background:'var(--bg-base)', color:'var(--ink-1)', fontSize:13, outline:'none', boxSizing:'border-box' };
  const label = { fontSize:11, fontWeight:700, color:'var(--ink-3)', textTransform:'uppercase',
    letterSpacing:'.1em', marginBottom:6, display:'block' };

  return (
    <>
      <div onClick={onClose} style={{ position:'fixed', inset:0, background:'rgba(15,23,42,.45)', backdropFilter:'blur(4px)', zIndex:60, animation:'fade-in .2s' }}/>
      <div style={{ position:'fixed', top:'50%', left:'50%', transform:'translate(-50%,-50%)', zIndex:65,
        width:'min(440px, calc(100vw - 32px))', background:'var(--bg-surface)', borderRadius:16,
        border:'1px solid var(--border)', boxShadow:'var(--shadow-lg, 0 24px 64px rgba(0,0,0,.35))', padding:24 }}>
        <div style={{ display:'flex', alignItems:'center', gap:12, marginBottom:18 }}>
          <div style={{ flex:1 }}>
            <div className="eyebrow" style={{ marginBottom:2 }}>Virtual holding</div>
            <div style={{ fontSize:16, fontWeight:700 }}>Add holding</div>
          </div>
          <button onClick={onClose} style={{ width:30, height:30, borderRadius:8, border:'1px solid var(--border)',
            background:'transparent', display:'grid', placeItems:'center', color:'var(--ink-2)', cursor:'pointer' }}>
            <Icon.X size={15}/>
          </button>
        </div>

        <div style={{ marginBottom:14, position:'relative' }}>
          <label style={label}>Symbol</label>
          <input value={sym} onChange={e=>searchSym(e.target.value)} placeholder="e.g. HDFCBANK, TCS, SUZLON"
            className="mono" style={field} autoFocus/>
          {results.length > 0 && (
            <div style={{ position:'absolute', top:'100%', left:0, right:0, zIndex:5, marginTop:4,
              background:'var(--bg-surface)', border:'1px solid var(--border)', borderRadius:10,
              boxShadow:'var(--shadow-md, 0 12px 32px rgba(0,0,0,.25))', overflow:'hidden', maxHeight:200, overflowY:'auto' }}>
              {results.map(r => (
                <button key={r.sym} onClick={()=>{ setSym(r.sym); setResults([]); }}
                  style={{ display:'flex', gap:10, alignItems:'center', width:'100%', padding:'9px 12px',
                    border:'none', background:'transparent', cursor:'pointer', textAlign:'left' }}
                  onMouseEnter={e=>e.currentTarget.style.background='var(--bg-tinted)'}
                  onMouseLeave={e=>e.currentTarget.style.background='transparent'}>
                  <span className="mono" style={{ fontWeight:700, fontSize:12, color:'var(--ink-1)' }}>{r.sym}</span>
                  <span style={{ fontSize:12, color:'var(--ink-3)', overflow:'hidden', textOverflow:'ellipsis', whiteSpace:'nowrap' }}>{r.name}</span>
                </button>
              ))}
            </div>
          )}
          <div style={{ fontSize:11, color:'var(--ink-3)', marginTop:5 }}>
            Sector is detected automatically. Any NSE symbol works — new ones get the generic analysis graph.
          </div>
        </div>

        <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr', gap:12, marginBottom:14 }}>
          <div>
            <label style={label}>Quantity</label>
            <input value={qty} onChange={e=>{ setQty(e.target.value); setErr(''); }} type="number" min="0" step="any" placeholder="10" className="mono" style={field}/>
          </div>
          <div>
            <label style={label}>Buy date</label>
            <input value={buyDate} onChange={e=>{ setBuyDate(e.target.value); setErr(''); }} type="date" className="mono" style={field}/>
          </div>
        </div>

        <div style={{ marginBottom:18 }}>
          <label style={label}>Buy price (optional)</label>
          <input value={price} onChange={e=>{ setPrice(e.target.value); setErr(''); }} type="number" min="0" step="any"
            placeholder="Leave blank to use the real NSE close on the buy date" className="mono" style={field}/>
        </div>

        {err && (
          <div style={{ padding:'10px 12px', borderRadius:9, background:'var(--sell-soft)', color:'var(--sell-strong)',
            fontSize:12, lineHeight:1.5, marginBottom:14 }}>{err}</div>
        )}

        <button onClick={submit} disabled={saving} style={{ width:'100%', padding:'11px 14px', border:'none', borderRadius:10,
          background:'linear-gradient(135deg, var(--cyan), var(--violet))', color:'#fff', fontSize:13, fontWeight:700,
          cursor: saving ? 'wait' : 'pointer', opacity: saving ? .6 : 1,
          display:'flex', alignItems:'center', justifyContent:'center', gap:8 }}>
          <Icon.Plus size={14}/> {saving ? 'Adding…' : 'Add to portfolio'}
        </button>
      </div>
    </>
  );
}

function PortfolioPage({ onNav, openChat }) {
  const [search, setSearch] = useStatePf('');
  const [range, setRange] = useStatePf('1M');
  const [addOpen, setAddOpen] = useStatePf(false);   // modal wired in Task 4
  const [recordOpen, setRecordOpen] = useStatePf(false);   // PR-020: the record, on its own page
  const live = usePortfolioLive();
  const isDemo = live.status === 'demo';
  const isLive = live.status === 'live';
  const holdings = live.holdings;

  // Demo keeps the sample aggregates; live computes from marked rows only.
  const demo = isDemo ? window.PORTFOLIO : null;
  const marked = holdings.filter(h => h.currentPrice != null);
  const invested = isDemo ? demo.totalCost
    : marked.reduce((s, h) => s + h.qty * h.avgPrice, 0);
  const totalValue = isDemo ? demo.totalValue
    : marked.reduce((s, h) => s + h.qty * h.currentPrice, 0);
  const totalReturn = totalValue - invested;
  const totalReturnPct = invested > 0 ? (totalReturn / invested) * 100 : 0;
  const r = isDemo ? (window.PORTFOLIO_RANGES || {})[range] : null;
  const alerts = isDemo ? demo.alerts : digestAlerts(live.digest);
  const perf = isLive ? live.perf : null;
  const cashLive = perf && perf.cash != null;
  const taxYears = (perf && perf.tax_estimate && perf.tax_estimate.years) || [];
  const taxYear = taxYears.length ? taxYears[taxYears.length - 1] : null;   // the latest year with a sale
  const heroValue = cashLive && perf.total_equity != null ? perf.total_equity : totalValue;
  const liveHist = (perf?.history || []).filter(pt => pt.total_equity != null);
  const showChart = isDemo || liveHist.length > 1;
  // The server's ranges (value points per tab) and each range's money-weighted
  // return beside the Nifty's: a deposit is never read as a gain (SA-051).
  const rangePoints = perf?.range_points || { '1W': 5, '1M': 22, '3M': 66, '6M': 132, '1Y': 252, 'All': 1000000 };
  const histWindow = rangePoints[range] || 22;
  const liveSlice = liveHist.slice(-histWindow);
  const rangeFig = perf?.ranges?.[range];
  // PORT-UI-2: the size-matched yardstick for this chip, the dated decision changes
  // (markers) and the before-vs-after rows, all from the server's period_view.
  const periodView = perf?.period_view || null;
  const yardFig = periodView?.yardstick?.[range];
  const changeMarks = periodView?.changes || [];
  const benchmark = perf?.benchmark || 'Nifty 50';
  // PORT-UI-3: with cash accounting on, the screen opens with the comparison (the sentence, the
  // chart, the side-by-side matrix) and the money moves under "Where the money is".
  const compare = perf?.compare || null;
  const cst = window.useCompareState(compare);
  // no usable `compare` (the server's comparison failed): the old hero and its own Nifty line stand
  const useCompare = isLive && cashLive && window.cmpUsable(compare);

  if (live.status === 'loading') {
    return (
      <div style={{ minHeight:'100vh', background:'var(--bg-base)' }}>
        <TopNav active="portfolio" onNav={onNav} search={search} setSearch={setSearch}/>
        <main style={{ maxWidth:1280, margin:'0 auto', padding:'var(--main-py) var(--main-px) 96px' }}>
          <div style={{ height:180, borderRadius:24, marginBottom:24, background:'var(--bg-tinted)', animation:'pulse 1.4s ease-in-out infinite' }}/>
          <div style={{ height:320, borderRadius:16, background:'var(--bg-tinted)', animation:'pulse 1.4s ease-in-out infinite' }}/>
        </main>
      </div>
    );
  }

  if (live.status === 'unavailable') {
    return (
      <div style={{ minHeight:'100vh', background:'var(--bg-base)' }}>
        <TopNav active="portfolio" onNav={onNav} search={search} setSearch={setSearch}/>
        <main style={{ maxWidth:1280, margin:'0 auto', padding:'var(--main-py) var(--main-px) 96px' }}>
          <div className="card sa-unavailable" style={{ padding:'40px 24px', textAlign:'center' }}>
            <div style={{ fontSize:17, fontWeight:700, marginBottom:6 }}>Your portfolio is unavailable right now</div>
            <p style={{ fontSize:13, color:'var(--ink-3)', margin:'0 auto 18px', maxWidth:380, lineHeight:1.6 }}>
              The server did not answer. Nothing is shown rather than an old or sample figure.
            </p>
            <button onClick={live.reload} style={{ padding:'10px 18px', border:'none', borderRadius:10,
              background:'linear-gradient(135deg, var(--cyan), var(--violet))', color:'#fff',
              fontSize:13, fontWeight:700, cursor:'pointer' }}>Try again</button>
          </div>
        </main>
      </div>
    );
  }

  if (isLive && recordOpen) {
    return (
      <div style={{ minHeight:'100vh', background:'var(--bg-base)' }}>
        <TopNav active="portfolio" onNav={onNav} search={search} setSearch={setSearch}/>
        <window.RecordPage onBack={() => setRecordOpen(false)}/>
      </div>
    );
  }

  return (
    <div style={{ minHeight:'100vh', background:'var(--bg-base)' }}>
      <TopNav active="portfolio" onNav={onNav} search={search} setSearch={setSearch}/>

      <main style={{ maxWidth:1280, margin:'0 auto', padding:'var(--main-py) var(--main-px) 96px' }}>
        {/* record-view.jsx is its own file: no button where it did not load. */}
        {isLive && window.RecordPage && (
          <div style={{ display:'flex', justifyContent:'flex-end', marginBottom:10 }}>
            <button type="button" className="rec-btn rec-open" onClick={() => setRecordOpen(true)}>The record, on one page</button>
          </div>
        )}
        {useCompare && (
          <section className="card pf-cmp-card pf-cmp-answercard" aria-label="Are we beating the Nifty 50?">
            <div className="pf-cmp-top">
              <span className="eyebrow">Portfolio · Live</span>
              {perf?.autopilot && <span className="pf-cmp-badge">AUTOPILOT</span>}
              {perf.day_change_pct != null && (
                <span className="pf-cmp-badge" style={{ color: perf.day_change_pct >= 0 ? '#15803d' : '#c2410c' }}>
                  {perf.day_change_pct >= 0 ? '+' : ''}{perf.day_change_pct.toFixed(2)}% today
                </span>
              )}
            </div>
            <window.CompareAnswer compare={compare} st={cst} perf={perf}/>
          </section>
        )}
        {/* Hero strip */}
        {!useCompare && <section className="pf-hero-section" style={{
          position:'relative', overflow:'hidden', borderRadius:24, marginBottom:24,
          background:'linear-gradient(135deg, #0a1628 0%, #134e5c 50%, #1a4a73 100%)',
          color:'#f1f5f9', padding:'28px var(--main-px)',
          display:'grid', gridTemplateColumns: showChart ? 'var(--hero-cols)' : '1fr', gap:32, alignItems:'center'
        }}>
          <div style={{ position:'absolute', top:'-30%', right:'-10%', width:520, height:520, borderRadius:'50%',
            background:'radial-gradient(circle, rgba(124,58,237,.32), transparent 65%)', filter:'blur(40px)' }}/>
          <div style={{ position:'absolute', bottom:'-40%', left:'-10%', width:480, height:480, borderRadius:'50%',
            background:'radial-gradient(circle, rgba(8,145,178,.4), transparent 65%)', filter:'blur(40px)' }}/>

          <div style={{ position:'relative', zIndex:2 }}>
            <div style={{ display:'flex', alignItems:'center', gap:10, marginBottom:8 }}>
              <div style={{ fontSize:11, fontWeight:700, letterSpacing:'.18em', color:'#94a3b8', textTransform:'uppercase' }}>
                Portfolio · {isDemo ? 'Demo' : 'Live'}
              </div>
              {isDemo && (
                <span style={{ fontSize:10, fontWeight:700, padding:'3px 8px', borderRadius:999,
                  background:'rgba(217,119,6,.25)', color:'#fcd34d', letterSpacing:'.06em' }}>
                  SAMPLE DATA
                </span>
              )}
              {isLive && perf?.autopilot && (
                <span style={{ fontSize:10, fontWeight:700, padding:'3px 8px', borderRadius:999,
                  background:'rgba(34,211,238,.18)', color:'#67e8f9', letterSpacing:'.06em' }}>
                  AUTOPILOT
                </span>
              )}
            </div>
            <div className="pf-hero-value-row" style={{ display:'flex', alignItems:'baseline', gap:14, marginBottom:12, flexWrap:'wrap' }}>
              <span className="pf-hero-value mono" style={{ fontSize:44, fontWeight:800, letterSpacing:'-0.02em' }}>
                ₹{Math.round(heroValue).toLocaleString('en-IN')}
              </span>
              {isDemo && (
                <span className="pf-hero-badge" style={{
                  fontSize:14, fontWeight:700, padding:'4px 10px', borderRadius:8,
                  background: demo.dayChange >= 0 ? 'rgba(34,197,94,.18)' : 'rgba(239,68,68,.18)',
                  color: demo.dayChange >= 0 ? '#86efac' : '#fca5a5'
                }}>
                  {demo.dayChange >= 0 ? '+' : ''}₹{Math.abs(demo.dayChange).toLocaleString('en-IN')} ({demo.dayChangePct >= 0 ? '+':''}{demo.dayChangePct.toFixed(2)}%) today
                </span>
              )}
              {isLive && cashLive && perf.day_change_pct != null && (
                <span className="pf-hero-badge" style={{
                  fontSize:14, fontWeight:700, padding:'4px 10px', borderRadius:8,
                  background: perf.day_change_pct >= 0 ? 'rgba(34,197,94,.18)' : 'rgba(239,68,68,.18)',
                  color: perf.day_change_pct >= 0 ? '#86efac' : '#fca5a5'
                }}>
                  {perf.day_change_pct >= 0 ? '+' : ''}{perf.day_change_pct.toFixed(2)}% today
                </span>
              )}
            </div>
            {isLive && (
              <div className="pf-hero-asof" style={{ fontSize:12, color:'#94a3b8', margin:'-6px 0 12px' }}>
                {cashLive && perf.as_of ? `Valued as of ${fmtDay(perf.as_of, true)}: the share values. Cash, capital added, realized P&L, tax and the holding count are live`
                  : 'At each holding’s latest price; a holding’s detail gives each price’s date'}
              </div>
            )}
            <div className="pf-hero-stats" style={{ display:'flex', gap:24, color:'#cbd5e1', fontSize:13, flexWrap:'wrap' }}>
              {/* "Capital added" is capital_in: the money put in, which trades never
                  move. "In stocks" and "Cash" are shares of total equity (SA-051). */}
              {cashLive ? (<>
                <Stat2 label="Capital added" value={fmtInr(perf.capital_in)}/>
                <Stat2 label="In stocks" value={perf.market_value != null ? fmtInr(perf.market_value - (perf.parked || 0)) : '—'} share={perf.in_stocks_pct}/>
                {/* FLOOR-1: idle cash held in a NIFTY 50 fund, part of market_value. */}
                {perf.parked > 0 && <Stat2 label="Parked in the index" value={fmtInr(perf.parked)} share={perf.parked_pct}/>}
                <Stat2 label="Cash" value={fmtInr(perf.cash)} share={perf.cash_pct}/>
              </>) : (
                <Stat2 label="Bought for" value={'₹'+Math.round(invested).toLocaleString('en-IN')}/>
              )}
              <Stat2 label="Total return"  value={((cashLive ? (perf.total_equity - perf.capital_in) : totalReturn)>=0?'+':'-')+'₹'+Math.abs(Math.round(cashLive ? (perf.total_equity - perf.capital_in) : totalReturn)).toLocaleString('en-IN')} pct={perf?.total_return_pct ?? totalReturnPct}/>
              {isDemo && <Stat2 label="Cash" value={'₹'+demo.cash.toLocaleString('en-IN')}/>}
              {/* SA-048: realized P&L net of trading costs, with the price gain
                  and the costs under it; the tax estimate is never taken from cash. */}
              {cashLive && perf.realized_pnl != null && (perf.realized ? (
                <Stat2 label="Realized P&L" value={fmtSignedInr(perf.realized.net_of_costs)}
                  sub={`${fmtSignedInr(perf.realized.gross)} before ${fmtInr(perf.realized.costs)} of costs`
                       + (perf.realized.estimated_costs > 0 ? ', partly estimated' : '')}/>
              ) : (
                <Stat2 label="Realized P&L" value={fmtSignedInr(perf.realized_pnl)}/>
              ))}
              {cashLive && taxYear && (
                <Stat2 label="Tax estimate" value={fmtInr(taxYear.total)}
                  sub={`FY ${taxYear.year}, not taken from cash`}/>
              )}
              <Stat2 label="Holdings"      value={holdings.length+' stocks'}/>
              {isLive && marked.length < holdings.length && (
                <Stat2 label="Unpriced" value={(holdings.length - marked.length)+' awaiting close'}/>
              )}
            </div>
            {isLive && cashLive && <VsNiftyLine v={perf.vs_nifty} benchmark={benchmark}/>}
          </div>

          {showChart && (
            <div className="pf-hero-chart" style={{ position:'relative', zIndex:2 }}>
              <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between', gap:10, marginBottom:8 }}>
                <div>
                  <div style={{ fontSize:11, color:'#94a3b8' }}>{isDemo ? `Value over ${r.label}` : `Return over ${range === 'All' ? 'all time' : range}`}</div>
                  {isDemo ? (
                    <div style={{ fontSize:13, fontWeight:700, color: r.change >= 0 ? '#86efac' : '#fca5a5' }}>
                      {r.change >= 0 ? '+' : ''}{r.change.toFixed(2)}%
                    </div>
                  ) : <RangeFigure fig={rangeFig} yard={yardFig} benchmark={benchmark}/>}
                </div>
                <DarkRangeTabs value={range} onChange={setRange}/>
              </div>
              {isDemo ? <Sparkline values={r.points} height={92} color="#22d3ee"/> : (
                <ValueChart values={liveSlice.map(pt => pt.total_equity)}
                  nifty={liveSlice.map(pt => (typeof pt.nifty_value === 'number' ? pt.nifty_value : null))}
                  benchmark={benchmark} height={92}
                  dates={liveSlice.map(pt => pt.date)} changes={changeMarks}/>
              )}
            </div>
          )}
        </section>}

        <div style={{ display:'grid', gridTemplateColumns:'var(--grid-portfolio)', gap:20 }}>
          {/* Holdings + learnings column. minWidth 0: a grid item's min-width is auto,
              so the holdings table's 640px would otherwise widen the page on a phone. */}
          <div style={{ display:'flex', flexDirection:'column', gap:20, minWidth:0 }}>
            {useCompare && (<>
              <window.CompareChartCard compare={compare} st={cst} changes={changeMarks}/>
              <window.CompareMatrix compare={compare} st={cst}/>
            </>)}
            {isLive && holdings.length === 0 ? (
              <EmptyPortfolio onAdd={()=>setAddOpen(true)}/>
            ) : (
              <HoldingsTable holdings={holdings} digest={live.digest} cases={live.cases} isLive={isLive}
                onAdd={()=>setAddOpen(true)} onRemoved={live.reload} openChat={openChat}/>
            )}
            {isLive && cashLive && <window.BuysFold/>}
            {/* PR-045: what the last review bought and why nothing more, then
                every trade with its price, result and reason, ahead of the
                analysis verdicts, which are not trades. PORT-UI-1: each is a folded row
                with its count, opened by a tap. */}
            {isLive && live.digest?.deployment && (
              <Fold title="New buys at the last review"
                    count={lastBuysCount(live.digest)}>
                <LastBuysCard digest={live.digest}/>
              </Fold>
            )}
            {isLive && live.txns.length > 0 && (
              <Fold title="Trade history" count={tradeCountLabel(live.txns)}>
                <TradeHistoryCard txns={live.txns}/>
              </Fold>
            )}
            {isLive && cashLive && periodView?.before_after?.length > 0 && (
              <Fold title="Did a change work? · before vs after" count={periodView.before_after.length + ' changes'}
                    cls="pf-fold-beforeafter">
                <BeforeAfterCard rows={periodView.before_after} benchmark={benchmark}/>
              </Fold>
            )}
            {isLive && cashLive && perf.closed_trades && (
              <Fold title={`Closed trades · ${perf.closed_trades.basis || 'before costs'}`} count={perf.closed_trades.count ?? 0}>
                <TradeRecordCard stats={perf.closed_trades}/>
              </Fold>
            )}
            {isDemo && <Fold title="Recent activity" count={(demo.recentActivity || []).length}>
              <ActivityCard items={demo.recentActivity}/>
            </Fold>}
            {(isDemo || window.__learningsLive) && window.PORTFOLIO_LEARNINGS && (
              <Fold title="Recent changes of view" cls="pf-fold-learn"
                    count={learningsCountLabel(window.PORTFOLIO_LEARNINGS.items || [])}>
                <LearningsSection learnings={window.PORTFOLIO_LEARNINGS} openChat={openChat}/>
              </Fold>
            )}
          </div>

          {/* Right rail */}
          <div style={{ display:'flex', flexDirection:'column', gap:20, minWidth:0 }}>
            {useCompare && <MoneyCard perf={perf} holdings={holdings} marked={marked} taxYear={taxYear}/>}
            {alerts.length > 0 && (
              <Fold title="What your agents are flagging" count={alerts.length} defaultOpen>
                <AlertsCard alerts={alerts} reviewDate={isLive ? live.digest?.date : null}/>
              </Fold>
            )}
            {holdings.length > 0 && (
              <Fold title="Allocation · share of the holdings" count={holdings.length + (holdings.length === 1 ? ' stock' : ' stocks')}>
                <AllocationCard holdings={holdings}/>
              </Fold>
            )}
            <AskAssistantCard openChat={openChat}/>
          </div>
        </div>
      </main>

      {addOpen && <AddHoldingModal onClose={()=>setAddOpen(false)}
        onAdded={()=>{ setAddOpen(false); live.reload(); }}/>}
    </div>
  );
}

// PORT-UI-3: "Where the money is": the shares of total equity as one bar, then the rows that used to
// be the dark hero's figures (capital, profit, costs, tax), folded. Nothing is removed, it moves in.
function MoneyCard({ perf, holdings, marked, taxYear }) {
  const stocks = perf.market_value != null ? perf.market_value - (perf.parked || 0) : null;
  const parts = [
    { key: 'stocks', label: `${holdings.length} stock${holdings.length === 1 ? '' : 's'}`, value: stocks, share: perf.in_stocks_pct, color: '#257de0' },
    ...(perf.parked > 0 ? [{ key: 'parked', label: 'Waiting in an index fund', value: perf.parked, share: perf.parked_pct, color: '#9dc8f7',
                            note: 'Idle cash sits in a Nifty 50 fund until a good idea comes.' }] : []),
    { key: 'cash', label: 'Cash', value: perf.cash, share: perf.cash_pct, color: '#94a3b8' },
  ];
  const kv = (label, value, sub) => (
    <div className="pf-kv" key={label}><span>{label}{sub && <small>{sub}</small>}</span><b className="mono">{value}</b></div>
  );
  const totalReturn = perf.total_equity != null ? perf.total_equity - perf.capital_in : null;
  return (<>
    <section className="card pf-cmp-card pf-money">
      <h2 className="pf-cmp-title">Where the money is</h2>
      <div className="pf-stack" role="img" aria-label={parts.map(p => `${p.label} ${p.share != null ? p.share.toFixed(1) + '%' : ''}`).join(', ')}>
        {parts.filter(p => typeof p.share === 'number' && p.share > 0).map(p => (
          <i key={p.key} style={{ flex: p.share, background: p.color }}/>
        ))}
      </div>
      {parts.map(p => (
        <div className="pf-money-row" key={p.key}>
          <span><i style={{ background: p.color }}/>{p.label}</span>
          <span className="mono">{p.value != null ? fmtInr(p.value) : '—'}{typeof p.share === 'number' ? ` · ${p.share.toFixed(1)}%` : ''}</span>
          {p.note && <small>{p.note}</small>}
        </div>
      ))}
      {holdings.length > marked.length && (
        <div className="pf-money-row"><span>Unpriced</span><span className="mono">{holdings.length - marked.length} awaiting close</span></div>
      )}
    </section>
    <Fold title="Profit, costs and tax" count={totalReturn != null ? fmtSignedInr(totalReturn) : null}>
      <div className="pf-kvs">
        {kv('Money put in', fmtInr(perf.capital_in))}
        {totalReturn != null && kv('Total return', `${fmtSignedInr(totalReturn)}${perf.total_return_pct != null ? ` (${fmtSigned(perf.total_return_pct)})` : ''}`)}
        {perf.realized_pnl != null && (perf.realized
          ? kv('From sold stocks, after costs', fmtSignedInr(perf.realized.net_of_costs),
               `${fmtSignedInr(perf.realized.gross)} before ${fmtInr(perf.realized.costs)} of costs${perf.realized.estimated_costs > 0 ? ', partly estimated' : ''}`)
          : kv('Realized P&L', fmtSignedInr(perf.realized_pnl)))}
        {perf.unrealized_pnl != null && kv('From stocks still held', fmtSignedInr(perf.unrealized_pnl))}
        {taxYear && kv('Tax estimate', fmtInr(taxYear.total), `FY ${taxYear.year}, not taken from cash`)}
      </div>
    </Fold>
  </>);
}

function EmptyPortfolio({ onAdd }) {
  return (
    <div className="card" style={{ padding:'48px 24px', textAlign:'center' }}>
      <div style={{ width:56, height:56, borderRadius:16, margin:'0 auto 16px',
        background:'linear-gradient(135deg, var(--cyan-soft), var(--violet-soft))',
        display:'grid', placeItems:'center', color:'var(--cyan)' }}>
        <Icon.Briefcase size={24}/>
      </div>
      <div style={{ fontSize:17, fontWeight:700, marginBottom:6 }}>No holdings yet</div>
      <p style={{ fontSize:13, color:'var(--ink-3)', margin:'0 auto 18px', maxWidth:380, lineHeight:1.6 }}>
        Add your first holding — any NSE stock — automobile, banking, IT,
        renewable energy and beyond. Mock money, real prices, real agent analysis.
      </p>
      <button onClick={onAdd} style={{ padding:'10px 18px', border:'none', borderRadius:10,
        background:'linear-gradient(135deg, var(--cyan), var(--violet))', color:'#fff',
        fontSize:13, fontWeight:700, cursor:'pointer', display:'inline-flex', alignItems:'center', gap:8 }}>
        <Icon.Plus size={14}/> Add holding
      </button>
    </div>
  );
}

// Range tabs for the dark hero — same shape as Home's RangeTabs but inverted colors.
function DarkRangeTabs({ value, onChange, options=['1W','1M','3M','6M','All'] }) {
  return (
    <div style={{
      display:'flex', gap:2, padding:3, background:'rgba(255,255,255,.08)',
      borderRadius:8, border:'1px solid rgba(255,255,255,.08)'
    }}>
      {options.map(o => (
        <button key={o} type="button" aria-pressed={value===o} onClick={()=>onChange(o)} style={{
          padding:'9px 12px', minHeight:36, borderRadius:6, border:'none',
          fontSize:11, fontWeight:700, letterSpacing:'.02em',
          fontFamily:'var(--font-mono, ui-monospace, monospace)',
          background: value===o ? 'rgba(255,255,255,.16)' : 'transparent',
          color: value===o ? '#f1f5f9' : '#94a3b8',
          cursor:'pointer', transition:'all .15s'
        }}>{o}</button>
      ))}
    </div>
  );
}

// pct: a gain or loss (coloured); share: a part of total equity (plain).
function Stat2({ label, value, pct, share, sub }) {
  return (
    <div>
      <div style={{ fontSize:10, color:'#94a3b8', textTransform:'uppercase', letterSpacing:'.12em', marginBottom:4 }}>{label}</div>
      <div className="mono" style={{ fontSize:15, fontWeight:700, color:'#f1f5f9' }}>
        {value} {pct !== undefined && pct !== null && (
          <span style={{ marginLeft:6, color: pct>=0 ? '#86efac' : '#fca5a5', fontSize:12 }}>
            ({pct>=0?'+':''}{pct.toFixed(1)}%)
          </span>
        )}
        {typeof share === 'number' && (
          <span style={{ marginLeft:6, color:'#cbd5e1', fontSize:12 }}>({share.toFixed(1)}%)</span>
        )}
      </div>
      {sub && <div style={{ fontSize:11, color:'#94a3b8', marginTop:2 }}>{sub}</div>}
    </div>
  );
}

// Server reasons in the screen's words.
function plainReason(reason) {
  return reason === 'younger' ? 'the portfolio is newer than that' : reason;
}

// One range's money-weighted return beside the Nifty's (results.vs_nifty).
function RangeFigure({ fig, yard, benchmark }) {
  if (!fig || !fig.available) {
    return (
      <div className="pf-range-figure" style={{ fontSize:13, fontWeight:700, color:'#94a3b8' }}>
        unavailable{fig?.reason ? ` (${plainReason(fig.reason)})` : ''}
      </div>
    );
  }
  return (
    <div className="pf-range-figure" style={{ fontSize:13, fontWeight:700 }}>
      <span style={{ color: fig.portfolio_pct >= 0 ? '#86efac' : '#fca5a5' }}>{fmtSigned(fig.portfolio_pct)}</span>
      <span style={{ color:'#94a3b8', fontWeight:600 }}> · {benchmark} {fmtSigned(fig.nifty_pct)}</span>
      {yard && <YardstickFigure yard={yard}/>}
    </div>
  );
}

// YARD-1's size-matched index over the same dates, by the size mix of today's holdings.
// It is the stocks' yardstick (cash not counted), so it is named as such, and a figure
// the server could not tell reads unavailable with its reason, never a guess.
function YardstickFigure({ yard }) {
  if (!yard.available) {
    return (
      <div className="pf-yardstick" style={{ fontSize:11, fontWeight:600, color:'#94a3b8', marginTop:2 }}>
        Size-matched index: unavailable{yard.reason ? ` (${yard.reason})` : ''}
      </div>
    );
  }
  return (
    <div className="pf-yardstick" style={{ fontSize:11, fontWeight:600, color:'#94a3b8', marginTop:2 }}
         title={yard.basis}>
      Size-matched index <span style={{ color:'#cbd5e1' }}>{fmtSigned(yard.pct)}</span>
      {' '}(stocks only, same deposits)
    </div>
  );
}

// "If this had been in the Nifty": the same deposits, each buying the index
// at its own day's close, against the portfolio, cash included (SA-051).
function VsNiftyLine({ v, benchmark }) {
  const box = { marginTop:14, fontSize:12, color:'#cbd5e1', lineHeight:1.6, maxWidth:560 };
  if (!v || !v.available || v.nifty_value == null) {
    return (
      <div className="pf-vs-nifty" style={box}>
        If this had been in the {benchmark}: unavailable{v?.reason ? ` (${plainReason(v.reason)})` : ''}.
      </div>
    );
  }
  const gap = v.gap_inr != null ? v.gap_inr : v.portfolio_value - v.nifty_value;
  const level = Math.abs(v.gap_points) < 0.05;
  return (
    <div className="pf-vs-nifty" style={box}>
      <div>
        If this had been in the {benchmark}: <b className="mono" style={{ color:'#f1f5f9' }}>{fmtInr(v.nifty_value)}</b>.
        {' '}The portfolio: <b className="mono" style={{ color:'#f1f5f9' }}>{fmtInr(v.portfolio_value)}</b>,
        {' '}{level ? 'level with it' : (
          <span style={{ color: gap >= 0 ? '#86efac' : '#fca5a5', fontWeight:700 }}>
            {fmtInr(gap)} {gap >= 0 ? 'ahead' : 'behind'} ({Math.abs(v.gap_points).toFixed(1)} points)
          </span>
        )}.
      </div>
      <div style={{ color:'#94a3b8' }}>
        {v.first_deposit ? `Since ${fmtDay(v.first_deposit, true)}: ` : ''}the portfolio {fmtSigned(v.portfolio_pct)},
        {' '}the {benchmark} {fmtSigned(v.nifty_pct)}, for the same deposits on the same days. Cash counts.
      </div>
    </div>
  );
}

// The value chart: the portfolio's equity and, dashed, the same deposits in
// the Nifty, on one scale. The Nifty line is drawn only through points with a
// value; a missing one leaves a gap, never a flat or carried-forward line.
function ValueChart({ values, nifty, benchmark, height=92, dates, changes }) {
  if (!values || values.length < 2) return null;
  const known = nifty.filter(v => v != null);
  const all = values.concat(known);
  const min = Math.min(...all), max = Math.max(...all);
  const span = max - min || 1;
  const w = 100;
  const x = (i) => (i / (values.length - 1)) * w;
  const y = (v) => height - ((v - min) / span) * height;
  const pts = values.map((v, i) => `${x(i)},${y(v)}`).join(' ');
  const runs = [];
  let run = [];
  nifty.forEach((v, i) => {
    if (v == null) { if (run.length) runs.push(run); run = []; }
    else run.push(`${x(i)},${y(v)}`);
  });
  if (run.length) runs.push(run);
  const drawn = runs.filter(r => r.length > 1);
  // The days a decision change went live (config/decision_changes.yaml, from the
  // server): a mark at the first value point on or after the day, only for a day
  // the curve covers. One mark per day; the ids are named under the chart.
  const marks = [];
  if (dates && dates.length === values.length && changes && changes.length) {
    const first = String(dates[0]).slice(0, 10), last = String(dates[dates.length - 1]).slice(0, 10);
    for (const ch of changes) {
      if (ch.date < first || ch.date > last) continue;
      const i = dates.findIndex(d => String(d).slice(0, 10) >= ch.date);
      if (i < 0) continue;
      const m = marks.find(k => k.date === ch.date);
      if (m) m.ids.push(ch.id); else marks.push({ date: ch.date, i, ids: [ch.id] });
    }
  }
  return (
    <div>
      <svg width="100%" height={height} viewBox={`0 0 ${w} ${height}`} preserveAspectRatio="none">
        <defs><linearGradient id="pf-value-grad" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stopColor="#22d3ee" stopOpacity=".25"/>
          <stop offset="100%" stopColor="#22d3ee" stopOpacity="0"/>
        </linearGradient></defs>
        <polygon points={`0,${height} ${pts} ${w},${height}`} fill="url(#pf-value-grad)"/>
        <polyline className="pf-value-line" points={pts} fill="none" stroke="#22d3ee" strokeWidth="1.6" vectorEffect="non-scaling-stroke"/>
        {marks.map(m => (
          <line key={m.date} className="pf-change-mark" x1={x(m.i)} x2={x(m.i)} y1="0" y2={height}
            stroke="#a78bfa" strokeWidth="1" strokeDasharray="2 3" vectorEffect="non-scaling-stroke">
            <title>{`${fmtDay(m.date, true)}: ${m.ids.join(', ')} went live`}</title>
          </line>
        ))}
        {drawn.map((r, k) => (
          <polyline key={k} className="pf-nifty-line" points={r.join(' ')} fill="none" stroke="#fbbf24"
            strokeWidth="1.4" strokeDasharray="4 3" vectorEffect="non-scaling-stroke"/>
        ))}
      </svg>
      <div style={{ display:'flex', gap:14, flexWrap:'wrap', fontSize:11, color:'#94a3b8', marginTop:6 }}>
        <span><span style={{ color:'#22d3ee' }}>━</span> Portfolio</span>
        <span className="pf-nifty-legend">
          <span style={{ color:'#fbbf24' }}>┅</span> {drawn.length ? `Same money in the ${benchmark}` : `${benchmark}: unavailable`}
        </span>
        {marks.length > 0 && (
          <span className="pf-change-legend">
            <span style={{ color:'#a78bfa' }}>┆</span> Went live: {marks.map(m => `${m.ids.join(' + ')} (${fmtDay(m.date)})`).join(', ')}
          </span>
        )}
      </div>
    </div>
  );
}

// PORT-UI-2: before vs after a chosen decision change. The server splits the closed
// trades by closing day and compares the portfolio with the Nifty either side; below
// its minimum of closed trades on each side the card says "too early to judge" and
// names the minimum. Both sides' figures are shown either way; a verdict is not
// a cause (other things change too).
function BeforeAfterCard({ rows, benchmark }) {
  const [id, setId] = useStatePf(rows[rows.length - 1].id);
  const row = rows.find(r => r.id === id) || rows[rows.length - 1];
  const side = (title, s, from) => {
    const f = s.portfolio_vs_nifty, t = s.trades;
    return (
      <div className="pf-ba-side" style={{ flex:'1 1 200px', minWidth:0 }}>
        <div style={{ fontSize:10, color:'var(--ink-3)', textTransform:'uppercase', letterSpacing:'.1em', fontWeight:700 }}>{title}</div>
        <div style={{ fontSize:11, color:'var(--ink-3)', marginBottom:6 }}>{from}</div>
        {f && f.available ? (
          <div className="mono pf-ba-return" style={{ fontSize:15, fontWeight:800, color:'var(--ink-1)' }}>
            {fmtSigned(f.portfolio_pct)}
            <span style={{ fontSize:12, fontWeight:600, color:'var(--ink-3)' }}> · {benchmark} {fmtSigned(f.nifty_pct)}</span>
          </div>
        ) : (
          <div className="pf-ba-return" style={{ fontSize:13, color:'var(--ink-3)' }}>
            Return: unavailable{f?.reason ? ` (${plainReason(f.reason)})` : ''}
          </div>
        )}
        <div className="pf-ba-trades" style={{ fontSize:12, color:'var(--ink-2)', marginTop:4 }}>
          {t.closed} closed trade{t.closed === 1 ? '' : 's'}
          {t.known > 0 && ` · win rate ${t.win_rate_pct.toFixed(0)}% · expectancy ${fmtSigned(t.expectancy_pct)} per trade`}
          {t.closed > t.known && ` · ${t.closed - t.known} with no recorded cost not counted`}
        </div>
      </div>
    );
  };
  return (
    <div className="pf-ba">
      <div role="group" aria-label="Choose a change" style={{ display:'flex', gap:6, flexWrap:'wrap', marginBottom:12 }}>
        {rows.map(r => (
          <button key={r.id} type="button" className={`pf-ba-pick${r.id === row.id ? ' on' : ''}`}
                  aria-pressed={r.id === row.id} onClick={() => setId(r.id)}>
            {window.saPlainWords(r.label)}
          </button>
        ))}
      </div>
      <div style={{ fontSize:13, color:'var(--ink-1)', marginBottom:10 }}>
        Live from {fmtDay(row.date, true)}: <b>{window.saPlainWords(row.label)}</b>.
      </div>
      <div style={{ display:'flex', gap:16, flexWrap:'wrap' }}>
        {side('Before', row.before, `from the first deposit to the last valuation before ${fmtDay(row.date)}`)}
        {side('After', row.after, row.after?.portfolio_vs_nifty?.from
          ? `from ${fmtDay(row.after.portfolio_vs_nifty.from)} (the last valuation before ${fmtDay(row.date)}) to the last valuation`
          : `from ${fmtDay(row.date)} to the last valuation`)}
      </div>
      <p className="pf-ba-note" style={{ fontSize:12, color:'var(--ink-3)', lineHeight:1.55, margin:'12px 0 0' }}>
        {row.verdict === 'too_early'
          ? `Too early to judge: it needs ${row.min_trades} closed trades on each side with a recorded cost, there are ${row.before.trades.known} before and ${row.after.trades.known} after.`
          : `Both sides have at least ${row.min_trades} closed trades. The figures are side by side; the market and other changes moved too, so this is not proof the change caused the difference.`}
      </p>
    </div>
  );
}

// The closed-trade record (results.trade_stats over the whole ledger).
function TradeRecordCard({ stats }) {
  const s = stats || {};
  const fig = (label, value, sub) => (
    <div key={label} style={{ minWidth:96 }}>
      <div style={{ fontSize:10, color:'var(--ink-3)', textTransform:'uppercase', letterSpacing:'.1em', fontWeight:700 }}>{label}</div>
      <div className="mono" style={{ fontSize:18, fontWeight:800, color:'var(--ink-1)' }}>{value}</div>
      {sub && <div style={{ fontSize:11, color:'var(--ink-3)' }}>{sub}</div>}
    </div>
  );
  let body;
  if (!s.count) {
    body = <div style={{ fontSize:13, color:'var(--ink-2)' }}>No closed trades yet. A trade counts once its last share is sold.</div>;
  } else if (!s.known) {
    body = <div style={{ fontSize:13, color:'var(--ink-2)' }}>{s.count} closed, none with a recorded cost.</div>;
  } else {
    body = (
      <>
        <div style={{ display:'flex', gap:22, flexWrap:'wrap', marginBottom:12 }}>
          {fig('Trades', String(s.known))}
          {fig('Win rate', `${s.win_rate_pct.toFixed(0)}%`, `${s.wins} won, ${s.losses} lost`)}
          {fig('Average win', s.avg_win_pct != null ? fmtSigned(s.avg_win_pct) : '—')}
          {fig('Average loss', s.avg_loss_pct != null ? fmtSigned(s.avg_loss_pct) : '—')}
          {fig('Expectancy', fmtSigned(s.expectancy_pct), 'per trade')}
        </div>
        <p style={{ fontSize:12, color:'var(--ink-3)', lineHeight:1.55, margin:0 }}>
          Expectancy is the average result per closed trade: win rate × average win − loss rate × average loss.
          A majority of winning trades can still lose money, so both are shown.
          {s.unknown > 0 && ` ${s.unknown} earlier trade${s.unknown === 1 ? '' : 's'} with no recorded cost not counted.`}
        </p>
      </>
    );
  }
  return (
    <div className="card pf-card-body sa-trade-record">
      <div className="eyebrow" style={{ marginBottom:14 }}>Closed trades · {s.basis || 'before costs'}</div>
      {body}
    </div>
  );
}

// Advisor verdicts (digest) + composite verdicts (TICKERS) share one color map.
const PF_VERDICT_COLORS = {
  'STRONG BUY':'var(--buy-strong)', 'BUY':'var(--buy)', 'NEUTRAL':'var(--neutral)',
  'SELL':'var(--sell)', 'STRONG SELL':'var(--sell-strong)',
  'HOLD':'var(--neutral)', 'TRIM':'var(--sell)', 'EXIT':'var(--sell-strong)',
  'SWITCH':'var(--violet)', 'ADD':'var(--buy)',
};

const PF_ACTIONS = ['HOLD', 'ADD', 'TRIM', 'EXIT', 'SWITCH', 'NOT REVIEWED'];   // the daily review's
const PF_RESEARCH_VIEWS = ['STRONG BUY', 'BUY', 'NEUTRAL', 'SELL', 'STRONG SELL'];  // the research's

// Digest advisor verdict first; composite window.TICKERS verdict as fallback.
// PR-007: the row's plain words. FIX-025 L3, FIX-028 I-1: a top-up that was not
// made, and a holding with no daily review, say so beside the verdict.
function agentTake(h, digest) {
  const drow = (digest?.holdings || []).find(r => r.symbol === h.sym && r.verdict
    && (r.verdict !== 'NO_DATA' || r.not_reviewed));
  if (drow) {
    return { verdict: drow.verdict === 'NO_DATA' ? 'NOT REVIEWED' : drow.verdict,
             reason: window.saPlainWords(drow.plain?.why || drow.reason), score: null, plain: drow.plain || null,
             note: drow.top_up_skipped ? 'No shares bought'
               : drow.not_reviewed ? 'No daily review' : '' };
  }
  if (h.verdict) return { verdict: h.verdict, reason: null, score: h.agentScore }; // demo rows
  const t = (window.TICKERS || []).find(t => t.sym === h.sym && t.hasData);
  if (t) return { verdict: t.verdict, reason: 'Latest composite agent score', score: t.score };
  return null;
}

// PORT-UI-1: one holding as a compact row (name, value, P&L %, our view) that opens to its
// figures, written case, "Why" and Remove. The detail stays mounted and is hidden until the
// row is tapped, so its words are in the page either way (the tests read them open).
function HoldingRow({ h, digest, cases, isLive, busy, onRemove, openChat }) {
  const [open, setOpen] = useStatePf(false);
  const fmt = (v, digits=2) => v == null ? '—'
    : '₹' + v.toLocaleString('en-IN', digits === 0 ? {maximumFractionDigits:0} : {minimumFractionDigits:digits});
  const value = h.currentPrice != null ? h.qty * h.currentPrice : null;
  const pl    = h.currentPrice != null ? h.qty * (h.currentPrice - h.avgPrice) : null;
  const plPct = h.pnlPct != null ? h.pnlPct
    : (h.currentPrice != null ? ((h.currentPrice - h.avgPrice) / h.avgPrice) * 100 : null);
  const take  = agentTake(h, digest);
  const hcase = holdingCaseParts(isLive ? (cases || {})[String(h.sym).toUpperCase()] : null, take?.plain, h);
  const verdictColor = take ? (PF_VERDICT_COLORS[take.verdict] || 'var(--neutral)') : null;
  const plColor = pl == null ? 'var(--ink-3)' : pl >= 0 ? 'var(--buy-strong)' : 'var(--sell-strong)';
  const fig = (label, body) => (
    <div className="pf-hold-fig">
      <div className="pf-hold-fig-label">{label}</div>
      <div className="mono" style={{ fontWeight:700 }}>{body}</div>
    </div>
  );
  return (
    <div className={`pf-hold${open ? ' is-open' : ''}`} data-sym={h.sym}>
      <button type="button" className="pf-hold-row" aria-expanded={open} onClick={() => setOpen(o => !o)}>
        <span className="pf-hold-name">
          <span className="pf-hold-avatar">{h.sym[0]}</span>
          <span style={{ minWidth:0 }}>
            <span className="mono pf-hold-sym">{h.sym}</span>
            {h.sector && <span className="pf-hold-sector">{h.sector.replace(/_/g,' ')}</span>}
          </span>
        </span>
        <span className="mono pf-hold-value">{fmt(value, 0)}</span>
        <span className="mono pf-hold-pl" style={{ color: plColor }}>
          {plPct == null ? '—' : `${plPct >= 0 ? '+' : ''}${plPct.toFixed(1)}%`}
        </span>
        <span className="pf-hold-view">
          {take ? (
            <span className="pf-hold-pill" style={{
              background:`color-mix(in oklab, ${verdictColor} 14%, transparent)`, color: verdictColor }}>
              {take.verdict}
            </span>
          ) : <span className="mono" style={{ color:'var(--ink-3)' }}>—</span>}
          {/* FIX-025 L3: an ADD that bought nothing says so on the closed row too. */}
          {take?.note && <span className="pf-hold-note">{take.note.toLowerCase()}</span>}
        </span>
        <span className="pf-fold-chev" aria-hidden="true">{open ? '▴' : '▾'}</span>
      </button>
      <div className="pf-hold-detail" hidden={!open}>
        <div className="pf-hold-title mono">{h.sym}{h.sector && <span className="pf-hold-sector-full"> · {h.sector.replace(/_/g,' ')}</span>}</div>
        <div className="pf-hold-figs">
          {fig('Qty', h.qty)}
          {/* Every price with its date (SA-051): the average cost from the first purchase,
              the current price from its bar's session. */}
          {fig('Avg buy', <>{fmt(h.avgPrice)}
            {isLive && h.buyDate && <div className="pf-price-date" style={pfDate}>first bought {fmtDay(h.buyDate, true)}</div>}</>)}
          {fig('Current', <>{fmt(h.currentPrice)}
            {isLive && h.currentPrice != null && (
              <div className="pf-price-date" style={pfDate}>{h.closeDate ? `on ${fmtDay(h.closeDate, true)}` : 'date not known'}</div>
            )}</>)}
          {fig('Profit / loss', pl == null ? '—' : (
            <span style={{ color: plColor }}>{pl >= 0 ? '+' : '-'}₹{Math.abs(pl).toLocaleString('en-IN', {maximumFractionDigits:0})}</span>
          ))}
        </div>
        {take && (
          <div className="pf-hold-take" title={take.reason ? (isLive && digest?.date ? `Review of ${fmtDay(digest.date, true)}: ` : '') + take.reason : undefined}>
            <span className="pf-hold-fig-label">Our view</span>
            {take.score != null && <span className="mono" style={{ fontWeight:700 }}>{take.score.toFixed(2)}</span>}
            <span className="pf-hold-pill" style={{
              background:`color-mix(in oklab, ${verdictColor} 14%, transparent)`, color: verdictColor }}>{take.verdict}</span>
          </div>
        )}
        {take?.note && (
          <details className="sa-row-note" style={{ fontSize:11, color:'var(--ink-3)', marginTop:4 }}>
            <summary style={{ cursor:'pointer' }}>{take.note}: why</summary>
            <div style={{ maxWidth:420, lineHeight:1.5, marginTop:2 }}>{take.reason}</div>
          </details>
        )}
        {/* PR-010: each holding's written case: why we hold it, what would change our
            mind, what happens next. The words are the case's (PR-005) or the review's (PR-007),
            chosen by holdingCaseParts; no sentence here is made up. */}
        {hcase.any && (
          <div className="sa-holding-case" style={{ marginTop:10 }}>
            <PlainParts plain={hcase.parts} keys={['why', 'wrong_if', 'next']}/>
            <div style={{ fontSize:11, color:'var(--ink-3)', marginTop:6 }}>{hcase.caption}</div>
          </div>
        )}
        <div className="pf-hold-actions">
          {openChat && (
            <button type="button" className="sa-ask-why" onClick={() => openChat(`Why do we hold ${h.sym}, and what would change our mind?`)}
              style={{ padding:'7px 12px', borderRadius:8, border:'1px solid var(--border)', background:'transparent',
                       fontSize:12, fontWeight:600, color:'var(--ink-2)', display:'flex', alignItems:'center', gap:6, cursor:'pointer' }}>
              <Icon.Sparkles size={13}/> Ask why
            </button>
          )}
          {isLive && (
            <button type="button" className="pf-hold-remove" onClick={() => onRemove(h.sym)} disabled={busy === h.sym}
              title={`Remove ${h.sym}`}
              style={{ padding:'7px 12px', borderRadius:8, border:'1px solid var(--border)', background:'transparent',
                       fontSize:12, fontWeight:600, color:'var(--ink-3)', cursor:'pointer', opacity: busy === h.sym ? .4 : 1 }}>
              Remove
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

function HoldingsTable({ holdings, digest, cases, isLive, onAdd, onRemoved, openChat }) {
  const shown = holdings.map(h => agentTake(h, digest)?.verdict).filter(Boolean);
  const meanings = [
    shown.some(v => PF_ACTIONS.includes(v)) ? window.SA_ACTION_MEANINGS : '',
    shown.some(v => PF_RESEARCH_VIEWS.includes(v)) ? window.SA_VIEW_MEANINGS : '',
  ].filter(Boolean);
  const [busy, setBusy] = useStatePf('');
  const remove = async (sym) => {
    if (!window.confirm(`Remove ${sym} from your portfolio?`)) return;
    setBusy(sym);
    try {
      const res = await fetch(`/portfolio/holdings/${encodeURIComponent(sym)}`, { method:'DELETE' });
      if (!res.ok) {
        // FIX-079: a sale the server refuses says why (NSE's list unread: try again soon).
        const why = (await res.json().catch(() => null))?.detail;
        alert(typeof why === 'string' ? why : `Could not remove ${sym}: HTTP ${res.status}`);
      }
      await onRemoved();
    } catch (e) {
      alert(`Could not remove ${sym}: ${e.message}`);
    } finally {
      setBusy('');
    }
  };

  return (
    <div className="card pf-holdings">
      <div className="pf-card-header" style={{ padding:'18px 24px', borderBottom:'1px solid var(--border)', display:'flex', alignItems:'center', gap:12 }}>
        <div className="eyebrow">Your holdings · {holdings.length}</div>
        <button onClick={isLive ? onAdd : undefined} disabled={!isLive}
          title={isLive ? 'Add a virtual holding' : 'Unavailable in demo mode'}
          style={{ marginLeft:'auto', padding:'6px 12px', border:'1px dashed var(--border-strong)', borderRadius:8,
          background:'transparent', fontSize:12, fontWeight:600, color:'var(--ink-2)', display:'flex', alignItems:'center', gap:6,
          cursor: isLive ? 'pointer' : 'not-allowed', opacity: isLive ? 1 : .5 }}>
          <Icon.Plus size={13}/> Add holding
        </button>
      </div>
      <div className="pf-hold-head" aria-hidden="true">
        <span>Stock</span><span>Value</span><span>P/L</span><span>Our view</span><span/>
      </div>
      {holdings.map(h => (
        <HoldingRow key={h.sym} h={h} digest={digest} cases={cases} isLive={isLive}
          busy={busy} onRemove={remove} openChat={openChat}/>
      ))}
      {meanings.map((line, i) => (
        <div key={i} className="sa-view-meanings" style={{ padding: i ? '0 24px 14px' : '10px 24px 8px', fontSize:11, color:'var(--ink-3)', lineHeight:1.6 }}>{line}</div>
      ))}
    </div>
  );
}

// PORT-UI-1: a folded section. One row with the section's name and its count; the card
// inside stays mounted and is hidden until the row is tapped.
function Fold({ title, count, defaultOpen = false, cls = '', children }) {
  const [open, setOpen] = useStatePf(!!defaultOpen);
  return (
    <div className={`card pf-fold ${cls}`.trim()}>
      <button type="button" className="pf-fold-head" aria-expanded={open} onClick={() => setOpen(o => !o)}>
        <span className="eyebrow">{title}</span>
        {count != null && <span className="pf-fold-count mono">{count}</span>}
        <span className="pf-fold-chev" aria-hidden="true">{open ? '▴' : '▾'}</span>
      </button>
      <div className="pf-fold-body" hidden={!open}>{children}</div>
    </div>
  );
}

const pfDate = { fontSize:10, color:'var(--ink-3)', marginTop:2, whiteSpace:'nowrap' };

function ActivityCard({ items }) {
  const [openIdx, setOpenIdx] = useStatePf(null);
  const iconMap = {
    buy:   { icon:<Icon.Plus size={14}/>,   bg:'var(--buy-soft)',     fg:'var(--buy-strong)',  label:'Bought' },
    sell:  { icon:<Icon.TrendDown size={14}/>, bg:'var(--sell-soft)', fg:'var(--sell-strong)', label:'Sold' },
    agent: { icon:<Icon.Sparkles size={14}/>, bg:'var(--violet-soft)', fg:'var(--violet)',     label:'Agent' },
    cash:  { icon:<Icon.Plus size={14}/>,   bg:'var(--violet-soft)',  fg:'var(--violet)',      label:'Paper capital added' },
  };
  return (
    <div className="card pf-card-body">
      <div className="eyebrow" style={{ marginBottom:14 }}>Recent activity</div>
      <div style={{ display:'flex', flexDirection:'column', gap:8 }}>
        {items.map((it, i) => {
          const m = iconMap[it.kind];
          return (
            <div key={i} style={{
              display:'grid', gridTemplateColumns:'auto 1fr auto', gap:14, alignItems:'center',
              padding:'12px 14px', background:'var(--bg-base)', borderRadius:10
            }}>
              <span style={{ width:30, height:30, borderRadius:8, background:m.bg, color:m.fg,
                display:'grid', placeItems:'center' }}>{m.icon}</span>
              <div style={{ minWidth:0 }}>
                <div style={{ fontSize:13, fontWeight:600 }}>
                  {m.label} <span className="mono">{it.sym}</span>
                  {it.qty && <span style={{ color:'var(--ink-3)', fontWeight:500 }}>
                    {' · '}{it.qty} @ ₹{it.price.toLocaleString('en-IN', {minimumFractionDigits:2})}
                    {it.priceDate && ` on ${fmtDay(it.priceDate, true)}`}
                    {it.buyPx != null && ` (${it.priceDate ? 'average cost' : 'bought @'} ${it.approx ? '≈' : ''}₹${it.buyPx.toLocaleString('en-IN', {maximumFractionDigits:2})})`}
                  </span>}
                </div>
                {it.text && <div style={{ fontSize:12, color:'var(--ink-3)', marginTop:2 }}>{it.text}</div>}
                {it.reason && (
                  <div style={{ marginTop:4 }}>
                    <button onClick={()=>setOpenIdx(openIdx===i?null:i)}
                      style={{ background:'none', border:'none', padding:0, cursor:'pointer',
                               fontSize:11, fontWeight:600, color:'var(--violet)' }}>
                      {openIdx===i ? 'hide why' : 'why?'}
                    </button>
                    {openIdx===i && (
                      <div style={{ fontSize:12, color:'var(--ink-2)', marginTop:4,
                                    padding:'8px 10px', background:'var(--violet-soft)',
                                    borderRadius:8 }}>{it.reason}</div>
                    )}
                  </div>
                )}
              </div>
              <span className="pf-activity-time" style={{ fontSize:11, color:'var(--ink-3)', whiteSpace:'nowrap' }}>{it.t}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ── PR-045: the trades and the last review's buying ───────────────────────
// Every trade from /portfolio/transactions (newest first) with its price, its
// result and its reason in view, and the day's idle-cash record from the
// latest digest: what the review bought and why it bought nothing more.

// The ledger's verdict codes in the screen's words; a code with none is never shown (FIX-097).
const TRADE_KINDS = {
  DEPLOY: 'new position from idle cash', ADD: 'top-up', TRIM: 'trim',
  EXIT: 'exit', SWITCH: 'switch', PARK: 'index units bought', UNPARK: 'index units sold',
};

function tradeKind(t) {
  if (t.source === 'manual' || t.source === 'seed') return 'by you';
  return TRADE_KINDS[t.verdict] || t.source || '';
}

// The executor's rule note (core/portfolio/autopilot.py) opens with a code: its words (FIX-097).
const RULE_NOTES = [
  [/\bexit_full\b/g, 'the whole holding was sold'],
  [/\btrim_to_zero\b/g, 'less than one share would have been left, so all of it was sold'],
  [/\badd_tranche\b/g, 'a top-up of a stock already held'],
  [/\bdeploy_idle_cash\b/g, 'a new position from idle cash'],
];
function ruleNote(note) {
  return window.saPlainWords(RULE_NOTES.reduce((s, [code, said]) => s.replace(code, said), String(note || '')));
}

// What the last review bought, as its card's headline. The idle-cash record names new positions
// only; a switch's buy and the top-ups are in the day's trades (FIX-097: a day with two top-ups
// read "Bought nothing").
function lastBuysLine(dep, trades) {
  const buys = (trades || []).filter(t => t.side === 'BUY');
  const fresh = [...(dep.bought || []), ...buys.filter(t => t.verdict === 'SWITCH').map(t => t.symbol)];
  const more = buys.filter(t => t.verdict === 'ADD').map(t => `${t.symbol} (${Math.round(t.qty)} share${Math.round(t.qty) === 1 ? '' : 's'})`);
  const first = fresh.length ? `Bought ${fresh.length}: ${fresh.join(', ')}` : more.length ? 'No new stock' : 'Bought nothing';
  return more.length ? `${first}. Bought more of ${more.join(', ')}` : first;
}

function lastBuysCount(digest) {
  const buys = (digest.trades || []).filter(t => t.side === 'BUY');
  const fresh = (digest.deployment.bought || []).length + buys.filter(t => t.verdict === 'SWITCH').length;
  const more = buys.filter(t => t.verdict === 'ADD').length;
  return `${fresh} bought${more ? `, ${more} topped up` : ''}`;
}

// The trade's own reason, or an honest line when none was kept with it.
function tradeWhy(t) {
  const r = endsCut(t.reason);
  if (r) return r;
  if (t.source === 'manual' || t.source === 'seed') return 'Your own trade.';
  return 'No reason was recorded with this trade.';
}

// The server keeps a thesis to a fixed length (800 characters on an idea, 160 on
// a verdict card), which can stop mid-word. Say so rather than end abruptly.
function endsCut(text) {
  const t = window.saPlainWords(text).trim();
  return t && !/[.!?)"'’”]$/.test(t) ? t.replace(/[\s,;:–—-]+$/, '') + '…' : t;
}

// PR-046: the question a verdict card's "Ask why" sends to the chat.
function askWhyQuestion(it) {
  const day = fmtDay(it.when, true) || it.when || '';
  if (it.kind === 'forecast-miss') {
    return `Explain the forecast miss on ${it.sym}${day ? ` on ${day}` : ''} in plain words.`;
  }
  const change = String(it.title || '').split(': ').slice(1).join(': ');
  const [from, to] = change.split(' → ');
  const moved = from && to ? ` from ${from} to ${to}` : '';
  return `Why did our view of ${it.sym} change${moved}${day ? ` on ${day}` : ''}? `
       + 'Explain in plain words what changed.';
}

const pfClamp = (lines) => ({ display:'-webkit-box', WebkitLineClamp:lines,
                              WebkitBoxOrient:'vertical', overflow:'hidden' });

const pfLinkBtn = { background:'none', border:'none', padding:0, cursor:'pointer',
                    fontSize:11, fontWeight:600, color:'var(--violet)' };

// PR-007: the plain words of a trade or of a review's buying, drafted once on
// the server when it happened (core/portfolio/explain.py). The stored audit
// text stays one tap away, under "details".
const PLAIN_PARTS = [['did', 'What we did'], ['why', 'Why'],
                     ['wrong_if', 'What would change our mind'], ['next', 'What happens next']];

function PlainParts({ plain, keys }) {
  return (
    <div className="sa-plain">
      {PLAIN_PARTS.filter(([k]) => keys.includes(k) && plain[k]).map(([k, label]) => (
        <div key={k} style={{ fontSize:12, color:'var(--ink-2)', marginTop:6, lineHeight:1.5 }}>
          <b>{label}:</b> {plain[k]}
        </div>
      ))}
    </div>
  );
}

// PR-010 / PR-005: a holding's written case. Why and "what would change our mind" come from the
// investment case (GET /portfolio/cases: one_line, invalidation) when there is one for this buy; "what
// happens next" is the daily review's (its words are current; the case's watch_next was written at the
// buy and carries no dates), the case's list only where the review has none. A part the case lacks is
// the review's (PR-007). The caption says which. The case's price line is in the buy day's rupees, so it
// is shown only when no split or bonus has changed the holding's price basis since (the same rule the
// evidence exit applies); otherwise the review's own sentence stands.
function holdingCaseParts(c, plain, h) {
  const out = { why: '', wrong_if: '', next: '' };
  let fromCase = false, fromReview = false;
  // one case per buy date: a case of an earlier position in this stock is not this holding's case
  if (c && h && h.buyDate && c.opened_on && String(c.opened_on).slice(0, 10) !== String(h.buyDate).slice(0, 10)) c = null;
  if (c) {
    const inv = c.invalidation || {};
    const sameBasis = h && Number(h.rawAvgPrice) > 0 && Math.abs(Number(h.rawAvgPrice) - Number(h.avgPrice)) < 0.005;
    const wrong = [];
    if (Number(inv.price) > 0 && sameBasis) wrong.push(`it closes at or below ₹${Number(inv.price).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`);
    for (const x of (inv.business || [])) if (x) wrong.push(String(x));
    if (c.one_line) { out.why = window.saPlainWords(c.one_line); fromCase = true; }
    if (wrong.length) { out.wrong_if = window.saPlainWords(wrong.join('; ')); fromCase = true; }
  }
  if (plain) for (const k of ['why', 'wrong_if', 'next']) if (!out[k] && plain[k]) { out[k] = window.saPlainWords(plain[k]); fromReview = true; }
  if (!out.next && c) {
    const next = (c.watch_next || []).filter(w => w && w.what).slice(0, 2)
      .map(w => w.what + (w.date ? ` (${fmtDay(w.date, true)})` : '')).join('; ');
    if (next) { out.next = window.saPlainWords(next); fromCase = true; }
  }
  const when = c && c.written === 'at_purchase' ? 'written when we bought it' : 'written after we bought it';
  const caption = fromCase ? `From the case ${when}${fromReview ? ', and the latest review' : ''}.` : 'From the latest daily review.';
  return { parts: out, caption, any: !!(out.why || out.wrong_if || out.next) };
}

function TradeRow({ t, onPick }) {
  const [open, setOpen] = useStatePf(false);
  const [details, setDetails] = useStatePf(false);
  // When the review made the trade (IST); the price's own date is the session
  // it was booked at. In the row, not a right-hand column the phone layout hides.
  const made = t.ts ? `made ${fmtIST(t.ts, '')}` : '';
  const shell = (kind, body) => {
    const m = {
      buy:  { icon:<Icon.Plus size={14}/>,      bg:'var(--buy-soft)',    fg:'var(--buy-strong)' },
      sell: { icon:<Icon.TrendDown size={14}/>, bg:'var(--sell-soft)',   fg:'var(--sell-strong)' },
      cash: { icon:<Icon.Plus size={14}/>,      bg:'var(--violet-soft)', fg:'var(--violet)' },
    }[kind];
    return (
      <div className="sa-trade" style={{ display:'grid', gridTemplateColumns:'auto 1fr', gap:14,
        alignItems:'start', padding:'12px 14px', background:'var(--bg-base)', borderRadius:10 }}>
        <span style={{ width:30, height:30, borderRadius:8, background:m.bg, color:m.fg,
          display:'grid', placeItems:'center' }}>{m.icon}</span>
        <div style={{ minWidth:0 }}>{body}</div>
      </div>
    );
  };
  const symBtn = (
    <button onClick={() => onPick(t.symbol)} title={`Show only ${t.symbol}'s trades`} className="mono"
      style={{ background:'none', border:'none', padding:0, cursor:'pointer', font:'inherit',
               fontWeight:700, color:'var(--ink-1)', textDecoration:'underline dotted' }}>{t.symbol}</button>
  );

  // SA-049: paper capital the owner added; cash and capital in rose by it.
  if (t.side === 'DEPOSIT') {
    return shell('cash', <>
      <div style={{ fontSize:13, fontWeight:600 }}>Paper capital added <span className="mono">{fmtInr(t.value)}</span>
        {t.date && <span style={{ color:'var(--ink-3)', fontWeight:500 }}> on {fmtDay(t.date, true)}</span>}</div>
      <div style={{ fontSize:12, color:'var(--ink-3)', marginTop:2 }}>{[window.saPlainWords(t.note), made].filter(Boolean).join(' · ')}</div>
    </>);
  }
  if (t.side === 'DIV') {
    return shell('cash', <>
      <div style={{ fontSize:13, fontWeight:600 }}>Dividend {symBtn} <span className="mono">{fmtInr(t.value)}</span>
        {t.date && <span style={{ color:'var(--ink-3)', fontWeight:500 }}> on {fmtDay(t.date, true)}</span>}</div>
      <div style={{ fontSize:12, color:'var(--ink-3)', marginTop:2 }}>{[window.saPlainWords(t.note), made].filter(Boolean).join(' · ')}</div>
    </>);
  }

  const isSell = t.side === 'SELL';
  const buyPx = isSell
    ? (t.cost_basis != null ? t.cost_basis
       : (t.realized_pnl != null && t.qty ? t.price - t.realized_pnl / t.qty : null))
    : null;
  const approx = isSell && t.cost_basis == null && buyPx != null;
  const pnl = isSell && t.realized_pnl != null ? t.realized_pnl : null;
  const pnlPct = isSell
    ? (t.pnl_pct != null ? t.pnl_pct : (buyPx ? (t.price / buyPx - 1) * 100 : null))
    : null;
  const pnlWord = pnl == null ? '' : Math.round(pnl) > 0 ? 'Profit' : Math.round(pnl) < 0 ? 'Loss' : 'Break-even';
  const why = tradeWhy(t);
  const long = why.length > 180 || !!t.note;
  // SA-048: the trade's charges; a trade from before they were charged shows
  // them estimated, never as none.
  const costLine = t.costs && t.costs.total > 0
    ? `costs ${fmtInr(t.costs.total)}${t.costs.estimated ? ' (estimated)' : ''}` : '';
  return shell(isSell ? 'sell' : 'buy', <>
    <div style={{ fontSize:13, fontWeight:600 }}>
      {isSell ? 'Sold' : 'Bought'} {symBtn}
      <span style={{ color:'var(--ink-3)', fontWeight:500 }}>
        {' · '}{t.qty} @ ₹{t.price.toLocaleString('en-IN', { minimumFractionDigits:2 })}
        {t.date && ` on ${fmtDay(t.date, true)}`}
        {buyPx != null && ` (average cost ${approx ? '≈' : ''}₹${buyPx.toLocaleString('en-IN', { maximumFractionDigits:2 })})`}
      </span>
    </div>
    {pnl != null && (
      <div className="sa-trade-result" style={{ fontSize:13, fontWeight:700, marginTop:2,
        color: Math.round(pnl) > 0 ? 'var(--buy-strong)' : Math.round(pnl) < 0 ? 'var(--sell-strong)' : 'var(--ink-2)' }}>
        {pnlWord} {fmtSignedInr(pnl)}{pnlPct != null && ` (${fmtSigned(pnlPct)})`}
        <span style={{ fontWeight:500, color:'var(--ink-3)' }}> before costs</span>
      </div>
    )}
    <div style={{ fontSize:12, color:'var(--ink-3)', marginTop:2 }}>
      {[tradeKind(t), costLine, made].filter(Boolean).join(' · ')}
    </div>
    {t.plain && open ? (
      <PlainParts plain={t.plain} keys={['did', 'why', 'wrong_if', 'next']}/>
    ) : (
      <div className="sa-trade-why" style={{ fontSize:12, color:'var(--ink-2)', marginTop:6, lineHeight:1.5,
        ...(open ? {} : pfClamp(3)) }}>
        <b>{isSell ? 'Why sold' : 'Why bought'}:</b> {t.plain ? t.plain.why : why}
      </div>
    )}
    {open && t.plain && details && (
      <div className="sa-trade-details" style={{ fontSize:11, color:'var(--ink-3)', marginTop:6, lineHeight:1.5 }}>
        <div>As recorded: {why}</div>
        {t.note && <div style={{ marginTop:4 }}>Rule notes: {ruleNote(t.note)}</div>}
      </div>
    )}
    {open && !t.plain && t.note && (
      <div style={{ fontSize:11, color:'var(--ink-3)', marginTop:4, lineHeight:1.5 }}>Rule notes: {ruleNote(t.note)}</div>
    )}
    <div style={{ display:'flex', gap:14 }}>
      {(long || t.plain) && <button onClick={() => { setOpen(v => !v); setDetails(false); }}
        style={{ ...pfLinkBtn, marginTop:4 }}>{open ? 'less' : 'more'}</button>}
      {open && t.plain && <button onClick={() => setDetails(v => !v)} style={{ ...pfLinkBtn, marginTop:4 }}>
        {details ? 'hide details' : 'details'}</button>}
    </div>
  </>);
}

function TradeHistoryCard({ txns }) {
  const [showAll, setShowAll] = useStatePf(false);
  const [only, setOnly] = useStatePf('');
  const rows = only ? txns.filter(t => t.symbol === only) : txns;
  const shown = showAll || only ? rows : rows.slice(0, 10);
  const sales = rows.filter(t => t.side === 'SELL' && t.realized_pnl != null);
  const realized = sales.reduce((s, t) => s + t.realized_pnl, 0);
  return (
    <div className="card pf-card-body sa-trade-history">
      <div className="eyebrow" style={{ marginBottom:4 }}>Trade history</div>
      <div style={{ fontSize:12, color:'var(--ink-3)', lineHeight:1.5, marginBottom:12 }}>
        Every buy and sale, newest first, with its price, its result and why. A trade's price is the
        close of the session named beside it; "made" is when it was recorded, since the 16:30 review
        books at the session before its own. Tap a stock to see only its trades.
      </div>
      {only && (
        <div className="sa-trade-only" style={{ display:'flex', flexWrap:'wrap', alignItems:'center', gap:10,
          padding:'8px 12px', marginBottom:10, borderRadius:10, background:'var(--violet-soft)', fontSize:12 }}>
          <span>Only <b className="mono">{only}</b>: {rows.length} trade{rows.length === 1 ? '' : 's'}
            {sales.length > 0 && `; ${sales.length} sale${sales.length === 1 ? '' : 's'} listed here, ${fmtSignedInr(realized)} before costs`}</span>
          <button onClick={() => setOnly('')} style={pfLinkBtn}>Show every stock</button>
        </div>
      )}
      <div style={{ display:'flex', flexDirection:'column', gap:8 }}>
        {shown.map(t => <TradeRow key={t.txn_id || `${t.ts}-${t.symbol}-${t.side}`} t={t}
                                  onPick={(s) => { setOnly(s); }}/>)}
      </div>
      {!only && rows.length > 10 && (
        <button onClick={()=>setShowAll(v=>!v)} style={{ marginTop:10, padding:'8px 14px',
          borderRadius:9, border:'1px solid var(--border)', background:'transparent',
          color:'var(--ink-2)', fontSize:12, fontWeight:600, cursor:'pointer' }}>
          {showAll ? 'Show recent only' : `View all ${rows.length} transactions`}
        </button>
      )}
    </div>
  );
}

// The idle-cash outcomes (core/portfolio/deployment.py OUTCOME_WORDS) as short
// labels; each idea's own sentence follows its label.
const DEPLOY_OUTCOMES = {
  bought: 'bought', waiting: 'qualifies, waits', held: 'already held',
  sold: 'sold since the idea', verdict: 'not rated BUY', gate: 'withheld by the data gate',
  price: 'no close for the session', before_dive: 'priced before its analysis',
  surveillance: 'not cleared by NSE surveillance', band: 'above its entry band',
  invalidated: 'at or below invalidation', size: 'no room under a cap', ledger: 'already in the ledger',
  other_company: 'researched as another company',
};

// The latest digest's idle-cash record: what the review bought, how far the
// book is from its target, and why it stopped. A BUY verdict elsewhere on the
// page is the analysis's view; this card is what the portfolio did with it.
function LastBuysCard({ digest }) {
  const [all, setAll] = useStatePf(false);
  const [details, setDetails] = useStatePf(false);
  const plain = digest.plain_review;
  const showRecord = !plain || details;
  const dep = digest.deployment || {};
  const ideas = dep.ideas || [];
  const reasons = dep.reasons || [];
  const shownIdeas = all ? ideas : ideas.slice(0, 6);
  const day = fmtDay(dep.date || digest.date, true);
  const pct = (v) => (typeof v === 'number' ? `${v.toFixed(1)}%` : '—');
  return (
    <div className="card pf-card-body sa-last-buys">
      <div className="eyebrow" style={{ marginBottom:4 }}>New buys at the last review</div>
      {day && <div style={{ fontSize:11, color:'var(--ink-3)', marginBottom:10 }}>
        The review of {day}: its buys are booked at that day's close.</div>}
      {dep.error && !plain ? (
        <div style={{ fontSize:14, fontWeight:700 }}>{lastBuysLine(dep, digest.trades).replace(/^Bought nothing$/, 'Nothing bought')}: {window.saPlainWords(dep.error)}</div>
      ) : (
        <>
          <div style={{ fontSize:16, fontWeight:800, marginBottom:6 }}>
            {lastBuysLine(dep, digest.trades)}
          </div>
          {plain && <PlainParts plain={plain} keys={['why', 'wrong_if', 'next']}/>}
          {plain && (
            <button onClick={() => setDetails(v => !v)} style={{ ...pfLinkBtn, marginTop:8 }}>
              {details ? 'hide details' : 'details'}</button>
          )}
          {showRecord && dep.error && plain && (
            <div style={{ fontSize:12, color:'var(--ink-3)', marginTop:6 }}>As recorded: {window.saPlainWords(dep.error)}</div>
          )}
          {digest.parked && digest.parked.plain && (
            <div className="sa-parked" style={{ fontSize:12, color:'var(--ink-2)', lineHeight:1.5, marginBottom:6 }}>
              {digest.parked.plain.did} {digest.parked.plain.why}
            </div>
          )}
          {showRecord && typeof dep.invested_after_pct === 'number' && (
            <div style={{ fontSize:12, color:'var(--ink-2)', lineHeight:1.5 }}>
              In stocks {pct(dep.invested_before_pct)} → {pct(dep.invested_after_pct)} of total equity,
              against a target of {pct(dep.target_pct)} ({dep.regime ? `market mood: ${window.SA_MOOD[dep.regime] || String(dep.regime).replace(/_/g, ' ').toLowerCase()}` : 'no market mood recorded'}).
              {typeof dep.holdings_after === 'number' && ` Holdings ${dep.holdings_before} → ${dep.holdings_after}.`}
            </div>
          )}
        </>
      )}
      {showRecord && reasons.length > 0 && !dep.error && (
        <>
          <div style={{ fontSize:11, fontWeight:700, color:'var(--ink-3)', textTransform:'uppercase',
            letterSpacing:'.08em', margin:'12px 0 4px' }}>Why it stopped there</div>
          <ul style={{ margin:0, paddingLeft:18, fontSize:12, color:'var(--ink-2)', lineHeight:1.6 }}>
            {reasons.map((r, i) => <li key={i}>{window.saPlainWords(r)}</li>)}
          </ul>
        </>
      )}
      {showRecord && ideas.length > 0 && (
        <>
          <div style={{ fontSize:11, fontWeight:700, color:'var(--ink-3)', textTransform:'uppercase',
            letterSpacing:'.08em', margin:'12px 0 4px' }}>Ideas it looked at, most confident first</div>
          <div style={{ display:'flex', flexDirection:'column', gap:6 }}>
            {shownIdeas.map((it, i) => (
              <div key={i} className="sa-last-buys-idea" style={{ fontSize:12, lineHeight:1.5 }}>
                <b className="mono">{it.symbol}</b>
                <span style={{ marginLeft:6, padding:'1px 7px', borderRadius:999, fontSize:10, fontWeight:700,
                  background: it.outcome === 'bought' ? 'var(--buy-soft)' : 'var(--neutral-soft)',
                  color: it.outcome === 'bought' ? 'var(--buy-strong)' : 'var(--neutral)' }}>
                  {DEPLOY_OUTCOMES[it.outcome] || 'not bought'}</span>
                {it.why && it.outcome !== 'bought' && <span style={{ color:'var(--ink-3)' }}> {window.saPlainWords(it.why)}</span>}
              </div>
            ))}
          </div>
          {ideas.length > 6 && <button onClick={() => setAll(v => !v)} style={{ ...pfLinkBtn, marginTop:6 }}>
            {all ? 'Show fewer' : `Show all ${ideas.length} ideas`}</button>}
        </>
      )}
    </div>
  );
}

function AlertsCard({ alerts, reviewDate }) {
  return (
    <div className="card pf-card-body">
      <div className="eyebrow" style={{ marginBottom: reviewDate ? 4 : 14 }}>What your agents are flagging</div>
      {reviewDate && (
        <div className="pf-review-date" style={{ fontSize:11, color:'var(--ink-3)', marginBottom:14 }}>
          From the review of {fmtDay(reviewDate, true)}: its prices are that day's closes.
        </div>
      )}
      <div style={{ display:'flex', flexDirection:'column', gap:10 }}>
        {alerts.map((a, i) => {
          const colors = a.kind === 'good'
            ? { bg:'var(--buy-soft)', fg:'var(--buy-strong)' }
            : { bg:'var(--neutral-soft)', fg:'var(--neutral)' };
          return (
            <div key={i} style={{ padding:'12px 14px', borderRadius:10, background:colors.bg, borderLeft:`3px solid ${colors.fg}` }}>
              <div style={{ fontSize:12, fontWeight:700, color: colors.fg, letterSpacing:'.04em', marginBottom:4 }} className="mono">
                {a.sym}
              </div>
              <div style={{ fontSize:13, color:'var(--ink-1)', lineHeight:1.5 }}>{a.text}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// Each holding's share of the holdings at their current prices. The share of
// total equity in stocks and in cash is the hero's (SA-051), so the label
// says which whole these parts are of.
function AllocationCard({ holdings }) {
  const total = holdings.reduce((s,h) => s + h.qty * (h.currentPrice || 0), 0);
  const segments = holdings.map(h => ({
    sym: h.sym,
    pct: total > 0 ? ((h.qty * (h.currentPrice || 0)) / total) * 100 : 0,
  }));
  const colors = ['#0891b2','#7c3aed','#16a34a','#d97706','#dc2626','#475569'];

  return (
    <div className="card pf-card-body">
      <div className="eyebrow" style={{ marginBottom:14 }}>Allocation · share of the holdings</div>
      <div style={{ display:'flex', height:8, borderRadius:999, overflow:'hidden', marginBottom:14 }}>
        {segments.map((s, i) => (
          <span key={s.sym} style={{ width: s.pct + '%', background: colors[i % colors.length] }}/>
        ))}
      </div>
      <div style={{ display:'flex', flexDirection:'column', gap:8 }}>
        {segments.map((s, i) => (
          <div key={s.sym} style={{ display:'grid', gridTemplateColumns:'10px 1fr auto', gap:10, alignItems:'center', fontSize:13 }}>
            <span style={{ width:10, height:10, borderRadius:3, background: colors[i % colors.length] }}/>
            <span className="mono" style={{ color:'var(--ink-2)' }}>{s.sym}</span>
            <span className="mono" style={{ fontWeight:700, color:'var(--ink-1)' }}>{s.pct.toFixed(1)}%</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function AskAssistantCard({ openChat }) {
  return (
    <div style={{
      padding:20, borderRadius:16, color:'#f1f5f9', position:'relative', overflow:'hidden',
      background:'linear-gradient(135deg, #0a1628, #134e5c)'
    }}>
      <div style={{ position:'absolute', top:'-40%', right:'-30%', width:280, height:280, borderRadius:'50%',
        background:'radial-gradient(circle, rgba(124,58,237,.45), transparent 65%)', filter:'blur(20px)' }}/>
      <div style={{ position:'relative' }}>
        <div style={{ display:'flex', alignItems:'center', gap:10, marginBottom:10 }}>
          <Sphere size={36} mode="wireframe"/>
          <div style={{ fontSize:13, fontWeight:700 }}>Need a second opinion?</div>
        </div>
        <p style={{ fontSize:12, color:'#cbd5e1', lineHeight:1.5, margin:'0 0 14px' }}>
          Ask the assistant to review your portfolio, compare two holdings, or flag concentration risk.
        </p>
        <button onClick={openChat} style={{
          width:'100%', padding:'10px 14px', borderRadius:10, border:'1px solid rgba(255,255,255,.18)',
          background:'rgba(255,255,255,.08)', color:'#f1f5f9', fontSize:12, fontWeight:600,
          display:'flex', alignItems:'center', justifyContent:'center', gap:8
        }}><Icon.Sparkles size={14}/> Open assistant</button>
      </div>
    </div>
  );
}

// ============================================================
// LearningsSection — recent verdict changes on the analysed stocks, from
// GET /ui/learnings. Dated records only: no money figure (a score change is
// not rupees), no summary rate and no advice text (PR-001). The realized
// results of trades are the closed-trade card's (SA-051).
// The server sends the verdict changes newest first, then the latest
// forecast misses (kind 'forecast-miss'), which are not changes and are
// neither counted nor listed as such.
// ============================================================

// The server's cap on verdict changes (ui_data._LEARNINGS_MAX_CHANGES): a
// full list is the newest ones, so the heading must not call it all of them.
const LEARNINGS_MAX_CHANGES = 10;

const LEARNING_KINDS = {
  'turned-bullish': { label:'Turned bullish', fg:'var(--buy-strong)',  bg:'var(--buy-soft)',     icon:<Icon.Trend size={13}/> },
  'turned-bearish': { label:'Turned bearish', fg:'var(--sell-strong)', bg:'var(--sell-soft)',    icon:<Icon.TrendDown size={13}/> },
  'bullish':        { label:'Bullish',        fg:'var(--buy-strong)',  bg:'var(--buy-soft)',     icon:<Icon.Trend size={13}/> },
  'bearish':        { label:'Bearish',        fg:'var(--sell-strong)', bg:'var(--sell-soft)',    icon:<Icon.TrendDown size={13}/> },
  'neutral':        { label:'Neutral',        fg:'var(--neutral)',     bg:'var(--neutral-soft)', icon:<Icon.Compass size={13}/> },
  'forecast-miss':  { label:'Forecast miss',  fg:'var(--neutral)',     bg:'var(--neutral-soft)', icon:<Icon.Compass size={13}/> },
};

// '2026-10-16' (the date of the oldest kept run) -> '16 Oct'
function fmtLearningsSince(isoDate) {
  const d = new Date(isoDate + 'T12:00:00Z');
  return isNaN(d) ? '' : d.toLocaleDateString('en-IN', { timeZone: 'UTC', day: 'numeric', month: 'short' });
}

function LearningsSection({ learnings, openChat }) {
  const items = learnings.items || [];
  const changes = items.filter(it => it.kind !== 'forecast-miss');
  const misses = items.filter(it => it.kind === 'forecast-miss');
  const n = changes.length;
  // With no change, say since when the analyses have been looking (the
  // server's `since`), never a bare "no changes" (FIX-010).
  const since = learnings.since ? fmtLearningsSince(learnings.since) : '';
  const countLine = n === 0 ? (since ? `No changes of view since ${since}` : 'No changes of view recorded yet')
    : n >= LEARNINGS_MAX_CHANGES ? `The ${n} most recent changes in the analysed stocks`
    : `${n} ${n === 1 ? 'change' : 'changes'} in the analysed stocks`;
  return (
    <div className="card sa-learnings" style={{ overflow:'hidden' }}>
      <div style={{
        padding:'20px 24px',
        background:'linear-gradient(180deg, var(--bg-tinted) 0%, transparent 100%)',
        borderBottom:'1px solid var(--border)'
      }}>
        <div className="learnings-header" style={{ display:'flex', alignItems:'center', gap:12 }}>
          <span style={{
            width:34, height:34, borderRadius:10,
            background:'linear-gradient(135deg, var(--violet-soft), var(--cyan-soft))',
            color:'var(--violet)', display:'grid', placeItems:'center', flexShrink:0
          }}><Icon.Sparkles size={16}/></span>
          <div style={{ flex:1, minWidth:0 }}>
            <div className="eyebrow" style={{ marginBottom:2 }}>Recent changes of view</div>
            <div style={{ fontSize:18, fontWeight:700, letterSpacing:'-0.01em' }}>
              {countLine}
            </div>
            {/* PR-045: a BUY here was read as a purchase on 20 Nov 2026. */}
            <div className="sa-learnings-not-trades" style={{ fontSize:12, color:'var(--ink-3)', lineHeight:1.5, marginTop:4 }}>
              Our view of a stock is not a trade: a BUY here buys nothing by itself.
              What was bought or sold, and why, is in the trade history; why a BUY was not bought is under
              "New buys at the last review".
            </div>
          </div>
        </div>
      </div>

      <div style={{ padding:'20px 24px', display:'flex', flexDirection:'column', gap:12 }}>
        {changes.map(it => <LessonCard key={it.id} it={it} openChat={openChat}/>)}
        {misses.length > 0 && (
          <div className="eyebrow" style={{ marginTop: n ? 8 : 0 }}>Latest forecast misses</div>
        )}
        {misses.map(it => <LessonCard key={it.id} it={it} openChat={openChat}/>)}
      </div>
    </div>
  );
}

function LessonCard({ it, openChat }) {
  const kindMeta = LEARNING_KINDS[it.kind] || LEARNING_KINDS.neutral;
  return (
    <div style={{
      padding:'16px 18px', borderRadius:12,
      background:'var(--bg-base)',
      border:'1px solid var(--border)',
      display:'grid', gridTemplateColumns:'auto 1fr', gap:14
    }}>
      {/* Left rail — ticker */}
      <div style={{ display:'flex', flexDirection:'column', alignItems:'center', gap:8, paddingTop:2 }}>
        <div style={{
          width:44, height:44, borderRadius:10,
          background:'linear-gradient(135deg, var(--cyan-soft), var(--violet-soft))',
          display:'grid', placeItems:'center', fontWeight:800, color:'var(--cyan)', fontSize:15
        }}>{it.sym[0]}</div>
        <span className="mono" style={{ fontSize:10, fontWeight:700, color:'var(--ink-2)' }}>{it.sym}</span>
      </div>

      <div style={{ minWidth:0 }}>
        {/* Header line — what moved and when */}
        <div style={{ display:'flex', alignItems:'center', gap:8, flexWrap:'wrap', marginBottom:6 }}>
          <span style={{
            display:'inline-flex', alignItems:'center', gap:5,
            padding:'3px 9px', borderRadius:999,
            background: kindMeta.bg, color: kindMeta.fg,
            fontSize:10, fontWeight:700, letterSpacing:'.04em', textTransform:'uppercase'
          }}>{kindMeta.icon} {kindMeta.label}</span>
          <span style={{ fontSize:11, color:'var(--ink-3)' }}>{it.when}</span>
          {it.severity==='high' && (
            <span style={{ fontSize:10, fontWeight:700, padding:'2px 7px', borderRadius:5,
              background:'var(--sell-soft)', color:'var(--sell-strong)', letterSpacing:'.06em' }}>HIGH</span>
          )}
        </div>

        <div style={{ fontSize:14, fontWeight:700, color:'var(--ink-1)', lineHeight:1.4, marginBottom:6 }}>
          {window.saPlainWords(it.title)}
        </div>

        <div style={{ fontSize:13, color:'var(--ink-2)', lineHeight:1.55, marginBottom:10 }}>
          {endsCut(it.what)}
        </div>

        {it.detail && (
          <div className="mono" style={{ fontSize:12, fontWeight:700, color:'var(--ink-2)', marginBottom:12 }}>
            {window.saPlainWords(it.detail)}
          </div>
        )}

        {/* The run's strongest agent scores */}
        {it.agentSnapshot && it.agentSnapshot.length > 0 && (
          <div style={{
            padding:'10px 12px', background:'var(--bg-tinted)', borderRadius:9,
            display:'flex', alignItems:'center', gap:14, flexWrap:'wrap', marginBottom:12
          }}>
            <span style={{ fontSize:10, color:'var(--ink-3)', textTransform:'uppercase', letterSpacing:'.1em', fontWeight:700 }}>
              Strongest agents
            </span>
            {it.agentSnapshot.map((a,i) => (
              <span key={i} style={{ display:'flex', alignItems:'center', gap:6, fontSize:11 }}>
                <span style={{ color:'var(--ink-2)' }}>{a.n}</span>
                <span className="mono" style={{
                  fontWeight:700,
                  color: a.v >= 0.65 ? 'var(--buy-strong)' : a.v >= 0.5 ? 'var(--neutral)' : 'var(--sell-strong)'
                }}>{a.v.toFixed(2)}</span>
              </span>
            ))}
          </div>
        )}

        <button className="sa-ask-why" onClick={() => openChat(askWhyQuestion(it))} style={{
          padding:'7px 12px', borderRadius:8,
          border:'1px solid var(--border)', background:'transparent',
          fontSize:12, fontWeight:600, color:'var(--ink-2)',
          display:'flex', alignItems:'center', gap:6, cursor:'pointer'
        }}>
          <Icon.Sparkles size={13}/> Ask why
        </button>
      </div>
    </div>
  );
}

window.PortfolioPage = PortfolioPage;
