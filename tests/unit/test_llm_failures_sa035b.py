"""SA-035 step B: every failed model call classified at the one client factory,
recorded with its class, and the first credits refusal of a day alerted.

Independent invariants. Expected values are written out by hand from the
card, the sequencing note in STATE and OpenRouter's documented errors (read
29 Nov 2026: 401 invalid key, 402 too few credits, including the in-flight
budget form; a spent key limit or workspace budget is a 403 naming its
limit_source; 403 moderation; 408 timeout; 429 rate limit; 502/503 provider
down; an error after generation started comes back in a 200 body). Every
call goes through the real OpenAI SDK (2.32) over an httpx MockTransport, so
the exceptions and answers are the SDK's own, and no socket is opened.

- The class: 402 and the "can only afford" form are credits; a 403 that
  names a spent limit is credits, a moderation 403 other, any other 403
  auth; 401 auth; 429 rate_limit; a timeout, a refused connection, 408 and
  504 network; 400, 404, 5xx other; an error in a 200 body takes its code's
  class.
- The observer changes nothing a caller gets: the same exception class,
  status and body, or the same answer, as the plain SDK client; and an error
  inside the observer never replaces them.
- One labelled line per failed call ([llm] CREDITS class=credits ...),
  ERROR for credits and auth.
- No key or token in a log line, a telemetry row, a JSONL line or an alert,
  even when the provider's message echoes it.
- The caller's telemetry row stores the class and status of its own call;
  a success stores neither; a caller-named class wins; a failure the
  observer did not see is `other`; a failure older than two minutes, or of
  an earlier call, is never borrowed.
- The deep dive, the aggregator and the ticker resolution record their
  failed calls (before step B only their successes were rows).
- The streak counts each model call once (it was fed by record_llm_call,
  and the deep dive never fed it); the low-balance pattern (large calls
  refused, small ones succeed, interleaved) still alerts, once, at the first
  refusal.
- The credits alert: once per IST day, naming the last balance reading
  (unknown is never $0), sent on its own thread so the refused call returns
  at once; another worker's alert for the day counts.
- The ThesisReviewer's unreadable JSON is a failed call of class
  invalid_output with its tokens; the review it returns is unchanged.
"""
from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
import threading
import time
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
from zoneinfo import ZoneInfo

import httpx
import openai
import pytest

import core.delivery.ops_alerts as ops_alerts
import services.clients.llm_client as llm_client
import services.clients.llm_failures as lf
import services.data.stores.log_store as log_store
import services.data.stores.run_logger as run_logger
from core.config import settings

IST = ZoneInfo("Asia/Kolkata")
REAL_DISPATCH = ops_alerts._dispatch    # the autouse fixture below replaces it
KEY = "sk-or-v1-5ea035bTESTKEYdoNotLeak0123456789abcdef"
BASE = "https://openrouter.ai/api/v1"
MODEL = "qwen/qwen3.7-max"

AFFORD = ("This request requires more credits, or fewer max_tokens. You requested up "
          "to 4096 tokens, but can only afford 1312. To increase, visit "
          "https://openrouter.ai/settings/credits and upgrade to a paid account")
IN_FLIGHT = {"code": 402, "message": "This request would exceed your available credits "
             "given your current in-flight requests. Retry after in-flight requests "
             "settle, or add credits.",
             "metadata": {"reason": "in_flight_budget_exhausted",
                          "limit_source": "openrouter_in_flight_budget"}}
OK_BODY = {"id": "gen-ok", "object": "chat.completion", "created": 1764400000,
           "model": MODEL,
           "choices": [{"index": 0, "finish_reason": "stop",
                        "message": {"role": "assistant", "content": '{"ok": true}'}}],
           "usage": {"prompt_tokens": 120, "completion_tokens": 30, "total_tokens": 150}}


def _err(code: int, message: str, metadata: dict | None = None) -> dict:
    body = {"code": code, "message": message}
    if metadata is not None:
        body["metadata"] = metadata
    return {"error": body}


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _isolated(monkeypatch, tmp_path):
    """The key, the alert state, the alert guard and the dispatch, per test.
    The dispatch runs the send inline (`dispatched` records it too), unless a
    test asks for the real thread: a thread left running writes into a later
    test's telemetry database, and into one that test is closing (a segfault)."""
    monkeypatch.setattr(ops_alerts, "_dispatch", lambda send: send())
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", KEY, raising=False)
    monkeypatch.setattr(settings, "OPENROUTER_BASE_URL", BASE, raising=False)
    monkeypatch.setattr(ops_alerts, "_STATE_PATH", tmp_path / "ops_alerts_state.json")
    monkeypatch.setattr(ops_alerts, "_credits_alerted_on", None)
    lf._last.set(None)
    yield
    lf._last.set(None)


@pytest.fixture
def dispatched(monkeypatch):
    sends: list = []

    def inline(send):
        sends.append(send)
        send()
    monkeypatch.setattr(ops_alerts, "_dispatch", inline)
    return sends


@pytest.fixture
def owner(monkeypatch):
    """Every event handed to the owner's alert entry point."""
    import core.delivery.alerts as alerts
    events: list = []

    def emit_owner_alerts(evts, title="StockAgent ops alert", sent_log=None):
        events.extend(evts)
        return {"users": {}, "emitted": len(evts)}
    monkeypatch.setattr(alerts, "emit_owner_alerts", emit_owner_alerts)
    return events


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "telemetry.db"
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH", str(path), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    yield path
    if log_store._conn is not None:
        log_store._conn.close()
        log_store._conn = None


def _calls(path: Path) -> list[dict]:
    with sqlite3.connect(str(path)) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute("SELECT * FROM llm_calls ORDER BY id")]


def _respond(status: int, body, headers: dict | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        if isinstance(body, BaseException):
            raise body
        return httpx.Response(status, json=body, headers=headers or {})
    return handler


def _client(handler, cls=None):
    cls = cls or llm_client.ObservedOpenAI
    return cls(api_key=KEY, base_url=BASE, max_retries=0,
               http_client=httpx.Client(transport=httpx.MockTransport(handler)))


def _plain(handler):
    return openai.OpenAI(api_key=KEY, base_url=BASE, max_retries=0,
                         http_client=httpx.Client(transport=httpx.MockTransport(handler)))


def _call(client, **kw):
    return client.chat.completions.create(
        model=MODEL, messages=[{"role": "user", "content": "q"}], **kw)


def _outcome(client):
    try:
        return "answer", _call(client)
    except Exception as exc:     # noqa: BLE001 — the outcome under test
        return "raised", exc


def _labels(caplog) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.getMessage().startswith("[llm] ")]


def _streak(tmp_path) -> int:
    path = tmp_path / "ops_alerts_state.json"
    if not path.exists():
        return 0
    return int(json.loads(path.read_text(encoding="utf-8")).get("llm_consecutive_failures", 0))


# --------------------------------------------------------------------------
# The class of each failure
# --------------------------------------------------------------------------

STATUS_CASES = [
    # (name, status, body, class, status stored)
    ("402 can only afford", 402, _err(402, AFFORD), "credits", 402),
    ("402 insufficient credits", 402,
     _err(402, "Insufficient credits. Add more using https://openrouter.ai/credits"),
     "credits", 402),
    ("402 in-flight budget", 402, {"error": IN_FLIGHT}, "credits", 402),
    ("402 whose message names no credits", 402, _err(402, "Payment Required"),
     "credits", 402),
    ("403 key limit spent", 403,
     _err(403, "Key limit exceeded", {"limit_source": "openrouter_key_limit",
                                      "limit_usd": 20, "spend_usd": 20.01}),
     "credits", 403),
    ("403 workspace budget, no metadata", 403, _err(403, "Workspace budget exceeded"),
     "credits", 403),
    ("403 moderation", 403,
     _err(403, "Input was flagged", {"reasons": ["harassment"], "flagged_input": "..."}),
     "other", 403),
    ("403 permission", 403, _err(403, "Forbidden"), "auth", 403),
    ("401 invalid key", 401, _err(401, "User not found."), "auth", 401),
    ("429 rate limit", 429, _err(429, "Rate limit exceeded",
                                 {"error_type": "rate_limit_exceeded"}), "rate_limit", 429),
    ("408 timeout", 408, _err(408, "Your request timed out"), "network", 408),
    ("504 gateway timeout", 504, _err(504, "Gateway timeout"), "network", 504),
    ("400 bad request", 400, _err(400, "Invalid model"), "other", 400),
    ("400 that says the credits ran out", 400, _err(400, AFFORD), "credits", 400),
    ("404", 404, _err(404, "No endpoints found"), "other", 404),
    ("502 model down", 502, _err(502, "Provider returned error"), "other", 502),
    ("503 no provider", 503, _err(503, "No available provider"), "other", 503),
]


@pytest.mark.parametrize("name,status,body,cls,stored", STATUS_CASES,
                         ids=[c[0] for c in STATUS_CASES])
def test_an_http_error_is_classified_and_raised_unchanged(name, status, body, cls, stored,
                                                          caplog):
    handler = _respond(status, body)
    got, plain = _outcome(_client(handler)), _outcome(_plain(handler))
    assert got[0] == plain[0] == "raised"
    assert type(got[1]) is type(plain[1])
    assert (got[1].status_code, got[1].body) == (plain[1].status_code, plain[1].body)
    failure = lf.last_failure()
    assert (failure.error_class, failure.status, failure.where) == (cls, stored, "status")
    assert failure.model == MODEL
    labels = _labels(caplog)
    assert len(labels) == 1
    assert labels[0].getMessage().startswith(f"[llm] {cls.upper()} class={cls} status={stored}")
    assert labels[0].levelno == (logging.ERROR if cls in ("credits", "auth") else logging.WARNING)


def test_the_in_flight_402_keeps_its_reason():
    _outcome(_client(_respond(402, {"error": IN_FLIGHT}, {"Retry-After": "2"})))
    assert lf.last_failure().reason == "in_flight_budget_exhausted"


@pytest.mark.parametrize("raised", [httpx.ReadTimeout("read timed out"),
                                    httpx.ConnectTimeout("connect timed out"),
                                    httpx.ConnectError("connection refused")])
def test_no_answer_is_network_with_no_status(raised, caplog):
    kind, exc = _outcome(_client(_respond(0, raised)))
    assert kind == "raised" and isinstance(exc, openai.APIConnectionError)
    failure = lf.last_failure()
    assert (failure.error_class, failure.status, failure.where) == ("network", None, "transport")
    assert len(_labels(caplog)) == 1


def test_an_error_in_a_200_body_with_no_choices_is_returned_unchanged_and_classified():
    """OpenRouter's form for a failure after generation started (non-streaming):
    a 200 whose body holds only `error`. The SDK hands it back as an answer
    with no choices; the caller then fails on choices[0], as before."""
    body = {"id": "gen-1", **{"error": IN_FLIGHT}}
    kind, answer = _outcome(_client(_respond(200, body)))
    kind_plain, answer_plain = _outcome(_plain(_respond(200, body)))
    assert kind == kind_plain == "answer"
    assert answer.model_dump() == answer_plain.model_dump()
    assert answer.choices is None
    failure = lf.last_failure()
    assert (failure.error_class, failure.status, failure.where) == ("credits", 402, "body")
    assert failure.reason == "in_flight_budget_exhausted"


def test_a_choice_that_ended_in_error_is_returned_with_its_partial_content():
    body = {**OK_BODY, "choices": [{"index": 0, "finish_reason": "error",
                                    "message": {"role": "assistant", "content": '{"a": 1'},
                                    "error": {"code": 429, "message": "Rate limit exceeded"}}]}
    kind, answer = _outcome(_client(_respond(200, body)))
    assert kind == "answer" and answer.choices[0].message.content == '{"a": 1'
    failure = lf.last_failure()
    assert (failure.error_class, failure.status, failure.where) == ("rate_limit", 429, "body")


def test_an_ordinary_answer_is_no_failure(caplog):
    kind, answer = _outcome(_client(_respond(200, OK_BODY)))
    assert kind == "answer" and answer.choices[0].message.content == '{"ok": true}'
    assert lf.last_failure() is None
    assert _labels(caplog) == []


def test_only_a_chat_completion_is_inspected():
    assert lf.classify_response(MagicMock()) is None
    assert lf.classify_response("text") is None
    assert lf.classify_response(None) is None


def test_an_exception_that_is_not_the_providers_keeps_only_its_class_name():
    failure = lf.classify_exception(RuntimeError(f"Bearer {KEY} broke"), MODEL)
    assert (failure.error_class, failure.message) == ("other", "RuntimeError")
    assert lf.classify_exception(json.JSONDecodeError("x", "{", 1)).error_class == "invalid_output"
    assert lf.classify_exception(TimeoutError()).error_class == "network"


# --------------------------------------------------------------------------
# The observer never changes what the caller gets
# --------------------------------------------------------------------------

def test_an_observer_error_never_replaces_the_providers_exception(monkeypatch):
    def broken(*a, **k):
        raise RuntimeError("observer bug")
    monkeypatch.setattr(lf, "classify_exception", broken)
    kind, exc = _outcome(_client(_respond(402, _err(402, AFFORD))))
    assert kind == "raised" and isinstance(exc, openai.APIStatusError)
    assert exc.status_code == 402


def test_an_observer_error_never_loses_the_answer(monkeypatch):
    def broken(*a, **k):
        raise RuntimeError("observer bug")
    monkeypatch.setattr(lf, "classify_response", broken)
    kind, answer = _outcome(_client(_respond(200, OK_BODY)))
    assert kind == "answer" and answer.choices[0].message.content == '{"ok": true}'


def test_a_failing_alert_never_replaces_the_providers_exception(monkeypatch):
    def broken(*a, **k):
        raise RuntimeError("alert bug")
    monkeypatch.setattr(ops_alerts, "alert_llm_credits", broken)
    kind, exc = _outcome(_client(_respond(402, _err(402, AFFORD))))
    assert kind == "raised" and exc.status_code == 402


def test_the_factorys_clients_and_their_copies_are_observed():
    """brief.py and explain.py call with_options(max_retries=0): a copy."""
    sync = llm_client.get_llm_client()
    assert isinstance(sync, openai.OpenAI)
    assert getattr(sync.chat.completions.create, "sa035_observed", False)
    assert getattr(sync.with_options(max_retries=0).chat.completions.create,
                   "sa035_observed", False)
    aio = llm_client.get_async_llm_client()
    assert isinstance(aio, openai.AsyncOpenAI)
    assert getattr(aio.chat.completions.create, "sa035_observed", False)
    assert (sync.base_url, sync.api_key) == (httpx.URL(BASE + "/"), KEY)


def test_an_sdk_that_refuses_the_observer_still_gives_a_working_client(monkeypatch, caplog):
    def refuse(create):
        raise TypeError("cannot wrap")
    monkeypatch.setattr(llm_client, "observe_sync", refuse)
    client = _client(_respond(200, OK_BODY))
    assert _call(client).choices[0].message.content == '{"ok": true}'
    assert any("NOT observed" in r.getMessage() for r in caplog.records)


def test_the_feedback_agent_uses_the_observed_factory():
    from core.intelligence.rl.agents.feedback_agent import FeedbackAgent
    assert getattr(FeedbackAgent()._client.chat.completions.create, "sa035_observed", False)


def test_an_async_call_is_classified_for_the_awaiting_caller():
    async def handler(request):
        return httpx.Response(402, json=_err(402, AFFORD))

    async def run():
        client = llm_client.ObservedAsyncOpenAI(
            api_key=KEY, base_url=BASE, max_retries=0,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        try:
            await client.chat.completions.create(model=MODEL, messages=[])
        except openai.APIStatusError as exc:
            return exc.status_code, lf.last_failure()
    status, failure = asyncio.run(run())
    assert status == 402 and failure.error_class == "credits"


def test_a_cancelled_async_call_is_not_a_failure(tmp_path, caplog):
    started = asyncio.Event()

    async def handler(request):
        started.set()
        await asyncio.sleep(30)
        return httpx.Response(200, json=OK_BODY)

    async def run():
        client = llm_client.ObservedAsyncOpenAI(
            api_key=KEY, base_url=BASE, max_retries=0,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        task = asyncio.ensure_future(client.chat.completions.create(model=MODEL, messages=[]))
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    asyncio.run(run())
    assert _labels(caplog) == [] and _streak(tmp_path) == 0


# --------------------------------------------------------------------------
# No key anywhere
# --------------------------------------------------------------------------

def test_no_key_in_a_line_a_row_a_jsonl_line_or_an_alert(db, dispatched, owner, caplog,
                                                         tmp_path, monkeypatch):
    monkeypatch.setattr(llm_client, "_LLM_LOG_DIR", tmp_path / "llm_log")
    echo = _err(402, f"Insufficient credits for key {KEY} (Authorization: Bearer {KEY})")
    client = _client(_respond(402, echo))
    try:
        _call(client)
    except openai.APIStatusError:
        llm_client.record_llm_call("probe", MODEL, 0, 0, 5, False)
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert "[llm] CREDITS" in text and KEY not in text and KEY[:20] not in text
    assert all(KEY not in json.dumps(row) for row in _calls(db))
    jsonl = "".join(p.read_text(encoding="utf-8") for p in (tmp_path / "llm_log").glob("*"))
    assert jsonl and KEY not in jsonl
    assert len(owner) == 1 and KEY not in owner[0].model_dump_json()


# --------------------------------------------------------------------------
# The caller's telemetry row
# --------------------------------------------------------------------------

def _record_like_a_caller(client, caller="brief"):
    """The callers' pattern (brief.py, classify.py, the chat): call, and on
    any exception record a failure; on an answer, record a success."""
    t0 = time.time()
    try:
        _call(client)
    except Exception:            # noqa: BLE001 — the callers' own shape
        llm_client.record_llm_call(caller, MODEL, 0, 0, int((time.time() - t0) * 1000), False)
        return
    llm_client.record_llm_call(caller, MODEL, 120, 30, int((time.time() - t0) * 1000), True)


def test_a_failed_call_stores_its_class_and_status_and_a_success_stores_neither(db, dispatched,
                                                                                owner):
    _record_like_a_caller(_client(_respond(402, _err(402, AFFORD))))
    _record_like_a_caller(_client(_respond(429, _err(429, "Rate limit exceeded"))))
    _record_like_a_caller(_client(_respond(0, httpx.ReadTimeout("t"))))
    _record_like_a_caller(_client(_respond(200, OK_BODY)))
    rows = [(r["caller"], r["success"], r["error_class"], r["status_code"],
             r["input_tokens"]) for r in _calls(db)]
    assert rows == [("brief", 0, "credits", 402, 0), ("brief", 0, "rate_limit", 429, 0),
                    ("brief", 0, "network", None, 0), ("brief", 1, None, None, 120)]


def test_a_success_stores_no_class_even_when_one_is_passed(db):
    llm_client.record_llm_call("x", MODEL, 1, 1, 1, True, error_class="credits",
                               status_code=402)
    assert [(r["error_class"], r["status_code"]) for r in _calls(db)] == [(None, None)]


def test_the_callers_own_class_wins_and_an_unknown_one_is_other(db):
    llm_client.record_llm_call("x", MODEL, 1, 1, 1, False, error_class="invalid_output")
    llm_client.record_llm_call("x", MODEL, 1, 1, 1, False, error_class="made_up")
    assert [r["error_class"] for r in _calls(db)] == ["invalid_output", "other"]


def test_a_failure_the_observer_did_not_see_is_other(db):
    llm_client.record_llm_call("x", MODEL, 0, 0, 1, False)
    assert [(r["error_class"], r["status_code"]) for r in _calls(db)] == [("other", None)]


def test_an_earlier_calls_failure_is_never_borrowed(db, dispatched, owner):
    """Call 1 is refused (402) and its caller records nothing; call 2
    succeeds; then a failure is recorded that the observer did not see (the
    caller's own). It is `other`, not call 1's credits."""
    _outcome(_client(_respond(402, _err(402, AFFORD))))
    _outcome(_client(_respond(200, OK_BODY)))
    llm_client.record_llm_call("x", MODEL, 0, 0, 1, False)
    assert [r["error_class"] for r in _calls(db)] == ["other"]


def test_a_failure_older_than_two_minutes_is_never_borrowed(db):
    lf._last.set(lf.LLMFailure("credits", 402, "status", "m", None, MODEL,
                               at=time.monotonic() - 121))
    llm_client.record_llm_call("x", MODEL, 0, 0, 1, False)
    assert [r["error_class"] for r in _calls(db)] == ["other"]


def test_one_failure_names_one_record(db, dispatched, owner):
    _outcome(_client(_respond(402, _err(402, AFFORD))))
    llm_client.record_llm_call("x", MODEL, 0, 0, 1, False)
    llm_client.record_llm_call("x", MODEL, 0, 0, 1, False)
    assert [r["error_class"] for r in _calls(db)] == ["credits", "other"]


def test_an_existing_database_gains_the_two_columns_and_keeps_its_rows(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    with sqlite3.connect(str(path)) as conn:
        conn.execute("CREATE TABLE llm_calls (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                     "ts TEXT NOT NULL, caller TEXT NOT NULL, model TEXT NOT NULL, "
                     "input_tokens INTEGER NOT NULL DEFAULT 0, output_tokens INTEGER "
                     "NOT NULL DEFAULT 0, latency_ms INTEGER NOT NULL DEFAULT 0, "
                     "success INTEGER NOT NULL DEFAULT 1, user_id TEXT)")
        conn.execute("INSERT INTO llm_calls (ts, caller, model, success) "
                     "VALUES ('2026-09-23T11:00:00+00:00', 'old', 'm', 0)")
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH", str(path), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    try:
        log_store.log_llm_call("new", "m", 0, 0, 1, False, error_class="credits",
                               status_code=402)
        rows = [(r["caller"], r["success"], r["error_class"], r["status_code"])
                for r in _calls(path)]
    finally:
        if log_store._conn is not None:
            log_store._conn.close()
            log_store._conn = None
    assert rows == [("old", 0, None, None), ("new", 0, "credits", 402)]


def test_a_migration_that_lost_the_lock_still_writes_the_row(tmp_path, monkeypatch):
    """Two workers boot together and one meets `database is locked` on the
    ALTER: its rows keep being written, without the two columns."""
    path = tmp_path / "locked.db"
    with sqlite3.connect(str(path)) as conn:
        conn.execute("CREATE TABLE llm_calls (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                     "ts TEXT NOT NULL, caller TEXT NOT NULL, model TEXT NOT NULL, "
                     "input_tokens INTEGER NOT NULL DEFAULT 0, output_tokens INTEGER "
                     "NOT NULL DEFAULT 0, latency_ms INTEGER NOT NULL DEFAULT 0, "
                     "success INTEGER NOT NULL DEFAULT 1, user_id TEXT)")
    real = log_store._add_column

    def locked(conn, table, column, decl):
        if column in ("error_class", "status_code"):
            raise sqlite3.OperationalError("database is locked")
        return real(conn, table, column, decl)
    monkeypatch.setattr(log_store, "_add_column", locked)
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH", str(path), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    try:
        log_store.log_llm_call("new", "m", 3, 1, 1, False, error_class="credits",
                               status_code=402)
        rows = [(r["caller"], r["input_tokens"], r["success"]) for r in _calls(path)]
    finally:
        if log_store._conn is not None:
            log_store._conn.close()
            log_store._conn = None
    assert rows == [("new", 3, 0)]


# --------------------------------------------------------------------------
# The deep dive, the aggregator and the resolution record their failures
# --------------------------------------------------------------------------

def _bundle():
    return SimpleNamespace(api_calls_made={}, has_real_data=True, section_status={},
                           section_provenance={}, company_search=None,
                           to_prompt_text=lambda: "=== DATA ===\nnothing of note")


def test_the_deep_dives_failed_call_is_recorded_with_its_class(db, dispatched, owner,
                                                               tmp_path, monkeypatch):
    import backend.shared.pipeline.unified_analyst as ua
    from backend.shared.schemas.pipeline import StockQuery
    monkeypatch.setattr(run_logger, "AGENT_CALLS_LOG", tmp_path / "agent_calls.jsonl")
    monkeypatch.setattr(ua, "get_llm_client",
                        lambda: _client(_respond(402, _err(402, AFFORD))))
    analyst = ua.UnifiedAnalyst()
    out = analyst.run(StockQuery(ticker="MARUTI", company_name="Maruti Suzuki"),
                      _bundle(), "automobile", run_id="run-1")
    assert out == {}
    assert analyst._last_failure.startswith("the model call failed after 3 attempts")
    rows = [(r["caller"], r["success"], r["error_class"], r["status_code"]) for r in _calls(db)]
    assert rows == [("unified_analyst:MARUTI", 0, "credits", 402)]
    line = json.loads((tmp_path / "agent_calls.jsonl").read_text(encoding="utf-8"))
    assert (line["error_class"], line["status_code"], line["run_id"]) == ("credits", 402, "run-1")


def test_the_aggregators_failed_call_is_recorded_and_its_exception_goes_on(db, dispatched,
                                                                          owner, tmp_path,
                                                                          monkeypatch,
                                                                          mock_all_agent_outputs):
    import backend.shared.pipeline.signal_aggregator as sa
    monkeypatch.setattr(run_logger, "AGENT_CALLS_LOG", tmp_path / "agent_calls.jsonl")
    monkeypatch.setattr(sa, "get_llm_client",
                        lambda: _client(_respond(401, _err(401, "User not found."))))
    with pytest.raises(openai.AuthenticationError):
        sa.SignalAggregator().run("MARUTI", "Maruti Suzuki", mock_all_agent_outputs,
                                  run_id="run-2")
    rows = [(r["caller"], r["success"], r["error_class"], r["status_code"]) for r in _calls(db)]
    assert rows == [("aggregation:MARUTI", 0, "auth", 401)]


def test_the_resolutions_failed_call_is_recorded_and_it_falls_back_as_before(db, dispatched,
                                                                            owner, tmp_path,
                                                                            monkeypatch):
    import backend.shared.pipeline.base_orchestrator as bo
    monkeypatch.setattr(run_logger, "AGENT_CALLS_LOG", tmp_path / "agent_calls.jsonl")

    class Orchestrator(bo.BaseSectorOrchestrator):
        SECTOR_NAME = "automobile"
    monkeypatch.setattr(bo, "get_llm_client", lambda: MagicMock())
    orch = Orchestrator()
    orch._llm = _client(_respond(0, httpx.ConnectError("refused")))
    monkeypatch.setattr(orch, "_managed_tickers", lambda: set())
    monkeypatch.setattr(orch, "_tracked_tickers", lambda: set())
    query = orch._resolve_ticker("maruti suzuki india", run_id="run-3")
    assert (query.ticker, query.company_name) == ("MARUTI SUZUKI INDIA", "maruti suzuki india")
    rows = [(r["caller"], r["success"], r["error_class"]) for r in _calls(db)]
    assert rows == [("ticker_resolution:MARUTI SUZUKI INDIA", 0, "network")]


# --------------------------------------------------------------------------
# The streak: each call once
# --------------------------------------------------------------------------

def test_the_streak_counts_each_call_once_however_its_caller_records_it(db, tmp_path,
                                                                        monkeypatch):
    """Before step B the streak was fed by record_llm_call. The observer now
    feeds it, so a caller that also records its failure must not count it
    twice: ten refused calls are a streak of ten, and the alert comes at the
    tenth, not the fifth."""
    sent: list = []
    monkeypatch.setattr(ops_alerts, "_emit", lambda kind, message: sent.append(kind))
    client = _client(_respond(401, _err(401, "User not found.")))
    for i in range(1, 10):
        _record_like_a_caller(client)
        assert _streak(tmp_path) == i
    assert sent == []
    _record_like_a_caller(client)
    assert _streak(tmp_path) == 10 and sent == ["llm_failure_streak"]


def test_the_deep_dives_calls_now_count_in_the_streak(db, dispatched, owner, tmp_path,
                                                      monkeypatch):
    import backend.shared.pipeline.unified_analyst as ua
    from backend.shared.schemas.pipeline import StockQuery
    monkeypatch.setattr(run_logger, "AGENT_CALLS_LOG", tmp_path / "agent_calls.jsonl")
    monkeypatch.setattr(ua, "get_llm_client", lambda: _client(_respond(0, httpx.ReadTimeout("t"))))
    monkeypatch.setattr(ua, "time", SimpleNamespace(time=time.time, sleep=lambda s: None))
    ua.UnifiedAnalyst().run(StockQuery(ticker="MARUTI"), _bundle(), "automobile")
    assert _streak(tmp_path) == 3            # one per attempt


def test_a_success_resets_the_streak(tmp_path, dispatched, owner):
    for _ in range(3):
        _outcome(_client(_respond(429, _err(429, "Rate limit exceeded"))))
    assert _streak(tmp_path) == 3
    _outcome(_client(_respond(200, OK_BODY)))
    assert _streak(tmp_path) == 0


def test_the_low_balance_pattern_alerts_at_the_first_refusal(db, dispatched, owner, tmp_path):
    """September's pattern: large requests refused (402, can only afford),
    small ones succeed, interleaved. The streak never reaches ten, yet the
    owner hears once, at the first refusal."""
    def by_size(request: httpx.Request) -> httpx.Response:
        asked = json.loads(request.content)["max_tokens"]
        if asked > 1000:
            return httpx.Response(402, json=_err(402, AFFORD))
        return httpx.Response(200, json=OK_BODY)
    client = _client(by_size)
    for i in range(12):
        try:
            _call(client, max_tokens=4096 if i % 2 == 0 else 300)
        except openai.APIStatusError:
            pass
    assert _streak(tmp_path) <= 1
    assert len(dispatched) == 1 and len(owner) == 1
    assert owner[0].kind == "llm_credits_refused" and owner[0].severity == "critical"


# --------------------------------------------------------------------------
# The credits alert
# --------------------------------------------------------------------------

NOW = datetime(2026, 12, 2, 5, 12, tzinfo=timezone.utc)          # 10:42 IST, a Wednesday
FAIL = lf.LLMFailure("credits", 402, "status", AFFORD, None, MODEL)


def _reading(**row):
    assert log_store.log_budget_reading(provider="openrouter", unit="usd", **row)


def test_the_alert_names_the_call_and_the_last_balance_reading(db, dispatched, owner):
    _reading(ts="2026-12-02T00:55:00+00:00", status="ok", remaining=0.42, limit_amount=20.0,
             limit_reset="monthly", usage_total=119.58)
    assert ops_alerts.alert_llm_credits(FAIL, now=NOW) is True
    (event,) = owner
    assert (event.kind, event.severity, event.date) == ("llm_credits_refused", "critical",
                                                        "2026-12-02")
    assert event.headline == (
        f"OpenRouter refused a call to {MODEL} for credits (402) at 10:42 IST. "
        "Last balance reading (06:25 IST 2 Dec): $0.42 left of the key's $20.00 limit.")
    assert "openrouter.ai/settings/credits" in event.next_step
    assert "openrouter.ai/settings/keys" in event.next_step
    assert event.message == f"{event.headline} {event.next_step}"


def test_a_dark_reading_is_unknown_never_zero(db, dispatched, owner):
    _reading(ts="2026-12-02T00:55:00+00:00", status="dark", error_type="timeout")
    ops_alerts.alert_llm_credits(FAIL, now=NOW)
    (event,) = owner
    assert "balance unknown, not $0" in event.headline and "$0.00" not in event.message
    assert "timeout" in event.headline


def test_a_dark_reading_names_the_last_good_one(db, dispatched, owner):
    _reading(ts="2026-12-01T00:55:00+00:00", status="ok", remaining=1.75, limit_amount=20.0)
    _reading(ts="2026-12-02T00:55:00+00:00", status="dark", error_type="http_503")
    ops_alerts.alert_llm_credits(FAIL, now=NOW)
    assert "The last good reading (06:25 IST 1 Dec) had $1.75 left." in owner[0].headline


def test_a_key_without_a_limit_says_unknown(db, dispatched, owner):
    _reading(ts="2026-12-02T00:55:00+00:00", status="ok", usage_total=119.58)
    ops_alerts.alert_llm_credits(FAIL, now=NOW)
    assert "the key has no limit set, so what is left is unknown" in owner[0].headline


def test_before_any_reading_it_says_so(db, dispatched, owner):
    ops_alerts.alert_llm_credits(FAIL, now=NOW)
    assert "No balance reading yet" in owner[0].headline


def test_a_refusal_in_the_body_says_where_and_why(db, dispatched, owner):
    failure = lf.LLMFailure("credits", 402, "body", "m", "in_flight_budget_exhausted", MODEL)
    ops_alerts.alert_llm_credits(failure, now=NOW)
    assert "(402, in the answer's body, in_flight_budget_exhausted)" in owner[0].headline


def test_once_a_day_in_ist_then_again_the_next_day(db, dispatched, owner):
    before_midnight = datetime(2026, 12, 2, 18, 29, tzinfo=timezone.utc)    # 23:59 IST
    after_midnight = datetime(2026, 12, 2, 18, 31, tzinfo=timezone.utc)     # 00:01 IST, 3 Dec
    assert ops_alerts.alert_llm_credits(FAIL, now=NOW) is True
    assert ops_alerts.alert_llm_credits(FAIL, now=before_midnight) is False
    assert ops_alerts.alert_llm_credits(FAIL, now=after_midnight) is True
    assert [e.date for e in owner] == ["2026-12-02", "2026-12-03"]


def test_another_workers_alert_for_the_day_counts(db, dispatched, owner, tmp_path):
    (tmp_path / "ops_alerts_state.json").write_text(
        json.dumps({"llm_credits_alert_date": "2026-12-02"}), encoding="utf-8")
    assert ops_alerts.alert_llm_credits(FAIL, now=NOW) is False
    assert owner == [] and dispatched == []


def test_a_restarted_worker_does_not_alert_again_the_same_day(db, dispatched, owner,
                                                              monkeypatch):
    assert ops_alerts.alert_llm_credits(FAIL, now=NOW) is True
    monkeypatch.setattr(ops_alerts, "_credits_alerted_on", None)        # a fresh process
    assert ops_alerts.alert_llm_credits(FAIL, now=NOW) is False
    assert len(owner) == 1


def test_the_alert_goes_out_on_its_own_thread_and_the_call_returns_at_once(db, monkeypatch):
    """Delivery is held until the refused call has returned to its caller."""
    import core.delivery.alerts as alerts
    release, delivered = threading.Event(), threading.Event()
    threads: list[threading.Thread] = []

    def slow(evts, title="StockAgent ops alert", sent_log=None):
        release.wait(5)
        delivered.set()
        return {"users": {}, "emitted": len(evts)}
    monkeypatch.setattr(alerts, "emit_owner_alerts", slow)
    monkeypatch.setattr(ops_alerts, "_dispatch", lambda send: threads.append(REAL_DISPATCH(send)))
    t0 = time.monotonic()
    kind, exc = _outcome(_client(_respond(402, _err(402, AFFORD))))
    assert kind == "raised" and exc.status_code == 402
    assert time.monotonic() - t0 < 2.0 and not delivered.is_set()
    assert threads and threads[0] is not threading.current_thread()
    release.set()
    threads[0].join(5)
    assert delivered.is_set()


def test_only_credits_alert_at_once(db, dispatched, owner):
    for status, body in [(401, _err(401, "User not found.")), (429, _err(429, "slow down")),
                         (0, httpx.ReadTimeout("t")), (502, _err(502, "down"))]:
        _outcome(_client(_respond(status, body)))
    assert dispatched == [] and owner == []


# --------------------------------------------------------------------------
# The ThesisReviewer's unreadable answer
# --------------------------------------------------------------------------

def _answer(content: str, finish: str = "stop") -> dict:
    return {**OK_BODY, "choices": [{"index": 0, "finish_reason": finish,
                                    "message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 250, "completion_tokens": 300, "total_tokens": 550}}


def _review(monkeypatch, content: str, finish: str = "stop"):
    from core.intelligence.rl.agents import thesis_reviewer as tr
    from core.schemas.feedback import FeedbackAgentOutput
    monkeypatch.setattr(llm_client, "get_llm_client",
                        lambda: _client(_respond(200, _answer(content, finish))))
    reviewer = tr.ThesisReviewer()
    fb = FeedbackAgentOutput.model_construct(lesson="", miss_type="direction_flip")
    monkeypatch.setattr(tr, "_format_prompt", lambda *a, **k: "prompt")
    return reviewer.review("MARUTI", "automobile", ["demand holds"], fb, "context")


def test_a_truncated_json_answer_is_a_failed_call_of_class_invalid_output(db, monkeypatch,
                                                                          tmp_path, caplog):
    review = _review(monkeypatch, '{"assumptions_invalidated": ["demand holds"], "revis',
                     finish="length")
    assert review is None                                  # FIX-099: no review, not "intact"
    rows = [(r["caller"], r["success"], r["error_class"], r["input_tokens"],
             r["output_tokens"]) for r in _calls(db)]
    assert rows == [("thesis_reviewer", 0, "invalid_output", 250, 300)]
    (label,) = _labels(caplog)
    message = label.getMessage()
    assert message.startswith("[llm] INVALID_OUTPUT class=invalid_output")
    assert "caller=thesis_reviewer" in message and "finish_reason=length" in message
    assert _streak(tmp_path) == 0                          # not the provider failing


def test_a_readable_answer_is_a_success_and_the_review_is_read(db, monkeypatch):
    review = _review(monkeypatch, "```json\n" + json.dumps(
        {"assumptions_invalidated": ["demand holds"], "assumptions_still_valid": [],
         "thesis_intact": False, "revised_narrative": "Demand broke.",
         "horizon_confidence_multiplier": 0.6}) + "\n```")
    assert (review.thesis_intact, review.horizon_confidence_multiplier) == (False, 0.6)
    assert [(r["success"], r["error_class"]) for r in _calls(db)] == [(1, None)]


def test_an_answer_with_no_choices_is_a_failed_call_not_a_success(db, dispatched, owner,
                                                                 monkeypatch):
    from core.intelligence.rl.agents import thesis_reviewer as tr
    from core.schemas.feedback import FeedbackAgentOutput
    monkeypatch.setattr(llm_client, "get_llm_client",
                        lambda: _client(_respond(200, {"id": "g", "error": IN_FLIGHT})))
    monkeypatch.setattr(tr, "_format_prompt", lambda *a, **k: "prompt")
    review = tr.ThesisReviewer().review(
        "MARUTI", "automobile", ["x"],
        FeedbackAgentOutput.model_construct(lesson="", miss_type="direction_flip"), "c")
    assert review is None                                  # FIX-099: no review, not "intact"
    assert [(r["success"], r["error_class"], r["status_code"]) for r in _calls(db)] == \
        [(0, "credits", 402)]
