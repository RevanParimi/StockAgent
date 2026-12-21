"""FIX-068 (package services/api, part 5: `ui_data`): the 32 handlers that swallowed any error
in silence now warn.

Each test forces the failure, reads the WARNING (the place and the error's type, never the
value that failed) and checks the outcome is the one the handler always returned. A loop over
rows or stocks warns once a call with a count. A handler that fires in normal use (a missing
folder, a date that is not one, search text that is no ticker, a stock with no scores) stays
quiet for that case only.
"""
from __future__ import annotations

import asyncio
import importlib
import json
import logging
import queue
import types

import pytest

from services.api.routes import ui_data as ui

SECRET = "s3cr3t-value-7731"          # a value that must never reach a log line


def _warnings(caplog, needle: str) -> list[str]:
    return [r.getMessage() for r in caplog.records
            if r.levelno == logging.WARNING and r.name == ui.logger.name
            and f"[{needle}] swallowed" in r.getMessage()]


def _one_warning(caplog, where: str, error: str = "ValueError") -> str:
    lines = _warnings(caplog, where)
    assert len(lines) == 1, lines
    assert error in lines[0]
    _no_secret(caplog)
    return lines[0]


def _no_warning(caplog) -> None:
    assert not [r.getMessage() for r in caplog.records
                if r.name == ui.logger.name and "swallowed" in r.getMessage()]


def _no_secret(caplog) -> None:
    """No record at all, of any logger or level, carries the failing value."""
    assert all(SECRET.lower() not in r.getMessage().lower() for r in caplog.records)


def _boom(*_a, **_k):
    raise ValueError(SECRET)


class _Boom:
    def __getattr__(self, _name):
        raise ValueError(SECRET)


@pytest.fixture(autouse=True)
def _capture(caplog):
    caplog.set_level(logging.WARNING)


# ---- prices ------------------------------------------------------------------------------

def test_price_fetch_failure_warns_for_each_try_and_returns_no_price(monkeypatch, caplog):
    import yfinance
    monkeypatch.setattr(yfinance, "Ticker", _boom)
    assert ui._fetch_yf_price("MARUTI.NS") == (0.0, 0.0)
    lines = _warnings(caplog, "_fetch_yf_price")
    assert len(lines) == 2                       # .NS, then the .BO fallback
    assert "for MARUTI.NS" in lines[0] and "for MARUTI.BO" in lines[1]
    assert all("ValueError" in line for line in lines)
    _no_secret(caplog)


@pytest.mark.parametrize("text", ["my private note", "ABCDE1234F.NS", "9876543210", "DIVORCE", "^HUNTER2"])
def test_price_fetch_warning_never_carries_an_unknown_word(monkeypatch, caplog, text):
    """Free text reaches a price fetch through the chat tool, and a word or a number has a
    ticker's shape: only a stock this app knows is named."""
    import yfinance
    monkeypatch.setattr(yfinance, "Ticker", _boom)
    ui._fetch_yf_price(text)
    lines = _warnings(caplog, "_fetch_yf_price")
    assert lines and all(" for " not in line and text[:6] not in line for line in lines)


@pytest.mark.parametrize("symbol", ["MARUTI", "M&M.NS", "^CNXAUTO", "^NSEI"])
def test_known_stocks_and_indices_are_named(symbol):
    assert ui._log_symbol(symbol) == symbol


def _no_prices(monkeypatch):
    """Yahoo refusing every request, as under a rate limit."""
    import yfinance
    monkeypatch.setattr(yfinance, "Ticker", _boom)


def test_home_page_stocks_warn_once_not_once_each(monkeypatch, caplog):
    _no_prices(monkeypatch)
    monkeypatch.setattr(ui, "_score_store",
                        lambda: types.SimpleNamespace(get_all_latest=lambda: []))
    monkeypatch.setattr(ui, "_BOOTSTRAP_TICKERS", ui._ALL_TICKERS[:3])
    rows, _ = asyncio.run(ui._gather_ticker_data())
    assert len(rows) == 3
    assert "(6 failed)" in _one_warning(caplog, "_gather_ticker_data")   # .NS and .BO each
    assert not _warnings(caplog, "_fetch_yf_price")


def test_index_changes_warn_once_not_once_each(monkeypatch, caplog):
    _no_prices(monkeypatch)
    out = ui._fetch_sector_changes()
    assert out and all(x["pct"] is None for x in out)
    assert f"({len(out)} failed)" in _one_warning(caplog, "_fetch_sector_changes")
    assert not _warnings(caplog, "_fetch_yf_price")


def test_watchlist_prices_warn_once_not_once_each(monkeypatch, caplog):
    _no_prices(monkeypatch)
    syms = [t["sym"] for t in ui._ALL_TICKERS[:2]]
    monkeypatch.setattr(ui, "_score_store",
                        lambda: types.SimpleNamespace(get_all_latest=lambda: []))
    monkeypatch.setattr(ui.atlas_store, "enabled", lambda: False)
    monkeypatch.setattr(ui, "_load_watchlist", lambda: syms)
    out = asyncio.run(ui.get_watchlist(user={"user_id": "primary"}))
    assert out["watchlist"] == syms
    assert "(4 failed)" in _one_warning(caplog, "get_watchlist")
    assert not _warnings(caplog, "_fetch_yf_price")


def test_sector_snapshot_under_a_rate_limit_warns_once(monkeypatch, caplog):
    _no_prices(monkeypatch)
    monkeypatch.setattr(ui, "_SECTOR_TICKERS_MAP", {"automobile": ["AAA", "BBB"]})
    monkeypatch.setattr(ui, "_nse_yf", lambda t: t + ".NS")
    monkeypatch.setattr(ui, "_session_state", lambda: {"state": "OPEN"})
    out = asyncio.run(ui._chat_tool_get_sector_snapshot("automobile"))
    assert "price unavailable" in out
    assert "(5 failed)" in _one_warning(caplog, "_chat_tool_get_sector_snapshot")  # index 1, stocks 4
    assert not _warnings(caplog, "_fetch_yf_price")


def test_screen_counts_failed_price_windows_once(monkeypatch, caplog):
    import yfinance
    monkeypatch.setattr(yfinance, "Ticker", _boom)
    monkeypatch.setattr(ui, "_SECTOR_TICKERS_MAP", {"automobile": ["AAA", "BBB"]})
    monkeypatch.setattr(ui, "_nse_yf", lambda t: t + ".NS")
    out = asyncio.run(ui._chat_tool_screen_stocks("automobile"))
    assert isinstance(out, str) and out
    line = _one_warning(caplog, "_window_stats")
    assert "(4 failed)" in line                  # two stocks, .NS and .BO each


def test_sector_snapshot_counts_failed_stocks_once(monkeypatch, caplog):
    monkeypatch.setattr(ui, "_SECTOR_TICKERS_MAP", {"automobile": ["AAA", "BBB", "CCC"]})
    monkeypatch.setattr(ui, "_nse_yf", _boom)
    monkeypatch.setattr(ui, "_fetch_yf_price", lambda t, failed=None: (0.0, 0.0))
    monkeypatch.setattr(ui, "_session_state", lambda: {"state": "OPEN"})
    out = asyncio.run(ui._chat_tool_get_sector_snapshot("automobile"))
    assert "Top gainers" not in out and "price unavailable" in out
    assert "(3 failed)" in _one_warning(caplog, "_chat_tool_get_sector_snapshot")


def test_historical_prices_failure_warns_with_the_symbol(monkeypatch, caplog):
    import yfinance
    monkeypatch.setattr(yfinance, "Ticker", _boom)
    out = asyncio.run(ui._chat_tool_historical_prices("MARUTI.NS"))
    assert out == "No historical data for MARUTI.NS"
    assert "for MARUTI.NS" in _one_warning(caplog, "_chat_tool_historical_prices")


def test_search_lookup_failure_warns_without_the_text(monkeypatch, caplog):
    import yfinance
    monkeypatch.setattr(yfinance, "Ticker", _boom)
    assert asyncio.run(ui._yf_lookup("ATHER")) is None
    assert "ATHER" not in _one_warning(caplog, "_yf_lookup")


@pytest.mark.parametrize("text", ["50%", "a/b", "???", "tata motors"])
def test_search_lookup_of_text_that_is_no_ticker_stays_quiet(monkeypatch, caplog, text):
    """Yahoo raises for odd search text (seen: JSONDecodeError, YFException): normal use."""
    import yfinance
    monkeypatch.setattr(yfinance, "Ticker", _boom)
    assert asyncio.run(ui._yf_lookup(text)) is None
    _no_warning(caplog)


# ---- saved settings and stored rows ------------------------------------------------------

def test_unreadable_custom_weights_warn_and_the_save_still_writes(monkeypatch, tmp_path, caplog):
    path = tmp_path / "agent_weights.json"
    path.write_text("{" + SECRET, encoding="utf-8")
    written = []
    monkeypatch.setattr(ui, "_CUSTOM_WEIGHTS_PATH", path)
    monkeypatch.setattr(ui, "_write_setting", lambda p, v: written.append(v))
    ui._save_custom_weights("automobile", {"x": 1.0})
    assert written == [{"automobile": {"x": 1.0}}]
    _one_warning(caplog, "_save_custom_weights", "JSONDecodeError")


def test_bad_driver_rows_warn_once_with_a_count(caplog):
    rows = [{"ticker": "AAA", "verdict": "BUY", "conviction_drivers": SECRET},
            {"ticker": "BBB", "verdict": "BUY", "conviction_drivers": "{"},
            {"ticker": "CCC", "verdict": "BUY", "conviction_drivers": '["good sales"]'}]
    out = ui._build_drivers_from_db(rows)
    assert [d["label"] for d in out] == ["good sales"]
    assert "(2 failed)" in _one_warning(caplog, "_build_drivers_from_db", "JSONDecodeError")


def test_bad_driver_rows_still_warn_when_four_drivers_end_the_loop_early(caplog):
    good = '["a%s", "b%s"]'
    rows = [{"ticker": "BAD", "conviction_drivers": "{"},
            {"ticker": "A", "conviction_drivers": good % (1, 1)},
            {"ticker": "B", "conviction_drivers": good % (2, 2)}]
    assert len(ui._build_drivers_from_db(rows)) == 4
    _one_warning(caplog, "_build_drivers_from_db", "JSONDecodeError")


def test_good_driver_rows_stay_quiet(caplog):
    ui._build_drivers_from_db([{"ticker": "A", "conviction_drivers": '["x"]'}, {"ticker": "B"}])
    _no_warning(caplog)


def test_bad_agent_score_rows_warn_once_with_a_count(caplog):
    rows = [{"agent_scores": SECRET}, {"agent_scores": "{"}, {}]
    assert ui._build_month_agent_scores(rows) == []
    assert "(2 failed)" in _one_warning(caplog, "_build_month_agent_scores", "JSONDecodeError")


# ---- bootstrap suggestions ----------------------------------------------------------------

def _bootstrap(monkeypatch, latest: dict) -> dict:
    """Run /ui/bootstrap's own function with two stocks whose newest row is `latest`."""
    class _Store:
        def get_latest(self, sym):
            return {"final_score": 0.9, "verdict": "BUY", "run_at": "2026-12-01", **latest}

        def get_previous(self, sym):
            return None

    async def tickers():
        return [{"sym": "AAA", "name": "Aaa"}, {"sym": "BBB", "name": "Bbb"}], []

    async def market(_rows):
        return {"sector_changes": [], "nifty50": {}, "nifty_history": []}

    monkeypatch.setattr(ui, "_score_store", lambda: _Store())
    monkeypatch.setattr(ui, "_gather_ticker_data", tickers)
    monkeypatch.setattr(ui, "_gather_market_data", market)
    monkeypatch.setattr(ui, "_shared_symbols", lambda: set())
    monkeypatch.setattr(ui, "_rows_since", lambda *a, **k: [])
    monkeypatch.setattr(ui, "_BOOTSTRAP_TICKERS",
                        [{"sym": "AAA", "name": "Aaa"}, {"sym": "BBB", "name": "Bbb"}])
    return asyncio.run(ui.bootstrap(viewer=None))


def _suggestions(payload: dict) -> list[dict]:
    found = [v for v in payload.values() if isinstance(v, list) and v
             and isinstance(v[0], dict) and "why" in v[0] and "reason" in v[0]]
    assert len(found) == 1
    return found[0]


def test_bootstrap_bad_stored_rows_warn_once_each_with_a_count(monkeypatch, caplog):
    out = _suggestions(_bootstrap(monkeypatch, {"conviction_drivers": SECRET,
                                                "agent_scores": "{" + SECRET}))
    assert [s["reason"] for s in out] == ["Aaa", "Bbb"]
    assert all(s["why"] == "Composite score 0.90 · BUY" for s in out)
    drivers = _warnings(caplog, "bootstrap drivers")
    scores = _warnings(caplog, "bootstrap agent scores")
    assert len(drivers) == 1 and "(2 failed)" in drivers[0] and "JSONDecodeError" in drivers[0]
    assert len(scores) == 1 and "(2 failed)" in scores[0] and "JSONDecodeError" in scores[0]
    _no_secret(caplog)


@pytest.mark.parametrize("stored,error", [
    ('{"sales_demand": {"score": 0.7}}', "ValueError"),     # a changed score format
    ('[]', "AttributeError"),
])
def test_bootstrap_scores_it_cannot_use_warn(monkeypatch, caplog, stored, error):
    _bootstrap(monkeypatch, {"conviction_drivers": "[]", "agent_scores": stored})
    lines = _warnings(caplog, "bootstrap agent scores")
    assert len(lines) == 1 and error in lines[0] and "(2 failed)" in lines[0]


@pytest.mark.parametrize("stored", ["{}", "", None])
def test_bootstrap_stock_with_no_agent_scores_stays_quiet(monkeypatch, caplog, stored):
    out = _suggestions(_bootstrap(monkeypatch, {"conviction_drivers": "[]", "agent_scores": stored}))
    assert all(s["why"] == "Composite score 0.90 · BUY" for s in out)
    _no_warning(caplog)


# ---- chat context ----------------------------------------------------------------------------

@pytest.mark.parametrize("call,where", [
    (lambda: ui._ctx_current_verdicts(None), "_ctx_current_verdicts"),
    (lambda: ui._ctx_recent_history(7, None), "_ctx_recent_history"),
    (lambda: ui._ctx_ticker_detail("MARUTI"), "_ctx_ticker_detail"),
])
def test_context_slice_failure_warns_and_is_empty(monkeypatch, caplog, call, where):
    monkeypatch.setattr(ui, "_score_store", _boom)
    assert call() == ""
    _one_warning(caplog, where)


def test_ticker_detail_names_a_known_stock_only(monkeypatch, caplog):
    monkeypatch.setattr(ui, "_score_store", _boom)
    ui._ctx_ticker_detail("maruti")
    assert "for MARUTI" in _one_warning(caplog, "_ctx_ticker_detail")
    caplog.clear()
    ui._ctx_ticker_detail(SECRET)
    _one_warning(caplog, "_ctx_ticker_detail")


@pytest.mark.parametrize("call,where", [
    (lambda: ui._chat_tool_historical_prices(SECRET), "_chat_tool_historical_prices"),
    (lambda: ui._chat_tool_rl_prediction(SECRET), "_chat_tool_rl_prediction"),
    (lambda: ui._chat_tool_ticker_dossier(SECRET), "_chat_tool_ticker_dossier"),
])
def test_chat_tools_never_log_free_text_passed_as_a_symbol(monkeypatch, caplog, call, where):
    import yfinance
    monkeypatch.setattr(yfinance, "Ticker", _boom)
    monkeypatch.setattr(ui, "_PREDICTIONS_DIR", _Boom())
    asyncio.run(call())
    _one_warning(caplog, where)


def test_sector_lookup_failures_warn_and_fall_back(monkeypatch, caplog):
    monkeypatch.setattr(ui, "_load_mt", _boom)
    monkeypatch.setattr(ui, "_PREDICTIONS_DIR", _Boom())
    assert ui._sector_for_ticker("MARUTI") == "automobile"
    lines = _warnings(caplog, "_sector_for_ticker")
    assert len(lines) == 2 and all("ValueError" in x and "for MARUTI" in x for x in lines)
    _no_secret(caplog)


def test_sector_lookup_with_no_predictions_folder_stays_quiet(monkeypatch, tmp_path, caplog):
    monkeypatch.setattr(ui, "_load_mt", lambda: [])
    monkeypatch.setattr(ui, "_PREDICTIONS_DIR", tmp_path / "none")
    assert ui._sector_for_ticker("MARUTI") == "automobile"
    _no_warning(caplog)


def test_rl_learning_warns_once_for_all_failed_stocks(monkeypatch, caplog):
    import core.config as cfg
    from core.intelligence.rl.stores import prediction_store
    monkeypatch.setattr(prediction_store, "PredictionStore", _boom)
    monkeypatch.setattr(ui, "_sector_for_ticker", lambda t: "automobile")
    monkeypatch.setattr(cfg, "settings", types.SimpleNamespace(SCHEDULER_TICKERS=["AAA", "BBB"]))
    assert ui._ctx_rl_learning() == ""
    assert "(2 failed)" in _one_warning(caplog, "_ctx_rl_learning")


def test_rl_learning_outer_failure_warns(monkeypatch, caplog):
    import core.config as cfg

    class _Bad:
        @property
        def SCHEDULER_TICKERS(self):
            raise ValueError(SECRET)

    monkeypatch.setattr(cfg, "settings", _Bad())
    assert ui._ctx_rl_learning() == ""
    _one_warning(caplog, "_ctx_rl_learning")


def test_session_state_failure_warns_and_assumes_open(monkeypatch, caplog):
    from core.intelligence.rl import nse_calendar
    monkeypatch.setattr(nse_calendar, "market_session", _boom)
    assert ui._session_state()["state"] == "OPEN"
    _one_warning(caplog, "_session_state")


def test_market_context_failure_warns_and_gives_the_date(monkeypatch, caplog):
    from core.intelligence.rl import nse_calendar
    monkeypatch.setattr(nse_calendar, "market_session", _boom)
    assert ui._nse_market_context().startswith("TODAY: ")
    _one_warning(caplog, "_nse_market_context")


@pytest.mark.parametrize("published", ["2 days ago", "yesterday", "soon"])
def test_a_published_date_that_is_no_date_stays_quiet(caplog, published):
    assert ui._result_age_label(published) == published[:10]
    _no_warning(caplog)


def test_an_unexpected_age_label_failure_warns(monkeypatch, caplog):
    class _Date:
        fromisoformat = staticmethod(lambda _s: (_ for _ in ()).throw(RuntimeError(SECRET)))

    monkeypatch.setattr(ui, "date", _Date)
    assert ui._result_age_label("2026-12-01") == "2026-12-01"
    _one_warning(caplog, "_result_age_label", "RuntimeError")


def test_macro_context_failures_warn_and_are_empty(monkeypatch, tmp_path, caplog):
    from datetime import date as day
    from services.background import macro_news_cache
    monkeypatch.setattr(macro_news_cache, "MacroNewsCache", _boom)
    feed = tmp_path / "data" / "macro_news" / f"{day.today().isoformat()}_macro_feed.json"
    feed.parent.mkdir(parents=True)
    feed.write_text("{}", encoding="utf-8")       # the function returns early without one
    monkeypatch.chdir(tmp_path)
    assert ui._get_macro_context_for_intent(sorted(ui._MACRO_CONTEXT_INTENTS)[0]) == ""
    _one_warning(caplog, "_get_macro_context_for_intent")


def test_macro_news_tool_failure_warns(monkeypatch, caplog):
    from services.background import macro_news_cache
    monkeypatch.setattr(macro_news_cache, "MacroNewsCache", _boom)

    monkeypatch.setattr("services.data.fetchers.news.search_serper_news", lambda *a, **k: [])
    out = asyncio.run(ui._chat_tool_get_macro_news())
    assert isinstance(out, str)
    _one_warning(caplog, "_chat_tool_get_macro_news")


def test_known_tickers_failure_warns_and_is_empty(monkeypatch, caplog):
    registry = importlib.import_module("backend.sectors.registry")
    class _Unreadable:
        def __iter__(self):
            raise ValueError(SECRET)

    monkeypatch.setattr(registry, "TICKER_SECTOR", _Unreadable())
    monkeypatch.delattr(ui._known_nse_tickers, "_cache", raising=False)
    try:
        assert ui._known_nse_tickers() == frozenset()
        _one_warning(caplog, "_known_nse_tickers")
    finally:
        if hasattr(ui._known_nse_tickers, "_cache"):
            del ui._known_nse_tickers._cache


def test_news_search_failures_warn_for_both_providers(monkeypatch, caplog):
    serper = importlib.import_module(ui_search_module("search_serper_news"))
    tavily = importlib.import_module(ui_search_module("search_tavily"))
    monkeypatch.setattr(serper, "search_serper_news", lambda *a, **k: [])
    monkeypatch.setattr(tavily, "search_tavily", _boom)
    monkeypatch.setattr(ui, "_rrf_fuse", _boom)
    out = asyncio.run(ui._chat_tool_search_news("rbi rate " + SECRET))
    assert out.startswith("No recent news found for: rbi rate")
    assert "ValueError" in _one_warning(caplog, "_chat_tool_search_news serper")
    assert "ValueError" in _one_warning(caplog, "_chat_tool_search_news tavily")


def ui_search_module(name: str) -> str:
    """The module `_chat_tool_search_news` imports `name` from."""
    import inspect
    import re
    source = inspect.getsource(ui._chat_tool_search_news)
    found = re.search(rf"from ([\w.]+) import [^\n]*\b{name}\b", source)
    assert found, name
    return found.group(1)


def test_rl_prediction_and_dossier_read_failures_warn(monkeypatch, caplog):
    monkeypatch.setattr(ui, "_PREDICTIONS_DIR", _Boom())
    assert asyncio.run(ui._chat_tool_rl_prediction("MARUTI")) == ""
    assert asyncio.run(ui._chat_tool_ticker_dossier("MARUTI")) == ""
    assert "for MARUTI" in _one_warning(caplog, "_chat_tool_rl_prediction")
    assert "for MARUTI" in _one_warning(caplog, "_chat_tool_ticker_dossier")


def test_rl_prediction_and_dossier_with_no_folder_stay_quiet(monkeypatch, tmp_path, caplog):
    monkeypatch.setattr(ui, "_PREDICTIONS_DIR", tmp_path / "none")
    assert asyncio.run(ui._chat_tool_rl_prediction("MARUTI")) == ""
    assert not asyncio.run(ui._chat_tool_ticker_dossier("MARUTI"))
    _no_warning(caplog)


def test_chat_model_settings_failure_warns_and_uses_the_built_in_models(monkeypatch, caplog):
    """The module-level fallback: import a second copy of the module with broken settings."""
    import importlib.util
    shared = importlib.import_module("backend.shared.config")

    class _Bad:
        def __getattr__(self, name):
            if name == "LLM_MODEL_FAST":
                raise ValueError(SECRET)
            return getattr(real, name)

    real = shared.settings
    monkeypatch.setattr(shared, "settings", _Bad())
    spec = importlib.util.spec_from_file_location(ui.__name__, ui.__file__)
    copy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(copy)
    assert copy._CHAT_MODEL.startswith("deepseek/")
    _one_warning(caplog, "chat model settings")


# ---- the chat stream, the sector list, adding a stock, the log stream ------------------------

def test_unreadable_tool_arguments_warn_once_a_round(monkeypatch, tmp_path, caplog):
    from services.data.stores import chat_session_store as css
    monkeypatch.setattr(css.settings, "CHAT_SESSIONS_DB_PATH",
                        str(tmp_path / "chat.db"), raising=False)
    css._reset_for_tests()
    seen_args = []

    async def completion(client, *, messages, **kwargs):
        if not any(m.get("role") == "tool" for m in messages):
            calls = [types.SimpleNamespace(
                id=f"c{i}", function=types.SimpleNamespace(name="get_x", arguments="{" + SECRET))
                for i in range(2)]
            msg = types.SimpleNamespace(content="", tool_calls=calls)
        else:
            msg = types.SimpleNamespace(content="done", tool_calls=None)
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)], usage=None)

    async def tool(name, args, cache=None, **kwargs):
        seen_args.append(args)
        return "ok"

    monkeypatch.setattr(ui, "_chat_completion", completion)
    monkeypatch.setattr(ui, "_execute_chat_tool", tool)
    monkeypatch.setattr(ui, "_build_chat_context", lambda m, **kw: "ctx")
    monkeypatch.setattr(ui, "check_chat_quota", lambda user: None)
    monkeypatch.setattr("services.clients.llm_client.get_async_llm_client", lambda: object())

    async def run():
        resp = await ui.chat_stream({"message": "hello", "session_id": "s-1"},
                                    user={"user_id": "primary", "role": "owner"})
        return [c async for c in resp.body_iterator]

    try:
        chunks = "".join(asyncio.run(run()))
    finally:
        css._reset_for_tests()
    assert seen_args == [{}, {}] and "done" in chunks
    assert "(2 failed)" in _one_warning(caplog, "chat_stream", "JSONDecodeError")


def test_sector_list_failure_warns_and_uses_the_built_in_list(monkeypatch, caplog):
    registry = importlib.import_module("backend.sectors.registry")
    monkeypatch.setattr(registry.SectorRegistry, "enabled_sectors", _boom)
    assert ui._get_valid_sectors() == ["automobile", "banking_bfsi", "it_sector", "renewable_energy"]
    _one_warning(caplog, "_get_valid_sectors")


def test_add_ticker_sector_failure_warns_and_assumes_automobile(monkeypatch, caplog):
    registry = importlib.import_module("backend.sectors.registry")
    saved = []
    monkeypatch.setattr(registry.SectorRegistry, "resolve", _boom)
    monkeypatch.setattr(ui, "_get_valid_sectors", lambda: ["automobile"])
    monkeypatch.setattr(ui, "_load_mt", lambda: [])
    monkeypatch.setattr(ui, "_save_mt", lambda rows: saved.append(rows), raising=False)
    import yfinance
    monkeypatch.setattr(yfinance, "Ticker", lambda s: types.SimpleNamespace(
        fast_info=types.SimpleNamespace(last_price=10.0)))
    started = []

    async def no_pipeline(*a, **k):
        started.append(a)

    monkeypatch.setattr(ui, "_generate_envelope_for_new_ticker", no_pipeline)
    body = types.SimpleNamespace(sector="", name="Maruti", enabled=True)
    out = asyncio.run(ui.add_managed_ticker("MARUTI", body, _owner={}))
    assert [t["sector"] for t in saved[0]] == ["automobile"] and out
    assert len(started) == 1
    assert "for MARUTI" in _one_warning(caplog, "add_managed_ticker")
    caplog.clear()
    asyncio.run(ui.add_managed_ticker(SECRET, body, _owner={}))
    _one_warning(caplog, "add_managed_ticker")


def test_log_stream_warns_once_however_many_entries_fail(monkeypatch, caplog):
    """The warning itself reaches the stream, so a warning per entry could feed itself."""
    from services.api import log_buffer

    class _Queue:
        def get(self, *_a):
            return {"no-level": SECRET}

    monkeypatch.setattr(log_buffer, "subscribe", lambda: _Queue())
    monkeypatch.setattr(log_buffer, "unsubscribe", lambda q: None)
    monkeypatch.setattr(log_buffer, "snapshot", lambda **kw: [])

    async def run():
        resp = await ui.stream_logs(level="INFO", _owner={})
        stream = resp.body_iterator
        chunks = [await stream.__anext__() for _ in range(5)]
        await stream.aclose()
        return chunks

    assert asyncio.run(run()) == [": keepalive\n\n"] * 5
    _one_warning(caplog, "stream_logs", "KeyError")


def test_log_stream_with_nothing_to_send_stays_quiet(monkeypatch, caplog):
    from services.api import log_buffer

    class _Queue:
        def get(self, *_a):
            raise queue.Empty

    monkeypatch.setattr(log_buffer, "subscribe", lambda: _Queue())
    monkeypatch.setattr(log_buffer, "unsubscribe", lambda q: None)
    monkeypatch.setattr(log_buffer, "snapshot", lambda **kw: [])

    async def run():
        resp = await ui.stream_logs(level="INFO", _owner={})
        stream = resp.body_iterator
        chunk = await stream.__anext__()
        await stream.aclose()
        return chunk

    assert asyncio.run(run()) == ": keepalive\n\n"
    _no_warning(caplog)
