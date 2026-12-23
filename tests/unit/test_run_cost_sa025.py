"""SA-025 step C: one run's requests and cost, read back, match what the stub
transports received inside that run."""
from __future__ import annotations

import json
import sqlite3

import httpx
import pytest
import requests

from scripts.ops import run_cost
from services.clients import llm_client, request_attempts
from services.data.stores import log_store

KEY = "sk-" + "fake-run-cost-000111222333"
SEARCH = "https://search.stub.invalid/news"
SECOND = "https://second.stub.invalid/find"
MARKET = "https://market.stub.invalid/mf"
PROMPT = "private prompt about a holding"


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "telemetry.db"
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH", str(path), raising=False)
    monkeypatch.setattr(run_cost.settings, "TELEMETRY_DB_PATH", str(path), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    log_store._get_conn()
    yield path
    if log_store._conn is not None:
        log_store._conn.close()
        log_store._conn = None


class Model:
    """A 429, then an answer with a cost, then one without; logs what arrived."""

    def __init__(self):
        self.seen = 0

    def __call__(self, request):
        self.seen += 1
        if self.seen == 1:
            return httpx.Response(429, json={}, headers={"retry-after-ms": "1"})
        body = {"id": "x", "object": "chat.completion", "created": 1, "model": "vendor/m",
                "choices": [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": "a"}}]}
        if self.seen == 2:
            body["usage"] = {"prompt_tokens": 100, "completion_tokens": 20, "cost": 0.0004}
        return httpx.Response(200, json=body)


class Answer:
    def __init__(self, body):
        self.status_code = 200
        self._body = body

    def json(self):
        return self._body


def _send(body, log):
    def send(url, **kwargs):
        log.append(url)
        return Answer(body)
    return send


def _client(stub):
    client = llm_client.ObservedOpenAI(
        api_key=KEY, base_url="https://model.stub.invalid/api/v1", max_retries=2,
        http_client=httpx.Client(transport=httpx.MockTransport(stub)))
    client._calculate_retry_timeout = lambda *a, **k: 0.0
    return client


def _ask(client):
    client.chat.completions.create(model="vendor/m",
                                   messages=[{"role": "user", "content": PROMPT}])


def _refuse(url, **kwargs):
    raise requests.ConnectionError("refused")


def _summary(run_id, ticker):
    log_store.log_run_summary(
        run_id=run_id, ticker=ticker, company_name="Tata", started_at=None,
        duration_seconds=1.0, final_score=None, verdict=None, total_prompt_tokens=0,
        total_completion_tokens=0, total_cost_usd=0.0123, agent_scores=None,
        error_count=0, errors=None)


def _one_run(run_id="run-a"):
    stub, searches, market = Model(), [], []
    client = _client(stub)
    with log_store.run_context(run_id):
        _ask(client)                                   # 429, then cost 0.0004
        _ask(client)                                   # no usage: unknown
        request_attempts.sent("search", _send({"credits": 2}, searches), SEARCH)
        with log_store.because("fallback:serper_no_results"):
            request_attempts.sent("search", _send({}, searches), SECOND)
        request_attempts.sent("market", _send({}, market), MARKET)
    return stub, searches, market


def test_a_runs_totals_match_what_the_transports_received(db):
    stub, searches, market = _one_run()
    # outside the run and in another run: neither is this run's
    request_attempts.sent("search", _send({"credits": 9}, []), SEARCH)
    with log_store.run_context("run-b"):
        request_attempts.sent("search", _send({"credits": 9}, []), SEARCH)

    report = run_cost.run_report(db, "run-a")

    kinds = report["kinds"]
    assert {k: v["requests"] for k, v in kinds.items()} == {
        "model": stub.seen, "search": len(searches), "market": len(market)}
    assert (stub.seen, len(searches), len(market)) == (3, 2, 1)
    assert kinds["model"]["cost_usd"] == pytest.approx(0.0004)
    assert kinds["model"]["cost_unknown"] == 2           # the 429 and the silent answer
    assert kinds["model"]["not_ok"] == 1
    assert (kinds["model"]["input_tokens"], kinds["model"]["output_tokens"]) == (100, 20)
    assert kinds["model"]["tokens_unknown"] == 2
    assert (kinds["search"]["credits"], kinds["search"]["credits_unknown"]) == (2, 1)
    assert kinds["search"]["cost_usd"] is None and kinds["search"]["cost_unknown"] == 2
    assert report["causes"] == {"http_429": 1, "fallback:serper_no_results": 1}
    assert report["outcomes"] == {"http_429": 1}
    assert {(g["kind"], g["provider"]): (g["requests"], g["credits"], g["credits_unknown"])
            for g in report["groups"]} == {
        ("market", "market.stub.invalid"): (1, None, 1),
        ("model", "model.stub.invalid"): (3, None, 3),
        ("search", "search.stub.invalid"): (1, 2, 0),
        ("search", "second.stub.invalid"): (1, None, 1)}
    assert report["ticker"] is None and report["estimate_usd"] is None
    assert not report["summary"]


def test_the_printed_report_says_unknown_and_keeps_the_estimate_apart(db, capsys):
    _one_run()
    _summary("run-a", "TCS")

    assert run_cost.main(["run-a"]) == run_cost.OK

    out = capsys.readouterr().out
    assert "TCS" in out
    assert "reported cost $0.000400; 2 gave no cost (unknown, not zero)" in out
    assert "reported cost none reported; 2 gave no cost" in out       # the searches
    assert "tokens in 100 / out 20 (2 with no count)" in out
    assert "credits 2 (0 with no figure)" in out
    assert "credits none reported (1 with no figure)" in out
    assert "fallback:serper_no_results x1, http_429 x1" in out
    assert "every yf.download price request" in out
    assert "estimate for the run (not a provider's figure): $0.012300" in out
    assert "Market-data requests with this run id: 1 (no price per request)" in out
    for secret in (KEY, PROMPT, "/api/v1", "/news", "/find"):
        assert secret not in out

    assert run_cost.main(["run-a", "--json"]) == run_cost.OK
    assert json.loads(capsys.readouterr().out)["estimate_usd"] == 0.0123


def test_a_run_with_nothing_reported_shows_no_zero(db, capsys):
    with log_store.run_context("run-a"):
        with pytest.raises(requests.ConnectionError):
            request_attempts.sent("search", _refuse, SEARCH)

    total = run_cost.run_report(db, "run-a")["kinds"]["search"]

    assert [total[k] for k in ("cost_usd", "credits", "input_tokens", "output_tokens")] == [None] * 4
    assert run_cost.main(["run-a"]) == run_cost.OK
    out = capsys.readouterr().out
    assert "cost none reported (1 with no figure), credits none reported (1 with no figure)" in out
    assert "no run summary (still running, or it ended with no analysis)" in out


def test_a_ticker_that_is_what_the_user_typed_is_not_printed(db, capsys):
    _one_run()
    _summary("run-a", PROMPT.upper())      # ticker resolution failed

    assert run_cost.run_report(db, "run-a")["ticker"] is None
    assert run_cost.main(["run-a"]) == run_cost.OK
    out = capsys.readouterr().out
    assert "stock not named" in out and PROMPT.upper() not in out


def test_a_table_without_a_column_is_unreadable_not_a_crash(db, capsys):
    _one_run()
    log_store._get_conn().execute("ALTER TABLE request_attempts DROP COLUMN credits")
    log_store._get_conn().commit()

    assert run_cost.main(["run-a"]) == run_cost.UNREADABLE
    assert "could not be read" in capsys.readouterr().err


def test_the_latest_runs_are_listed_newest_first_with_or_without_a_summary(db, capsys):
    _one_run("run-a")
    with log_store.run_context("run-b"):
        request_attempts.sent("search", _send({}, []), SEARCH)
    request_attempts.sent("search", _send({}, []), SEARCH)     # no run: not listed
    with log_store.run_context("run-a"):                       # ends last, started first
        request_attempts.sent("market", _send({}, []), MARKET)

    runs = run_cost.latest_runs(db)

    assert [r["run_id"] for r in runs] == ["run-b", "run-a"]
    assert [r["requests"] for r in runs] == [1, 7]
    assert (runs[0]["model_cost_usd"], runs[0]["model_cost_unknown"]) == (None, 0)
    assert runs[1]["model_cost_usd"] == pytest.approx(0.0004)
    assert run_cost.main([]) == run_cost.OK
    assert "run-b" in capsys.readouterr().out
    assert [r["run_id"] for r in run_cost.latest_runs(db, limit=1)] == ["run-b"]


def test_an_unknown_run_and_a_missing_database_are_told_apart(db, tmp_path, monkeypatch, capsys):
    assert run_cost.main(["nothing"]) == run_cost.NO_ROWS

    absent = tmp_path / "elsewhere" / "telemetry.db"
    monkeypatch.setattr(run_cost.settings, "TELEMETRY_DB_PATH", str(absent), raising=False)

    assert run_cost.main(["run-a"]) == run_cost.UNREADABLE
    assert not absent.exists() and not absent.parent.exists()
    assert "could not be read" in capsys.readouterr().err


def test_the_reader_cannot_write(db):
    _one_run()
    with pytest.raises(sqlite3.OperationalError):
        run_cost._query(db, "DELETE FROM request_attempts")
    assert run_cost.run_report(db, "run-a")["kinds"]["model"]["requests"] == 3
