"""FIX-037 — a failed NSE close is asked again, not remembered for the day.

The card's example: MARUTI, 5 shares bought at ₹13,084 (a ₹65,420 position).
On the review day Yahoo answers ₹131 (another company's price) and NSE's
official close is ₹13,000. NSE's one call during the 16:30 review fails.

  before FIX-037  the failure was kept for the day, so the portfolio run (the
                  same process, minutes later) priced MARUTI at Yahoo's ₹131:
                  -99.0% against the cost, the stop fired and 5 shares were
                  sold for ₹655.
  after           the portfolio run asks NSE again, gets ₹13,000 (-0.64%, no
                  stop) and holds.

With NSE down all day nothing changes: Yahoo's ₹131 is used, as before, and
the sale is booked; the advice row now says the close was Yahoo's alone.

The bound, from the card and the receipt, not from the code: an NSE that does
not answer is asked at most 2 times a day for each ticker and date. Every
expected number here is worked by hand from these figures.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd
import pytest

import core.intelligence.rl.workflows.daily_review as dr
import core.portfolio.pricing as pricing
import tests.unit.test_deploy_idle_cash_sa049 as story
from core.config import settings
from services.data.fetchers import close_verifier
from tests.unit.test_deploy_idle_cash_sa049 import _pinned  # noqa: F401  (autouse)

D = story.D                       # Monday 13 Jul 2026, the review session
YAHOO, NSE_CLOSE = 131.0, 13_000.0
ASKS_PER_DAY = 2                  # the bound the card asked to be named


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    close_verifier._NSE_CLOSE_CACHE.clear()
    monkeypatch.setattr(close_verifier.settings, "CLOSE_VERIFY_ENABLED", True, raising=False)
    monkeypatch.setattr(close_verifier.settings, "CLOSE_VERIFY_TOLERANCE_PCT", 1.0,
                        raising=False)
    yield
    close_verifier._NSE_CLOSE_CACHE.clear()


def _nse_module(outcomes: list, asked: list, gate: threading.Event | None = None):
    """The `nse` package, faked. Ask n (counted at the history call) takes
    outcomes[n]; the last outcome repeats. An exception is raised (a timeout, a
    403); a dict {session: close} is NSE's answer, one row per session."""
    class NSE:
        def __init__(self, download_folder=None):
            self.dir = None

        def fetch_equity_historical_data(self, symbol, from_date=None, to_date=None):
            asked.append((symbol, to_date))
            outcome = outcomes[min(len(asked), len(outcomes)) - 1]
            if gate is not None:
                gate.wait(5)
            if isinstance(outcome, Exception):
                raise outcome
            return [{"mtimestamp": d.strftime("%d-%b-%Y"), "chClosingPrice": c}
                    for d, c in sorted(outcome.items())]

        def exit(self):
            pass
    return SimpleNamespace(NSE=NSE)


def _yahoo(close: float, on: date = D) -> pd.DataFrame:
    """yf.download's shape for one session: columns (Price, Ticker)."""
    cols = pd.MultiIndex.from_tuples([("Close", "MARUTI.NS"), ("Open", "MARUTI.NS")],
                                     names=["Price", "Ticker"])
    return pd.DataFrame([[close, close]], index=pd.DatetimeIndex([pd.Timestamp(on)]),
                        columns=cols)


@pytest.fixture
def world(monkeypatch):
    """Yahoo answers ₹131 for MARUTI on D; NSE follows `world.outcomes`."""
    w = SimpleNamespace(outcomes=[], asked=[])
    monkeypatch.setattr("yfinance.download", lambda *a, **k: _yahoo(YAHOO))
    monkeypatch.setattr(dr, "get_price_history", lambda *a, **k: pd.DataFrame())
    monkeypatch.setattr(pricing, "is_trading_day", lambda d: True)
    monkeypatch.setitem(__import__("sys").modules, "nse", _nse_module(w.outcomes, w.asked))
    return w


# ---------------------------------------------------------------------------
# The card's example, through the real portfolio run
# ---------------------------------------------------------------------------

def _portfolio(tmp_path, monkeypatch, gate_mode):
    import core.portfolio.pipeline as pipeline
    monkeypatch.setattr(settings, "AUTOPILOT_DEPLOY_IDLE_CASH", False)
    monkeypatch.setattr(settings, "DECISION_GATE_MODE", gate_mode)
    store, _ = story._pipeline_world(
        tmp_path, monkeypatch, [story._h("MARUTI", 5, 13_084.0, "automobile")],
        934_580.0, [], {"MARUTI": NSE_CLOSE})
    # The run prices its holdings through the real fetch, as in production.
    monkeypatch.setattr(pipeline, "session_close", pricing.session_close)
    return pipeline, store


# The data gate checks the close's date and identity, which a wrong price dated
# the right day passes: in either mode nothing else on the sale path stops it.
GATE_MODES = pytest.mark.parametrize("gate_mode", ["record", "enforce"])


@GATE_MODES
def test_nse_fails_the_reviews_ask_then_answers_the_portfolio_run(world, tmp_path,
                                                                   monkeypatch, gate_mode):
    world.outcomes[:] = [TimeoutError("NSE read timed out"), {D: NSE_CLOSE}]
    pipeline, store = _portfolio(tmp_path, monkeypatch, gate_mode)

    review = dr._fetch_session_close("MARUTI", D)          # the 16:30 review's ask
    assert review == dr.SessionClose(YAHOO, D, "yfinance")

    pipeline.run_post_review_pipeline(D)
    advice = [a for a in store.load_advice() if a.symbol == "MARUTI"]
    assert [(a.close, a.close_source, a.verdict) for a in advice] == [
        (NSE_CLOSE, "nse", "HOLD")]
    assert advice[0].unrealised_pnl_pct == -0.64           # 13,000 / 13,084 - 1
    assert [t for t in store.load_transactions() if t.side == "SELL"] == []
    assert [(h.symbol, h.adj_qty) for h in store.load().holdings] == [("MARUTI", 5.0)]
    assert len(world.asked) == 2                           # the review's, the run's


@GATE_MODES
def test_with_nse_down_all_day_the_sale_is_what_it_is_today(world, tmp_path, monkeypatch,
                                                           gate_mode):
    world.outcomes[:] = [ConnectionError("403 Forbidden")]
    pipeline, store = _portfolio(tmp_path, monkeypatch, gate_mode)

    assert dr._fetch_session_close("MARUTI", D) == dr.SessionClose(YAHOO, D, "yfinance")
    pipeline.run_post_review_pipeline(D)

    advice = [a for a in store.load_advice() if a.symbol == "MARUTI"]
    assert [(a.close, a.close_source, a.verdict) for a in advice] == [
        (YAHOO, "yfinance", "EXIT")]
    assert "stop_breach" in advice[0].triggers
    sells = [(t.symbol, t.qty, t.price, t.value)
             for t in store.load_transactions() if t.side == "SELL"]
    assert sells == [("MARUTI", 5.0, YAHOO, 655.0)]        # 5 x 131
    assert len(world.asked) == ASKS_PER_DAY


# ---------------------------------------------------------------------------
# The fetch: asked again after a failure, within the bound
# ---------------------------------------------------------------------------

def test_an_answer_after_a_failure_is_kept_for_the_rest_of_the_day(world):
    world.outcomes[:] = [TimeoutError("timed out"), {D: NSE_CLOSE}]
    got = [close_verifier.cross_check_close("MARUTI", YAHOO, D) for _ in range(5)]
    assert got == [(YAHOO, "yfinance")] + [(NSE_CLOSE, "nse")] * 4
    assert len(world.asked) == 2


def test_a_long_outage_asks_at_most_twice_for_each_ticker_and_date(world):
    world.outcomes[:] = [ConnectionError("refused")]
    for _ in range(6):
        assert close_verifier.cross_check_close("MARUTI", YAHOO, D) == (YAHOO, "yfinance")
    assert world.asked == [("MARUTI", D)] * ASKS_PER_DAY
    # Another session and "the latest" are other questions, each with its own two.
    for _ in range(4):
        close_verifier.cross_check_close("MARUTI", YAHOO, D - timedelta(days=3))
        close_verifier._fetch_nse_close("MARUTI")
    assert len(world.asked) == 3 * ASKS_PER_DAY


def test_a_success_is_still_asked_once_a_day(world):
    world.outcomes[:] = [{D: NSE_CLOSE}]
    for _ in range(4):
        assert close_verifier._fetch_nse_session("MARUTI", D) == (NSE_CLOSE, D)
    assert len(world.asked) == 1


def test_the_reviews_nse_close_and_its_date_cost_one_ask(world):
    """When NSE's close is taken, its bar date is read from the same answer."""
    world.outcomes[:] = [{D - timedelta(days=3): 12_900.0, D: NSE_CLOSE}]
    assert dr._fetch_session_close("MARUTI", D) == dr.SessionClose(NSE_CLOSE, D, "nse")
    assert len(world.asked) == 1


def test_the_next_day_asks_again(world, monkeypatch):
    world.outcomes[:] = [ConnectionError("refused"), ConnectionError("refused"),
                         {D: NSE_CLOSE}]
    monkeypatch.setattr(close_verifier, "_today_key", lambda: "2026-07-13")
    for _ in range(3):
        close_verifier._fetch_nse_session("MARUTI", D)
    assert len(world.asked) == ASKS_PER_DAY
    monkeypatch.setattr(close_verifier, "_today_key", lambda: "2026-07-14")
    assert close_verifier._fetch_nse_session("MARUTI", D) == (NSE_CLOSE, D)
    assert len(world.asked) == ASKS_PER_DAY + 1


def test_the_forecasts_retry_of_the_base_close_reaches_nse_again(world, monkeypatch):
    """generate_forecast asks once more after 15 s when no close came back."""
    world.outcomes[:] = [TimeoutError("timed out"), {D: NSE_CLOSE}]
    monkeypatch.setattr(close_verifier, "_fetch_yfinance_close", lambda t: None)
    assert close_verifier.get_verified_close("MARUTI") == (None, "none")
    assert close_verifier.get_verified_close("MARUTI") == (NSE_CLOSE, "nse")


def test_the_bound_holds_when_threads_ask_at_once(world, monkeypatch):
    """8 callers at once (well under the box's 100-thread rule): only two
    reach NSE; the rest get no close without asking."""
    gate = threading.Event()
    asked: list = []
    monkeypatch.setitem(__import__("sys").modules, "nse",
                        _nse_module([ConnectionError("refused")], asked, gate))
    results: list = []
    threads = [threading.Thread(
        target=lambda: results.append(close_verifier._fetch_nse_session("MARUTI", D)))
        for _ in range(8)]
    for t in threads:
        t.start()
    deadline = time.monotonic() + 2
    while len(results) < 6 and time.monotonic() < deadline:
        time.sleep(0.01)
    time.sleep(0.1)                     # any caller past the bound would have asked by now
    assert len(asked) == ASKS_PER_DAY
    gate.set()
    for t in threads:
        t.join(5)
    assert results == [(None, None)] * 8
    assert len(asked) == ASKS_PER_DAY


def test_a_failed_ask_is_logged_where_it_is_kept(world, caplog):
    """B-116: a WARNING (app_logs keeps WARNING and above), once per ask."""
    world.outcomes[:] = [TimeoutError("timed out")]
    with caplog.at_level(logging.WARNING, logger=close_verifier.logger.name):
        for _ in range(4):
            close_verifier._fetch_nse_session("MARUTI", D)
    lines = [r.getMessage() for r in caplog.records if "NSE gave no close" in r.getMessage()]
    assert lines == [
        "[close_verifier] MARUTI: NSE gave no close for 2026-07-13 (ask 1 of 2 today): "
        "TimeoutError: timed out",
        "[close_verifier] MARUTI: NSE gave no close for 2026-07-13 (ask 2 of 2 today): "
        "TimeoutError: timed out"]
    assert all(r.levelno == logging.WARNING for r in caplog.records
               if "NSE gave no close" in r.getMessage())
