"""PR-020: the record on one page.

The book here (Nifty 100 to 30 Nov 2026, 110 from 1 Dec; the day asked is Sun 13 Dec):

    day      equity   capital
    6 Nov    10000    10000    the first deposit
    13 Nov    9000    10000    fell before the period starts (16 Nov)
    20 Nov    9450    10000
    30 Nov    9900    10000
    4 Dec     8910    10000
    11 Dec   10890    10000

BBB was bought and sold at +30% before the period, AAA at -20% inside it, CCC is held.
Every money figure below is worked out by hand in the comments; the others are compared
with the weekly scorecard's row for the same last day, which the page must equal.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import core.intelligence.rl.nse_calendar as cal
import services.api.routes.portfolio_api as papi
from backend.shared.schemas.audit import AuditOutcome
from backend.shared.schemas.portfolio import Holding, TransactionRecord
from core.audit.ideas import conviction_line, idea_line
from core.portfolio import costs, record_page, results
from core.portfolio.store import PortfolioStore

TODAY = date(2026, 12, 13)
OWNER, MEMBER = "owner1", "member2"


@pytest.fixture(autouse=True)
def _no_holidays(monkeypatch):
    monkeypatch.setattr(cal, "_NSE_HOLIDAYS", frozenset())


def nifty(d: date) -> float:
    return 110.0 if d >= date(2026, 12, 1) else 100.0


def stock_close(symbol: str, on: date) -> float:
    return 120.0


_seq = [0]


def tx(day, symbol, side, qty, price, after, *, user=OWNER, source="autopilot", **kw):
    _seq[0] += 1
    return TransactionRecord(
        txn_id=f"t{_seq[0]}", date=day, ts=f"{day}T10:00:00+00:00", user_id=user,
        symbol=symbol, side=side, qty=qty, price=price, value=qty * price,
        cash_before=0.0, cash_after=0.0, holding_qty_after=after, source=source, **kw)


def sell(day, symbol, price, *, cost=100.0, qty=10, user=OWNER):
    return tx(day, symbol, "SELL", qty, price, 0.0, user=user, realized_pnl=(price - cost) * qty,
              cost_basis=cost, verdict="EXIT", triggers=["thesis_break"])


def ledger():
    return [tx("2026-11-03", "BBB", "BUY", 10, 100.0, 10),
            sell("2026-11-10", "BBB", 130.0),
            tx("2026-11-17", "AAA", "BUY", 10, 100.0, 10),
            sell("2026-11-25", "AAA", 80.0),
            tx("2026-12-01", "CCC", "BUY", 10, 100.0, 10, reason="Orders rose. More below.")]


def point(day, equity, capital=10000.0, market_value=6000.0):
    return {"date": day, "total_equity": equity, "capital_in": capital,
            "cash": equity - market_value, "market_value": market_value}


def points():
    return [point("2026-11-06", 10000.0, market_value=0.0), point("2026-11-13", 9000.0),
            point("2026-11-20", 9450.0), point("2026-11-30", 9900.0),
            point("2026-12-04", 8910.0), point("2026-12-11", 10890.0, market_value=8000.0)]


def grade(symbol, excess, *, lane="dive", verdict="BUY", conviction=0.8):
    return AuditOutcome(
        ref=f"2026-10-01|{symbol}|h", lane=lane, user_id=OWNER, symbol=symbol, verdict=verdict,
        conviction=conviction, issued_on="2026-10-01", horizon_td=30, graded_on="2026-11-13",
        entry_close=100.0, exit_close=100.0, return_pct=0.0, bench_entry=1.0, bench_exit=1.0,
        bench_pct=0.0, excess_pct=excess, correct=excess > 0,
        graded_at="2026-11-13T00:00:00+00:00")


def audit_rows():
    return [grade("AAA", 4.0), grade("BBB", -2.0, verdict="HOLD", conviction=0.4)]


def week_row(sunday, scorecards=()):
    """The weekly scorecard's row for the same ledger: what the page must equal."""
    return results.build_row(
        week=results.covered_week(sunday), txns=ledger(), points=points(),
        audit_rows=audit_rows(), close_on=nifty, holdings=1, stock_close_on=stock_close,
        executable_rows=[], conviction_scorecards=list(scorecards), loss_limit_pct=0.0,
        computed_at="2026-12-13T00:00:00+00:00")


def record(**over):
    kw = dict(txns=ledger(), points=points(), audit_rows=audit_rows(), scorecards=[],
              executable_rows=[], positions=[{"symbol": "CCC"}], close_on=nifty,
              stock_close_on=stock_close, today=TODAY, record_from=record_page.RECORD_FROM)
    kw.update(over)
    return record_page.build_record(**kw)


# -- every figure equals the scorecard's for the same dates -----------------------

def test_since_the_first_deposit_is_the_scorecards_figure():
    out = record()
    since = out["vs_nifty"]["since_first_deposit"]
    want = week_row(TODAY)["vs_nifty"]["since_start"]
    assert {k: since[k] for k in want} == want
    # 10000 became 10890: +8.9%. The same money in the Nifty: +10%.
    assert (since["portfolio_pct"], since["nifty_pct"], since["gap_points"]) == (8.9, 10.0, -1.1)
    assert since["n"] == 6


def test_the_period_starts_from_the_last_valuation_before_it_and_so_does_each_month():
    money = record()["vs_nifty"]
    # From 9000 on 13 Nov to 10890: +21%, against the Nifty's +10%.
    assert (money["period"]["from"], money["period"]["portfolio_pct"],
            money["period"]["nifty_pct"], money["period"]["n"]) == ("2026-11-13", 21.0, 10.0, 4)
    nov, dec = money["months"]
    assert (nov["month"], nov["from"], nov["to"]) == ("2026-11", "2026-11-16", "2026-11-30")
    assert (dec["month"], dec["from"], dec["to"]) == ("2026-12", "2026-12-01", "2026-12-11")
    # November 9000 -> 9900: +10%, the Nifty flat. December 9900 -> 10890: +10%, Nifty +10%.
    assert (nov["vs"]["portfolio_pct"], nov["vs"]["nifty_pct"], nov["vs"]["n"]) == (10.0, 0.0, 2)
    assert (dec["vs"]["portfolio_pct"], dec["vs"]["nifty_pct"], dec["vs"]["n"]) == (10.0, 10.0, 2)


def test_closed_trades_are_the_scorecards_by_reason_and_leave_out_earlier_ones():
    out = record()["closed_trades"]
    row = week_row(TODAY)
    assert out["all"]["all"] == row["closed_trades"]["since_start"]
    assert out["all"]["reasons"] == row["by_reason"]["since_start"]["reasons"]
    assert out["all"]["all"]["count"] == 2
    assert out["period"]["all"]["count"] == 1          # BBB closed on 10 Nov
    assert out["period"]["from"] == "2026-11-16"


def test_prices_that_could_be_had_ideas_and_the_fall_equal_the_scorecards():
    first_sunday = week_row(date(2026, 12, 6))          # carries the conviction check
    out = record(scorecards=[first_sunday])
    row = week_row(TODAY)
    executable = dict(out["executable"])
    assert executable.pop("line")
    assert executable == row["executable"]
    assert out["ideas"]["line"] == idea_line(row["idea_record"], 30)
    assert out["ideas"]["conviction"] == {
        "week_end": "2026-12-06",
        "line": conviction_line(first_sunday["conviction_check"])}
    fall = out["worst_fall"]["all"]
    assert (fall["fall_pct"], fall["day"]) == (row["loss_limit"]["deepest_pct"],
                                               row["loss_limit"]["deepest_day"])
    # The book 10000 -> 8910: 10.9% from the peak of 6 Nov.
    assert (fall["fall_pct"], fall["peak_day"], fall["day"]) == (10.9, "2026-11-06", "2026-12-04")
    # Within the period the peak is 9900 on 30 Nov: 9900 -> 8910 is 10%.
    period = out["worst_fall"]["period"]
    assert (period["fall_pct"], period["peak_day"], period["from"]) == (10.0, "2026-11-30",
                                                                        "2026-11-13")


def test_breadth_is_each_weeks_stored_one_and_then_the_last_valuation():
    out = record(scorecards=[week_row(date(2026, 11, 22))])
    assert [(b["date"], b["holdings"]) for b in out["breadth"]] == [
        ("2026-11-20", 1), ("2026-12-11", 1)]
    assert out["breadth"][-1]["invested_pct"] == pytest.approx(8000 / 10890 * 100, abs=0.01)


def test_costs_and_tax_are_the_cost_modules():
    out = record()
    txns = ledger()
    assert out["costs"] == results._rounded(costs.cost_summary(txns))
    assert out["tax_estimate"] == results._rounded(costs.tax_estimate(txns))


# -- little or missing data -------------------------------------------------------

def test_one_week_of_data_works_and_carries_what_the_screen_judges_by():
    out = record(txns=[tx("2026-12-01", "CCC", "BUY", 10, 100.0, 10)],
                 points=[point("2026-12-04", 10000.0)], audit_rows=[])
    assert out["min_n"] == 30 and out["too_few"] == "too few to judge"
    assert out["vs_nifty"]["period"]["n"] == 1
    assert out["closed_trades"]["all"]["all"]["count"] == 0
    assert out["worst_fall"]["all"] == {
        "available": False, "reason": "fewer than two valuations with money in them"}


def test_a_figure_that_cannot_be_worked_out_says_why():
    def down(day):
        raise LookupError(day)
    out = record(close_on=down)
    for block in (out["vs_nifty"]["since_first_deposit"], out["vs_nifty"]["period"]):
        assert block["available"] is False and block["reason"] == "no Nifty close for a needed day"
        assert "portfolio_pct" not in block
    assert out["vs_nifty"]["period"]["n"] == 4


def test_nothing_recorded_fills_in_nothing():
    out = record(txns=[], points=[], positions=[], audit_rows=None, record_from=None, cash=False)
    assert out["vs_nifty"]["since_first_deposit"] == {
        "available": False, "reason": "no valuation recorded yet", "n": 0}
    assert out["vs_nifty"]["months"] == [] and out["valued_to"] is None
    assert out["closed_trades"] is None and out["costs"] is None
    assert out["tax_estimate"] is None and out["executable"] is None and out["ideas"] is None
    assert out["cash_accounting"] is False and out["paper"] is True


def test_nothing_after_the_day_asked_is_counted():
    out = record(today=date(2026, 11, 22))
    assert out["valued_to"] == "2026-11-20"
    assert out["closed_trades"]["all"]["all"]["count"] == 1       # AAA sold on 25 Nov


# -- a position's first buy and its one line --------------------------------------

def test_a_top_up_keeps_the_first_buy_and_a_rebuy_after_a_sale_takes_the_new_one():
    first = tx("2026-11-02", "AAA", "BUY", 10, 100.0, 10)
    top_up = tx("2026-11-09", "AAA", "BUY", 5, 100.0, 15)
    assert record_page.opening_buys([top_up, first])["AAA"] is first
    again = tx("2026-12-01", "AAA", "BUY", 5, 90.0, 5)
    assert record_page.opening_buys([first, sell("2026-11-20", "AAA", 90.0), again]) == {
        "AAA": again}


def test_the_reason_is_the_cases_then_the_plain_words_then_the_ledgers():
    buy = tx("2026-12-01", "CCC", "BUY", 10, 100.0, 10, reason="Orders rose. More below.")
    case = SimpleNamespace(one_line="Order book at a high. The rest of the case.")
    plain = {"why": "It makes cables."}
    assert record_page.reason_line(case, plain, buy) == "Order book at a high."
    assert record_page.reason_line(None, plain, buy) == "It makes cables."
    assert record_page.reason_line(None, None, buy) == "Orders rose."
    for own in (None, tx("2026-12-01", "CCC", "BUY", 1, 1.0, 1, source="manual", reason="x")):
        assert record_page.reason_line(None, None, own) == "Your own holding."
    assert record_page.reason_line(None, None, tx("2026-12-01", "CCC", "BUY", 1, 1.0, 1)) \
        == record_page.NO_REASON


# -- the route: the caller's own book, read only ----------------------------------

def _client(tmp_path, monkeypatch, user_id):
    monkeypatch.setattr(papi.settings, "PORTFOLIO_DEFAULT_USER_ID", OWNER)
    monkeypatch.setattr(papi, "_store", lambda uid: PortfolioStore(uid, base_dir=str(tmp_path)))
    monkeypatch.setattr(papi, "_benchmark", lambda: SimpleNamespace(
        preload=lambda a, b: True, close_on=nifty))
    monkeypatch.setattr(papi, "_stock_closes", lambda: stock_close)
    monkeypatch.setattr(papi, "_marked_close",
                        lambda sym, session: SimpleNamespace(close=120.0, bar_date=session))
    monkeypatch.setattr(cal, "market_session",
                        lambda *a, **k: {"last_close_day": date(2026, 12, 11)})
    monkeypatch.setattr(results, "_today", lambda: TODAY)
    app = FastAPI()
    app.include_router(papi.router)
    app.dependency_overrides[papi.get_current_user] = lambda: {"user_id": user_id}
    return TestClient(app)


def _book(tmp_path, user_id, symbol, deposited):
    store = PortfolioStore(user_id, base_dir=str(tmp_path))
    store.append_transaction(tx("2026-12-01", symbol, "BUY", 10, 100.0, 10, user=user_id,
                                reason=f"{symbol} is held."))
    store.add_holding(Holding(symbol=symbol, sector="power", qty=10, avg_buy_price=100.0,
                              adj_avg_price=100.0, adj_qty=10, buy_date="2026-12-01"))
    p = store.load()
    p.cash_deployable = 1000.0
    store.save(p)
    for day in (deposited, "2026-12-11"):
        store.append_value_point(point(day, 10000.0))


def _files(tmp_path):
    return {str(p): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}


def test_the_route_gives_each_account_its_own_record_and_writes_nothing(tmp_path, monkeypatch):
    _book(tmp_path, OWNER, "MINE", "2026-11-06")
    _book(tmp_path, MEMBER, "THEIRS", "2026-11-20")
    before = _files(tmp_path)

    res = _client(tmp_path, monkeypatch, MEMBER).get("/portfolio/record")
    assert res.status_code == 200
    body = res.json()
    assert "MINE" not in res.text
    # A member's record starts at their own first deposit and has no idea grades.
    assert body["from"] == "2026-11-20" and body["ideas"] is None
    assert body["positions"] == [{
        "symbol": "THEIRS", "qty": 10.0, "bought_on": "2026-12-01", "pnl_pct": 20.0,
        "close_date": "2026-12-11", "reason": "THEIRS is held."}]

    res = _client(tmp_path, monkeypatch, OWNER).get("/portfolio/record")
    assert "THEIRS" not in res.text
    body = res.json()
    assert body["from"] == "2026-11-16" and body["ideas"] is not None
    assert [p["symbol"] for p in body["positions"]] == ["MINE"]

    assert _files(tmp_path) == before


def test_the_route_answers_a_new_account_with_an_empty_record(tmp_path, monkeypatch):
    res = _client(tmp_path, monkeypatch, "new3").get("/portfolio/record")
    assert res.status_code == 200
    body = res.json()
    assert body["positions"] == [] and body["vs_nifty"]["period"]["available"] is False


# -- the screen's browser test answers with a real record -------------------------

FIXTURE = Path(__file__).parents[1] / "frontend" / "fixtures" / "record_page.json"


def fixture_record():
    """What tests/frontend/fixtures/record_page.json was written from."""
    return record(
        scorecards=[week_row(date(2026, 11, 22)), week_row(date(2026, 12, 6))],
        positions=[{"symbol": "CCC", "qty": 10.0, "bought_on": "2026-12-01", "pnl_pct": 20.0,
                    "close_date": "2026-12-11", "reason": "Orders rose."}])


def _shape(value):
    if isinstance(value, dict):
        return {k: _shape(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_shape(value[0])] if value else []
    return "number" if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def test_the_screens_fixture_still_has_the_shape_the_server_sends():
    stored = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert _shape(stored) == _shape(json.loads(json.dumps(fixture_record())))
