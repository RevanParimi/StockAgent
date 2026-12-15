"""PORT-UI-2: what the Portfolio screen's period chips add to the Nifty figure.

Three read-only pieces, no buy, sell, size or ledger touched:

- `load_changes`: the dated list of decision changes (config/decision_changes.yaml),
  the markers on the curve. Dates are never typed in the screen.
- `yardstick`: for a period the portfolio's chip already shows (the dates the
  server's own Nifty comparison used), the move of a size-matched index: the
  four NSE size indices (YARD-1, core/audit/size_yard.py) weighted by the size
  mix of today's holdings. Money-weighted like the Nifty comparison: the same
  deposits, each put into the size indices on its own day at that day's close.
  It reads only the closes YARD-1 already stored: never the network, and a day
  with no stored close (a deposit's, the start's or the end's) makes it
  unavailable, never the close of another day.
- `before_after`: for each change, the portfolio against the Nifty from the
  first deposit to the day before it and from it to the last valuation, and the
  closed trades on each side. Below MIN_TRADES closed trades on either side it
  says "too early to judge" and states the minimum; above it it shows both
  figures and claims no cause.

Nothing here raises for a missing input: a figure that cannot be told reads
unavailable with its reason (no_invented_figures).
"""
from __future__ import annotations

import logging
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, Iterable

from core.portfolio import results

logger = logging.getLogger(__name__)

# The fewest closed trades on each side of a change before the screen shows a
# "before vs after" verdict. Fewer than this is noise: the screen says so and
# states the number.
MIN_TRADES = 10

CHANGES_PATH = Path(__file__).resolve().parents[2] / "config" / "decision_changes.yaml"
TOO_EARLY = "too early to judge"


def _day(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def load_changes(path: Path | str | None = None) -> list[dict]:
    """[{id, date (ISO), label}] oldest first. An unreadable file or a bad row
    is skipped, never raised: the screen then has no markers."""
    try:
        import yaml
        raw = yaml.safe_load(Path(path or CHANGES_PATH).read_text(encoding="utf-8")) or {}
    except Exception as exc:
        logger.warning("[period_view] decision changes not read (non-fatal): %s", exc)
        return []
    out = []
    for row in (raw.get("changes") if isinstance(raw, dict) else None) or []:
        day = _day(row.get("date")) if isinstance(row, dict) else None
        if day is None or not row.get("id"):
            continue
        out.append({"id": str(row["id"]), "date": day.isoformat(),
                    "label": str(row.get("label") or "")})
    return sorted(out, key=lambda r: (r["date"], r["id"]))


# -- The size-matched yardstick -----------------------------------------------------

def stored_size_data(folder: str | None = None) -> tuple[dict | None, dict]:
    """(the stored index member lists, the stored index closes), read from
    YARD-1's cache files only: never the network, never a write. (None, {})
    when nothing is stored or a file cannot be read."""
    from core.audit import size_yard
    try:
        raw = size_yard._read_json(size_yard._dir(folder) / "members.json")
        lists = raw.get("lists") if isinstance(raw, dict) else None
        if not (isinstance(lists, dict)
                and all(isinstance(lists.get(n), list) for _s, n in size_yard.MEMBER_LISTS)):
            lists = None
        closes = size_yard._read_json(size_yard._dir(folder) / "closes.json")
        return lists, (closes if isinstance(closes, dict) else {})
    except Exception as exc:
        logger.warning("[period_view] stored size data not read (non-fatal): %s", exc)
        return None, {}


def size_mix(holdings: Iterable, lists: dict[str, Iterable[str]]) -> dict[str, float]:
    """{bucket: share of what was paid for today's holdings}, shares summing to
    1. Holdings with no cost are left out; {} when nothing is left."""
    from core.audit.size_yard import bucket_of
    paid: dict[str, float] = {}
    for h in holdings:
        try:
            cost = float(h.adj_qty) * float(h.adj_avg_price)
        except (TypeError, ValueError, AttributeError):
            continue
        if cost > 0:
            bucket = bucket_of(h.symbol, lists)
            paid[bucket] = paid.get(bucket, 0.0) + cost
    total = sum(paid.values())
    return {b: v / total for b, v in paid.items()} if total > 0 else {}


def _session_day(day: str) -> str:
    """`day` itself when the exchange was open, else the last session before it (up to
    10 days back), as the Nifty line does: a Saturday deposit buys at Friday's close."""
    from core.intelligence.rl.nse_calendar import is_trading_day
    try:
        d = date.fromisoformat(day)
    except ValueError:
        return day
    for _ in range(10):
        if is_trading_day(d):
            return d.isoformat()
        d -= timedelta(days=1)
    return day


def _stored_close(closes: dict, name: str, day: str, start: str, end: str):
    """(close, None) or (None, the unavailable record). A day with no stored close is
    unavailable, never another session's close; only a day the exchange was shut stands
    on the session before it."""
    series = closes.get(name) or {}
    if day not in series:
        day = _session_day(day)
    if day not in series:
        return None, {"available": False, "from": start, "to": end,
                      "reason": f"the {name} close for {day} is not stored yet"}
    try:
        value = float(series[day])
    except (TypeError, ValueError):
        value = 0.0
    if value <= 0:
        return None, {"available": False, "from": start, "to": end,
                      "reason": f"the {name} close is not usable"}
    return value, None


def size_equivalent(mix: dict[str, float], closes: dict[str, dict[str, float]],
                    deposits: list, day: str, start: str, end: str):
    """What `deposits` (results.Flow, valued, ascending) made up to `day` are worth that
    day when each is split by `mix` into the size indices at its own day's stored close:
    (value, None), or (None, the unavailable record)."""
    from core.audit.size_yard import SIZE_INDEX
    total = 0.0
    for bucket, weight in mix.items():
        name = SIZE_INDEX[bucket]
        now, err = _stored_close(closes, name, day, start, end)
        if err:
            return None, err
        for f in deposits:
            if f.day.isoformat() > day:
                continue
            then, err = _stored_close(closes, name, f.day.isoformat(), start, end)
            if err:
                return None, err
            total += f.amount * weight * now / then
    return total, None


def yardstick(window: dict | None, mix: dict[str, float],
              closes: dict[str, dict[str, float]], flows: Iterable) -> dict:
    """The size-matched index's money-weighted return over `window` ({"from",
    "to"}: the comparison's own dates, as ISO days): the same deposits
    (`flows`, results.Flow) each split by `mix` into the size indices at their
    own day's stored close ({index name: {ISO day: close}}), the same formula
    as results.vs_nifty: (end - start - deposits inside) / (start + deposits
    inside). Unavailable when a deposit up to the end could not be valued, or
    any needed day has no stored close in an index the mix uses (a day the
    exchange was shut stands on the session before it)."""
    if not window or not window.get("available") or not window.get("from") or not window.get("to"):
        return {"available": False, "reason": "no period to compare yet"}
    if not mix:
        return {"available": False, "reason": "no holdings to size"}
    start, end = str(window["from"])[:10], str(window["to"])[:10]
    deposits = sorted((f for f in flows if f.day.isoformat() <= end), key=lambda f: f.day)
    for f in deposits:
        if f.amount is None:
            return {"available": False, "from": start, "to": end,
                    "reason": f.note or "a deposit could not be valued"}
    start_equity, err = size_equivalent(mix, closes, deposits, start, start, end)
    if err:
        return err
    end_equity, err = size_equivalent(mix, closes, deposits, end, start, end)
    if err:
        return err
    inside = sum(f.amount for f in deposits if start < f.day.isoformat() <= end)
    if start_equity + inside <= 0:
        return {"available": False, "from": start, "to": end, "reason": "no money invested yet"}
    pct = (end_equity - start_equity - inside) / (start_equity + inside) * 100.0
    return {"available": True, "from": start, "to": end, "pct": pct,
            "mix": {b: round(w, 4) for b, w in sorted(mix.items())},
            "basis": ("same deposits in the size mix of today's holdings; "
                      "stocks only, cash not counted")}


# -- Before vs after a change ------------------------------------------------------

def _record(trades: list) -> dict:
    s = results.trade_stats(trades)
    return {"closed": s["count"], "known": s["known"], "win_rate_pct": s["win_rate_pct"],
            "expectancy_pct": s["expectancy_pct"]}


def before_after(changes: Iterable[dict], points, txns, trades: Iterable, *,
                 close_on: Callable[[date], float],
                 stock_close_on: Callable[[str, date], float] | None,
                 flows=None, min_trades: int = MIN_TRADES) -> list[dict]:
    """One row per change. Closed trades are split by their closing day: before
    the change's day, and on it or after. The portfolio-against-the-Nifty
    figures are the server's own (results.vs_nifty): from the first deposit to
    the last valuation before the change, and from the change's day to the last
    valuation. `verdict` is "too_early" until both sides hold `min_trades`
    closed trades with a recorded cost; the figures are shown either way, the
    claim is not."""
    pts = results._value_points(points)
    if flows is None:
        flows = results.capital_flows(pts, txns, stock_close_on) if pts else []
    trades = list(trades)
    rows = []
    for ch in changes:
        day = _day(ch.get("date"))
        if day is None:
            continue
        before_t = [t for t in trades if t.closed < day]
        after_t = [t for t in trades if t.closed >= day]
        if not pts:
            after = {"available": False, "reason": "no valuation recorded yet"}
            before = {"available": False, "reason": "no valuation recorded yet"}
        else:
            before = results.vs_nifty(pts, close_on, end=day - timedelta(days=1), flows=flows)
            if pts[-1]["_day"] >= day:
                after = results.vs_nifty(pts, close_on, end=pts[-1]["_day"], start=day, flows=flows)
            else:
                after = {"available": False, "reason": "no valuation since this change"}
        b_rec, a_rec = _record(before_t), _record(after_t)
        enough = b_rec["known"] >= min_trades and a_rec["known"] >= min_trades
        rows.append({
            **{k: ch[k] for k in ("id", "date", "label")},
            "before": {"portfolio_vs_nifty": before, "trades": b_rec},
            "after": {"portfolio_vs_nifty": after, "trades": a_rec},
            "min_trades": min_trades,
            "verdict": "enough" if enough else "too_early",
            "note": None if enough else (
                f"{TOO_EARLY}: it needs {min_trades} closed trades on each side, "
                f"there are {b_rec['known']} before and {a_rec['known']} after"),
        })
    return rows


def build(points, txns, trades, windows: dict[str, dict], *, holdings,
          lists: dict | None, closes: dict | None,
          close_on: Callable[[date], float],
          stock_close_on: Callable[[str, date], float] | None,
          changes: list[dict] | None = None, flows=None) -> dict:
    """The /portfolio/period-view body: the markers, the yardstick for each
    chip's window, and the before-vs-after rows."""
    changes = load_changes() if changes is None else changes
    if flows is None:
        pts = results._value_points(points)
        flows = results.capital_flows(pts, txns, stock_close_on) if pts else []
    flows = list(flows)
    if lists is None:
        yard = {k: {"available": False, "reason": "the size index lists are not stored yet"}
                for k in windows}
    else:
        mix = size_mix(holdings, lists)
        yard = {k: yardstick(w, mix, closes or {}, flows) for k, w in windows.items()}
    try:
        rows = before_after(changes, points, txns, trades, close_on=close_on,
                            stock_close_on=stock_close_on, flows=flows)
    except Exception as exc:
        logger.warning("[period_view] before/after not computed (non-fatal): %s", exc)
        rows = []
    return {"changes": changes, "yardstick": yard, "before_after": rows,
            "min_trades": MIN_TRADES}
