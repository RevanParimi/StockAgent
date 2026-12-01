"""FLOOR-2 — the active share grows only on measured edge, in shadow.

Every expected figure is worked by hand in the test's docstring from the
fixture's own numbers, never asked of the code under test. The rule is the
one pre-registered in docs/planning/PI-2026-09/evidence/FLOOR-2-implementation.md:
40% to 80% of equity in stocks, steps of 10 points, read on the first review
of each month over the BUY dives (companies only) whose 30-session grade
matured in the last 60 sessions; down when fewer than 10 picks or the mean
trails the NIFTY 50 by more than 1.00 point; up when the mean and the median
lead both the NIFTY 50 and the size-matched index by more than 1.00 point.

The card's acceptance: tests on made-up markets, a leading active sleeve
grows, a trailing one shrinks, within limits; nothing is traded on it.
Independent invariant: a property test over random measures and targets.
"""
from __future__ import annotations

import random
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from backend.shared.schemas.audit import AuditOutcome
from core.config import settings
from core.intelligence.rl.nse_calendar import next_trading_day, trading_days_ago
from core.portfolio import active_share as A
from core.portfolio import autopilot as ap
from core.portfolio import results as R
from core.portfolio.store import PortfolioStore
from tests.unit.test_deploy_idle_cash_sa049 import (  # noqa: F401  (_pinned: autouse)
    D, TARGETS, _h, _pinned, _pipeline_world, _regime, _store)

FLOOR = 0.55                                  # the shelf's conviction floor in these tests
COMPANIES = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF", "GGG", "HHH", "III", "JJJ",
             "KKK", "LLL", "MMM", "NNN"] + [f"CO{i:02d}" for i in range(20)]
LISTING = {s: {"series": "EQ", "isin": f"INE{i:07d}01"} for i, s in enumerate(COMPANIES)}
LISTING.update({"LIQUIDBEES": {"series": "EQ", "isin": "INF0000001"},
                "NIFTYBEES": {"series": "EQ", "isin": "INF0000002"},
                "REITX": {"series": "RR", "isin": "INE9999901"}})
EQUITY = 10_000_000.0                         # ₹1 crore
CASH_FLOOR = 10_000.0


@pytest.fixture(autouse=True)
def _shadow_on(_pinned, monkeypatch):
    monkeypatch.setattr(settings, "PORTFOLIO_PARK_IDLE_CASH_IN_INDEX", True)
    monkeypatch.setattr(settings, "PORTFOLIO_PARK_MIN_TRADE_INR", 25_000.0)
    monkeypatch.setattr(settings, "PORTFOLIO_ACTIVE_SHARE_SHADOW", True)


def _dive(sym, excess, *, graded="2026-11-20", size=None, verdict="BUY", conviction=0.60,
          horizon=30, lane="dive", ref=None):
    """A graded dive as the auditor stores it; `size` is YARD-1's figure."""
    return SimpleNamespace(lane=lane, ref=ref or f"dive:2026-10-01|{sym}", symbol=sym,
                           verdict=verdict, conviction=conviction, horizon_td=horizon,
                           graded_on=graded, excess_pct=excess, size_excess_pct=size)


def _market(day, excesses, sizes=None):
    """One BUY dive a company, each graded three days before `day` (inside
    the window), with its excess over the NIFTY 50 and, when given, over the
    size-matched index."""
    graded = (day - timedelta(days=3)).isoformat()
    sizes = sizes if sizes is not None else [None] * len(excesses)
    return [_dive(COMPANIES[i], e, graded=graded, size=s, ref=f"dive:{graded}|{COMPANIES[i]}")
            for i, (e, s) in enumerate(zip(excesses, sizes))]


def _measure(day, excesses, sizes=None):
    return A.measure(_market(day, excesses, sizes), as_of=day, floor=FLOOR, listing=LISTING)


def _walk(days, market, previous=None):
    """The rule's rows over `days`, each day's measure from `market(day)`;
    a measure is asked only on a read day."""
    rows, targets = [], []
    for day in days:
        block = A.rule_for(day, previous, lambda d=day: market(d))
        previous = {"date": day.isoformat(), "rule": block}
        rows.append(previous)
        targets.append(block["target_pct"])
    return rows, targets


FIRST_REVIEWS = [date(2027, 1, 4), date(2027, 2, 1), date(2027, 3, 1), date(2027, 4, 1),
                 date(2027, 5, 3), date(2027, 6, 1)]


# ---------------------------------------------------------------------------
# The card's acceptance: a leading sleeve grows, a trailing one shrinks
# ---------------------------------------------------------------------------

def test_a_leading_sleeve_grows_a_step_a_month_up_to_the_ceiling():
    """12 picks each month: +2, +3, +4 against the NIFTY 50 four times each
    (mean +3.00, median +3.00) and +2 against the size-matched index each
    (mean and median +2.00): ahead of both by more than a point. Start 40 on
    2 Dec; 3 Dec and 31 Dec carry it; then 50, 60, 70 and 80 at the first
    reviews of January to April, and 80 (the ceiling) in May and June; 5 Jan
    carries 50."""
    leads = [2.0, 3.0, 4.0] * 4
    days = [date(2026, 12, 2), date(2026, 12, 3), date(2026, 12, 31), FIRST_REVIEWS[0],
            date(2027, 1, 5), *FIRST_REVIEWS[1:]]
    rows, targets = _walk(days, lambda d: _measure(d, leads, [2.0] * 12))
    assert targets == [40.0, 40.0, 40.0, 50.0, 50.0, 60.0, 70.0, 80.0, 80.0, 80.0]
    assert [r["rule"]["step"] for r in rows] == [
        "start", "carried", "carried", "up", "carried", "up", "up", "up", "up", "up"]
    assert rows[1]["rule"]["measure"] is None and rows[1]["rule"]["read_on"] == "2026-12-02"
    assert "already at the 80% ceiling" in rows[-1]["rule"]["why"]


def test_a_trailing_sleeve_shrinks_a_step_a_month_down_to_the_floor():
    """From 80% (read on 2 Nov): 12 picks at -1, -2, -3 and -4 three times
    each against the NIFTY 50 (mean -2.50, median -2.50), while ahead of the
    size-matched index by +3: trailing the NIFTY 50 steps down whatever the
    size index says (ATTR-1 R1). 70 on 1 Dec, then 60, 50, 40, 40."""
    trails = [-1.0, -2.0, -3.0, -4.0] * 3
    start = {"date": "2026-11-30", "rule": {"target_pct": 80.0, "read_on": "2026-11-02"}}
    rows, targets = _walk([date(2026, 12, 1), *FIRST_REVIEWS[:4]],
                          lambda d: _measure(d, trails, [3.0] * 12), previous=start)
    assert targets == [70.0, 60.0, 50.0, 40.0, 40.0]
    assert rows[0]["rule"]["measure"]["vs_nifty"] == {"n": 12, "mean": -2.5, "median": -2.5}
    assert rows[0]["rule"]["why"].startswith("the picks trailed the NIFTY 50 by 2.50 points")
    assert rows[-1]["rule"]["step"] == "down"
    assert "already at the 40% floor" in rows[-1]["rule"]["why"]


def test_ahead_of_the_nifty_on_size_alone_holds():
    """The size cycle (ATTR-1 R1): 12 picks +4.00 over the NIFTY 50 (mean and
    median) but only +0.50 over their size-matched index: hold at 50."""
    new, step, why = A.step(50.0, _measure(date(2027, 1, 4), [4.0] * 12, [0.5] * 12))
    assert (new, step) == (50.0, "hold")
    assert "over the size-matched index +0.50" in why


def test_without_the_size_matched_figure_the_share_cannot_grow():
    """12 picks +5.00 over the NIFTY 50: with no size-matched figure (before
    YARD-1), or with it on 11 of 12, hold at 40; with it on all 12 at +2.00,
    up to 50."""
    day = date(2027, 1, 4)
    assert A.step(40.0, _measure(day, [5.0] * 12))[:2] == (40.0, "hold")
    eleven = _measure(day, [5.0] * 12, [2.0] * 11 + [None])
    new, step, why = A.step(40.0, eleven)
    assert (new, step) == (40.0, "hold") and "measured for 11 of 12 picks" in why
    assert A.step(40.0, _measure(day, [5.0] * 12, [2.0] * 12))[:2] == (50.0, "up")


def test_too_few_picks_steps_down():
    """9 picks ahead of both by +5: fewer than 10, no measured edge: 60 -> 50.
    None at all at the floor: the step is down, the share stays 40."""
    day = date(2027, 1, 4)
    new, step, why = A.step(60.0, _measure(day, [5.0] * 9, [5.0] * 9))
    assert (new, step) == (50.0, "down") and why.startswith("9 picks graded in the window")
    new, step, why = A.step(40.0, _measure(day, []))
    assert (new, step) == (40.0, "down") and "already at the 40% floor" in why


@pytest.mark.parametrize("excesses, sizes, expected", [
    ([-1.0] * 12, None, (60.0, "hold")),                       # mean -1.00: not below -1.00
    ([-1.0] * 11 + [-1.048], None, (60.0, "hold")),            # mean -1.004 recorded as -1.00
    ([-1.0] * 11 + [-1.12], None, (50.0, "down")),             # mean -1.01
    ([1.0] * 12, [5.0] * 12, (60.0, "hold")),                  # +1.00 over the NIFTY 50: not above
    ([1.0] * 11 + [1.12], [1.0] * 11 + [1.12], (60.0, "hold")),   # mean +1.01, median +1.00
    ([1.01] * 12, [1.01] * 12, (70.0, "up")),                  # +1.01 on both, mean and median
    ([0.0] * 11 + [60.0], [5.0] * 12, (60.0, "hold")),         # one stock carries the mean (+5.00), median 0.00
    ([5.0] * 12, [0.0] * 11 + [60.0], (60.0, "hold")),         # the same on the size-matched side
], ids=["mean-1.00", "mean-1.004", "mean-1.01", "nifty+1.00", "median+1.00",
        "both+1.01", "one-stock-nifty", "one-stock-size"])
def test_the_dead_band_and_the_median(excesses, sizes, expected):
    """From 60%. Means by hand: 11 x -1 and -1.048 is -12.048 / 12 = -1.004;
    11 x -1 and -1.12 is -1.01; 11 x +1 and +1.12 is +1.01 with median +1.00;
    11 x 0 and +60 is +5.00 with median 0.00."""
    assert A.step(60.0, _measure(date(2027, 1, 4), excesses, sizes))[:2] == expected


# ---------------------------------------------------------------------------
# The picks and the window
# ---------------------------------------------------------------------------

def test_the_picks_are_buy_dives_at_the_floor_companies_only_in_the_window():
    """As of 2 Dec 2026. Kept: AAA (BUY 0.60, +4), BBB (STRONG BUY at the
    0.55 floor, +2) and HHH (graded the session after the window's edge,
    -3): mean (4 + 2 - 3) / 3 = +1.00, median +2.00. Left out and counted: a
    fund, a symbol NSE does not list, a REIT. Left out silently: under the
    floor, NEUTRAL, abstained, the 10-session grade, the shelf lane, graded on
    the window's edge, graded after the read day; AAA's second row (same
    dive, +100) is ignored: the first written wins. A grade that is not a
    number is left out and counted."""
    as_of = date(2026, 12, 2)
    edge = trading_days_ago(as_of, 60)
    after_edge = next_trading_day(edge).isoformat()
    rows = [
        _dive("AAA", 4.0),
        _dive("BBB", 2.0, verdict="STRONG BUY", conviction=0.55),
        _dive("CCC", 9.0, conviction=0.54),
        _dive("DDD", 9.0, verdict="NEUTRAL", conviction=0.70),
        _dive("EEE", 9.0, verdict="INSUFFICIENT DATA", conviction=0.70),
        _dive("LIQUIDBEES", 9.0),
        _dive("ZZZ", 9.0),
        _dive("REITX", 9.0),
        _dive("FFF", 9.0, horizon=10),
        _dive("GGG", 9.0, lane="shelf", ref="shelf:2026-10-01|GGG"),
        _dive("III", 9.0, graded=edge.isoformat()),
        _dive("HHH", -3.0, graded=after_edge),
        _dive("JJJ", 9.0, graded="2026-12-03"),
        _dive("AAA", 100.0),
        _dive("KKK", float("nan")),
    ]
    kept, left = A.picks(rows, as_of=as_of, floor=FLOOR, listing=LISTING)
    assert sorted(r.symbol for r in kept) == ["AAA", "BBB", "HHH"]
    assert left == {"fund": 1, "unknown": 1, "trust": 1, "no_figure": 1}
    m = A.measure(rows, as_of=as_of, floor=FLOOR, listing=LISTING)
    assert (m["picks"], m["vs_nifty"]["mean"], m["vs_nifty"]["median"]) == (3, 1.0, 2.0)
    assert m["after"] == edge.isoformat() and m["to"] == "2026-12-02"
    assert m["vs_size"] == {"n": 0, "mean": None, "median": None}


def test_the_index_fund_is_never_a_pick():
    """NIFTYBEES (an INF ISIN) rated BUY at 0.90 and +20: left out as a fund."""
    m = A.measure([_dive("NIFTYBEES", 20.0, conviction=0.9)], as_of=date(2026, 12, 2),
                  floor=FLOOR, listing=LISTING)
    assert (m["picks"], m["left_out"]) == (0, {"fund": 1})


def test_without_a_listing_the_window_is_not_read():
    with pytest.raises(A.Unmeasurable):
        A.measure([_dive("AAA", 4.0)], as_of=date(2026, 12, 2), floor=FLOOR, listing=None)


def test_a_size_figure_that_is_not_a_number_is_not_measured():
    assert [A.size_excess(SimpleNamespace(size_excess_pct=v))
            for v in (1.5, "2", None, "x", float("nan"), True)] == [1.5, 2.0, None, None,
                                                                    None, None]
    assert A.size_excess(SimpleNamespace()) is None      # a row before YARD-1


# ---------------------------------------------------------------------------
# When it reads
# ---------------------------------------------------------------------------

def test_it_reads_once_a_month_at_the_first_review():
    """A read on 4 Jan; 5 Jan and 29 Jan carry it without asking for a
    measure; no review in February; 1 Mar reads once and steps once (60,
    not 70)."""
    def market(d):
        asked.append(d)
        return _measure(d, [3.0] * 12, [3.0] * 12)
    asked: list[date] = []
    start = {"date": "2026-12-31", "rule": {"target_pct": 40.0, "read_on": "2026-12-02"}}
    _, targets = _walk([date(2027, 1, 4), date(2027, 1, 5), date(2027, 1, 29),
                        date(2027, 3, 1)], market, previous=start)
    assert targets == [50.0, 50.0, 50.0, 60.0]
    assert asked == [date(2027, 1, 4), date(2027, 3, 1)]


def test_read_due_and_the_latest_row_before_a_day():
    assert A.read_due(None, date(2026, 12, 2))
    assert A.read_due("garbage", date(2026, 12, 2))
    assert not A.read_due("2026-12-02", date(2026, 12, 31))
    assert A.read_due("2026-12-02", date(2027, 1, 1))
    assert not A.read_due("2027-01-04", date(2026, 12, 31))   # a re-run of an earlier day
    rows = [{"date": "2026-12-03", "rule": {}}, {"date": "2026-12-02", "rule": {}},
            {"date": "2026-12-05", "rule": {}}, {"date": "2026-12-04"}, "junk"]
    assert A.latest_before(rows, date(2026, 12, 5))["date"] == "2026-12-03"
    assert A.latest_before(rows, date(2026, 12, 2)) is None


@pytest.mark.parametrize("stored, carried", [(95.0, 80.0), (12.0, 40.0), ("x", 40.0),
                                             (None, 40.0), (float("inf"), 40.0)])
def test_a_stored_target_out_of_range_is_carried_within_limits(stored, carried):
    previous = {"date": "2026-12-02", "rule": {"target_pct": stored, "read_on": "2026-12-02"}}
    assert A.rule_for(date(2026, 12, 3), previous, lambda: 1 / 0)["target_pct"] == carried


# ---------------------------------------------------------------------------
# What the book would hold
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("regime, target, expected", [
    # ₹1 crore, ₹10,000 floor. Calm: stocks 40% = ₹40,00,000; the index the
    # rest above the floor, 1,00,00,000 - 10,000 - 40,00,000 = ₹59,90,000.
    ("RISK_ON", 40.0, (40.0, 4_000_000.0, 5_990_000.0, 10_000.0)),
    # RISK_OFF (50%): stocks 40 L; stocks and the index at most 50 L: index 10 L.
    ("RISK_OFF", 40.0, (40.0, 4_000_000.0, 1_000_000.0, 5_000_000.0)),
    # RISK_OFF with the rule at 60: stocks capped at the regime's 50 L, no index.
    ("RISK_OFF", 60.0, (50.0, 5_000_000.0, 0.0, 5_000_000.0)),
    # MACRO_CRISIS (none): all cash whatever the rule says.
    ("MACRO_CRISIS", 80.0, (0.0, 0.0, 0.0, 10_000_000.0)),
    # No regime recorded, or one with no share set: read as calm.
    (None, 50.0, (50.0, 5_000_000.0, 4_990_000.0, 10_000.0)),
    ("WEIRD", 40.0, (40.0, 4_000_000.0, 5_990_000.0, 10_000.0)),
])
def test_what_the_book_would_hold_in_each_regime(regime, target, expected):
    w = A.would_hold(target, regime=regime, shares=TARGETS, equity=EQUITY, floor=CASH_FLOOR)
    assert (w["stocks_pct"], w["stocks_inr"], w["index_inr"], w["cash_inr"]) == expected


# ---------------------------------------------------------------------------
# The day's row: written once, never traded on
# ---------------------------------------------------------------------------

def _parking_book(tmp_path, name="u"):
    """AAA and BBB worth ₹7,00,000 at ₹100, 1,160 units at ₹250 (₹2,90,000),
    ₹10,000 cash: equity ₹10,00,000."""
    from backend.shared.schemas.portfolio import Holding
    s = _store(tmp_path, [_h("AAA", 3500, 100.0, "it_sector"), _h("BBB", 3500, 100.0, "fmcg")],
               cash=10_000.0, name=name)
    p = s.load()
    p.parked = Holding(symbol="NIFTYBEES", sector="index", qty=1160, avg_buy_price=250.0,
                       adj_avg_price=250.0, adj_qty=1160, buy_date="2026-07-01")
    s.save(p)
    return s


MARKS = {"AAA": 100.0, "BBB": 100.0, "NIFTYBEES": 250.0}


def test_the_day_is_written_once_and_a_failed_read_waits_for_the_next_review(tmp_path):
    """No listing on 2 Dec: no row (a failure never steps). The same day with
    the listing: the start row, 40%, with its measure (12 picks at +2.00).
    A re-run of 2 Dec adds nothing. 3 Dec carries 40% without a read.
    The book: stocks ₹7,00,000 (70.0%), index ₹2,90,000 (29.0%), cash
    ₹10,000 (1.0%); at 40% in NORMAL: stocks ₹4,00,000, the index
    10,00,000 - 10,000 - 4,00,000 = ₹5,90,000, cash ₹10,000."""
    s = _parking_book(tmp_path)
    day = date(2026, 12, 2)
    audit = lambda: _market(day, [2.0] * 12)  # noqa: E731
    assert A.write_day(s, s.load(), dict(MARKS), day, audit_rows=audit,
                       listing=lambda: None) is None
    assert s.load_active_share() == []
    row = A.write_day(s, s.load(), dict(MARKS), day, audit_rows=audit, listing=lambda: LISTING)
    assert (row["rule"]["target_pct"], row["rule"]["step"]) == (40.0, "start")
    assert row["rule"]["measure"]["picks"] == 12
    assert row["current"] == {"regime": "NORMAL", "target_pct": 80.0}
    assert row["book"] == {"equity_inr": 1_000_000.0, "stocks_inr": 700_000.0,
                           "index_inr": 290_000.0, "cash_inr": 10_000.0, "stocks_pct": 70.0,
                           "index_pct": 29.0, "cash_pct": 1.0}
    assert row["would_hold"] == {"stocks_pct": 40.0, "stocks_inr": 400_000.0,
                                 "index_inr": 590_000.0, "cash_inr": 10_000.0}
    assert A.write_day(s, s.load(), dict(MARKS), day, audit_rows=lambda: 1 / 0,
                       listing=lambda: LISTING) is None          # a re-run reads nothing
    nxt = A.write_day(s, s.load(), dict(MARKS), date(2026, 12, 3), audit_rows=lambda: 1 / 0,
                      listing=lambda: LISTING)
    assert (nxt["rule"]["target_pct"], nxt["rule"]["step"]) == (40.0, "carried")
    assert [r["date"] for r in s.load_active_share()] == ["2026-12-02", "2026-12-03"]


def test_the_shipped_config_records_the_shadow():
    """The shadow ships on (it trades nothing); only a portfolio that parks
    its idle cash, the primary book, gets rows."""
    from backend.shared.config.settings.loader import cfg
    assert cfg("portfolio.active_share_shadow") is True


def test_the_store_keeps_the_first_row_of_a_day(tmp_path):
    """Two rows for 2 Dec: the first stays; a corrupt line is skipped; a row
    without a date is refused."""
    s = PortfolioStore(user_id="u", base_dir=str(tmp_path / "pf"))
    assert s.append_active_share_once({"date": "2026-12-02", "rule": {"target_pct": 40.0}})
    assert not s.append_active_share_once({"date": "2026-12-02", "rule": {"target_pct": 80.0}})
    assert not s.append_active_share_once({"rule": {"target_pct": 80.0}})
    with open(s._active_share_path(), "a", encoding="utf-8") as fh:
        fh.write("{not json\n")
    assert s.append_active_share_once({"date": "2026-12-03", "rule": {"target_pct": 40.0}})
    assert [(r["date"], r["rule"]["target_pct"]) for r in s.load_active_share()] == [
        ("2026-12-02", 40.0), ("2026-12-03", 40.0)]


@pytest.mark.parametrize("switch", ["shadow", "parking", "autopilot"])
def test_no_row_unless_the_portfolio_parks_and_the_shadow_is_on(tmp_path, monkeypatch, switch):
    s = _parking_book(tmp_path)
    if switch == "shadow":
        monkeypatch.setattr(settings, "PORTFOLIO_ACTIVE_SHARE_SHADOW", False)
    elif switch == "parking":
        monkeypatch.setattr(settings, "PORTFOLIO_PARK_IDLE_CASH_IN_INDEX", False)
    else:
        monkeypatch.setattr(settings, "AUTOPILOT_ENABLED", False)
    assert A.write_day(s, s.load(), dict(MARKS), date(2026, 12, 2),
                       audit_rows=lambda: [], listing=lambda: LISTING) is None
    assert s.load_active_share() == []


def _graded_store(base_dir, user, day, excesses):
    """Real auditor rows (the dive lane), graded three days before `day`."""
    from core.audit.store import AuditOutcomeStore
    store = AuditOutcomeStore(user_id=user, base_dir=base_dir)
    graded = (day - timedelta(days=3)).isoformat()
    for sym, e in zip(COMPANIES, excesses):
        store.append(AuditOutcome(
            ref=f"dive:2026-06-01|{sym}", lane="dive", user_id=user, symbol=sym,
            verdict="BUY", issued_on="2026-06-01", horizon_td=30, graded_on=graded,
            entry_close=100.0, exit_close=100.0 + e, return_pct=e, bench_entry=100.0,
            bench_exit=100.0, bench_pct=0.0, excess_pct=e, correct=None,
            graded_at="2026-07-10T00:00:00+00:00", conviction=0.6))


def test_the_pipeline_writes_one_row_and_trades_the_same_as_without_it(tmp_path, monkeypatch):
    """FLOOR-1's pipeline book (AAA and BBB 3,500 each at ₹100, ₹3,00,000
    cash, NIFTYBEES at ₹250) run twice: with the shadow on, one row from the
    auditor's real store (10 BUY dives at +2.00) and the book as the value
    point has it (stocks ₹7,00,000, index ₹2,90,000, cash ₹10,000); with it
    off, no row. The ledgers and the value points are the same."""
    import core.portfolio.pipeline as pipeline
    import services.data.fetchers.bhavcopy as bhav
    monkeypatch.setattr(ap, "_today_ist", lambda: D)
    monkeypatch.setattr(bhav, "load_listing", lambda: LISTING)
    outcomes = {}
    for mode in (True, False):
        monkeypatch.setattr(settings, "PORTFOLIO_ACTIVE_SHARE_SHADOW", mode)
        root = tmp_path / ("on" if mode else "off")
        store, _ = _pipeline_world(
            root, monkeypatch, [_h("AAA", 3500, 100.0, "it_sector"),
                                _h("BBB", 3500, 100.0, "fmcg")], 300_000.0, [],
            {"AAA": 100.0, "BBB": 100.0, "NIFTYBEES": 250.0})
        monkeypatch.setattr(settings, "PORTFOLIO_DEFAULT_USER_ID", "u")
        _graded_store(str(root / "pf"), "u", D, [2.0] * 10)
        assert pipeline.run_post_review_pipeline(D)["status"] == "completed"
        outcomes[mode] = (
            [(t.side, t.symbol, t.qty, t.price, t.verdict) for t in store.load_transactions()],
            [{k: v for k, v in p.items() if k != "recorded_at"}
             for p in store.load_value_history()],
            store.load_active_share())
    assert outcomes[True][0] == outcomes[False][0]
    assert outcomes[True][0] == [("BUY", "NIFTYBEES", 1160.0, 250.0, "PARK")]
    assert outcomes[True][1] == outcomes[False][1]
    assert outcomes[False][2] == []
    (row,) = outcomes[True][2]
    assert (row["date"], row["rule"]["step"], row["rule"]["target_pct"]) == \
        (D.isoformat(), "start", 40.0)
    assert (row["rule"]["measure"]["picks"], row["rule"]["measure"]["vs_nifty"]["mean"]) == \
        (10, 2.0)
    point = outcomes[True][1][-1]
    assert (row["book"]["stocks_inr"] + row["book"]["index_inr"], row["book"]["index_inr"],
            row["book"]["cash_inr"]) == (point["market_value"], point["parked"], point["cash"])


def test_a_failure_in_the_shadow_never_stops_the_run(tmp_path, monkeypatch):
    """The shadow raising: the run completes, the index is parked and the
    value point written as without it."""
    import core.portfolio.pipeline as pipeline
    monkeypatch.setattr(ap, "_today_ist", lambda: D)

    def boom(*a, **k):
        raise RuntimeError("shadow broke")
    monkeypatch.setattr(A, "write_day", boom)
    store, _ = _pipeline_world(
        tmp_path, monkeypatch, [_h("AAA", 3500, 100.0, "it_sector"),
                                _h("BBB", 3500, 100.0, "fmcg")], 300_000.0, [],
        {"AAA": 100.0, "BBB": 100.0, "NIFTYBEES": 250.0})
    assert pipeline.run_post_review_pipeline(D)["status"] == "completed"
    assert store.load_value_history()[-1]["parked"] == 290_000.0
    assert store.load_active_share() == []


# ---------------------------------------------------------------------------
# The weekly scorecard shows what the book would have held
# ---------------------------------------------------------------------------

def test_the_scorecard_shows_the_target_the_book_and_the_last_read(tmp_path):
    """Week of 7-13 Dec 2026: rows on 2 Dec (start, read: 12 picks, mean
    -1.25, median -0.80) and 7 and 9 Dec (carried). The block is 9 Dec's,
    two rows this week, its last read 2 Dec's. The line, by hand:
    stocks 81%, index 19%; at 40%, ₹40.0 L in stocks and ₹59.9 L in the
    index."""
    book = {"equity_inr": 10_000_000.0, "stocks_inr": 8_120_000.0, "index_inr": 1_870_000.0,
            "cash_inr": 10_000.0, "stocks_pct": 81.2, "index_pct": 18.7, "cash_pct": 0.1}
    would = {"stocks_pct": 40.0, "stocks_inr": 4_000_000.0, "index_inr": 5_990_000.0,
             "cash_inr": 10_000.0}
    measure = {"after": "2026-09-02", "to": "2026-12-02", "horizon_td": 30, "picks": 12,
               "left_out": {}, "vs_nifty": {"n": 12, "mean": -1.25, "median": -0.8},
               "vs_size": {"n": 0, "mean": None, "median": None}}

    def row(day, read):
        return {"date": day, "current": {"regime": "RISK_ON", "target_pct": 80.0},
                "book": book, "would_hold": would,
                "rule": {"target_pct": 40.0, "step": "start" if read else "carried",
                         "read": read, "read_on": "2026-12-02",
                         "why": "the rule starts at the 40% floor",
                         "measure": measure if read else None}}
    rows = [row("2026-12-02", True), row("2026-12-07", False), row("2026-12-09", False)]
    week = R.week_of(date(2026, 12, 9))
    out = R.build_row(week=week, txns=[], points=[], audit_rows=[], close_on=lambda d: 100.0,
                      holdings=None, active_share_rows=rows)
    block = out["active_share"]
    assert (block["date"], block["rows_this_week"], block["last_read"]["date"]) == \
        ("2026-12-09", 2, "2026-12-02")
    line = next(x["text"] for x in out["lines"] if x.get("label") == "Active share (shadow)")
    assert line == (
        "In shadow, nothing traded: the rule's target is 40% of the money in stocks (9 Dec). "
        "The book holds 81% in stocks and 19% in the index; at the target, ₹40.0 L would be "
        "in stocks and ₹59.9 L in the index. Last read 2 Dec: 12 graded picks, -1.25 points "
        "against the NIFTY 50 on average (median -0.80); the size-matched index not measured "
        "yet; step start.")
    quiet = R.build_row(week=R.week_of(date(2026, 11, 25)), txns=[], points=[], audit_rows=[],
                        close_on=lambda d: 100.0, holdings=None, active_share_rows=rows)
    assert "active_share" not in quiet
    assert not any(x.get("label") == "Active share (shadow)" for x in quiet["lines"])


def test_the_weekly_scorecard_reads_the_stored_rows(tmp_path, monkeypatch):
    """`weekly_scorecard` passes the user's stored rows to the row."""
    s = PortfolioStore(user_id="u", base_dir=str(tmp_path / "pf"))
    seen = {}

    def fake_build_row(**kw):
        seen["rows"] = kw.get("active_share_rows")
        return {"week": kw["week"].key, "lines": []}
    s.append_active_share_once({"date": "2026-12-02", "rule": {"target_pct": 40.0}})
    monkeypatch.setattr(R, "build_row", fake_build_row)
    monkeypatch.setattr("core.portfolio.executable.refresh", lambda *a, **k: [])
    R.weekly_scorecard("u", date(2026, 12, 9), store=s, close_on=lambda d: 100.0,
                       today=date(2026, 12, 9), stock_close_on=lambda *a: 100.0,
                       stock_quote_on=lambda *a: None, corp_actions=lambda sym: None,
                       stock_series_on=lambda *a: [], panel_on=lambda *a: None)
    assert seen["rows"] == [{"date": "2026-12-02", "rule": {"target_pct": 40.0}}]


# ---------------------------------------------------------------------------
# Invariant: random measures and targets
# ---------------------------------------------------------------------------

def test_random_reads_keep_every_limit():
    """500 random reads from random stored targets: the target stays within
    40 and 80; it moves by at most one step of 10; up only with 10 or more
    picks ahead of both yardsticks by more than 1.00 on the mean and the
    median, every pick sized; down only with fewer than 10 picks or a mean
    below -1.00 against the NIFTY 50; and every branch is reached."""
    rng = random.Random(20261201)
    seen = set()
    for _ in range(500):
        n = rng.choice([0, 3, 9, 10, 12, 25])
        excesses = [round(rng.uniform(-6, 6), 2) for _ in range(n)]
        sizes = [round(rng.uniform(-4, 6), 2) if rng.random() > 0.05 else None
                 for _ in range(n)] if rng.random() > 0.2 else None
        m = _measure(date(2027, 1, 4), excesses, sizes)
        prev = rng.choice([40.0, 50.0, 60.0, 70.0, 80.0, 35.0, 85.0])
        new, verdict, _why = A.step(prev, m)
        held = min(80.0, max(40.0, prev))
        assert 40.0 <= new <= 80.0 and abs(new - held) <= 10.0
        nifty, size = m["vs_nifty"], m["vs_size"]
        if new > held:
            assert verdict == "up" and n >= 10 and size["n"] == n
            assert min(nifty["mean"], nifty["median"], size["mean"], size["median"]) > 1.0
        if new < held:
            assert verdict == "down" and (n < 10 or nifty["mean"] < -1.0)
        if verdict == "hold":
            assert new == held and n >= 10 and nifty["mean"] >= -1.0
        seen.add((verdict, new == held))
    assert {("up", False), ("down", False), ("hold", True), ("down", True)} <= seen
