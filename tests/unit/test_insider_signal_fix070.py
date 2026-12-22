"""FIX-070: a Saturday run that cannot read NSE's insider list tries once more,
and a screen that still ranks without a signal says so.

What was seen (production, read-only, 22 Dec 2026): on 12 and 19 Dec at 12:30
IST NSE answered the market list with something that is not JSON
("corporates-pit-gg: Expecting value: line 2 column 1"), and answered its other
reads again within 4 minutes. Both screens ranked without `insider_buying`,
and nothing told the owner; a run whose filings are listed but unread would
even have read `ok`.

The invariants, with values worked by hand from the recorded fixture
(nse_pit_list_20261128.json, pit_studds_20261127.xml: STUDDS's promoter bought
18,501 shares for Rs 75,77,632 = 0.7577632 crore), not read back from the code:

- a list that is not read, or that names no filing, is asked for once more,
  300 seconds later, by a new client; never a third time;
- after two failures the cached filings stay and the signal is dark, as before;
- a run whose screen ranked without a signal is `partial` and names it;
- the watchdog names it right after the job, once, and again for the next
  dark screen, however old the first notice is.

NSE is a fake client behind the real fetchers; no test waits.
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta

import pandas as pd
import pytest

import core.discovery as disc
import core.discovery.screen as scr
from backend.shared.schemas.discovery import ScreenResult
from core.config import settings
from core.discovery import insider as ins
from core.discovery import signals
from core.ops.watchdog import after_job
from core.ops.watchdog import checks as C
from core.ops.watchdog import runner as R
from core.ops.watchdog.registry import load_registry
from services.scheduler.python import job_runs as jr
from services.scheduler.python import scheduler as sched
from tests.unit.ops.test_watchdog_after_job_sa034 import (  # noqa: F401 — fixtures
    about, box, hooked, ist, registry_of,
)
from tests.unit.test_insider_fetch_fix036 import (  # noqa: F401 — fixtures
    NEW_HOST, ON, STUDDS_URL, FakeNse, _row, _studds_doc, _studds_row, market, screen,
)

ENTRY = "discovery_signals_lit"
NOT_JSON = "corporates-pit-gg: Expecting value: line 2 column 1 (char 1)"


class _Html:
    """NSE's answer of 12 and 19 Dec: a body that is not JSON."""
    content = b"\n<html><body>Resource not found</body></html>"

    def json(self):
        return json.loads(self.content)


class Client(FakeNse):
    """A FakeNse with a name; `answers_html` breaks its market list only."""

    def __init__(self, name, rows=None, docs=None, answers_html=False):
        super().__init__([_studds_row()] if rows is None else rows,
                         {STUDDS_URL: _studds_doc()} if docs is None else docs)
        self.name, self.answers_html = name, answers_html

    def _req(self, url, params=None):
        if self.answers_html and url.endswith("/api/corporates-pit-gg"):
            self.asked.append(url)
            return _Html()
        return super()._req(url, params)


@pytest.fixture()
def nse(tmp_path, monkeypatch):
    """The clients NSE gives in turn (an exception: none can be made), and all
    that is opened, closed and waited for, in order."""
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "DISCOVERY_INSIDER_WINDOW_DAYS", 28)
    monkeypatch.setattr(settings, "DISCOVERY_INSIDER_MAX_DOCUMENTS", 600)
    env = {"clients": [], "log": []}

    def make():
        client = env["clients"].pop(0)
        if isinstance(client, Exception):
            env["log"].append("no client")
            raise client
        env["log"].append(f"open {client.name}")
        return client

    monkeypatch.setattr(ins, "_make_nse", make)
    monkeypatch.setattr(ins, "_close_nse", lambda c: env["log"].append(f"close {c.name}"))
    monkeypatch.setattr(ins, "_wait", lambda s: env["log"].append(f"wait {s}"), raising=False)
    return env


def _net():
    cache, why = ins.usable_insider_trades(ON)
    assert why is None
    return ins.net_by_symbol(cache, ["STUDDS", "QUIETCO"]).to_dict()


# ---------------------------------------------------------------------------
# One retry of the market list
# ---------------------------------------------------------------------------

def test_an_unreadable_list_is_asked_once_more_after_five_minutes(nse, caplog):
    """12 and 19 Dec as they would now go: the first answer is not JSON, the
    second, 300 seconds later and from a new client, is the list."""
    first, second = Client("A", answers_html=True), Client("B")
    nse["clients"] = [first, second]
    with caplog.at_level(logging.WARNING):
        summary = ins.refresh_insider_trades(ON)
    assert nse["log"] == ["open A", "close A", "wait 300", "open B", "close B"]
    assert (summary["listed"], summary["read_now"], summary["complete"], summary["error"],
            summary["list_tries"]) == (1, 1, True, None, 2)
    assert _net() == {"STUDDS": 0.7577632, "QUIETCO": 0.0}
    assert len(first.asked) == 1                  # the broken client reads no document
    said = [r.getMessage() for r in caplog.records if r.name == "core.discovery.insider"]
    assert len(said) == 1 and NOT_JSON in said[0] and "300" in said[0]


def test_two_unreadable_lists_leave_the_signal_dark_and_keep_what_was_read(nse):
    nse["clients"] = [Client("good")]
    ins.refresh_insider_trades(ON - timedelta(days=1))
    kept = ins.load_insider_trades()["filings"]
    assert len(kept) == 1
    nse["log"].clear()

    nse["clients"] = [Client("A", answers_html=True), Client("B", answers_html=True),
                      Client("C")]
    summary = ins.refresh_insider_trades(ON)
    assert nse["log"] == ["open A", "close A", "wait 300", "open B", "close B"]
    assert [c.name for c in nse["clients"]] == ["C"]            # never a third
    assert (summary["complete"], summary["error"], summary["list_tries"]) == (
        False, NOT_JSON, 2)
    assert ins.load_insider_trades()["filings"] == kept
    assert ins.usable_insider_trades(ON) == (None, f"insider_buying: {NOT_JSON}")


def test_a_list_read_at_once_is_not_asked_again(nse):
    nse["clients"] = [Client("A"), Client("B")]
    summary = ins.refresh_insider_trades(ON)
    assert nse["log"] == ["open A", "close A"]
    assert (summary["complete"], summary["list_tries"]) == (True, 1)


def test_an_unread_document_does_not_ask_for_the_list_again(nse):
    """Only the list is tried twice: a filing not read waits for next week."""
    foreign = "https://evil.example.com/corporate/xbrl/IT_1.xml"
    nse["clients"] = [Client("A", rows=[_studds_row(), _row("AAA", "9001", foreign)])]
    summary = ins.refresh_insider_trades(ON)
    assert nse["log"] == ["open A", "close A"]
    assert (summary["unread"], summary["complete"], summary["list_tries"]) == (1, False, 1)


def test_a_client_that_could_not_be_made_is_tried_again(nse):
    nse["clients"] = [ConnectionError("no cookies"), Client("B")]
    summary = ins.refresh_insider_trades(ON)
    assert nse["log"] == ["no client", "wait 300", "open B", "close B"]
    assert summary["complete"] is True and summary["error"] is None


def test_no_client_twice_is_a_named_failure(nse):
    nse["clients"] = [ConnectionError("no cookies"), ConnectionError("still none")]
    summary = ins.refresh_insider_trades(ON)
    assert nse["log"] == ["no client", "wait 300", "no client"]
    assert summary["complete"] is False
    assert summary["error"] == "ConnectionError('still none')"


@pytest.mark.parametrize("rows", [[], [{"symbol": "  ", "appId": "1"}]])
def test_a_list_without_a_filing_is_not_an_answer(nse, rows):
    """NSE listed 350 to 629 filings in every window read so far. A list with
    none, taken as read, would rank every company as one nobody traded."""
    nse["clients"] = [Client("A", rows=rows), Client("B")]
    assert ins.refresh_insider_trades(ON)["complete"] is True
    assert nse["log"] == ["open A", "close A", "wait 300", "open B", "close B"]
    assert _net() == {"STUDDS": 0.7577632, "QUIETCO": 0.0}

    nse["clients"] = [Client("C", rows=rows), Client("D", rows=rows)]
    summary = ins.refresh_insider_trades(ON)
    assert (summary["complete"], summary["listed"]) == (False, 0)
    assert ins.usable_insider_trades(ON) == (
        None, "insider_buying: NSE listed no filing from 2026-10-31 to 2026-11-28")


def test_the_real_wait_sleeps(monkeypatch):
    import time
    slept = []
    monkeypatch.setattr(time, "sleep", slept.append)
    ins._wait(300)
    assert slept == [300]


# ---------------------------------------------------------------------------
# The run says what it ranked without
# ---------------------------------------------------------------------------

def test_a_dark_signal_is_named_with_its_reason():
    checks = ["surveillance", "insider_buying: 341 of 567 filings unread (341 refused)",
              "bulk_block: bulk deals cover no day", "bulk_block: 3 block rows unreadable",
              "insider_buying_other: not this one", "float_mcap:ACME"]
    assert signals.dark_lines(["insider_buying", "bulk_block", "momentum"], checks) == [
        "insider_buying (341 of 567 filings unread (341 refused))",
        "bulk_block (bulk deals cover no day; 3 block rows unreadable)",
        "momentum"]
    assert signals.dark_lines([], checks) == [] == signals.dark_lines(None, None)


def _job(monkeypatch, result: dict) -> dict:
    import core.delivery.ops_alerts as oa
    monkeypatch.setattr(oa, "alert_job_zero_output", lambda *a, **kw: None)
    monkeypatch.setattr(disc, "run_discovery_cycle", lambda: result)
    return sched.AutomobileScheduler.__new__(sched.AutomobileScheduler)._discovery_weekly_job()


UNREAD = "insider_buying: 341 of 567 filings unread (341 refused)"


@pytest.mark.parametrize("extra, status, note", [
    # B-160's case: filings listed but unread. Nothing is in `errors`.
    ({"dark_signals": ["insider_buying"], "dark_checks": [UNREAD]}, "partial",
     "screen ranked without insider_buying (341 of 567 filings unread (341 refused))"),
    ({"dark_signals": ["insider_buying"], "dark_checks": [UNREAD], "errors": ["paper failed: x"]},
     "partial", "paper failed: x; screen ranked without insider_buying "
                "(341 of 567 filings unread (341 refused))"),
    ({"dark_signals": [], "dark_checks": ["surveillance"]}, "ok", None),
    ({"dark_signals": ["insider_buying"], "dark_checks": [UNREAD], "deep_dives": 0}, "failed",
     "no deep dive of the week's candidates"),
])
def test_a_run_that_ranked_without_a_signal_is_partial(monkeypatch, extra, status, note):
    got = _job(monkeypatch, {"candidates": 3, "deep_dives": 3, "errors": [], **extra})
    assert (got["status"], got["note"]) == (status, note)


def test_the_cycle_reports_how_often_the_list_was_asked(monkeypatch):
    monkeypatch.setattr(settings, "DISCOVERY_IPO_ENABLED", False)
    ranked = ScreenResult(screen_date="2026-12-18", universe_size=0, shortlist_size=0)
    for name, value in {"sync_recent": {}, "refresh_bulk_block": {}, "load_listing": None,
                        "refresh_action_list": {}, "run_deep_dives": [],
                        "refresh_insider_trades": {"complete": True, "list_tries": 2},
                        "refresh_listing": {"as_of": None, "fresh": False, "securities": 0},
                        "run_paper_reviews": {"reviewed": [], "failed": [], "skipped": []},
                        "run_screen": ranked}.items():
        monkeypatch.setattr(disc, name, lambda *a, _v=value, **k: _v)
    result = disc.run_discovery_cycle(on=date(2026, 12, 19))
    assert result["insider_trades"]["list_tries"] == 2


# ---------------------------------------------------------------------------
# The watchdog names it
# ---------------------------------------------------------------------------

@pytest.fixture()
def screens(tmp_path, monkeypatch):
    """write(day, dark signals, checks, ...): the screen of that day."""
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path))
    folder = tmp_path / "screens"
    folder.mkdir()

    def write(day, dark=(), checks=(), shortlist=80, universe=2183):
        rec = ScreenResult(screen_date=day, universe_size=universe, shortlist_size=shortlist,
                           dark_signals=list(dark), degraded_checks=list(checks))
        (folder / f"{day}_screen.json").write_text(rec.model_dump_json(), encoding="utf-8")
    return write


INSIDER = ["insider_buying"]
WHY = [f"insider_buying: {NOT_JSON}"]


def test_a_screen_that_ranked_without_a_signal_is_pending(screens):
    """Production's screens of 1 to 18 Dec."""
    screens("2026-12-01")
    screens("2026-12-04")
    screens("2026-12-11", INSIDER, WHY)
    res = C.run_check(ENTRY)
    assert res.state == "pending"
    assert res.detail == (f"The screen of 2026-12-11 ranked without insider_buying ({NOT_JSON}). "
                          "The other signals took its weight.")
    screens("2026-12-18", INSIDER, WHY)
    res = C.run_check(ENTRY)
    assert res.detail == (f"The screen of 2026-12-18 ranked without insider_buying ({NOT_JSON}), "
                          "as in every screen since 2026-12-11. "
                          "The other signals took its weight.")
    assert res.evidence["dark_since"] == {"insider_buying": "2026-12-11"}


def test_a_dark_run_starts_after_the_last_full_screen(screens):
    """Production's history: dark on 20 and 27 Nov, full on 1 and 4 Dec, dark
    again on 11 and 18 Dec. The run named is December's, not November's."""
    for day in ("2026-11-20", "2026-11-27", "2026-12-11", "2026-12-18"):
        screens(day, INSIDER, WHY)
    screens("2026-12-01")
    screens("2026-12-04")
    res = C.run_check(ENTRY)
    assert res.evidence["dark_since"] == {"insider_buying": "2026-12-11"}
    assert "as in every screen since 2026-12-11" in res.detail


def test_each_dark_signal_has_its_own_start(screens):
    screens("2026-12-04", ["bulk_block"], ["bulk_block: no deal cache"])
    screens("2026-12-11", ["bulk_block", "insider_buying"], ["bulk_block: no deal cache"])
    res = C.run_check(ENTRY)
    assert res.detail == ("The screen of 2026-12-11 ranked without bulk_block (no deal cache), "
                          "as in every screen since 2026-12-04; insider_buying. "
                          "The other signals took their weight.")


def test_a_screen_with_every_signal_dark_is_pending_too(screens):
    """`run_screen` then keeps no shortlist, which the guard checks skip."""
    screens("2026-12-11")
    screens("2026-12-18", ["momentum", "insider_buying"], WHY, shortlist=0)
    res = C.run_check(ENTRY)
    assert res.state == "pending"
    assert res.detail == ("The screen of 2026-12-18 ranked no stock, every signal was dark: "
                          f"momentum; insider_buying ({NOT_JSON}).")


@pytest.mark.parametrize("history", [
    [],
    [("2026-12-11",), ("2026-12-18",)],
    [("2026-12-11", INSIDER, WHY), ("2026-12-18",)],                       # lit again
    [("2026-12-11",), ("2026-12-18", (), ["surveillance"])],               # a guard, no signal
    [("2026-12-18", (), (), 0, 0)],                                        # the empty price store
    [("2026-12-11",), ("2026-12-18", (), (), 0, 0)],
])
def test_it_is_satisfied_while_the_newest_ranking_used_every_signal(screens, history):
    for args in history:
        screens(*args)
    assert C.run_check(ENTRY).state == "satisfied"


def test_an_empty_price_store_does_not_hide_the_last_dark_ranking(screens):
    screens("2026-12-11", INSIDER, WHY)
    screens("2026-12-18", (), (), 0, 0)
    res = C.run_check(ENTRY)
    assert res.state == "pending" and "2026-12-11" in res.detail


def test_the_guard_check_still_skips_a_screen_without_a_shortlist(screens):
    """Both checks read the same files; the guards ran only on a shortlist."""
    screens("2026-12-11", (), ["surveillance"])
    screens("2026-12-18", (), ["surveillance"])
    screens("2026-12-25", ["momentum"], (), shortlist=0)
    assert C.run_check("discovery_guard_sources").state == "pending"


def test_every_saturday_that_ranks_without_a_signal_is_told_once(
        hooked, screens, monkeypatch, tmp_path):  # noqa: F811
    """Told when the job ends; not again at 06:30; the next dark screen at
    once, though the first notice is 7 days old; a lit one closes it."""
    registry_of(monkeypatch, tmp_path, ENTRY)

    def mornings(first, last):
        day = date.fromisoformat(first)
        while day <= date.fromisoformat(last):
            R.run_watchdog(now=ist(day.isoformat()))
            day += timedelta(days=1)

    screens("2026-12-18", INSIDER, WHY)
    R.run_after_job("discovery_weekly", now=ist("2026-12-19", 14, 5))
    (told,) = about(hooked, ENTRY)
    assert "insider_buying" in told.status and "2026-12-18" in told.status
    assert "discovery_weekly" in told.headline and told.next_step
    mornings("2026-12-20", "2026-12-26")
    assert len(about(hooked, ENTRY)) == 1

    screens("2026-12-24", INSIDER, WHY)                       # 25 Dec is a holiday
    R.run_after_job("discovery_weekly", now=ist("2026-12-26", 14, 5))
    assert len(about(hooked, ENTRY)) == 2
    assert "2026-12-24" in about(hooked, ENTRY)[1].status
    mornings("2026-12-27", "2027-01-02")
    assert len(about(hooked, ENTRY)) == 2

    screens("2027-01-01")
    R.run_after_job("discovery_weekly", now=ist("2027-01-02", 14, 5))
    assert len(about(hooked, ENTRY)) == 2
    mornings("2027-01-03", "2027-01-04")
    assert [e.kind.rsplit("_", 1)[1] for e in about(hooked, ENTRY)][2:] == ["resolved"]


def test_a_notice_lost_after_the_job_is_told_the_next_morning(
        box, screens, monkeypatch, tmp_path):  # noqa: F811
    """A restart can lose the run after the job. The second dark screen is then
    told at the next 06:30, though the first notice is only 7 days old."""
    registry_of(monkeypatch, tmp_path, ENTRY)
    screens("2026-12-18", INSIDER, WHY)
    R.run_watchdog(now=ist("2026-12-20"))
    screens("2026-12-24", INSIDER, WHY)
    R.run_watchdog(now=ist("2026-12-27"))
    R.run_watchdog(now=ist("2026-12-28"))
    first, second = about(box, ENTRY)
    assert "2026-12-18" in first.status and "2026-12-24" in second.status


def test_a_dark_screen_nobody_replaces_is_repeated_after_two_weeks(
        box, screens, monkeypatch, tmp_path):  # noqa: F811
    registry_of(monkeypatch, tmp_path, ENTRY)
    screens("2026-12-18", INSIDER, WHY)
    told = []
    for offset in range(0, 16):
        day = date(2026, 12, 23) + timedelta(days=offset)
        before = len(about(box, ENTRY))
        R.run_watchdog(now=ist(day.isoformat()))
        told += [day.isoformat()] * (len(about(box, ENTRY)) - before)
    assert told == ["2026-12-23", "2027-01-06"]


def test_the_shipped_registry_and_config_wire_it():
    entry = {e.id: e for e in load_registry("config/milestones.yaml")}[ENTRY]
    assert (entry.kind, entry.check, entry.deadline, entry.window) == (
        "invariant", ENTRY, None, None)


# ---------------------------------------------------------------------------
# End to end
# ---------------------------------------------------------------------------

@pytest.fixture()
def saturday(screen, monkeypatch):  # noqa: F811
    """FIX-036's screen of AAA..DDD with every signal but the insider one lit;
    `clients` is what NSE answers with."""
    def compute(w, u, c, insider_cache=None):
        out = signals.compute_signals(w, u, c, insider_cache)
        lit = pd.Series({"AAA": 4.0, "BBB": 3.0, "CCC": 2.0, "DDD": 1.0})
        return {name: got if name == "insider_buying" else lit for name, got in out.items()}
    monkeypatch.setattr(scr, "compute_signals", compute)
    clients: list = []
    waits: list = []
    monkeypatch.setattr(ins, "_make_nse", lambda: clients.pop(0))
    monkeypatch.setattr(ins, "_wait", waits.append, raising=False)
    return {"clients": clients, "waits": waits}


def _insider_ddd(name) -> Client:
    """DDD's promoters bought: STUDDS's document, as DDD's."""
    url = NEW_HOST + "IT_10_WebXMLFile.xml"
    return Client(name, rows=[_row("DDD", "9010", url)],
                  docs={url: _studds_doc().replace(">STUDDS<", ">DDD<")})


def test_a_saturday_with_nse_down_tells_the_owner_when_the_job_ends(
        hooked, saturday, monkeypatch):  # noqa: F811
    """The real job, screen, record and notice; only NSE and the stages before
    and after the screen are faked."""
    import core.delivery.ops_alerts as oa
    monkeypatch.setattr(oa, "alert_job_zero_output", lambda *a, **kw: None)

    def cycle():
        ins.refresh_insider_trades(ON)
        got = scr.run_screen(on=ON)
        return {"candidates": len(got.candidates), "deep_dives": len(got.candidates),
                "dark_signals": got.dark_signals, "dark_checks": got.degraded_checks,
                "errors": []}
    monkeypatch.setattr(disc, "run_discovery_cycle", cycle)
    host = sched.AutomobileScheduler.__new__(sched.AutomobileScheduler)

    saturday["clients"][:] = [Client("A", answers_html=True), Client("B", answers_html=True)]
    out = jr.run_recorded("discovery_weekly", host._discovery_weekly_job)
    assert after_job.wait_idle(20)
    assert saturday["waits"] == [300]
    assert out["status"] == "partial" and f"insider_buying ({NOT_JSON})" in out["note"]
    (told,) = about(hooked, ENTRY)
    assert f"ranked without insider_buying ({NOT_JSON})" in told.status


def test_a_saturday_whose_second_read_works_ranks_the_signal(saturday):
    """Weights .30 .15 .15 .15 .10 and .10 for the insider signal, over .95.
    AAA..DDD rank 1, .75, .5, .25 on the other five (.85 of .95). DDD alone
    has a filing: it ranks 1 on the insider signal, the three at 0 tie at .5.
    DDD: (.25 x .85 + .10) / .95 = .3289; AAA: (.85 + .05) / .95 = .9474."""
    saturday["clients"][:] = [Client("A", answers_html=True), _insider_ddd("B")]
    ins.refresh_insider_trades(ON)
    got = scr.run_screen(on=ON)
    assert got.dark_signals == []
    composite = {c.symbol: c.composite for c in got.candidates}
    assert (composite["AAA"], composite["DDD"]) == (0.9474, 0.3289)
    assert C.run_check(ENTRY).state == "satisfied"
