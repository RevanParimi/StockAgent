"""SA-040: per-source fetch health, and new kinds of warning.

Replays the card's incidents against the real call sites, with the outside
transport replaced: the 23 Sep bid-ladder failure, SMTP's [Errno 101], and the
routine noise that must never read as new.
"""
from __future__ import annotations

import ast
import logging
import os
import smtplib
import sqlite3
import subprocess
import sys
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest
import requests

from core.config import settings
from services.data.stores import log_store, source_health

ROOT = Path(__file__).resolve().parents[2]
LONG_AGO = datetime(2000, 1, 1, tzinfo=timezone.utc)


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


@contextmanager
def archived(name: str):
    """The archive handler on one logger, as configure_logging attaches it."""
    handler = log_store.SQLiteLogHandler(level=logging.WARNING)
    target = logging.getLogger(name)
    propagated, target.propagate = target.propagate, False   # not the root's archive too
    target.addHandler(handler)
    try:
        yield target
    finally:
        target.removeHandler(handler)
        target.propagate = propagated


def _counts(source: str) -> tuple[int, int]:
    rows = [r for r in source_health.source_health(2) if r["source"] == source]
    return sum(r["ok"] for r in rows), sum(r["fail"] for r in rows)


def _old_log(path: Path, logger: str, message: str, days_ago: float) -> None:
    log_store._get_conn()                      # creates the tables
    ts = (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat()
    with sqlite3.connect(str(path)) as conn:
        conn.execute("INSERT INTO app_logs (ts, level, logger, message) VALUES (?, 'WARNING', ?, ?)",
                     (ts, logger, message))


# --- the 23 Sep replay ------------------------------------------------------

def test_the_23_sep_ladder_failures_are_ten_failures_and_one_new_signature(db, monkeypatch):
    from services.data.fetchers import ipo_bids

    @contextmanager
    def broken_session():
        class Nse:
            def _req(self, *a, **k):
                raise AttributeError("'NSE' object has no attribute '_req'")
        yield Nse()

    monkeypatch.setattr(ipo_bids, "nse_session", broken_session)
    with archived(ipo_bids.__name__):
        for symbol in ["ELEVATE", "ARMEE", "SWASTIKAIN", "ADROITIND", "KMEW"] * 2:
            assert ipo_bids.fetch_bid_ladder(symbol) is None

    assert _counts("nse.bid_ladder") == (0, 10)
    (row,) = source_health.source_health(1)
    assert row["last_error_type"] == "AttributeError" and row["last_ok_at"] is None
    (new,) = source_health.new_signatures(LONG_AGO)
    assert new["count"] == 10
    assert new["logger"] == ipo_bids.__name__
    assert "'NSE' object has no attribute '_req'" in new["sig"]
    assert "ELEVATE" not in new["sig"] and "KMEW" not in new["sig"]


def test_a_carried_forward_ladder_is_not_a_success(db, monkeypatch):
    from services.data.fetchers import ipo, ipo_bids

    @contextmanager
    def dead_session():
        raise ConnectionError("down")
        yield

    monkeypatch.setattr(ipo_bids, "nse_session", dead_session)
    monkeypatch.setattr(settings, "IPO_BID_LADDER_ENABLED", True, raising=False)
    today = date.today()
    rows = [{"symbol": "ABC", "open_date": today.isoformat(), "close_date": today.isoformat(),
             "status": "Active", "bucket": "current"}]
    previous = {"ABC": {"symbol": "ABC", "bid_ladder": {"combined": {"total": 3.0}},
                        "total_x": 3.0, "qib_x": 2.0}}
    monkeypatch.setattr("core.ipo.calendar.issue_state", lambda rec, on: "open")
    counts = ipo._enrich_open_issues(rows, today, previous=previous)

    assert counts["attempted"] == 1 and counts["fetched"] == 0
    assert _counts("nse.bid_ladder") == (0, 1)


def test_a_cached_search_makes_no_call_and_counts_nothing(db, monkeypatch, tmp_path):
    from services.clients import tavily_fetcher

    class Answer:
        def raise_for_status(self): pass
        def json(self): return {"results": [{"title": "t", "content": "c", "url": "u"}]}

    monkeypatch.setattr(settings, "TAVILY_API_KEY", "test-key", raising=False)
    monkeypatch.setattr(tavily_fetcher, "_TAVILY_CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(tavily_fetcher, "record_call", lambda *a, **k: None)
    monkeypatch.setattr(tavily_fetcher.requests, "post", lambda *a, **k: Answer())
    tavily_fetcher.fetch_tavily_result(["one query"])
    tavily_fetcher.fetch_tavily_result(["one query"])          # served from the cache

    assert _counts("tavily") == (1, 0)


# --- SMTP -------------------------------------------------------------------

def _send_smtp(monkeypatch, outcome):
    from core.delivery import channels

    class Relay:
        def __init__(self, *a, **k):
            if outcome is not None:
                raise outcome
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self): pass
        def login(self, *a): pass
        def sendmail(self, *a): pass

    monkeypatch.setattr(smtplib, "SMTP", Relay)
    return channels._send_via_smtp("s", "b", None, None, "someone@example.com")


def test_errno_101_on_every_send_reads_zero_of_n(db, monkeypatch):
    for _ in range(4):
        assert not _send_smtp(monkeypatch, OSError(101, "Network is unreachable")).accepted_count

    assert _counts("smtp") == (0, 4)


def test_one_timeout_then_a_success_reads_one_of_two(db, monkeypatch):
    _send_smtp(monkeypatch, TimeoutError("timed out"))
    assert _send_smtp(monkeypatch, None).accepted_count == 1

    assert _counts("smtp") == (1, 1)
    (row,) = source_health.source_health(1)
    assert row["last_error_type"] == "TimeoutError"      # a success does not erase it
    assert row["last_ok_at"] > row["last_fail_at"]


# --- the other call sites ---------------------------------------------------

def test_a_refused_search_counts_as_a_failure_with_its_status(db, monkeypatch):
    from services.data.fetchers import news

    response = requests.Response()
    response.status_code = 429

    monkeypatch.setattr(settings, "NEWSAPI_KEY", "test-key", raising=False)
    monkeypatch.setattr(news.requests, "get", lambda *a, **k: response)

    assert news.search_newsapi("q") == []
    (row,) = source_health.source_health(1)
    assert (row["source"], row["ok"], row["fail"], row["last_error_type"]) == (
        "newsapi", 0, 1, "http_429")


def test_a_model_call_counts_for_openrouter_and_passes_through_unchanged(db):
    from services.clients import llm_failures

    boom = ConnectionError("refused")

    def fails(**kwargs):
        raise boom

    with pytest.raises(ConnectionError) as caught:
        llm_failures.observe_sync(fails)(model="m")
    assert caught.value is boom
    answer = type("R", (), {"choices": [type("C", (), {"finish_reason": "stop"})()]})()
    assert llm_failures.observe_sync(lambda **k: answer)(model="m") is answer

    assert _counts("openrouter") == (1, 1)


def test_a_download_is_passed_through_and_an_empty_table_is_a_failure(db):
    full = pd.DataFrame({"Close": [1.0]})

    assert source_health.observed_download(lambda s, **k: full, "X.NS") is full
    assert source_health.observed_download(lambda s, **k: pd.DataFrame(), "X.NS").empty
    with pytest.raises(TimeoutError):
        source_health.observed_download(lambda s: (_ for _ in ()).throw(TimeoutError()), "X.NS")

    assert _counts("yfinance") == (1, 2)


# --- the helper's contract --------------------------------------------------

def test_an_unknown_source_is_logged_once_and_not_stored(db, caplog, monkeypatch):
    monkeypatch.setattr(source_health, "_unknown_logged", set())
    with caplog.at_level(logging.WARNING, logger=source_health.__name__):
        source_health.record_source_result("bloomberg", True)
        source_health.record_source_result("bloomberg", False, "X")

    assert len([r for r in caplog.records if "bloomberg" in r.getMessage()]) == 1
    assert source_health.source_health(1) == []


def test_a_message_is_never_stored_as_an_error_type(db):
    source_health.record_source_result("smtp", False, "denied for bob@example.com key=sk-123456789")

    assert source_health.source_health(1)[0]["last_error_type"] == "other"


def test_switched_off_records_nothing(db, monkeypatch):
    monkeypatch.setattr(settings, "SOURCE_HEALTH_ENABLED", False)
    monkeypatch.setattr(log_store.settings, "SOURCE_HEALTH_ENABLED", False)
    source_health.record_source_result("smtp", True)
    with archived("services.test_sa040") as log:
        log.warning("something failed")

    assert source_health.source_health(1) == []
    assert source_health.new_signatures(LONG_AGO) == []


def test_switched_off_a_read_writes_nothing_either(db, monkeypatch):
    """The rollback line: reading the new signatures must not load the history."""
    _old_log(db, "services.test_sa040", "something failed", days_ago=2)
    monkeypatch.setattr(settings, "SOURCE_HEALTH_ENABLED", False)

    assert source_health.new_signatures(LONG_AGO) == []

    with sqlite3.connect(str(db)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM error_signatures").fetchone() == (0,)


def test_an_unwritable_ledger_leaves_the_fetch_result_unchanged(tmp_path, monkeypatch):
    from services.data.fetchers import news

    class Answer:
        def raise_for_status(self): pass
        def json(self): return {"articles": [{"title": "t", "source": {"name": "n"}}]}

    blocker = tmp_path / "a-file"
    blocker.write_text("x")
    monkeypatch.setattr(log_store.settings, "TELEMETRY_DB_PATH", str(blocker / "t.db"), raising=False)
    monkeypatch.setattr(log_store, "_conn", None)
    monkeypatch.setattr(settings, "NEWSAPI_KEY", "test-key", raising=False)
    monkeypatch.setattr(news.requests, "get", lambda *a, **k: Answer())
    with archived(news.__name__) as log:
        assert [a["title"] for a in news.search_newsapi("q")] == ["t"]
        log.warning("still logs without a ledger")

    assert source_health.source_health(1) == []
    assert source_health.new_signatures(LONG_AGO) == []


def test_two_processes_counting_at_once_lose_nothing(db):
    log_store._get_conn()
    script = (
        "import sys\n"
        "from services.data.stores import log_store, source_health\n"
        "log_store.settings.TELEMETRY_DB_PATH = sys.argv[1]\n"
        "for i in range(150):\n"
        "    source_health.record_source_result('serper', i % 3 != 0, 'Timeout')\n")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(ROOT), str(ROOT / "src")])}
    workers = [subprocess.Popen([sys.executable, "-c", script, str(db)], cwd=ROOT, env=env)
               for _ in range(2)]

    assert [w.wait(timeout=120) for w in workers] == [0, 0]
    assert _counts("serper") == (200, 100)


# --- known noise and the first run ------------------------------------------

def test_the_first_run_knows_the_last_30_days_and_nothing_older(db):
    name = "services.test_sa040"
    _old_log(db, name, "price table empty for INFY, retrying 2", days_ago=5)
    _old_log(db, name, "price table empty for TCS, retrying 3", days_ago=2)
    _old_log(db, name, "the disk is full", days_ago=45)

    with archived(name) as log:
        log.warning("price table empty for %s, retrying %d", "WIPRO", 1)   # the quiet twin
        log.warning("the disk is full")                                    # not seen in 30 days

    (new,) = source_health.new_signatures(LONG_AGO)
    assert new["sig"] == "the disk is full"
    known = log_store._get_conn().execute(
        "SELECT count, seeded, first_seen FROM error_signatures WHERE sig LIKE 'price%'").fetchall()
    assert len(known) == 1
    count, seeded, first_seen = known[0]
    assert (count, seeded) == (3, 1)
    assert first_seen < (datetime.now(timezone.utc) - timedelta(days=4)).isoformat()


def test_the_record_in_hand_does_not_seed_itself(db):
    with archived("services.test_sa040") as log:
        log.warning("first thing ever to go wrong")
        log.warning("first thing ever to go wrong")

    (new,) = source_health.new_signatures(LONG_AGO)
    assert new["count"] == 2


def test_new_means_first_seen_since_then(db):
    with archived("services.test_sa040") as log:
        log.warning("an early failure")
        middle = datetime.now(timezone.utc)
        log.warning("a later failure")
        log.warning("an early failure")

    assert [s["sig"] for s in source_health.new_signatures(middle)] == ["a later failure"]


def test_the_two_indices_yahoo_never_serves_are_never_new_but_the_nifty_is(db):
    line = "$%s: possibly delisted; no price data found  (period=5d)"
    with archived("yfinance") as log:
        log.error(line, "^CNXAUTO")
        log.error(line, "^CNXENERGY")
        log.error(line, "^NSEI")

    (new,) = source_health.new_signatures(LONG_AGO)
    assert "^NSEI" in new["sig"]


def test_only_the_listed_loggers_and_warnings_make_signatures(db):
    with archived("some.library") as other, archived("services.test_sa040") as ours:
        other.warning("not ours")
        ours.info("not a warning")

    assert source_health.new_signatures(LONG_AGO) == []


def test_the_exception_type_is_kept_with_the_signature(db):
    with archived("services.test_sa040") as log:
        try:
            {}["close"]
        except KeyError:
            log.exception("reading the bar failed")

    (new,) = source_health.new_signatures(LONG_AGO)
    assert new["error_type"] == "KeyError" and "'close'" in new["sig"]


# --- normalisation, both ways -----------------------------------------------

@pytest.mark.parametrize("a, b", [
    ("fetch failed for ELEVATE (non-fatal): HTTP 503", "fetch failed for ARMEE (non-fatal): HTTP 503"),
    ("synced 12 of 40 rows on 2026-09-23 at 17:45:02", "synced 3 of 41 rows on 2026-10-01 at 06:05:59"),
    ("no close for MARUTI.NS", "no close for TATASTEEL.NS"),
    ("GET https://api.x.com/v1/a?id=1 failed", "GET https://api.x.com/v2/b?id=999 failed"),
])
def test_one_failure_across_symbols_and_numbers_is_one_signature(a, b):
    assert source_health.signature_of(a) == source_health.signature_of(b)


@pytest.mark.parametrize("a, b", [
    ("'NSE' object has no attribute '_req'", "'NSE' object has no attribute 'download'"),
    ("'NSE' object has no attribute '_req'", "'NoneType' object has no attribute '_req'"),
    ("fetch failed: KeyError: 'close'", "fetch failed: KeyError: 'volume'"),
    ("send failed: HTTP 401", "send failed: HTTP 429"),
    ("send failed: [Errno 101] Network is unreachable", "send failed: [Errno 111] Connection refused"),
    ("no data for ^CNXAUTO", "no data for ^NSEI"),
    ("GET https://api.tavily.com/search failed", "GET https://google.serper.dev/news failed"),
    ("No module named 'pandas'", "No module named 'numpy'"),
])
def test_two_different_failures_stay_two_signatures(a, b):
    assert source_health.signature_of(a) != source_health.signature_of(b)


@pytest.mark.parametrize("secret, message", [
    ("bob@example.com", "could not send to bob@example.com"),
    ("bob%40example.com", "bad query email=bob%40example.com"),
    ("example.com/reset", "link https://bob:hunter2@host.in/example.com/reset?t=abc failed"),
    ("hunter2", "link https://bob:hunter2@host.in/x failed"),
    ("abc.def.ghi", "401 with Authorization: Bearer abc.def.ghi"),
    ("sk-or-v1-9f8e7d6c5b4a", "rejected key sk-or-v1-9f8e7d6c5b4a3210ffee"),
    ("u_3f9a12c0", "no push subscription for u_3f9a12c0"),
    ("ravikumar", "no push subscription for user 'ravikumar'"),
    ("ravikumar", "brief failed for user ravikumar: timeout"),
    ("ravikumar", "brief failed user_id=ravikumar"),
    ("_ravi_9", "account '_ravi_9' not found"),
])
def test_no_signature_holds_an_address_url_token_or_user_id(db, secret, message):
    with archived("services.test_sa040") as log:
        log.warning(message)

    (new,) = source_health.new_signatures(LONG_AGO)
    assert secret not in new["sig"], new["sig"]


# --- the inventory ----------------------------------------------------------

def _recorded_sources() -> set[str]:
    """Every source some product file records, read from the code itself."""
    found: set[str] = set()
    for folder in ("core", "services", "src"):
        for path in (ROOT / folder).rglob("*.py"):
            if path.name == "source_health.py":
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
                if not isinstance(node, ast.Call):
                    continue
                name = getattr(node.func, "id", getattr(node.func, "attr", None))
                if name == "observed_download":
                    found.add("yfinance")
                elif name == "_record_health":
                    found.add("openrouter")
                elif (name == "record_source_result" and node.args
                      and isinstance(node.args[0], ast.Constant)):
                    found.add(node.args[0].value)
    return found


def test_every_listed_source_has_a_call_site_and_every_call_site_is_listed():
    assert _recorded_sources() == set(settings.SOURCE_HEALTH_SOURCES)
    assert len(settings.SOURCE_HEALTH_SOURCES) == 11


# --- found by the Opus check of this story ----------------------------------

# What `yf.download` itself logs (yfinance 1.3), not `Ticker.history`'s line.
_DOWNLOAD_LINE = "['%s']: YFPricesMissingError('possibly delisted; no price data found  (period=5d)')"


def test_yf_downloads_own_line_for_the_nifty_is_not_hidden_in_the_index_noise(db):
    with archived("yfinance") as log:
        log.error(_DOWNLOAD_LINE, "^CNXAUTO")
        log.error(_DOWNLOAD_LINE, "^CNXENERGY")
        log.error(_DOWNLOAD_LINE, "^NSEI")

    (new,) = source_health.new_signatures(LONG_AGO)
    assert "^NSEI" in new["sig"]


def test_a_line_naming_the_nifty_beside_a_noisy_index_is_still_new(db):
    with archived("yfinance") as log:
        log.error("['^CNXAUTO', '^NSEI']: YFPricesMissingError('possibly delisted')")

    assert len(source_health.new_signatures(LONG_AGO)) == 1


_REFUSED = ("[delivery] resend request failed: ConnectionError: HTTPSConnectionPool(host='api.resend.com', "
            "port=443): Max retries exceeded with url: /emails (Caused by NewConnectionError("
            "'<urllib3.connection.HTTPSConnection object at 0x7f1a>: Failed to establish a new "
            "connection: %s'))")


@pytest.mark.parametrize("a, b", [
    (_REFUSED % "[Errno 101] Network is unreachable", _REFUSED % "[Errno 111] Connection refused"),
    (_REFUSED % "[Errno -2] Name or service not known", _REFUSED % "[Errno -3] Temporary failure"),
    ("SSLError('x [SSL: CERTIFICATE_VERIFY_FAILED] y')", "SSLError('x [SSL: WRONG_VERSION_NUMBER] y')"),
    # the way this codebase logs a KeyError: "%s" of the exception
    ("[fetcher] reading the bar failed: 'Close'", "[fetcher] reading the bar failed: 'Adj Close'"),
])
def test_a_cause_inside_quotes_still_tells_two_failures_apart(a, b):
    assert source_health.signature_of(a) != source_health.signature_of(b)


@pytest.mark.parametrize("a, b", [
    ("Max retries exceeded with url: /v2/everything?q=Tata+Motors+results&page=1",
     "Max retries exceeded with url: /v2/everything?q=Wipro+orders&page=1"),
    ("lookup failed: KeyError: 'RELIANCE.NS'", "lookup failed: KeyError: 'SWASTIKAIN'"),
    ("lookup failed: 'RELIANCE'", "lookup failed: 'SWASTIKAIN'"),
])
def test_a_query_or_a_symbol_does_not_make_its_own_signature(a, b):
    assert source_health.signature_of(a) == source_health.signature_of(b)


@pytest.mark.parametrize("secret, message", [
    ("ravikumar", "login failed username=ravikumar"),
    ("u_abcdefab", "no push subscription for u_abcdefab"),
    ("u_abcdefab", "lookup failed: KeyError: 'u_abcdefab'"),
])
def test_a_user_name_or_a_letters_only_user_id_is_masked(secret, message):
    assert secret not in source_health.signature_of(message)


def test_logging_a_warning_never_reads_the_log_history(db):
    """The first-run load reads a month of rows: seconds, on a big table. A
    reader pays that, never a log call."""
    _old_log(db, "services.test_sa040", "an old failure", days_ago=3)
    statements: list[str] = []
    log_store._get_conn().set_trace_callback(statements.append)
    with archived("services.test_sa040") as log:
        log.warning("an old failure")
    log_store._get_conn().set_trace_callback(None)

    assert not [s for s in statements if "FROM app_logs" in s]
    assert source_health.new_signatures(LONG_AGO) == []        # and it is still known


def test_the_history_is_loaded_once_however_often_it_is_read(db):
    for _ in range(3):
        _old_log(db, "services.test_sa040", "an old failure", days_ago=3)
    with archived("services.test_sa040") as log:
        log.warning("an old failure")
    source_health.new_signatures(LONG_AGO)
    _old_log(db, "services.test_sa040", "written after the load", days_ago=0)
    source_health.new_signatures(LONG_AGO)

    rows = log_store._get_conn().execute(
        "SELECT sig, count FROM error_signatures WHERE logger != ''").fetchall()
    assert rows == [("an old failure", 4)]


def test_an_empty_ladder_answer_is_not_a_success(db, monkeypatch):
    from services.data.fetchers import ipo_bids

    @contextmanager
    def empty_session():
        class Nse:
            def _req(self, *a, **k):
                return type("R", (), {"json": lambda self: {}})()
        yield Nse()

    monkeypatch.setattr(ipo_bids, "nse_session", empty_session)

    assert ipo_bids.fetch_bid_ladder("ABC")["symbol"] == "ABC"     # the caller gets what it got
    assert _counts("nse.bid_ladder") == (0, 1)


def test_the_daily_price_history_calls_count_for_yfinance(db, monkeypatch):
    import yfinance
    from core.intelligence.regime.detector import RegimeDetector
    from services.data.fetchers import macro

    class Ticker:
        def __init__(self, symbol): pass
        def history(self, **kwargs): return pd.DataFrame()

    monkeypatch.setattr(yfinance, "Ticker", Ticker)
    assert macro._yahoo_daily_bars("^NSEI").empty                   # the brief's overnight bars
    assert RegimeDetector._closes(None, "^NSEI", "1mo", date.today()) is None   # the daily review

    assert _counts("yfinance") == (0, 2)


# --- the other sources, by behaviour ----------------------------------------

def test_resend_counts_an_acceptance_and_a_refusal(db, monkeypatch):
    from core.delivery import channels

    class Answer:
        def __init__(self, code): self.status_code, self.text, self.headers = code, "", {}
        def json(self): return {"id": "m1"}

    monkeypatch.setattr(settings, "RESEND_API_KEY", "test-key", raising=False)
    for code in (200, 403):
        monkeypatch.setattr(requests, "post", lambda *a, c=code, **k: Answer(c))
        channels._send_via_resend("s", "b", None, None, "someone@example.com", None)

    assert _counts("resend") == (1, 1)
    assert source_health.source_health(1)[0]["last_error_type"] == "http_403"


@pytest.mark.parametrize("code, expected", [(None, (1, 0)), (410, (0, 0)), (503, (0, 1))])
def test_web_push_counts_the_service_not_a_dead_subscription(db, monkeypatch, code, expected):
    from core.delivery import channels

    def push(**kwargs):
        if code is not None:
            exc = Exception("push refused")
            exc.response = type("R", (), {"status_code": code, "headers": {}})()
            raise exc

    class Store:
        def list(self, *a, **k): return [{"endpoint": "e"}]
        subscriptions = get = all = list
        def remove(self, *a, **k): pass

    monkeypatch.setattr(channels, "webpush", push, raising=False)
    monkeypatch.setattr("pywebpush.webpush", push, raising=False)
    monkeypatch.setattr(settings, "DELIVERY_PUSH_ENABLED", True, raising=False)
    monkeypatch.setattr(settings, "VAPID_PRIVATE_KEY", "k", raising=False)
    monkeypatch.setattr(settings, "VAPID_PUBLIC_KEY", "k", raising=False)
    channels.send_push("t", "b", store=Store())

    assert _counts("webpush") == expected


def test_a_serper_search_counts_both_ways(db, monkeypatch):
    from services.data.fetchers import news

    class Answer:
        def raise_for_status(self): pass
        def json(self): return {"news": []}

    monkeypatch.setattr(news, "record_call", lambda *a, **k: None)
    monkeypatch.setattr(news.requests, "post", lambda *a, **k: Answer())
    assert news.search_serper_news_status("q", api_key="k") == ([], "empty")

    def down(*a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(news.requests, "post", down)
    assert news.search_serper_news_status("q", api_key="k") == ([], "error")

    assert _counts("serper") == (1, 1)


def test_a_failed_ipo_list_read_counts_and_the_stale_cache_does_not(db, monkeypatch, tmp_path):
    from services.data.fetchers import ipo

    def down():
        raise ConnectionError("NSE down")

    monkeypatch.setattr(ipo, "_make_nse_client", down)
    result = ipo.refresh_ipo_cache(cache_path=str(tmp_path / "ipo.json"),
                                   signals_dir=str(tmp_path / "signals"))

    assert result["degraded"] is True
    assert _counts("nse.calendar") == (0, 1)
