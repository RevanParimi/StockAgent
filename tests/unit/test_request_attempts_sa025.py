"""SA-025 step B: every search and market-data request is one row, counted where
it is sent, and a retry or fallback says why.

Each stub transport keeps its own log of requests; the rows must match it."""
from __future__ import annotations

import asyncio
import json
import sqlite3
from types import SimpleNamespace

import httpx
import openai
import pytest
import requests

from services.clients import request_attempts, tavily_fetcher
from services.data.stores import log_store

SECRET = "sk-" + "fake-search-attempts-000111222"
QUERY = "private query about a holding"


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "telemetry.db"
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH", str(path), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    log_store._get_conn()
    yield path
    if log_store._conn is not None:
        log_store._conn.close()
        log_store._conn = None


def _rows(path) -> list[dict]:
    with sqlite3.connect(str(path)) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute("SELECT * FROM request_attempts ORDER BY id")]


class Answer:
    """What a requests/curl_cffi response looks like to the counter and caller."""

    def __init__(self, status=200, body=None, text="", cookies=None):
        self.status_code = status
        self._body = body
        self.text = text
        self.reason = "Forbidden" if status == 403 else "OK"
        self.cookies = requests.cookies.RequestsCookieJar() if cookies is None else cookies
        self.url = "https://stub.invalid/"
        self.headers = {}

    def json(self):
        if self._body is None:
            raise ValueError("no JSON")
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code), response=self)


class Transport:
    """Answers in order (the last one repeats); raises an answer that is an error."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.seen: list[str] = []
        self.calls: list[tuple] = []        # what reached the transport, whole

    def __call__(self, url, *args, **kwargs):
        self.seen.append(url)
        self.calls.append((url, args, kwargs))
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, BaseException):
            raise answer
        return answer


def _assert_no_private_text(rows):
    held = json.dumps(rows, default=str)
    assert SECRET not in held and QUERY not in held


# ---------------------------------------------------------------------------
# The counter itself
# ---------------------------------------------------------------------------

def test_a_request_is_one_row_with_the_run_and_what_the_provider_reported(db):
    answer = Answer(body={"organic": [], "credits": 2})
    send = Transport(answer)
    with log_store.run_context("run-7"):
        out = request_attempts.sent("search", send, "https://google.serper.dev/search?k=" + SECRET,
                                    headers={"X-API-KEY": SECRET}, json={"q": QUERY})
    assert out is answer
    assert send.calls == [("https://google.serper.dev/search?k=" + SECRET, (),
                           {"headers": {"X-API-KEY": SECRET}, "json": {"q": QUERY}})]
    [row] = _rows(db)
    assert row["kind"] == "search" and row["provider"] == "google.serper.dev"
    assert row["run_id"] == "run-7" and row["outcome"] == "ok" and row["status_code"] == 200
    assert row["credits"] == 2 and row["cost_usd"] is None
    assert len(send.seen) == 1
    _assert_no_private_text([row])


@pytest.mark.parametrize("answer, outcome, status", [
    (Answer(429, body={}), "http_429", 429),
    (Answer(200), "unreadable", 200),
    (requests.ConnectTimeout("slow"), "timeout", None),
    (requests.ConnectionError("gone"), "network", None),
    (ValueError("odd"), "error", None),
])
def test_a_failed_request_is_a_row_and_reaches_the_caller_unchanged(db, answer, outcome, status):
    send = Transport(answer)
    if isinstance(answer, BaseException):
        with pytest.raises(type(answer)) as caught:
            request_attempts.sent("search", send, "https://api.tavily.com/search")
        assert caught.value is answer
    else:
        assert request_attempts.sent("search", send, "https://api.tavily.com/search") is answer
    [row] = _rows(db)
    assert row["outcome"] == outcome and row["status_code"] == status


def test_a_cancelled_request_is_counted_and_stays_cancelled(db):
    with pytest.raises(asyncio.CancelledError):
        request_attempts.sent("search", Transport(asyncio.CancelledError()), "https://api.tavily.com/search")
    assert [r["outcome"] for r in _rows(db)] == ["cancelled"]


def test_a_counting_fault_never_changes_what_the_caller_gets(db, monkeypatch):
    def broken(**kwargs):
        raise RuntimeError("telemetry broke")

    monkeypatch.setattr(log_store, "log_request_attempt", broken)
    answer = Answer(body={})
    assert request_attempts.sent("search", Transport(answer), "https://api.tavily.com/search") is answer


def test_an_older_table_gains_the_credits_column(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    with sqlite3.connect(str(path)) as conn:
        conn.execute(
            "CREATE TABLE request_attempts (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, "
            "kind TEXT NOT NULL, provider TEXT NOT NULL, model TEXT, served_by TEXT, run_id TEXT, "
            "attempt INTEGER NOT NULL DEFAULT 0, retry_cause TEXT, outcome TEXT NOT NULL, "
            "status_code INTEGER, latency_ms INTEGER NOT NULL DEFAULT 0, "
            "streamed INTEGER NOT NULL DEFAULT 0, input_tokens INTEGER, output_tokens INTEGER, cost_usd REAL)")
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH", str(path), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    log_store.log_request_attempt(kind="search", provider="p", outcome="ok", credits=1.0)
    assert [r["credits"] for r in _rows(path)] == [1.0]
    log_store._conn.close()
    log_store._conn = None


# ---------------------------------------------------------------------------
# Every search and market-data call site
# ---------------------------------------------------------------------------

def _keys(monkeypatch):
    from backend.shared.config import settings as shared
    from core.config import settings as core
    for settings in (shared, core):
        for name in ("SERPER_API_KEY", "TAVILY_API_KEY", "NEWSAPI_KEY"):
            monkeypatch.setattr(settings, name, SECRET, raising=False)


def _serper_web():
    from services.data.fetchers.news import search_serper
    search_serper(QUERY, n=1)


def _serper_news():
    from services.data.fetchers.news import search_serper_news
    search_serper_news(QUERY, n=1)


def _newsapi():
    from services.data.fetchers.news import search_newsapi
    search_newsapi(QUERY, n=1)


def _macro_serper():
    from services.background.macro_news_fetcher import MacroNewsFetcher
    MacroNewsFetcher._serper_news(object.__new__(MacroNewsFetcher), QUERY)


def _macro_newsapi():
    from services.background.macro_news_fetcher import MacroNewsFetcher
    MacroNewsFetcher._newsapi_top_headlines(object.__new__(MacroNewsFetcher))


def _tavily():
    tavily_fetcher.search_tavily(QUERY)


def _mf_nav():
    from services.data.fetchers.mf_herding import _fetch_nav_history
    _fetch_nav_history(123)


def _mf_schemes():
    from services.data.fetchers import mf_herding
    mf_herding.list_sector_etfs(QUERY)


def _nse_holidays():
    from core.intelligence.rl import calendar_updater
    calendar_updater._fetch_from_nse_api(2027)


def _fred():
    from core.intelligence.rl.algorithms import factor_regime
    factor_regime._get("https://stub.invalid/series?key=" + SECRET)


@pytest.mark.parametrize("call, method, kind, host", [
    (_serper_web, "post", "search", "google.serper.dev"),
    (_serper_news, "post", "search", "google.serper.dev"),
    (_newsapi, "get", "search", "newsapi.org"),
    (_macro_serper, "post", "search", "google.serper.dev"),
    (_macro_newsapi, "get", "search", "newsapi.org"),
    (_tavily, "post", "search", "api.tavily.com"),
    (_mf_nav, "get", "market", "api.mfapi.in"),
    (_mf_schemes, "get", "market", "api.mfapi.in"),
    (_nse_holidays, "get", "market", None),
    (_fred, "get", "market", "stub.invalid"),
])
def test_each_call_site_is_counted_once_a_request(db, monkeypatch, call, method, kind, host):
    _keys(monkeypatch)
    send = Transport(Answer(body={}))
    monkeypatch.setattr(requests, method, send)
    call()
    rows = _rows(db)
    assert send.seen and len(rows) == len(send.seen)
    assert {r["kind"] for r in rows} == {kind}
    if host:
        assert {r["provider"] for r in rows} == {host}
    _assert_no_private_text(rows)


def test_a_cached_tavily_answer_sends_nothing_and_counts_nothing(db, monkeypatch, tmp_path):
    _keys(monkeypatch)
    monkeypatch.setattr(tavily_fetcher, "_TAVILY_CACHE_DIR", tmp_path / "tavily")
    send = Transport(Answer(body={"results": [{"title": "t", "content": "c", "url": "u"}]}))
    monkeypatch.setattr(requests, "post", send)
    tavily_fetcher.fetch_tavily_result([QUERY])
    tavily_fetcher.fetch_tavily_result([QUERY])
    assert len(send.seen) == 1 and len(_rows(db)) == 1


@pytest.mark.parametrize("body, outcome", [
    ({"choices": [{"message": {"annotations": []}}],
      "usage": {"prompt_tokens": 11, "completion_tokens": 2, "cost": 0.004}}, "ok"),
    ({"error": {"message": "upstream"}}, "body_error"),
])
def test_the_exa_search_records_its_engine_model_tokens_and_cost(db, body, outcome):
    from services.data.fetchers.search_shadow import search_web
    send = Transport(Answer(body=body))
    search_web(QUERY, engine={"engine": "exa"}, n=3, api_key=SECRET, model="vendor/m", post=send)
    [row] = _rows(db)
    assert row["kind"] == "search" and row["served_by"] == "exa" and row["model"] == "vendor/m"
    assert row["outcome"] == outcome
    if outcome == "ok":
        assert (row["input_tokens"], row["output_tokens"], row["cost_usd"]) == (11, 2, 0.004)
    _assert_no_private_text([row])


# ---------------------------------------------------------------------------
# yfinance and the nse package: hooked at their own transport
# ---------------------------------------------------------------------------

@pytest.fixture
def curl_transport(monkeypatch):
    """`curl_cffi`'s session class with the network replaced by a `Transport`,
    hooked as the app hooks it, and put back afterwards."""
    from curl_cffi import requests as curl

    def install(*answers):
        send = Transport(*answers)
        monkeypatch.setattr(curl.Session, "request",
                            lambda self, method, url, *args, **kwargs: send(url, method, *args, **kwargs))
        monkeypatch.setattr(curl.Session, "_sa025_counted", False, raising=False)
        request_attempts.count_curl_cffi()
        request_attempts.count_curl_cffi()          # installing twice counts once
        return send

    return install


def test_every_request_of_a_curl_cffi_session_is_a_row(db, curl_transport):
    from curl_cffi import requests as curl

    first, slow = Answer(), curl.exceptions.Timeout("slow")
    send = curl_transport(first, Answer(429), slow, Answer())
    with log_store.run_context("run-9"):
        out = curl.Session().get("https://query1.finance.yahoo.com/a?crumb=" + SECRET,
                                 params={"range": "5d"}, timeout=7)
        curl.Session().post("https://query2.finance.yahoo.com/b")
        with pytest.raises(curl.exceptions.Timeout) as caught:
            curl.Session().get("https://query1.finance.yahoo.com/c")
        curl.Session().request("GET", "https://fc.yahoo.com")

    assert out is first and caught.value is slow
    assert send.calls[0][1:] == (("GET",), {"params": {"range": "5d"}, "timeout": 7})

    rows = _rows(db)
    assert len(rows) == len(send.seen) == 4
    assert [r["outcome"] for r in rows] == ["ok", "http_429", "timeout", "ok"]
    assert [r["provider"] for r in rows] == ["query1.finance.yahoo.com", "query2.finance.yahoo.com",
                                             "query1.finance.yahoo.com", "fc.yahoo.com"]
    assert {r["kind"] for r in rows} == {"market"} and {r["run_id"] for r in rows} == {"run-9"}
    _assert_no_private_text(rows)


def test_yfinance_is_counted_after_it_makes_new_sessions(db, curl_transport, monkeypatch, tmp_path):
    """`yf.download` and `yf.Ticker` each make a session of their own and hand it
    to yfinance's one data object, so a hook on one session stops counting."""
    import yfinance as yf
    from yfinance import base, cache
    from yfinance.data import YfData

    # everything this test changes in yfinance is put back afterwards
    for name in ("_session", "_cookie", "_crumb", "_cookie_strategy"):
        monkeypatch.setattr(YfData(), name, getattr(YfData(), name))
    for manager in (cache._TzDBManager, cache._CookieDBManager, cache._ISINDBManager):
        monkeypatch.setattr(manager, "_db", None)
        monkeypatch.setattr(manager, "_cache_dir", str(tmp_path))
    monkeypatch.setattr(cache._TzCacheManager, "_tz_cache", None)
    monkeypatch.setattr(cache._CookieCacheManager, "_Cookie_cache", None)
    monkeypatch.setattr(cache._ISINCacheManager, "_isin_cache", None)
    monkeypatch.setattr(base, "_tz_info_fetch_ctr", 0)
    send = curl_transport(Answer(body={}))

    yf.download("SAAAA.NS", period="5d", threads=False, progress=False)
    first = len(send.seen)
    yf.download("SABBB.NS", period="5d", threads=False, progress=False)
    second = len(send.seen)
    yf.Ticker("SACCC.NS").history(period="5d")

    assert 0 < first < second < len(send.seen)
    rows = _rows(db)
    assert len(rows) == len(send.seen)
    assert {r["kind"] for r in rows} == {"market"}


def test_the_nse_market_reader_is_counted_request_for_request(db, curl_transport, monkeypatch):
    """The real nsepython: two warm-up requests and one for each of its three reads."""
    from nsepython import rahu

    from services.data.fetchers import nse_market

    monkeypatch.setattr(rahu, "_nse_session", None)
    monkeypatch.setattr(rahu, "_nse_warmed", False)
    monkeypatch.setattr(rahu.time, "sleep", lambda _s: None)
    send = curl_transport(Answer(body=[], text="Symbol,Buy/Sell,Quantity Traded\nA,BUY,1\n"))

    nse_market._fetch_nse_market_data()

    rows = _rows(db)
    assert len(rows) == len(send.seen) == 5
    assert {r["provider"] for r in rows} == {"www.nseindia.com", "archives.nseindia.com"}


@pytest.fixture
def plain_nse(monkeypatch):
    """The real `nse.NSE`, unhooked for this test and put back after it."""
    import inspect

    from nse import NSE

    for name in ("_req", "_download"):
        monkeypatch.setattr(NSE, name, inspect.unwrap(getattr(NSE, name)))
    monkeypatch.setattr(NSE, "_sa025_counted", False, raising=False)
    return NSE


def test_every_request_of_the_nse_client_is_a_row(db, monkeypatch, plain_nse, tmp_path):
    send = Transport(Answer(), Answer(), Answer(403), requests.ReadTimeout("slow"))
    monkeypatch.setattr(requests.Session, "get", lambda self, url, **kwargs: send(url, **kwargs))
    request_attempts.count_nse()
    request_attempts.count_nse()

    nse = plain_nse(download_folder=tmp_path)       # the cookie request
    nse._req("https://www.nseindia.com/api/a?x=" + SECRET, params={"symbol": "SAAAA"})
    with pytest.raises(ConnectionError):
        nse._req("https://www.nseindia.com/api/b")
    with pytest.raises(TimeoutError):
        nse._req("https://www.nseindia.com/api/c")

    rows = _rows(db)
    assert send.calls[1][2]["params"] == {"symbol": "SAAAA"}
    assert len(rows) == len(send.seen) == 4
    assert [(r["outcome"], r["status_code"]) for r in rows] == [
        ("ok", 200), ("ok", 200), ("http_403", 403), ("timeout", None)]
    assert {r["provider"] for r in rows} == {"www.nseindia.com"}
    _assert_no_private_text(rows)


def test_an_nse_file_download_is_a_row(db, monkeypatch, plain_nse, tmp_path):
    class File(Answer):
        headers = {"content-type": "application/zip"}

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def iter_content(self, chunk_size):
            return [b"data"]

    send = Transport(Answer(), File())
    monkeypatch.setattr(requests.Session, "get", lambda self, url, **kwargs: send(url, **kwargs))
    request_attempts.count_nse()
    nse = plain_nse(download_folder=tmp_path)
    nse._download("https://nsearchives.nseindia.com/content/f.zip", tmp_path)
    assert [r["provider"] for r in _rows(db)] == ["www.nseindia.com", "nsearchives.nseindia.com"]


def test_a_library_that_cannot_be_hooked_says_so_and_still_works(db, caplog):
    request_attempts.count_curl_cffi(type("NoSuch", (), {}))
    request_attempts.count_nse(type("NoSuch", (), {}))
    said = [r.getMessage() for r in caplog.records if "NOT counted" in r.getMessage()]
    assert len(said) == 2


def test_app_startup_hooks_both_market_libraries(monkeypatch):
    from services.api import server

    called = []
    monkeypatch.setattr(request_attempts, "count_market_requests", lambda: called.append(1))
    monkeypatch.setattr("services.api.auth.assert_sign_in_posture", lambda: None)
    for name in ("_log_volume_check", "_log_api_usage_check", "_log_run_history_check",
                 "_log_lens_check", "_ensure_calendar_file"):
        monkeypatch.setattr(server, name, lambda: None)
    monkeypatch.setattr(server, "_acquire_singleton_lock", lambda: False)
    monkeypatch.setattr(server, "_scheduler_instance", None)

    async def _run():
        async with server.lifespan(server.app):
            pass

    asyncio.run(_run())
    assert called == [1]


# ---------------------------------------------------------------------------
# Why a request was made again, or somewhere else
# ---------------------------------------------------------------------------

def test_the_cause_in_force_is_on_the_row_and_does_not_leak(db):
    send = Transport(Answer(body={}))
    url = "https://api.tavily.com/search"
    with log_store.because("fallback:serper_no_results"):
        request_attempts.sent("search", send, url)
        with log_store.because(None):               # no new cause: the outer one stands
            request_attempts.sent("search", send, url)
    request_attempts.sent("search", send, url)
    assert [r["retry_cause"] for r in _rows(db)] == [
        "fallback:serper_no_results", "fallback:serper_no_results", None]


def test_two_tasks_keep_their_own_cause(db):
    send = Transport(Answer(body={}))

    async def one(cause):
        with log_store.because(cause):
            await asyncio.sleep(0.01)
            request_attempts.sent("search", send, f"https://{cause}.invalid/")

    async def both():
        await asyncio.gather(one("a"), one("b"))

    asyncio.run(both())
    assert {(r["provider"], r["retry_cause"]) for r in _rows(db)} == {("a.invalid", "a"), ("b.invalid", "b")}


class Causes:
    """A model client that fails as told, noting the cause in force at each call."""

    def __init__(self, *failures, content='{"ok": 1}'):
        self.failures = list(failures)
        self.seen: list[str | None] = []
        self.models: list[str] = []
        self.content = content
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def _answer(self, model):
        self.seen.append(log_store.request_cause.get())
        self.models.append(model)
        if self.failures:
            raise self.failures.pop(0)
        message = SimpleNamespace(content=self.content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="stop")],
                               usage=None, model=model)

    def create(self, **kwargs):
        return self._answer(kwargs.get("model"))


class AsyncCauses(Causes):
    async def create(self, **kwargs):
        return self._answer(kwargs.get("model"))


class Busy(Exception):
    status_code = 503


def test_the_chat_says_when_it_retries_and_when_it_moves_to_the_next_model(monkeypatch):
    from services.api.routes import ui_data

    async def no_wait(_seconds):
        return None

    monkeypatch.setattr(ui_data.asyncio, "sleep", no_wait)
    client = AsyncCauses(Busy(), Busy(), Busy())
    asyncio.run(ui_data._chat_completion(client, models=("first", "second"), messages=[]))
    assert client.models == ["first", "first", "second", "second"]
    assert client.seen == [None, "app_retry:Busy", "model_fallback:Busy", "app_retry:Busy"]


@pytest.mark.parametrize("target", ["analyst", "thesis", "feedback", "interpolator"])
def test_an_agents_own_retry_says_why(monkeypatch, target):
    import time

    monkeypatch.setattr(time, "sleep", lambda _s: None)
    slow = openai.APITimeoutError(request=httpx.Request("POST", "https://stub.invalid/"))
    client = Causes(slow)
    if target == "analyst":
        from backend.shared.pipeline.unified_analyst import UnifiedAnalyst
        UnifiedAnalyst._call_llm(SimpleNamespace(_client=client), "s", "u")
    elif target == "thesis":
        from core.intelligence.rl.agents.thesis_reviewer import ThesisReviewer
        ThesisReviewer._call_llm(SimpleNamespace(_client=client), "u")
    elif target == "feedback":
        from core.intelligence.rl.agents.feedback_agent import FeedbackAgent
        FeedbackAgent._call_llm(SimpleNamespace(_client=client), "s", "u")
    else:
        from core.intelligence.rl.algorithms import price_interpolator
        monkeypatch.setattr(price_interpolator, "get_llm_client", lambda: client, raising=False)
        monkeypatch.setattr("services.clients.llm_client.get_llm_client", lambda: client)
        price_interpolator.PriceInterpolator._call_llm(SimpleNamespace(), "u")
    assert client.seen == [None, "app_retry:APITimeoutError"]


def test_the_chat_news_search_says_it_fell_back_from_serper(monkeypatch):
    from services.api.routes import ui_data

    seen = []

    def tavily(query, *args):
        seen.append(log_store.request_cause.get())
        return []

    monkeypatch.setattr("services.data.fetchers.news.search_serper_news", lambda *a, **k: [])
    monkeypatch.setattr(ui_data, "_nse_market_context", lambda: "")
    monkeypatch.setattr("services.clients.tavily_fetcher.search_tavily", tavily)
    asyncio.run(ui_data._chat_tool_search_news(QUERY))
    assert seen == ["fallback:serper_no_results"] * 2
    assert log_store.request_cause.get() is None


def _cause_noting(seen, result):
    def note(*args, **kwargs):
        seen.append(log_store.request_cause.get())
        return result

    return note


def test_the_search_that_stands_in_for_yahoo_says_so(monkeypatch):
    from core.intelligence.algorithms.indicators import fetcher

    seen = []
    monkeypatch.setattr("services.data.fetchers.news.fetch_news_result",
                        _cause_noting(seen, SimpleNamespace(text="", status="empty")))
    fetcher._serper_fallback(["q"], max_queries=1)
    assert seen == ["fallback:yahoo_no_data"] and log_store.request_cause.get() is None


def test_the_researchers_tavily_page_says_it_fell_back_from_serper(monkeypatch):
    from core.intelligence.rl.agents import question_researcher

    seen = []
    monkeypatch.setattr(question_researcher, "fetch_news_context", _cause_noting(seen, ""))
    monkeypatch.setattr(question_researcher, "fetch_tavily_context", _cause_noting(seen, "page"))
    question_researcher._search_question("SAAAA", "A Ltd", "why?", [1])
    assert seen == [None, "fallback:serper_no_results"]


def test_a_ticker_that_needs_a_search_says_so_on_both_requests(monkeypatch):
    from backend.shared.pipeline.base_orchestrator import BaseSectorOrchestrator

    client = Causes(content='{"ticker": "SAAAA"}')
    searched = []
    monkeypatch.setattr("services.data.fetchers.news.search_serper",
                        _cause_noting(searched, [{"title": "t", "snippet": "s"}]))
    monkeypatch.setattr("backend.shared.pipeline.base_orchestrator.log_llm_call", lambda **kw: None)
    stub = SimpleNamespace(_llm=client, SECTOR_NAME="test", _verify_ticker=lambda _t: False,
                           _listed=lambda _s: False,
                           _managed_tickers=lambda: set(), _tracked_tickers=lambda: set())
    BaseSectorOrchestrator._resolve_ticker(stub, "a ltd", "run-1")
    assert client.seen == [None, "fallback:ticker_unresolved"]
    assert searched == ["fallback:ticker_unresolved"]
    assert log_store.request_cause.get() is None


def test_the_second_search_of_the_news_context_says_why(db, monkeypatch):
    """The real `get_news_context` over a stubbed `requests.post`: Serper's
    `/news` answers nothing, so its web search is paid for as well."""
    from services.data.fetchers.news import get_news_context

    _keys(monkeypatch)
    send = Transport(Answer(body={}))
    monkeypatch.setattr(requests, "post", send)
    get_news_context("SAAAA")
    assert [r["retry_cause"] for r in _rows(db)] == [None, "fallback:serper_no_results"]


def test_the_newsapi_request_after_an_empty_serper_says_why(db, monkeypatch):
    from services.data.fetchers.news import fetch_news_result

    _keys(monkeypatch)
    monkeypatch.setattr(requests, "post", Transport(Answer(body={})))
    monkeypatch.setattr(requests, "get", Transport(Answer(body={})))
    with log_store.because("fallback:yahoo_no_data"):
        fetch_news_result([QUERY], max_queries=1)
    assert [(r["provider"], r["retry_cause"]) for r in _rows(db)] == [
        ("google.serper.dev", "fallback:yahoo_no_data"),
        ("newsapi.org", "fallback:serper_no_results")]


def test_the_chats_worldwide_news_search_says_why(monkeypatch):
    from services.api.routes import ui_data

    seen = []

    def serper(query, n, geo=None):
        seen.append((geo, log_store.request_cause.get()))
        return []

    monkeypatch.setattr("services.data.fetchers.news.search_serper_news", serper)
    monkeypatch.setattr(ui_data, "_nse_market_context", lambda: "")
    monkeypatch.setattr("services.clients.tavily_fetcher.search_tavily", lambda *a: [])
    asyncio.run(ui_data._chat_tool_search_news("US Fed rate decision"))
    assert seen[-1] == (None, "fallback:serper_thin_results")
    assert {cause for _geo, cause in seen[:-1]} == {None}


def test_a_leaked_request_is_blamed_on_its_caller_not_the_counter(db):
    from services.data.fetchers.mf_herding import _fetch_nav_history
    from tests import hermetic

    with hermetic.expect_blocked() as caught:
        _fetch_nav_history(123)                 # no stub: the boundary refuses it
    frames = [frame for _test, _target, frame in caught.attempts]
    assert frames and all(f.startswith("services/data/fetchers/mf_herding.py") for f in frames)
