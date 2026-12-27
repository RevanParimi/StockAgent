"""FIX-089 — the weekly scorecard counts the week's last session.

A day's review runs on the next trading day, so Friday's trades and value point
reach the ledger on Monday, after Sunday's row is stored. The row is never
rewritten, so the next week's row counts what that one could not see.

Figures worked out by hand: a flat Nifty, 1000 put in once, equity 1000 up to
Thursday 5 Mar 2026 and 960 at Friday's close, a fall of 4% that stays.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

import core.intelligence.rl.nse_calendar as cal
from backend.shared.schemas.portfolio import TransactionRecord
from core.portfolio import results as R
from core.portfolio.store import PortfolioStore

W10_SUN, W11_SUN = date(2026, 3, 8), date(2026, 3, 15)


@pytest.fixture(autouse=True)
def _no_holidays(monkeypatch):
    monkeypatch.setattr(cal, "_NSE_HOLIDAYS", frozenset())


def _tx(txn_id, day, symbol, side, after, *, ts=None, **kw):
    """A ledger row written now, unless `ts` says when."""
    return TransactionRecord(
        txn_id=txn_id, date=day, ts=ts or datetime.now(timezone.utc).isoformat(),
        user_id="u1", symbol=symbol, side=side, qty=10, price=100.0, value=1000.0,
        cash_before=0.0, cash_after=0.0, holding_qty_after=after, **kw)


def _stop(txn_id, day, symbol, *, ts=None):
    """A whole position sold on a stop, 10% below cost."""
    return _tx(txn_id, day, symbol, "SELL", 0.0, ts=ts, realized_pnl=-100.0,
               cost_basis=100.0, verdict="EXIT", triggers=["stop_breach"],
               advice_ref=f"{day}|{symbol}|h")


def _point(day, equity):
    return {"date": day, "total_equity": equity, "capital_in": 1000.0,
            "cash": 0.0, "market_value": equity}


def _store(tmp_path):
    """The ledger as Sunday 8 March finds it: two positions bought on Monday
    the 2nd, value points up to Thursday the 5th."""
    store = PortfolioStore(user_id="u1", base_dir=str(tmp_path))
    for symbol in ("AAA", "BBB"):
        store.append_transaction(_tx(f"buy-{symbol}", "2026-03-02", symbol, "BUY", 10.0,
                                     ts="2026-03-03T11:00:00+00:00"))
    for day in ("2026-03-02", "2026-03-05"):
        store.append_value_point(_point(day, 1000.0))
    return store


def _build(store, sunday):
    return R.weekly_scorecard("u1", sunday, store=store, close_on=lambda day: 100.0,
                              today=sunday)


def _line(row, label):
    return next(l["text"] for l in row["lines"] if l.get("label") == label)


def _monday_books_friday(store):
    store.append_transaction(_stop("sell-AAA", "2026-03-06", "AAA"))
    store.append_value_point(_point("2026-03-06", 960.0))


def test_the_next_row_counts_what_fridays_run_booked_on_monday(tmp_path):
    store = _store(tmp_path)
    first = _build(store, W10_SUN)
    assert first["closed_trades"]["week"]["count"] == 0
    _monday_books_friday(store)
    store.append_value_point(_point("2026-03-12", 960.0))

    second = _build(store, W11_SUN)

    assert second["closed_trades"]["week"]["count"] == 1
    assert second["holding_period"]["closed"] == 1
    assert second["holding_period"]["sessions"] == [4]      # 3, 4, 5, 6 March
    assert second["exit_reasons"]["week"]["sales"] == 1
    assert second["exit_reasons"]["week"]["from"] == "2026-03-06"
    assert [r["code"] for r in second["exit_reasons"]["week"]["reasons"]] == ["stop_breach"]
    money = second["vs_nifty"]["week"]
    assert money["from"] == "2026-03-05" and money["portfolio_pct"] == -4.0
    assert money["nifty_pct"] == 0.0
    # The report is headed 9-13 March, so it says what is older than that.
    assert _line(second, "Closed trades").startswith("This week: 1 trade")
    assert ("This week includes 1 sold on 6 Mar, booked after last week's report."
            in _line(second, "Closed trades"))
    assert "since 5 Mar -4.0% against +0.0%" in _line(second, "You vs the Nifty")
    # The first row carried nothing, so it says nothing of the kind.
    assert "booked after" not in _line(first, "Closed trades")
    assert "this week " in _line(first, "You vs the Nifty")
    # The stored row is as it was.
    assert store.load_scorecard(first["week"]) == first


def test_a_sale_the_last_row_saw_is_not_counted_again(tmp_path):
    store = _store(tmp_path)
    # Sold by hand on Friday: in the ledger before Sunday's row is built.
    store.append_transaction(_tx("sell-BBB", "2026-03-06", "BBB", "SELL", 0.0,
                                 source="manual", realized_pnl=-100.0, cost_basis=100.0))
    first = _build(store, W10_SUN)
    assert first["closed_trades"]["week"]["count"] == 1
    _monday_books_friday(store)

    second = _build(store, W11_SUN)

    assert second["closed_trades"]["week"]["count"] == 1     # AAA alone
    assert second["holding_period"]["closed"] == 1
    assert second["exit_reasons"]["week"]["sales"] == 1
    assert second["closed_trades"]["since_start"]["count"] == 2
    # No value was recorded in week 11: the line says so, and dates its figure.
    nifty = _line(second, "You vs the Nifty")
    assert "since 5 Mar -4.0%" in nifty and "the last was on 6 Mar" in nifty
