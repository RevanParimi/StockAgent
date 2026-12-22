"""FIX-071: the weekly screen ranks on the deals of the four weeks that end on
the run day, or leaves the signal out.

What was seen (production, read-only, 22 Dec 2026): NSE's deal report could not
be read at 12:30 on Sat 12 and 19 Dec ("not the deal report's CSV"). The last
cache, deals of 7 Nov to 5 Dec, was kept and read both times as if it were the
trailing four weeks: a company bought in the newest two weeks ranked as one
nobody bought, and one bought in early November still ranked as a buyer. The
job's own record named no failure of the deals.

The invariants, with days counted by hand on the calendar, not read back from
the code (a four-week window has 29 days, both ends included):

- a deal counts only when its day is one of the 29 that end on the run day;
- the signal is read while the deals cover three quarters of those days, 22 of
  29, which is a cache exactly a week old; a day older, 21 of 29, is dark;
- a report that could not be read is asked for once more, 300 seconds later, by
  a new client; never a third time; an answer that was read is never asked again;
- the run says the refresh failed, and a dark signal makes it `partial` and is
  told to the owner once.

NSE is FIX-039's fake report behind the real fetcher; no test waits.
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta

import pandas as pd
import pytest

import core.discovery as disc
import core.discovery.ipo_tracker as it
import core.discovery.screen as scr
import services.data.fetchers.bulk_block as bb
from backend.shared.schemas.discovery import ScreenResult
from core.config import settings
from core.ops.watchdog import after_job
from services.scheduler.python import job_runs as jr
from services.scheduler.python import scheduler as sched
from tests.unit.ops.test_watchdog_after_job_sa034 import (  # noqa: F401 — fixtures
    about, box, hooked,
)
from tests.unit.test_bulk_block_fix039 import _Report

SAT_5 = date(2026, 12, 5)            # the last good read: deals of 7 Nov to 5 Dec
SAT_12 = date(2026, 12, 12)          # the first failed Saturday: 14 Nov to 12 Dec wanted
SAT_19 = date(2026, 12, 19)          # the second: 21 Nov to 19 Dec wanted
HTML = "<html><body>Resource not found</body></html>"
NOT_CSV = "bulk_deals: not the deal report's CSV"
ENTRY = "discovery_signals_lit"

# Every session has a filler deal of each kind, so that an answer holds more
# than one day (FIX-039 calls no one-day answer whole).
SESSIONS = [d.date() for d in pd.bdate_range("2026-11-02", "2026-12-18")]


def _book(*bulk) -> dict:
    """`bulk`: (day, symbol, quantity bought) beside the filler."""
    return {"bulk": [(d, "FILL", "BUY", 1_000) for d in SESSIONS]
            + [(date.fromisoformat(d), s, "BUY", q) for d, s, q in bulk],
            "block": [(d, "FILL", "BUY", 1_000) for d in SESSIONS]}


# AAA was bought in the last good read's last week, BBB on its second session.
# DDD was bought after it: no cache of 5 Dec can know.
BOOK = _book(("2026-12-03", "AAA", 500_000), ("2026-11-10", "BBB", 500_000),
             ("2026-12-10", "DDD", 500_000))


class Client(_Report):
    """FIX-039's report with a name, so that its opening and closing show."""

    def __init__(self, name, book=None, **kw):
        super().__init__(BOOK if book is None else book, **kw)
        self.name = name


@pytest.fixture()
def nse(tmp_path, monkeypatch):
    """`refresh(day, *clients)`: that Saturday's read, NSE answering with each
    client in turn (an exception: none can be made). `log` holds all that is
    opened, closed and waited for, in order."""
    import services.data.fetchers.nse_client as nc
    env = {"clients": [], "log": [], "path": str(tmp_path / "bb.json")}

    def make():
        client = env["clients"].pop(0)
        if isinstance(client, Exception):
            env["log"].append("no client")
            raise client
        env["log"].append(f"open {client.name}")
        return client

    def refresh(day, *clients):
        class _Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(day.year, day.month, day.day, 12, 30, tzinfo=tz)
        monkeypatch.setattr(bb, "datetime", _Clock)
        env["clients"][:] = clients
        env["log"].clear()
        return bb.refresh_bulk_block(weeks=4, cache_path=env["path"])

    monkeypatch.setattr(bb, "_make_nse_client", make)
    monkeypatch.setattr(nc, "close_nse", lambda c: c and env["log"].append(f"close {c.name}"))
    monkeypatch.setattr(bb, "_wait", lambda s: env["log"].append(f"wait {s}"), raising=False)
    env["refresh"] = refresh
    return env


def _down(name="down"):
    return Client(name, broken=HTML)


def _bought(cache) -> dict:
    return {s: q for s, q in bb.net_accumulation(cache).items() if s != "FILL"}


# ---------------------------------------------------------------------------
# One more try for the report
# ---------------------------------------------------------------------------

def test_an_unreadable_report_is_asked_once_more_after_five_minutes(nse, caplog):
    """12 Dec as it would now go: NSE was back within 4 minutes."""
    with caplog.at_level(logging.WARNING):
        cache = nse["refresh"](SAT_12, _down("A"), Client("B"))
    assert nse["log"] == ["open A", "close A", "wait 300", "open B", "close B"]
    assert cache["complete"] is True and "refresh_error" not in cache
    assert cache["window"] == {"from": "2026-11-14", "to": "2026-12-12"}
    assert _bought(cache) == {"AAA": 500_000.0, "DDD": 500_000.0}
    assert cache["tries"] == 2
    assert json.loads(open(nse["path"]).read()) == cache
    said = [r.getMessage() for r in caplog.records if r.name == bb.logger.name]
    assert len(said) == 1 and NOT_CSV in said[0] and "300" in said[0]


def test_two_unreadable_reports_keep_the_last_cache_and_say_so(nse):
    good = nse["refresh"](SAT_5, Client("good"))
    cache = nse["refresh"](SAT_12, _down("A"), _down("B"), Client("C"))
    assert nse["log"] == ["open A", "close A", "wait 300", "open B", "close B"]
    assert [c.name for c in nse["clients"]] == ["C"]                 # never a third
    assert cache["refresh_error"] == NOT_CSV and cache["tries"] == 2
    assert (cache["deals"], cache["window"], cache["fetched_at"]) == (
        good["deals"], good["window"], good["fetched_at"])


def test_a_report_read_at_once_is_not_asked_again(nse):
    cache = nse["refresh"](SAT_12, Client("A"), Client("B"))
    assert nse["log"] == ["open A", "close A"] and cache["tries"] == 1


def test_a_cut_answer_is_an_answer(nse):
    """FIX-039's cut is NSE's limit: five minutes change nothing."""
    cache = nse["refresh"](SAT_12, Client("A", cap=5), Client("B"))
    assert nse["log"] == ["open A", "close A"]
    assert cache["complete"] is False and "refresh_error" not in cache


def test_a_client_that_could_not_be_made_is_tried_again(nse):
    cache = nse["refresh"](SAT_12, ConnectionError("no cookies"), Client("B"))
    assert nse["log"] == ["no client", "wait 300", "open B", "close B"]
    assert cache["complete"] is True


def test_a_failure_without_a_message_is_still_a_failure(nse):
    """A bare timeout's text is empty; its name is what can be told."""
    nse["refresh"](SAT_5, Client("good"))
    cache = nse["refresh"](SAT_12, TimeoutError(), TimeoutError())
    assert cache["refresh_error"] == "TimeoutError()"
    assert bb.usable_bulk_block(cache, SAT_12)[1][0].startswith("bulk_block: refresh failed, ")


def test_a_good_read_clears_an_old_failure(nse):
    nse["refresh"](SAT_5, Client("good"))
    nse["refresh"](SAT_12, _down("A"), _down("B"))
    cache = nse["refresh"](SAT_19, Client("C"))
    assert "refresh_error" not in cache and "refresh_failed_at" not in cache
    assert bb.usable_bulk_block(cache, SAT_19) == (cache, [])


def test_the_real_wait_sleeps(monkeypatch):
    import time
    slept = []
    monkeypatch.setattr(time, "sleep", slept.append)
    bb._wait(300)
    assert slept == [300]


# ---------------------------------------------------------------------------
# Which deals the signal may read
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("run_day, covered, read", [
    ("2026-12-05", 29, True),             # the day of the read
    ("2026-12-06", 28, True),
    ("2026-12-11", 23, True),
    ("2026-12-12", 22, True),             # exactly a week: the first failed Saturday
    ("2026-12-13", 21, False),            # more than a week
    ("2026-12-19", 15, False),            # the second failed Saturday
    ("2027-01-02", 1, False),             # 5 Dec to 2 Jan: only 5 Dec itself
    ("2027-01-03", 0, False),
    ("2027-06-30", 0, False),
])
def test_a_cache_more_than_a_week_old_is_not_read(nse, run_day, covered, read):
    nse["refresh"](SAT_5, Client("good"))
    cache = nse["refresh"](date.fromisoformat(run_day), _down(), _down())
    usable, checks = bb.usable_bulk_block(cache, date.fromisoformat(run_day))
    assert (usable is not None) is read
    assert checks == ["bulk_block: refresh failed, deals of 2026-11-07 to 2026-12-05 cover "
                      f"{covered} of the 29 days to {run_day}"]


def test_an_old_cache_without_a_recorded_failure_is_judged_by_its_days_too(nse):
    """When the cache cannot be written the old file stays as it was, with no
    `refresh_error` in it."""
    cache = nse["refresh"](SAT_5, Client("good"))
    assert bb.usable_bulk_block(cache, SAT_5) == (cache, [])
    usable, checks = bb.usable_bulk_block(cache, SAT_19)
    assert usable is None
    assert checks == ["bulk_block: deals of 2026-11-07 to 2026-12-05 cover 15 of the 29 days "
                      "to 2026-12-19"]


def test_a_deal_older_than_the_run_s_four_weeks_does_not_count(nse):
    """The run of 12 Dec asks about 14 Nov to 12 Dec. EDGE bought on the last
    session before it (Fri 13 Nov) and on Mon 16 Nov: only the second counts."""
    book = _book(("2026-11-13", "EDGE", 70_000), ("2026-11-16", "EDGE", 30_000),
                 ("2026-11-10", "BBB", 500_000), ("2026-12-03", "AAA", 500_000))
    cache = nse["refresh"](SAT_5, Client("good", book))
    assert _bought(cache) == {"EDGE": 100_000.0, "BBB": 500_000.0, "AAA": 500_000.0}
    usable, _ = bb.usable_bulk_block(cache, SAT_12)
    assert _bought(usable) == {"EDGE": 30_000.0, "AAA": 500_000.0}
    assert _bought(cache)["BBB"] == 500_000.0                 # the cache itself is untouched


def test_the_first_and_the_last_day_of_the_four_weeks_count(nse):
    """A run on Thu 10 Dec asks about 12 Nov to 10 Dec; one on Thu 3 Dec about
    5 Nov to 3 Dec, and a deal of Fri 4 Dec is not known that day."""
    book = _book(("2026-11-11", "OUT", 1), ("2026-11-12", "FIRST", 1), ("2026-12-03", "LAST", 1),
                 ("2026-12-04", "AFTER", 1))
    cache = nse["refresh"](SAT_5, Client("good", book))
    later, _ = bb.usable_bulk_block(cache, date(2026, 12, 10))
    assert _bought(later) == {"FIRST": 1.0, "LAST": 1.0, "AFTER": 1.0}
    earlier, _ = bb.usable_bulk_block(cache, date(2026, 12, 3))
    assert _bought(earlier) == {"OUT": 1.0, "FIRST": 1.0, "LAST": 1.0}


def test_a_run_dated_long_before_the_cache_reads_nothing(nse):
    cache = nse["refresh"](SAT_19, Client("good"))
    usable, checks = bb.usable_bulk_block(cache, date(2026, 12, 11))         # 21 of 29 days
    assert usable is None and "cover 21 of the 29 days to 2026-12-11" in checks[0]


def test_a_cut_and_an_age_add_up(nse):
    """One bulk row a session, the answer cut after 18 of 20: whole through
    1 Dec, 25 of its own 29 days, so read on 5 Dec. On 11 Dec the run asks
    about 13 Nov to 11 Dec: 13 Nov to 1 Dec is 19 days, too few, though the
    window alone, to 5 Dec, still covers 23."""
    cache = nse["refresh"](SAT_5, Client("good", _book(), cap=18))
    assert cache["kinds"]["bulk"]["covered_to"] == "2026-12-01"
    assert bb.usable_bulk_block(cache, SAT_5)[0] is cache
    usable, checks = bb.usable_bulk_block(cache, date(2026, 12, 11))
    assert usable is None
    assert checks[0].startswith("bulk_block: bulk deals cover 2026-11-07 to 2026-12-01 of "
                                "2026-11-07 to 2026-12-05 (answer cut at 2026-12-02")
    assert checks[-1] == ("bulk_block: deals of 2026-11-07 to 2026-12-05 cover 23 of the "
                          "29 days to 2026-12-11")


# ---------------------------------------------------------------------------
# The screen and the IPO tracker
# ---------------------------------------------------------------------------

@pytest.fixture()
def screen(nse, tmp_path, monkeypatch):
    """`screen(day)`: the real screen of AAA..DDD on 60 flat sessions. Delivery
    ranks them DDD > CCC > BBB > AAA (.25 apart); the volume ratio is the same for
    all (rank .625); the insider signal is dark; momentum and the 52-week high
    lack history."""
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "DISCOVERY_SHORTLIST_SIZE", 4)
    monkeypatch.setattr(settings, "DISCOVERY_MAX_CANDIDATES", 4)
    monkeypatch.setattr(settings, "DISCOVERY_SIGNAL_WEIGHTS",
                        {"momentum": .30, "delivery_surge": .15, "volume_breakout": .15,
                         "bulk_block": .15, "high_52wk_rs": .10, "insider_buying": .10})
    names = ["AAA", "BBB", "CCC", "DDD"]
    monkeypatch.setattr(scr, "build_universe", lambda w: names)
    monkeypatch.setattr(scr, "load_listing", lambda: None)
    monkeypatch.setattr(scr, "load_action_list", lambda: None)
    monkeypatch.setattr(scr, "usable_insider_trades", lambda on: ({}, None))
    monkeypatch.setattr(scr, "apply_guards", lambda shortlist, w: (list(shortlist), {}, []))
    monkeypatch.setattr(scr, "load_bulk_block", lambda: bb.load_bulk_block(nse["path"]))

    def run(on):
        days = [d.date().isoformat() for d in pd.bdate_range(end=on - timedelta(days=1),
                                                             periods=60)]
        win = pd.DataFrame([
            {"symbol": s, "series": "EQ", "date": d, "prev_close": 100.0, "open": 100.0,
             "high": 100.0, "low": 100.0, "close": 100.0, "volume": 1_000_000.0,
             "traded_value_cr": 10.0, "delivery_qty": 400_000.0,
             "delivery_pct": 40.0 + (i if n >= 55 else 0)}
            for i, s in enumerate(names) for n, d in enumerate(days)])

        class _Store:
            def load_window(self, end, sessions):
                return win

            def latest_day(self):
                return date.fromisoformat(days[-1])
        monkeypatch.setattr(scr, "EodStore", _Store)
        return scr.run_screen(on=on)
    return run


def _composite(result) -> dict:
    return {c.symbol: c.composite for c in result.candidates}


def _bulk_checks(result) -> list[str]:
    return [c for c in result.degraded_checks if c.startswith("bulk_block")]


def test_the_second_failed_saturday_ranks_without_the_deals(nse, screen):
    """19 Dec: the kept deals end two weeks before the run. Delivery .15,
    volume .15 and the insider signal's flat .10 are live, over .40; every
    company ties at .625 on volume and on the insider signal (.25 of .40).
    AAA .25 x .375 + .390625 = .4844 ... DDD 1 x .375 + .390625 = .7656. With the
    stale deals AAA and BBB, bought in November, would have gained on CCC and DDD."""
    nse["refresh"](SAT_5, Client("good"))
    nse["refresh"](SAT_12, _down(), _down())
    nse["refresh"](SAT_19, _down(), _down())
    result = screen(SAT_19)
    assert "bulk_block" in result.dark_signals
    assert all("bulk_block" not in c.signal_ranks for c in result.candidates)
    assert _bulk_checks(result) == ["bulk_block: refresh failed, deals of 2026-11-07 to "
                                    "2026-12-05 cover 15 of the 29 days to 2026-12-19"]
    assert _composite(result) == {"AAA": 0.4844, "BBB": 0.5781, "CCC": 0.6719, "DDD": 0.7656}


def test_the_first_failed_saturday_reads_three_weeks_and_names_it(nse, screen):
    """12 Dec: 22 of 29 days. AAA (bought 3 Dec) is the one buyer: rank 1, the
    other three tie at .5. BBB's purchase of 10 Nov left the four weeks."""
    nse["refresh"](SAT_5, Client("good"))
    nse["refresh"](SAT_12, _down(), _down())
    result = screen(SAT_12)
    assert "bulk_block" not in result.dark_signals
    assert {c.symbol: c.signal_ranks["bulk_block"] for c in result.candidates} == {
        "AAA": 1.0, "BBB": 0.5, "CCC": 0.5, "DDD": 0.5}
    assert _bulk_checks(result) == ["bulk_block: refresh failed, deals of 2026-11-07 to "
                                    "2026-12-05 cover 22 of the 29 days to 2026-12-12"]


def test_a_saturday_whose_second_read_works_ranks_the_newest_buyers(nse, screen):
    """12 Dec with one more try: DDD, bought on 10 Dec, ties with AAA at the
    top; no cache of 5 Dec can know it."""
    nse["refresh"](SAT_5, Client("good"))
    nse["refresh"](SAT_12, _down(), Client("B"))
    result = screen(SAT_12)
    assert _bulk_checks(result) == []
    assert {c.symbol: c.signal_ranks["bulk_block"] for c in result.candidates} == {
        "AAA": 0.875, "BBB": 0.375, "CCC": 0.375, "DDD": 0.875}


@pytest.mark.parametrize("run_day, dark, accum", [(SAT_12, False, 1.0), (SAT_19, True, None)])
def test_the_ipo_tracker_leaves_an_old_cache_out(nse, monkeypatch, run_day, dark, accum):
    cache = nse["refresh"](SAT_5, Client("good"))
    monkeypatch.setattr(it, "load_bulk_block", lambda: cache)
    days = [d.date().isoformat() for d in pd.bdate_range(end=run_day, periods=10)]
    window = pd.DataFrame([{"symbol": "AAA", "series": "EQ", "date": d, "close": 110.0,
                            "traded_value_cr": 50.0, "delivery_pct": 50.0} for d in days])
    (cand,) = it.build_ipo_candidates(run_day, window=window, cache={"past": [{
        "symbol": "AAA", "listing_date": (run_day - timedelta(days=14)).isoformat(),
        "issue_price": 100.0, "qib_x": 50.0, "retail_x": 5.0}]})
    assert ("bulk_dark" in cand.flags) is dark
    assert cand.signal_ranks.get("bulk_accum") == accum


# ---------------------------------------------------------------------------
# The run says so
# ---------------------------------------------------------------------------

@pytest.fixture()
def cycle(tmp_path, monkeypatch):
    """The real weekly cycle, every stage but the deals and the screen faked."""
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "DISCOVERY_IPO_ENABLED", False)
    for name, value in {"sync_recent": {}, "load_listing": None, "refresh_action_list": {},
                        "run_deep_dives": [], "refresh_insider_trades": {"complete": True},
                        "refresh_listing": {"as_of": None, "fresh": False, "securities": 0},
                        "run_paper_reviews": {"reviewed": [], "failed": [], "skipped": []},
                        "run_screen": ScreenResult(screen_date="2026-12-11", universe_size=0,
                                                   shortlist_size=0)}.items():
        monkeypatch.setattr(disc, name, lambda *a, _v=value, **k: _v)


def test_a_failed_refresh_is_an_error_of_the_run(nse, cycle, monkeypatch):
    """The first failed Saturday still ranks on the deals, so no signal is dark:
    only the run's own errors can say it."""
    def refresh(weeks):
        assert weeks == 4
        return nse["refresh"](SAT_12, _down(), _down())
    monkeypatch.setattr(disc, "refresh_bulk_block", refresh)
    assert f"bulk/block deals failed: {NOT_CSV}" in disc.run_discovery_cycle(on=SAT_12)["errors"]


def test_a_good_or_a_cut_refresh_is_no_error(nse, cycle, monkeypatch):
    for client in (Client("whole"), Client("cut", cap=5)):
        monkeypatch.setattr(disc, "refresh_bulk_block",
                            lambda weeks, c=client: nse["refresh"](SAT_12, c))
        errors = disc.run_discovery_cycle(on=SAT_12)["errors"]
        assert not [e for e in errors if "bulk" in e]


def test_two_failed_saturdays_tell_the_owner_when_the_job_ends(
        hooked, nse, screen, cycle, monkeypatch):  # noqa: F811
    """The real job, cycle, fetcher, screen, record and notice; only NSE, the
    price store and the stages after the screen are faked."""
    import core.delivery.ops_alerts as oa
    monkeypatch.setattr(oa, "alert_job_zero_output", lambda *a, **kw: None)
    nse["refresh"](SAT_5, Client("good"))
    nse["refresh"](SAT_12, _down(), _down())
    monkeypatch.setattr(disc, "refresh_bulk_block",
                        lambda weeks: nse["refresh"](SAT_19, _down(), _down()))
    monkeypatch.setattr(disc, "run_screen", lambda on: screen(SAT_19))
    real = disc.run_discovery_cycle
    monkeypatch.setattr(disc, "run_discovery_cycle",
                        lambda: dict(real(on=SAT_19), deep_dives=4))      # no model is asked
    host = sched.AutomobileScheduler.__new__(sched.AutomobileScheduler)
    out = jr.run_recorded("discovery_weekly", host._discovery_weekly_job)
    assert after_job.wait_idle(20)

    why = ("bulk_block (refresh failed, deals of 2026-11-07 to 2026-12-05 cover 15 of the "
           "29 days to 2026-12-19)")
    assert out["status"] == "partial"
    assert f"bulk/block deals failed: {NOT_CSV}" in out["note"] and why in out["note"]
    (told,) = about(hooked, ENTRY)
    assert "The screen of 2026-12-18 ranked without " in told.status and why in told.status
