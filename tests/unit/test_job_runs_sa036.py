"""SA-036 — one durable outcome for every scheduled job.

Independent invariants (expected values are written out by hand from the
card and the scenario, never read back from the code under test):

- Every job the scheduler can register runs through the outcome wrapper, and
  the inventory names each of them once: a job registered any other way, or
  a new job id missing from JOB_IDS, fails here.
- A run is one history row in telemetry.db's job_runs and one entry in the
  last-run view, with when it was due, started and finished, its status, its
  counts, its error class and the deploy. Both survive a restart.
- A job that raises is recorded failed and still raises, so the scheduler's
  crash alert fires. A failed outcome write or hook never breaks the job.
- Each job says what it produced: the card's IPO refresh with 0 of 5 bid
  ladders is partial; a job its gate stopped is skipped_by_gate, not failed;
  the monthly forecast names the tickers it withheld.
- The daily review's bookkeeping cannot stop the portfolio pipeline: an
  earlier record of the same session it cannot merge (SA-004 review, probe
  R1) is counted as this run alone, and the pipeline still runs.
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

import services.data.stores.job_outcomes as jo
import services.data.stores.log_store as log_store
import services.scheduler.python.job_runs as jr
import services.scheduler.python.scheduler as sch

IST = ZoneInfo("Asia/Kolkata")
REPO = Path(__file__).resolve().parents[2]

# The 26 job ids of the card's inventory, written out by hand from the
# scheduler's registrations (scheduler.py, 28 Nov 2026), and SA-035 step A's
# provider_budget_read (29 Nov 2026): 27. FRESH-1's guest_book_daily (15 Dec 2026): 28.
EVERY_JOB = {
    "rl_daily_review", "rl_monthly_forecast", "rl_calendar_update",
    "macro_market_news", "macro_daily_news", "ledger_cleanup_weekly",
    "scorecard_monthly", "event_ingest_weekly", "research_loop_weekly",
    "preopen_shock_check", "company_events_am", "company_events_pm",
    "bhavcopy_daily_sync", "discovery_weekly", "morning_brief", "weekly_review",
    "data_backup_nightly", "atlas_universe_recompute", "atlas_cost_rollup",
    "atlas_retention", "audit_nightly", "ipo_refresh_am", "ipo_refresh_pm",
    "ipo_deep_dive", "ops_watchdog", "watch_report", "provider_budget_read",
    "guest_book_daily",
}


@pytest.fixture
def db(tmp_path, monkeypatch):
    """telemetry.db in the test's own folder, opened afresh."""
    path = tmp_path / "telemetry.db"
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH", str(path), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    yield path
    if log_store._conn is not None:
        log_store._conn.close()
        log_store._conn = None


def _rows(path: Path) -> list[dict]:
    with sqlite3.connect(str(path)) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute("SELECT * FROM job_runs ORDER BY id")]


def _entry(job_id: str) -> dict:
    return jo.load_job_outcomes()[job_id]


# --------------------------------------------------------------------------
# The inventory
# --------------------------------------------------------------------------

def _every_switch_on(monkeypatch):
    from backend.shared.config import settings as macro_settings
    for name in ("DISCOVERY_ENABLED", "DELIVERY_ENABLED", "EVENTS_ENABLED",
                 "SCORECARD_ENABLED", "RL_EVENT_INGEST_ENABLED", "RL_RESEARCH_LOOP_ENABLED"):
        monkeypatch.setattr(sch.settings, name, True, raising=False)
    monkeypatch.setattr(macro_settings, "MACRO_NEWS_ENABLED", True, raising=False)
    monkeypatch.setattr(sch.settings, "FEEDBACK_CRON", "30 16 * * mon-fri", raising=False)
    monkeypatch.setattr(sch.settings, "EVENTS_MORNING", "08:15", raising=False)
    monkeypatch.setattr(sch.settings, "EVENTS_EVENING", "18:30", raising=False)
    real_cfg = sch.cfg
    monkeypatch.setattr(sch, "cfg", lambda key, fallback=None, **kw: True
                        if key.endswith(".enabled") else real_cfg(key, fallback=fallback, **kw))


def test_the_inventory_is_the_card_list():
    assert len(jr.JOB_IDS) == len(set(jr.JOB_IDS)) == 28
    assert set(jr.JOB_IDS) == EVERY_JOB


def test_every_registered_job_is_wrapped_and_in_the_inventory(monkeypatch):
    _every_switch_on(monkeypatch)
    jobs = sch.AutomobileScheduler()._scheduler.get_jobs()
    assert {j.id for j in jobs} == EVERY_JOB
    for job in jobs:
        assert isinstance(job.func, jr.RecordedJob), job.id
        assert job.func.job_id == job.id
        assert job.func.trigger is job.trigger
        assert job.func.grace_seconds == job.misfire_grace_time


def test_the_scheduler_registers_jobs_only_through_the_wrapper():
    """A job added with the scheduler's own add_job would run unrecorded,
    even one behind a switch this suite leaves off."""
    src = (REPO / "services/scheduler/python/scheduler.py").read_text(encoding="utf-8")
    assert src.count(".add_job(") == src.count("scheduler.add_job(") == 1   # inside _add_job
    assert src.count("add_job(") == (src.count("self._add_job(")
                                     + src.count("def _add_job(") + 1)
    registered = set(re.findall(r'\bid=f?"([a-z0-9_{}]+)"', src))
    expanded = {i for i in registered if "{" not in i} | {
        i.replace("{slot}", s) for i in registered if "{slot}" in i for s in ("am", "pm")}
    assert expanded == EVERY_JOB


def test_status_lists_every_job_with_its_last_run(monkeypatch):
    import asyncio
    import services.api.routes.scheduler_api as sched_api
    monkeypatch.setattr(sched_api, "_resolve_tickers", lambda t: [])
    jo.record_job_run("morning_brief", status="ok", started_at="2026-11-30T03:20:00+00:00")
    out = asyncio.run(sched_api.scheduler_status(_owner={"user_id": "primary", "role": "owner"}))
    assert set(out["last_runs"]) == EVERY_JOB
    assert out["last_runs"]["morning_brief"]["status"] == "ok"
    assert out["last_runs"]["watch_report"] is None        # not run since the contract


# --------------------------------------------------------------------------
# The record: history row and last-run view
# --------------------------------------------------------------------------

def test_a_run_is_one_history_row_and_one_view_entry(db, monkeypatch):
    monkeypatch.setenv("RAILWAY_DEPLOYMENT_ID", "dep-123")
    monkeypatch.setenv("RAILWAY_GIT_COMMIT_SHA", "abc123def")
    jo.record_job_run("ipo_refresh_pm", status="partial",
                      scheduled_for="2026-09-23T17:45:00+05:30",
                      started_at="2026-09-23T12:15:00.5+00:00",
                      finished_at="2026-09-23T12:15:09+00:00",
                      expected={"ladders": 5}, produced={"ladders": 0},
                      note="bid ladders 0 of 5", detail={"lists": {"current": 5}})
    [row] = _rows(db)
    assert {k: row[k] for k in row if k != "id"} == {
        "job_id": "ipo_refresh_pm", "scheduled_for": "2026-09-23T17:45:00+05:30",
        "started_at": "2026-09-23T12:15:00.5+00:00",
        "finished_at": "2026-09-23T12:15:09+00:00", "status": "partial",
        "expected": '{"ladders": 5}', "produced": '{"ladders": 0}', "error_type": None,
        "note": "bid ladders 0 of 5", "deploy_id": "dep-123", "git_sha": "abc123def"}
    entry = _entry("ipo_refresh_pm")
    assert entry["produced"] == {"ladders": 0} and entry["expected"] == {"ladders": 5}
    assert (entry["deploy_id"], entry["git_sha"]) == ("dep-123", "abc123def")
    assert entry["detail"] == {"lists": {"current": 5}}


def test_off_railway_the_deploy_fields_are_empty(db, monkeypatch):
    monkeypatch.delenv("RAILWAY_DEPLOYMENT_ID", raising=False)
    monkeypatch.delenv("RAILWAY_GIT_COMMIT_SHA", raising=False)
    jo.record_job_run("ops_watchdog", status="ok", started_at="2026-11-30T01:00:00+00:00")
    [row] = _rows(db)
    assert (row["deploy_id"], row["git_sha"]) == (None, None)


def test_the_history_and_the_view_survive_a_restart(db, monkeypatch):
    jo.record_job_run("morning_brief", status="ok", started_at="2026-11-27T03:20:00+00:00")
    jo.record_job_run("morning_brief", status="failed", error_type="TimeoutError",
                      started_at="2026-11-30T03:20:00+00:00")
    log_store._conn.close()                       # the process ends...
    monkeypatch.setattr(log_store, "_conn", None)  # ...and a new one opens the volume
    rows = log_store.job_run_rows("morning_brief")
    assert [(r["status"], r["started_at"][:10]) for r in rows] == [
        ("failed", "2026-11-30"), ("ok", "2026-11-27")]
    assert json.loads(jo._OUTCOMES_PATH.read_text())["morning_brief"]["error_type"] == "TimeoutError"


def test_an_existing_telemetry_db_gains_the_table(tmp_path, monkeypatch):
    """Production's telemetry.db predates job_runs: opening it adds the table
    and keeps every earlier row."""
    path = tmp_path / "telemetry.db"
    with sqlite3.connect(str(path)) as conn:
        conn.execute("CREATE TABLE llm_calls (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                     "ts TEXT NOT NULL, caller TEXT NOT NULL, model TEXT NOT NULL, "
                     "input_tokens INTEGER NOT NULL DEFAULT 0, output_tokens INTEGER NOT NULL "
                     "DEFAULT 0, latency_ms INTEGER NOT NULL DEFAULT 0, success INTEGER NOT NULL "
                     "DEFAULT 1)")
        conn.execute("INSERT INTO llm_calls (ts, caller, model) VALUES ('t', 'c', 'm')")
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH", str(path), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    try:
        assert log_store.log_job_run(job_id="audit_nightly", started_at="s", finished_at="f",
                                     status="ok") is True
        with sqlite3.connect(str(path)) as conn:
            assert conn.execute("SELECT COUNT(*) FROM llm_calls").fetchone()[0] == 1
            assert conn.execute("SELECT job_id FROM job_runs").fetchall() == [("audit_nightly",)]
    finally:
        log_store._conn.close()
        log_store._conn = None


def test_a_dead_history_still_updates_the_view(monkeypatch):
    def broken(**row):
        raise sqlite3.OperationalError("disk I/O error")
    monkeypatch.setattr(log_store, "log_job_run", broken)
    jo.record_job_run("watch_report", status="ok", started_at="2026-11-29T14:30:00+00:00")
    assert _entry("watch_report")["status"] == "ok"


def test_an_unwritable_view_still_writes_the_history(db, monkeypatch, tmp_path):
    monkeypatch.setattr(jo, "_OUTCOMES_PATH", tmp_path)          # a directory
    jo.record_job_run("watch_report", status="ok", started_at="2026-11-29T14:30:00+00:00")
    assert [r["job_id"] for r in _rows(db)] == ["watch_report"]


def test_jobs_finishing_together_keep_each_others_entries():
    ids = [f"job_{i:02d}" for i in range(16)]
    start = threading.Barrier(len(ids))

    def write(job_id):
        start.wait()
        jo.record_job_run(job_id, status="ok", started_at="2026-11-30T00:00:00+00:00")
    threads = [threading.Thread(target=write, args=(i,)) for i in ids]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert set(jo.load_job_outcomes()) == set(ids)


def test_the_first_contract_write_replaces_the_old_daily_review_key():
    jo._OUTCOMES_PATH.parent.mkdir(parents=True, exist_ok=True)
    jo._OUTCOMES_PATH.write_text(json.dumps({"daily_review": {"produced": 20},
                                             "ipo_deep_dive": {"written": 1}}))
    jo.record_job_run("rl_daily_review", status="ok", started_at="2026-11-30T11:00:00+00:00")
    assert set(jo.load_job_outcomes()) == {"rl_daily_review", "ipo_deep_dive"}


# --------------------------------------------------------------------------
# The wrapper
# --------------------------------------------------------------------------

def test_a_raising_job_is_recorded_failed_and_still_raises():
    def boom():
        raise ValueError("NSE answered 403")
    with pytest.raises(ValueError, match="403"):
        jr.run_recorded("bhavcopy_daily_sync", boom)
    entry = _entry("bhavcopy_daily_sync")
    assert (entry["status"], entry["error_type"], entry["note"]) == (
        "failed", "ValueError", "NSE answered 403")
    assert entry["started_at"] <= entry["finished_at"]


def test_the_crash_alert_still_fires_through_the_wrapper(monkeypatch):
    """The scheduler's EVENT_JOB_ERROR listener (AUD-084 rider) hears a job
    that raises inside the wrapper; the run is recorded failed first."""
    from apscheduler.schedulers.background import BackgroundScheduler
    import core.delivery.ops_alerts as ops_alerts
    alerted = threading.Event()
    seen: list = []
    monkeypatch.setattr(ops_alerts, "alert_job_crashed",
                        lambda job_id, detail: seen.append((job_id, detail)) or alerted.set())

    def boom():
        raise RuntimeError("drill failed")

    host = sch.AutomobileScheduler.__new__(sch.AutomobileScheduler)
    bg = BackgroundScheduler(timezone="Asia/Kolkata")
    from apscheduler.events import EVENT_JOB_ERROR
    bg.add_listener(host._on_job_error, EVENT_JOB_ERROR)
    bg.add_job(jr.RecordedJob("data_backup_nightly", boom), id="data_backup_nightly")
    bg.start()
    try:
        assert alerted.wait(10)
    finally:
        bg.shutdown(wait=True)
    assert seen[0][0] == "data_backup_nightly" and "drill failed" in seen[0][1]
    assert _entry("data_backup_nightly")["status"] == "failed"


def test_a_failed_outcome_write_never_breaks_the_job(monkeypatch, tmp_path):
    def broken(**row):
        raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(log_store, "log_job_run", broken)
    monkeypatch.setattr(jo, "_OUTCOMES_PATH", tmp_path)          # a directory
    assert jr.run_recorded("macro_daily_news", lambda: jr.outcome("ok")) == {
        "status": "ok", "expected": None, "produced": None, "error_type": None,
        "note": None, "detail": {}}

    def recorder_down(*a, **kw):
        raise RuntimeError("recorder down")
    monkeypatch.setattr(jr, "record_job_run", recorder_down)
    assert jr.run_recorded("macro_daily_news", lambda: 7) == 7

    def boom():
        raise KeyError("the job's own error")
    with pytest.raises(KeyError, match="the job's own error"):
        jr.run_recorded("macro_daily_news", boom)


def test_hooks_get_the_record_and_cannot_break_the_job(monkeypatch):
    got: list[dict] = []

    def broken_hook(record):
        raise RuntimeError("witness unreachable")
    monkeypatch.setattr(jr, "AFTER_RUN_HOOKS", [broken_hook, got.append])
    assert jr.run_recorded("ops_watchdog", lambda: jr.outcome("ok", produced={"evaluated": 3})) \
        == jr.outcome("ok", produced={"evaluated": 3})
    assert (got[0]["job_id"], got[0]["status"], got[0]["produced"]) == (
        "ops_watchdog", "ok", {"evaluated": 3})


def test_the_hooks_registered_are_the_witness_and_sa034s():
    from core.ops import witness
    from core.ops.watchdog import after_job
    assert jr.BEFORE_RUN_HOOKS == [witness.job_started]
    assert jr.AFTER_RUN_HOOKS == [witness.job_finished, after_job.job_finished]


@pytest.mark.parametrize("returned, status, error_type", [
    (None, "ok", None),
    ({"status": "done"}, "failed", "InvalidOutcome"),
    ("ok", "failed", "InvalidOutcome"),
    ({"status": "skipped_by_gate", "note": "off"}, "skipped_by_gate", None),
])
def test_what_a_return_value_proves(returned, status, error_type):
    jr.run_recorded("atlas_retention", lambda: returned)
    entry = _entry("atlas_retention")
    assert (entry["status"], entry["error_type"]) == (status, error_type)


def test_by_count():
    assert [jr.by_count(5, n) for n in (0, 1, 4, 5, 6)] == [
        "failed", "partial", "partial", "ok", "ok"]
    assert jr.by_count(0, 0) == "ok"


# --------------------------------------------------------------------------
# When the run was due
# --------------------------------------------------------------------------

def _cron(**fields):
    from apscheduler.triggers.cron import CronTrigger
    return CronTrigger(timezone="Asia/Kolkata", **fields)


@pytest.mark.parametrize("fields, now, due", [
    # 16:30 review started three minutes late: due 16:30 (Mon 30 Nov 2026).
    ({"day_of_week": "mon-fri", "hour": 16, "minute": 30},
     datetime(2026, 11, 30, 16, 33, tzinfo=IST), datetime(2026, 11, 30, 16, 30, tzinfo=IST)),
    # Macro news at 9/12/15: a 12:05 start belongs to 12:00, not to 09:00.
    ({"day_of_week": "mon-fri", "hour": "9,12,15", "minute": 0},
     datetime(2026, 11, 30, 12, 5, tzinfo=IST), datetime(2026, 11, 30, 12, 0, tzinfo=IST)),
    # Several fire times inside the grace: the latest one, not the first.
    ({"minute": "*/5"},
     datetime(2026, 11, 30, 12, 7, tzinfo=IST), datetime(2026, 11, 30, 12, 5, tzinfo=IST)),
    # On the minute itself.
    ({"hour": 23, "minute": 30},
     datetime(2026, 11, 30, 23, 30, tzinfo=IST), datetime(2026, 11, 30, 23, 30, tzinfo=IST)),
    # Past the grace (1 h + 1 min here): no fire time explains the run.
    ({"day_of_week": "mon-fri", "hour": 16, "minute": 30},
     datetime(2026, 11, 30, 17, 45, tzinfo=IST), None),
    # Saturday: the weekday job was not due.
    ({"day_of_week": "mon-fri", "hour": 16, "minute": 30},
     datetime(2026, 11, 28, 16, 35, tzinfo=IST), None),
])
def test_scheduled_for_is_the_fire_time_the_run_belongs_to(fields, now, due):
    got = jr.latest_fire_time(_cron(**fields), now.astimezone(timezone.utc),
                              timedelta(seconds=3600 + 60))
    assert got == due


def test_a_registered_run_records_its_fire_time():
    jr.RecordedJob("macro_market_news", lambda: jr.outcome("ok"), _cron(minute="*"), 60)()
    entry = _entry("macro_market_news")
    due = datetime.fromisoformat(entry["scheduled_for"])
    started = datetime.fromisoformat(entry["started_at"])
    assert due <= started < due + timedelta(minutes=1)
    assert due.second == 0 and due.microsecond == 0


def test_a_run_with_no_trigger_has_no_fire_time():
    jr.run_recorded("macro_market_news", lambda: jr.outcome("ok"))
    assert _entry("macro_market_news")["scheduled_for"] is None


# --------------------------------------------------------------------------
# Each job's outcome
# --------------------------------------------------------------------------

def _host():
    return sch.AutomobileScheduler.__new__(sch.AutomobileScheduler)


def _run(job_id: str, method: str, *args) -> dict:
    """Run one job through the wrapper; a job that raises is recorded too."""
    try:
        jr.run_recorded(job_id, getattr(_host(), method), *args)
    except Exception:
        pass
    return _entry(job_id)


def _raise(exc):
    def f(*a, **kw):
        raise exc
    return f


# --- the IPO refresh: the card's 0 of 5 bid ladders ----------------------

def _five_open_issues(monkeypatch, tmp_path, ladder):
    import functools
    import core.ipo.signals as signals_mod
    import services.data.fetchers.ipo as ipo_mod

    class NSE:
        def listPastIPO(self, *a):
            return []

        def listCurrentIPO(self):
            return [{"symbol": f"OPEN{i}", "companyName": f"Open {i} Ltd", "series": "EQ",
                     "issueStartDate": "11-Aug-2026", "issueEndDate": "13-Aug-2026",
                     "issuePrice": "Rs.133 to Rs.140"} for i in range(5)]

        def listUpcomingIPO(self):
            return []

        def exit(self):
            pass
    real_store = signals_mod.IpoSignalStore
    monkeypatch.setattr(signals_mod, "IpoSignalStore",
                        lambda base_dir=None: real_store(base_dir=base_dir or str(tmp_path / "l")))
    monkeypatch.setattr(ipo_mod, "_make_nse_client", NSE)
    monkeypatch.setattr(ipo_mod, "fetch_bid_ladder", ladder)
    monkeypatch.setattr(ipo_mod, "refresh_ipo_cache", functools.partial(
        ipo_mod.refresh_ipo_cache, cache_path=str(tmp_path / "ipo.json"), on=date(2026, 8, 12)))


def test_ipo_refresh_with_0_of_5_ladders_is_partial(monkeypatch, tmp_path):
    _five_open_issues(monkeypatch, tmp_path, lambda symbol, *_: None)
    entry = _run("ipo_refresh_pm", "_ipo_refresh_job")
    assert (entry["status"], entry["expected"], entry["produced"]) == (
        "partial", {"ladders": 5}, {"ladders": 0})
    assert entry["note"] == "bid ladders 0 of 5"


def test_ipo_refresh_with_every_ladder_is_ok(monkeypatch, tmp_path):
    ladder = {"combined": {"qib": 1.0, "retail": 2.0, "total": 1.5}, "cutoff_share": 0.4}
    _five_open_issues(monkeypatch, tmp_path, lambda symbol, *_: dict(ladder, symbol=symbol))
    entry = _run("ipo_refresh_am", "_ipo_refresh_job")
    assert (entry["status"], entry["produced"]) == ("ok", {"ladders": 5})


def test_ipo_refresh_without_the_lists_is_failed(monkeypatch, tmp_path):
    import functools
    import services.data.fetchers.ipo as ipo_mod
    monkeypatch.setattr(ipo_mod, "_make_nse_client", _raise(RuntimeError("NSE 403")))
    monkeypatch.setattr(ipo_mod, "refresh_ipo_cache", functools.partial(
        ipo_mod.refresh_ipo_cache, cache_path=str(tmp_path / "ipo.json")))
    entry = _run("ipo_refresh_am", "_ipo_refresh_job")
    assert entry["status"] == "failed" and "stale cache" in entry["note"]


# --- the monthly forecast names what it withheld --------------------------

def test_the_monthly_forecast_names_its_withheld_tickers(monkeypatch):
    from types import SimpleNamespace
    from backend.shared.pipeline.no_analysis import AnalysisUnavailable
    import core.intelligence.rl.workflows.generate_forecast as gf
    env = SimpleNamespace(cycle_id="2026-12", daily_forecasts=[1] * 30, base_close=100.0,
                          weight_version_used=0)
    plan = {"OKAY": env,
            "NOANALYSIS": AnalysisUnavailable("NOANALYSIS", "automobile", "no dimension"),
            "TATAMOTORS": gf.InsufficientDataError("abstained: price source 404"),
            "BROKEN": RuntimeError("Cannot fetch base_close")}

    def fake(ticker, sector=None):
        if isinstance(plan[ticker], Exception):
            raise plan[ticker]
        return plan[ticker]
    monkeypatch.setattr(gf, "generate_forecast", fake)
    monkeypatch.setattr(sch, "get_active_tickers_with_sector",
                        lambda: [{"sym": t, "sector": "automobile"} for t in plan])
    entry = _run("rl_monthly_forecast", "_monthly_forecast_job")
    assert (entry["status"], entry["expected"], entry["produced"]) == (
        "partial", {"envelopes": 4}, {"envelopes": 1})
    assert entry["detail"]["withheld"] == ["NOANALYSIS", "TATAMOTORS"]
    assert entry["detail"]["failed"] == {"BROKEN": "RuntimeError"}
    assert entry["note"] == "withheld: NOANALYSIS, TATAMOTORS; failed: BROKEN (RuntimeError)"


def test_a_month_with_every_ticker_withheld_is_failed(monkeypatch):
    import core.intelligence.rl.workflows.generate_forecast as gf
    monkeypatch.setattr(gf, "generate_forecast", _raise(gf.InsufficientDataError("abstained")))
    monkeypatch.setattr(sch, "get_active_tickers_with_sector",
                        lambda: [{"sym": "A"}, {"sym": "B"}])
    entry = _run("rl_monthly_forecast", "_monthly_forecast_job")
    assert (entry["status"], entry["detail"]["withheld"]) == ("failed", ["A", "B"])


def test_the_forecast_log_no_longer_promises_a_retry():
    src = (REPO / "core/intelligence/rl/workflows/generate_forecast.py").read_text(
        encoding="utf-8")
    assert "Will retry on" not in src


# --- gates are skipped_by_gate, not failed --------------------------------

def test_gated_jobs_are_skipped_by_gate(monkeypatch):
    import core.delivery.brief as brief
    import core.events.feed as feed
    import core.intelligence.rl.nse_calendar as cal
    import core.intelligence.rl.workflows.preopen_check as pre
    import core.ipo.deep_dive as dd
    import core.portfolio.retention as ret
    import core.portfolio.universe as uni
    from services.data.stores import atlas_store
    monkeypatch.setattr(sch.settings, "RL_EVENT_INGEST_ENABLED", False, raising=False)
    monkeypatch.setattr(sch.settings, "RL_RESEARCH_LOOP_ENABLED", False, raising=False)
    monkeypatch.setattr(brief, "run_morning_brief", lambda: {"status": "not_trading_day"})
    monkeypatch.setattr(pre, "run_preopen_check", lambda: {"skipped": "disabled"})
    monkeypatch.setattr(dd, "run_deep_dive_sweep", lambda: {"enabled": False})
    monkeypatch.setattr(uni, "recompute_universe", lambda: {"status": "disabled"})
    monkeypatch.setattr(ret, "run_retention", lambda: {"skipped": "atlas_disabled"})
    monkeypatch.setattr(atlas_store, "enabled", lambda: False)
    monkeypatch.setattr(cal, "now_ist", lambda: datetime(2026, 11, 28, 8, 15, tzinfo=IST))
    monkeypatch.setattr(feed, "run_event_feed", _raise(AssertionError("must not run")))
    for job_id, method, args in [
        ("event_ingest_weekly", "_event_ingest_job", ()),
        ("research_loop_weekly", "_research_loop_job", ()),
        ("morning_brief", "_morning_brief_job", ()),
        ("preopen_shock_check", "_preopen_shock_check_job", ()),
        ("ipo_deep_dive", "_ipo_deep_dive_job", ()),
        ("atlas_universe_recompute", "_universe_recompute_job", ()),
        ("atlas_retention", "_retention_job", ()),
        ("atlas_cost_rollup", "_cost_rollup_job", ()),
        ("company_events_pm", "_company_events_job", ("pm",)),   # Saturday
    ]:
        entry = _run(job_id, method, *args)
        assert (entry["status"], entry["error_type"]) == ("skipped_by_gate", None), job_id
        assert entry["note"], job_id


# --- every other job: one healthy run, one short run, one crash ------------

def _stub_delivery(monkeypatch, brief=None, weekly=None, index=None):
    import core.delivery.brief as b
    import core.delivery.index_watch as iw
    import core.delivery.weekly as w
    if brief is not None:
        monkeypatch.setattr(b, "run_morning_brief", brief)
    if weekly is not None:
        monkeypatch.setattr(w, "run_weekly_review", weekly)
    if index is not None:
        monkeypatch.setattr(iw, "run_index_watch", index)


def _done(users, due):
    return lambda: {"status": "completed", "users": users, "users_due": due, "date": "d"}


@pytest.mark.parametrize("brief, status, produced", [
    (_done(2, 2), "ok", {"briefs": 2}),
    (_done(1, 2), "partial", {"briefs": 1}),
    (_done(0, 2), "failed", {"briefs": 0}),
    (_raise(RuntimeError("smtp")), "failed", None),
])
def test_morning_brief(monkeypatch, brief, status, produced):
    _stub_delivery(monkeypatch, brief=brief)
    entry = _run("morning_brief", "_morning_brief_job")
    assert (entry["status"], entry["produced"]) == (status, produced)


@pytest.mark.parametrize("index, weekly, status", [
    (lambda: {"indices": 2, "degraded": []}, _done(1, 1), "ok"),
    (lambda: {"indices": 2, "degraded": ["NIFTY 50"]}, _done(1, 1), "partial"),
    (_raise(RuntimeError("nse")), _done(1, 1), "partial"),
    (lambda: {"indices": 2, "degraded": []}, _raise(RuntimeError("store")), "failed"),
])
def test_weekly_review(monkeypatch, index, weekly, status):
    _stub_delivery(monkeypatch, weekly=weekly, index=index)
    assert _run("weekly_review", "_weekly_review_job")["status"] == status


def _bhav(monkeypatch, sync, listed):
    import services.data.fetchers.bhavcopy as bc
    import services.data.fetchers.corporate_action_list as cal
    monkeypatch.setattr(bc, "sync_recent", sync)
    monkeypatch.setattr(cal, "refresh_action_list", listed)


_SYNC_OK = {"synced": 1, "skipped": 0, "failed": [], "pruned": 0}
_LIST_OK = {"fresh": True, "rows": 3, "from": "", "to": "", "error": ""}


@pytest.mark.parametrize("sync, listed, status, note", [
    (lambda days_back: _SYNC_OK, lambda: _LIST_OK, "ok", None),
    (lambda days_back: dict(_SYNC_OK, failed=["2026-11-27"]), lambda: _LIST_OK, "partial",
     "days not synced: 2026-11-27"),
    (lambda days_back: _SYNC_OK, lambda: dict(_LIST_OK, error="actions() failed"), "partial",
     "corporate-action list: actions() failed"),
    (_raise(OSError("disk full")), lambda: _LIST_OK, "failed", "sync raised: disk full"),
])
def test_bhavcopy_sync(monkeypatch, sync, listed, status, note):
    _bhav(monkeypatch, sync, listed)
    entry = _run("bhavcopy_daily_sync", "_bhavcopy_sync_job")
    assert (entry["status"], entry["note"]) == (status, note)


@pytest.mark.parametrize("result, status", [
    ({"candidates": 3, "deep_dives": 3, "errors": []}, "ok"),
    ({"candidates": 3, "deep_dives": 3, "errors": ["paper failed: x"]}, "partial"),
    ({"candidates": 3, "deep_dives": 0, "errors": []}, "failed"),
    ({"candidates": 0, "deep_dives": 0, "errors": []}, "ok"),     # a quiet week
    (RuntimeError("screen"), "failed"),
])
def test_discovery(monkeypatch, result, status):
    import core.delivery.ops_alerts as oa
    import core.discovery as disc
    monkeypatch.setattr(oa, "alert_job_zero_output", lambda *a, **kw: None)
    monkeypatch.setattr(disc, "run_discovery_cycle",
                        _raise(result) if isinstance(result, Exception) else lambda: result)
    assert _run("discovery_weekly", "_discovery_weekly_job")["status"] == status


# FIX-047: the funnel's `shelf.added` and `paper.reviewed` are lists of symbols (shelf.py,
# paper_lane.py); the job once took int() of them and raised on every run that added an idea.
_FUNNEL = {"candidates": 12, "deep_dives": 12, "errors": [], "universe_size": 900}


@pytest.mark.parametrize("shelf, paper, added, reviewed", [
    ({"added": ["AAA", "BBB"], "displaced": [], "skipped": []},
     {"reviewed": ["CCC"], "failed": [], "skipped": []}, 2, 1),       # the real shape
    ({"added": 2}, {"reviewed": 1}, 2, 1),                           # a number still counts
    ({"added": [], "displaced": [], "skipped": []},
     {"reviewed": [], "failed": [], "skipped": []}, 0, 0),           # a quiet week
    (None, None, 0, 0),                                              # no stage reported
    ({"added": None}, {"reviewed": None}, 0, 0),
    # Defensive only: no producer returns a dict or a tuple here today.
    ({"added": {"AAA": 0.7, "BBB": 0.6, "CCC": 0.8}}, {"reviewed": ("DDD", "EEE")}, 3, 2),
])
def test_discovery_counts_what_the_funnel_returns(monkeypatch, db, shelf, paper, added, reviewed):
    """Run through the wrapper, with no swallowing: a raise here is the false "job crashed"
    alert (the scheduler's error listener pages on an exception) and a `failed` row."""
    import core.delivery.ops_alerts as oa
    import core.discovery as disc
    monkeypatch.setattr(oa, "alert_job_zero_output", lambda *a, **kw: None)
    result = dict(_FUNNEL, shelf=shelf, paper=paper)
    monkeypatch.setattr(disc, "run_discovery_cycle", lambda: result)
    jr.run_recorded("discovery_weekly", _host()._discovery_weekly_job)     # must not raise
    produced = {"candidates": 12, "deep_dives": 12, "shelf_added": added,
                "paper_reviewed": reviewed}
    entry = _entry("discovery_weekly")                                # the last-run view
    assert entry["status"] == "ok" and entry["error_type"] in (None, "")
    assert entry["produced"] == produced
    assert all(type(v) is int for v in entry["produced"].values())
    (row,) = [r for r in _rows(db) if r["job_id"] == "discovery_weekly"]   # the job table
    assert row["status"] == "ok" and not row["error_type"]
    assert json.loads(row["produced"]) == produced


_SWEEP = {"on": "2026-09-23", "enabled": True, "candidates": 2, "analysed": 2, "written": 1,
          "deduped": 1, "unread": 0, "errors": 0, "over_cap": [], "skipped": {}, "pruned": 0}


@pytest.mark.parametrize("sweep, status, expected, produced", [
    (_SWEEP, "ok", {"issues": 2}, {"issues": 2}),
    (dict(_SWEEP, deduped=0, errors=1), "partial", {"issues": 2}, {"issues": 1}),
    (dict(_SWEEP, candidates=7, over_cap=["F", "G"], written=5, deduped=0, analysed=5),
     "ok", {"issues": 5}, {"issues": 5}),
    (dict(_SWEEP, candidates=0, analysed=0, written=0, deduped=0, errors=1,
          error="cache unreadable"), "failed", None, None),
])
def test_ipo_deep_dive(monkeypatch, sweep, status, expected, produced):
    import core.ipo.deep_dive as dd
    monkeypatch.setattr(dd, "run_deep_dive_sweep", lambda: sweep)
    entry = _run("ipo_deep_dive", "_ipo_deep_dive_job")
    assert (entry["status"], entry["expected"], entry["produced"]) == (status, expected, produced)


@pytest.mark.parametrize("fetch, status", [
    (lambda self, kind: {"new_entries": 0, "iterations": 1}, "ok"),     # a quiet market
    (lambda self, kind: (_ for _ in ()).throw(RuntimeError("serper 402")), "failed"),
])
@pytest.mark.parametrize("job_id, method", [("macro_market_news", "_macro_market_news_job"),
                                            ("macro_daily_news", "_macro_daily_news_job")])
def test_macro_news(monkeypatch, fetch, status, job_id, method):
    from services.background.macro_news_fetcher import MacroNewsFetcher
    monkeypatch.setattr(MacroNewsFetcher, "__init__", lambda self: None)
    monkeypatch.setattr(MacroNewsFetcher, "fetch_and_review", fetch)
    assert _run(job_id, method)["status"] == status


@pytest.mark.parametrize("update, status", [(lambda: None, "ok"),
                                            (_raise(ValueError("no holidays")), "failed")])
def test_calendar_update(monkeypatch, update, status):
    import core.intelligence.rl.calendar_updater as cu
    monkeypatch.setattr(cu, "run_dec31_update", update)
    assert _run("rl_calendar_update", "_calendar_update_job")["status"] == status


def test_ledger_cleanup_counts_the_tickers_it_cleaned(monkeypatch, tmp_path):
    from core.intelligence.rl.stores.prediction_store import PredictionStore
    monkeypatch.setattr(sch, "_active_tickers", lambda: ["MARUTI", "BROKEN"])
    monkeypatch.setattr(sch.settings, "PREDICTION_DATA_DIR", str(tmp_path))
    real = PredictionStore.load_all_ledgers

    def load(self):
        if self.ticker == "BROKEN":
            raise ValueError("torn ledger")
        return real(self)
    monkeypatch.setattr(PredictionStore, "load_all_ledgers", load)
    entry = _run("ledger_cleanup_weekly", "_ledger_cleanup_job")
    assert (entry["status"], entry["expected"]) == ("partial", {"tickers": 2})
    assert entry["produced"]["tickers"] == 1
    assert entry["note"] == "failed: BROKEN (ValueError)"


def _scorecard(monkeypatch, build=None, evidence=None, sent=True):
    import core.delivery.channels as ch
    import core.intelligence.rl.eval.learning_evidence as le
    import core.intelligence.rl.eval.scorecard as sc
    monkeypatch.setattr(sch.settings, "RL_LEARNING_DIAGNOSTICS_ENABLED", True)
    monkeypatch.setattr(sc, "build_scorecard", build or (lambda month, tickers=None: "SC"))
    monkeypatch.setattr(sc, "save_scorecard", lambda s: Path("data/eval/x.json"))
    monkeypatch.setattr(le, "build_learning_evidence",
                        evidence or (lambda months: {"verdict": "INERT"}))
    monkeypatch.setattr(le, "save_report", lambda r: (Path("a.json"), Path("a.txt")))
    monkeypatch.setattr(le, "render_report", lambda r: "body")
    monkeypatch.setattr(sch, "build_audit_report", lambda: {})
    monkeypatch.setattr(sch, "render_audit_section", lambda r: "")
    monkeypatch.setattr(ch, "send_email", lambda subject, body: sent)


@pytest.mark.parametrize("kw, status", [
    ({}, "ok"),
    ({"sent": False}, "partial"),
    ({"evidence": _raise(RuntimeError("no rows"))}, "partial"),
    ({"build": _raise(RuntimeError("no month"))}, "failed"),
])
def test_scorecard(monkeypatch, kw, status):
    _scorecard(monkeypatch, **kw)
    assert _run("scorecard_monthly", "_scorecard_monthly_job")["status"] == status


@pytest.mark.parametrize("job_id, method, module, cls", [
    ("event_ingest_weekly", "_event_ingest_job",
     "core.intelligence.rl.agents.event_ingestor", "EventIngestor"),
    ("research_loop_weekly", "_research_loop_job",
     "core.intelligence.rl.agents.question_researcher", "QuestionResearcher"),
])
def test_weekly_dossier_loops_count_tickers(monkeypatch, job_id, method, module, cls):
    import importlib
    import core.delivery.ops_alerts as oa
    mod = importlib.import_module(module)
    monkeypatch.setattr(oa, "alert_job_zero_output", lambda *a, **kw: None)
    monkeypatch.setattr(sch, "_active_tickers", lambda: ["A", "B", "C"])

    class Fake:
        def run(self, ticker, sector):
            if ticker == "B":
                raise TimeoutError("llm")
            return 0 if job_id == "event_ingest_weekly" else {"answered": 1}
    monkeypatch.setattr(mod, cls, Fake)
    entry = _run(job_id, method)
    assert (entry["status"], entry["expected"]) == ("partial", {"tickers": 3})
    assert entry["produced"]["tickers"] == 2 and entry["error_type"] == "TimeoutError"


@pytest.mark.parametrize("result, status", [
    ({"severity": 0.2, "direction": "neutral", "flagged": [], "reforecasts": []}, "ok"),
    (RuntimeError("llm"), "failed"),
])
def test_preopen_check(monkeypatch, result, status):
    import core.intelligence.rl.workflows.preopen_check as pre
    monkeypatch.setattr(pre, "run_preopen_check",
                        _raise(result) if isinstance(result, Exception) else lambda: result)
    assert _run("preopen_shock_check", "_preopen_shock_check_job")["status"] == status


@pytest.mark.parametrize("feed_status, status", [
    ("ok", "ok"), ("partial", "partial"), ("failed", "failed"), ("disabled", "skipped_by_gate"),
    ("weird", "failed"),
])
def test_company_events(monkeypatch, feed_status, status):
    import core.events.feed as feed
    import core.intelligence.rl.nse_calendar as cal
    monkeypatch.setattr(cal, "now_ist", lambda: datetime(2026, 11, 30, 8, 15, tzinfo=IST))
    monkeypatch.setattr(feed, "run_event_feed",
                        lambda slot: {"status": feed_status, "symbols_used": 4,
                                      "events_stored": 2})
    assert _run("company_events_am", "_company_events_job", "am")["status"] == status


def test_company_events_crash_is_failed(monkeypatch):
    import core.events.feed as feed
    import core.intelligence.rl.nse_calendar as cal
    monkeypatch.setattr(cal, "now_ist", lambda: datetime(2026, 11, 30, 18, 30, tzinfo=IST))
    monkeypatch.setattr(feed, "run_event_feed", _raise(RuntimeError("store locked")))
    entry = _run("company_events_pm", "_company_events_job", "pm")
    assert (entry["status"], entry["error_type"]) == ("failed", "RuntimeError")


@pytest.mark.parametrize("target, confirmed, left_out, status", [
    ("", False, [], "ok"),             # production today: no bucket, the local archive
    ("s3://bucket", True, [], "ok"),
    ("s3://bucket", False, [], "partial"),
    # step C: a bad database left out of an otherwise good night
    ("", False, ["atlas.db"], "partial"),
    ("s3://bucket", True, ["atlas.db", "chat/chat.db"], "partial"),
])
def test_backup(monkeypatch, target, confirmed, left_out, status):
    from types import SimpleNamespace
    import services.data.backup as backup
    import services.data.offsite as offsite
    monkeypatch.setattr(offsite, "config_from_settings", lambda: SimpleNamespace(target=target))
    monkeypatch.setattr(backup, "run_backup_job", lambda: {
        "archive": "a.zip", "bytes": 10, "sha256": "x", "drill_ok": True, "drill_warnings": 0,
        "offsite_confirmed": confirmed, "offsite_reason": "no response", "pruned": 0,
        "files": 9, "not_archived": [{"path": p, "error": "DatabaseError: x"} for p in left_out]})
    entry = _run("data_backup_nightly", "_backup_job")
    assert (entry["status"], entry["produced"]) == (
        status, {"archives": 1, "offsite_copies": int(confirmed),
                 "files_not_archived": len(left_out)})
    for path in left_out:
        assert path in entry["note"]
    if status == "ok":
        assert entry["note"] is None


def test_a_backup_summary_without_step_c_fields_reads_as_before(monkeypatch):
    """A summary with no `not_archived` (the shape before step C) is not partial."""
    from types import SimpleNamespace
    import services.data.backup as backup
    import services.data.offsite as offsite
    monkeypatch.setattr(offsite, "config_from_settings", lambda: SimpleNamespace(target=""))
    monkeypatch.setattr(backup, "run_backup_job", lambda: {
        "archive": "a.zip", "bytes": 10, "offsite_confirmed": False, "pruned": 0})
    entry = _run("data_backup_nightly", "_backup_job")
    assert (entry["status"], entry["produced"]["files_not_archived"]) == ("ok", 0)


def test_a_failed_backup_drill_is_failed_and_still_pages(monkeypatch):
    import services.data.backup as backup
    monkeypatch.setattr(backup, "run_backup_job", _raise(backup.BackupError("drill failed")))
    with pytest.raises(backup.BackupError):
        jr.run_recorded("data_backup_nightly", _host()._backup_job)
    assert _entry("data_backup_nightly")["error_type"] == "BackupError"


@pytest.mark.parametrize("result, status", [
    ({"status": "ok", "instruments": 12}, "ok"),
    ({"status": "error", "error": "atlas.db locked"}, "failed"),
])
def test_universe_recompute(monkeypatch, result, status):
    import core.portfolio.universe as uni
    monkeypatch.setattr(uni, "recompute_universe", lambda: result)
    assert _run("atlas_universe_recompute", "_universe_recompute_job")["status"] == status


@pytest.mark.parametrize("result, status", [
    ({"day": "2026-11-30", "buckets": 2}, "ok"),
    ({"day": None, "buckets": 0}, "failed"),
])
def test_cost_rollup(monkeypatch, result, status):
    from services.data.stores import atlas_store
    monkeypatch.setattr(atlas_store, "enabled", lambda: True)
    monkeypatch.setattr(log_store, "rollup_cost_by_user_day", lambda: result)
    assert _run("atlas_cost_rollup", "_cost_rollup_job")["status"] == status


@pytest.mark.parametrize("result, status", [
    ({"ticker_verdicts": 3, "outbox": 0, "value_history": 1, "sessions": 0}, "ok"),
    ({"ticker_verdicts": "error", "outbox": 0, "value_history": 1, "sessions": 0}, "partial"),
])
def test_retention(monkeypatch, result, status):
    import core.portfolio.retention as ret
    monkeypatch.setattr(ret, "run_retention", lambda: result)
    assert _run("atlas_retention", "_retention_job")["status"] == status


@pytest.mark.parametrize("graded, unpriceable, breach, status", [
    (5, 0, None, "ok"),
    (3, 2, None, "partial"),
    (0, 4, None, "failed"),          # 2026-08-07's 0 of 119 shape
    (0, 0, None, "ok"),              # nothing matured
    (5, 0, RuntimeError("report"), "partial"),
])
def test_audit_nightly(monkeypatch, tmp_path, graded, unpriceable, breach, status):
    import core.audit.store as audit_store
    import core.delivery.ops_alerts as oa
    monkeypatch.setattr(sch, "grade_due", lambda d: {"graded": graded,
                                                     "skipped_unpriceable": unpriceable})
    monkeypatch.setattr(oa, "alert_job_partial_output", lambda *a, **kw: None)
    monkeypatch.setattr(sch, "_AUDIT_SUMMARY_PATH", tmp_path / "audit.json")
    monkeypatch.setattr(audit_store.AuditOutcomeStore, "load_all", lambda self: [])
    monkeypatch.setattr(sch, "build_audit_report",
                        _raise(breach) if breach else lambda: {"verdict": "OK"})
    monkeypatch.setattr(sch, "evaluate_breaches", lambda r: [])
    entry = _run("audit_nightly", "_audit_nightly_job")
    assert (entry["status"], entry["produced"]) == (status, {"graded": graded})


def test_audit_grading_crash_is_failed(monkeypatch):
    monkeypatch.setattr(sch, "grade_due", _raise(RuntimeError("ledger torn")))
    entry = _run("audit_nightly", "_audit_nightly_job")
    assert (entry["status"], entry["error_type"]) == ("failed", "RuntimeError")


@pytest.mark.parametrize("out, status", [
    ({"evaluated": 40, "notified": 1, "levels": ["warn"]}, "ok"),
    (RuntimeError("registry"), "failed"),
])
def test_watchdog(monkeypatch, out, status):
    import core.ops.watchdog.runner as runner
    monkeypatch.setattr(runner, "run_watchdog",
                        _raise(out) if isinstance(out, Exception) else lambda: out)
    assert _run("ops_watchdog", "_watchdog_job")["status"] == status


@pytest.mark.parametrize("out, status", [
    ({"listed": 39, "delivered": True, "counts": {}}, "ok"),
    ({"listed": 39, "delivered": False, "counts": {}}, "partial"),
    ({"listed": 0, "delivered": False, "counts": {}}, "ok"),
    (RuntimeError("smtp"), "failed"),
])
def test_watch_report(monkeypatch, out, status):
    import core.ops.watchdog.report as report
    monkeypatch.setattr(report, "run_watch_report",
                        _raise(out) if isinstance(out, Exception) else lambda: out)
    assert _run("watch_report", "_watch_report_job")["status"] == status


# --------------------------------------------------------------------------
# The daily review: bookkeeping that cannot stop the pipeline
# --------------------------------------------------------------------------

TODAY = datetime(2026, 10, 5, 16, 30)          # Mon 5 Oct; reviews Thu 1 Oct after Fri 2 Oct
REVIEW = "2026-10-01"


@pytest.fixture
def review(monkeypatch):
    import core.delivery.alerts as al
    import core.intelligence.rl.nse_calendar as cal
    import core.intelligence.rl.workflows.daily_review as dr
    import core.portfolio.pipeline as pl
    state = {"pipeline_calls": 0}
    monkeypatch.setattr(cal, "now_ist", lambda: TODAY)
    monkeypatch.setattr(cal, "trading_days_ago", lambda d, n: date(2026, 10, 1))
    monkeypatch.setattr(al, "emit_owner_alerts", lambda events, **kw: {"emitted": len(events)})

    def pipeline(d):
        state["pipeline_calls"] += 1
        return {"status": "completed"}
    monkeypatch.setattr(pl, "run_post_review_pipeline", pipeline)
    reviews = {"A": "completed", "B": "completed"}

    def run_review(t, d, sector=None):
        if reviews[t] == "raise":
            raise RuntimeError("down")
        return {"status": "completed", "ticker": t, "date": d.isoformat(), "data_gate": []}
    monkeypatch.setattr(dr, "run_daily_review", run_review)
    monkeypatch.setattr(sch, "get_active_tickers_with_sector",
                        lambda: [{"sym": s, "sector": "automobile"} for s in reviews])
    monkeypatch.setattr(sch, "get_disabled_tickers", lambda: [])
    state["reviews"] = reviews
    return state


def _seed_previous(record: dict, key: str = "rl_daily_review") -> None:
    jo._OUTCOMES_PATH.parent.mkdir(parents=True, exist_ok=True)
    entry = {"status": "partial", "detail": record} if key == "rl_daily_review" else record
    jo._OUTCOMES_PATH.write_text(json.dumps({key: entry}))


_FRIDAY = {"review_date": REVIEW, "runs": 1,
           "by_ticker": {"A": {"outcome": "completed", "reason": "", "attempts": 1},
                         "B": {"outcome": "failed", "reason": "down", "attempts": 1}}}


@pytest.mark.parametrize("bad, this_run_b", [
    ({"by_ticker": {"A": {"outcome": "completed", "attempts": [1]},
                    "B": {"outcome": "failed", "attempts": 1}}}, "completed"),
    ({"runs": "two"}, "completed"),
    # An outcome given as a list is read only when this run's review failed.
    ({"by_ticker": {"A": {"outcome": ["completed"], "attempts": 1},
                    "B": {"outcome": "failed", "attempts": 1}}}, "completed"),
])
def test_probe_r1_a_record_that_cannot_merge_never_stops_the_pipeline(
        review, caplog, bad, this_run_b):
    """SA-004 review F1, probe R1: Friday's record for Thursday is valid JSON
    with a wrong type. Monday's run reviews Thursday again; before SA-036 the
    merge raised before the alerts, the pipeline and the outcome write."""
    if "by_ticker" in bad and isinstance(bad["by_ticker"]["A"]["outcome"], list):
        review["reviews"]["A"] = "raise"
    _seed_previous({**_FRIDAY, **bad})
    with caplog.at_level("WARNING", logger=sch.__name__):
        sch.AutomobileScheduler()._scheduler.get_job("rl_daily_review").func()
    assert review["pipeline_calls"] == 1
    entry = _entry("rl_daily_review")
    assert entry["detail"]["runs"] == 1                      # counted as this run alone
    assert entry["detail"]["retried"] == []
    assert entry["detail"]["pipeline_status"] == "completed"
    assert any("counting this run alone" in r.getMessage() for r in caplog.records)


def test_a_mergeable_record_still_merges(review):
    _seed_previous(_FRIDAY)
    sch.AutomobileScheduler()._scheduler.get_job("rl_daily_review").func()
    entry = _entry("rl_daily_review")
    assert (entry["detail"]["runs"], entry["detail"]["attempted"]) == (2, 4)
    assert (entry["status"], entry["produced"]) == ("ok", {"reviews": 2})


def test_a_pre_contract_record_of_the_same_session_still_merges(review):
    """The first run after the deploy reads the old key once, then drops it."""
    _seed_previous(_FRIDAY, key="daily_review")
    sch.AutomobileScheduler()._scheduler.get_job("rl_daily_review").func()
    assert _entry("rl_daily_review")["detail"]["runs"] == 2
    assert "daily_review" not in jo.load_job_outcomes()


def test_the_review_records_its_counts_and_missing_tickers(review, monkeypatch):
    class Clock(datetime):            # the wrapper's clock: Mon 5 Oct, 16:31:20 IST
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 10, 5, 11, 1, 20, tzinfo=timezone.utc)
    monkeypatch.setattr(jr, "datetime", Clock)
    review["reviews"]["B"] = "raise"
    sch.AutomobileScheduler()._scheduler.get_job("rl_daily_review").func()
    entry = _entry("rl_daily_review")
    assert (entry["status"], entry["expected"], entry["produced"]) == (
        "partial", {"reviews": 2}, {"reviews": 1})
    assert entry["note"] == "missing: failed exception: RuntimeError: B"
    assert datetime.fromisoformat(entry["scheduled_for"]) == datetime(2026, 10, 5, 16, 30,
                                                                     tzinfo=IST)
    assert entry["started_at"] == "2026-10-05T11:01:20+00:00"
