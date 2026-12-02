"""SHADOW-1 fresh review (2 Dec 2026), cases RV1 and RV2: the shadow rows read against grades the real auditor
writes (PR-017's idea lanes), not grades built by hand in the auditor's format.

The story's tests build the auditor's rows themselves (`_grade`): the screen
trigger `screen:<screen date>`, the dive reference `dive:<day>|<symbol>`, the
entry session. If the auditor's format moved, they would still pass while the
monthly read graded nothing. These cases run the discovery run's shadow row
(`record_run`) and the auditor (`grade_idea_lanes`) on one made-up market and
read the result.

The NSE calendar is pinned (no holidays): the sessions are the weekdays. Every
expected figure is worked by hand below, from the fixture's prices.
"""
from __future__ import annotations

import json
import os
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

import core.intelligence.rl.nse_calendar as cal
from backend.shared.schemas.discovery import DeepDiveResult
from core.audit import idea_lanes as L
from core.audit.store import AuditOutcomeStore
from core.config import settings
from core.discovery import shadow_shelves as S
from core.discovery.dive_record import DiveRecord
from core.portfolio.corp_actions import ActionRecord
from core.portfolio.executable import PanelBar

SAT = date(2026, 3, 7)                 # the Saturday run; its screen is Fri 6 Mar
MON = date(2026, 3, 9)                 # the entry session (Monday's open)
FAR = date(2027, 6, 30)


@pytest.fixture(autouse=True)
def _pinned(monkeypatch, tmp_path):
    monkeypatch.setattr(cal, "_NSE_HOLIDAYS", frozenset())
    monkeypatch.setattr(settings, "DISCOVERY_SHADOW_SHELVES", True)
    monkeypatch.setattr(settings, "DISCOVERY_MIN_CONVICTION", 0.55)
    monkeypatch.setattr(settings, "DISCOVERY_REDIVE_AFTER_DAYS", 30)
    folder = tmp_path / "disc"
    folder.mkdir()
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(folder))


def weekday_after(day: date, n: int) -> date:
    d, k = day, 0
    while k < n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            k += 1
    return d


def weekdays(start: date, count: int) -> list[date]:
    out, d = [], start
    while len(out) < count:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


class Panel:
    def __init__(self, bars, days):
        self.bars, self.days = bars, set(days)

    def __call__(self, symbol, day):
        if day not in self.days:
            return PanelBar(None, None, False)
        hit = self.bars.get((symbol, day))
        return PanelBar(*hit, True) if hit else PanelBar(None, None, True)


class Bench:
    def close_on(self, d):
        return 1000.0                      # flat: the excess is the stock's return


def dive(symbol, day, conviction, gate="actionable"):
    return DeepDiveResult(symbol=symbol, sector="generic", graph="generic", conviction=conviction,
                          verdict="BUY", thesis="t", entry_low=97.0, entry_high=102.0,
                          invalidation_level=88.0, close=100.0, composite=0.6,
                          dive_date=day.isoformat(), data_gate=gate)


def write_screen(screen_date: str, symbols, run_date: str):
    folder = os.path.join(settings.DISCOVERY_DATA_DIR, "screens")
    os.makedirs(folder, exist_ok=True)
    body = {"screen_date": screen_date, "run_date": run_date, "universe_size": 900,
            "shortlist_size": 60,
            "candidates": [{"symbol": s, "close": 100.0, "composite": 0.9 - k / 100,
                            "signal_ranks": {}} for k, s in enumerate(symbols)]}
    with open(os.path.join(folder, f"{screen_date}_screen.json"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(body))


def listing(*symbols):
    return {s: {"series": "EQ", "isin": f"INE{i:06d}01X"} for i, s in enumerate(symbols)}


def lists(large=(), mid=(), small=()):
    return lambda on: {"fetched_on": on.isoformat(),
                       "lists": {"NIFTY 100": list(large), "NIFTY MIDCAP 150": list(mid),
                                 "NIFTY SMALLCAP 250": list(small)}}


CUT = ["A", "B", "C", "D", "E", "F"]
# The 30th session after Saturday 7 Mar: each stock's close there, the entry
# open 100 at Monday 9 Mar, the Nifty flat, so the excess is close - 100.
CLOSE_30 = {"A": 110.0, "B": 104.0, "C": 90.0, "D": 120.0, "E": 101.0, "F": 95.0, "IPOX": 96.0}


def panel():
    days = weekdays(date(2026, 3, 2), 260)
    h30 = weekday_after(SAT, 30)
    bars = {(s, d): (100.0, CLOSE_30[s] if d == h30 else 100.0)
            for s in CLOSE_30 for d in days}
    return Panel(bars, days)


def saturday_run():
    """The 7 Mar run: screen of 6 Mar, cut A..F. Dives: A 0.50 (under the
    floor), B 0.70, C abstained (gate `abstain`, 0.90), and an IPO, IPOX, 0.80.
    The live shelf added B and IPOX (N = 2)."""
    dives = [dive("A", SAT, 0.50), dive("B", SAT, 0.70), dive("C", SAT, 0.90, gate="abstain"),
             dive("IPOX", SAT, 0.80)]
    write_screen("2026-03-06", CUT, "2026-03-07")
    DiveRecord().append_run(dives, on=SAT, screen_date="2026-03-06")
    screen = SimpleNamespace(screen_date="2026-03-06",
                             candidates=[SimpleNamespace(symbol=s) for s in CUT])
    return S.record_run(on=SAT, screen=screen, dives=dives, added=["B", "IPOX"],
                        listing=listing(*CUT, "IPOX"),
                        size_lists=lists(large=["D"], small=["E"]))


def graded_rows(tmp_path):
    store = AuditOutcomeStore(user_id=settings.PORTFOLIO_DEFAULT_USER_ID,
                              base_dir=str(tmp_path / "pf"))
    L.grade_idea_lanes(FAR, settings.PORTFOLIO_DEFAULT_USER_ID, store=store, bench=Bench(),
                       discovery_dir=settings.DISCOVERY_DATA_DIR, panel=panel(),
                       corp_actions=lambda s: ActionRecord(covers_from="2020-01-01", rows=1))
    return store.load_all()


def test_rv1_the_real_auditors_grades_reach_the_read(tmp_path):
    """The shelves: veto walks A (0.50, under the floor: vetoed), B (passes),
    C (abstained: vetoed), D (never dived: passes) -> [B, D]. Size-balanced,
    N = 2 so no micro company: A vetoed, B micro (in no list) skipped, C
    vetoed, D large, E small -> [D, E].

    Grades at 30 sessions, entry Monday's open 100, Nifty flat: B +4, D +20,
    E +1 from the screen lane; IPOX -4 from the dive lane (not in the cut).
    Live mean (4 - 4) / 2 = 0.00; veto (4 + 20) / 2 = 12.00, lead +12.00;
    size (20 + 1) / 2 = 10.50, lead +10.50. One screen: the rule not met."""
    out = saturday_run()
    assert (out["live"], out["veto"], out["size"]) == (["B", "IPOX"], ["B", "D"], ["D", "E"])
    rows = graded_rows(tmp_path)
    assert {r.lane for r in rows} >= {"dive", "screen"}
    read_day = weekday_after(SAT, 40)
    block = S.read(S.load(), rows, as_of=read_day)
    assert (block["recorded"], block["ready"], block["waiting"], block["ungraded"]) == (1, 1, 0, 0)
    assert block["live"]["vs_nifty"]["mean"] == 0.0
    assert (block["veto"]["vs_live"]["mean"], block["veto"]["vs_nifty"]["mean"]) == (12.0, 12.0)
    assert (block["size"]["vs_live"]["mean"], block["size"]["vs_nifty"]["mean"]) == (10.5, 10.5)
    assert block["veto"]["met"] is False and "fewer than 8" in block["veto"]["why"]
    # One session earlier the screen is still maturing (40 sessions after the run).
    early = S.read(S.load(), rows, as_of=weekday_after(SAT, 39))
    assert (early["ready"], early["waiting"]) == (0, 1)


def test_rv2_a_weekday_run_on_the_weekends_screen_is_recorded_never_compared(tmp_path):
    """A manual run on Monday 9 Mar, before Monday's prices, reads the same
    6 Mar screen. The auditor dates that screen's candidates from the earliest
    run that read it (Saturday): entry Monday. The Monday row's picks enter on
    Tuesday, so none of its screen grades is used and the row is never
    compared; Saturday's screen still is. Inference checked: the read is not
    biased by the Monday row, it only leaves it out."""
    saturday_run()
    mon_dives = [dive("F", MON, 0.60)]
    write_screen("2026-03-06", CUT, "2026-03-09")
    DiveRecord().append_run(mon_dives, on=MON, screen_date="2026-03-06")
    screen = SimpleNamespace(screen_date="2026-03-06",
                             candidates=[SimpleNamespace(symbol=s) for s in CUT])
    out = S.record_run(on=MON, screen=screen, dives=mon_dives, added=["F"],
                       listing=listing(*CUT, "IPOX"), size_lists=lists(large=["D"], small=["E"]))
    assert out["veto"] == ["B"]
    rows = graded_rows(tmp_path)
    block = S.read(S.load(), rows, as_of=weekday_after(MON, 40))
    assert (block["recorded"], block["ready"]) == (2, 2)
    assert block["veto"]["screens"] == 1                     # Saturday's alone
    assert block["veto"]["vs_live"]["mean"] == 12.0
    assert block["ungraded"] == 1 + 1 + 1                    # Monday's live, veto and size picks
