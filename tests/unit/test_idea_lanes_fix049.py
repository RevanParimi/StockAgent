"""FIX-049 — a stock NSE lists no corporate action for still gets its idea
grade when its own closes show no change of basis: invariant tests.

Every expected figure is worked out by hand in the comments, never read back
from the implementation. The NSE calendar is pinned (no holidays), so the
sessions are the weekdays. A dive on Saturday 7 Mar 2026 enters at Monday
9 Mar's open; its horizons end at the close of the 10th, 30th, 60th, 90th and
180th weekday after it: Fri 20 Mar, Fri 17 Apr, Fri 29 May, Fri 10 Jul, Fri
13 Nov. Mon 23 Mar is the 11th weekday, Wed 25 Mar the 13th, Mon 6 Apr the
21st. The Nifty is 1000 on every day, so excess = return.
"""
from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

import core.intelligence.rl.nse_calendar as cal
from backend.shared.schemas.discovery import DeepDiveResult
from backend.shared.schemas.portfolio import AppliedCorpAction
from core.audit import idea_lanes as L
from core.audit.report import build_report, render_section
from core.audit.store import AuditOutcomeStore
from core.config import settings
from core.discovery.dive_record import DiveRecord
from core.portfolio.corp_actions import ActionRecord
from core.portfolio.executable import PanelBar, _Open
from core.portfolio.exit_shadow import LASTING, horizon_in_basis

SAT = date(2026, 3, 7)
FRI, MON = date(2026, 3, 6), date(2026, 3, 9)
TEN, THIRTY = date(2026, 3, 20), date(2026, 4, 17)
MON23 = date(2026, 3, 23)          # the 11th weekday after the dive: after the 10-session close
FAR = date(2027, 6, 30)            # every horizon of a March 2026 call has ended
NOT_LISTED = ("NSE lists no corporate action for it; no close from the entry until the "
              "horizon moved more than 21% from the one before")


@pytest.fixture(autouse=True)
def _no_holidays(monkeypatch):
    monkeypatch.setattr(cal, "_NSE_HOLIDAYS", frozenset())


def weekdays(start: date, count: int) -> list[date]:
    out, d = [], start
    while len(out) < count:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


DAYS = weekdays(FRI, 220)          # Fri 6 Mar 2026 to past Fri 13 Nov


class Panel:
    """{(symbol, day): (open, close)}; every day in `days` has a file."""

    def __init__(self, bars: dict, days=None):
        self.bars = dict(bars)
        self.days = set(days) if days is not None else {d for _s, d in bars}

    def __call__(self, symbol, day):
        if day not in self.days:
            return PanelBar(None, None, False)
        hit = self.bars.get((symbol, day))
        return PanelBar(*hit, True) if hit else PanelBar(None, None, True)


def closes(symbol, before: float, after: float, from_day: date) -> dict:
    """Opens at 100 until `from_day`, then at `after`; closes `before` then `after`."""
    return {(symbol, d): ((100.0, before) if d < from_day else (after, after)) for d in DAYS}


class Bench:
    def close_on(self, d):
        return 1000.0

    def pct_change(self, start, end):
        return 0.0


def empty(symbol):
    """NSE answered for the stock with no row at all."""
    return ActionRecord()


def dive(symbol, day=SAT, conviction=0.7):
    return DeepDiveResult(symbol=symbol, sector="generic", graph="generic", conviction=conviction,
                          verdict="BUY", thesis="t", entry_low=97.0, entry_high=102.0,
                          invalidation_level=88.0, close=100.0, composite=0.6,
                          dive_date=day.isoformat(), data_gate="actionable")


def _bonus(ex: date) -> AppliedCorpAction:
    return AppliedCorpAction(key=f"ABC|{ex}|bonus", ex_date=ex.isoformat(), kind="bonus",
                             desc="Bonus 1:1", ratio=2.0, applied_on=ex.isoformat())


def _screen(disc, screen_date: str, symbols, run_date: str):
    folder = disc / "screens"
    folder.mkdir(exist_ok=True)
    body = {"screen_date": screen_date, "run_date": run_date, "universe_size": 2000,
            "shortlist_size": 80,
            "candidates": [{"symbol": s, "close": 100.0, "composite": 0.9, "signal_ranks": {}}
                           for s in symbols]}
    (folder / f"{screen_date}_screen.json").write_text(json.dumps(body), encoding="utf-8")


@pytest.fixture
def disc(tmp_path, monkeypatch):
    folder = tmp_path / "disc"
    folder.mkdir()
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(folder))
    monkeypatch.setattr(settings, "DISCOVERY_MIN_CONVICTION", 0.55)
    return folder


@pytest.fixture
def store(tmp_path):
    return AuditOutcomeStore(user_id=settings.PORTFOLIO_DEFAULT_USER_ID,
                             base_dir=str(tmp_path / "pf"))


def grade(store, disc, panel, *, on=FAR, corp=empty):
    return L.grade_idea_lanes(on, settings.PORTFOLIO_DEFAULT_USER_ID, store=store,
                              bench=Bench(), discovery_dir=str(disc), panel=panel,
                              corp_actions=corp)


def returns(store, symbol, lane="dive") -> dict[int, float]:
    return {r.horizon_td: round(r.return_pct, 4) for r in store.load_all()
            if r.symbol == symbol and r.lane == lane}


# ---------------------------------------------------------------------------
# NSE lists nothing
# ---------------------------------------------------------------------------

def test_an_empty_list_with_unbroken_closes_is_graded_and_says_so(disc, store):
    """NSE lists nothing for ABC. Entered at Monday 9 Mar's open, 100; every
    close is 100 until Thu 19 Mar, then 90 from Fri 20 Mar (-10%, inside the
    band). Every horizon: 90 against 100, -10%, excess -10. The screen's
    candidate ABC (its run day Sat 7 Mar) is graded the same way. Each row
    says its basis rests on the closes; the dive's and the screen's own
    triggers keep their places. On Fri 20 Mar only the 10-session horizon has
    ended; the later night appends the other four and changes no row already
    written."""
    DiveRecord(str(disc)).append_run([dive("ABC")], on=SAT)
    _screen(disc, "2026-03-06", ["ABC"], run_date="2026-03-07")
    panel = Panel(closes("ABC", 100.0, 90.0, TEN), days=DAYS)
    first = grade(store, disc, panel, on=TEN)
    assert first["dive"]["graded"] == 1 and first["dive"]["graded_on_closes"] == 1
    assert first["screen"]["graded"] == 1 and first["screen"]["no_exit_price"] == 0
    written = open(store.path, "rb").read()
    later = grade(store, disc, panel)
    assert later["dive"]["graded"] == 4 and later["dive"]["graded_on_closes"] == 4
    assert later["dive"]["no_exit_price"] == 0
    assert open(store.path, "rb").read().startswith(written)
    assert returns(store, "ABC") == {10: -10.0, 30: -10.0, 60: -10.0, 90: -10.0, 180: -10.0}
    assert returns(store, "ABC", "screen") == returns(store, "ABC")
    for r in store.load_all():
        assert r.excess_pct == pytest.approx(-10.0)
        assert r.entry_close == 100.0 and r.exit_close == 90.0
        assert r.triggers[-1] == L.ON_CLOSES and r.basis == NOT_LISTED
    dives = [r for r in store.load_all() if r.lane == "dive"]
    assert {r.triggers[0] for r in dives} == {"recorded:at_dive"}
    screens = [r for r in store.load_all() if r.lane == "screen"]
    assert {r.triggers[0] for r in screens} == {"dived_unknown"}


def test_a_halving_nse_did_not_list_is_never_graded_as_a_loss(disc, store):
    """NSE lists nothing, yet ABC's close halves on Mon 23 Mar, 100 to 50 (a
    1:1 bonus or a 2-for-1 split the list does not show). The 10-session
    close, Fri 20 Mar, comes before it: 100 against 100, 0%, graded. Every
    later horizon spans the halving: not graded, counted, never -50%."""
    DiveRecord(str(disc)).append_run([dive("ABC")], on=SAT)
    summary = grade(store, disc, Panel(closes("ABC", 100.0, 50.0, MON23), days=DAYS))
    assert returns(store, "ABC") == {10: 0.0}
    assert summary["dive"]["graded"] == 1 and summary["dive"]["no_exit_price"] == 4


def test_a_fall_to_the_band_is_kept_and_a_move_past_it_is_not(disc, store):
    """All three NSE-silent, all closing 100 until Fri 20 Mar (10 sessions:
    0%). On Mon 23 Mar LOW falls 20%, to 80: NSE's widest band allows it, so
    it is a real fall, graded at -20% from 30 sessions on. DROP falls 22%, to
    78, and RISE gains 22%, to 122: no trade moves a stock that far in one
    session, so a change of basis cannot be ruled out, and only their
    10-session horizons are graded."""
    DiveRecord(str(disc)).append_run([dive("LOW"), dive("DROP"), dive("RISE")], on=SAT)
    bars = {**closes("LOW", 100.0, 80.0, MON23), **closes("DROP", 100.0, 78.0, MON23),
            **closes("RISE", 100.0, 122.0, MON23)}
    summary = grade(store, disc, Panel(bars, days=DAYS))
    assert returns(store, "LOW") == {10: 0.0, 30: -20.0, 60: -20.0, 90: -20.0, 180: -20.0}
    assert returns(store, "DROP") == {10: 0.0}
    assert returns(store, "RISE") == {10: 0.0}
    assert summary["dive"]["no_exit_price"] == 8


# ---------------------------------------------------------------------------
# NSE's list starts after the entry
# ---------------------------------------------------------------------------

def test_a_late_list_is_read_from_the_entry_when_the_closes_before_it_hold(disc, store):
    """NSE's list for ABC starts on Wed 25 Mar (a dividend), after the entry,
    and lists a 1:1 bonus ex Mon 6 Apr. Closes: 100 until Fri 3 Apr, 50 from
    Mon 6 Apr, 55 from Fri 17 Apr. 9 to 24 Mar, the stretch before the list,
    has no move, so the list is read from the entry; the halving on 6 Apr is
    the listed bonus, put back by its ratio. 10 sessions (Fri 20 Mar): 100,
    0%. 30 sessions and later: 55 x 2 = 110 in the entry's shares, +10%."""
    DiveRecord(str(disc)).append_run([dive("ABC")], on=SAT)
    bars = {("ABC", d): ((100.0, 100.0) if d < date(2026, 4, 6) else
                         (50.0, 50.0) if d < THIRTY else (55.0, 55.0)) for d in DAYS}
    corp = lambda s: ActionRecord(actions=(_bonus(date(2026, 4, 6)),),  # noqa: E731
                                  covers_from="2026-03-25", rows=2)
    summary = grade(store, disc, Panel(bars, days=DAYS), corp=corp)
    assert returns(store, "ABC") == {10: 0.0, 30: 10.0, 60: 10.0, 90: 10.0, 180: 10.0}
    assert summary["dive"]["graded_on_closes"] == 5
    by_h = {r.horizon_td: r for r in store.load_all()}
    assert by_h[10].basis == ("NSE's list of its corporate actions starts 2026-03-25; no "
                              "close from the entry until the horizon moved more than 21% "
                              "from the one before")
    assert by_h[30].basis == ("NSE's list of its corporate actions starts 2026-03-25; no "
                              "close from the entry until 2026-03-25 moved more than 21% "
                              "from the one before; ×2 for the bonus ex 2026-04-06")
    assert by_h[30].exit_close == pytest.approx(110.0)


def test_a_late_list_with_an_unlisted_halving_before_it_starts_is_not_read_from_the_entry(
        disc, store):
    """NSE's list starts Wed 1 Apr; ABC's close halves on Mon 23 Mar, before
    it, where the list says nothing: from 30 sessions on, not graded."""
    DiveRecord(str(disc)).append_run([dive("ABC")], on=SAT)
    corp = lambda s: ActionRecord(covers_from="2026-04-01", rows=1)  # noqa: E731
    summary = grade(store, disc, Panel(closes("ABC", 100.0, 50.0, MON23), days=DAYS),
                    corp=corp)
    assert returns(store, "ABC") == {10: 0.0}
    assert summary["dive"]["no_exit_price"] == 4


def test_a_late_list_that_may_have_been_cut_is_not_read_from_the_entry(disc, store):
    """Both lists start on Wed 25 Mar, after the entry, and both stocks close
    at 100 throughout. CUT's list holds 20 rows, so it may be only NSE's
    newest 20: nothing is graded, all five horizons counted. WHOLE's holds 19,
    NSE's whole list: all five graded at 0%."""
    DiveRecord(str(disc)).append_run([dive("CUT"), dive("WHOLE")], on=SAT)
    bars = {**closes("CUT", 100.0, 100.0, MON23), **closes("WHOLE", 100.0, 100.0, MON23)}
    corp = lambda s: ActionRecord(covers_from="2026-03-25",  # noqa: E731
                                  rows=20 if s == "CUT" else 19)
    summary = grade(store, disc, Panel(bars, days=DAYS), corp=corp)
    assert returns(store, "CUT") == {}
    assert returns(store, "WHOLE") == {10: 0.0, 30: 0.0, 60: 0.0, 90: 0.0, 180: 0.0}
    assert summary["dive"]["no_exit_price"] == 5 and summary["dive"]["graded"] == 5


# ---------------------------------------------------------------------------
# What still waits, and what is still never graded
# ---------------------------------------------------------------------------

def test_an_unread_list_stays_pending(disc, store):
    """AAA's list could not be read (None), BBB's read failed (raised): a
    later night's read may settle either, so all ten horizons wait."""
    DiveRecord(str(disc)).append_run([dive("AAA"), dive("BBB")], on=SAT)
    bars = {**closes("AAA", 100.0, 100.0, MON23), **closes("BBB", 100.0, 100.0, MON23)}

    def corp(symbol):
        if symbol == "BBB":
            raise RuntimeError("NSE did not answer")
        return None
    summary = grade(store, disc, Panel(bars, days=DAYS), corp=corp)
    assert store.load_all() == []
    assert summary["dive"]["pending"] == 10 and summary["dive"]["no_exit_price"] == 0


def test_a_session_without_a_close_is_not_read_through_and_a_missing_file_waits(disc, store,
                                                                              tmp_path):
    """NSE lists nothing for either. GAP has no bar on Wed 11 Mar (not
    traded; the day's file is on disk): every horizon spans that session, so
    none is graded, five counted. LATE's bars are all there but Wed 18 Mar's
    file is not on disk: on Fri 20 Mar, two days on, its 10-session grade
    waits; on Tue 31 Mar, 13 days on, past the panel's 7 retry days, it never
    will be: counted."""
    DiveRecord(str(disc)).append_run([dive("GAP")], on=SAT)
    bars = closes("GAP", 100.0, 100.0, MON23)
    del bars[("GAP", date(2026, 3, 11))]
    summary = grade(store, disc, Panel(bars, days=DAYS))
    assert store.load_all() == [] and summary["dive"]["no_exit_price"] == 5

    late_disc = tmp_path / "late"
    late_disc.mkdir()
    DiveRecord(str(late_disc)).append_run([dive("LATE")], on=SAT)
    panel = Panel(closes("LATE", 100.0, 100.0, MON23),
                  days=[d for d in DAYS if d != date(2026, 3, 18)])
    late_store = AuditOutcomeStore(user_id=settings.PORTFOLIO_DEFAULT_USER_ID,
                                   base_dir=str(tmp_path / "pf-late"))
    waiting = grade(late_store, late_disc, panel, on=TEN)
    assert waiting["dive"]["pending"] == 1 and waiting["dive"]["no_exit_price"] == 0
    gone = grade(late_store, late_disc, panel, on=date(2026, 3, 31))
    assert gone["dive"]["no_exit_price"] == 1 and late_store.load_all() == []


def test_the_exit_rule_keeps_its_own_rule():
    """FIX-049 widens the idea lanes only: the exit grading still reads an
    empty list as a gap no later read changes."""
    value, _note, gap, kind = horizon_in_basis(_Open(90.0, TEN, "nse"), ActionRecord(),
                                               MON, MON)
    assert value is None and kind == LASTING and "is empty" in gap


def test_the_shipped_rule():
    assert L.SILENT_MAX_MOVE == 0.21 and L.LIST_CUT_ROWS == 20
    assert L.ON_CLOSES == "basis:closes"


# ---------------------------------------------------------------------------
# The report: the screen and bare lanes' "no grade" count
# ---------------------------------------------------------------------------

def test_the_report_counts_screen_and_bare_calls_without_a_grade(disc, store):
    """The 7 Mar run's screen holds AAA (priced) and NOB (no bar at all); the
    bare model answered BUY on NOB. At every horizon: 1 of 2 screen
    candidates and 1 of 1 bare-model answers that reached it have no grade."""
    _screen(disc, "2026-03-06", ["AAA", "NOB"], run_date="2026-03-07")
    (disc / "bare_judgements.jsonl").write_text(json.dumps({
        "ref": "bare:2026-03-07|NOB", "symbol": "NOB", "dive_date": "2026-03-07",
        "decision": "BUY", "conviction": 0.7, "model": "m"}) + "\n", encoding="utf-8")
    grade(store, disc, Panel(closes("AAA", 100.0, 100.0, MON23), days=DAYS))
    report = build_report(store=store)
    cover = report["ideas"]["lane_coverage"]
    assert cover["screen"]["30"] == {"reached": 2, "graded": 1, "not_graded": 1}
    assert cover["bare"]["180"] == {"reached": 1, "graded": 0, "not_graded": 1}
    assert ("1 of 2 screen candidates and 1 of 1 bare-model answers that reached it have "
            "no grade.") in render_section(report)
