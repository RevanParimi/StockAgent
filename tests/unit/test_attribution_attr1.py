"""ATTR-1: the attribution by stage (scripts/attribution.py).

Made-up markets whose answers are worked out here from the prices, never from
the report's own arithmetic. Sessions are business days from Monday 6 July
2026: the screen dated Friday session 4 runs on Saturday 11 July and enters at
the close of session 5. Every stock and index grows at a fixed rate a session,
so an h-session return is ((1 + rate) ** h - 1) * 100.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, time, timedelta, timezone

import pandas as pd
import pytest

from core.config import settings
from scripts import attribution as at

DAYS = [d.date() for d in pd.bdate_range("2026-07-06", periods=80)]
IST = timezone(timedelta(hours=5, minutes=30))
RUN = date(2026, 7, 11)                       # the Saturday after session 4

INDEX_RATES = {"NIFTY 50": 0.002, "NIFTY 100": 0.0025, "NIFTY 500": 0.0015,
               "NIFTY MIDCAP 150": 0.001, "NIFTY SMALLCAP 250": -0.001,
               "NIFTY MICROCAP 250": -0.002}
RATES = {"BIG": 0.003, "MID1": 0.001, "SML1": 0.0, "MIC1": -0.001, "MIC2": -0.002,
         "MIC3": 0.004, "MIC4": 0.002, "NEWIPO": 0.005}
CUT = ["MIC3", "MIC4", "SML1", "MID1"]        # rank order


@pytest.fixture(autouse=True)
def _floors(monkeypatch):
    for name, value in (("DISCOVERY_MIN_PRICE", 20.0), ("DISCOVERY_LIQUIDITY_FLOOR_CR", 5.0),
                        ("DISCOVERY_CIRCUIT_STREAK_MAX", 3)):
        monkeypatch.setattr(settings, name, value, raising=False)


def r(rate, h):
    return ((1 + rate) ** h - 1) * 100


def grow(rate, start=100.0):
    return [start * (1 + rate) ** i for i in range(len(DAYS))]


def _rows(symbol, closes):
    out, last = [], None
    for d, close in zip(DAYS, closes):
        out.append({"symbol": symbol, "series": "EQ", "date": d.isoformat(),
                    "prev_close": last if last is not None else close, "open": close,
                    "high": close * 1.01, "low": close * 0.99, "close": close,
                    "volume": 1000, "traded_value_cr": 10.0, "delivery_qty": 500,
                    "delivery_pct": 50.0})
        last = close
    return out


def _at(day: date, hh: int, mm: int = 0) -> str:
    """An IST time as the score history stores it: naive UTC."""
    return (datetime.combine(day, time(hh, mm), tzinfo=IST).astimezone(timezone.utc)
            .replace(tzinfo=None).isoformat())


def _market(root, *, prices=None, screens=((4, CUT),), dives=(), events=(), txns=(),
            values=(), actions=None, rejected=()):
    """prices {symbol: closes}; screens [(session, cut)]; dives [(symbol, IST time
    string, score)]; events [(symbol, event, IST datetime)]."""
    prices = prices or {s: grow(rate) for s, rate in RATES.items()}
    eod = root / settings.DISCOVERY_BHAVCOPY_DIR
    eod.mkdir(parents=True)
    frame = pd.DataFrame([row for s, c in prices.items() for row in _rows(s, c)])
    for d in DAYS:
        frame[frame["date"] == d.isoformat()].to_parquet(eod / f"{d.isoformat()}.parquet",
                                                         index=False)
    disc = root / settings.DISCOVERY_DATA_DIR
    (disc / "screens").mkdir(parents=True)
    (disc / "listing.json").write_text(json.dumps(
        {"securities": {s: {"series": "EQ", "isin": "INE000000001"} for s in prices}}))
    for i, cut in screens:
        (disc / "screens" / f"{DAYS[i].isoformat()}_screen.json").write_text(json.dumps(
            {"screen_date": DAYS[i].isoformat(),
             "candidates": [{"symbol": s, "close": 100.0, "composite": 0.9} for s in cut],
             "rejected": {sym: ["a guard"] for sym in rejected}}))
    if actions is not None:
        (disc / "corporate_actions.json").write_text(json.dumps(
            {"fetched_on": DAYS[-1].isoformat(), "from": DAYS[0].isoformat(),
             "to": DAYS[-1].isoformat(), "rows": actions}))
    with open(disc / "shelf_events.jsonl", "w") as fh:
        for sym, event, when in events:
            fh.write(json.dumps({"ts": when.astimezone(timezone.utc).isoformat(),
                                 "event": event, "symbol": sym, "detail": ""}) + "\n")
    db = root / settings.SCORE_DB_PATH
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE score_history (id INTEGER PRIMARY KEY AUTOINCREMENT, ticker TEXT,"
                " company_name TEXT, run_at TEXT, final_score REAL, verdict TEXT,"
                " agent_scores TEXT, investment_thesis TEXT, conviction_drivers TEXT,"
                " top_risks TEXT, report_json TEXT)")
    for sym, when, score in dives:
        con.execute("INSERT INTO score_history (ticker, company_name, run_at, final_score,"
                    " verdict, agent_scores, investment_thesis, conviction_drivers, top_risks,"
                    " report_json) VALUES (?, '', ?, ?, 'BUY', '{}', '', '[]', '[]', '{}')",
                    (sym, when, score))
    con.commit()
    con.close()
    book = root / settings.PORTFOLIO_DATA_DIR / settings.PORTFOLIO_DEFAULT_USER_ID
    book.mkdir(parents=True)
    (book / "transactions.jsonl").write_text("".join(json.dumps(t) + "\n" for t in txns))
    (book / "value_history.jsonl").write_text("".join(json.dumps(v) + "\n" for v in values))
    ix = root / "ix"
    ix.mkdir()
    for name, rate in INDEX_RATES.items():
        closes = {d.isoformat(): 1000.0 * (1 + rate) ** i for i, d in enumerate(DAYS)}
        (ix / f"close_{name.replace(' ', '_')}.json").write_text(json.dumps(closes))
    for name, members in (("NIFTY 100", ["BIG"]), ("NIFTY MIDCAP 150", ["MID1"]),
                          ("NIFTY SMALLCAP 250", ["SML1"])):
        (ix / f"members_{name.replace(' ', '_')}.json").write_text(json.dumps(members))
    return root


def _sat(hh, mm=0, day=RUN):
    return datetime.combine(day, time(hh, mm), tzinfo=IST)


STANDARD = dict(
    dives=[("MIC4", _at(RUN, 13), 0.62), ("SML1", _at(RUN, 13, 5), 0.50),
           ("NEWIPO", _at(RUN, 12, 40), 0.71)],
    events=[("MIC4", "added", _sat(14)), ("NEWIPO", "added", _sat(14, 1))])


def _report(root, **kw):
    return at.build_report(root, root / "ix", **kw)


def _row(report, h, i=4):
    s = next(s for s in report["screens"] if s["screen"] == DAYS[i].isoformat())
    return s, s["horizons"][h]


def mean(xs):
    return sum(xs) / len(xs)


# ---------------------------------------------------------------------------
# Stages 1 to 3 on one screen
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("h", [10, 30, 60])
def test_the_universe_against_the_nifty_and_its_size_matched_index(tmp_path, h):
    """MIC2, rejected by the screen's guards, is in the universe (not in the rest)."""
    report = _report(_market(tmp_path, rejected=["MIC2"], **STANDARD))
    _s, row = _row(report, h)
    stage = at._stage(row)
    universe = mean([r(x, h) for x in RATES.values()])
    # BIG is in the NIFTY 100, MID1 the midcap list, SML1 the smallcap list; the
    # five others in none, so each counts as the NIFTY MICROCAP 250.
    sized = (r(0.0025, h) + r(0.001, h) + r(-0.001, h) + 5 * r(-0.002, h)) / 8
    assert stage["universe_vs_nifty50"] == pytest.approx(universe - r(0.002, h), abs=0.011)
    assert stage["size_vs_nifty50"] == pytest.approx(sized - r(0.002, h), abs=0.011)
    assert stage["universe_vs_size_matched"] == pytest.approx(universe - sized, abs=0.011)
    assert stage["universe_vs_nifty500"] == pytest.approx(universe - r(0.0015, h), abs=0.011)
    assert row["groups"]["universe"]["shares"] == {"large": 1, "mid": 1, "small": 1,
                                                   "micro": 5}
    assert row["groups"]["rejected"]["n"] == 1 and row["groups"]["rest"]["n"] == 3


def test_the_screen_stage_is_the_cut_against_the_universe_and_the_rest(tmp_path):
    report = _report(_market(tmp_path, **STANDARD))
    _s, row = _row(report, 30)
    stage = at._stage(row)
    cut = mean([r(RATES[s], 30) for s in CUT])
    rest = mean([r(RATES[s], 30) for s in ("BIG", "MIC1", "MIC2", "NEWIPO")])
    universe = mean([r(x, 30) for x in RATES.values()])
    assert stage["cut_vs_universe"] == pytest.approx(cut - universe, abs=0.011)
    assert stage["cut_vs_rest"] == pytest.approx(cut - rest, abs=0.011)


def test_the_deep_dive_groups_are_told_apart(tmp_path):
    """Dived on the run's Saturday: MIC4 (shelved), SML1 (not shelved) and
    NEWIPO (shelved, not in the cut). Not dived: MIC3 and MID1. The cut's
    top 1 by rank is MIC3, since one stock of the cut was shelved."""
    report = _report(_market(tmp_path, **STANDARD))
    s, row = _row(report, 10)
    assert s["sizes"]["shelved"] == 1 and s["sizes"]["dived_not_shelved"] == 1
    assert s["sizes"]["not_dived"] == 2 and s["sizes"]["top_n"] == 1
    assert s["sizes"]["all_shelved"] == 2 and s["shelved_outside_cut"] == 1
    stage = at._stage(row)
    assert stage["shelved_vs_cut"] == pytest.approx(
        r(0.002, 10) - mean([r(RATES[x], 10) for x in CUT]), abs=0.011)
    assert stage["shelved_vs_top_n"] == pytest.approx(r(0.002, 10) - r(0.004, 10), abs=0.011)
    assert stage["shelved_vs_dived_not_shelved"] == pytest.approx(r(0.002, 10) - r(0.0, 10),
                                                                  abs=0.011)
    assert stage["shelved_vs_not_dived"] == pytest.approx(
        r(0.002, 10) - mean([r(0.004, 10), r(0.001, 10)]), abs=0.011)
    assert stage["all_shelved_vs_nifty50"] == pytest.approx(
        mean([r(0.002, 10), r(0.005, 10)]) - r(0.002, 10), abs=0.011)


def test_only_the_weekly_runs_analyses_count_as_dives(tmp_path):
    """MIC3 analysed on a weekday evening (the daily review) and on the
    Saturday morning before 12:25 is not dived; MID1 at 12:25 is."""
    dives = STANDARD["dives"] + [("MIC3", _at(date(2026, 7, 13), 17), 0.60),
                                 ("MIC3", _at(RUN, 11), 0.60), ("MID1", _at(RUN, 12, 25), 0.40)]
    report = _report(_market(tmp_path, dives=dives, events=STANDARD["events"]))
    s, row = _row(report, 10)
    assert s["sizes"]["not_dived"] == 1                          # MIC3 alone
    assert s["sizes"]["dived_not_shelved"] == 2                  # SML1 and MID1
    assert [d[0] for d in row["dives"]] == ["MIC4", "MID1", "NEWIPO", "SML1"]


def test_a_shelved_stock_the_history_lacks_is_neither_dived_nor_not_dived(tmp_path):
    """MID1 is shelved on the run's day with no analysis in the history: it is
    shelved, and not counted among the stocks the run did not dive."""
    events = STANDARD["events"] + [("MID1", "added", _sat(14, 2))]
    report = _report(_market(tmp_path, dives=STANDARD["dives"], events=events))
    s, _row10 = _row(report, 10)
    assert s["sizes"]["shelved"] == 2 and s["sizes"]["not_dived"] == 1     # MIC3 alone


def test_a_screen_run_before_the_score_history_has_no_dived_groups(tmp_path):
    """The history's first dive is on the second screen's Saturday: the first
    screen knows only what it shelved."""
    second = RUN + timedelta(days=7)
    root = _market(tmp_path, screens=((4, CUT), (9, CUT)),
                   dives=[("SML1", _at(second, 13), 0.50)],
                   events=[("MIC4", "added", _sat(14))])
    report = _report(root)
    first, row = _row(report, 10, 4)
    assert first["dives_known"] is False
    assert first["sizes"]["shelved"] == 1
    assert first["sizes"]["not_dived"] == 0 and first["sizes"]["dived_not_shelved"] == 0
    assert at._stage(row)["shelved_vs_not_dived"] is None
    later, _ = _row(report, 10, 9)
    assert later["dives_known"] is True and later["sizes"]["dived_not_shelved"] == 1


def test_a_bonus_is_not_a_fall_for_a_shelved_stock(tmp_path):
    """With NSE's list, MIC4's 1:1 bonus ex session 20 (100 to 55) is +10%
    across it (FIX-034's price view), not -45%."""
    prices = {s: grow(rate) for s, rate in RATES.items()}
    prices["MIC4"] = [100.0] * 20 + [55.0] * (len(DAYS) - 20)
    root = _market(tmp_path, prices=prices, **STANDARD,
                   actions=[{"symbol": "MIC4", "series": "EQ", "subject": "Bonus 1:1",
                             "exDate": DAYS[20].strftime("%d-%b-%Y")}])
    _s, row = _row(_report(root), 30)
    assert row["groups"]["shelved"]["mean"] == pytest.approx(10.0, abs=0.006)


# ---------------------------------------------------------------------------
# Stage 4: conviction bands, and pooling
# ---------------------------------------------------------------------------
def test_conviction_bands_take_their_lower_edge(tmp_path):
    """MIC3, dived twice that Saturday, is read at its later analysis (0.549)."""
    cut = ["MIC3", "MIC4", "SML1", "MID1", "BIG"]
    dives = [("MIC3", _at(RUN, 12, 30), 0.80), ("MIC3", _at(RUN, 13), 0.549),
             ("MIC4", _at(RUN, 13), 0.55),
             ("SML1", _at(RUN, 13), 0.6199), ("MID1", _at(RUN, 13), 0.62),
             ("BIG", _at(RUN, 13), 0.70)]
    report = _report(_market(tmp_path, screens=((4, cut),), dives=dives))
    bands = report["pooled"]["all screens"][10]["bands"]
    assert {k: v["own"]["n"] for k, v in bands.items()} == {
        "below 0.55": 1, "0.55-0.62": 2, "0.62-0.70": 1, "0.70 and above": 1}
    assert bands["0.70 and above"]["own"]["mean"] == pytest.approx(r(0.003, 10), abs=0.006)


def test_screens_pool_with_equal_weight_and_split_by_period(tmp_path):
    """Two screens a week apart, both runs after the split date given: each
    stage is the mean of the two screens' differences."""
    root = _market(tmp_path, screens=((4, CUT), (9, CUT)), **STANDARD)
    report = _report(root, split=RUN + timedelta(days=7))
    assert [s["period"] for s in report["screens"]] == ["before split", "from split"]
    both = report["pooled"]["all screens"][10]["stages"]["cut_vs_rest"]
    each = [at._stage(_row(report, 10, i)[1])["cut_vs_rest"] for i in (4, 9)]
    assert both["n"] == 2 and both["mean"] == pytest.approx(mean(each), abs=0.006)
    assert report["pooled"]["from split"][10]["screens"] == 1


# ---------------------------------------------------------------------------
# Stage 5: the book
# ---------------------------------------------------------------------------
def test_idle_cash_and_holdings_split_the_gap_to_the_nifty():
    """Rs 100 with Rs 40 in cash and flat holdings while the NIFTY 50 rises
    10%: the book trails by Rs 10, Rs 4 from the cash and Rs 6 from the
    holdings. Then Rs 50 arrives as cash on a flat day: a deposit, not a gain."""
    points = [{"date": "2026-09-01", "total_equity": 100.0, "cash": 40.0, "capital_in": 100.0},
              {"date": "2026-09-02", "total_equity": 100.0, "cash": 40.0, "capital_in": 100.0},
              {"date": "2026-09-03", "total_equity": 150.0, "cash": 90.0, "capital_in": 150.0}]
    nifty = {date(2026, 9, 1): 1000.0, date(2026, 9, 2): 1100.0, date(2026, 9, 3): 1100.0}
    b = at.book_vs_nifty(points, nifty.get, None, None)
    assert (b["gap_inr"], b["idle_cash_inr"], b["holdings_inr"]) == (-10, -4, -6)
    assert b["deposits_inr"] == 50 and b["pnl_inr"] == 0
    assert (b["gap_points"], b["idle_cash_points"], b["holdings_points"]) == (-10.0, -4.0, -6.0)


def test_an_idea_buy_is_read_against_the_ideas_entry_and_a_sale_against_holding_on(tmp_path):
    """MIC4, shelved on the run's Saturday, enters at session 5's close; the
    book buys it three sessions later at 2% over that day's close (and tops it
    up later, an ADD, which is not an idea buy). MIC3 is sold at 1% over
    session 20's close and rises 0.4% a session after."""
    prices = {s: grow(rate) for s, rate in RATES.items()}
    txns = [{"date": DAYS[8].isoformat(), "symbol": "MIC4", "side": "BUY",
             "source": "autopilot", "verdict": "DEPLOY", "price": prices["MIC4"][8] * 1.02},
            {"date": DAYS[20].isoformat(), "symbol": "MIC3", "side": "SELL",
             "source": "autopilot", "verdict": "SELL", "price": prices["MIC3"][20] * 1.01},
            {"date": DAYS[9].isoformat(), "symbol": "BIG", "side": "BUY", "source": "seed",
             "price": 100.0},
            {"date": DAYS[10].isoformat(), "symbol": "MIC4", "side": "BUY",
             "source": "autopilot", "verdict": "ADD", "price": prices["MIC4"][10]},
            {"date": DAYS[13].isoformat(), "symbol": "MID1", "side": "BUY",
             "source": "autopilot", "verdict": "SWITCH", "price": prices["MID1"][13]}]
    # MID1 shelved on a weekday evening (session 11): its entry is session 12.
    events = STANDARD["events"] + [
        ("MID1", "added", datetime.combine(DAYS[11], time(18), tzinfo=IST))]
    report = _report(_market(tmp_path, txns=txns, dives=STANDARD["dives"], events=events))
    trades = report["book"]["trades"]
    buy, weekday = trades["buys"]                              # the ADD is not an idea buy
    assert (weekday["symbol"], weekday["entry"], weekday["sessions_late"]) == (
        "MID1", DAYS[12].isoformat(), 1)
    assert buy["sessions_late"] == 3 and buy["entry"] == DAYS[5].isoformat()
    paid = ((1.002 ** 3) * 1.02 - 1) * 100
    assert buy["paid_over_entry_pct"] == pytest.approx(paid, abs=0.006)
    assert buy["vs_nifty50"] == pytest.approx(paid - r(0.002, 3), abs=0.006)
    (sale,) = trades["sales"]
    held = ((1.004 ** 10) / 1.01 - 1) * 100
    assert sale["after"][10]["held_on_pct"] == pytest.approx(held, abs=0.006)
    assert sale["after"][10]["vs_nifty50"] == pytest.approx(held - r(0.002, 10), abs=0.006)
    assert trades["counts"]["BUY seed"] == 1                     # read, never graded


# ---------------------------------------------------------------------------
# The report as a whole
# ---------------------------------------------------------------------------
def test_it_writes_nothing_and_states_its_limits(tmp_path):
    root = _market(tmp_path, **STANDARD)
    before = sorted((p, p.stat().st_mtime_ns) for p in tmp_path.rglob("*"))
    report = _report(root)
    text = at.render(report)
    assert sorted((p, p.stat().st_mtime_ns) for p in tmp_path.rglob("*")) == before
    for limit in at.LIMITS:
        assert limit in text
    assert "== PER SCREEN" in text and "== THE BOOK" in text


def test_a_missing_index_leaves_its_figures_blank_and_says_so(tmp_path):
    root = _market(tmp_path, **STANDARD)
    (root / "ix" / "close_NIFTY_MICROCAP_250.json").unlink()
    report = _report(root)
    _s, row = _row(report, 10)
    assert at._stage(row)["size_vs_nifty50"] is None
    assert at._stage(row)["universe_vs_nifty50"] is not None
    assert any("NIFTY MICROCAP 250" in n for n in report["notes"])
