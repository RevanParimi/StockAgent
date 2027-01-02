"""PR-026: the fixed rules' replay set beside the live book, from 16 Nov 2026.

`rule_replay` is worth reading only if, given what the live book was given, it lands near
it. This read-only report, run by hand, starts from the live book as its ledger left it
before `--from`, pays in what the owner paid in, offers as ideas what the live shelf held
each day, and walks the same sessions three times:

1. **its own trades**: every trade of the live ledger, filled at the next session's open.
   What is left between it and the live book is the fill and the replay's own accounts.
2. **the rules, with what they cannot replay given**: the top-ups and switches, which read
   forecasts, and the owner's own sales come from the ledger; the rest is decided here.
3. **the rules alone.**

**What it is told, and from where.** The shelf's own log says which ideas were on it: what a
dive rated a BUY is not one, since the shelf turns away a full sector and a weaker idea. The
settings of the day count (`EARLIER`). A stock live turned down for something no price file
holds (`UNREAD`: NSE's surveillance, no named sector) is turned down here too, from the day's
digest. The band, the sizes, the limits and the exits are worked out here.

Returns are chained day by day without the money paid in. It prints percentages and counts,
never a stock or an amount: this is the owner's book. Nothing is written, no network, no
model call.

Usage (repository root):
    python -B scripts/rule_replay_live.py --root DIR [--older DIR] [--from 2026-11-16] [--json]
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True     # no __pycache__ in /app either

import argparse  # noqa: E402
import json  # noqa: E402
import logging  # noqa: E402
from bisect import bisect_right  # noqa: E402
from collections import Counter, defaultdict  # noqa: E402
from datetime import date, datetime, timedelta  # noqa: E402
from pathlib import Path  # noqa: E402

_REPO = Path(__file__).resolve().parents[1]
for _p in (str(_REPO), str(_REPO / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pandas as pd  # noqa: E402

from backend.shared.pipeline import decision_gate  # noqa: E402
from backend.shared.schemas.portfolio import (AppliedCorpAction, Holding,  # noqa: E402
                                              Portfolio, TransactionRecord)
from core.config import settings  # noqa: E402
from core.discovery import price_view  # noqa: E402
from core.discovery.deep_dive import entry_levels  # noqa: E402
from core.discovery.shelf import BUY_VERDICTS, plain_verdict  # noqa: E402
from core.intelligence.rl.nse_calendar import IST  # noqa: E402
from core.portfolio import advisor, parking, sizing  # noqa: E402
from scripts import rule_replay as rr  # noqa: E402

START = "2026-11-16"
NAMES = ("its own trades, at the next open",
         "the rules, with its top-ups, switches and hand sales given", "the rules alone")
GIVEN = ("ADD", "SWITCH", "")           # "": the owner's own
INDEX = ("PARK", "UNPARK")
# PR-036 went live on the morning of 18 Nov 2026: 5 new positions a day, a twenty-fifth each, at most 30.
EARLIER = (("2026-11-18", rr.RuleSet("before PR-036", max_new_per_day=2, target_holdings=12,
                                     max_holdings=15)),)
# Live's reasons to turn an idea down that no price file can show (`autopilot._deploy_check`'s
# outcomes and `candidates.REFUSAL_KINDS`).
UNREAD = ("surveillance", "gate", "verdict", "other_company", "sector_unnamed")


def _jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


# ---------------------------------------------------------------------------
# What the live book was given
# ---------------------------------------------------------------------------
def start_book(rows: list[TransactionRecord], hist: rr.History, sectors: dict[str, str]
               ) -> tuple[Portfolio, dict[str, float]]:
    """The book the ledger leaves at the clock's close, and each holding's peak close since
    its buy. ValueError when a row's own count of shares is not the one worked out here."""
    upto = hist.today
    rows = [r for r in rows if r.date[:10] <= upto]
    names = {r.symbol for r in rows if r.side in ("BUY", "SELL")}
    f = hist.frame(rr.SCREEN_SESSIONS, names)
    view = price_view.read_view(f, hist.actions(str(f["date"].min())), as_of=upto)
    pf = Portfolio(user_id=rr.USER, cash_deployable=0.0, autopilot=True)

    def convert(day: str) -> None:
        for h in pf.holdings:
            done = {a.ex_date for a in h.applied_actions}
            for ex, q in view.ratios.get(h.symbol, ()):
                if h.first_bought < ex <= day and ex not in done:
                    h.multiply(q, ex)
                    h.applied_actions.append(AppliedCorpAction(
                        key=f"{h.symbol}|{ex}|split", ex_date=ex, kind="split", desc="split",
                        ratio=q, applied_on=ex))

    for n, r in enumerate(rows, 1):
        day = r.date[:10]
        convert(day)
        h = next((x for x in pf.holdings if x.symbol == r.symbol), None)
        if r.side == "BUY":
            lot = Holding(symbol=r.symbol, sector=sectors.get(r.symbol, ""), qty=r.qty,
                          avg_buy_price=r.price, adj_avg_price=r.price, adj_qty=r.qty, buy_date=day)
            if h is None:
                h = lot
                pf.holdings.append(h)
            else:
                h.add_lot(lot)
        elif h is not None and r.side == "SELL":
            h.sell(r.qty, r.price)
        elif h is not None and r.side == "DIV":
            h.dividends_received = round(h.dividends_received + r.value, 2)
        if r.side in ("BUY", "SELL") and (
                h is None or abs(h.adj_qty - r.holding_qty_after) > 1e-6):
            raise ValueError(f"row {n} of the ledger ({day}, {r.side}) leaves another number "
                             "of shares than it says")
        pf.holdings = [x for x in pf.holdings if x.adj_qty > 1e-9]
        pf.cash_deployable = r.cash_after
    convert(upto)
    peaks = {}
    for h in pf.holdings:
        own = view.current[view.current["symbol"] == h.symbol]
        frame = pd.DataFrame({"Close": own["close"].to_numpy()}, index=pd.to_datetime(own["date"]))
        top = advisor.peak_close_since(
            frame, advisor.trail_window_start(h, None, date.fromisoformat(upto)))
        if top is not None:
            peaks[h.symbol] = top
    return pf, peaks


def _session_of(day: str, hist: rr.History) -> str:
    """The last session on or before `day`, "" before the first."""
    i = bisect_right(hist.sessions, day[:10])
    return hist.sessions[i - 1] if i else ""


def by_session(dives: list[dict], events: list[dict], hist: rr.History
               ) -> dict[str, list[tuple[str, dict | None]]]:
    """What happened on the live shelf, by the session whose close came before it: a stock and
    its deep dive of that day when it was put on or dived again, None when it was taken off. A
    dive keeps its day and counts as made at that day's close (`shelf.decision_time`), so the
    next session's close is the first to buy on."""
    made = {(r["symbol"], r["dive_date"]): r for r in dives if r.get("row") == "dive"}
    out = defaultdict(list)
    for e in sorted(events, key=lambda e: e["ts"]):
        symbol, day = e["symbol"], datetime.fromisoformat(e["ts"]).astimezone(IST).date().isoformat()
        out[_session_of(day, hist)].append((symbol, None if e["event"] == "dropped" else made.get(
            (symbol, day), {"symbol": symbol, "dive_date": day, "missing": True})))
    return dict(out)


def turned_down(digests: dict[str, dict], sessions: list[str]) -> dict[str, set[str]]:
    """The stocks live turned down for a reason in `UNREAD`, by session. `digests`: each
    review's deployment record. A day on which nothing could open lists no idea, and the last
    list still holds; what was not even offered is said every day since it is kept (PR-019)."""
    asked, left_off, out = set(), set(), {}
    for day in sessions:
        said = digests.get(day) or {}
        if said.get("ideas"):
            asked = {i["symbol"] for i in said["ideas"] if i["outcome"] in UNREAD}
        if "not_offered" in said:
            left_off = {i["symbol"] for i in said["not_offered"] if i["kind"] in UNREAD}
        out[day] = asked | left_off
    return out


def learn(book: rr.Book, told: list[tuple[str, dict | None]], hist: rr.History) -> None:
    """Each event of the shelf in turn: a stock put on it is an idea, one taken off is none. A
    dive from before 28 Nov was recorded without its band: it gets the live one from the
    session's close."""
    bare = {symbol for symbol, r in told if r and not r.get("entry_low")}
    f = hist.frame(rr.NEAR_SESSIONS, bare)
    view = price_view.read_view(f, hist.actions(str(f["date"].min()))) if len(f) else None
    for symbol, r in told:
        if r and r.get("missing"):
            book.counts["ideas left out: no dive of their day on record"] += 1
        if (not r or plain_verdict(r.get("verdict")) not in BUY_VERDICTS
                or not decision_gate.is_actionable(r.get("data_gate"))):
            book.forget(symbol)
            continue
        if r.get("entry_low"):
            low, high, level = r["entry_low"], r["entry_high"], r["invalidation_level"]
        else:
            now = view.current if view is not None else f
            own = now[(now["symbol"] == symbol) & (now["date"] <= r["dive_date"])]
            if own.empty:
                book.counts["ideas left out: no price on their day"] += 1
                book.forget(symbol)
                continue
            low, high, level = entry_levels(float(own["close"].iloc[-1]), own)
            book.counts["ideas without a recorded band"] += 1
        book.take([rr.Idea(symbol, r.get("sector") or "", float(r.get("conviction") or 0.0),
                           float(low), float(high), float(level), r["dive_date"])])


def orders_of(rows: list[TransactionRecord], hist: rr.History, sectors: dict[str, str]
              ) -> dict[str, list[rr.Order]]:
    """The ledger's trades in shares, by the session they were decided on."""
    out = defaultdict(list)
    for r in rows:
        if r.side in ("BUY", "SELL") and r.verdict not in INDEX:
            out[_session_of(r.date, hist)].append(rr.Order(
                r.side, r.symbol, r.qty, sectors.get(r.symbol, ""), r.verdict or "by hand",
                only_if_held=r.verdict == "ADD"))
    return dict(out)


# ---------------------------------------------------------------------------
# The comparison
# ---------------------------------------------------------------------------
def chained(equity: dict[str, float], flows: dict[str, float], days: list[str]) -> list[float]:
    """The return to each day in percent, the money paid in on the way taken out."""
    growth, out = 1.0, [0.0]
    for a, b in zip(days, days[1:]):
        growth *= (equity[b] - sum(v for d, v in flows.items() if a < d <= b)) / equity[a]
        out.append((growth - 1) * 100)
    return out


def _mean(xs) -> float:
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


def compare(root: Path, older: Path | None, start: str = START) -> dict:
    """The three books beside the live one, over the sessions from `start` the live book was
    valued on."""
    folder = root / settings.PORTFOLIO_DATA_DIR / rr.USER
    rows = [TransactionRecord(**r) for r in _jsonl(folder / "transactions.jsonl")]
    values = {r["date"]: r for r in _jsonl(folder / "value_history.jsonl")}
    dives = _jsonl(root / settings.DISCOVERY_DATA_DIR / "dives.jsonl")
    events = _jsonl(root / settings.DISCOVERY_DATA_DIR / "shelf_events.jsonl")
    sectors = {r["symbol"]: r["sector"] for r in dives if r.get("sector")}
    sectors |= {h["symbol"]: h["sector"] for h in rr._json(folder / "portfolio.json")
                .get("holdings", ()) if h.get("sector")}
    hist, market = rr.open_history(root, older), rr.load_market(root, older)
    i = bisect_right(hist.sessions, (date.fromisoformat(start) - timedelta(days=1)).isoformat())
    before, days = hist.sessions[i - 1], [d for d in hist.sessions[i:] if d in values]
    if not i or not days or before not in values:
        raise ValueError(f"the live book was not valued before and after {start}")
    flows, paid = {}, values[before]["capital_in"]
    for d in days:
        if values[d]["capital_in"] != paid:
            flows[d], paid = values[d]["capital_in"] - paid, values[d]["capital_in"]
    since = [r for r in rows if before < r.date[:10]]
    parks = min((r.date[:10] for r in since if r.verdict == "PARK"), default="9999")

    hist.to_close(before)
    pf, peaks = start_book(rows, hist, sectors)
    given = [r for r in since if r.verdict in GIVEN]
    barred = turned_down({d: rr._json(folder / "digests" / f"{d}.json").get("deployment") or {}
                          for d in days}, days)
    books = []
    for orders, own in ((since, False), (given, True), ([], True)):
        books.append(rr.Book(rr.RuleSet("live"), portfolio=pf.model_copy(deep=True), since=before,
                             regimes=market.regimes, peaks=peaks, flows=flows, own=own,
                             orders=orders_of(orders, hist, sectors), parks_from=parks,
                             earlier=EARLIER, barred=barred))
    view = hist.day(before)
    closes = dict(zip(view["symbol"], view["close"].astype(float)))
    told = by_session(dives, events, hist)
    oldest = (date.fromisoformat(start)
              - timedelta(days=settings.DISCOVERY_REDIVE_AFTER_DAYS)).isoformat()
    sold = {r.symbol: r.date[:10] for r in rows
            if r.side == "SELL" and r.holding_qty_after < 1e-9 and r.date[:10] <= before}
    first = [(s, r) for d in sorted(told) if oldest <= d <= before for s, r in told[d]
             if r is None or r["dive_date"] > sold.get(s, "")]
    for b in books:
        b.equity[before] = sizing.total_equity(b.portfolio, closes)
        b.marks = dict(closes)
        if b.own:
            learn(b, first, hist)

    def after_close(day: str) -> None:
        for b in books:
            if b.own:
                learn(b, told.get(day, []), hist)

    rr.walk(hist, [d for d in hist.sessions[i:] if d <= days[-1]], books, after_close)

    days = [before, *days]
    live = chained({d: values[d]["total_equity"] for d in days}, flows, days)
    opened = [(r.symbol, _session_of(r.date, hist)) for r in since
              if r.side == "BUY" and r.verdict == "DEPLOY"]
    exits = {r.symbol for r in since if r.side == "SELL" and r.verdict == "EXIT"}
    said = []
    for name, b in zip(NAMES, books):
        mine = chained(b.equity, flows, days)
        buys = {t["symbol"]: hist.sessions[hist.index(t["day"]) - 1] for t in reversed(b.trades)
                if t["side"] == "BUY" and t["why"] == "idea"}
        sales = [t for t in b.trades if t["side"] == "SELL" and t["why"] != "index"]
        said.append({
            "name": name, "return_pct": round(mine[-1], 2),
            "less_live": round(mine[-1] - live[-1], 2),
            "widest_gap": round(max(abs(x - y) for x, y in zip(mine, live)), 2),
            "invested_pct": round(_mean(b.invested[d] for d in days[1:]) * 100, 1),
            "stocks_at_end": b.held[days[-1]],
            "opened": sum(t["why"] == "idea" for t in b.trades),
            "same_stock": sum(s in buys for s, _ in opened),
            "same_day": sum(buys.get(s) == d for s, d in opened),
            "topped_up": sum(t["why"] == "top-up" for t in b.trades),
            "sold_for": dict(Counter(t["why"] for t in sales)),
            "same_exits": sum(s in {t["symbol"] for t in sales} for s in exits),
            "counts": dict(b.counts)})
    bees = {d: float(x["close"].iloc[0]) for d in days
            if len(x := hist.day(d)[lambda f: f["symbol"] == parking.PARK_SYMBOL])}
    return {
        "label": rr.LABEL, "first_day": before, "last_day": days[-1], "sessions": len(days) - 1,
        "start_gap_pct": round((books[0].equity[before] / values[before]["total_equity"] - 1)
                               * 100, 3),
        "parks_from": parks if parks != "9999" else None,
        "index_pct": round((bees[days[-1]] / bees[before] - 1) * 100, 2)
        if {before, days[-1]} <= set(bees) else None,
        "live": {"return_pct": round(live[-1], 2),
                 "invested_pct": round(_mean(
                     (values[d]["market_value"] - (values[d].get("parked") or 0.0))
                     / values[d]["total_equity"] for d in days[1:]) * 100, 1),
                 "trades": dict(Counter(r.verdict or f"{r.side}, by hand or a payment" for r in since
                                        if r.verdict not in INDEX))},
        "books": said}


def render(r: dict) -> str:
    out = [f"THE LIVE RULES' REPLAY BESIDE THE LIVE BOOK ({r['label']})",
           f"from the close of {r['first_day']} to {r['last_day']}, {r['sessions']} sessions; the "
           f"starting book is worth {r['start_gap_pct']:+.3f}% of its value on record more",
           f"NIFTYBEES {r['index_pct']}% · idle cash in the index from {r['parks_from']}", "",
           f"the live book: {r['live']['return_pct']:+.2f}%, {r['live']['invested_pct']}% of it in "
           f"stocks on average; its trades: {r['live']['trades']}"]
    for b in r["books"]:
        out += ["", f"{b['name']}: {b['return_pct']:+.2f}%, {b['less_live']:+.2f} points from live "
                    f"(widest on a day {b['widest_gap']}), {b['invested_pct']}% in stocks",
                f"  opened {b['opened']}: of live's own new positions {b['same_stock']} too, "
                f"{b['same_day']} on the same day; topped up {b['topped_up']}; {b['stocks_at_end']} "
                "held at the end",
                f"  sold for {b['sold_for']}; of live's exits {b['same_exits']} too",
                f"  counted: {b['counts']}"]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--older", type=Path, help="a folder with older history")
    ap.add_argument("--from", dest="start", default=START)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    logging.disable(logging.WARNING)          # the live modules log each stock they convert
    try:
        report = compare(args.root, args.older, args.start)
        print(json.dumps(report, indent=1) if args.json else render(report))
        return 0
    finally:
        logging.disable(logging.NOTSET)


if __name__ == "__main__":
    sys.exit(main())
