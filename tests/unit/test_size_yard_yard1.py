"""YARD-1: each idea and holding against the index of companies its size, beside
the NIFTY 50 (core/audit/size_yard.py). Made-up markets only: NSE's index lists
and closes, the listing and the prices are fakes; every expected figure is
worked out by hand in the test, not by the module's own arithmetic.

The invariants (REVIEW.md): the size leg reads the same two sessions as the
row's NIFTY 50 leg (checked against the dates the NIFTY 50 reader was really
asked for, not against the module's helper); each session's own close, never
another day's; written once, the outcome lines never rewritten; a fund never
sized; a failure never touches the NIFTY 50 grades.
"""
from __future__ import annotations

import json
import math
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

import core.intelligence.rl.nse_calendar as cal
from backend.shared.schemas.audit import AuditOutcome
from backend.shared.schemas.discovery import DeepDiveResult
from core.audit import benchmark as B
from core.audit import idea_lanes as L
from core.audit import size_yard as Y
from core.audit.outcomes import grade_advice_lane, grade_due, grade_shelf_lane
from core.audit.report import build_report, render_section
from core.audit.store import AuditOutcomeStore, SizeGradeStore
from core.config import settings
from core.discovery.dive_record import DiveRecord
from core.portfolio import active_share as AS
from core.portfolio import results as R
from core.portfolio.corp_actions import ActionRecord
from core.portfolio.executable import PanelBar

ROOT = Path(__file__).resolve().parents[2]
SAT = date(2026, 3, 7)
FRI, MON, TUE = date(2026, 3, 6), date(2026, 3, 9), date(2026, 3, 10)
FAR = date(2027, 6, 30)

LISTING = {
    "AAA": {"isin": "INE000A01011", "series": "EQ"},     # large
    "BBB": {"isin": "INE000B01011", "series": "EQ"},     # mid
    "SSS": {"isin": "INE000S01011", "series": "EQ"},     # small
    "MMM": {"isin": "INE000M01011", "series": "EQ"},     # micro: in no list
    "LIQUIDX": {"isin": "INF000X01011", "series": "EQ"},  # a fund
    "REITX": {"isin": "INE000R01011", "series": "RR"},    # a trust
}


@pytest.fixture(autouse=True)
def _on(monkeypatch, tmp_path):
    """No holidays (weekdays are the sessions); the size pass switched on."""
    monkeypatch.setattr(cal, "_NSE_HOLIDAYS", frozenset())
    monkeypatch.setattr(settings, "AUDIT_SIZE_YARD_ENABLED", True)
    monkeypatch.setattr(settings, "AUDIT_SIZE_YARD_DIR", str(tmp_path / "yard"))
    monkeypatch.setattr(settings, "DISCOVERY_MIN_CONVICTION", 0.55)


def weekdays(start: date, count: int) -> list[date]:
    out, d = [], start
    while len(out) < count:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def weekday_after(day: date, n: int) -> date:
    d, k = day, 0
    while k < n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            k += 1
    return d


class Lists:
    """NSE's `listEquityStocksByIndex`: the index's own row, then its members
    padded with fillers to the index's full size."""

    SIZES = {"NIFTY 100": 100, "NIFTY MIDCAP 150": 150, "NIFTY SMALLCAP 250": 250}

    def __init__(self, own=None, short: str | None = None, fail: bool = False):
        self.own = own or {"NIFTY 100": ["AAA"], "NIFTY MIDCAP 150": ["BBB"],
                           "NIFTY SMALLCAP 250": ["SSS"]}
        self.short, self.fail = short, fail
        self.calls: list[str] = []

    def __call__(self, name):
        self.calls.append(name)
        if self.fail:
            raise ConnectionError("NSE down")
        size = 50 if name == self.short else self.SIZES[name]
        tag = name.split()[-1]
        members = list(self.own.get(name, []))
        members += [f"F{tag}X{i}" for i in range(size - len(members))]
        return {"data": [{"symbol": name}] + [{"symbol": s} for s in members]}


class Feed:
    """NSE's historical index data: rows newest first, NSE's own field names,
    only for the sessions given; one stray row before the span (never cached)."""

    def __init__(self, series: dict[str, dict[date, float]], fail: bool = False):
        self.series, self.fail = series, fail
        self.calls: list[tuple[str, date, date]] = []

    def __call__(self, name, start, end):
        self.calls.append((name, start, end))
        if self.fail:
            raise ConnectionError("NSE down")
        rows = [{"EOD_TIMESTAMP": d.strftime("%d-%b-%Y").upper(), "EOD_CLOSE_INDEX_VAL": v,
                 "EOD_INDEX_NAME": name.replace(" ", "")}
                for d, v in sorted(self.series.get(name, {}).items()) if start <= d <= end]
        stray = start - timedelta(days=1)
        rows.append({"EOD_TIMESTAMP": stray.strftime("%d-%b-%Y").upper(),
                     "EOD_CLOSE_INDEX_VAL": 1.0})
        return rows[::-1]


def flat(start: date, count: int, first: float, rest: float) -> dict[date, float]:
    days = weekdays(start, count)
    return {d: (first if i == 0 else rest) for i, d in enumerate(days)}


def outcome(ref, lane, symbol, *, issued, graded, ret, excess=0.0, horizon=30, verdict="",
            conviction=None, entry_on="", triggers=()):
    return AuditOutcome(
        ref=ref, lane=lane, user_id=settings.PORTFOLIO_DEFAULT_USER_ID, symbol=symbol,
        verdict=verdict, triggers=list(triggers), issued_on=issued.isoformat(),
        horizon_td=horizon, graded_on=graded.isoformat(), entry_close=100.0,
        exit_close=100.0 + ret, return_pct=ret, bench_entry=1000.0, bench_exit=1000.0,
        bench_pct=ret - excess, excess_pct=excess, correct=None,
        graded_at="2026-06-01T00:00:00+00:00", conviction=conviction, entry_on=entry_on)


@pytest.fixture
def store(tmp_path):
    return AuditOutcomeStore(user_id=settings.PORTFOLIO_DEFAULT_USER_ID,
                             base_dir=str(tmp_path / "pf"))


def size_rows(store) -> list[dict]:
    path = store.path.parent / "size_grades.jsonl"
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def run(store, on=FAR, *, lists=None, feed=None, listing=LISTING):
    return Y.grade_size(on, store=store, listing=listing, fetch_members=lists or Lists(),
                        fetch_closes=feed, pause=0)


# ---------------------------------------------------------------------------
# The shipped setting and the buckets
# ---------------------------------------------------------------------------

def test_the_shipped_config_turns_it_on():
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))["audit"]
    assert cfg["size_yard_enabled"] is True
    assert cfg["size_yard_dir"] == "data/market_cache/size_yard"


def test_the_bucket_is_the_first_list_holding_the_stock():
    lists = {"NIFTY 100": ["AAA", "BOTH"], "NIFTY MIDCAP 150": ["BBB", "BOTH"],
             "NIFTY SMALLCAP 250": ["SSS"]}
    assert Y.bucket_of("AAA", lists) == "large"
    assert Y.bucket_of("BOTH", lists) == "large"          # the NIFTY 100 wins
    assert Y.bucket_of(" bbb ", lists) == "mid"
    assert Y.bucket_of("SSS", lists) == "small"
    assert Y.bucket_of("MMM", lists) == "micro"           # in no list
    assert Y.SIZE_INDEX == {"large": "NIFTY 100", "mid": "NIFTY MIDCAP 150",
                            "small": "NIFTY SMALLCAP 250", "micro": "NIFTY MICROCAP 250"}


# ---------------------------------------------------------------------------
# The same two sessions as the NIFTY 50 leg
# ---------------------------------------------------------------------------

class Bench:
    """The NIFTY 50 at 1000 on Friday 6 Mar, 1050 after; records each date asked."""

    def __init__(self):
        self.asked: list[date] = []

    def close_on(self, d):
        self.asked.append(d)
        return 1000.0 if d <= FRI else 1050.0


class Panel:
    def __init__(self, bars, days):
        self.bars, self.days = bars, set(days)

    def __call__(self, symbol, day):
        if day not in self.days:
            return PanelBar(None, None, False)
        hit = self.bars.get((symbol, day))
        return PanelBar(*hit, True) if hit else PanelBar(None, None, True)


def test_a_dive_is_sized_over_the_same_two_sessions_as_its_nifty_leg(tmp_path, store):
    """A dive on Saturday 7 Mar enters at Monday's open (100) and closes at 110
    at every horizon: +10%. Its NIFTY 50 leg runs from Friday's close; the
    NIFTY 100 (AAA is large) is 2,000 on Friday 6 Mar and 2,040 after: +2%.
    Against its size: 10 - 2 = +8 points; against the NIFTY 50: 10 - 5 = +5."""
    disc = tmp_path / "disc"
    disc.mkdir()
    DiveRecord(str(disc)).append_run([DeepDiveResult(
        symbol="AAA", sector="generic", graph="generic", conviction=0.7, verdict="BUY",
        thesis="t", entry_low=97.0, entry_high=102.0, invalidation_level=88.0, close=100.0,
        composite=0.6, dive_date=SAT.isoformat(), data_gate="actionable")], on=SAT)
    days = weekdays(FRI, 220)
    bench = Bench()
    L.grade_idea_lanes(FAR, settings.PORTFOLIO_DEFAULT_USER_ID, store=store, bench=bench,
                       discovery_dir=str(disc),
                       panel=Panel({("AAA", d): (100.0, 110.0) for d in days}, days),
                       corp_actions=lambda s: ActionRecord(covers_from="2020-01-01", rows=1))
    feed = Feed({"NIFTY 100": flat(FRI, 220, 2000.0, 2040.0)})
    summary = run(store, feed=feed)
    graded = [r for r in store.load_all() if r.lane == "dive"]
    assert len(graded) == len(L.idea_horizons()) == summary["sized"]
    for r in graded:
        assert r.return_pct == pytest.approx(10.0) and r.excess_pct == pytest.approx(5.0)
        assert r.size_index == "NIFTY 100"
        assert r.size_pct == pytest.approx(2.0)
        assert r.size_excess_pct == pytest.approx(8.0)
    for s in size_rows(store):
        # The dates the NIFTY 50 reader was asked for are the size leg's sessions.
        assert date.fromisoformat(s["start_on"]) == FRI and FRI in bench.asked
        assert date.fromisoformat(s["end_on"]) in bench.asked
        assert s["end_on"] == weekday_after(SAT, s["horizon_td"]).isoformat()
        assert (s["index_entry"], s["index_exit"]) == (2000.0, 2040.0)
        assert s["bucket"] == "large" and s["members_as_of"] == FAR.isoformat()


def _no_change(symbol):
    """NSE's list for a stock with no bonus, split or other change."""
    return ActionRecord(covers_from="2020-01-01", rows=1)


def test_shelf_and_advice_rows_start_at_their_days_close_as_the_nifty_leg_does(
        tmp_path, store, monkeypatch):
    """The real NIFTY 50 reader, with its download replaced by a recorder: a
    shelf idea added on Saturday 7 Mar reads Friday's close (walked back), the
    advice of Monday 9 Mar reads Monday's. The size leg reads the same days.
    MMM is micro: the MICROCAP 250 from 4,000 (Fri) / 4,100 (Mon) to 4,200 at
    each horizon: +5.0% and +2.4390%. MMM 50 -> 54: +8%. BBB 50 -> 55: +10%;
    the MIDCAP 150 from 3,000 (Mon) to 3,300: +10%, so 0 points."""
    asked: list[date] = []

    def nifty(ticker, d):
        asked.append(d)
        return 1000.0

    monkeypatch.setattr(B, "_fetch_index_close", nifty)
    shelf = tmp_path / "shelf.json"
    shelf.write_text(json.dumps({"ideas": [{"added": SAT.isoformat(), "symbol": "MMM",
                                            "close_at_add": 50.0, "conviction": 0.7}]}))
    uid = settings.PORTFOLIO_DEFAULT_USER_ID
    base = str(tmp_path / "pf")
    (Path(base) / uid).mkdir(parents=True, exist_ok=True)
    (Path(base) / uid / "advice_ledger.jsonl").write_text(json.dumps(
        {"date": MON.isoformat(), "symbol": "BBB", "close": 50.0, "verdict": "HOLD",
         "rationale_hash": "h"}) + "\n")
    prices = {"MMM": 54.0, "BBB": 55.0}
    grade_shelf_lane(FAR, uid, store=store, bench=B.BenchmarkSeries(),
                     price_fn=lambda s, d: prices[s], shelf_path=str(shelf),
                     corp_actions=_no_change)
    grade_advice_lane(FAR, uid, store=store, bench=B.BenchmarkSeries(),
                      price_fn=lambda s, d: prices[s], base_dir=base,
                      corp_actions=_no_change)
    micro = flat(FRI, 220, 4000.0, 4200.0)
    micro[MON] = 4100.0
    mid = flat(MON, 220, 3000.0, 4000.0)
    for h in (10, 30, 60):
        mid[weekday_after(MON, h)] = 3300.0
    feed = Feed({"NIFTY MICROCAP 250": micro, "NIFTY MIDCAP 150": mid})
    run(store, feed=feed)
    rows = {(r.lane, r.horizon_td): r for r in store.load_all()}
    assert {lane for lane, _h in rows} == {"shelf", "advice"}
    for (lane, h), r in rows.items():
        s = next(x for x in size_rows(store) if (x["lane"], x["horizon_td"]) == (lane, h))
        assert date.fromisoformat(s["start_on"]) in asked
        assert date.fromisoformat(s["end_on"]) in asked
        if lane == "shelf":
            assert s["start_on"] == FRI.isoformat()         # Saturday walked back
            assert r.size_index == "NIFTY MICROCAP 250"
            assert r.return_pct == pytest.approx(8.0)
            assert r.size_pct == pytest.approx(5.0)
            assert r.size_excess_pct == pytest.approx(3.0)
        else:
            assert s["start_on"] == MON.isoformat()
            assert r.size_index == "NIFTY MIDCAP 150"
            assert r.size_pct == pytest.approx(10.0)
            assert r.size_excess_pct == pytest.approx(0.0)


def test_the_figure_worked_by_hand():
    """A shelf idea up 3% while the MICROCAP 250 fell from 2,000 to 1,900 (-5%):
    +8 points against its size."""
    row = outcome("shelf:2026-03-06|MMM", "shelf", "MMM", issued=FRI, graded=TUE, ret=3.0)
    got = Y.size_grade(row, bucket="micro", series={"2026-03-06": 2000.0, "2026-03-10": 1900.0},
                       members_as_of="2026-03-10")
    assert got["index"] == "NIFTY MICROCAP 250"
    assert got["index_pct"] == pytest.approx(-5.0)
    assert got["size_excess_pct"] == pytest.approx(8.0)
    assert (got["start_on"], got["end_on"]) == ("2026-03-06", "2026-03-10")


# ---------------------------------------------------------------------------
# Companies only; each session's own close
# ---------------------------------------------------------------------------

def test_funds_trusts_and_unknown_symbols_are_never_sized(store):
    for sym in ("LIQUIDX", "REITX", "NOTLISTED"):
        store.append(outcome(f"shelf:2026-03-06|{sym}", "shelf", sym, issued=FRI,
                             graded=TUE, ret=1.0))
    lists, feed = Lists(), Feed({})
    summary = run(store, lists=lists, feed=feed)
    assert summary["not_company"] == 3 and summary["sized"] == 0
    assert size_rows(store) == [] and lists.calls == [] and feed.calls == []


def test_a_missing_close_waits_and_never_takes_another_days_close(store):
    """The MICROCAP 250's Tuesday close is not published yet; Monday's is.
    The row waits. The next night Tuesday's close is there: it is used."""
    store.append(outcome("shelf:2026-03-06|MMM", "shelf", "MMM", issued=FRI, graded=TUE,
                         ret=3.0))
    feed = Feed({"NIFTY MICROCAP 250": {FRI: 2000.0, MON: 1950.0}})
    first = run(store, on=TUE, feed=feed)
    assert first["pending"] == 1 and first["sized"] == 0 and size_rows(store) == []
    feed.series["NIFTY MICROCAP 250"][TUE] = 1900.0
    second = run(store, on=TUE, feed=feed)
    assert second["sized"] == 1
    (s,) = size_rows(store)
    assert (s["index_entry"], s["index_exit"]) == (2000.0, 1900.0)
    assert s["size_excess_pct"] == pytest.approx(8.0)
    cache = json.loads((Path(settings.AUDIT_SIZE_YARD_DIR) / "closes.json").read_text())
    stray = (FRI - timedelta(days=1)).isoformat()
    assert stray not in cache["NIFTY MICROCAP 250"]       # outside the span asked
    assert set(cache["NIFTY MICROCAP 250"]) == {"2026-03-06", "2026-03-09", "2026-03-10"}


def test_a_missing_entry_close_waits_too(store):
    """The SMALLCAP 250 has Tuesday's close but not Friday's: no figure, never
    one read from another day."""
    store.append(outcome("shelf:2026-03-06|SSS", "shelf", "SSS", issued=FRI, graded=TUE,
                         ret=3.0))
    feed = Feed({"NIFTY SMALLCAP 250": {MON: 1000.0, TUE: 1000.0}})
    assert run(store, on=TUE, feed=feed)["pending"] == 1
    assert size_rows(store) == []


def test_written_once_from_the_cache_and_the_outcome_lines_never_rewritten(store):
    store.append(outcome("shelf:2026-03-06|AAA", "shelf", "AAA", issued=FRI, graded=TUE,
                         ret=1.0))
    store.append(outcome("shelf:2026-03-06|AAA", "shelf", "AAA", issued=FRI, graded=TUE,
                         ret=9.0))                            # a duplicate: the first counts
    before = store.path.read_bytes()
    feed = Feed({"NIFTY 100": {FRI: 1000.0, TUE: 1010.0}})
    lists = Lists()
    assert run(store, lists=lists, feed=feed)["sized"] == 1
    calls = len(feed.calls)
    again = run(store, lists=lists, feed=feed)
    assert again["sized"] == 0 and again["already"] == 1
    assert len(feed.calls) == calls and lists.calls == list(Lists.SIZES)   # read once
    assert store.path.read_bytes() == before
    (s,) = size_rows(store)
    assert s["return_pct"] == 1.0 and s["size_excess_pct"] == pytest.approx(0.0)
    assert [r.size_excess_pct for r in store.load_all()] == [0.0, 0.0]


def test_a_row_graded_after_the_night_or_in_another_lane_is_not_sized(store):
    store.append(outcome("shelf:2026-03-06|AAA", "shelf", "AAA", issued=FRI, graded=TUE,
                         ret=1.0))
    store.append(outcome("alert:x|AAA", "alert", "AAA", issued=FRI, graded=TUE, ret=1.0))
    store.append(outcome("switch:2026-03-06|AAA|BBB", "switch", "AAA", issued=FRI,
                         graded=TUE, ret=1.0))
    feed = Feed({"NIFTY 100": {FRI: 1000.0, TUE: 1010.0}})
    assert run(store, on=MON, feed=feed) == {**Y._summary()}      # Tuesday's grade waits
    assert run(store, on=TUE, feed=feed)["sized"] == 1
    assert [s["lane"] for s in size_rows(store)] == ["shelf"]


# ---------------------------------------------------------------------------
# NSE's lists and closes
# ---------------------------------------------------------------------------

def test_the_lists_are_read_once_a_week_and_a_partial_answer_is_never_stored(tmp_path):
    folder = str(tmp_path / "y")
    lists = Lists()
    first = Y.members(TUE, folder=folder, fetch=lists)
    assert first["fetched_on"] == TUE.isoformat() and len(lists.calls) == 3
    assert "AAA" in first["lists"]["NIFTY 100"] and "NIFTY 100" not in first["lists"]["NIFTY 100"]
    assert Y.members(TUE + timedelta(days=6), folder=folder, fetch=lists) == first
    assert len(lists.calls) == 3
    short = Lists(own={"NIFTY 100": ["NEWBIG"]}, short="NIFTY MIDCAP 150")
    assert Y.members(TUE + timedelta(days=7), folder=folder, fetch=short) == first
    stored = json.loads((tmp_path / "y" / "members.json").read_text())
    assert stored == first                                 # the whole cached lists stand
    fresh = Y.members(TUE + timedelta(days=7), folder=folder,
                      fetch=Lists(own={"NIFTY 100": ["NEWBIG"]}))
    assert "NEWBIG" in fresh["lists"]["NIFTY 100"] and "AAA" not in fresh["lists"]["NIFTY 100"]


def test_without_lists_nothing_is_sized_and_the_row_waits(store):
    store.append(outcome("shelf:2026-03-06|AAA", "shelf", "AAA", issued=FRI, graded=TUE,
                         ret=1.0))
    feed = Feed({"NIFTY 100": {FRI: 1000.0, TUE: 1010.0}})
    summary = run(store, lists=Lists(fail=True), feed=feed)
    assert summary["pending"] == 1 and summary["no_lists"] and summary["sized"] == 0
    assert feed.calls == [] and size_rows(store) == []
    assert run(store, listing={}, feed=feed)["no_listing"]     # no NSE listing: waits too


def test_a_failed_close_read_stops_the_nights_reads(store):
    """Two indices needed; the first call fails: no second call, both rows wait;
    the next night both are sized."""
    store.append(outcome("shelf:2026-03-06|AAA", "shelf", "AAA", issued=FRI, graded=TUE,
                         ret=1.0))
    store.append(outcome("shelf:2026-03-06|SSS", "shelf", "SSS", issued=FRI, graded=TUE,
                         ret=1.0))
    bad = Feed({}, fail=True)
    summary = run(store, feed=bad)
    assert summary["pending"] == 2 and len(bad.calls) == 1
    good = Feed({"NIFTY 100": {FRI: 1000.0, TUE: 1010.0},
                 "NIFTY SMALLCAP 250": {FRI: 500.0, TUE: 490.0}})
    assert run(store, feed=good)["sized"] == 2
    got = {s["symbol"]: s["size_excess_pct"] for s in size_rows(store)}
    assert got == {"AAA": pytest.approx(0.0), "SSS": pytest.approx(3.0)}


def test_far_apart_sessions_are_read_a_month_a_call():
    """A call covers at most 30 calendar days from its first missing session:
    2 Mar to 31 Mar is 29 days (one call); 1 Apr is the 30th (the next)."""
    days = [date(2026, 3, 2), date(2026, 3, 20), date(2026, 3, 31), date(2026, 4, 1),
            date(2026, 6, 1)]
    assert Y._spans(days) == [(date(2026, 3, 2), date(2026, 3, 31)),
                              (date(2026, 4, 1), date(2026, 4, 1)),
                              (date(2026, 6, 1), date(2026, 6, 1))]


# ---------------------------------------------------------------------------
# The store: joined on load, never written into the outcome line
# ---------------------------------------------------------------------------

def test_the_outcome_line_never_carries_the_size_fields(store):
    row = outcome("2026-03-06|AAA|h", "advice", "AAA", issued=FRI, graded=TUE, ret=1.0)
    store.append(row.model_copy(update={"size_index": "NIFTY 100", "size_pct": 1.0,
                                        "size_excess_pct": 0.0}))
    (line,) = store.path.read_text(encoding="utf-8").splitlines()
    keys = set(json.loads(line))
    assert not keys & {"size_index", "size_pct", "size_excess_pct"}
    assert not keys & {"graph", "reference_close", "entry_on", "basis", "composite"}


def test_only_good_lines_of_the_same_lane_are_joined_the_first_of_a_key(store):
    store.append(outcome("shelf:a|AAA", "shelf", "AAA", issued=FRI, graded=TUE, ret=1.0))
    store.append(outcome("shelf:b|BBB", "shelf", "BBB", issued=FRI, graded=TUE, ret=1.0))
    store.append(outcome("shelf:c|SSS", "shelf", "SSS", issued=FRI, graded=TUE, ret=1.0))
    sizes = SizeGradeStore(store.path.parent)
    sizes.append({"ref": "shelf:a|AAA", "horizon_td": 30, "lane": "shelf", "index": "NIFTY 100",
                  "index_pct": 1.0, "size_excess_pct": 0.5})
    sizes.append({"ref": "shelf:a|AAA", "horizon_td": 30, "lane": "shelf", "index": "NIFTY 100",
                  "index_pct": 9.0, "size_excess_pct": 9.0})           # later: ignored
    sizes.append({"ref": "shelf:b|BBB", "horizon_td": 30, "lane": "advice",
                  "index": "NIFTY MIDCAP 150", "index_pct": 1.0, "size_excess_pct": 1.0})
    with open(sizes.path, "a", encoding="utf-8") as fh:
        fh.write("not json\n")
        fh.write(json.dumps({"ref": "shelf:c|SSS", "horizon_td": 30, "lane": "shelf",
                             "index_pct": "1.0", "size_excess_pct": 1.0}) + "\n")
        fh.write('{"ref": "shelf:c|SSS", "horizon_td": 30, "lane": "shelf", '
                 '"index_pct": NaN, "size_excess_pct": 1.0}\n')
    got = {r.ref: (r.size_index, r.size_pct, r.size_excess_pct) for r in store.load_all()}
    assert got == {"shelf:a|AAA": ("NIFTY 100", 1.0, 0.5),
                   "shelf:b|BBB": ("", None, None),
                   "shelf:c|SSS": ("", None, None)}
    assert all(r.size_excess_pct is None for r in store.load_raw())


def test_an_unreadable_size_file_joins_nothing(store, monkeypatch):
    store.append(outcome("shelf:a|AAA", "shelf", "AAA", issued=FRI, graded=TUE, ret=1.0))

    def broken(self):
        raise OSError("disk")

    monkeypatch.setattr(SizeGradeStore, "load", broken)
    (row,) = store.load_all()
    assert row.size_excess_pct is None and row.excess_pct == 0.0


# ---------------------------------------------------------------------------
# The nightly grading
# ---------------------------------------------------------------------------

def _shelf_file(tmp_path) -> str:
    path = tmp_path / "shelf.json"
    path.write_text(json.dumps({"ideas": [{"added": FRI.isoformat(), "symbol": "AAA",
                                           "close_at_add": 100.0, "conviction": 0.7}]}))
    return str(path)


class Nifty:
    def close_on(self, d):
        return 1000.0

    def pct_change(self, a, b):
        return 0.0


def _isolated(tmp_path) -> dict:
    """Every other lane pointed at empty folders (no real data, no network)."""
    disc = tmp_path / "disc"
    disc.mkdir(exist_ok=True)
    return {"base_dir": str(tmp_path / "pf"), "sent_log": str(tmp_path / "none.jsonl"),
            "verdicts_dir": str(tmp_path / "ipo"), "discovery_dir": str(disc),
            "panel": Panel({}, []),
            "corp_actions": _no_change}


def test_grade_due_sizes_after_the_lanes(tmp_path, store):
    days = weekdays(FRI, 80)
    feed = Feed({"NIFTY 100": {d: (1000.0 if d == FRI else 1100.0) for d in days}})
    out = grade_due(FAR, settings.PORTFOLIO_DEFAULT_USER_ID, store=store, bench=Nifty(),
                    price_fn=lambda s, d: 104.0, shelf_path=_shelf_file(tmp_path),
                    listing=LISTING, fetch_members=Lists(), fetch_closes=feed, pause=0,
                    **_isolated(tmp_path))
    shelf = [r for r in store.load_all() if r.lane == "shelf"]
    assert out["lanes"]["shelf"]["graded"] == len(shelf) == out["size"]["sized"] > 0
    assert out["graded"] >= len(shelf)                     # the size pass is not a lane
    for r in shelf:                                        # +4% against +10%: -6 points
        assert r.excess_pct == pytest.approx(4.0)
        assert r.size_excess_pct == pytest.approx(-6.0)


def test_a_failed_size_pass_leaves_the_nifty_grades_whole(tmp_path, store, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("size pass broke")

    monkeypatch.setattr(Y, "grade_size", boom)
    out = grade_due(FAR, settings.PORTFOLIO_DEFAULT_USER_ID, store=store, bench=Nifty(),
                    price_fn=lambda s, d: 104.0, shelf_path=_shelf_file(tmp_path),
                    **_isolated(tmp_path))
    assert out["size"] == {"error": "size pass broke"}
    assert out["lanes"]["shelf"]["graded"] > 0
    assert all(r.excess_pct == pytest.approx(4.0) for r in store.load_all()
               if r.lane == "shelf")


def test_switched_off_it_reads_nothing(store, monkeypatch):
    monkeypatch.setattr(settings, "AUDIT_SIZE_YARD_ENABLED", False)
    store.append(outcome("shelf:a|AAA", "shelf", "AAA", issued=FRI, graded=TUE, ret=1.0))
    lists, feed = Lists(), Feed({})
    assert run(store, lists=lists, feed=feed)["enabled"] is False
    assert lists.calls == feed.calls == [] and size_rows(store) == []


# ---------------------------------------------------------------------------
# What the report and the weekly scorecard show; FLOOR-2 reads it
# ---------------------------------------------------------------------------

def _sized(store, ref, lane, symbol, *, excess, size_excess, verdict="", conviction=None,
           graded=TUE, horizon=30, triggers=()):
    store.append(outcome(ref, lane, symbol, issued=FRI, graded=graded, ret=excess,
                         excess=excess, verdict=verdict, conviction=conviction,
                         horizon=horizon, entry_on=MON.isoformat(), triggers=triggers))
    if size_excess is not None:
        SizeGradeStore(store.path.parent).append(
            {"ref": ref, "horizon_td": horizon, "lane": lane, "index": "NIFTY 100",
             "index_pct": excess - size_excess, "size_excess_pct": size_excess})


def test_the_same_rows_are_judged_against_both_yardsticks(store):
    """Three BUY dives: -4 and -2 against the NIFTY 50, +1 and +3 against their
    size; the third (-30) has no size figure yet and is in neither mean.
    One holding: -1 and +2. Means over the same two dives: -3.0 and +2.0."""
    _sized(store, "dive:a|AAA", "dive", "AAA", excess=-4.0, size_excess=1.0, verdict="BUY",
           conviction=0.7)
    _sized(store, "dive:b|BBB", "dive", "BBB", excess=-2.0, size_excess=3.0, verdict="BUY",
           conviction=0.6)
    _sized(store, "dive:c|SSS", "dive", "SSS", excess=-30.0, size_excess=None, verdict="BUY",
           conviction=0.6)
    _sized(store, "2026-03-06|AAA|h", "advice", "AAA", excess=-1.0, size_excess=2.0,
           verdict="HOLD")
    store.append(outcome("dive:a|AAA", "dive", "AAA", issued=FRI, graded=TUE, ret=50.0,
                         excess=50.0, verdict="BUY", conviction=0.7))  # written later: ignored
    record = Y.size_record(store.load_all(), (30,), as_of=TUE, floor=0.55)
    buy = record["horizons"]["30"]["buy_dives"]
    assert (buy["graded"], buy["n"]) == (3, 2)
    assert buy["nifty_mean_pct"] == pytest.approx(-3.0)
    assert buy["size_mean_pct"] == pytest.approx(2.0)
    assert buy["size_median_pct"] == pytest.approx(2.0)
    assert buy["size_beat_pct"] == pytest.approx(100.0)
    line = Y.size_line(record, 30)
    assert line == (
        "Skill, against companies their size; the NIFTY 50 stays the bar. At 30 sessions, "
        "mean points over the same rows: BUY dives -3.0 against the NIFTY 50, +2.0 against "
        "their size (median +2.0, 100% ahead; n 2 of 3, too few to judge); holdings (each "
        "day's advice) -1.0 against the NIFTY 50, +2.0 against their size (median +2.0, "
        "100% ahead; n 1 of 1, too few to judge).")
    assert Y.size_record(store.load_all(), (30,), as_of=MON, floor=0.55)["horizons"]["30"][
        "buy_dives"]["graded"] == 0                           # graded Tuesday: not yet
    assert "not measured yet (0 of 1)" in Y.horizon_text(
        Y.size_record([r for r in store.load_raw() if r.ref == "dive:c|SSS"], (30,),
                      floor=0.55), 30)


def test_the_weekly_scorecard_and_the_report_show_the_line(store):
    _sized(store, "shelf:a|AAA", "shelf", "AAA", excess=-4.0, size_excess=1.0,
           graded=date(2026, 3, 5))
    row = R.build_row(week=R.covered_week(date(2026, 3, 8)), txns=[], points=[],
                      audit_rows=store.load_all(), close_on=lambda d: 100.0, holdings=0,
                      computed_at="2026-01-01T00:00:00+00:00")
    line = next(x for x in row["lines"] if x.get("label") == "Against their size")
    assert "shelf ideas -4.0 against the NIFTY 50, +1.0 against their size" in line["text"]
    assert "Against their size: Skill" in "\n".join(R.render_scorecard_text(row))
    old = {k: v for k, v in row.items() if k not in ("size_record", "lines")}
    assert not any(x.get("label") == "Against their size" for x in R.scorecard_lines(old))
    report = build_report(store=store)
    text = render_section(report)
    assert "Against companies their size" in text
    assert "shelf ideas -4.0 against the NIFTY 50, +1.0 against their size" in text
    empty = R.build_row(week=R.covered_week(date(2026, 3, 8)), txns=[], points=[],
                        audit_rows=[], close_on=lambda d: 100.0, holdings=0,
                        computed_at="2026-01-01T00:00:00+00:00")
    nothing = next(x for x in empty["lines"] if x.get("label") == "Against their size")
    assert nothing["text"].startswith("No idea or holding has reached 30 sessions yet")


def test_floor2_reads_the_size_matched_figure_on_every_pick(store):
    """Ten BUY dives at 30 sessions in the window, each +2 against the NIFTY 50
    and +3 against its size: FLOOR-2's measure sees both, on all ten."""
    as_of = date(2026, 6, 30)
    graded = as_of - timedelta(days=1)
    listing = {f"C{i}": {"isin": f"INE00{i}A01011", "series": "EQ"} for i in range(10)}
    for i in range(10):
        _sized(store, f"dive:2026-05-0{i % 9 + 1}|C{i}", "dive", f"C{i}", excess=2.0,
               size_excess=3.0, verdict="BUY", conviction=0.7, graded=graded)
    m = AS.measure(store.load_all(), as_of=as_of, floor=0.55, listing=listing)
    assert m["picks"] == 10
    assert m["vs_nifty"] == {"n": 10, "mean": 2.0, "median": 2.0}
    assert m["vs_size"] == {"n": 10, "mean": 3.0, "median": 3.0}
    assert math.isfinite(AS.size_excess(store.load_all()[0]))
