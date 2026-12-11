"""SA-034 step A: the watchdog's checks for silent degradation.

Each fault shaped like 19-23 Sep 2026 is told once, and its quiet twin (no
open IPO, a holiday, an issue's first morning, a new month) not at all.
"""
from __future__ import annotations

import contextlib
import json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from core.config import settings
from core.ipo.signals import IpoSignalSnapshot, IpoSignalStore
from core.ops.watchdog import checks as C
from core.ops.watchdog.engine import evaluate
from core.ops.watchdog.registry import load_registry
from services.data.stores import api_usage, log_store, source_health

IST = ZoneInfo("Asia/Kolkata")

NEW_CHECKS = {"daily_review_ran", "backup_ran", "ipo_refresh_ran", "ipo_deep_dive_ran",
              "ipo_ladders_read", "ipo_capture_current", "sources_working",
              "api_budget_within", "balances_readable"}


def ist(day, hour=6, minute=30):
    return datetime.fromisoformat(f"{day}T{hour:02d}:{minute:02d}:00").replace(tzinfo=IST)


def utc(day, hour, minute=0):
    return ist(day, hour, minute).astimezone(timezone.utc).isoformat()


@pytest.fixture()
def box(tmp_path, monkeypatch):
    """An empty data folder and telemetry.db, with Mon 7 Dec 2026 a holiday."""
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH",
                        str(tmp_path / "telemetry.db"), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    monkeypatch.setattr(C, "_DATA_DIR", tmp_path)
    monkeypatch.setattr(api_usage, "_USAGE_FILE", tmp_path / "api_usage.json")
    monkeypatch.setattr(settings, "FEEDBACK_CRON", "30 16 * * mon-fri")
    monkeypatch.setattr(C, "_outbox_in_use", lambda: False)
    from core.intelligence.rl import nse_calendar
    monkeypatch.setattr(nse_calendar, "_NSE_HOLIDAYS", {ist("2026-12-07").date()})
    yield tmp_path
    if log_store._conn is not None:
        log_store._conn.close()
        log_store._conn = None


def at(monkeypatch, now):
    monkeypatch.setattr(C, "_now_ist", lambda: now)


def ran(job_id, day, hour, minute=0, status="ok", expected=None, produced=None):
    stamp = utc(day, hour, minute)
    assert log_store.log_job_run(
        job_id=job_id, started_at=stamp, finished_at=stamp, status=status,
        expected=json.dumps(expected) if expected else None,
        produced=json.dumps(produced) if produced else None)


# --- a due job left no run ----------------------------------------------------

def test_one_missed_backup_night_is_named_the_next_morning(box, monkeypatch):
    """SA-007 review F1: at 06:30 the older status is only 31 h old."""
    ran("data_backup_nightly", "2026-12-06", 23, 30)
    at(monkeypatch, ist("2026-12-08"))               # Monday night did not run
    result = C.run_check("backup_ran")
    assert result.state == "pending"
    assert "data_backup_nightly was due 7 Dec 23:30 IST" in result.detail
    assert result.subjects == ("data_backup_nightly",)
    ran("data_backup_nightly", "2026-12-07", 23, 30)
    assert C.run_check("backup_ran").state == "satisfied"


def test_a_backup_that_started_late_after_midnight_counts(box, monkeypatch):
    ran("data_backup_nightly", "2026-12-08", 0, 20)  # Monday's 23:30, 50 minutes late
    at(monkeypatch, ist("2026-12-08"))
    assert C.run_check("backup_ran").state == "satisfied"


def test_a_job_is_not_missing_before_its_grace(box, monkeypatch):
    ran("ipo_deep_dive", "2026-12-08", 19)
    at(monkeypatch, ist("2026-12-09", 21, 59))
    assert C.run_check("ipo_deep_dive_ran").state == "satisfied"
    at(monkeypatch, ist("2026-12-09", 22, 0))
    assert C.run_check("ipo_deep_dive_ran").state == "pending"


def test_the_daily_review_is_not_due_at_a_weekend(box, monkeypatch):
    ran("rl_daily_review", "2026-12-04", 16, 30)     # Friday
    for day in ("2026-12-05", "2026-12-06", "2026-12-07"):
        at(monkeypatch, ist(day))
        assert C.run_check("daily_review_ran").state == "satisfied", day
    at(monkeypatch, ist("2026-12-08"))               # Monday's cron fires, holiday or not
    assert C.run_check("daily_review_ran").state == "pending"


def test_a_run_its_gate_skipped_is_not_a_missed_run(box, monkeypatch):
    ran("rl_daily_review", "2026-12-08", 16, 30, status="skipped_by_gate")
    at(monkeypatch, ist("2026-12-09"))
    assert C.run_check("daily_review_ran").state == "satisfied"


def test_the_missed_ipo_slot_is_the_one_named(box, monkeypatch):
    ran("ipo_refresh_am", "2026-12-09", 8)
    ran("ipo_refresh_pm", "2026-12-08", 17, 45)      # Wednesday's pm is missing
    at(monkeypatch, ist("2026-12-10"))
    result = C.run_check("ipo_refresh_ran")
    assert result.subjects == ("ipo_refresh_pm",)
    assert "ipo_refresh_am" not in result.detail


def test_an_unreadable_history_is_unknown_not_a_missed_job(box, monkeypatch):
    at(monkeypatch, ist("2026-12-10"))
    for name in ("backup_ran", "daily_review_ran", "ipo_refresh_ran", "ipo_deep_dive_ran"):
        assert C.run_check(name).state == "unknown", name


def test_the_times_expected_are_the_schedulers(monkeypatch):
    from core.ops.watchdog import degradation
    from services.scheduler.python.scheduler import AutomobileScheduler
    sched = AutomobileScheduler()
    for job_id, trigger in degradation._job_triggers().items():
        real = sched._scheduler.get_job(job_id).trigger
        assert str(trigger) == str(real), job_id
        assert str(trigger.timezone) == str(real.timezone), job_id


# --- the refresh ran but read too little --------------------------------------

def test_a_refresh_that_read_no_ladder_is_told_with_its_counts(box, monkeypatch):
    ran("ipo_refresh_pm", "2026-12-09", 17, 45, status="partial",
        expected={"ladders": 5}, produced={"ladders": 0})
    result = C.run_check("ipo_ladders_read")
    assert result.state == "pending"
    assert "read 0 of 5 bid ladders" in result.detail


@pytest.mark.parametrize("asked,read,state", [
    (0, 0, "satisfied"),        # no open issue: nothing was asked for
    (5, 5, "satisfied"),
    (5, 3, "satisfied"),        # a few misses are not a broken read
    (5, 2, "pending"),
])
def test_the_ladder_threshold(box, asked, read, state):
    ran("ipo_refresh_pm", "2026-12-09", 17, 45,
        expected={"ladders": asked}, produced={"ladders": read})
    assert C.run_check("ipo_ladders_read").state == state


def test_only_the_newest_refresh_is_judged(box):
    ran("ipo_refresh_pm", "2026-12-09", 17, 45, status="partial",
        expected={"ladders": 5}, produced={"ladders": 0})
    ran("ipo_refresh_am", "2026-12-10", 8, expected={"ladders": 5}, produced={"ladders": 5})
    assert C.run_check("ipo_ladders_read").state == "satisfied"
    ran("ipo_refresh_pm", "2026-12-10", 17, 45, status="failed")
    assert C.run_check("ipo_ladders_read").state == "pending"


def test_the_real_refresh_job_with_every_ladder_failing_is_told(box, monkeypatch):
    """The path production takes: the real job, wrapper and refresh write the
    counts this check reads. Only NSE is replaced."""
    from services.data.fetchers import ipo, ipo_bids, nse_client
    from services.scheduler.python import job_runs
    from services.scheduler.python.scheduler import AutomobileScheduler

    today = datetime.now(IST).date()
    listed = [{"symbol": f"ISS{n}", "series": "EQ",
               "issueStartDate": (today - timedelta(days=1)).strftime("%d-%b-%Y"),
               "issueEndDate": (today + timedelta(days=1)).strftime("%d-%b-%Y")}
              for n in range(2)]

    class Lists:
        def listPastIPO(self, *a):
            return []

        def listCurrentIPO(self):
            return listed

        def listUpcomingIPO(self):
            return []

    @contextlib.contextmanager
    def refused():
        raise ConnectionError("403")
        yield

    monkeypatch.setattr(job_runs, "BEFORE_RUN_HOOKS", [])
    monkeypatch.setattr(job_runs, "AFTER_RUN_HOOKS", [])
    monkeypatch.setattr(ipo, "_make_nse_client", lambda: Lists())
    monkeypatch.setattr(nse_client, "close_nse", lambda nse: None)
    monkeypatch.setattr(ipo_bids, "nse_session", refused)
    real = ipo.refresh_ipo_cache
    monkeypatch.setattr(ipo, "refresh_ipo_cache", lambda: real(
        cache_path=str(box / "market_cache" / "ipo.json"), on=today,
        signals_dir=str(box / "ipo")))

    job_runs.run_recorded("ipo_refresh_pm", AutomobileScheduler()._ipo_refresh_job)

    result = C.run_check("ipo_ladders_read")
    assert result.state == "pending"
    assert "read 0 of 2 bid ladders" in result.detail


# --- an open issue's capture has gone stale -----------------------------------

def _book(box, symbol, captured, *, start="2026-12-08", end="2026-12-15",
          total=2.0, read_at=None, cached_total=None):
    IpoSignalStore(base_dir=str(box / "ipo")).append(IpoSignalSnapshot(
        symbol=symbol, captured_at=captured, state="open", issue_start=start,
        issue_end=end, combined={"total": total}))
    row = {"symbol": symbol, "issue_start": start, "issue_end": end,
           "bid_ladder": {"combined": {"total": total if cached_total is None
                                       else cached_total}}}
    if read_at:
        row["ladder_read_at"] = read_at
    cache = box / "market_cache" / "ipo.json"
    cache.parent.mkdir(exist_ok=True)
    cache.write_text(json.dumps({"current": [row], "upcoming": [row]}), encoding="utf-8")


def test_a_capture_two_days_old_on_an_open_issue_is_named(box, monkeypatch):
    _book(box, "SONA", utc("2026-12-09", 17, 45))
    at(monkeypatch, ist("2026-12-12"))               # Thu am, pm, Fri am, pm passed
    result = C.run_check("ipo_capture_current")
    assert result.state == "pending"
    assert "SONA (last captured 9 Dec 17:45 IST)" in result.detail
    assert result.subjects == ("SONA",)


def test_one_missed_refresh_is_not_yet_stale(box, monkeypatch):
    _book(box, "SONA", utc("2026-12-09", 8))
    at(monkeypatch, ist("2026-12-10"))               # only Wednesday's 17:45 has passed
    assert C.run_check("ipo_capture_current").state == "satisfied"


def test_a_three_day_issue_is_told_on_its_closing_morning(box, monkeypatch):
    """Most issues are open three trading days: the alert has to come while the
    final book can still be captured."""
    _book(box, "TRIO", utc("2026-12-09", 17, 45), start="2026-12-09", end="2026-12-11")
    at(monkeypatch, ist("2026-12-10"))
    assert C.run_check("ipo_capture_current").state == "satisfied"
    at(monkeypatch, ist("2026-12-11"))               # Thursday's two refreshes are missing
    assert C.run_check("ipo_capture_current").subjects == ("TRIO",)


def test_empty_answers_after_a_real_book_do_not_count_as_captures(box, monkeypatch):
    """NSE answering with no total in it is read, written and stamped like a book."""
    _book(box, "SONA", utc("2026-12-09", 17, 45))
    _book(box, "SONA", utc("2026-12-11", 17, 45), total=None,
          read_at=utc("2026-12-11", 17, 45))
    at(monkeypatch, ist("2026-12-12"))
    result = C.run_check("ipo_capture_current")
    assert result.state == "pending"
    assert "SONA (last captured 9 Dec 17:45 IST)" in result.detail


def test_an_issue_that_only_ever_answered_empty_is_told(box, monkeypatch):
    _book(box, "TRIO", utc("2026-12-09", 8), start="2026-12-09", end="2026-12-11",
          total=None, read_at=utc("2026-12-10", 17, 45))
    at(monkeypatch, ist("2026-12-10"))               # its first morning after: one refresh
    assert C.run_check("ipo_capture_current").state == "satisfied"
    at(monkeypatch, ist("2026-12-11"))
    result = C.run_check("ipo_capture_current")
    assert result.state == "pending"
    assert "TRIO (no bid figures since 9 Dec 08:00 IST)" in result.detail


@pytest.mark.parametrize("switch", ["ipo", "bid_ladder"])
def test_the_ipo_checks_are_quiet_while_the_reading_is_switched_off(box, monkeypatch, switch):
    import backend.shared.config.settings.loader as loader_mod
    _book(box, "SONA", utc("2026-12-09", 17, 45))
    ran("ipo_refresh_pm", "2026-12-09", 17, 45, status="partial",
        expected={"ladders": 5}, produced={"ladders": 0})
    if switch == "ipo":
        monkeypatch.setitem(loader_mod._YAML["ipo"], "enabled", False)
    else:
        monkeypatch.setattr(settings, "IPO_BID_LADDER_ENABLED", False)
    at(monkeypatch, ist("2026-12-12"))
    for name in ("ipo_capture_current", "ipo_ladders_read"):
        assert C.run_check(name).state == "satisfied", name


def test_a_weekend_and_a_holiday_do_not_age_a_capture(box, monkeypatch):
    _book(box, "SONA", utc("2026-12-04", 17, 45), start="2026-12-03")
    at(monkeypatch, ist("2026-12-08"))               # Sat, Sun, Mon holiday between
    assert C.run_check("ipo_capture_current").state == "satisfied"


def test_an_unchanged_book_read_again_is_current(box, monkeypatch):
    """The ledger writes no row when the figures did not move."""
    _book(box, "SONA", utc("2026-12-09", 17, 45), read_at=utc("2026-12-11", 17, 45))
    at(monkeypatch, ist("2026-12-12"))
    assert C.run_check("ipo_capture_current").state == "satisfied"


def test_a_new_book_that_never_reached_the_ledger_is_stale(box, monkeypatch):
    _book(box, "SONA", utc("2026-12-09", 17, 45), read_at=utc("2026-12-11", 17, 45),
          cached_total=9.0)
    at(monkeypatch, ist("2026-12-12"))
    assert C.run_check("ipo_capture_current").state == "pending"


def test_a_closed_issue_and_an_opening_morning_are_quiet(box, monkeypatch):
    _book(box, "NSE", utc("2026-12-01", 17, 45), start="2026-12-01", end="2026-12-03")
    at(monkeypatch, ist("2026-12-10"))
    assert C.run_check("ipo_capture_current").state == "satisfied"
    cache = box / "market_cache" / "ipo.json"        # opens today, nothing captured yet
    cache.write_text(json.dumps({"current": [
        {"symbol": "NEWCO", "issue_start": "2026-12-10", "issue_end": "2026-12-14"}]}),
        encoding="utf-8")
    assert C.run_check("ipo_capture_current").state == "satisfied"


def test_the_refresh_stamps_a_ladder_it_read_and_keeps_the_stamp_when_it_cannot(monkeypatch):
    from services.data.fetchers import ipo
    row = {"symbol": "SONA", "issue_start": "2026-12-08", "issue_end": "2026-12-15"}
    monkeypatch.setattr(ipo, "fetch_bid_ladder", lambda *a: {"combined": {"total": 2.0}})
    ipo._enrich_open_issues([row], ist("2026-12-10").date())
    stamp = row["ladder_read_at"]
    assert datetime.fromisoformat(stamp).tzinfo is not None
    monkeypatch.setattr(ipo, "fetch_bid_ladder", lambda *a: None)
    later = {"symbol": "SONA", "issue_start": "2026-12-08", "issue_end": "2026-12-15"}
    ipo._enrich_open_issues([later], ist("2026-12-11").date(), previous={"SONA": row})
    assert later["ladder_read_at"] == stamp


# --- an outside source is failing ---------------------------------------------

def calls(source, ok=0, fail=0, error="ConnectionError"):
    for _ in range(fail):
        source_health.record_source_result(source, False, error)
    for _ in range(ok):
        source_health.record_source_result(source, True)


def test_a_source_that_failed_every_call_is_named(box):
    calls("smtp", fail=12, error="OSError")
    calls("yfinance", ok=40, fail=2)
    result = C.run_check("sources_working")
    assert result.state == "pending"
    assert "smtp: 0 of 12 calls worked (OSError; no success in 30 days)" in result.detail
    assert result.subjects == ("smtp",)


def test_one_timeout_then_a_success_is_quiet(box):
    calls("tavily", ok=1, fail=1)
    assert C.run_check("sources_working").state == "satisfied"


@pytest.mark.parametrize("ok,fail,state", [
    (0, 4, "satisfied"),        # too few calls to judge
    (0, 5, "pending"),
    (5, 5, "satisfied"),        # exactly half worked
    (4, 6, "pending"),
])
def test_the_source_thresholds(box, ok, fail, state):
    calls("serper", ok=ok, fail=fail)
    assert C.run_check("sources_working").state == state


def test_a_delivery_source_is_left_to_its_own_check_while_the_outbox_runs(box, monkeypatch):
    monkeypatch.setattr(C, "_outbox_in_use", lambda: True)
    calls("smtp", fail=12)
    assert C.run_check("sources_working").state == "satisfied"


def test_no_count_at_all_is_unknown_not_healthy(box):
    assert C.run_check("sources_working").state == "unknown"


# --- budgets and balances -----------------------------------------------------

def _usage(box, month, tavily=0, serper=0):
    (box / "api_usage.json").write_text(json.dumps(
        {"month": month, "tavily": {"calls": tavily}, "serper": {"calls": serper}}),
        encoding="utf-8")


def test_a_counter_over_its_budget_is_told(box):
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    _usage(box, month, tavily=545)
    result = C.run_check("api_budget_within")
    assert result.state == "pending"
    assert "tavily: 545 calls of 500 (109%)" in result.detail


@pytest.mark.parametrize("used,state", [(399, "satisfied"), (400, "pending")])
def test_the_budget_warns_from_its_percentage(box, used, state):
    """The free plan is 1,000 credits and each of the app's searches is an
    advanced one, 2 credits: 400 searches are 80% of it."""
    _usage(box, datetime.now(timezone.utc).strftime("%Y-%m"), tavily=used)
    assert C.run_check("api_budget_within").state == state


def test_last_months_count_is_not_this_months(box):
    _usage(box, "2020-01", tavily=1090)
    assert C.run_check("api_budget_within").state == "satisfied"


def test_a_budget_set_in_config_is_the_one_applied(box, monkeypatch):
    import backend.shared.config.settings.loader as loader_mod
    monkeypatch.setitem(loader_mod._YAML["watchdog"]["degradation"], "monthly_budget",
                        {"serper": 2500})
    _usage(box, datetime.now(timezone.utc).strftime("%Y-%m"), serper=2590)
    result = C.run_check("api_budget_within")
    assert result.subjects == ("serper",)


def reading(provider, day, hour=6, status="ok"):
    assert log_store.log_budget_reading(
        provider=provider, ts=utc(day, hour, 25), status=status,
        remaining=100.0 if status == "ok" else None,
        error_type=None if status == "ok" else "http_401")


def test_two_failed_reads_make_the_balance_unknown_never_zero(box, monkeypatch):
    reading("serper", "2026-12-10")
    reading("openrouter", "2026-12-08")
    reading("openrouter", "2026-12-09", status="dark")
    at(monkeypatch, ist("2026-12-10"))
    assert C.run_check("balances_readable").state == "satisfied"      # one failed read
    reading("openrouter", "2026-12-10", status="dark")
    result = C.run_check("balances_readable")
    assert result.state == "pending"
    assert "Balance unknown (not zero)" in result.detail
    assert "http_401; last good read 8 Dec 06:25 IST" in result.detail
    assert result.subjects == ("openrouter",)


def test_a_balance_not_read_for_two_days_is_unknown(box, monkeypatch):
    reading("openrouter", "2026-12-10")
    reading("serper", "2026-12-07")
    at(monkeypatch, ist("2026-12-10"))
    assert C.run_check("balances_readable").subjects == ("serper",)


# --- one alert each, then weekly ----------------------------------------------

def _entries(*names):
    found = [e for e in load_registry("config/milestones.yaml") if e.check in names]
    assert len(found) == len(names)
    return found


def _mornings(entry, monkeypatch, days, prior=None):
    """The notices of each morning's evaluation, the state carried between them."""
    state, told = prior or {}, []
    for day in days:
        at(monkeypatch, ist(day))
        notes, state = evaluate([entry], {entry.id: C.run_check(entry.check)},
                                ist(day), state)
        told.append(len(notes))
    return told, state


def test_the_new_checks_are_all_in_the_shipped_registry_with_a_first_action():
    entries = _entries(*NEW_CHECKS)
    assert all(e.action and e.kind == "invariant" and e.deadline is None for e in entries)


def test_a_standing_fault_is_told_once_then_weekly(box, monkeypatch):
    (entry,) = _entries("ipo_ladders_read")
    ran("ipo_refresh_pm", "2026-12-09", 17, 45, status="partial",
        expected={"ladders": 5}, produced={"ladders": 0})
    days = [f"2026-12-{d}" for d in range(10, 18)]
    assert _mornings(entry, monkeypatch, days)[0] == [1, 0, 0, 0, 0, 0, 0, 1]


def test_a_second_thing_failing_is_told_without_waiting_a_week(box, monkeypatch):
    (entry,) = _entries("sources_working")
    today = datetime.now(IST).date()
    days = [(today + timedelta(days=n)).isoformat() for n in range(3)]

    calls("serper", fail=6)
    first, state = _mornings(entry, monkeypatch, days[:1])
    assert first == [1]
    calls("tavily", fail=6)
    at(monkeypatch, ist(days[1]))
    notes, state = evaluate([entry], {entry.id: C.run_check(entry.check)},
                            ist(days[1]), state)
    assert len(notes) == 1 and "tavily" in notes[0].status
    told, _ = _mornings(entry, monkeypatch, days[1:2], state)
    assert told == [0]


def test_a_thing_that_recovered_and_failed_again_is_new():
    entry = _entries("sources_working")[0]

    def fault(*names):
        return C.CheckResult("pending", ",".join(names), repeat_days=7,
                             speak_when_new=True, subjects=names)

    state, told = {}, []
    for day, result in (("2026-12-01", fault("a", "b")), ("2026-12-02", fault("b")),
                        ("2026-12-03", C.CheckResult("unknown", "x")),
                        ("2026-12-04", fault("b")), ("2026-12-05", fault("a", "b"))):
        notes, state = evaluate([entry], {entry.id: result}, ist(day), state)
        told.append(len(notes))
    # told; the same fault less; could not ask; unchanged; `a` is back
    assert told == [1, 0, 1, 0, 1]
