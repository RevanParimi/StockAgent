"""SA-025 step A: every model request that leaves the process is one row, counted
where it is sent, so the SDK's own retries are counted too.

The stub transport keeps its own log of requests; the rows must match it."""
from __future__ import annotations

import asyncio
import json
import sqlite3

import httpx
import openai
import pytest

from services.clients import llm_client
from services.data.stores import log_store

KEY = "sk-or-v1-attempts-secret-000111222"
BASE = "https://stub.invalid/api/v1"
MODEL = "vendor/model-a"
PROMPT = "private prompt about a holding"
ANSWER = "private answer text"


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "telemetry.db"
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH", str(path), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    yield path
    if log_store._conn is not None:
        log_store._conn.close()
        log_store._conn = None


def _rows(path) -> list[dict]:
    with sqlite3.connect(str(path)) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute("SELECT * FROM request_attempts ORDER BY id")]


def _body(usage=None, **extra):
    body = {"id": "x", "object": "chat.completion", "created": 1, "model": MODEL,
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": ANSWER}}]}
    if usage is not None:
        body["usage"] = usage
    body.update(extra)
    return body


class Stub:
    """Answers in order (the last one repeats) and logs what reached it."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.seen: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.seen.append(request)
        answer = self.answers[min(len(self.seen), len(self.answers)) - 1]
        if isinstance(answer, BaseException):
            raise answer
        status, body = answer
        if isinstance(body, str):
            return httpx.Response(status, content=body.encode(),
                                  headers={"content-type": "text/event-stream"})
        # retry-after-ms keeps the SDK's wait between tries at 1 ms
        return httpx.Response(status, json=body, headers={"retry-after-ms": "1"})


def _client(stub, retries=2):
    client = llm_client.ObservedOpenAI(
        api_key=KEY, base_url=BASE, max_retries=retries,
        http_client=httpx.Client(transport=httpx.MockTransport(stub)))
    client._calculate_retry_timeout = lambda *a, **k: 0.0
    return client


def _call(client, **kw):
    return client.chat.completions.create(
        model=MODEL, messages=[{"role": "user", "content": PROMPT}], **kw)


def test_each_hidden_retry_is_a_row_with_its_cause(db):
    stub = Stub((429, {"error": {"message": "slow down"}}), (503, {}), (200, _body()))
    _call(_client(stub))
    rows = _rows(db)
    assert len(rows) == len(stub.seen) == 3
    assert [r["attempt"] for r in rows] == [0, 1, 2]
    assert [r["outcome"] for r in rows] == ["http_429", "http_503", "ok"]
    assert [r["retry_cause"] for r in rows] == [None, "http_429", "http_503"]
    assert [r["status_code"] for r in rows] == [429, 503, 200]
    assert {(r["kind"], r["provider"], r["model"]) for r in rows} == {
        ("model", "stub.invalid", MODEL)}


def test_the_next_call_does_not_inherit_a_retry_cause(db):
    stub = Stub((500, {}), (200, _body()))
    client = _client(stub, retries=0)
    with pytest.raises(openai.InternalServerError):
        _call(client)
    _call(client)
    assert [r["retry_cause"] for r in _rows(db)] == [None, None]
    assert [r["attempt"] for r in _rows(db)] == [0, 0]


@pytest.mark.parametrize("error, outcome, raised", [
    (httpx.ReadTimeout("t"), "timeout", openai.APITimeoutError),
    (httpx.ConnectError("c"), "network", openai.APIConnectionError),
])
def test_no_answer_is_counted_and_the_error_is_unchanged(db, error, outcome, raised):
    stub = Stub(error)
    with pytest.raises(raised):
        _call(_client(stub))
    rows = _rows(db)
    assert len(rows) == len(stub.seen) == 3
    assert [r["outcome"] for r in rows] == [outcome] * 3
    assert [r["retry_cause"] for r in rows] == [None, outcome, outcome]
    assert rows[0]["status_code"] is None


def test_tokens_cost_and_upstream_are_the_providers_own_figures(db):
    usage = {"prompt_tokens": 120, "completion_tokens": 30, "total_tokens": 150,
             "cost": 0.000042}
    _call(_client(Stub((200, _body(usage, provider="Upstream")))))
    row = _rows(db)[0]
    assert (row["input_tokens"], row["output_tokens"]) == (120, 30)
    assert row["cost_usd"] == 0.000042
    assert row["served_by"] == "Upstream"


def test_what_the_provider_does_not_say_stays_unknown(db):
    stub = Stub((200, _body()), (200, _body({"prompt_tokens": 5, "completion_tokens": 0})))
    client = _client(stub)
    _call(client)
    _call(client)
    first, second = _rows(db)
    assert (first["input_tokens"], first["output_tokens"], first["cost_usd"]) == (None, None, None)
    assert (second["input_tokens"], second["output_tokens"], second["cost_usd"]) == (5, 0, None)


def test_a_200_that_holds_an_error_is_not_ok(db):
    _call(_client(Stub((200, {"error": {"code": 502, "message": "upstream"}}))))
    assert _rows(db)[0]["outcome"] == "body_error"


def test_a_stream_is_counted_and_still_the_callers_to_read(db):
    chunk = {"id": "x", "object": "chat.completion.chunk", "created": 1, "model": MODEL,
             "choices": [{"index": 0, "delta": {"content": "hi"}, "finish_reason": None}]}
    stub = Stub((200, f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n"))
    stream = _call(_client(stub), stream=True)
    assert [c.choices[0].delta.content for c in stream] == ["hi"]
    row = _rows(db)[0]
    assert (row["streamed"], row["outcome"], row["input_tokens"], row["cost_usd"]) == (1, "ok", None, None)


def test_a_copy_of_the_client_counts_once(db):
    stub = Stub((200, _body()))
    client = _client(stub)
    _call(client.with_options(max_retries=1))
    _call(client)
    assert len(_rows(db)) == len(stub.seen) == 2


def test_async_retries_and_a_cancelled_request(db):
    async def run():
        seen = []

        async def handler(request):
            seen.append(request)
            if len(seen) == 1:
                return httpx.Response(500, json={}, headers={"retry-after-ms": "1"})
            if len(seen) == 2:
                return httpx.Response(200, json=_body())
            raise asyncio.CancelledError()

        client = llm_client.ObservedAsyncOpenAI(
            api_key=KEY, base_url=BASE, max_retries=1,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        client._calculate_retry_timeout = lambda *a, **k: 0.0
        ask = dict(model=MODEL, messages=[{"role": "user", "content": PROMPT}])
        await client.chat.completions.create(**ask)
        with pytest.raises(asyncio.CancelledError):
            await client.chat.completions.create(**ask)
        return len(seen)

    sent = asyncio.run(run())
    rows = _rows(db)
    assert len(rows) == sent == 3
    assert [r["outcome"] for r in rows] == ["http_500", "ok", "cancelled"]
    assert [r["retry_cause"] for r in rows] == [None, "http_500", None]


def test_rows_carry_the_run_they_belong_to(db):
    client = _client(Stub((200, _body())))
    with log_store.run_context("run-sa025"):
        _call(client)
    _call(client)
    assert [r["run_id"] for r in _rows(db)] == ["run-sa025", None]


def test_no_key_header_prompt_or_answer_is_stored(db):
    stub = Stub((401, {"error": {"message": f"bad key {KEY}"}}), (200, _body()))
    client = _client(stub, retries=0)
    with pytest.raises(openai.AuthenticationError):
        _call(client)
    _call(client, extra_query={"token": KEY})
    assert KEY in stub.seen[1].headers["authorization"]
    stored = json.dumps(_rows(db))
    for secret in (KEY, PROMPT, ANSWER, "Bearer", "token="):
        assert secret not in stored


@pytest.mark.parametrize("breaks", ["no_database", "write_raises"])
def test_broken_telemetry_does_not_break_the_call(db, monkeypatch, breaks):
    def boom(*a, **k):
        raise sqlite3.OperationalError("disk I/O error")

    if breaks == "no_database":
        monkeypatch.setattr(log_store, "_get_conn", lambda: None)
    else:
        monkeypatch.setattr(log_store, "log_request_attempt", boom)
    stub = Stub((200, _body()))
    assert _call(_client(stub)).choices[0].message.content == ANSWER
    assert len(stub.seen) == 1


@pytest.mark.parametrize("factory", ["get_llm_client", "get_async_llm_client"])
def test_the_factory_clients_the_product_uses_are_counted(monkeypatch, factory):
    monkeypatch.setattr(llm_client.settings, "OPENROUTER_API_KEY", KEY, raising=False)
    client = getattr(llm_client, factory)()
    assert getattr(client._client, "_sa025_counted", False) is True


@pytest.mark.parametrize("answer, outcome", [
    ({"id": "x", "choices": []}, "no_choices"),
    ('{"id": "x", "choi', "unreadable"),
])
def test_a_200_the_caller_cannot_use_is_not_ok(db, answer, outcome):
    def handler(request):
        if isinstance(answer, str):
            return httpx.Response(200, content=answer.encode(),
                                  headers={"content-type": "application/json"})
        return httpx.Response(200, json=answer)

    try:
        _call(_client(handler))
    except ValueError:
        pass                        # the SDK cannot read the truncated body either
    assert _rows(db)[0]["outcome"] == outcome


def test_each_task_keeps_its_own_retry_cause(db):
    """A is refused with 429 and B with 503 before either retries."""
    async def run():
        refused = {"a": asyncio.Event(), "b": asyncio.Event()}
        tries = {"a": 0, "b": 0}

        async def handler(request):
            who = json.loads(request.content)["model"]
            tries[who] += 1
            if tries[who] == 1:
                if who == "b":
                    await refused["a"].wait()
                refused[who].set()
                return httpx.Response({"a": 429, "b": 503}[who], json={},
                                      headers={"retry-after-ms": "1"})
            await refused["b"].wait()
            return httpx.Response(200, json=_body())

        client = llm_client.ObservedAsyncOpenAI(
            api_key=KEY, base_url=BASE, max_retries=1,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        client._calculate_retry_timeout = lambda *a, **k: 0.0
        await asyncio.wait_for(asyncio.gather(*(
            client.chat.completions.create(model=m, messages=[{"role": "user", "content": "q"}])
            for m in ("a", "b"))), 20)

    asyncio.run(run())
    causes = {r["model"]: r["retry_cause"] for r in _rows(db) if r["attempt"] == 1}
    assert causes == {"a": "http_429", "b": "http_503"}


def test_a_key_in_the_providers_own_fields_is_cut_out(db):
    _call(_client(Stub((200, _body(provider=f"Upstream {KEY}")))))
    assert KEY not in _rows(db)[0]["served_by"]
