"""SA-035 step C: Serper's credits, and why a search failed.

Independent invariants (expected values are written out by hand from the card
and from Serper's GET /account as read in production on 29 Nov 2026,
{"balance": 29054, "rateLimit": 50}, and a wrong key's 403
{"message": "Unauthorized.", "statusCode": 403}):

- A balance read records the account's credits. A failed, refused or
  malformed read, or no key, is `dark`: remaining None, never 0; an answer
  without a number `balance` is malformed (Serper has no "unlimited").
- Spend is the fall of the balance over ok readings at least about a day
  apart; a rise is credits bought, and the sum starts again.
- The owner hears a warning below the configured credits or days of runway and
  critical at 0, saying where to buy; unknown never warns, and Serper's notice
  does not swallow OpenRouter's.
- The job reads both: ok only when both were read and stored, partial when one
  was, failed when neither; a switch leaves Serper out.
- A failed search logs exactly one [serper] line naming its class, so that
  spent credits read differently from a network fault; what the web, news and
  macro searches return is what they returned before this step.
- The key is in the request header and nowhere else.
"""
from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import requests

import core.ops.provider_budget as pb
import services.data.fetchers.news as news_mod
import services.data.fetchers.serper_errors as se
import services.data.stores.log_store as log_store
import services.scheduler.python.job_runs as jr
import services.scheduler.python.scheduler as sch
from backend.shared.config import settings as shared_settings
from core.config import settings
from core.ops.error_backlog import normalize
from services.background.macro_news_fetcher import MacroNewsFetcher

IST = ZoneInfo("Asia/Kolkata")
KEY = "serperTESTKEY0123456789abcdefDoNotLeak"
T0 = datetime(2026, 12, 2, 6, 25, tzinfo=IST)           # a Wednesday, the job's time
URL = "https://google.serper.dev/account"
PRODUCTION_ANSWER = {"balance": 29054, "rateLimit": 50}


class Resp:
    def __init__(self, status: int = 200, body=None, bad_json: bool = False, text: str = ""):
        self.status_code = status
        self._body = body
        self._bad_json = bad_json
        self.text = text

    def json(self):
        if self._bad_json:
            raise requests.exceptions.JSONDecodeError("Expecting value", "<html>", 0)
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} Client Error for url: x",
                                     response=self)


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


@pytest.fixture(autouse=True)
def _keys(monkeypatch):
    for module in (settings, shared_settings):
        monkeypatch.setattr(module, "SERPER_API_KEY", KEY, raising=False)
        monkeypatch.setattr(module, "NEWSAPI_KEY", "", raising=False)
    monkeypatch.setattr(news_mod, "record_call", lambda api: None)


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


def _seed(days_ago: float, remaining, status: str = "ok", provider: str = "serper") -> None:
    ts = (T0 - timedelta(days=days_ago)).astimezone(timezone.utc).isoformat()
    assert log_store.log_budget_reading(provider=provider, ts=ts, status=status,
                                        remaining=remaining, unit="credits")


def _reading(days_ago: float, remaining, status: str = "ok") -> dict:
    return {"status": status, "remaining": remaining,
            "ts": (T0 - timedelta(days=days_ago)).astimezone(timezone.utc).isoformat()}


# --------------------------------------------------------------------------
# One balance read
# --------------------------------------------------------------------------

def test_the_account_answer_reads_the_credits_left_with_one_request():
    get = Get(Resp(200, PRODUCTION_ANSWER))
    reading = pb.read_serper(get=get, now=T0, timeout=10)
    assert (reading["provider"], reading["status"], reading["remaining"],
            reading["unit"]) == ("serper", "ok", 29054.0, "credits")
    assert reading["ts"] == "2026-12-02T00:55:00+00:00"
    assert reading["limit_amount"] is None and reading["usage_total"] is None
    assert get.calls == [(URL, {"X-API-KEY": KEY}, 10)]


def test_nothing_left_is_a_real_zero_not_a_dark_read():
    reading = pb.read_serper(get=Get(Resp(200, {"balance": 0, "rateLimit": 50})), now=T0)
    assert (reading["status"], reading["remaining"]) == ("ok", 0.0)


@pytest.mark.parametrize("body", [
    {}, {"rateLimit": 50}, {"balance": None}, {"balance": "29054"}, {"balance": True},
    {"balance": float("nan")}, {"balance": float("inf")}, [29054], "29054", None])
def test_an_answer_without_a_number_balance_is_dark_never_zero(body):
    reading = pb.read_serper(get=Get(Resp(200, body)), now=T0)
    assert (reading["status"], reading["error_type"], reading["remaining"]) == (
        "dark", "malformed", None)


def test_an_answer_that_is_not_json_is_dark():
    reading = pb.read_serper(get=Get(Resp(200, bad_json=True)), now=T0)
    assert (reading["status"], reading["error_type"], reading["remaining"]) == (
        "dark", "malformed", None)


@pytest.mark.parametrize("result, error_type", [
    (Resp(403, {"message": "Unauthorized.", "statusCode": 403}), "http_403"),
    (Resp(500, {}), "http_500"),
    (requests.Timeout("slow"), "timeout"),
    (requests.ConnectionError("reset"), "network"),
])
def test_a_failed_read_is_dark_after_one_attempt(result, error_type):
    get = Get(result)
    reading = pb.read_serper(get=get, now=T0)
    assert (reading["status"], reading["error_type"], reading["remaining"]) == (
        "dark", error_type, None)
    assert len(get.calls) == 1


def test_without_a_key_nothing_is_sent_and_the_read_is_dark(monkeypatch):
    monkeypatch.setattr(settings, "SERPER_API_KEY", "", raising=False)
    get = Get(Resp(200, PRODUCTION_ANSWER))
    reading = pb.read_serper(get=get, now=T0)
    assert (reading["status"], reading["error_type"], reading["remaining"]) == (
        "dark", "no_key", None)
    assert get.calls == []


# --------------------------------------------------------------------------
# Spend and the notice
# --------------------------------------------------------------------------

def test_spend_is_the_fall_of_the_balance_over_the_days():
    readings = [_reading(0, 29000), _reading(1, 29150), _reading(2, 29300)]
    assert pb.serper_spend_per_day(readings) == pytest.approx(150.0)


def test_a_purchase_restarts_the_spend():
    # bought between two days ago (200) and yesterday (50,000): only the two
    # readings after it count
    readings = [_reading(0, 49900), _reading(1, 50000), _reading(2, 200), _reading(3, 330)]
    assert pb.serper_spend_per_day(readings) == pytest.approx(100.0)


def test_the_morning_after_a_purchase_has_no_spend_yet():
    assert pb.serper_spend_per_day([_reading(0, 50000), _reading(1, 200)]) is None


def test_dark_readings_are_skipped_and_readings_under_a_day_apart_give_nothing():
    assert pb.serper_spend_per_day(
        [_reading(0, 28900), _reading(1, None, "dark"), _reading(2, 29100)]
    ) == pytest.approx(100.0)
    assert pb.serper_spend_per_day([_reading(0, 29000), _reading(0.5, 29100)]) is None
    assert pb.serper_spend_per_day([_reading(0, 29000)]) is None


def test_openrouters_spend_is_still_from_all_time_usage():
    readings = [{**_reading(0, 6.0), "usage_total": 103.0},
                {**_reading(2, 9.0), "usage_total": 100.0}]
    assert pb.spend_per_day(readings) == pytest.approx(1.5)


def _assess(remaining, spend=None, status="ok"):
    return pb.assess_serper({"status": status, "remaining": remaining}, spend,
                            warn_below_credits=1000, warn_below_days=7)


def test_few_credits_warn_even_when_the_spend_is_unknown_and_say_where_to_buy():
    notice = _assess(900.0)
    assert notice["severity"] == "warning" and notice["headline"] == "900 credits left."
    assert "serper.dev" in notice["next_step"]


def test_a_short_runway_warns_although_the_credits_are_above_the_floor():
    notice = _assess(5000.0, 1000.0)                      # 5 days
    assert notice["severity"] == "warning"
    assert notice["headline"] == "5,000 credits left, about 5.0 days at 1,000 a day."
    assert notice["runway_days"] == pytest.approx(5.0)


@pytest.mark.parametrize("remaining, spend", [
    (29054.0, 146.0),          # production on 29 Nov: about 199 days
    (1000.0, None),            # at the floor is not below it
    (7000.0, 1000.0),          # 7 days is not below 7
])
def test_enough_left_is_silent(remaining, spend):
    assert _assess(remaining, spend) is None


@pytest.mark.parametrize("remaining", [0.0, -3.0])
def test_nothing_left_is_critical(remaining):
    notice = _assess(remaining, 146.0)
    assert notice["severity"] == "critical" and "serper.dev" in notice["next_step"]


def test_unknown_never_warns():
    assert _assess(None, 146.0, status="dark") is None
    assert _assess(None, 146.0) is None


def test_a_run_records_the_reading_and_warns_once_with_the_runway(db, notices):
    _seed(2, 1400)
    _seed(1, 1200)
    out = pb.run_serper_read(now=T0, get=Get(Resp(200, {"balance": 1000, "rateLimit": 50})))
    assert (out["status"], out["stored"], out["remaining"]) == ("ok", True, 1000.0)
    assert out["spend_per_day"] == pytest.approx(200.0)   # (1400 - 1000) / 2 days
    assert out["runway_days"] == pytest.approx(5.0)
    assert (out["notice"], out["notified"]) == ("warning", True)
    rows = _rows(db)
    assert [r["remaining"] for r in rows] == [1400, 1200, 1000]
    assert (rows[-1]["provider"], rows[-1]["status"], rows[-1]["unit"]) == (
        "serper", "ok", "credits")
    [event] = notices
    assert (event.date, event.kind, event.severity, event.title) == (
        "2026-12-02", "provider_budget_low_serper", "warning", "Serper balance")
    assert "1,000 credits left" in event.message and "serper.dev" in event.message


def test_serpers_notice_does_not_swallow_openrouters_the_same_day(db, notices):
    pb._notify(_assess(900.0), T0, pb.SERPER)
    pb._notify({"severity": "warning", "headline": "$1.00 left.", "next_step": "x"}, T0)
    pb._notify(_assess(0.0), T0, pb.SERPER)
    assert len({n.key() for n in notices}) == 3


def test_a_serper_run_does_not_read_openrouters_history(db, notices):
    _seed(1, 9.0, provider="openrouter")
    out = pb.run_serper_read(now=T0, get=Get(Resp(200, PRODUCTION_ANSWER)))
    assert out["spend_per_day"] is None and out["notice"] is None


def test_a_dark_run_stores_null_stays_silent_and_warns_in_the_log(db, notices, caplog):
    caplog.set_level(logging.INFO, logger="core.ops.provider_budget")
    out = pb.run_serper_read(now=T0, get=Get(requests.Timeout("slow")))
    assert (out["status"], out["error_type"], out["remaining"]) == ("dark", "timeout", None)
    [row] = _rows(db)
    assert row["remaining"] is None and row["status"] == "dark"        # NULL, never 0.0
    assert notices == []
    assert [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING] == [
        "[budget] serper read DARK (timeout): credits unknown, not 0"]


def test_an_ok_run_logs_no_warning(db, notices, caplog):
    caplog.set_level(logging.INFO, logger="core.ops.provider_budget")
    pb.run_serper_read(now=T0, get=Get(Resp(200, {"balance": 900})))
    assert notices and not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_the_key_never_reaches_a_log_a_row_or_a_notice(db, notices, caplog):
    caplog.set_level(logging.DEBUG)
    leaky = requests.ConnectionError(f"failed: headers={{'X-API-KEY': '{KEY}'}}")
    pb.run_serper_read(now=T0 - timedelta(days=1), get=Get(leaky))
    pb.run_serper_read(now=T0, get=Get(Resp(200, {"balance": 12})))
    for record in caplog.records:
        assert KEY not in record.getMessage()
    for stored in db.parent.glob(db.name + "*"):
        assert KEY.encode() not in stored.read_bytes(), stored.name
    assert notices and all(KEY not in n.model_dump_json() for n in notices)


# --------------------------------------------------------------------------
# The job and the status route
# --------------------------------------------------------------------------

def _ok(remaining, **extra) -> dict:
    return {"status": "ok", "error_type": None, "remaining": remaining, "stored": True,
            "notice": None, "notified": False, **extra}


def _dark(error_type: str) -> dict:
    return {"status": "dark", "error_type": error_type, "remaining": None, "stored": True,
            "notice": None, "notified": False}


def _run_job(monkeypatch, openrouter: dict, serper: dict | None, enabled: bool = True):
    called: list[str] = []
    monkeypatch.setattr(pb, "run_budget_read", lambda **kw: openrouter)
    monkeypatch.setattr(pb, "run_serper_read",
                        lambda **kw: called.append("serper") or serper)
    real_cfg = sch.cfg
    monkeypatch.setattr(sch, "cfg", lambda key, fallback=None, **kw: enabled
                        if key == "provider_budget.serper.enabled"
                        else real_cfg(key, fallback=fallback, **kw))
    result = sch.AutomobileScheduler.__new__(sch.AutomobileScheduler)._provider_budget_job()
    return result, called


def test_both_balances_read_and_stored_is_an_ok_run(monkeypatch):
    result, _ = _run_job(monkeypatch, _ok(6.0), _ok(29054.0))
    assert (result["status"], result["error_type"], result["note"]) == ("ok", None, None)
    assert (result["expected"], result["produced"]) == ({"readings": 2}, {"readings": 2})
    assert result["detail"]["serper"]["remaining"] == 29054.0
    assert result["detail"]["openrouter"]["remaining"] == 6.0


def test_one_dark_balance_is_a_partial_run_that_names_it(monkeypatch):
    result, _ = _run_job(monkeypatch, _ok(6.0), _dark("http_403"))
    assert (result["status"], result["error_type"]) == ("partial", "http_403")
    assert result["note"] == "serper balance unknown (http_403), not 0"
    assert (result["expected"], result["produced"]) == ({"readings": 2}, {"readings": 1})


def test_two_dark_balances_are_a_failed_run(monkeypatch):
    result, _ = _run_job(monkeypatch, _dark("timeout"), _dark("no_key"))
    assert (result["status"], result["error_type"]) == ("failed", "timeout")
    assert result["note"] == ("openrouter balance unknown (timeout), not 0; "
                              "serper balance unknown (no_key), not 0")
    assert result["produced"] == {"readings": 0}


def test_a_reading_not_stored_is_partial_not_failed(monkeypatch):
    result, _ = _run_job(monkeypatch, {**_ok(6.0), "stored": False},
                         {**_ok(29054.0), "stored": False})
    assert (result["status"], result["produced"]) == ("partial", {"readings": 0})
    assert result["note"] == "openrouter reading not stored; serper reading not stored"


def test_the_notes_carry_each_notice_and_the_unlimited_key(monkeypatch):
    result, _ = _run_job(monkeypatch, _ok(None), _ok(900.0, notice="warning"))
    assert result["status"] == "ok"
    assert result["note"] == ("openrouter: the key has no limit, remaining unknown; "
                              "serper warning notice")


def test_the_switch_leaves_serper_out(monkeypatch):
    result, called = _run_job(monkeypatch, _ok(6.0), _dark("timeout"), enabled=False)
    assert called == []
    assert (result["status"], result["expected"]) == ("ok", {"readings": 1})
    assert "serper" not in result["detail"]


def test_the_job_run_is_recorded_through_the_wrapper(db, monkeypatch):
    monkeypatch.setattr(pb, "run_budget_read", lambda **kw: _ok(6.0))
    monkeypatch.setattr(pb, "run_serper_read", lambda **kw: _dark("network"))
    jr.run_recorded("provider_budget_read",
                    sch.AutomobileScheduler.__new__(sch.AutomobileScheduler)._provider_budget_job)
    with sqlite3.connect(str(db)) as conn:
        row = conn.execute("SELECT job_id, status, error_type FROM job_runs "
                           "ORDER BY id DESC LIMIT 1").fetchone()
    assert row == ("provider_budget_read", "partial", "network")


def test_the_job_name_names_both_providers(monkeypatch):
    job = {j.id: j for j in sch.AutomobileScheduler()._scheduler.get_jobs()}[
        "provider_budget_read"]
    assert job.name == "Provider balance read (OpenRouter and Serper, SA-035)"


def test_config_carries_the_serper_thresholds():
    from backend.shared.config.settings.loader import cfg
    assert cfg("provider_budget.serper.enabled") is True
    assert cfg("provider_budget.serper.warn_below_credits") == 1000
    assert cfg("provider_budget.serper.warn_below_days") == 7


def test_status_shows_both_providers_and_the_last_ok_serper_beside_a_dark_one(db):
    _seed(2, 29300)
    _seed(1, 29150)
    _seed(0, None, "dark")
    view = pb.budget_status(now=T0)
    assert view["openrouter"]["status"] == "none"
    serper = view["serper"]
    assert (serper["status"], serper["remaining"], serper["unit"]) == (
        "dark", None, "credits")
    assert serper["last_ok"]["remaining"] == 29150
    assert serper["spend_per_day"] == pytest.approx(150.0)
    assert serper["runway_days"] is None


def test_status_says_unreadable_for_both_when_telemetry_is_down(monkeypatch):
    monkeypatch.setattr(log_store, "_get_conn", lambda: None)
    assert pb.budget_status(now=T0) == {
        "openrouter": {"status": "unreadable", "remaining": None},
        "serper": {"status": "unreadable", "remaining": None}}


def test_the_status_route_carries_serpers_reading(db, monkeypatch):
    import services.api.routes.scheduler_api as sched_api
    monkeypatch.setattr(sched_api, "_resolve_tickers", lambda t: [])
    ts = datetime.now(timezone.utc).isoformat()
    assert log_store.log_budget_reading(provider="serper", ts=ts, status="ok",
                                        remaining=29054.0, unit="credits")
    out = asyncio.run(sched_api.scheduler_status(_owner={"user_id": "primary", "role": "owner"}))
    assert out["provider_budget"]["serper"]["remaining"] == 29054.0
    assert out["provider_budget"]["serper"]["runway_days"] is None


# --------------------------------------------------------------------------
# Why a search failed
# --------------------------------------------------------------------------

def _http(status: int, body=None, **kw) -> requests.HTTPError:
    return requests.HTTPError("x", response=Resp(status, body, **kw))


@pytest.mark.parametrize("exc, expected_class, status", [
    (_http(400, {"message": "Not enough credits", "statusCode": 400}), "credits", 400),
    (_http(402, {}), "credits", 402),
    (_http(403, {"message": "You are out of credit"}), "credits", 403),
    (_http(403, {"message": "Unauthorized.", "statusCode": 403}), "auth", 403),
    (_http(401, {}), "auth", 401),
    (_http(429, {"message": "Too many requests"}), "rate_limit", 429),
    (_http(400, {"message": "Missing query parameter"}), "other", 400),
    (_http(400, {"message": "unaccredited request"}), "other", 400),
    (_http(500, {"message": "credits service down"}), "other", 500),
    (_http(504, {}), "network", 504),
    (_http(408, {}), "network", 408),
    (requests.ConnectionError("reset"), "network", None),
    (requests.ConnectTimeout("slow"), "network", None),
    (requests.ReadTimeout("slow"), "network", None),
    (requests.exceptions.SSLError("bad handshake"), "network", None),
    (requests.exceptions.ChunkedEncodingError("cut"), "network", None),
    (TimeoutError(), "network", None),
    (requests.exceptions.JSONDecodeError("Expecting value", "<html>", 0), "invalid_output", None),
    (ValueError("Expecting value"), "invalid_output", None),
    (requests.exceptions.InvalidHeader("bad header"), "other", None),
    (requests.exceptions.InvalidURL("bad url"), "other", None),
    (UnicodeEncodeError("latin-1", "key\u2019", 3, 4, "ordinal not in range(256)"),
     "other", None),                                      # a key that cannot be sent
    (AttributeError("'list' object has no attribute 'get'"), "other", None),
    (requests.HTTPError("no response object"), "other", None),
])
def test_a_failure_is_classified(exc, expected_class, status):
    got_class, got_status, _ = se.classify(exc, KEY)
    assert (got_class, got_status) == (expected_class, status)


def _serper_lines(caplog) -> list[logging.LogRecord]:
    return [r for r in caplog.records
            if r.levelno >= logging.WARNING and r.getMessage().startswith("[serper] ")]


def _search(path: str, query: str = "q"):
    if path == "web":
        return news_mod.search_serper(query, n=3)
    if path == "news":
        return news_mod.search_serper_news_status(query, n=3)
    return MacroNewsFetcher.__new__(MacroNewsFetcher)._serper_news(query)


FAILURES = {
    "spent credits": (Resp(400, {"message": "Not enough credits"}), "CREDITS class=credits status=400",
                      logging.ERROR, ([], "exhausted")),
    "any other 400": (Resp(400, {"message": "Missing query parameter"}), "OTHER class=other status=400",
                      logging.WARNING, ([], "exhausted")),       # as before this step
    "402": (Resp(402, {}), "CREDITS class=credits status=402", logging.ERROR, ([], "http_402")),
    "wrong key": (Resp(403, {"message": "Unauthorized."}), "AUTH class=auth status=403",
                  logging.ERROR, ([], "http_403")),
    "rate limited": (Resp(429, {}), "RATE_LIMIT class=rate_limit status=429", logging.WARNING,
                     ([], "http_429")),
    "server error": (Resp(503, bad_json=True, text="<html>down</html>"),
                     "OTHER class=other status=503", logging.WARNING, ([], "http_503")),
    "no connection": (requests.ConnectionError("reset"), "NETWORK class=network status=none",
                      logging.WARNING, ([], "error")),
    "timeout": (requests.ReadTimeout("slow"), "NETWORK class=network status=none",
                logging.WARNING, ([], "error")),
    "not json": (Resp(200, bad_json=True), "INVALID_OUTPUT class=invalid_output status=none",
                 logging.WARNING, ([], "error")),
}


def _fake_post(result):
    def post(url, headers=None, json=None, timeout=None):
        if isinstance(result, BaseException):
            raise result
        return result
    return post


@pytest.mark.parametrize("path", ["web", "news", "macro"])
@pytest.mark.parametrize("name", list(FAILURES))
def test_a_failed_search_logs_one_line_and_returns_what_it_returned_before(
        monkeypatch, caplog, path, name):
    result, label, level, news_returns = FAILURES[name]
    caplog.set_level(logging.INFO)
    post = _fake_post(result)
    monkeypatch.setattr(news_mod.requests, "post", post)
    monkeypatch.setattr(requests, "post", post)
    out = _search(path)
    assert out == (news_returns if path == "news" else [])
    [record] = _serper_lines(caplog)
    assert record.getMessage().startswith(f"[serper] {label} search={path} query='q': ")
    assert record.levelno == level
    warnings = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert warnings == [record]                          # one line, not two


@pytest.mark.parametrize("path", ["web", "news", "macro"])
def test_a_successful_search_logs_no_failure_line(monkeypatch, caplog, path):
    caplog.set_level(logging.DEBUG)
    body = {"organic": [{"title": "t", "link": "https://a.example/x"}],
            "news": [{"title": "t", "link": "https://a.example/x"}]}
    post = _fake_post(Resp(200, body))
    monkeypatch.setattr(news_mod.requests, "post", post)
    monkeypatch.setattr(requests, "post", post)
    assert _search(path)
    assert _serper_lines(caplog) == []


def test_a_credit_line_says_what_to_do_and_quotes_serpers_message(caplog):
    caplog.set_level(logging.INFO)
    se.log_serper_failure(_http(400, {"message": "Not enough credits"}), search="news",
                          query="TCS news")
    [record] = _serper_lines(caplog)
    assert record.getMessage() == (
        "[serper] CREDITS class=credits status=400 search=news query='TCS news': "
        "Not enough credits (buy credits at serper.dev; the daily balance read shows "
        "what is left)")


@pytest.mark.parametrize("exc", [
    _http(403, {"message": f"key {KEY} is not valid"}),
    _http(500, bad_json=True, text=f"trace: X-API-KEY={KEY}"),
    requests.ConnectionError(f"headers={{'X-API-KEY': '{KEY}'}}"),
    requests.exceptions.InvalidHeader(f"Invalid header value: '{KEY}\\n'"),
])
def test_the_key_never_reaches_a_search_log_line(caplog, exc):
    caplog.set_level(logging.DEBUG)
    se.log_serper_failure(exc, search="web", query="q", key=KEY)
    text = "\n".join(r.getMessage() + str(r.exc_text or "") + repr(r.exc_info or "")
                     for r in caplog.records)
    assert caplog.records and KEY not in text


def test_a_key_that_cannot_go_into_a_header_is_logged_without_a_traceback(caplog):
    caplog.set_level(logging.DEBUG)
    key = KEY + "\u2019"                                  # a pasted smart quote
    try:
        key.encode("latin-1")                             # what http.client does with it
    except UnicodeEncodeError as exc:
        se.log_serper_failure(exc, search="web", query="q", key=key)
    record = caplog.records[-1]
    assert record.getMessage().startswith("[serper] OTHER class=other status=none")
    assert record.exc_info is None and KEY not in record.getMessage()


def test_a_key_cut_by_the_message_limit_leaves_none_of_it(caplog):
    caplog.set_level(logging.DEBUG)
    message = "x" * (se.MESSAGE_MAX - 10) + KEY
    se.log_serper_failure(_http(400, {"message": message}), search="web", query="q", key=KEY)
    assert KEY[:8] not in caplog.records[-1].getMessage()


@pytest.mark.parametrize("path", ["web", "news", "macro"])
def test_the_real_search_paths_pass_the_key_for_removal(monkeypatch, caplog, path):
    caplog.set_level(logging.DEBUG)
    post = _fake_post(Resp(400, {"message": f"bad request from {KEY}"}))
    monkeypatch.setattr(news_mod.requests, "post", post)
    monkeypatch.setattr(requests, "post", post)
    _search(path)
    assert all(KEY not in r.getMessage() for r in caplog.records)
    assert "<key>" in _serper_lines(caplog)[0].getMessage()


def test_an_unexpected_fault_keeps_its_traceback_and_a_requests_error_has_none(caplog):
    caplog.set_level(logging.WARNING)
    try:
        raise AttributeError("'list' object has no attribute 'get'")
    except AttributeError as exc:
        se.log_serper_failure(exc, search="macro", query="q")
    assert caplog.records[-1].exc_info is not None
    se.log_serper_failure(requests.ConnectionError("reset"), search="macro", query="q")
    assert caplog.records[-1].exc_info is None


def test_the_logger_never_raises(monkeypatch, caplog):
    class Broken:
        status_code = 400

        def json(self):
            raise RuntimeError("broken")

    caplog.set_level(logging.WARNING)
    assert se.log_serper_failure(requests.HTTPError("x", response=Broken()),
                                 search="web", query="q") == "other"
    assert "was not classified" in caplog.records[-1].getMessage()


def test_each_class_is_its_own_backlog_issue_whatever_the_search_asked(caplog):
    caplog.set_level(logging.WARNING)

    def template(exc, query):
        se.log_serper_failure(exc, search="web", query=query, key=KEY)
        return normalize(caplog.records[-1].getMessage())     # the logged line itself

    credits = _http(400, {"message": "Not enough credits"})
    network = requests.ConnectionError("reset")
    assert template(credits, "RELIANCE NSE news") == template(credits, "India's repo rate 2026")
    assert len({template(credits, "q"), template(network, "q"),
                template(_http(403, {"message": "Unauthorized."}), "q"),
                template(_http(429, {}), "q")}) == 4
