"""PR-028: the whole book's fall from its highest value, and the limit on it.

Every figure is worked by hand in the test, never asked of the code under test.
The runs use SA-049's 27 Sep shape (AAA 1,000 x ₹100 and BBB 900 x ₹100, ₹8.1 L
cash: ₹10 L), whose shelf offers P1, P2 and P3.

- the measure: the card's example, half recovered, a fall of over twice the
  limit, a book that hovers at the limit; money in, out and in kind moves nothing;
- the rule: it never sells and never blocks a sale (random books, limit on against
  off); with the setting off the run is the run without the reading;
- the setting's odd values, a guest book, a reading that fails;
- the pipeline end to end, a same-day re-run, the scorecard.
"""
from __future__ import annotations

import json
import random
from datetime import date

import pytest

from backend.shared.schemas.portfolio import AdviceRecord, TransactionRecord
from core.config import settings
from core.portfolio import autopilot as ap
from core.portfolio import books, deployment, explain, plain_words
from core.portfolio import loss_limit as L
from core.portfolio import results as R
from core.portfolio.digest_text import render_digest_text
from tests.unit.test_deploy_idle_cash_sa049 import (  # noqa: F401  (_pinned: autouse)
    D, _buys, _h, _idea, _pinned, _pipeline_world, _prices, _regime, _run, _sep27, _store)

LAKH = 100_000.0
MARKS = {"AAA": 100.0, "BBB": 100.0}


@pytest.fixture(autouse=True)
def _off(_pinned, monkeypatch):
    monkeypatch.setattr(settings, "AUTOPILOT_LOSS_LIMIT_PCT", 0)


def P(day, lakh, capital=10.0, **kw):
    """A value point, in lakhs, taken at 17:00 IST."""
    return {"date": day, "total_equity": lakh * LAKH, "capital_in": capital * LAKH,
            "recorded_at": f"{day}T11:30:00+00:00", **kw}


def _walk(*points, txns=(), close_on=None, limit=10.0):
    return L.walk(points, txns, close_on, limit)


def _series(*lakhs, limit=10.0):
    """(fall in percent, stopped) of each day after the first."""
    days, unread = _walk(*(P(f"2026-02-{i + 1:02d}", x) for i, x in enumerate(lakhs)),
                         limit=limit)
    assert unread == []
    return [(round(d.fall * 100, 2), d.since is not None) for d in days[1:]]


def _write(store, *points):
    for p in points:
        store.append_value_point(p)


def _peak(store, lakh=11.2, day="2026-07-08", capital=10.0):
    """A recorded peak above today's ₹10 L."""
    _write(store, P("2026-07-01", 10.0, capital), P(day, lakh, capital))


def _arrival(symbol, qty, price, day="2026-02-02", at="2026-02-02T06:00:00+00:00"):
    """A holding added without cash: its ledger row moves none."""
    return TransactionRecord(
        txn_id=f"m-{symbol}-{day}", date=day, ts=at, user_id="u", symbol=symbol, side="BUY",
        qty=qty, price=price, value=qty * price, cash_before=0.0, cash_after=0.0,
        holding_qty_after=qty, realized_pnl=0.0, source="manual", verdict="", advice_ref="",
        triggers=[], note="")


# -- The measure ----------------------------------------------------------------------

def test_the_cards_example_stops_at_exactly_ten_percent():
    """₹11.0 L to ₹9.9 L is 10%, though 1 - 9.9/11 is 0.0999999... in floats.
    Half of the ₹1.1 L is back at ₹10.45 L; at ₹10.44 L it is not."""
    assert _series(11.0, 9.9) == [(10.0, True)]
    assert _series(11.0, 9.91) == [(9.91, False)]
    assert _series(11.0, 9.9, 10.44) == [(10.0, True), (5.09, True)]
    assert _series(11.0, 9.9, 10.45) == [(10.0, True), (5.0, False)]


def test_after_a_fall_of_over_twice_the_limit_both_conditions_hold():
    """₹10 L to ₹7 L: half is back at ₹8.5 L, still 15% down, so buying waits
    until the book is under 10% down."""
    assert _series(10.0, 7.0, 8.6, 9.0, 9.01) == [
        (30.0, True), (14.0, True), (10.0, True), (9.9, False)]


def test_a_fall_that_deepens_after_the_stop_is_halved_from_its_deepest():
    """₹10 L to ₹9 L stops it at 10%; it goes on to ₹8.4 L, 16% down. Half of
    that is back at ₹9.2 L, not at the ₹9.5 L that half of the first 10% asks."""
    assert _series(10.0, 9.0, 8.4, 9.1, 9.2) == [
        (10.0, True), (16.0, True), (9.0, True), (8.0, False)]


def test_a_second_stop_counts_its_own_fall():
    """12% down, half back at 6%; then 10% down again: it opens at 5%, not at
    6%, so a book that hovers at the limit does not switch each day."""
    assert _series(10.0, 8.8, 9.4, 9.0, 9.4, 9.5) == [
        (12.0, True), (6.0, False), (10.0, True), (6.0, True), (5.0, False)]


def test_a_new_high_ends_it_and_moves_the_peak():
    days, _ = _walk(P("2026-02-02", 10.0), P("2026-02-03", 11.0), P("2026-02-04", 9.0),
                    P("2026-02-05", 11.5), P("2026-02-06", 11.0))
    assert [d.since for d in days] == [None, None, date(2026, 2, 4), None, None]
    assert days[-1].peak_day == date(2026, 2, 5)


def test_after_a_new_high_the_old_fall_is_forgotten():
    """₹11.0 L to ₹9.9 L stops it; ₹11.5 L is a new high. ₹10.8 L is then 6.1%
    down: more than half of the old 10%, and no reason to stop."""
    assert _series(11.0, 9.9, 11.5, 10.8) == [(10.0, True), (0.0, False), (6.09, False)]


@pytest.mark.parametrize("limit, stopped", [(5.0, True), (8.0, True), (8.1, False)])
def test_the_limit_is_the_settings_own(limit, stopped):
    assert _series(10.0, 9.2, limit=limit) == [(8.0, stopped)]


def test_a_deposit_is_neither_a_rise_nor_a_fall():
    """₹10 L falls to ₹9.9 L on the day ₹90 L arrives: the book is ₹99.9 L and
    1% down. A tenth lost after that: 0.99 x 0.9 = 0.891, 10.9% down."""
    days, unread = _walk(P("2026-02-02", 10.0), P("2026-02-03", 99.9, 100.0),
                         P("2026-02-04", 89.91, 100.0))
    assert [round(d.fall * 100, 4) for d in days] == [0.0, 1.0, 10.9] and unread == []


def test_a_withdrawal_is_neither_a_rise_nor_a_fall():
    days, unread = _walk(P("2026-02-02", 10.0), P("2026-02-03", 4.9, 5.0),
                         P("2026-02-04", 0.0, 0.1), P("2026-02-05", 6.0, 6.1))
    # 5.0 out leaves 5.0, worth 4.9: (4.9 + 5.0) / 10 = 0.99. All of it out: no
    # move. Money into an empty book: no move.
    assert [round(d.fall * 100, 4) for d in days] == [0.0, 1.0, 1.0, 1.0] and unread == []


def test_a_holding_added_without_cash_counts_at_its_close():
    """1,000 shares that cost ₹50 and close at ₹150: capital_in rises ₹0.5 L,
    the book ₹1.5 L. Nothing rose. Then ₹11.5 L to ₹10.35 L is 10%."""
    days, unread = _walk(P("2026-02-01", 10.0), P("2026-02-02", 11.5, 10.5),
                         P("2026-02-03", 10.35, 10.5),
                         txns=[_arrival("KKK", 1000, 50.0)], close_on=lambda s, d: 150.0)
    assert [round(d.fall * 100, 4) for d in days] == [0.0, 0.0, 10.0] and unread == []


def test_money_that_cannot_be_valued_keeps_the_peak_and_is_named():
    """KKK has no close on the day it arrives: that step is no move, and the
    fall of 5% before it stands."""
    def no_close(symbol, on):
        raise LookupError(symbol)
    days, unread = _walk(P("2026-01-30", 10.0), P("2026-02-01", 9.5),
                         P("2026-02-02", 11.5, 10.5), P("2026-02-03", 10.925, 10.5),
                         txns=[_arrival("KKK", 1000, 50.0)], close_on=no_close)
    # 11.5 to 10.925 is 5% more: 0.95 x 0.95 = 0.9025.
    assert [round(d.fall * 100, 4) for d in days] == [0.0, 5.0, 5.0, 9.75]
    assert days[-1].peak_day == date(2026, 1, 30)
    assert [u["day"] for u in unread] == ["2026-02-02"] and "KKK" in unread[0]["why"]


def test_more_money_recorded_than_the_book_holds_is_no_move_and_is_named():
    """₹6 L is recorded as arriving and the book is ₹5 L: what it did cannot be
    told. No move, and named; the ₹0.5 L lost next is 10%."""
    days, unread = _walk(P("2026-02-02", 10.0), P("2026-02-03", 5.0, 16.0),
                         P("2026-02-04", 4.5, 16.0))
    assert [round(d.fall * 100, 4) for d in days] == [0.0, 0.0, 10.0]
    assert [u["day"] for u in unread] == ["2026-02-03"]


def test_a_point_that_is_not_a_number_is_left_out_with_its_money():
    """The ₹10 L that arrived at the unusable point is read at the next one, not
    taken for a gain of 100%."""
    bad = [{**P("2026-02-03", 0, 20.0), "total_equity": v}
           for v in (float("nan"), float("inf"), None, "x", True)]
    for point in [*bad, {**P("2026-02-03", 20.0), "capital_in": float("nan")}]:
        days, unread = _walk(P("2026-02-02", 10.0), point, P("2026-02-04", 19.8, 20.0))
        assert [round(d.fall * 100, 4) for d in days] == [0.0, 2.0], point
        assert unread == []


def test_it_starts_at_the_first_day_with_money():
    assert _walk() == ([], [])
    assert _walk(P("2026-02-02", 0.0, 0.0)) == ([], [])
    days, _ = _walk(P("2026-02-02", 0.0, 0.0), P("2026-02-03", 10.0), P("2026-02-04", 9.0))
    assert [round(d.fall, 6) for d in days] == [0.0, 0.1]


# -- The setting ----------------------------------------------------------------------

@pytest.mark.parametrize("raw, pct, wrong", [
    (0, 0.0, False), (0.0, 0.0, False), (None, 0.0, False), (False, 0.0, False),
    ("", 0.0, False), ([], 0.0, False), (10, 10.0, False), (7.5, 7.5, False),
    (1, 1.0, False), (99, 99.0, False), (True, 10.0, True), ("10%", 10.0, True),
    (0.1, 10.0, True), (-5, 10.0, True), (100, 10.0, True), (float("nan"), 10.0, True),
    ({"a": 1}, 10.0, True)])
def test_the_setting_is_read_without_ever_raising(monkeypatch, raw, pct, wrong):
    monkeypatch.setattr(settings, "AUTOPILOT_LOSS_LIMIT_PCT", raw)
    b = deployment.breadth("u")
    assert b.loss_limit_pct == pct and bool(b.loss_limit_error) == wrong


def test_a_portfolios_own_entry_wins_and_a_guest_follows_the_main_book(monkeypatch):
    main = settings.PORTFOLIO_DEFAULT_USER_ID
    monkeypatch.setattr(settings, "AUTOPILOT_LOSS_LIMIT_PCT", 12)
    monkeypatch.setattr(settings, "PORTFOLIO_OVERRIDES",
                        {main: {"loss_limit_pct": 8}, "off": {"loss_limit_pct": 0}})
    monkeypatch.setattr(books, "is_guest", lambda user: user == "guest")
    assert [deployment.breadth(u).loss_limit_pct for u in (main, "guest", "off", "other")] == \
        [8.0, 8.0, 0.0, 12.0]


def test_the_shipped_setting_is_off_for_every_portfolio():
    from backend.shared.config.settings.loader import cfg
    assert cfg("autopilot.loss_limit_pct", fallback=None) == 0
    assert not any("loss_limit_pct" in (own or {})
                   for own in (cfg("portfolio.overrides", fallback={}) or {}).values())


def test_a_mistyped_setting_is_an_error_in_the_log_and_the_sells_go_on(tmp_path, monkeypatch,
                                                                       caplog):
    monkeypatch.setattr(settings, "AUTOPILOT_LOSS_LIMIT_PCT", "10%")
    s, ideas = _sep27(tmp_path, monkeypatch)
    _peak(s)
    with caplog.at_level("ERROR"):
        txns, rec = _run(s, ideas, dict(MARKS), advice=[_exit_bbb()])
    assert [(t.side, t.symbol) for t in txns] == [("SELL", "BBB")]
    assert "loss_limit_pct is '10%', not a number from 1 to 99: 10% is used" in caplog.text


# -- One run --------------------------------------------------------------------------

def _advice(symbol, verdict, **kw):
    return AdviceRecord(date=D.isoformat(), user_id="u", symbol=symbol, verdict=verdict,
                        close=100.0, unrealised_pnl_pct=0.0, stop_pct=12.0,
                        rationale_hash=f"h{symbol}", **kw)


def _exit_bbb():
    return _advice("BBB", "EXIT")


def test_on_and_reached_nothing_opens_and_the_run_says_why(tmp_path, monkeypatch):
    """₹11.2 L on 8 Jul, ₹10 L now: 10.7% down (1.2 / 11.2)."""
    monkeypatch.setattr(settings, "AUTOPILOT_LOSS_LIMIT_PCT", 10)
    s, ideas = _sep27(tmp_path, monkeypatch)
    _peak(s)
    report = {}
    txns, rec = _run(s, ideas, dict(MARKS), report=report)
    why = "book 10.7% below its peak of 8 Jul: no new positions"
    assert txns == [] and rec["reasons"] == [why]
    assert (rec["bought"], rec["ideas"], rec["target_inr"], rec["regime"]) == \
        ([], [], 0.0, "NORMAL")
    row = report["loss_limit"]
    assert (row["on"], row["stops"], row["why"], row["since"], row["limit_pct"]) == \
        (True, True, why, D.isoformat(), 10.0)
    parts = explain.review_parts(rec, D.isoformat())
    assert plain_words.check_parts(parts) == ""
    assert parts["why"] == ("The portfolio has fallen too far below its highest value, so no new "
                            "stock was bought.")


def test_on_and_not_reached_it_buys_as_before(tmp_path, monkeypatch):
    """₹11.1 L to ₹10 L is 9.9%."""
    monkeypatch.setattr(settings, "AUTOPILOT_LOSS_LIMIT_PCT", 10)
    s, ideas = _sep27(tmp_path, monkeypatch)
    _peak(s, 11.1)
    txns, _ = _run(s, ideas, dict(MARKS))
    assert _buys(txns) == [("P1", 133.0, 500.0), ("P2", 266.0, 250.0)]


def test_off_it_records_what_ten_percent_would_have_done(tmp_path, monkeypatch):
    s, ideas = _sep27(tmp_path, monkeypatch)
    _peak(s)
    report = {}
    txns, _ = _run(s, ideas, dict(MARKS), report=report)
    assert [t.symbol for t in txns] == ["P1", "P2"]
    row = report["loss_limit"]
    assert (row["on"], row["stops"], row["fall_pct"], row["peak_day"], row["limit_pct"]) == \
        (False, True, 10.71, "2026-07-08", 10.0)
    assert row["why"] == ("book 10.7% below its peak of 8 Jul: a 10% limit would open no new "
                          "positions")


def test_the_reading_is_made_before_the_days_sells_and_changes_nothing(tmp_path, monkeypatch):
    """The equity read is the book before BBB is sold, at the closes given; the
    closes and the portfolio are left as they were."""
    s, _ = _sep27(tmp_path, monkeypatch)
    _peak(s)
    p, closes = s.load(), {"AAA": 100.0}
    before = p.model_dump()
    row = L.for_run(s, p, closes, D, deployment.breadth("u"),
                    taken_at="2026-07-13T11:00:00+00:00", close_on=lambda *a: 1 / 0)
    assert row["at_cost"] == ["BBB"] and row["fall_pct"] == 10.71
    assert closes == {"AAA": 100.0} and p.model_dump() == before


def test_a_crisis_keeps_its_own_reason(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "AUTOPILOT_LOSS_LIMIT_PCT", 10)
    _regime(monkeypatch, "MACRO_CRISIS")
    s, ideas = _sep27(tmp_path, monkeypatch)
    _peak(s)
    _, rec = _run(s, ideas, dict(MARKS))
    assert rec["reasons"] == ["market regime MACRO_CRISIS: no new positions, cash held on purpose"]


def test_a_reading_that_fails_with_the_limit_on_opens_nothing_and_still_sells(
        tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "AUTOPILOT_LOSS_LIMIT_PCT", 10)
    s, ideas = _sep27(tmp_path, monkeypatch)
    monkeypatch.setattr(L, "walk", lambda *a, **k: 1 / 0)
    report = {}
    txns, rec = _run(s, ideas, dict(MARKS), advice=[_exit_bbb()], report=report)
    assert [(t.side, t.symbol) for t in txns] == [("SELL", "BBB")]
    assert rec["reasons"] == ["the book's fall from its peak could not be read: no new positions"]
    assert report["loss_limit"]["error"].startswith("ZeroDivisionError")
    parts = explain.review_parts(rec, D.isoformat())
    assert plain_words.check_parts(parts) == "" and "could not work out" in parts["why"]


def test_a_book_value_that_is_not_a_number_is_a_failed_reading(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "AUTOPILOT_LOSS_LIMIT_PCT", 10)
    s, _ = _sep27(tmp_path, monkeypatch)
    row = L.for_run(s, s.load(), {"AAA": float("nan"), "BBB": 100.0}, D, deployment.breadth("u"),
                    taken_at="2026-07-13T11:00:00+00:00", close_on=lambda *a: 1.0)
    assert row["stops"] is True and row["why"] == L.UNREAD_WHY


def test_earlier_arrivals_are_priced_before_the_lock_and_never_under_it(tmp_path, monkeypatch):
    """KKK arrived on 2 Jul and rose from ₹50 to ₹150 before it was added. Its
    close is read once, outside the portfolio's lock."""
    from contextlib import contextmanager
    s, ideas = _sep27(tmp_path, monkeypatch)
    _write(s, P("2026-07-01", 10.0), P("2026-07-02", 11.5, 10.5), P("2026-07-08", 11.5, 10.5))
    s.append_transaction(_arrival("KKK", 1000, 50.0, "2026-07-02", "2026-07-02T06:00:00+00:00"))
    held, reads = [False], []
    real = s.locked

    @contextmanager
    def locked():
        with real():
            held[0] = True
            try:
                yield
            finally:
                held[0] = False

    def close(symbol, on):
        reads.append((symbol, on.isoformat(), held[0]))
        return 150.0
    monkeypatch.setattr(s, "locked", locked)
    monkeypatch.setattr(R, "stock_close_fn", lambda: close)
    p = s.load()
    p.capital_in = 10.5 * LAKH
    s.save(p)
    report = {}
    _run(s, ideas, dict(MARKS), report=report)
    assert reads == [("KKK", "2026-07-02", False)]
    # Flat at ₹11.5 L, then ₹10 L: 1.5 / 11.5 = 13.04%.
    assert report["loss_limit"]["fall_pct"] == 13.04 and report["loss_limit"]["unread"] == []


def test_a_holding_added_today_counts_at_todays_close(tmp_path, monkeypatch):
    """BBB arrived this morning: 900 shares that cost ₹50 and close at ₹100. The
    book was ₹9.1 L; it is ₹10 L with ₹0.9 L of money in, so nothing rose."""
    s, _ = _sep27(tmp_path, monkeypatch)
    _write(s, P("2026-07-08", 10.0, 9.55), P("2026-07-10", 9.1, 9.55))
    s.append_transaction(_arrival("BBB", 900, 50.0, D.isoformat(), "2026-07-13T05:00:00+00:00"))
    row = L.for_run(s, s.load(), dict(MARKS), D, deployment.breadth("u"),
                    taken_at="2026-07-13T11:00:00+00:00", close_on=lambda *a: 1 / 0)
    assert (row["fall_pct"], row["unread"]) == (9.0, [])


# -- It never sells and never blocks a sale -------------------------------------------

def _facts(txns):
    return [(t.side, t.symbol, t.qty, t.price, t.verdict, t.cash_after) for t in txns
            if t.verdict != "DEPLOY"]


def test_property_the_limit_changes_no_sale_and_no_switch(tmp_path, monkeypatch):
    """200 random books below their peak, each run twice on the same day with the
    same advice, limit off and on. Every sale, switch purchase and top-up is the
    same; with the limit on and reached nothing opens, and never a sale more."""
    seen = {"sells": 0, "switch_buys": 0, "stopped": 0, "held_back": 0, "open": 0}
    for seed in range(200):
        rng = random.Random(seed)
        holdings, marks = [], {}
        for i in range(rng.randint(1, 8)):
            cost = round(rng.uniform(100, 2000), 2)
            h = _h(f"H{i}", float(rng.randint(5, 300)), cost, f"s{i}")
            holdings.append(h)
            marks[h.symbol] = round(cost * rng.uniform(0.6, 1.3), 2)
        cash = round(rng.uniform(50_000, 2_000_000), 2)
        ideas = [_idea(f"C{k}", float(rng.randint(50, 900)), round(0.6 + k / 20, 2), f"t{k}")
                 for k in range(5)]
        _prices(monkeypatch, {i.symbol: round(i.entry_high / 1.04, 2) for i in ideas})
        advice = []
        for h in holdings:
            verdict = rng.choice(["HOLD", "HOLD", "EXIT", "TRIM", "SWITCH", "ADD"])
            advice.append(_advice(h.symbol, verdict, **(
                {"switch_candidate": rng.choice(ideas).symbol} if verdict == "SWITCH" else {})))
        equity = cash + sum(h.adj_qty * marks[h.symbol] for h in holdings)
        fall = rng.uniform(0.0, 0.25)
        runs = {}
        for name, limit in (("off", 0), ("on", 10)):
            monkeypatch.setattr(settings, "AUTOPILOT_LOSS_LIMIT_PCT", limit)
            s = _store(tmp_path / name, [h.model_copy() for h in holdings], cash, name=f"p{seed}")
            _write(s, P("2026-07-08", equity / (1 - fall) / LAKH))
            runs[name], _ = _run(s, ideas, dict(marks), advice=advice)
        assert _facts(runs["on"]) == _facts(runs["off"]), seed
        opened = {n: [t for t in txns if t.verdict == "DEPLOY"] for n, txns in runs.items()}
        if fall >= 0.10:
            seen["stopped"] += 1
            seen["held_back"] += bool(opened["off"])
            assert opened["on"] == [], seed
        else:
            assert _buys(opened["on"]) == _buys(opened["off"]), seed
            seen["open"] += bool(opened["on"])
        seen["sells"] += sum(t.side == "SELL" for t in runs["on"])
        seen["switch_buys"] += sum(t.side == "BUY" and t.verdict == "SWITCH" for t in runs["on"])
    assert seen["sells"] > 200 and seen["switch_buys"] > 20, seen
    assert seen["stopped"] > 80 and seen["held_back"] > 60 and seen["open"] > 40, seen


# -- The setting off: today's run ------------------------------------------------------

def _world(tmp_path, monkeypatch, day=D):
    monkeypatch.setattr(ap, "_today_ist", lambda: day)
    ideas = [_idea("P1", 500.0, 0.9, "pharma"), _idea("P2", 250.0, 0.8, "chemicals"),
             _idea("P3", 1000.0, 0.7, "capgoods")]
    store, _ = _pipeline_world(
        tmp_path, monkeypatch, [_h("AAA", 1000, 100.0, "it_sector"),
                                _h("BBB", 900, 100.0, "fmcg")], 810_000.0, ideas,
        {"AAA": 100.0, "BBB": 100.0, "P1": 500.0, "P2": 250.0, "P3": 1000.0})
    _peak(store)
    return store


def _files(store):
    """Every file the run wrote for the portfolio, less its clock readings."""
    out = {}
    for path in sorted(p for p in store._dir.rglob("*") if p.is_file()):
        if path.suffix == ".lock":
            continue
        text = path.read_text(encoding="utf-8")
        rows = ([json.loads(x) for x in text.splitlines() if x] if path.suffix == ".jsonl"
                else [json.loads(text)] if path.suffix == ".json" else [text])
        for row in rows:
            if isinstance(row, dict):
                # DATA-4: made_at a clock reading; advice_id new for every row written.
                for key in ("updated_at", "generated_at", "created_at", "ts", "computed_at",
                            "archived_at", "made_at", "advice_id"):
                    row.pop(key, None)
        out[str(path.relative_to(store._dir))] = rows
    return out


def test_off_the_run_is_the_run_without_the_reading(tmp_path, monkeypatch):
    """The whole pipeline three times: with the reading, with it failing and
    with it taken out. Portfolio, ledger, value history and advice are the same;
    the digest differs by its one key."""
    import core.portfolio.pipeline as pipeline
    found = {}
    for name in ("read", "failed", "removed"):
        with monkeypatch.context() as m:
            store = _world(tmp_path / name, m)
            if name == "failed":
                m.setattr(L, "walk", lambda *a, **k: 1 / 0)
            if name == "removed":
                m.setattr(L, "for_run", lambda *a, **k: None)
                m.setattr(L, "at_point", lambda *a, **k: None)
            assert pipeline.run_post_review_pipeline(D)["status"] == "completed"
            found[name] = _files(store)
    # The day's digest and its first draft, archived when the plain words came.
    digests = [k for k in found["read"] if "digests/" in k]
    assert f"digests/{D.isoformat()}.json" in digests
    row = found["read"][f"digests/{D.isoformat()}.json"][0]["loss_limit"]
    assert row["stops"] is True and row["on"] is False
    for key in digests:
        for saved in found["read"][key]:
            for part in (saved, *(v for v in saved.values() if isinstance(v, dict))):
                part.pop("loss_limit", None)
    assert found["read"] == found["removed"] == found["failed"]
    ledger = next(v for k, v in found["read"].items() if "transactions" in k)
    assert [t["symbol"] for t in ledger] == ["P1", "P2"]


# -- The pipeline, the digest and the scorecard ----------------------------------------

def test_a_book_the_autopilot_does_not_run_for_never_stops_the_pipeline(tmp_path, monkeypatch):
    """Its reading is made outside the autopilot. One that raises costs the digest
    its line, and the day's digest and value point are still written."""
    import core.portfolio.pipeline as pipeline
    store = _world(tmp_path, monkeypatch)
    p = store.load()
    p.autopilot = False
    store.save(p)
    monkeypatch.setattr(L, "at_point", lambda *a, **k: 1 / 0)
    assert pipeline.run_post_review_pipeline(D)["status"] == "completed"
    digest = store.load_latest_digest()
    assert digest["date"] == D.isoformat() and "loss_limit" not in digest
    assert store.load_value_history(limit=1)[0]["date"] == D.isoformat()


def test_the_digest_says_it_and_a_same_day_rerun_keeps_the_first_reading(tmp_path, monkeypatch):
    import core.portfolio.pipeline as pipeline
    monkeypatch.setattr(settings, "AUTOPILOT_LOSS_LIMIT_PCT", 10)
    store = _world(tmp_path, monkeypatch)
    pipeline.run_post_review_pipeline(D)
    first = store.load_latest_digest()["loss_limit"]
    text = ("Your portfolio is 10.7% below its highest value, of 8 Jul 2026. No new stock is "
            "bought until it has won back half of its 10.7% fall.")
    assert first["text"] == text and store.load_transactions() == []
    assert text in render_digest_text(store.load_latest_digest())
    assert plain_words.banned_in(text) == []
    monkeypatch.setattr(settings, "AUTOPILOT_LOSS_LIMIT_PCT", 0)
    pipeline.run_post_review_pipeline(D)
    assert store.load_latest_digest()["loss_limit"] == first


def test_a_book_the_autopilot_does_not_run_is_read_from_its_new_point(tmp_path, monkeypatch):
    import core.portfolio.pipeline as pipeline
    store = _world(tmp_path, monkeypatch)
    p = store.load()
    p.autopilot = False
    store.save(p)
    pipeline.run_post_review_pipeline(D)
    row = store.load_latest_digest()["loss_limit"]
    assert (row["date"], row["fall_pct"], row["on"]) == (D.isoformat(), 10.71, False)
    assert store.load_transactions() == []


def test_the_days_words():
    def text(*points, on=True, limit=10.0, **kw):
        days, unread = _walk(*points, limit=limit, **kw)
        row = L._row(days, unread, limit_pct=limit, on=on, at_cost=[])
        assert plain_words.banned_in(row["text"]) == []
        return row["why"], row["text"]
    top, down, back = P("2026-02-03", 10.0), P("2026-02-04", 8.8), P("2026-02-05", 9.3)
    assert text(top) == ("book at its peak", "Your portfolio is at its highest value so far, "
                                             "deposits and withdrawals aside.")
    assert text(top, back) == (
        "book 7.0% below its peak of 3 Feb",
        "Your portfolio is 7.0% below its highest value, of 3 Feb 2026. New stocks are held "
        "back from 10% below.")
    assert text(top, down, back) == (
        "book 7.0% below its peak of 3 Feb, after 12.0%: no new positions until half of that "
        "fall is recovered",
        "Your portfolio is 7.0% below its highest value, of 3 Feb 2026. No new stock is bought "
        "until it has won back half of its 12.0% fall.")
    assert text(top, back, on=False)[1].endswith(
        "A 10% limit, only recorded, would not have held back new stocks.")
    assert text(top, down, on=False)[1].endswith(
        "A 10% limit would have held back new stocks until it had won back half of its 12.0% "
        "fall; it is only recorded, and held nothing back.")
    # 30% down, then 14%: half is back, yet buying waits until it is under 10% down.
    deep, half_back = P("2026-02-04", 7.0), P("2026-02-05", 8.6)
    assert text(top, deep, half_back) == (
        "book 14.0% below its peak of 3 Feb, after 30.0%: no new positions until it is less than "
        "10% below",
        "Your portfolio is 14.0% below its highest value, of 3 Feb 2026. No new stock is bought "
        "until it is less than 10% below that value.")
    assert text(top, deep, on=False)[1].endswith(
        "A 10% limit would have held back new stocks until it was less than 10% below that "
        "value; it is only recorded, and held nothing back.")
    # Exactly twice the limit: half back is 10% down, and that is still at the limit.
    assert text(top, P("2026-02-04", 8.0))[1].endswith("until it is less than 10% below that value.")
    # A fall too small to show is never "0.0% below".
    assert text(top, P("2026-02-04", 9.996))[0] == "book less than 0.1% below its peak of 3 Feb"
    assert text(top, P("2026-02-04", 9.9999))[0] == "book at its peak"
    # 9.996% is under the limit and is never shown as 10.0%.
    assert text(top, P("2026-02-04", 9.0004))[0] == "book 9.9% below its peak of 3 Feb"


def _buy(symbol, day, value, verdict="DEPLOY"):
    return TransactionRecord(
        txn_id=f"{symbol}-{day}", date=day, ts=f"{day}T11:00:00+00:00", user_id="u",
        symbol=symbol, side="BUY", qty=1, price=value, value=value, cash_before=10 * LAKH,
        cash_after=10 * LAKH - value, holding_qty_after=1, realized_pnl=0.0, source="autopilot",
        verdict=verdict, advice_ref="", triggers=[], note="")


def test_the_scorecard_counts_the_days_and_the_purchases_since_the_start():
    points = [P("2026-07-01", 10.0), P("2026-07-02", 9.0), P("2026-07-03", 8.8),
              P("2026-07-06", 9.5)]
    txns = [_buy("OK1", "2026-07-01", 1.0), _buy("BAD", "2026-07-02", 1_20_000.0),
            _buy("BAD2", "2026-07-03", 80_000.0), _buy("SWI", "2026-07-03", 1.0, "SWITCH"),
            _buy("OK2", "2026-07-06", 1.0)]
    block = L.scorecard_block(points, txns, None, 0.0)
    assert (block["review_days"], block["days_stopped"], block["purchases"], block["bought"],
            block["purchases_inr"]) == (4, 2, 2, ["BAD", "BAD2"], 2_00_000.0)
    assert L.scorecard_text(block) == (
        "On 6 Jul your portfolio was 5.0% below its highest value (1 Jul), deposits and "
        "withdrawals aside. Its deepest fall so far: 12.0% (3 Jul). A 10% limit, only recorded, "
        "would have held back new stocks on 2 of 4 review days since the start. 2 purchases "
        "worth ₹2,00,000 fell on those days: BAD, BAD2.")
    on = L.scorecard_text(L.scorecard_block(points[:1], [], None, 10.0))
    assert on == ("On 1 Jul your portfolio was at its highest value so far, deposits and "
                  "withdrawals aside. The 10% limit is on; by its rule new stocks are held back "
                  "on none of 1 review day since the start.")
    assert L.scorecard_block([], [], None, 0.0) is None


def test_the_weekly_scorecard_carries_the_line_and_a_failure_costs_only_it(tmp_path, monkeypatch):
    monkeypatch.setattr("core.portfolio.executable.refresh", lambda *a, **k: [])
    lines = {}
    for name in ("read", "failed"):
        store = _store(tmp_path / name, [], cash=10 * LAKH)
        _write(store, P("2026-07-06", 11.2), P("2026-07-07", 10.0), P("2026-07-14", 5.0))
        if name == "failed":
            monkeypatch.setattr(L, "walk", lambda *a, **k: 1 / 0)
        row = R.weekly_scorecard("u", date(2026, 7, 12), store=store, close_on=lambda d: 1.0,
                                 today=date(2026, 7, 12))
        lines[name] = {x["label"]: x["text"] for x in row["lines"] if x["kind"] == "line"}
    text = lines["read"].pop("Below its highest value")
    # The week ends on 12 Jul: the 14th is not in it.
    assert text.startswith("On 7 Jul your portfolio was 10.7% below its highest value (6 Jul)")
    assert "on 1 of 2 review days since the start." in text
    assert lines["read"] == lines["failed"]
