// PR-020: the record on one page (GET /portfolio/record, core/portfolio/record_page.py).
// Opened from the Portfolio screen; printed by the browser. Every figure is the server's: the
// screen works none out, and a figure it could not work out says why.

const { useState: useStateRec, useEffect: useEffectRec } = React;

const recDay = (iso) => {
  const d = new Date(String(iso || '').slice(0, 10) + 'T12:00:00Z');
  return isNaN(d) ? '—' : d.toLocaleDateString('en-IN', { timeZone: 'UTC', day: 'numeric', month: 'short', year: 'numeric' });
};
const recMonth = (ym) => {
  const d = new Date(String(ym) + '-15T12:00:00Z');
  return isNaN(d) ? ym : d.toLocaleDateString('en-IN', { timeZone: 'UTC', month: 'short', year: 'numeric' });
};
const recInr = (v) => (v == null ? '—' : (v < 0 ? '−₹' : '₹') + Math.round(Math.abs(v)).toLocaleString('en-IN'));
const recPct = (v) => {
  if (v == null) return '—';
  const r = Number(v.toFixed(1));
  return (r >= 0 ? '+' : '−') + Math.abs(r).toFixed(1) + '%';
};
const recPoints = (v) => (v == null ? '—' : recPct(v).replace('%', ' points'));
const recPlain = (text) => (window.saPlainWords ? window.saPlainWords(text) : text);
const recCap = (text) => String(text || '').replace(/^./, c => c.toUpperCase());

// A scorecard line is one long paragraph: here each sentence and each ";" part is its own line.
function RecParts({ text }) {
  return (
    <ul className="rec-parts">
      {recPlain(text).split(/(?<=\.)\s+|;\s+/).filter(Boolean).map((part, i) => <li key={i}>{recCap(part)}</li>)}
    </ul>
  );
}

function RecSection({ title, note, children }) {
  return (
    <section className="card rec-section">
      <h2>{title}</h2>
      {note && <p className="rec-note">{note}</p>}
      {children}
    </section>
  );
}

// A wide table scrolls inside its own box on a phone, never the page.
function RecTable({ head, rows, empty }) {
  if (!rows.length) return <p className="rec-note">{empty}</p>;
  return (
    <div className="rec-scroll">
      <table className="rec-table">
        <thead><tr>{head.map(h => <th key={h} scope="col">{h}</th>)}</tr></thead>
        <tbody>
          {rows.map(r => (
            <tr key={r.key}>
              <th scope="row">{r.cells[0]}</th>
              {r.cells.slice(1).map((c, i) => <td key={i} className="mono">{c}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function RecMoney({ money, data }) {
  // With no valuation before the period the server names none: the money starts at the first deposit.
  const periodFrom = money.period.from || data.first_deposit;
  const row = (key, label, v) => ({
    key,
    cells: v.available
      ? [<>{label}{key === 'period' && periodFrom > data.from && <small>from {recDay(periodFrom)}</small>}{v.n < data.min_n && <small>{data.too_few}</small>}</>,
         recPct(v.portfolio_pct), recPct(v.nifty_pct), recPoints(v.gap_points), String(v.n)]
      : [label, `Not available: ${v.reason}`, '—', '—', String(v.n)],
  });
  const first = data.first_deposit ? ` (${recDay(data.first_deposit)})` : '';
  const rows = [
    row('period', `Since ${recDay(data.from)}`, money.period),
    row('all', `Since the first deposit${first}`, money.since_first_deposit),
    ...money.months.map(m => row(m.month, recMonth(m.month), m.vs)),
  ];
  return (
    <RecSection title="The book against the Nifty 50"
      note="The same money put into the Nifty 50 on the same days. The book's figure includes its idle cash. n is the number of daily valuations the figure spans.">
      <RecTable head={['Period', 'Book', 'Nifty 50', 'Gap', 'n']} rows={rows}/>
    </RecSection>
  );
}

function RecFall({ fall, data }) {
  const line = (key, label, f) => ({
    key,
    cells: !f.available ? [label, `Not available: ${f.reason}`, '—', '—', '—']
      : [<>{label}{f.valuations < data.min_n && <small>{data.too_few}</small>}</>,
         f.fall_text || 'No fall',
         f.fall_text ? `${recDay(f.peak_day)} to ${recDay(f.day)}` : '—',
         f.now_text || 'At its peak', String(f.valuations)],
  });
  const leftOut = (label, f) => f.unread > 0 && (
    <p className="rec-note">{label}: the moves of {f.unread} day{f.unread === 1 ? ' is' : 's are'} left out: money that arrived could not be valued.</p>
  );
  return (
    <RecSection title="Worst fall from a peak" note="Money added or taken out is not counted as a rise or a fall.">
      <RecTable head={['Period', 'Deepest fall', 'Peak to low', 'Below peak now', 'n']}
        rows={[line('period', `Since ${recDay(data.from)}`, fall.period), line('all', 'Whole life', fall.all)]}/>
      {leftOut(`Since ${recDay(data.from)}`, fall.period)}
      {leftOut('Whole life', fall.all)}
    </RecSection>
  );
}

function RecBreadth({ rows }) {
  const parked = rows.some(r => r.parked_pct != null);
  return (
    <RecSection title="Holdings and share invested"
      note={`As each weekly review recorded them, then the latest valuation. n = ${rows.length}.`}>
      <RecTable head={['Valued on', 'Holdings', 'In stocks', ...(parked ? ['In the index'] : [])]}
        empty="Nothing recorded yet."
        rows={rows.map(r => ({ key: r.date, cells: [
          recDay(r.date), r.holdings == null ? 'not recorded' : String(r.holdings),
          r.invested_pct == null ? '—' : r.invested_pct.toFixed(1) + '%',
          ...(parked ? [r.parked_pct == null ? '—' : r.parked_pct.toFixed(1) + '%'] : [])] }))}/>
    </RecSection>
  );
}

function RecTrades({ closed, data }) {
  if (!closed) return <RecSection title="Closed trades"><p className="rec-note">Not recorded: cash accounting is not on for this account.</p></RecSection>;
  const cells = (label, s) => [
    <>{label}{s.unknown > 0 && <small>{s.known} with a result</small>}{s.known < data.min_n && <small>{data.too_few}</small>}</>,
    String(s.count), s.known ? `${s.wins}\u00a0/\u00a0${s.losses}` : '—',
    recPct(s.avg_win_pct), recPct(s.avg_loss_pct), recPct(s.expectancy_pct)];
  const rows = [
    { key: 'period', cells: cells(`Since ${recDay(data.from)}`, closed.period.all) },
    { key: 'all', cells: cells('Whole life', closed.all.all) },
  ];
  const byReason = (block) => block.reasons.map(r => ({ key: r.code, cells: cells(recPlain(r.label), r) }));
  const head = ['Trades', 'n', 'Won / lost', 'Average win', 'Average loss', 'Average per trade'];
  const all = closed.all.all;
  return (
    <RecSection title="Closed trades" note="A trade counts once its last share is sold. Results are before costs.">
      <RecTable head={head} rows={rows}/>
      <p className="rec-note">Below {data.min_n} trades with a result, a figure reads "{data.too_few}".</p>
      {all.unknown > 0 && <p className="rec-note">{all.unknown} with no recorded cost, not in the averages.</p>}
      <h3>By exit reason, since {recDay(data.from)}</h3>
      <RecTable head={head} rows={byReason(closed.period)} empty="No trade closed in this period."/>
      <h3>By exit reason, whole life</h3>
      <RecTable head={head} rows={byReason(closed.all)} empty="No closed trade yet."/>
    </RecSection>
  );
}

function RecCosts({ data }) {
  const { costs: paid, tax_estimate: tax, sales, first_deposit } = data;
  if (!paid) return <RecSection title="Costs and tax"><p className="rec-note">Not recorded: cash accounting is not on for this account.</p></RecSection>;
  const rows = [
    ['Realized gain before costs', recInr(paid.realized.gross)],
    ['Costs on those sales', recInr(paid.realized.costs)],
    ['Realized gain after costs', recInr(paid.realized.net_of_costs)],
    ['Costs taken from cash, all trades', recInr(paid.costs.charged)],
    ['Costs estimated for earlier trades, not taken', recInr(paid.costs.estimated)],
    ...((tax && tax.years) || []).map(y => [`Tax estimate, FY ${y.year} (not taken from cash)`, recInr(y.total)]),
  ];
  return (
    <RecSection title="Costs and the tax estimate" note={tax ? recCap(tax.basis) : null}>
      <p className="rec-note">Whole life{first_deposit ? `, from the first deposit on ${recDay(first_deposit)}` : ''}. n = {sales} sale{sales === 1 ? '' : 's'}.</p>
      <RecTable head={['Item', 'Amount']} rows={rows.map(([k, v]) => ({ key: k, cells: [k, v] }))}/>
    </RecSection>
  );
}

function RecExecutable({ block }) {
  return (
    <RecSection title="At prices that could really be had"
      note="The same trades priced at the next session's open, and at the open after the review that made them.">
      <p className="rec-line">{block ? recCap(block.line) : 'Not recorded: cash accounting is not on for this account.'}</p>
    </RecSection>
  );
}

function RecIdeas({ ideas }) {
  return (
    <RecSection title="The ideas' record and the confidence check">
      {!ideas ? <p className="rec-note">Not kept for this account: ideas are graded for the research account only.</p> : (<>
        <RecParts text={ideas.line}/>
        {ideas.conviction ? (<>
          <h3>Confidence check, week to {recDay(ideas.conviction.week_end)}</h3>
          <RecParts text={ideas.conviction.line}/>
        </>) : <p className="rec-line">No confidence check has been made yet.</p>}
      </>)}
    </RecSection>
  );
}

// A position is a block, not a table row: its reason is a sentence and a phone has no room beside it.
function RecPositions({ positions }) {
  return (
    <RecSection title="Open positions" note={`n = ${positions.length}. Result so far counts the change in price and any dividends received on the shares held.`}>
      {!positions.length && <p className="rec-note">No stock is held.</p>}
      <ul className="rec-positions">
        {positions.map(p => (
          <li key={p.symbol}>
            <div className="rec-pos-top">
              <b className="mono">{p.symbol}</b>
              <span>bought {recDay(p.bought_on)}</span>
              <span className="mono">{p.pnl_pct == null ? 'no price' : `${recPct(p.pnl_pct)} at ${recDay(p.close_date)}`}</span>
            </div>
            <p>{recPlain(p.reason)}</p>
          </li>
        ))}
      </ul>
    </RecSection>
  );
}

function RecordPage({ onBack }) {
  const [data, setData] = useStateRec(null);
  const [failed, setFailed] = useStateRec(false);
  const load = () => {
    setFailed(false);
    fetch('/portfolio/record')
      .then(r => { if (!r.ok) throw new Error('record HTTP ' + r.status); return r.json(); })
      .then(body => {
        if (!body || !body.vs_nifty || !Array.isArray(body.positions)) throw new Error('record: unexpected answer');
        setData(body);
      })
      .catch(e => { console.warn('[Portfolio] record not loaded', e); setFailed(true); });
  };
  useEffectRec(() => { load(); window.scrollTo(0, 0); }, []);
  return (
    <main className="rec-page">
      <div className="rec-actions">
        <button type="button" className="rec-btn" onClick={onBack}>← Portfolio</button>
        {data && <button type="button" className="rec-btn" onClick={() => window.print()}>Print or save as PDF</button>}
      </div>
      <header className="rec-head">
        <span className="eyebrow">Paper portfolio</span>
        <h1>The record</h1>
        {data && (
          <p>From {recDay(data.from)} to {recDay(data.to)}.
            {data.valued_to ? ` Last valued ${recDay(data.valued_to)}.` : ' Not valued yet.'}</p>
        )}
        <p>Research only, never advice. Information only. Not a SEBI-registered adviser. No real money is invested, and a past result says nothing sure about a later one.</p>
      </header>
      {failed && (
        <div className="card rec-section sa-unavailable">
          <p className="rec-line">The record could not be loaded. Nothing is shown rather than an old or sample figure.</p>
          <button type="button" className="rec-btn" onClick={load}>Try again</button>
        </div>
      )}
      {!failed && !data && <p className="rec-note">Working it out…</p>}
      {data && (<>
        <RecMoney money={data.vs_nifty} data={data}/>
        <RecFall fall={data.worst_fall} data={data}/>
        <RecBreadth rows={data.breadth}/>
        <RecTrades closed={data.closed_trades} data={data}/>
        <RecCosts data={data}/>
        <RecExecutable block={data.executable}/>
        <RecIdeas ideas={data.ideas}/>
        <RecPositions positions={data.positions}/>
      </>)}
    </main>
  );
}

window.RecordPage = RecordPage;
