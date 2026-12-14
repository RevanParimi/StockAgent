"""SA-035 step A: the daily read of what the model provider has left.

Independent invariants (expected values are written out by hand from the
card, owner decision D3 and OpenRouter's documented GET /key shape, never
read back from the code under test):

- A key with a limit reads what is left under it; a key with no limit reads
  remaining unknown (None), never 0.
- A failed, timed-out, refused or malformed read, or no key to send, is
  `dark`: remaining None, never 0, one attempt only, and nothing is sent
  without a key.
- The key travels in the Authorization header and nowhere else: not in a
  log line, a stored row or a notice, even when a transport error's text
  carries it.
- Spend per day is the key's all-time usage over the days between ok
  readings at least about a day apart; a drop in all-time usage is a new key.
- The owner hears once a day: a warning below the dollars or the days of
  runway configured, critical when nothing is left, each saying what to do.
  Unknown never warns.
- Each read is one telemetry.db row; the job records ok, or failed for a
  dark read; GET /scheduler/status shows the latest reading with the last ok
  one beside a dark one.
- The job runs at 06:25 IST behind its switch, and nothing in the pipeline
  imports the reader (a balance read never blocks or slows it).
"""
from __future__ import annotations

import asyncio
import logging
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import requests

import core.ops.provider_budget as pb
import services.data.stores.log_store as log_store
import services.scheduler.python.job_runs as jr
import services.scheduler.python.scheduler as sch
from core.config import settings

IST = ZoneInfo("Asia/Kolkata")
REPO = Path(__file__).resolve().parents[3]
KEY = "sk-or-v1-0123456789abcdefTESTKEYdoNotLeak"
T0 = datetime(2026, 12, 2, 6, 25, tzinfo=IST)           # a Wednesday, the job's time
URL = "https://openrouter.ai/api/v1/key"

LIMITED = {"data": {"label": KEY, "limit": 20, "limit_remaining": 7.5,
                    "limit_reset": "monthly", "usage": 112.5, "usage_daily": 0.04,
                    "usage_weekly": 3.1, "usage_monthly": 12.5, "is_free_tier": False,
                    "rate_limit": -1}}
UNLIMITED = {"data": {"label": KEY, "limit": None, "limit_remaining": None,
                      "limit_reset": None, "usage": 112.5, "usage_daily": 0.04,
                      "usage_weekly": 3.1, "usage_monthly": 12.5}}


class Resp:
    def __init__(self, status: int = 200, body=None, bad_json: bool = False):
        self.status_code = status
        self._body = body
        self._bad_json = bad_json

    def json(self):
        if self._bad_json:
            raise ValueError("Expecting value: line 1 column 1")
        return self._body


class Get:
    """requests.get's shape; records each call, returns or raises `result`."""

    def __init__(self, result):
        self.result = result
        self.calls: list[tuple] = []

    def __call__(self, url, headers=None, timeout=None):
        self.calls.append((url, headers, timeout))
        if isinstance(self.result, BaseException):
            raise self.result
        return self.result


def _limited(remaining: float, usage: float, limit: float = 20) -> dict:
    return {"data": {**LIMITED["data"], "limit": limit, "limit_remaining": remaining,
                     "usage": usage}}


@pytest.fixture(autouse=True)
def _key(monkeypatch):
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", KEY, raising=False)
    monkeypatch.setattr(settings, "OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1",
                        raising=False)


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "telemetry.db"
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH", str(path), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    yield path
    if log_store._conn is not None:
        log_store._conn.close()
        log_store._conn = None


@pytest.fixture
def notices(monkeypatch):
    """Every event handed to the owner's alert entry point."""
    import core.delivery.alerts as alerts
    sent: list = []

    def emit_owner_alerts(events, title="StockAgent ops alert", sent_log=None):
        sent.extend(events)
        return {"users": {}, "emitted": len(events)}

    monkeypatch.setattr(alerts, "emit_owner_alerts", emit_owner_alerts)
    return sent


def _rows(path: Path) -> list[dict]:
    with sqlite3.connect(str(path)) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute("SELECT * FROM budget_readings ORDER BY id")]


def _seed(provider: str = "openrouter", **row) -> None:
    assert log_store.log_budget_reading(provider=provider, unit="usd", **row)


# --------------------------------------------------------------------------
# One read
# --------------------------------------------------------------------------

def test_a_key_with_a_limit_reads_what_is_left_with_one_request():
    get = Get(Resp(200, LIMITED))
    reading = pb.read_openrouter(get=get, now=T0)
    assert reading == {
        "provider": "openrouter", "ts": "2026-12-02T00:55:00+00:00", "status": "ok",
        "remaining": 7.5, "limit_amount": 20.0, "unit": "usd", "usage_daily": 0.04,
        "usage_weekly": 3.1, "usage_monthly": 12.5, "usage_total": 112.5,
        "limit_reset": "monthly", "error_type": None}
    assert get.calls == [(URL, {"Authorization": f"Bearer {KEY}"}, 10.0)]


def test_a_key_without_a_limit_reads_unknown_never_zero():
    reading = pb.read_openrouter(get=Get(Resp(200, UNLIMITED)), now=T0)
    assert reading["status"] == "ok"
    assert reading["remaining"] is None and reading["limit_amount"] is None
    assert reading["usage_total"] == 112.5


@pytest.mark.parametrize("body", [
    None, [], {"data": None}, {"data": []},
    {"error": {"code": 401, "message": "No auth credentials found"}},
    {"data": {"limit": 20, "limit_remaining": "7.5", "usage": 1.0}},     # a string
    {"data": {"limit": 20, "limit_remaining": True, "usage": 1.0}},      # a bool
    {"data": {"limit": 20, "limit_remaining": 7.5, "usage": float("nan")}},
    {"data": {"limit": -5, "limit_remaining": 1.0, "usage": 1.0}},       # a negative limit
], ids=["null", "list", "data-null", "data-list", "error-body", "string", "bool", "nan",
        "negative-limit"])
def test_a_malformed_body_is_dark_never_zero(body):
    reading = pb.read_openrouter(get=Get(Resp(200, body)), now=T0)
    assert (reading["status"], reading["error_type"]) == ("dark", "malformed")
    assert reading["remaining"] is None and reading["limit_amount"] is None


def test_a_body_that_is_not_json_is_dark():
    reading = pb.read_openrouter(get=Get(Resp(200, bad_json=True)), now=T0)
    assert (reading["status"], reading["error_type"], reading["remaining"]) == (
        "dark", "malformed", None)


@pytest.mark.parametrize("result, error_type", [
    (requests.Timeout("read timed out"), "timeout"),
    (requests.ConnectTimeout("connect timed out"), "timeout"),
    (requests.ConnectionError("connection refused"), "network"),
    (Resp(401, {"error": {"code": 401}}), "http_401"),
    (Resp(402, {"error": {"code": 402}}), "http_402"),
    (Resp(429, {"error": {"code": 429}}), "http_429"),
    (Resp(503, None), "http_503"),
])
def test_a_failed_read_is_dark_after_one_attempt(result, error_type):
    get = Get(result)
    reading = pb.read_openrouter(get=get, now=T0)
    assert (reading["status"], reading["error_type"]) == ("dark", error_type)
    assert reading["remaining"] is None
    assert len(get.calls) == 1                       # one attempt, never a retry loop


@pytest.mark.parametrize("key", ["", "your-openrouter-api-key-here"])
def test_without_a_key_nothing_is_sent_and_the_read_is_dark(monkeypatch, key):
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", key, raising=False)
    get = Get(Resp(200, LIMITED))
    reading = pb.read_openrouter(get=get, now=T0)
    assert (reading["status"], reading["error_type"], reading["remaining"]) == (
        "dark", "no_key", None)
    assert get.calls == []


def test_a_workspace_budget_tighter_than_the_key_limit_is_the_one_that_binds():
    body = {"data": {**LIMITED["data"], "effective_budget": {
        "scope": "workspace", "limit_usd": 10, "spend_usd": 8.75, "remaining_usd": 1.25,
        "reset_interval": "weekly", "include_byok": False}}}
    reading = pb.read_openrouter(get=Get(Resp(200, body)), now=T0)
    assert (reading["remaining"], reading["limit_amount"], reading["limit_reset"]) == (
        1.25, 10.0, "weekly")


def test_a_workspace_budget_alone_is_read_and_a_malformed_one_is_ignored():
    alone = {"data": {**UNLIMITED["data"], "effective_budget": {
        "limit_usd": 15, "remaining_usd": 4.0, "reset_interval": "monthly"}}}
    reading = pb.read_openrouter(get=Get(Resp(200, alone)), now=T0)
    assert (reading["status"], reading["remaining"], reading["limit_amount"]) == (
        "ok", 4.0, 15.0)
    broken = {"data": {**LIMITED["data"], "effective_budget": {"remaining_usd": "lots"}}}
    reading = pb.read_openrouter(get=Get(Resp(200, broken)), now=T0)
    assert (reading["status"], reading["remaining"]) == ("ok", 7.5)


# --------------------------------------------------------------------------
# Spend and runway
# --------------------------------------------------------------------------

def _r(when: datetime, usage, status: str = "ok", remaining=None) -> dict:
    return {"ts": when.astimezone(timezone.utc).isoformat(), "status": status,
            "usage_total": usage, "remaining": remaining}


def test_spend_per_day_is_all_time_usage_over_the_days_between_readings():
    readings = [_r(T0, 103.0), _r(T0 - timedelta(days=1), None, status="dark"),
                _r(T0 - timedelta(days=1, minutes=3), 101.5), _r(T0 - timedelta(days=2), 100.0)]
    # (103.0 - 100.0) / 2 days; the dark reading between them carries nothing
    assert pb.spend_per_day(readings) == pytest.approx(1.5)


def test_readings_under_a_day_apart_give_no_spend():
    assert pb.spend_per_day([_r(T0, 101.0), _r(T0 - timedelta(hours=12), 100.0)]) is None
    assert pb.spend_per_day([_r(T0, 101.0)]) is None
    assert pb.spend_per_day([]) is None


def test_a_new_key_starts_the_spend_again():
    readings = [_r(T0, 1.0), _r(T0 - timedelta(days=1), 0.2),     # the new key
                _r(T0 - timedelta(days=2), 500.0)]                # the old one
    assert pb.spend_per_day(readings) == pytest.approx(0.8)       # (1.0 - 0.2) / 1 day
    assert pb.spend_per_day([_r(T0, 0.2), _r(T0 - timedelta(days=1), 500.0)]) is None


def test_runway_is_remaining_over_spend_and_unknown_stays_unknown():
    assert pb.runway_days(6.0, 1.5) == pytest.approx(4.0)
    assert pb.runway_days(0.0, 1.5) == 0.0
    assert pb.runway_days(-0.3, None) == 0.0
    assert pb.runway_days(None, 1.5) is None
    assert pb.runway_days(6.0, None) is None
    assert pb.runway_days(6.0, 0.0) is None


# --------------------------------------------------------------------------
# What the owner hears
# --------------------------------------------------------------------------

def _ok(remaining, limit=20.0, reset="monthly") -> dict:
    return {"status": "ok", "remaining": remaining, "limit_amount": limit,
            "limit_reset": reset}


def test_a_short_runway_warns_and_says_what_to_do():
    notice = pb.assess(_ok(6.0), 1.5, warn_below_usd=2.0, warn_below_days=5)
    assert notice["severity"] == "warning"
    assert notice["headline"] == ("$6.00 left of the key's $20.00 limit (resets monthly), "
                                  "about 4.0 days at $1.50 a day.")
    for words in ("402", "openrouter.ai/settings/credits", "openrouter.ai/settings/keys"):
        assert words in notice["next_step"]


def test_few_dollars_warn_even_when_the_spend_is_unknown():
    notice = pb.assess(_ok(1.5), None, warn_below_usd=2.0, warn_below_days=5)
    assert notice["severity"] == "warning" and "$1.50 left" in notice["headline"]


def test_enough_left_is_silent():
    assert pb.assess(_ok(9.0), 1.5, warn_below_usd=2.0, warn_below_days=5) is None  # 6 days
    assert pb.assess(_ok(9.0), None, warn_below_usd=2.0, warn_below_days=5) is None


@pytest.mark.parametrize("remaining", [0.0, -0.3])
def test_nothing_left_is_critical(remaining):
    notice = pb.assess(_ok(remaining), 1.5, warn_below_usd=2.0, warn_below_days=5)
    assert notice["severity"] == "critical"
    assert "refused (402)" in notice["next_step"]


@pytest.mark.parametrize("value", ["two", None, float("inf"), [2]])
def test_a_threshold_that_is_not_a_number_falls_back_to_the_default(monkeypatch, value):
    import backend.shared.config.settings.loader as loader
    monkeypatch.setattr(loader, "cfg", lambda key, fallback=None, **kw: value)
    assert pb._setting("provider_budget.openrouter.warn_below_usd", 2.0) == 2.0


def test_unknown_never_warns():
    dark = {"status": "dark", "remaining": None, "limit_amount": None, "limit_reset": None}
    assert pb.assess(dark, 1.5, warn_below_usd=2.0, warn_below_days=5) is None
    assert pb.assess(_ok(None, limit=None, reset=None), 1.5, warn_below_usd=2.0,
                     warn_below_days=5) is None


# --------------------------------------------------------------------------
# The job: read, record, warn
# --------------------------------------------------------------------------

def test_a_run_records_the_reading_and_warns_once_with_the_runway(db, notices):
    _seed(ts=(T0 - timedelta(days=2)).astimezone(timezone.utc).isoformat(), status="ok",
          remaining=9.0, usage_total=100.0)
    _seed(ts=(T0 - timedelta(days=1)).astimezone(timezone.utc).isoformat(), status="ok",
          remaining=7.5, usage_total=101.5)
    out = pb.run_budget_read(now=T0, get=Get(Resp(200, _limited(6.0, 103.0))))
    assert out["status"] == "ok" and out["stored"] is True
    assert out["spend_per_day"] == pytest.approx(1.5)
    assert out["runway_days"] == pytest.approx(4.0)
    assert out["notice"] == "warning" and out["notified"] is True
    rows = _rows(db)
    assert [r["remaining"] for r in rows] == [9.0, 7.5, 6.0]
    assert rows[-1]["ts"] == "2026-12-02T00:55:00+00:00" and rows[-1]["status"] == "ok"
    assert len(notices) == 1
    event = notices[0]
    assert (event.date, event.kind, event.severity) == (
        "2026-12-02", "provider_budget_low_openrouter", "warning")
    assert "$6.00 left" in event.message and "openrouter.ai/settings/credits" in event.message


def test_a_second_run_the_same_day_carries_the_same_dedupe_key(db, notices):
    pb.run_budget_read(now=T0, get=Get(Resp(200, _limited(1.0, 103.0))))
    pb.run_budget_read(now=T0 + timedelta(hours=3), get=Get(Resp(200, _limited(1.0, 103.1))))
    assert len(notices) == 2 and notices[0].key() == notices[1].key()
    assert notices[0].key() == "2026-12-02|provider_budget_low_openrouter|"


def test_nothing_left_after_a_warning_the_same_day_still_reaches_the_owner(db, notices):
    pb.run_budget_read(now=T0, get=Get(Resp(200, _limited(1.0, 103.0))))
    pb.run_budget_read(now=T0 + timedelta(hours=9), get=Get(Resp(200, _limited(0.0, 104.0))))
    assert [n.severity for n in notices] == ["warning", "critical"]
    assert notices[0].key() != notices[1].key()


def test_a_dark_run_stores_unknown_not_zero_and_stays_silent(db, notices):
    out = pb.run_budget_read(now=T0, get=Get(requests.Timeout("read timed out")))
    assert (out["status"], out["error_type"], out["remaining"]) == ("dark", "timeout", None)
    [row] = _rows(db)
    assert (row["status"], row["error_type"]) == ("dark", "timeout")
    assert row["remaining"] is None and row["limit_amount"] is None    # NULL, never 0.0
    assert notices == []


def test_a_key_with_no_limit_is_recorded_and_stays_silent(db, notices):
    out = pb.run_budget_read(now=T0, get=Get(Resp(200, UNLIMITED)))
    assert (out["status"], out["remaining"], out["notice"]) == ("ok", None, None)
    [row] = _rows(db)
    assert row["remaining"] is None and row["usage_total"] == 112.5
    assert notices == []


def test_a_dead_telemetry_store_still_reads_and_warns(monkeypatch, notices):
    monkeypatch.setattr(log_store, "log_budget_reading", lambda **row: False)
    monkeypatch.setattr(log_store, "budget_reading_rows", lambda *a, **kw: [])
    out = pb.run_budget_read(now=T0, get=Get(Resp(200, _limited(1.0, 103.0))))
    assert out["stored"] is False and out["notice"] == "warning"
    assert len(notices) == 1


def test_the_key_never_reaches_a_log_a_row_or_a_notice(db, notices, caplog):
    caplog.set_level(logging.DEBUG)
    leaky = requests.ConnectionError(f"failed: headers={{'Authorization': 'Bearer {KEY}'}}")
    pb.run_budget_read(now=T0 - timedelta(days=1), get=Get(leaky))
    pb.run_budget_read(now=T0, get=Get(Resp(200, _limited(0.5, 103.0))))
    for record in caplog.records:
        assert KEY not in record.getMessage()
    for stored in db.parent.glob(db.name + "*"):            # the database and its WAL
        assert KEY.encode() not in stored.read_bytes(), stored.name
    assert notices and all(KEY not in n.model_dump_json() for n in notices)


# --------------------------------------------------------------------------
# The job's record and the status route
# --------------------------------------------------------------------------

def _openrouter_only(monkeypatch):
    """Step C added Serper to the job; these step A tests read OpenRouter
    alone (its switch off), and test_serper_sa035c.py covers the two."""
    real_cfg = sch.cfg
    monkeypatch.setattr(sch, "cfg", lambda key, fallback=None, **kw: False
                        if key == "provider_budget.serper.enabled"
                        else real_cfg(key, fallback=fallback, **kw))


def _job(monkeypatch, out: dict) -> dict:
    _openrouter_only(monkeypatch)
    monkeypatch.setattr(pb, "run_budget_read", lambda **kw: out)
    return jr.run_recorded("provider_budget_read",
                           sch.AutomobileScheduler.__new__(sch.AutomobileScheduler)
                           ._provider_budget_job)


def _job_run_row(path: Path) -> dict:
    with sqlite3.connect(str(path)) as conn:
        conn.row_factory = sqlite3.Row
        return dict(conn.execute("SELECT * FROM job_runs ORDER BY id DESC LIMIT 1").fetchone())


def test_a_dark_read_is_a_failed_run_that_says_unknown(db, monkeypatch):
    result = _job(monkeypatch, {"status": "dark", "error_type": "timeout", "remaining": None,
                                "stored": True})
    assert (result["status"], result["error_type"]) == ("failed", "timeout")
    assert result["note"] == "openrouter balance unknown (timeout), not 0"
    assert (result["expected"], result["produced"]) == ({"readings": 1}, {"readings": 0})
    row = _job_run_row(db)
    assert (row["job_id"], row["status"], row["error_type"]) == (
        "provider_budget_read", "failed", "timeout")


def test_an_ok_read_is_an_ok_run(db, monkeypatch):
    result = _job(monkeypatch, {"status": "ok", "error_type": None, "remaining": 6.0,
                                "limit": 20.0, "spend_per_day": 1.5, "runway_days": 4.0,
                                "stored": True, "notice": "warning", "notified": True})
    assert result["status"] == "ok" and result["produced"] == {"readings": 1}
    assert result["note"] == "openrouter warning notice"
    assert _job_run_row(db)["status"] == "ok"


def test_a_job_that_raises_inside_is_recorded_failed_not_crashed(db, monkeypatch):
    def boom(**kw):
        raise RuntimeError("store exploded")
    monkeypatch.setattr(pb, "run_budget_read", boom)
    result = sch.AutomobileScheduler.__new__(sch.AutomobileScheduler)._provider_budget_job()
    assert (result["status"], result["error_type"]) == ("failed", "RuntimeError")


def test_status_shows_none_before_the_first_read(db):
    assert pb.budget_status(now=T0)["openrouter"] == {
        "status": "none", "remaining": None, "note": "never read (job provider_budget_read)"}


def test_status_shows_the_last_ok_reading_beside_a_dark_one(db):
    _seed(ts=(T0 - timedelta(days=2)).astimezone(timezone.utc).isoformat(), status="ok",
          remaining=9.0, limit_amount=20.0, usage_total=100.0)
    _seed(ts=(T0 - timedelta(days=1)).astimezone(timezone.utc).isoformat(), status="ok",
          remaining=7.5, limit_amount=20.0, usage_total=101.5)
    _seed(ts=T0.astimezone(timezone.utc).isoformat(), status="dark", error_type="http_503")
    view = pb.budget_status(now=T0)["openrouter"]
    assert (view["status"], view["remaining"], view["error_type"]) == ("dark", None, "http_503")
    assert view["runway_days"] is None
    assert view["last_ok"]["remaining"] == 7.5
    assert view["spend_per_day"] == pytest.approx(1.5)       # 101.5 - 100.0 over a day


def test_status_says_unreadable_not_never_read_when_telemetry_is_down(monkeypatch):
    monkeypatch.setattr(log_store, "_get_conn", lambda: None)
    assert pb.budget_status(now=T0)["openrouter"] == {"status": "unreadable",
                                                      "remaining": None}


def test_a_low_balance_logs_no_warning_and_a_dark_read_does(db, notices, caplog):
    """The notice is the alert: a WARNING line would also open an operations-
    backlog issue and nag a second time. A dark read sends no notice, so its
    WARNING line is how the backlog surfaces it."""
    caplog.set_level(logging.INFO, logger="core.ops.provider_budget")
    pb.run_budget_read(now=T0, get=Get(Resp(200, _limited(1.0, 103.0))))
    assert notices and not [r for r in caplog.records if r.levelno >= logging.WARNING]
    caplog.clear()
    pb.run_budget_read(now=T0 + timedelta(days=1), get=Get(requests.Timeout("slow")))
    warned = [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]
    assert warned == ["[budget] openrouter read DARK (timeout): balance unknown, not $0"]


def test_the_status_route_carries_the_reading(db, monkeypatch):
    import services.api.routes.scheduler_api as sched_api
    monkeypatch.setattr(sched_api, "_resolve_tickers", lambda t: [])
    _seed(ts=datetime.now(timezone.utc).isoformat(), status="ok", remaining=6.0,
          limit_amount=20.0, usage_total=103.0)
    out = asyncio.run(sched_api.scheduler_status(_owner={"user_id": "primary", "role": "owner"}))
    assert out["provider_budget"]["openrouter"]["remaining"] == 6.0
    assert out["provider_budget"]["openrouter"]["status"] == "ok"


def test_an_existing_telemetry_db_gains_the_table(tmp_path, monkeypatch):
    path = tmp_path / "telemetry.db"
    with sqlite3.connect(str(path)) as conn:          # a database from before SA-035
        conn.execute("CREATE TABLE llm_calls (id INTEGER PRIMARY KEY, ts TEXT NOT NULL,"
                     " caller TEXT NOT NULL, model TEXT NOT NULL)")
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH", str(path), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    try:
        assert log_store.log_budget_reading(provider="openrouter", ts="2026-12-02T00:55:00+00:00",
                                            status="dark", error_type="timeout")
        assert log_store.budget_reading_rows("openrouter")[0]["error_type"] == "timeout"
    finally:
        if log_store._conn is not None:
            log_store._conn.close()
            log_store._conn = None


# --------------------------------------------------------------------------
# Registration and isolation from the pipeline
# --------------------------------------------------------------------------

def _jobs(monkeypatch, enabled: bool) -> dict:
    real_cfg = sch.cfg
    monkeypatch.setattr(sch, "cfg", lambda key, fallback=None, **kw: enabled
                        if key == "provider_budget.enabled"
                        else real_cfg(key, fallback=fallback, **kw))
    return {j.id: j for j in sch.AutomobileScheduler()._scheduler.get_jobs()}


def test_the_job_runs_daily_at_0625_ist_through_the_wrapper(monkeypatch):
    job = _jobs(monkeypatch, True)["provider_budget_read"]
    assert isinstance(job.func, jr.RecordedJob) and job.func.job_id == "provider_budget_read"
    fire = job.trigger.get_next_fire_time(None, datetime(2026, 12, 2, 7, 0, tzinfo=IST))
    assert fire == datetime(2026, 12, 3, 6, 25, tzinfo=IST)
    nxt = job.trigger.get_next_fire_time(fire, fire + timedelta(seconds=1))
    assert nxt == datetime(2026, 12, 4, 6, 25, tzinfo=IST)     # every day, Friday too
    assert "provider_budget_read" in jr.JOB_IDS


def test_the_switch_removes_the_job(monkeypatch):
    assert "provider_budget_read" not in _jobs(monkeypatch, False)


_IMPORTS_READER = re.compile(r"core\.ops\.provider_budget|from core\.ops import[^\n]*provider_budget")


def test_nothing_in_the_pipeline_imports_the_reader():
    """Only the job and the status routes may call it: a balance read must
    never sit on the path of an analysis, a review or a trade. SA-041's report
    (GET /ops/status, the 06:30 watchdog's ping) imports it for the arithmetic
    only, which the next test holds it to."""
    allowed = {"core/ops/provider_budget.py", "services/scheduler/python/scheduler.py",
               "services/api/routes/scheduler_api.py", "core/ops/status.py"}
    found = set()
    for root in ("core", "services", "src", "scripts"):
        for path in (REPO / root).rglob("*.py"):
            if "__pycache__" in path.parts or "node_modules" in path.parts:
                continue
            if _IMPORTS_READER.search(path.read_text(encoding="utf-8-sig")):
                found.add(path.relative_to(REPO).as_posix())
    assert found == allowed - {"core/ops/provider_budget.py"}


# What SA-041's status report may use of the reader: the recorded reading's
# status words and the arithmetic on readings it already has. No read, no record,
# no notice.
_PURE_FOR_THE_REPORT = {"OK", "PROVIDER", "spend_per_day", "serper_spend_per_day", "assess",
                        "assess_serper", "runway_days", "_setting"}


def test_the_status_report_uses_only_the_readers_arithmetic():
    import ast
    tree = ast.parse((REPO / "core/ops/status.py").read_text(encoding="utf-8"))
    used = {node.attr for node in ast.walk(tree)
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
            and node.value.id == "provider_budget"}
    imported = {alias.name for node in ast.walk(tree)
                if isinstance(node, ast.ImportFrom) and node.module == "core.ops.provider_budget"
                for alias in node.names}
    assert used, "the report no longer uses the reader: drop it from the list above"
    assert used | imported <= _PURE_FOR_THE_REPORT, sorted((used | imported) - _PURE_FOR_THE_REPORT)
