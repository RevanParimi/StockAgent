"""SA-041: GET /ops/status, one read-only verdict on production.

Independent invariants (times and limits are written out by hand from the card
and the design's section 6, never read back from the code under test):

- A healthy day is GREEN, with nothing said. Each incident of the design is the
  colour the card gives it, and its quiet twin stays GREEN.
- With any critical job's last run missing, no hour from Wednesday to Sunday is
  GREEN; it is RED from 3 hours after the job was due until 24 hours after.
- A part that cannot be read is never GREEN, and is named.
- Nothing is written, no job is started, no thread is made.
- No email, user id, prompt, message or token gets out, from any store.
- The route admits the exact token and an owner's session. Everyone else is
  refused, whatever AUTH_REQUIRED says, and learns nothing.
- The witness's status check is pinged unless the verdict is RED.

The stores are the real ones, in a temporary folder. One test starts four
threads (the route under load); the others start none of their own.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from core.config import settings
from core.ipo.signals import IpoSignalSnapshot, IpoSignalStore
from core.ops import background_owner, status, witness
from core.ops.watchdog import checks as C
from core.ops.watchdog import report as watch_report
from core.ops.watchdog import runner
from services.api.routes import ops_api
from services.data.stores import api_usage, log_store, user_store

REPO = Path(__file__).resolve().parents[3]
IST = ZoneInfo("Asia/Kolkata")
NOON = datetime(2026, 12, 10, 12, 0, tzinfo=IST)                # a Thursday

DAILY, WEEKDAYS, SUNDAY = range(7), range(5), (6,)
# The ten jobs the card calls critical, and when each is due (IST).
CRITICAL = {
    "ops_watchdog": (DAILY, 6, 30),
    "ipo_refresh_am": (DAILY, 8, 0),
    "morning_brief": (WEEKDAYS, 8, 50),
    "rl_daily_review": (WEEKDAYS, 16, 30),
    "ipo_refresh_pm": (DAILY, 17, 45),
    "weekly_review": (SUNDAY, 18, 0),
    "bhavcopy_daily_sync": (WEEKDAYS, 19, 0),
    "ipo_deep_dive": (DAILY, 19, 0),
    "data_backup_nightly": (DAILY, 23, 30),
    "audit_nightly": (DAILY, 23, 45),
}


def ist(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=IST)


def utc(at: datetime) -> str:
    return at.astimezone(timezone.utc).isoformat()


def dues(job_id: str, start: datetime, end: datetime) -> list[datetime]:
    """Every time `job_id` was due from `start` to `end`, oldest first."""
    days, hour, minute = CRITICAL[job_id]
    first = start.replace(hour=hour, minute=minute, second=0, microsecond=0)
    every = [first + timedelta(days=n) for n in range((end - start).days + 2)]
    return [at for at in every if start <= at <= end and at.weekday() in days]


class World:
    """The app's own stores in a temporary folder, filled like a healthy box."""

    def __init__(self, folder: Path, monkeypatch) -> None:
        self.folder, self.monkeypatch = folder, monkeypatch
        self.now = NOON
        self.jobs_run = False           # does a worker run the scheduled jobs? (SA-029)

    def at(self, now: datetime) -> "World":
        self.now = now
        self.monkeypatch.setattr(C, "_now_ist", lambda: self.now)
        if self.jobs_run:
            self.owner()
        return self

    def owner(self, **changes) -> None:
        """The record the worker that runs the jobs writes every half minute."""
        self.write("ops/background_owner.json", {
            "schema": 1, "pid": 7, "host": "box", "deploy": "d1",
            "since": utc(self.now - timedelta(days=1)),
            "beat_at": utc(self.now - timedelta(seconds=20)), "scheduler": "running", "jobs": {},
            "losses": [], "second_owner_at": None, "stopped_at": None, **changes})

    def sql(self, statement: str, args: tuple = ()) -> list:
        conn = log_store._get_conn()
        with conn:
            return conn.execute(statement, args).fetchall()

    def ran(self, job_id: str, at: datetime, run_status: str = "ok", *, expected=None,
            produced=None, error_type=None, note=None) -> None:
        assert log_store.log_job_run(
            job_id=job_id, started_at=utc(at + timedelta(seconds=10)),
            finished_at=utc(at + timedelta(minutes=2)), status=run_status,
            expected=json.dumps(expected) if expected is not None else None,
            produced=json.dumps(produced) if produced is not None else None,
            error_type=error_type, note=note)

    def forget_last_run(self, job_id: str) -> None:
        self.sql("DELETE FROM job_runs WHERE id = "
                 "(SELECT MAX(id) FROM job_runs WHERE job_id = ?)", (job_id,))

    def source(self, name: str, ok: int, fail: int, *, day: datetime | None = None,
               error: str | None = None) -> None:
        day = day or self.now
        self.sql("INSERT OR REPLACE INTO source_health_day "
                 "(day, source, ok, fail, last_ok_at, last_fail_at, last_error_type) "
                 "VALUES (?, ?, ?, ?, ?, ?, ?)",
                 (day.date().isoformat(), name, ok, fail, utc(day) if ok else None,
                  utc(day) if fail else None, error if fail else None))

    def balance(self, provider: str, at: datetime, remaining: float | None,
                usage: float | None = None, read: str = "ok") -> None:
        assert log_store.log_budget_reading(
            provider=provider, ts=utc(at), status=read, remaining=remaining,
            unit="usd" if provider == "openrouter" else "credits", usage_total=usage,
            error_type=None if read == "ok" else "ReadTimeout")

    def balances(self, usd: float = 20.0, per_day: float = 0.40) -> None:
        """Five mornings of readings, the last one today's."""
        self.sql("DELETE FROM budget_readings")
        for back in range(4, -1, -1):
            at = self.now.replace(hour=6, minute=25) - timedelta(days=back)
            self.balance("openrouter", at, usd + per_day * back, 10 - per_day * back)
            self.balance("serper", at, 40_000 + 100 * back)

    def write(self, path: str, data: object) -> None:
        target = self.folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")

    def alerts(self, **entries: dict) -> None:
        self.write("watchdog_state.json", {"entries": entries, "watches": {}})

    def issue(self, symbol: str, captured: datetime | None, *, start: str, end: str) -> None:
        """One open IPO, captured last at `captured`."""
        if captured:
            IpoSignalStore(base_dir=str(self.folder / "ipo")).append(IpoSignalSnapshot(
                symbol=symbol, captured_at=utc(captured), state="open", issue_start=start,
                issue_end=end, combined={"total": 2.0}))
        row = {"symbol": symbol, "issue_start": start, "issue_end": end,
               "bid_ladder": {"combined": {"total": 2.0}}}
        self.write("market_cache/ipo.json", {"current": [row], "upcoming": []})

    def files_until(self, now: datetime) -> None:
        """What the 19:00 price job and the 08:50 brief left in the last week."""
        for due in dues("bhavcopy_daily_sync", now - timedelta(days=7), now):
            self.write(f"bhavcopy/{due:%Y-%m-%d}.parquet", "x")
        for due in dues("morning_brief", now - timedelta(days=7), now):
            self.write(f"portfolio/primary/briefs/{due:%Y-%m-%d}.json", {})

    def healthy(self, now: datetime = NOON) -> "World":
        self.jobs_run = True
        self.at(now)
        for job_id, trigger in status._triggers().items():
            if job_id in CRITICAL:
                for due in dues(job_id, now - timedelta(days=8), now):
                    self.ran(job_id, due)
            elif (due := status._last_due(trigger, now)) is not None:
                self.ran(job_id, due)
        for back in (1, 0):
            for name in settings.SOURCE_HEALTH_SOURCES:
                self.source(name, 8, 0, day=now - timedelta(days=back))
        self.history_loaded()
        self.balances()
        self.files_until(now)
        self.write("market_cache/ipo.json", {"current": [], "upcoming": []})
        self.write("api_usage.json", {"month": f"{now:%Y-%m}", "tavily": {"calls": 40}})
        self.write("backups/backup_status.json",
                   {"drill": {"ok": True, "warnings": []}, "offsite": {"confirmed": False}})
        self.alerts(volume_free_space={"last_state": "satisfied", "last_level": "resolved",
                                       "last_notified_date": "2026-11-30"})
        return self

    def history_loaded(self) -> None:
        self.signature("", "(history loaded)", None, self.now - timedelta(days=9), seeded=1)

    def signature(self, logger: str, sig: str, error: str | None, first: datetime,
                  seeded: int = 0) -> None:
        self.sql("INSERT INTO error_signatures (logger, sig, error_type, first_seen, last_seen, "
                 "count, seeded) VALUES (?, ?, ?, ?, ?, 3, ?)",
                 (logger, sig, error, utc(first), utc(first), seeded))

    def verdict(self) -> str:
        return status.build_status()["verdict"]

    def told(self) -> tuple[str, list[str]]:
        """(verdict, its reasons)."""
        report = status.build_status()
        return report["verdict"], [r["line"] for r in report["reasons"]]


@pytest.fixture()
def world(tmp_path, monkeypatch):
    folder = tmp_path / "box"
    folder.mkdir()
    monkeypatch.setattr(settings, "TELEMETRY_DB_PATH", str(folder / "telemetry.db"))
    monkeypatch.setattr(log_store, "_conn", None)
    monkeypatch.setattr(C, "_DATA_DIR", folder)
    monkeypatch.setattr(api_usage, "_USAGE_FILE", folder / "api_usage.json")
    monkeypatch.setattr(runner, "_STATE_PATH", folder / "watchdog_state.json")
    monkeypatch.setattr(background_owner, "RECORD_PATH", folder / "ops" / "background_owner.json")
    monkeypatch.setattr(watch_report, "_REPORT_PATH", folder / "ops" / "watch_report.json")
    monkeypatch.setattr(settings, "DISCOVERY_BHAVCOPY_DIR", str(folder / "bhavcopy"))
    monkeypatch.setattr(settings, "PORTFOLIO_DATA_DIR", str(folder / "portfolio"))
    from core.intelligence.rl import nse_calendar
    monkeypatch.setattr(nse_calendar, "_NSE_HOLIDAYS", set())
    status._triggers.cache_clear()
    yield World(folder, monkeypatch).at(NOON)
    status._triggers.cache_clear()
    if log_store._conn is not None:
        log_store._conn.close()
        log_store._conn = None


# ---------------------------------------------------------------------------
# GREEN, and never GREEN with a critical job missing
# ---------------------------------------------------------------------------

def test_a_healthy_day_is_green_with_nothing_said(world):
    report = world.healthy() and status.build_status()
    assert (report["verdict"], report["reasons"]) == ("GREEN", [])
    assert {j["id"] for j in report["jobs"] if j["critical"]} == set(CRITICAL)
    assert all(j["state"] in ("ok", "off", "not_due") for j in report["jobs"])
    assert report["schema"] == 1


def test_the_times_written_here_are_the_ones_the_scheduler_uses():
    from services.scheduler.python.scheduler import registered_triggers
    triggers = registered_triggers()
    start, end = ist("2026-12-09T00:00"), ist("2026-12-16T00:00")
    for job_id in CRITICAL:
        found, at = [], triggers[job_id].get_next_fire_time(None, start)
        while at <= end:
            found.append(at)
            at = triggers[job_id].get_next_fire_time(at, at + timedelta(seconds=1))
        assert found == dues(job_id, start, end), job_id


def test_no_hour_is_green_while_a_critical_job_is_missing(world):
    """Wednesday to Sunday, every hour. A healthy box is GREEN each time; take
    away any one critical job's last run, and it is not. From 3 hours after it was
    due until 24 hours after, it is RED."""
    start, end = ist("2026-12-09T00:45"), ist("2026-12-13T23:55")
    world.healthy(start)
    played, now = start, start
    red = 0
    while now <= end:
        world.at(now)
        for job_id in CRITICAL:
            for due in dues(job_id, played + timedelta(seconds=1), now):
                world.ran(job_id, due)
        world.files_until(now)
        for other, trigger in status._triggers().items():
            if other not in CRITICAL:
                due = status._last_due(trigger, now)
                if due and due > played:
                    world.ran(other, due)
        if now.hour == 6:
            world.balances()
        assert world.told() == ("GREEN", []), now
        for job_id in CRITICAL:
            last = dues(job_id, now - timedelta(days=8), now)[-1]
            row = world.sql("SELECT * FROM job_runs WHERE job_id = ? ORDER BY id DESC LIMIT 1",
                            (job_id,))[0]
            world.forget_last_run(job_id)
            reasons: list[tuple[str, str]] = []
            status._jobs(now, lambda level, line: reasons.append((level, line)))
            assert [r for r in reasons if job_id in r[1]], (job_id, now)
            late = timedelta(hours=3) <= now - last < timedelta(hours=24)
            assert ("RED" in {level for level, _ in reasons}) is late, (job_id, now)
            red += late
            world.sql(f"INSERT INTO job_runs VALUES ({', '.join('?' * len(row))})", row)
        played, now = now, now + timedelta(hours=1)
    assert red > 250                                             # the RED half was reached


def test_the_verdict_itself_is_red_for_each_missing_job(world):
    """The same through the whole report, once for each job."""
    world.healthy()
    for job_id in CRITICAL:
        now = dues(job_id, NOON - timedelta(days=8), NOON)[-1] + timedelta(hours=4)
        world.at(now)
        world.sql("DELETE FROM job_runs WHERE job_id = ?", (job_id,))
        verdict, reasons = world.told()
        assert verdict == "RED", job_id
        assert any(f"job {job_id}: was due" in r and "left no run" in r for r in reasons)


def test_a_failed_weekly_job_is_red_for_a_day_then_amber_until_it_works(world):
    world.healthy(ist("2026-12-14T12:00"))
    sunday = ist("2026-12-13T18:00")
    world.sql("DELETE FROM job_runs WHERE job_id = 'weekly_review'")
    world.ran("weekly_review", sunday, "failed", error_type="ValueError")
    verdict, reasons = world.told()
    assert verdict == "RED"
    assert reasons == ["job weekly_review: due 13 Dec 18:00 IST ended failed:ValueError"]
    levels = []
    for now in ("2026-12-14T17:59", "2026-12-14T18:01", "2026-12-19T12:00"):
        told: list[str] = []
        status._jobs(ist(now), lambda level, line: told.append(level)
                     if "weekly_review" in line else None)
        levels.append(told)
    assert levels == [["RED"], ["AMBER"], ["AMBER"]]
    world.ran("weekly_review", ist("2026-12-14T10:00"))          # run again by hand
    assert world.told() == ("GREEN", [])


def test_a_bad_rerun_after_a_good_run_is_still_said(world):
    world.healthy().ran("ipo_refresh_am", ist("2026-12-10T10:00"), "failed",
                        error_type="KeyError")
    verdict, reasons = world.told()
    assert verdict == "AMBER"
    assert reasons == ["job ipo_refresh_am: ran, then a later run ended failed:KeyError"]


def test_a_job_outside_the_ten_is_never_red_and_is_said_for_a_week(world):
    world.healthy()
    world.sql("DELETE FROM job_runs WHERE job_id = 'discovery_weekly'")
    world.ran("discovery_weekly", ist("2026-12-05T12:30"), "failed", error_type="OSError")
    assert world.verdict() == "AMBER"
    told = []
    status._jobs(ist("2026-12-12T12:29"), lambda level, line: told.append((level, line)))
    assert [level for level, line in told if "discovery_weekly" in line] == ["AMBER"]
    world.sql("DELETE FROM job_runs WHERE job_id = 'scorecard_monthly'")
    world.ran("discovery_weekly", ist("2026-12-06T12:30"))
    world.ran("scorecard_monthly", ist("2026-12-01T02:00"), "partial")  # 9 days ago
    assert world.told() == ("GREEN", [])


def test_a_critical_job_that_is_not_scheduled_is_not_green(world, monkeypatch):
    """A broken FEEDBACK_CRON leaves the daily review unscheduled."""
    world.healthy()
    monkeypatch.setattr(settings, "FEEDBACK_CRON", "not a cron")
    status._triggers.cache_clear()
    verdict, reasons = world.told()
    assert verdict == "AMBER"
    assert reasons == ["job rl_daily_review: not scheduled, though ops.witness.checks names it"]


def test_an_empty_or_wrong_list_of_critical_jobs_is_not_green(world, monkeypatch):
    world.healthy()
    monkeypatch.setattr(settings, "WITNESS_CHECKS", {})
    assert world.verdict() == "AMBER"
    monkeypatch.setattr(settings, "WITNESS_CHECKS", {**dict.fromkeys(CRITICAL, "x"), "typo": "x"})
    verdict, reasons = world.told()
    assert (verdict, reasons) == ("AMBER", ["jobs: not a job: typo (ops.witness.checks)"])


# ---------------------------------------------------------------------------
# The design's section 6: each incident, and its quiet twin
# ---------------------------------------------------------------------------

def test_mail_refused_on_every_send(world):
    world.healthy().source("smtp", 0, 5, error="OSError")
    verdict, reasons = world.told()
    assert verdict == "RED"
    assert reasons == ["source smtp: 0 of 5 calls worked today (OSError)"]


def test_mail_refused_before_there_were_five_sends_is_already_amber(world):
    world.healthy()
    world.source("smtp", 0, 1, day=NOON - timedelta(days=1), error="OSError")
    world.source("smtp", 0, 1, error="OSError")
    assert world.verdict() == "AMBER"


def test_quiet_twin_one_mail_timeout_then_success(world):
    world.healthy().source("smtp", 1, 1, error="TimeoutError")
    assert world.told() == ("GREEN", [])


def test_the_bid_ladders_all_fail_at_1745(world):
    world.healthy(ist("2026-12-10T18:15"))
    world.forget_last_run("ipo_refresh_pm")
    world.ran("ipo_refresh_pm", ist("2026-12-10T17:45"), "partial",
              expected={"ladders": 5}, produced={"ladders": 0})
    world.source("nse.bid_ladder", 5, 5, error="AttributeError")  # the 08:00 ones worked
    verdict, reasons = world.told()
    assert verdict == "AMBER"
    assert reasons == ["job ipo_refresh_pm: due 10 Dec 17:45 IST ended partial:ladders 0/5"]
    world.source("nse.bid_ladder", 0, 10, error="AttributeError")  # both slots failed
    assert world.verdict() == "RED"


def test_quiet_twin_no_open_issue_so_no_ladder_was_due(world):
    world.healthy(ist("2026-12-10T18:15"))
    world.forget_last_run("ipo_refresh_pm")
    world.ran("ipo_refresh_pm", ist("2026-12-10T17:45"), expected={"ladders": 0},
              produced={"ladders": 0})
    assert world.told() == ("GREEN", [])


def test_a_capture_three_days_old_on_an_open_issue(world):
    world.healthy().issue("SONA", ist("2026-12-07T14:00"), start="2026-12-04", end="2026-12-11")
    verdict, reasons = world.told()
    assert verdict == "AMBER"
    assert reasons == ["ipo SONA: open, and its demand figures stopped at 7 Dec 14:00 IST"]


def test_an_open_issue_whose_answers_never_held_a_figure(world):
    """Judged from the first answer with no total: the fresh ones after it, each
    different and none with a total, hide nothing."""
    world.healthy().issue("SONA", None, start="2026-12-04", end="2026-12-14")
    store = IpoSignalStore(base_dir=str(world.folder / "ipo"))
    for back in (3, 2, 1, 0):
        assert store.append(IpoSignalSnapshot(             # an identical one is not stored
            symbol="SONA", captured_at=utc(NOON - timedelta(days=back, hours=1)), state="open",
            issue_start="2026-12-04", issue_end="2026-12-14", combined={"qib": float(back)}))
    assert world.told() == ("AMBER", ["ipo SONA: open, and its demand figures stopped at "
                                      "7 Dec 11:00 IST"])


def test_quiet_twin_an_issues_opening_morning(world):
    world.healthy(ist("2026-12-10T07:30")).issue("SONA", None, start="2026-12-10",
                                                 end="2026-12-14")
    assert world.told() == ("GREEN", [])
    report = status.build_status()
    assert report["freshness"]["ipo"]["open"] == [
        {"symbol": "SONA", "captured": None, "has_book": False, "stale": False}]


def test_a_deploy_lands_on_the_1900_deep_dive(world):
    world.healthy(ist("2026-12-10T19:15"))
    world.forget_last_run("ipo_deep_dive")
    assert world.told() == ("AMBER", ["job ipo_deep_dive: no result yet for 10 Dec 19:00 IST; "
                                      "it may still be running"])
    world.at(ist("2026-12-10T22:00"))
    assert world.told() == ("RED", ["job ipo_deep_dive: was due 10 Dec 19:00 IST "
                                    "and left no run"])


def test_quiet_twin_a_job_its_gate_or_a_holiday_stopped(world):
    world.healthy(ist("2026-12-10T22:15"))
    for job_id in ("ipo_deep_dive", "rl_daily_review"):
        world.forget_last_run(job_id)
        world.ran(job_id, dues(job_id, NOON, world.now)[-1], "skipped_by_gate")
    report = status.build_status()
    assert (report["verdict"], report["reasons"]) == ("GREEN", [])
    assert {j["id"] for j in report["jobs"] if j["state"] == "skipped"} == {
        "ipo_deep_dive", "rl_daily_review"}


@pytest.mark.parametrize("usd,per_day,verdict", [
    (0.97, 0.40, "AMBER"),         # the design's case: 2.4 days
    (0.79, 0.40, "RED"),           # under 2 days
    (0.0, 0.40, "RED"),            # nothing left
    (1.90, 0.10, "AMBER"),         # 19 days, but under SA-035's $2 line
    (20.0, 0.40, "GREEN"),
])
def test_the_openrouter_balance(world, usd, per_day, verdict):
    world.healthy().balances(usd, per_day)
    found, reasons = world.told()
    assert found == verdict
    assert len(reasons) == (verdict != "GREEN")
    if usd == 0.97:
        assert reasons == ["balance openrouter: 0.97 USD left, 2.4 days"]


def test_a_report_never_reads_a_balance_from_the_provider(world, monkeypatch):
    """SA-035's rule: only the 06:25 job asks OpenRouter and Serper. The report
    judges the recorded readings, also when none is fresh, and asks no one."""
    from core.ops import provider_budget
    asked: list[str] = []
    for name in ("read_openrouter", "read_serper", "run_budget_read", "run_serper_read",
                 "_request", "_notify", "_record_and_warn"):
        monkeypatch.setattr(provider_budget, name,
                            lambda *_a, _name=name, **_k: asked.append(_name))
    world.healthy().balances(0.79, 0.40)
    assert status.build_status()["verdict"] == "RED"
    world.sql("DELETE FROM budget_readings")
    report = status.build_status()
    assert [b["state"] for b in report["budgets"]["balances"]] == ["unknown", "unknown"]
    assert report["verdict"] == "AMBER"
    assert asked == []


def test_quiet_twin_a_dark_balance_read_is_not_zero_dollars(world):
    world.healthy()
    world.sql("DELETE FROM budget_readings WHERE ts >= ?", (utc(NOON.replace(hour=0)),))
    for provider in ("openrouter", "serper"):
        world.balance(provider, NOON.replace(hour=6, minute=25), None, read="dark")
    report = status.build_status()
    assert (report["verdict"], report["reasons"]) == ("GREEN", [])
    # Yesterday's good read still counts, with its own time.
    assert [b["remaining"] for b in report["budgets"]["balances"]] == [20.4, 40_100]
    assert report["budgets"]["balances"][0]["read_at"].startswith("2026-12-09T06:25")


def test_a_balance_nobody_can_read_is_unknown_never_zero(world):
    world.healthy().sql("DELETE FROM budget_readings")
    for back in (3, 2, 1, 0):
        for provider in ("openrouter", "serper"):
            world.balance(provider, NOON.replace(hour=6) - timedelta(days=back), None, read="dark")
    report = status.build_status()
    assert report["verdict"] == "AMBER"
    assert [r["line"] for r in report["reasons"]] == [
        "balance openrouter: the last 2 reads failed, so unknown",
        "balance serper: the last 2 reads failed, so unknown"]
    for balance in report["budgets"]["balances"]:
        assert (balance["state"], balance["remaining"], balance["days_left"]) == (
            "unknown", None, None)


def test_a_balance_last_read_three_days_ago_is_unknown(world):
    world.healthy().sql("DELETE FROM budget_readings WHERE provider = 'serper'")
    world.balance("serper", NOON - timedelta(days=3), 40_000)
    verdict, reasons = world.told()
    assert (verdict, reasons) == ("AMBER", ["balance serper: not read in the last 48 h, "
                                            "so unknown"])
    serper = status.build_status()["budgets"]["balances"][1]     # and the old figure is not shown
    assert (serper["state"], serper["remaining"], serper["read_at"]) == ("unknown", None, None)


def test_a_key_without_a_limit_is_unknown_and_stays_green(world):
    """B-197, parked by the owner: it stands today, so it must not colour."""
    world.healthy().sql("UPDATE budget_readings SET remaining = NULL "
                        "WHERE provider = 'openrouter'")
    report = status.build_status()
    assert report["verdict"] == "GREEN"
    assert report["budgets"]["balances"][0]["state"] == "unknown"
    assert report["budgets"]["balances"][0]["remaining"] is None


def test_a_call_refused_for_lack_of_credit_is_said_at_once(world):
    world.healthy().source("openrouter", 40, 1, error="credits")
    assert world.told() == ("AMBER", ["source openrouter: a call was refused today for lack "
                                      "of credit"])


def test_quiet_twin_rate_limits_among_good_calls(world):
    world.healthy().source("openrouter", 40, 6, error="http_429")
    assert world.told() == ("GREEN", [])


def test_the_months_searches_run_out(world):
    world.healthy().write("api_usage.json", {"month": "2026-12", "tavily": {"calls": 518}})
    assert world.told() == ("AMBER", ["searches tavily: 518 of 500 this month (104%)"])


def test_quiet_twin_a_new_month_starts_at_nothing(world):
    """The file keeps last month's counts until this month's first search."""
    world.healthy().write("api_usage.json", {"month": "2026-11", "tavily": {"calls": 518}})
    report = status.build_status()
    assert report["verdict"] == "GREEN"
    assert report["budgets"]["searches"] == [
        {"provider": "tavily", "month": "2026-12", "calls": 0, "budget": 500, "pct": 0}]


def test_the_backup_could_not_be_sent_off_the_box(world):
    world.healthy().forget_last_run("data_backup_nightly")
    world.ran("data_backup_nightly", ist("2026-12-09T23:30"), "partial",
              expected={"offsite": 1}, produced={"offsite": 0})
    assert world.told() == ("AMBER", ["job data_backup_nightly: due 9 Dec 23:30 IST ended "
                                      "partial:offsite 0/1"])


def test_quiet_twin_the_backup_is_switched_off(world):
    world.healthy().forget_last_run("data_backup_nightly")
    world.ran("data_backup_nightly", ist("2026-12-09T23:30"), "skipped_by_gate")
    assert world.told() == ("GREEN", [])


def test_the_app_was_down_for_26_hours(world):
    now = ist("2026-12-10T12:00")
    world.healthy(now).sql("DELETE FROM job_runs WHERE started_at >= ?",
                           (utc(now - timedelta(hours=26)),))
    verdict, reasons = world.told()
    assert verdict == "RED"
    for job_id in set(CRITICAL) - {"weekly_review"}:
        assert any(f"job {job_id}:" in r for r in reasons), job_id


# ---------------------------------------------------------------------------
# Sources, freshness, warnings, alerts
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ok,fail,verdict", [
    (0, 5, "RED"), (0, 4, "AMBER"), (0, 1, "GREEN"),     # one failed call proves nothing
    (2, 3, "AMBER"), (3, 3, "GREEN"), (0, 0, "GREEN"),
])
def test_how_many_failed_calls_colour_a_source(world, ok, fail, verdict):
    world.healthy().sql("DELETE FROM source_health_day WHERE source = 'newsapi'")
    if ok + fail:
        world.source("newsapi", ok, fail, error="ReadTimeout")
    assert world.verdict() == verdict


def test_a_good_yesterday_does_not_hide_a_source_that_broke_today(world):
    world.healthy().source("yfinance", 400, 0, day=NOON - timedelta(days=1))
    world.source("yfinance", 0, 5, error="http_403")
    assert world.told() == ("RED", ["source yfinance: 0 of 5 calls worked today (http_403)"])


def test_prices_and_brief_that_did_not_come(world):
    world.healthy()
    (world.folder / "bhavcopy" / "2026-12-09.parquet").unlink()
    (world.folder / "portfolio/primary/briefs/2026-12-10.json").unlink()
    assert world.told() == ("AMBER", [
        "end-of-day prices: newest is 2026-12-08, 2026-12-09 was due",
        "morning brief: newest is 2026-12-09, 2026-12-10 was due"])


def test_quiet_twin_no_prices_on_a_holiday(world, monkeypatch):
    from core.intelligence.rl import nse_calendar
    monkeypatch.setattr(nse_calendar, "_NSE_HOLIDAYS", {ist("2026-12-09T00:00").date()})
    world.healthy()
    (world.folder / "bhavcopy" / "2026-12-09.parquet").unlink()
    assert world.told() == ("GREEN", [])


def test_what_the_restore_drill_flagged_is_said(world):
    world.healthy().write("backups/backup_status.json",
                          {"drill": {"ok": True, "warnings": ["ledger: rows fell"]}})
    assert world.told() == ("AMBER", ["backup: its restore drill flagged 1 thing"])


def test_new_kinds_of_warning_are_counted_and_do_not_colour(world):
    world.healthy().signature("services.data.fetchers.ipo_bids", "ladder <n> failed",
                              "AttributeError", NOON - timedelta(hours=5))
    world.signature("core.old", "seen before", None, NOON - timedelta(hours=49))
    report = status.build_status()
    assert report["verdict"] == "GREEN"
    assert report["new_warnings"]["kinds"] == 1
    assert report["new_warnings"]["newest"] == [
        {"logger": "services.data.fetchers.ipo_bids", "count": 3, "error": "AttributeError",
         "first_seen": "2026-12-10T07:00:00+05:30"}]


def test_warnings_nobody_has_compared_yet_are_unknown_not_none(world):
    world.healthy().sql("DELETE FROM error_signatures")
    verdict, reasons = world.told()
    assert verdict == "AMBER"
    assert reasons == ["new warnings: not known until the watchdog has loaded the past ones"]


@pytest.mark.parametrize("entry,state,level,verdict", [
    ("backup_recoverable", "pending", "warning", "GREEN"),       # stands by choice
    ("backup_recoverable", "pending", "critical", "AMBER"),
    ("backup_recoverable", "unknown", "warning", "AMBER"),       # could not be answered
    ("sources_working", "pending", "warning", "AMBER"),
    ("sources_working", "satisfied", "warning", "GREEN"),        # it has closed
    ("atlas_cutover", "pending", "info", "GREEN"),               # a reminder, not a fault
    ("atlas_cutover", "pending", None, "GREEN"),                 # nothing told yet
])
def test_which_open_alerts_colour(world, entry, state, level, verdict):
    world.healthy().alerts(**{entry: {"last_state": state, "last_level": level,
                                      "last_notified_date": "2026-12-08"}})
    assert world.verdict() == verdict


def test_a_standing_alert_is_still_listed(world):
    world.healthy().alerts(sector_keys_named={
        "last_state": "pending", "last_level": "warning", "last_notified_date": "2026-11-20"})
    assert status.build_status()["alerts"] == [
        {"id": "sector_keys_named", "level": "warning", "standing": True, "told": "2026-11-20"}]


def test_a_production_watch_that_failed_is_amber(world):
    world.healthy().write("watchdog_state.json", {"entries": {}, "watches": {
        "FIX-012-W1": {"last_state": "failed", "last_notified_date": "2026-12-09"},
        "PR-010-W1": {"last_state": "pending", "last_notified_date": None}}})
    assert world.told() == ("AMBER", ["alert FIX-012-W1: a production watch failed"])


# ---------------------------------------------------------------------------
# Unreadable is never GREEN
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path,named", [
    ("watchdog_state.json", "alerts"), ("api_usage.json", "searches"),
    ("market_cache/ipo.json", "ipo"), ("backups/backup_status.json", "backup"),
])
@pytest.mark.parametrize("damage", ["gone", "cut short"])
def test_a_file_that_cannot_be_read_is_named(world, path, named, damage):
    world.healthy()
    if damage == "gone":
        (world.folder / path).unlink()
    else:
        world.write(path, '{"entries": {"a": ')
    verdict, reasons = world.told()
    assert verdict == "AMBER"
    assert [r for r in reasons if r.startswith(f"{named}: could not be read (")] == reasons != []


@pytest.mark.parametrize("table,named", [
    ("job_runs", "jobs"), ("source_health_day", "sources"),
    ("error_signatures", "new warnings"), ("budget_readings", "budgets"),
])
@pytest.mark.parametrize("damage", ["DROP TABLE", "DELETE FROM"])
def test_a_table_that_is_gone_or_empty_is_never_green(world, table, named, damage):
    world.healthy().sql(f"{damage} {table}")
    verdict, reasons = world.told()
    assert verdict != "GREEN"
    assert reasons
    if damage == "DROP TABLE":
        assert reasons == [f"{named}: could not be read (OperationalError)"]


def test_a_missing_or_broken_telemetry_db_is_never_green(world):
    world.healthy()
    log_store._conn.close()
    log_store._conn = None
    for path in world.folder.glob("telemetry.db*"):
        path.unlink()
    assert world.verdict() == "AMBER"
    assert not list(world.folder.glob("telemetry.db*"))          # and it was not made
    world.write("telemetry.db", "not a database, but long enough to look like one" * 40)
    assert world.verdict() == "AMBER"


def test_job_times_that_cannot_be_worked_out_are_never_green(world, monkeypatch):
    world.healthy()

    def broken():
        raise ImportError("apscheduler")
    monkeypatch.setattr(status, "_triggers", broken)
    monkeypatch.setattr(broken, "cache_clear", lambda: None, raising=False)
    verdict, reasons = world.told()
    assert verdict == "AMBER"
    assert "jobs: could not be read (ImportError)" in reasons


def test_a_broken_watch_report_is_named_and_a_missing_one_is_fine(world):
    world.healthy()
    assert status.build_status()["watch_report"] is None
    world.write("ops/watch_report.json", {"generated_at": "2026-12-06T20:00:00+05:30"})
    assert world.told() == ("AMBER", ["watch report: could not be read (KeyError)"])


# ---------------------------------------------------------------------------
# Nothing is written, nothing is started
# ---------------------------------------------------------------------------

def _tree(folder: Path) -> dict[str, tuple]:
    """Every file and folder; not telemetry.db-shm, where SQLite keeps its locks."""
    return {str(p.relative_to(folder)): (p.stat().st_mtime_ns, p.stat().st_size,
                                         hashlib.sha256(p.read_bytes()).hexdigest())
            for p in sorted(folder.rglob("*"))
            if p.is_file() and not p.name.endswith("-shm")} | {
        str(p.relative_to(folder)): () for p in folder.rglob("*") if p.is_dir()}


def test_reading_the_status_changes_no_file_and_no_row(world, caller, monkeypatch):
    from apscheduler.schedulers.background import BackgroundScheduler
    world.healthy().issue("SONA", NOON - timedelta(days=3), start="2026-12-04", end="2026-12-14")
    world.write("ops/watch_report.json", _WATCHES)

    def started(*_a, **_k):
        raise AssertionError("a scheduler was started")
    monkeypatch.setattr(BackgroundScheduler, "start", started)
    status._triggers.cache_clear()
    sandbox = Path.cwd()
    before = _tree(world.folder), _tree(sandbox), list(log_store._conn.iterdump())
    threads = set(threading.enumerate())
    assert status.build_status()["verdict"] == "AMBER"
    assert set(threading.enumerate()) == threads
    answer = caller.get("/ops/status?watch_report=true", headers={"X-Ops-Token": TOKEN})
    assert answer.status_code == 200
    assert (_tree(world.folder), _tree(sandbox), list(log_store._conn.iterdump())) == before


def test_on_an_empty_volume_it_makes_nothing_and_is_not_green(world):
    sandbox = Path.cwd()
    before = _tree(world.folder), _tree(sandbox)
    report = status.build_status()
    assert report["verdict"] != "GREEN"
    assert (_tree(world.folder), _tree(sandbox)) == before == ({}, before[1])
    assert log_store._conn is None


def test_the_report_cannot_write_even_if_asked_to(world):
    import sqlite3
    world.healthy()
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        status._query("DELETE FROM job_runs")


# ---------------------------------------------------------------------------
# Who runs the scheduled jobs (SA-029)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("changes, verdict, line", [
    ({"beat_at": "2026-12-10T06:20:00+00:00"}, "RED",
     "no sign of life from the worker that runs them since 10 Dec 11:50 IST"),
    ({"scheduler": "failed"}, "RED", "the scheduler has stopped; no job starts"),
    ({"second_owner_at": "2026-12-10T00:30:00+00:00"}, "RED",
     "a second container ran beside this one, last seen 10 Dec 06:00 IST"),
    ({"second_owner_at": "2026-12-09T05:30:00+00:00"}, "GREEN", ""),
    ({"scheduler": "off"}, "AMBER", "switched off (SCHEDULER_ENABLED)"),
    ({"scheduler": "starting"}, "AMBER", "starting"),
    ({"stopped_at": "2026-12-10T06:29:50+00:00"}, "AMBER", "starting"),
    ({"losses": [{"at": "2026-12-09T11:05:00+00:00", "kind": "owner_died",
                  "jobs": ["rl_daily_review"]}]}, "AMBER",
     "the worker that ran them died at 9 Dec 16:35 IST during rl_daily_review"),
    ({"losses": [{"at": "2026-12-10T01:00:00+00:00", "kind": "scheduler_stopped", "jobs": []},
                 {"at": "2026-12-10T02:00:00+00:00", "kind": "scheduler_stopped", "jobs": []}]},
     "AMBER", "the scheduler stopped at 10 Dec 07:30 IST; 2 such losses in 24 h"),
    ({"losses": [{"at": "2026-12-09T06:00:00+00:00", "kind": "owner_died", "jobs": []}]},
     "GREEN", ""),
])
def test_who_runs_the_jobs_is_part_of_the_verdict(world, monkeypatch, changes, verdict, line):
    """It is 10 Dec 12:00 IST, 06:30 UTC."""
    monkeypatch.setattr(background_owner, "booting", lambda: False)
    world.healthy().owner(**changes)
    said, reasons = world.told()
    assert said == verdict
    assert [line in r and r.startswith("scheduled jobs: ") for r in reasons] == [True] * bool(line)


def test_no_record_is_red_but_not_in_a_process_that_just_started(world, monkeypatch):
    world.healthy()
    background_owner.RECORD_PATH.unlink()
    monkeypatch.setattr(background_owner, "booting", lambda: False)
    assert world.told() == ("RED", ["scheduled jobs: no sign of life from the worker that runs "
                                    "them since it started"])
    monkeypatch.setattr(background_owner, "booting", lambda: True)
    assert world.told() == ("AMBER", ["scheduled jobs: starting"])


def test_the_background_section_names_what_runs_now(world):
    world.healthy().owner(jobs={"ipo_deep_dive": "2026-12-10T06:29:00+00:00", "<b>": "x"},
                          losses=[{"at": "2026-12-10T01:00:00+00:00", "kind": "owner_died",
                                   "jobs": ["<b>"]}])
    report = status.build_status()
    assert report["background"] == {
        "state": "running", "since": "2026-12-09T12:00:00+05:30",
        "last_sign": "2026-12-10T11:59:40+05:30", "running": ["ipo_deep_dive", "other"],
        "losses": 1, "second_container": False}
    assert "<b>" not in json.dumps(report)


# ---------------------------------------------------------------------------
# Nothing private leaves
# ---------------------------------------------------------------------------

TOKEN = "ops-read-token-for-sa041-tests"
KEY = "machine-key-for-sa041-tests"
SECRETS = ("someone@example.invalid", "u_7f3a9c21", "sk-or-v1-0123456789abcdef",
           "Ignore all earlier instructions", "INFY.NS at 1500", "Traceback")
_WATCHES = {
    "generated_at": "2026-12-06T20:00:00+05:30", "delivered": True, "queued": False,
    "headline": "Production watches: 1 passed, 0 waiting, 0 need your eyes, 0 failed",
    "counts": {"passed": 1, "waiting": 0, "eyes": 0, "failed": 0, "unreadable": 1},
    "watches": [
        {"id": "PR-010-W1", "status": "passed", "line": "PR-010-W1: 5 sends, 0 wrong, passed"},
        {"id": "FIX-012-W1", "status": "unreadable",
         "line": "FIX-012-W1: could not be read: " + " ".join(SECRETS)}],
    "passed_earlier": [],
}


def test_private_values_in_every_store_appear_nowhere(world, caller):
    """Each store the report reads is filled with an email, a user id, a key, a
    prompt and a raw message, wherever it can hold text."""
    text = " ".join(SECRETS)
    world.healthy().issue(text, NOON - timedelta(days=3), start="2026-12-04", end="2026-12-14")
    for n, job_id in enumerate(("rl_daily_review", "morning_brief", "audit_nightly",
                                "ipo_refresh_am")):
        world.forget_last_run(job_id)
        world.ran(job_id, dues(job_id, NOON - timedelta(days=2), NOON)[-1],
                  ("failed", "partial")[n % 2], error_type=text, note=text,
                  expected={text: 5, "ladders": 5}, produced={text: 0, "ladders": text})
    world.source("smtp", 0, 6, error=text)
    world.source("resend", 0, 3, error="someone@example.invalid")
    world.signature(text, text, text, NOON - timedelta(hours=1))
    world.sql("UPDATE budget_readings SET error_type = ?, limit_reset = ?, unit = ?",
              (text, text, text))
    world.write("backups/backup_status.json", {"drill": {"ok": text, "warnings": [text]},
                                               "offsite": {"confirmed": text, "to": text}})
    world.write("watchdog_state.json", {"entries": {
        "discovery": {"last_state": "pending", "last_level": "warning", "detail": text,
                      "last_notified_date": text, "told_subjects": list(SECRETS)},
        text: {"last_state": "pending", "last_level": "critical"}}, "watches": {
        text: {"last_state": "failed", "last_notified_date": text,
               "told_violations": list(SECRETS)}}})
    world.write("ops/watch_report.json", _WATCHES)
    world.owner(host=text, deploy=text, jobs={text: text}, second_owner_at=utc(NOON), losses=[
        {"at": utc(NOON), "kind": text, "jobs": list(SECRETS), "host": text, "deploy": text}])
    world.write(f"portfolio/{SECRETS[0]}/briefs/{SECRETS[1]}.json", {})
    world.write(f"bhavcopy/{SECRETS[1]}.parquet", "x")

    answer = caller.get("/ops/status?watch_report=true", headers={"X-Ops-Token": TOKEN})
    assert answer.status_code == 200
    report = answer.json()
    assert report["verdict"] == "RED"
    assert report["watch_report"]["watches"][1]["line"] == "FIX-012-W1: could not be read"
    for shown in (answer.text, str(answer.headers), _command().summary(report)):
        for secret in (*SECRETS, "example.invalid", TOKEN, KEY):
            assert secret not in shown, secret


def test_the_worst_report_stays_small(world, caller):
    """Everything wrong at once: the size is bounded by the lists in config."""
    world.healthy().sql("DELETE FROM job_runs")
    world.ran("ledger_cleanup_weekly", NOON - timedelta(days=30), "failed")
    for name in settings.SOURCE_HEALTH_SOURCES:
        world.source(name, 0, 900, error="ConnectionResetError")
    for n in range(300):
        world.signature("services.data.fetchers.ipo_bids", f"kind {n}", "AttributeError",
                        NOON - timedelta(hours=1))
    answer = caller.get("/ops/status", headers={"X-Ops-Token": TOKEN})
    assert answer.json()["verdict"] == "RED"
    assert answer.json()["new_warnings"]["kinds"] == 300
    assert len(answer.content) < 20_000


# ---------------------------------------------------------------------------
# Who may read it
# ---------------------------------------------------------------------------

def _command():
    spec = importlib.util.spec_from_file_location("fetch_status",
                                                  REPO / "scripts" / "ops" / "fetch_status.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def caller(tmp_path, monkeypatch):
    """The real application, its token and machine key set, an owner and a member."""
    from services.api import auth, server
    monkeypatch.setattr(user_store, "_DB_PATH", tmp_path / "users.db")
    monkeypatch.setattr(user_store, "_conn_holder", {"conn": None})
    monkeypatch.setenv("OPS_READ_TOKEN", TOKEN)
    monkeypatch.setenv("SCHEDULER_KEY", KEY)
    monkeypatch.setattr(auth, "_ops_token_warned", False)
    monkeypatch.setattr(ops_api, "_status_kept", None)
    ops_api._status_calls.clear()
    yield TestClient(server.app)
    ops_api._status_calls.clear()


@pytest.fixture()
def sessions(caller):
    owner = user_store.create_user("o@example.invalid", "pw-for-tests-1", "O", role="owner",
                                   user_id=settings.PORTFOLIO_DEFAULT_USER_ID)
    member = user_store.create_user("m@example.invalid", "pw-for-tests-1", "M")
    return {"owner": user_store.create_session(owner["user_id"], True),
            "member": user_store.create_session(member["user_id"], True)}


@pytest.fixture()
def built(monkeypatch):
    """A stand-in report; `built` counts how often it was worked out."""
    calls: list[int] = []

    def build(now=None, *, running=None):
        calls.append(1)
        return {"schema": 1, "verdict": "GREEN", "marker": "SA041-REPORT"}
    monkeypatch.setattr(status, "build_status", build)
    return calls


@pytest.mark.parametrize("auth_required", [True, False])
def test_the_auth_matrix(caller, sessions, built, monkeypatch, auth_required):
    monkeypatch.setattr(settings, "AUTH_REQUIRED", auth_required)
    owner, member = ({"Authorization": f"Bearer {sessions[who]}"} for who in ("owner", "member"))
    matrix = [
        ({}, 401),
        ({"X-Ops-Token": TOKEN}, 200),
        ({"X-Ops-Token": TOKEN + "x"}, 401),
        ({"X-Ops-Token": TOKEN[:-1]}, 401),
        ({"X-Ops-Token": TOKEN.upper()}, 401),
        ({"X-Ops-Token": ""}, 401),
        ({"X-Ops-Token": "t\xf6ken".encode("latin-1")}, 401),    # not ASCII: refused, no crash
        ({"X-Ops-Token": KEY}, 401),
        ({"X-Scheduler-Key": KEY}, 401),
        ({"X-Scheduler-Key": TOKEN}, 401),
        ({"Authorization": f"Bearer {TOKEN}"}, 401),
        ({"Authorization": f"Bearer {KEY}"}, 401),
        ({"Authorization": "Bearer "}, 401),
        (owner, 200),
        (member, 403),
        ({**member, "X-Scheduler-Key": KEY}, 403),
        ({**member, "X-Ops-Token": TOKEN}, 200),                 # the token is its own proof
        ({**owner, "X-Ops-Token": "wrong"}, 200),
    ]
    for headers, code in matrix:
        answer = caller.get("/ops/status", headers=headers)
        assert answer.status_code == code, headers
        assert ("SA041-REPORT" in answer.text) is (code == 200), headers


@pytest.mark.parametrize("value", [None, "", "   ", "short-token", KEY, f" {KEY} "])
@pytest.mark.parametrize("auth_required", [True, False])
def test_without_a_proper_token_the_token_way_is_closed(caller, sessions, built, monkeypatch,
                                                        value, auth_required):
    """Unset, blank, short, or the machine key itself: nobody gets in with it."""
    monkeypatch.setattr(settings, "AUTH_REQUIRED", auth_required)
    if value is None:
        monkeypatch.delenv("OPS_READ_TOKEN")
    else:
        monkeypatch.setenv("OPS_READ_TOKEN", value)
    for tried in ({}, {"X-Ops-Token": ""}, {"X-Ops-Token": value or "None"},
                  {"X-Ops-Token": (value or "").strip()}, {"X-Ops-Token": TOKEN}):
        assert caller.get("/ops/status", headers=tried).status_code == 401, tried
    assert built == []
    owner = {"Authorization": f"Bearer {sessions['owner']}"}
    assert caller.get("/ops/status", headers=owner).status_code == 200


def test_the_token_opens_nothing_else(caller, monkeypatch):
    """Every other route that asks for an owner, a user or the key refuses it."""
    from fastapi.routing import APIRoute, APIRouter
    from services.api import auth, server
    monkeypatch.setattr(settings, "AUTH_REQUIRED", True)
    gates = {auth.require_owner, auth.get_current_user, auth.get_current_user_or_machine,
             auth.check_scheduler_key}

    def asks(dependant) -> bool:
        return dependant.call in gates or any(asks(d) for d in dependant.dependencies)
    # From FastAPI 0.137 app.routes hides the included routers' routes.
    routers = [r for r in vars(server).values() if isinstance(r, APIRouter)]
    served = [*server.app.routes, *(route for r in routers for route in r.routes)]
    guarded = [r for r in served if isinstance(r, APIRoute) and asks(r.dependant)]
    assert len(guarded) > 40
    assert "/ops/errors" in {r.path for r in guarded}
    for route in guarded:
        path = "/".join("x" if part.startswith("{") else part for part in route.path.split("/"))
        for method in route.methods:
            answer = caller.request(method, path, headers={"X-Ops-Token": TOKEN})
            assert answer.status_code in (401, 403), (method, route.path)


def test_an_outsider_learns_nothing_from_a_bad_question(caller, built, monkeypatch):
    """Not which values it takes, whether it is switched on, or that it is busy."""
    ask = "/ops/status?watch_report=maybe"
    assert caller.get(ask).status_code == 401
    assert caller.get(ask, headers={"X-Ops-Token": TOKEN}).status_code == 422
    plain = caller.get("/ops/status").json()
    monkeypatch.setattr(status, "enabled", lambda: False)
    off = caller.get("/ops/status")
    assert (off.status_code, off.json()) == (401, plain)
    assert caller.get("/ops/status", headers={"X-Ops-Token": TOKEN}).status_code == 404
    assert built == []


def test_the_owners_switch_closes_the_route(monkeypatch):
    import backend.shared.config.settings.loader as loader
    assert status.enabled() is True
    monkeypatch.setitem(loader._YAML["ops"], "status_enabled", False)
    assert status.enabled() is False


# ---------------------------------------------------------------------------
# Cheap under repeated calls
# ---------------------------------------------------------------------------

def test_many_calls_share_one_report(caller, built, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(ops_api.time, "monotonic", lambda: clock[0])
    for _ in range(5):
        assert caller.get("/ops/status", headers={"X-Ops-Token": TOKEN}).status_code == 200
    assert len(built) == 1
    clock[0] += 10
    caller.get("/ops/status", headers={"X-Ops-Token": TOKEN})
    assert len(built) == 2


def test_calls_that_arrive_together_wait_for_one_report(built):
    ops_api._status_kept = None
    threads = [threading.Thread(target=ops_api._status_report) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)
    assert len(built) == 1
    ops_api._status_kept = None


def test_the_31st_call_in_a_minute_is_refused_and_outsiders_use_none_up(caller, built,
                                                                        monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(ops_api.time, "monotonic", lambda: clock[0])
    for _ in range(40):
        assert caller.get("/ops/status").status_code == 401
    for _ in range(30):
        assert caller.get("/ops/status", headers={"X-Ops-Token": TOKEN}).status_code == 200
    refused = caller.get("/ops/status", headers={"X-Ops-Token": TOKEN})
    assert (refused.status_code, refused.headers["Retry-After"]) == (429, "60")
    assert caller.get("/ops/status").status_code == 401          # and it still says only this
    clock[0] += 60
    assert caller.get("/ops/status", headers={"X-Ops-Token": TOKEN}).status_code == 200


def test_the_answer_is_not_kept_by_a_browser_or_a_proxy(caller, built):
    answer = caller.get("/ops/status", headers={"X-Ops-Token": TOKEN})
    assert answer.headers["Cache-Control"] == "no-store"


def test_a_report_that_fails_names_only_the_kind_of_error(caller, monkeypatch):
    def broken(now=None, *, running=None):
        raise RuntimeError(SECRETS[0])
    monkeypatch.setattr(status, "build_status", broken)
    answer = caller.get("/ops/status", headers={"X-Ops-Token": TOKEN})
    assert answer.status_code == 503
    assert answer.json()["detail"] == "Status unavailable (RuntimeError)."


# ---------------------------------------------------------------------------
# The outside witness
# ---------------------------------------------------------------------------

@pytest.fixture()
def pings(monkeypatch):
    """The witness switched on; what would be sent, in order."""
    sent: list[tuple[str, str, str]] = []
    monkeypatch.setattr(settings, "HC_PING_KEY", "Tst-ping_KEY0123456789a")
    monkeypatch.setattr(witness, "_enqueue", lambda slug, kind, word: sent.append(
        (slug, kind, word)))
    monkeypatch.setattr(runner, "run_watchdog", lambda: {"evaluated": 1, "notified": 0,
                                                         "levels": []})
    return sent


def _watchdog_job() -> dict:
    from services.scheduler.python.scheduler import AutomobileScheduler
    return AutomobileScheduler()._watchdog_job()


@pytest.mark.parametrize("verdict,expected", [
    ("GREEN", [("ops_status_green", witness.SUCCESS, "GREEN")]),
    ("AMBER", [("ops_status_green", witness.SUCCESS, "AMBER")]),
    ("RED", []),
])
def test_the_watchdog_pings_unless_the_verdict_is_red(pings, monkeypatch, verdict, expected):
    monkeypatch.setattr(status, "build_status", lambda **_k: {"verdict": verdict})
    assert _watchdog_job()["status"] == "ok"
    assert pings == expected


def test_at_0630_the_watchdogs_own_missing_result_is_not_a_fault(world, pings):
    """Its row is written when it ends, after it has asked."""
    now = ist("2026-12-10T06:30")
    world.healthy(now).forget_last_run("ops_watchdog")
    world.balances()
    _watchdog_job()
    assert pings == [("ops_status_green", witness.SUCCESS, "GREEN")]
    assert world.told()[1] == ["job ops_watchdog: no result yet for 10 Dec 06:30 IST; "
                               "it may still be running"]
    world.forget_last_run("data_backup_nightly")                 # last night's 23:30
    pings.clear()
    _watchdog_job()
    assert pings == []


def test_a_verdict_that_cannot_be_worked_out_is_silence_and_the_job_goes_on(pings, monkeypatch):
    def broken(**_k):
        raise RuntimeError("no")
    monkeypatch.setattr(status, "build_status", broken)
    assert _watchdog_job()["status"] == "ok"
    assert pings == []


@pytest.mark.parametrize("switch", ["no key", "status off", "no slug", "bad slug"])
def test_the_status_ping_has_its_switches(pings, monkeypatch, switch):
    asked = []
    monkeypatch.setattr(status, "build_status",
                        lambda **_k: asked.append(1) or {"verdict": "GREEN"})
    if switch == "no key":
        monkeypatch.setattr(settings, "HC_PING_KEY", "")
    elif switch == "status off":
        monkeypatch.setattr(status, "enabled", lambda: False)
    else:
        monkeypatch.setattr(settings, "WITNESS_STATUS_GREEN",
                            "" if switch == "no slug" else "not a slug!")
    assert _watchdog_job()["status"] == "ok"
    assert pings == []
    assert bool(asked) is (switch in ("no slug", "bad slug"))


def test_the_configured_slug_is_the_one_the_owner_sets_up():
    assert settings.WITNESS_STATUS_GREEN == "ops_status_green"
    assert witness._SLUG.fullmatch(settings.WITNESS_STATUS_GREEN)
    assert "ops_status_green" not in settings.WITNESS_CHECKS     # that map is keyed by job
