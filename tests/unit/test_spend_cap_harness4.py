"""HARNESS-4: a paid run stops at three times its estimate.

The fake is the network, not the cap's own pieces: a real OpenAI client on a
mock transport, and `requests`' own session call replaced underneath the cap,
so what is counted is what production's code would send. Nothing leaves the box.
"""
from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import httpx
import openai
import pytest
import requests
from openai import AsyncOpenAI, OpenAI

from scripts import role_bench as rb
from scripts.spend_cap import SpendCapReached, spend_cap

SERPER = "https://google.serper.dev/search"
TAVILY = "https://api.tavily.com/search"

_ANSWER = {"id": "x", "object": "chat.completion", "created": 0, "model": "m",
           "choices": [{"index": 0, "finish_reason": "stop",
                        "message": {"role": "assistant", "content": "{}"}}],
           "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}


def _transport(sent: list):
    def handler(request):
        sent.append(str(request.url))
        return httpx.Response(200, json=_ANSWER)
    return httpx.MockTransport(handler)


def _failing(sent: list):
    def handler(request):
        sent.append(str(request.url))
        return httpx.Response(500, headers={"retry-after-ms": "1"}, json={})
    return httpx.MockTransport(handler)


def _client(sent: list) -> OpenAI:
    return OpenAI(api_key="k", base_url="http://model.invalid/v1",
                  http_client=httpx.Client(transport=_transport(sent)))


def _ask(client):
    return client.chat.completions.create(model="m", messages=[{"role": "user", "content": "q"}])


@pytest.fixture()
def wire(monkeypatch):
    """Every `requests` call that gets past the cap lands here."""
    sent: list[str] = []

    def request(self, method, url, *args, **kwargs):
        sent.append(url)
        return SimpleNamespace(status_code=200)
    monkeypatch.setattr(requests.sessions.Session, "request", request)
    return sent


class TestTheCap:
    def test_model_calls_stop_at_three_times_the_estimate(self):
        sent: list = []
        with spend_cap(model_calls=2) as cap:
            client = _client(sent)
            for _ in range(6):
                _ask(client)
            assert cap.stopped == ""              # exactly 3x is allowed
            with pytest.raises(SpendCapReached):
                _ask(client)
        assert len(sent) == 6                     # the seventh never left
        assert cap.spent["model_calls"] == 6
        assert "6 model calls" in cap.stopped and "estimate of 2" in cap.stopped

    def test_a_client_made_before_the_cap_is_counted_too(self):
        sent: list = []
        client = _client(sent)
        with spend_cap(model_calls=1):
            for _ in range(3):
                _ask(client)
            with pytest.raises(SpendCapReached):
                _ask(client)
        assert len(sent) == 3

    def test_the_async_client_stops_too(self):
        sent: list = []

        async def go():
            client = AsyncOpenAI(api_key="k", base_url="http://model.invalid/v1",
                                 http_client=httpx.AsyncClient(transport=_transport(sent)))
            for _ in range(4):
                await asyncio.wait_for(
                    client.chat.completions.create(
                        model="m", messages=[{"role": "user", "content": "q"}]), timeout=5)

        with spend_cap(model_calls=1) as cap:
            with pytest.raises(SpendCapReached):
                asyncio.run(go())
        assert len(sent) == 3 and cap.stopped

    def test_the_sdk_s_own_retries_count_too(self):
        # Opus check: one `create` against a failing model sends three requests.
        sent: list = []
        client = OpenAI(api_key="k", base_url="http://model.invalid/v1", max_retries=2,
                        http_client=httpx.Client(transport=_failing(sent)))
        with spend_cap(model_calls=1) as cap:
            with pytest.raises(openai.InternalServerError):
                _ask(client)                          # three attempts: the cap
            with pytest.raises(SpendCapReached):
                _ask(client)
        assert len(sent) == 3 and cap.spent["model_calls"] == 3

    def test_the_async_sdk_s_retries_count_and_stop_mid_call(self):
        sent: list = []

        async def go():
            client = AsyncOpenAI(api_key="k", base_url="http://model.invalid/v1", max_retries=5,
                                 http_client=httpx.AsyncClient(transport=_failing(sent)))
            await client.chat.completions.create(model="m",
                                                 messages=[{"role": "user", "content": "q"}])

        with spend_cap(model_calls=1):
            with pytest.raises(SpendCapReached):
                asyncio.run(go())
        assert len(sent) == 3

    def test_once_stopped_no_paid_kind_goes_out_even_one_with_no_estimate(self, wire):
        # Opus check: the chat's news tool falls back to Tavily when Serper fails.
        sent: list = []
        with spend_cap(serper_searches=1):
            for _ in range(3):
                requests.post(SERPER, json={})
            with pytest.raises(SpendCapReached):
                requests.post(SERPER, json={})
            with pytest.raises(SpendCapReached):
                requests.post(TAVILY, json={})
            with pytest.raises(SpendCapReached):
                _ask(_client(sent))
            requests.get("https://www.nseindia.com/api/x")        # free: still allowed
        assert wire.count(TAVILY) == 0 and sent == [] and len(wire) == 4

    def test_searches_are_counted_by_provider_and_stop(self, wire):
        with spend_cap(serper_searches=1, tavily_pages=1) as cap:
            for _ in range(3):
                requests.post(SERPER, json={})
            requests.post(TAVILY, json={})
            with pytest.raises(SpendCapReached):      # news and search are one Serper count
                requests.post("https://google.serper.dev/news", json={})
        assert wire == [SERPER] * 3 + [TAVILY]
        assert cap.spent == {"serper_searches": 3, "tavily_pages": 1}

    def test_free_calls_are_not_counted(self, wire):
        with spend_cap(serper_searches=1) as cap:
            for _ in range(10):
                requests.get("https://google.serper.dev/account")   # reads the balance, free
                requests.get("https://www.nseindia.com/api/x")
        assert len(wire) == 20 and cap.spent["serper_searches"] == 0 and not cap.stopped

    def test_a_broad_except_cannot_swallow_the_stop(self, wire):
        with spend_cap(serper_searches=1):
            for _ in range(3):
                requests.post(SERPER, json={})
            with pytest.raises(SpendCapReached):
                try:
                    requests.post(SERPER, json={})
                except Exception:  # what the fetchers do around every search
                    pytest.fail("the fetcher's own handler swallowed the cap")

    def test_the_network_calls_are_put_back_after(self, wire):
        before = requests.sessions.Session.request
        with spend_cap(serper_searches=1):
            pass
        assert requests.sessions.Session.request is before
        for _ in range(9):
            requests.post(SERPER, json={})
        assert len(wire) == 9

    def test_an_estimate_of_nothing_lets_nothing_be_spent(self, wire):
        with spend_cap(serper_searches=0):
            with pytest.raises(SpendCapReached):
                requests.post(SERPER, json={})
        assert wire == []


class TestRoleBenchEstimate:
    """The role bench's own dollar cap, now settable as an estimate."""

    def _args(self, monkeypatch, argv):
        seen = {}
        monkeypatch.setattr(rb, "run", lambda inputs, models, out, max_usd:
                            seen.update(max_usd=max_usd) or 0)
        assert rb.main(argv) == 0
        return seen["max_usd"]

    def test_the_cap_is_three_times_the_estimate(self, monkeypatch):
        assert self._args(monkeypatch, ["run", "--inputs", "i.json", "--estimate-usd", "1"]) == 3.0

    def test_a_cap_given_outright_is_kept(self, monkeypatch):
        assert self._args(monkeypatch, ["run", "--inputs", "i.json", "--max-usd", "2"]) == 2.0

    @pytest.mark.parametrize("argv", [[], ["--max-usd", "2", "--estimate-usd", "1"]])
    def test_exactly_one_of_them_is_required(self, argv):
        with pytest.raises(SystemExit):
            rb.main(["run", "--inputs", "i.json", *argv])


# -- The two older benches: their loops stop and still write what they have -------------------

def _load(monkeypatch, name):
    """Import a bench without letting it read this box's .env into the suite."""
    import importlib
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)
    return importlib.import_module(f"scripts.{name}")


def _written(tmp_path, prefix):
    (path,) = (tmp_path / "outputs").glob(f"{prefix}_*.json")
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_reasoning_bench_stops_and_writes_the_rows_it_has(monkeypatch, tmp_path, capsys):
    bench = _load(monkeypatch, "reasoning_bench")
    sent: list = []
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(bench, "MODELS", ["xiaomi/mimo-v2.6-pro"])
    monkeypatch.setattr(bench, "get_async_llm_client", lambda: AsyncOpenAI(
        api_key="k", base_url="http://model.invalid/v1",
        http_client=httpx.AsyncClient(transport=_transport(sent))))
    real = bench.run_one

    async def ten_tries(client, model, prompt):          # a runaway: 10 calls a job
        for _ in range(9):
            await real(client, model, prompt)
        return await real(client, model, prompt)
    monkeypatch.setattr(bench, "run_one", ten_tries)

    asyncio.run(bench.main())

    jobs = len(bench.TASKS) * bench.TRIALS               # 6 jobs plan 6 calls: the cap is 18
    assert len(sent) == 3 * jobs
    assert len(_written(tmp_path, "reasoning_bench")) == 1
    assert f"stopped at {3 * jobs} model calls" in capsys.readouterr().out


def test_the_chat_bench_stops_and_writes_the_rows_it_has(monkeypatch, tmp_path, capsys):
    bench = _load(monkeypatch, "model_bench")
    sent: list = []
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(bench, "MODELS", ["xiaomi/mimo-v2.6-pro"])
    monkeypatch.setattr(bench, "get_async_llm_client", lambda: AsyncOpenAI(
        api_key="k", base_url="http://model.invalid/v1",
        http_client=httpx.AsyncClient(transport=_transport(sent))))

    async def turn(client, model, message):              # 20 calls a turn; the plan is 3
        for _ in range(20):
            await client.chat.completions.create(model=model,
                                                 messages=[{"role": "user", "content": message}])
        return {"model": model, "message": message, "pre_routed": False, "final": "x" * 200,
                "raw": "", "grounding": "", "tool_calls_made": 0, "llm_calls": 20,
                "usage": {"in": 1, "out": 1}, "latency": 0.1}
    monkeypatch.setattr(bench, "run_turn", turn)

    asyncio.run(bench.main())

    turns = len(bench.BATTERY)                           # 4 turns plan 12 calls: the cap is 36
    assert len(sent) == 9 * turns
    assert len(_written(tmp_path, "model_bench")) == 1   # the second turn was cut, left out
    assert f"stopped at {9 * turns} model calls" in capsys.readouterr().out
