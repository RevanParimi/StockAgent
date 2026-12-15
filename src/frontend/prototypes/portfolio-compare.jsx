// PORT-UI-3: the Portfolio screen's first answer, "are we beating the Nifty?".
// One sentence, a chart where every line starts at 0% (you, the Nifty 50, the Sensex, same-size
// companies), a side-by-side matrix, and the days a decision change went live as numbered dots.
// Every figure comes from perf.compare (core/portfolio/compare_view.py): the screen only draws it,
// never adds, carries over or invents one. A figure the server could not tell reads unavailable.
const { useState: useStateCmp, useRef: useRefCmp, useLayoutEffect: useLayoutCmp } = React;

const CMP_PERIODS = ['1W', '1M', '3M', 'Start'];
const CMP_LONG = { '1W': 'in the last week', '1M': 'in the last month', '3M': 'in the last 3 months', 'Start': 'since the start' };
const CMP_LINES = [
  { key: 'you', name: 'Your portfolio', short: 'You', color: '#257de0' },
  { key: 'nifty', name: 'Nifty 50', short: 'Nifty 50', color: '#f47230' },
  { key: 'sensex', name: 'Sensex', short: 'Sensex', color: '#00b894' },
  { key: 'size', name: 'Same-size companies', short: 'Same size', color: '#8b6cf0' },
];
const CMP_GOOD = '#15803d', CMP_BAD = '#c2410c';

const cmpPct = (v, d = 1) => {
  const r = Number(v.toFixed(d));
  return (r === 0 ? '' : r < 0 ? '-' : '+') + Math.abs(r).toFixed(d) + '%';
};
const cmpPts = (v) => {
  const r = Number(v.toFixed(1));
  return (r === 0 ? '' : r < 0 ? '-' : '+') + Math.abs(r).toFixed(1);
};
const cmpDay = (iso, withYear) => {
  const d = new Date(String(iso).slice(0, 10) + 'T00:00:00Z');
  if (isNaN(d)) return '';
  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', timeZone: 'UTC',
                                         ...(withYear ? { year: 'numeric' } : {}) });
};
const cmpReason = (r) => (r === 'younger' ? 'the portfolio is newer than that' : (r || 'unavailable'));

// Which period the screen opens on: the whole life, else the first one the server could tell.
function cmpFirstPeriod(compare) {
  const periods = compare?.periods || {};
  if (periods.Start?.available) return 'Start';
  return CMP_PERIODS.find(p => periods[p]?.available) || 'Start';
}

function useCompareState(compare) {
  const [chosen, setPer] = useStateCmp(null);
  const [mode, setMode] = useStateCmp('Growth');
  const [on, setOn] = useStateCmp({ you: true, nifty: true, sensex: false, size: false });
  const [evOpen, setEvOpen] = useStateCmp(-1);
  const per = chosen || cmpFirstPeriod(compare);
  return {
    per, mode, on, evOpen,
    setPer: (p) => { setPer(p); setEvOpen(-1); },
    setMode,
    toggle: (k) => setOn(o => ({ ...o, [k]: !o[k] })),
    setEvOpen,
  };
}

function cmpUsable(compare) {
  return !!(compare && compare.periods && compare.matrix);
}

// The sentence, then the value and the date of the prices.
function CompareAnswer({ compare, st, perf }) {
  const cell = compare?.matrix?.nifty?.[st.per];
  const you = compare?.matrix?.you?.[st.per];
  let sentence;
  if (!cell || !cell.available) {
    sentence = (
      <span className="pf-cmp-sentence">
        The Nifty 50 comparison {CMP_LONG[st.per]} is unavailable
        {cell?.reason ? <span className="pf-cmp-why"> ({cmpReason(cell.reason)})</span> : null}.
      </span>
    );
  } else if (cell.gap_points == null) {
    // the Nifty's figure is known but ours is not: no "level" or "ahead" is claimed
    sentence = <span className="pf-cmp-sentence">The gap to the Nifty 50 {CMP_LONG[st.per]} is unavailable
      <span className="pf-cmp-why"> ({cmpReason(you?.reason || 'your figure is unavailable')})</span>.</span>;
  } else if (Math.abs(cell.gap_points) < 0.05) {
    sentence = <span className="pf-cmp-sentence">You are level with the Nifty 50 {CMP_LONG[st.per]}.</span>;
  } else {
    const ahead = cell.gap_points > 0;
    sentence = (
      <span className="pf-cmp-sentence">You are{' '}
        <b className="pf-cmp-gap" style={{ color: ahead ? CMP_GOOD : CMP_BAD }}>
          {Math.abs(cell.gap_points).toFixed(1)} points {ahead ? 'ahead of' : 'behind'}
        </b>{' '}the Nifty 50 {CMP_LONG[st.per]}.</span>
    );
  }
  const worth = perf?.total_equity;
  return (
    <div className="pf-cmp-answer">
      <p className="pf-cmp-headline">{sentence}</p>
      <div className="pf-cmp-value">
        {worth != null && <>Worth <b className="mono">₹{Math.round(worth).toLocaleString('en-IN')}</b>{'  ·  '}</>}
        {you?.available ? `${cmpPct(you.pct)} for you` : 'your figure is unavailable'}
        {cell?.available ? `, ${cmpPct(cell.pct)} for the Nifty 50` : ''}
        {perf?.as_of ? `  ·  prices of ${cmpDay(perf.as_of, true)}` : ''}
      </div>
    </div>
  );
}

function useWidth(ref) {
  const [w, setW] = useStateCmp(0);
  useLayoutCmp(() => {
    const el = ref.current;
    if (!el) return undefined;
    const set = () => setW(el.clientWidth);
    set();
    if (window.ResizeObserver) {
      const ro = new ResizeObserver(set);
      ro.observe(el);
      return () => ro.disconnect();
    }
    window.addEventListener('resize', set);
    return () => window.removeEventListener('resize', set);
  }, []);
  return w;
}

// The decision changes a period covers, one number per day, as the server lists them
// (config/decision_changes.yaml). Story ids never reach the screen: plain words only.
function cmpMarks(per, changes) {
  const out = [];
  if (!per?.dates?.length) return out;
  const first = per.dates[0], last = per.dates[per.dates.length - 1];
  for (const ch of changes || []) {
    if (ch.date < first || ch.date > last) continue;
    const i = per.dates.findIndex(d => d >= ch.date);
    if (i < 0) continue;
    const label = window.saPlainWords ? window.saPlainWords(ch.label || '') : (ch.label || '');
    const m = out.find(k => k.date === ch.date);
    if (m) m.labels.push(label); else out.push({ date: ch.date, i, labels: [label] });
  }
  return out;
}

function cmpStep(span) {
  return [0.25, 0.5, 1, 2, 5, 10, 20, 50, 100].find(s => span / s <= 5) || 200;
}

function CompareChart({ per, st, changes }) {
  const box = useRefCmp(null);
  const W = useWidth(box);
  const [hover, setHover] = useStateCmp(-1);
  const growth = st.mode === 'Growth';
  const keys = CMP_LINES.map(l => l.key).filter(k => st.on[k] && (growth || k !== 'you') && per.lines[k]?.available);
  const series = (k) => (growth ? per.lines[k].pct : per.gaps[k]);
  const n = per.dates.length;
  const marks = cmpMarks(per, changes);
  const H = W && W < 500 ? 230 : 290, ml = 46, mr = W && W < 500 ? 12 : 16, mt = 14, mb = 26;
  const all = [0];
  keys.forEach(k => series(k).forEach(v => { if (v != null) all.push(v); }));
  let lo = Math.min(...all), hi = Math.max(...all);
  const step = cmpStep(hi - lo);
  lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step;
  if (hi === lo) hi = lo + step;
  const x = (j) => ml + (j / (n - 1)) * (W - ml - mr);
  const y = (v) => mt + ((hi - v) / (hi - lo)) * (H - mt - mb);
  const ticks = [];
  for (let v = lo; v <= hi + 1e-9; v += step) ticks.push(Number(v.toFixed(4)));
  const fmtTick = (v) => (v > 0 ? '+' : '') + v + (growth ? '%' : '');
  const runs = (k) => {
    const out = []; let cur = [];
    series(k).forEach((v, j) => {
      if (v == null) { if (cur.length) out.push(cur); cur = []; } else cur.push(`${x(j)},${y(v)}`);
    });
    if (cur.length) out.push(cur);
    return out;
  };
  const onMove = (ev) => {
    const r = ev.currentTarget.getBoundingClientRect();
    const j = Math.round(((ev.clientX - r.left - ml) / (W - ml - mr)) * (n - 1));
    setHover(Math.max(0, Math.min(n - 1, j)));
  };
  return (
    <div className="pf-cmp-plot" ref={box}>
      {W > 0 && (
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" className="pf-cmp-svg"
             aria-label={growth ? 'Growth of the same money' : 'How far ahead or behind you are'}
             onPointerMove={onMove} onPointerDown={onMove} onPointerLeave={() => setHover(-1)}>
          {ticks.map(v => (
            <g key={v}>
              <line x1={ml} x2={W - mr} y1={y(v)} y2={y(v)} className={v === 0 ? 'pf-cmp-zero' : 'pf-cmp-grid'}/>
              <text x={ml - 7} y={y(v) + 4} textAnchor="end" className="pf-cmp-tick">{fmtTick(v)}</text>
            </g>
          ))}
          {[0, Math.floor((n - 1) / 2), n - 1].map((j, q) => (
            <text key={q} x={x(j)} y={H - 6} className="pf-cmp-tick"
                  textAnchor={['start', 'middle', 'end'][q]}>{cmpDay(per.dates[j])}</text>
          ))}
          {keys.slice().reverse().map(k => {
            const line = CMP_LINES.find(l => l.key === k);
            return runs(k).map((r, q) => (
              <polyline key={k + q} className={`pf-cmp-line pf-cmp-line-${k}`} points={r.join(' ')} fill="none"
                        stroke={line.color} strokeWidth={k === 'you' ? 3 : 2} strokeLinejoin="round"/>
            ));
          })}
          {marks.map((m, q) => (
            <g key={m.date} className="pf-cmp-mark" role="button" tabIndex={0}
               aria-label={`Change ${q + 1}, ${cmpDay(m.date)}: ${m.labels.join('; ')}`}
               onClick={() => st.setEvOpen(st.evOpen === q ? -1 : q)}
               onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); st.setEvOpen(st.evOpen === q ? -1 : q); } }}>
              <line x1={x(m.i)} x2={x(m.i)} y1={mt + 18} y2={H - mb} className="pf-cmp-markline"/>
              <circle cx={x(m.i)} cy={mt + 8} r={11} className={st.evOpen === q ? 'pf-cmp-dot on' : 'pf-cmp-dot'}/>
              <text x={x(m.i)} y={mt + 12} textAnchor="middle" className="pf-cmp-dot-n">{q + 1}</text>
            </g>
          ))}
          {hover >= 0 && <line x1={x(hover)} x2={x(hover)} y1={mt} y2={H - mb} className="pf-cmp-cross"/>}
        </svg>
      )}
      {W > 0 && hover >= 0 && (
        <div className="pf-cmp-tip" style={{ left: Math.min(Math.max(x(hover) + 10, 4), Math.max(W - 190, 4)), top: mt }}>
          <div className="pf-cmp-tip-date">{cmpDay(per.dates[hover], true)}</div>
          {keys.map(k => {
            const v = series(k)[hover];
            const line = CMP_LINES.find(l => l.key === k);
            return (
              <div key={k}><i style={{ background: line.color }}/><b className="mono">
                {v == null ? 'no figure' : growth ? cmpPct(v) : cmpPts(v) + ' pts'}</b> {line.short}</div>
            );
          })}
        </div>
      )}
    </div>
  );
}

// The period, the chart's two views, the lines that switch on and off, the chart, the dots.
function CompareChartCard({ compare, st, changes }) {
  const per = compare.periods[st.per];
  const growth = st.mode === 'Growth';
  return (
    <section className="card pf-cmp-card pf-cmp-chartcard" aria-label="Chart">
      <div className="pf-cmp-controls">
        <div className="pf-cmp-seg" role="group" aria-label="Period">
          {CMP_PERIODS.map(p => (
            <button key={p} type="button" aria-pressed={st.per === p} onClick={() => st.setPer(p)}
                    disabled={!compare.periods[p]?.available}
                    title={compare.periods[p]?.available ? undefined : cmpReason(compare.periods[p]?.reason)}>{p}</button>
          ))}
        </div>
        <div className="pf-cmp-seg" role="group" aria-label="Chart shows">
          {['Growth', 'Gap'].map(m => (
            <button key={m} type="button" aria-pressed={st.mode === m} onClick={() => st.setMode(m)}>{m}</button>
          ))}
        </div>
      </div>
      {!per?.available ? (
        <p className="pf-cmp-sub">No chart for this period: {cmpReason(per?.reason)}.</p>
      ) : (<>
        <div className="pf-cmp-chips" role="group" aria-label="Lines">
          {CMP_LINES.filter(l => growth || l.key !== 'you').map(l => {
            const ok = per.lines[l.key]?.available;
            return (
              <button key={l.key} type="button" className="pf-cmp-chip" style={{ '--c': l.color }}
                      aria-pressed={!!ok && !!st.on[l.key]} disabled={!ok || l.key === 'you'}
                      title={ok ? undefined : cmpReason(per.lines[l.key]?.reason)}
                      onClick={() => st.toggle(l.key)}>
                <i/>{l.name}{ok ? '' : ' (unavailable)'}
              </button>
            );
          })}
        </div>
        <h2 className="pf-cmp-title">{growth ? 'Growth of the same money' : 'How far ahead or behind you are'}</h2>
        <p className="pf-cmp-sub">{growth
          ? `Every line starts from the same money on ${cmpDay(per.from, true)}. Touch the chart to read a day.`
          : 'In points. Above the zero line you are ahead, below it behind.'}</p>
        <CompareChart per={per} st={st} changes={changes}/>
        <CompareMarks per={per} st={st} changes={changes}/>
      </>)}
    </section>
  );
}

function CompareMarks({ per, st, changes }) {
  const marks = cmpMarks(per, changes);
  if (!marks.length) return null;
  return (
    <div className="pf-cmp-events">
      <b>What we changed</b>
      {marks.map((m, q) => (
        <div key={m.date} className={st.evOpen === q ? 'pf-cmp-event on' : 'pf-cmp-event'}>
          {q + 1}. {cmpDay(m.date)}: {m.labels.join('; ')}
        </div>
      ))}
    </div>
  );
}

// Rows you / Nifty 50 / Sensex / same size; columns 1W 1M 3M and the start. Each cell the
// return and the points you are ahead or behind. Tapping a column sets the chart.
function CompareMatrix({ compare, st }) {
  // A title shows on hover only, never on a phone: say, in words, why a line has no figure
  // (a period the book is too young for is "too new" in its cell and needs no reason).
  const why = [];
  for (const l of CMP_LINES) {
    const reasons = [];
    for (const p of CMP_PERIODS) {
      const c = compare.matrix[l.key]?.[p];
      if (c && !c.available && c.reason && c.reason !== 'younger' && !reasons.includes(c.reason)) reasons.push(c.reason);
    }
    if (reasons.length) why.push({ key: l.key, name: l.key === 'you' ? 'You' : l.name, reason: reasons.join('; ') });
  }
  return (
    <section className="card pf-cmp-card pf-cmp-matrixcard" aria-label="Side by side">
      <h2 className="pf-cmp-title">Side by side</h2>
      <p className="pf-cmp-sub">The same money, put in on the same days. Tap a period to see it on the chart.</p>
      <table className="pf-cmp-table">
        <thead>
          <tr>
            <th scope="col"><span className="pf-cmp-sr">Line</span></th>
            {CMP_PERIODS.map(p => (
              <th key={p} scope="col">
                <button type="button" aria-pressed={st.per === p} onClick={() => st.setPer(p)}>{p === 'Start' ? 'Since start' : p}</button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {CMP_LINES.map(l => (
            <tr key={l.key} className={l.key === 'you' ? 'me' : ''}>
              <th scope="row" style={{ '--c': l.color }}><i/>{l.key === 'you' ? 'You' : l.name}</th>
              {CMP_PERIODS.map(p => {
                const c = compare.matrix[l.key]?.[p];
                const cls = st.per === p ? 'on' : '';
                if (!c || !c.available) {
                  return (
                    <td key={p} className={`${cls} pf-cmp-na`} title={cmpReason(c?.reason)}>
                      <span>—</span><small>{c?.reason === 'younger' ? 'too new' : 'unavailable'}</small>
                    </td>
                  );
                }
                const g = c.gap_points;
                return (
                  <td key={p} className={cls}>
                    <span className="mono">{cmpPct(c.pct)}</span>
                    {l.key !== 'you' && g != null && (
                      <small style={{ color: Math.abs(g) < 0.05 ? undefined : g > 0 ? CMP_GOOD : CMP_BAD }}>
                        {Math.abs(g) < 0.05 ? 'level' : `you ${cmpPts(g)}`}
                      </small>
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      {why.length > 0 && (
        <ul className="pf-cmp-reasons" aria-label="Why a figure is unavailable">
          {why.map(w => <li key={w.key}><b>{w.name}:</b> {cmpReason(w.reason)}</li>)}
        </ul>
      )}
      <p className="pf-cmp-note">“Same-size companies” is the stocks only, in the size mix of today’s holdings, so
        cash is not counted in it.</p>
    </section>
  );
}

// PORT-UI-4: every buy, by the month it was made, against the same money in the Nifty 50 over the
// same days (GET /portfolio/buys, core/portfolio/buys_view.py). Asked for when the row is first
// opened. The screen only words what the server answered: it works out no figure of its own.
const cmpMonth = (key) => {
  const d = new Date(key + '-01T00:00:00Z');
  return isNaN(d) ? key : d.toLocaleDateString('en-IN', { month: 'long', year: 'numeric', timeZone: 'UTC' });
};
const cmpBuys = (n) => `${n} ${n === 1 ? 'buy' : 'buys'}`;

function buysVerdict(v) {
  if (v?.state === 'unavailable') {
    return { head: 'The Nifty 50 could not be read', sub: 'Without it the picks cannot be compared. Try again later.' };
  }
  const leftOut = v?.left_out > 0
    ? ` ${v.left_out} more could not be valued and ${v.left_out === 1 ? 'is' : 'are'} left out.` : '';
  if (!v || v.state === 'too_early' || v.gap == null) {
    return { head: 'Too early to judge',
             sub: `It takes ${v ? v.needed : 30} buys made at least ${v ? v.sessions : 30} trading days ago. ${v ? v.matured : 0} so far.` + leftOut };
  }
  const pts = Math.abs(Number(v.gap.toFixed(1))).toFixed(1);
  const head = v.state === 'level' ? 'Level with the Nifty 50'
    : `The picks are ${pts} points ${v.state === 'ahead' ? 'ahead of' : 'behind'} the Nifty 50`;
  return { head, sub: `Over the ${cmpBuys(v.matured)} made at least ${v.sessions} trading days ago: ${cmpPct(v.pct)}, the Nifty 50 ${cmpPct(v.nifty_pct)}.` + leftOut };
}

// `settled`: only buys old enough to be judged are coloured as ahead or behind.
function BuysGap({ row, settled }) {
  const g = Number(row.gap.toFixed(1));
  return (
    <span className="pf-buys-fig">
      <b className="mono">{cmpPct(row.pct)}</b>
      <small>Nifty 50 {cmpPct(row.nifty_pct)}</small>
      <small className="pf-buys-gap" data-tone={!settled || g === 0 ? undefined : g > 0 ? 'ahead' : 'behind'}>
        {g === 0 ? 'level' : `${Math.abs(g).toFixed(1)} points ${g > 0 ? 'ahead' : 'behind'}`}
      </small>
    </span>
  );
}

function buyWhen(b) {
  const bought = 'bought ' + cmpDay(b.bought);
  if (b.status === 'sold') return `${bought} · sold ${cmpDay(b.sold_on)}`;
  const priced = b.priced_on ? ` · priced at the close of ${cmpDay(b.priced_on)}` : '';
  if (b.status === 'part sold') return `${bought} · part sold, part held${priced}`;
  if (b.status === 'held') return `${bought} · still held${priced}`;
  return bought;
}

function BuysMonth({ m, first }) {
  const [open, setOpen] = useStateCmp(!!first);
  return (
    <div className="pf-buys-month">
      <button type="button" className="pf-buys-head" aria-expanded={open} onClick={() => setOpen(o => !o)}>
        <span className="pf-buys-name">
          <b>{cmpMonth(m.month)}</b>
          <small>{cmpBuys(m.n)}{m.sold > 0 ? ` · ${m.sold} sold` : ''}{m.unpriced > 0 ? ` · ${m.unpriced} not counted` : ''}</small>
        </span>
        {m.gap == null ? <span className="pf-buys-fig"><small>no figure</small></span> : <BuysGap row={m} settled={m.matured > 0 && m.matured === m.n - m.unpriced}/>}
        <span className="pf-fold-chev" aria-hidden="true">{open ? '▴' : '▾'}</span>
      </button>
      {open && (
        <ul className="pf-buys-list">
          {m.buys.map((b, i) => (
            <li key={b.symbol + b.bought + i} className="pf-buys-row">
              <span className="pf-buys-name">
                <b>{String(b.symbol).replace(/\.(NS|BO)$/, '')}</b>
                <small>{buyWhen(b)}</small>
              </span>
              {b.gap == null
                ? <span className="pf-buys-fig"><small>not counted: {b.reason || 'unavailable'}</small></span>
                : <BuysGap row={b} settled={b.matured}/>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function BuysFold() {
  const [open, setOpen] = useStateCmp(false);
  const [data, setData] = useStateCmp(null);
  const [state, setState] = useStateCmp('idle');
  const load = () => {
    setState('loading');
    fetch('/portfolio/buys')
      .then(r => { if (!r.ok) throw new Error('buys HTTP ' + r.status); return r.json(); })
      .then(body => {
        if (!body || !Array.isArray(body.months)) throw new Error('buys: unexpected answer');
        setData(body); setState('ready');
      })
      .catch(e => { console.warn('[Portfolio] buys not loaded', e); setState('failed'); });
  };
  const toggle = () => {
    setOpen(o => !o);
    if (!open && state === 'idle') load();
  };
  let body = null;
  if (state === 'failed') {
    body = (<div className="pf-buys-note">This could not be loaded. <button type="button" className="btn" onClick={load}>Try again</button></div>);
  } else if (state !== 'ready') {
    body = <div className="pf-buys-note">Working it out…</div>;
  } else if (!data.n) {
    body = <div className="pf-buys-note">The autopilot has not bought a stock for this portfolio yet.</div>;
  } else {
    const v = buysVerdict(data.verdict);
    body = (<>
      <div className="pf-buys-verdict">
        <h3>{v.head}</h3>
        <p>{v.sub}</p>
      </div>
      {data.months.map((m, i) => <BuysMonth key={m.month} m={m} first={i === 0}/>)}
      <p className="pf-buys-foot">
        Each buy beside the same money in the Nifty 50 over the same days. Stocks since sold are counted.
        Trading costs are taken off. Dividends are added to the stocks; the Nifty 50 figure is without them.
        Shares still held are at the close of {cmpDay(data.as_of, true)}, unless a stock names an older day.
        {data.unpriced > 0 ? ` ${cmpBuys(data.unpriced)} could not be valued and ${data.unpriced === 1 ? 'is' : 'are'} in none of the figures.` : ''}
      </p>
    </>);
  }
  return (
    <div className="card pf-fold pf-fold-buys">
      <button type="button" className="pf-fold-head" aria-expanded={open} onClick={toggle}>
        <span className="pf-buys-title">Are the newer picks better than the Nifty?</span>
        {state === 'ready' && data.n > 0 && <span className="pf-fold-count mono">{cmpBuys(data.n)}</span>}
        <span className="pf-fold-chev" aria-hidden="true">{open ? '▴' : '▾'}</span>
      </button>
      <div className="pf-fold-body" hidden={!open}>{body}</div>
    </div>
  );
}

window.BuysFold = BuysFold;
window.useCompareState = useCompareState;
window.cmpUsable = cmpUsable;
window.CompareAnswer = CompareAnswer;
window.CompareChartCard = CompareChartCard;
window.CompareMatrix = CompareMatrix;
