"""
tests/unit/test_close_on_its_own_basis_fix080.py
================================================
FIX-080: a session's close is in the shares and rupees of that session.

The 16:30 review judges the session before, so its close is read a day late. When a bonus, a split
or a rights issue goes ex on that later day, Yahoo has already restated the old close (1,050 reads
525 after a 1:1 bonus), and with adjusted prices it takes a dividend off too. The book counts the
old shares until its own sync, so the restated close reads as a crash and the stop sells.

The rule, checked apart from the code that applies it:
  1. NSE's own close of the session, from its history or from its daily file, whenever one is in
     hand. NSE restates nothing.
  2. Else Yahoo's, never with a dividend taken off, and only when NSE lists no change of share
     basis after it. With one there is no close, and nothing is graded or traded on it.
  3. When NSE's list cannot be read either, Yahoo's close stands, as the owner decided (FIX-037),
     and the log says that nothing vouches for it.

NSE's list for the whole market never holds a fund or a small-company (SME) stock, so its silence
about one is no answer: NSE is asked for that stock by itself. An empty answer there is none
either: NSE gives one for a small company that had a bonus too (measured 26 Dec 2026, B-380).

Yahoo's own list of splits cannot stand in for NSE's. Read on 25 Dec 2026: SBCL's 2:1 bonus of the
day before was in Yahoo's prices (388.47 for NSE's 1,165.40) and not in its events; BOSCHLTD's bonus
and split of 23 Dec divided the price by 20 and the events said 5.

The session is Friday 23 Oct 2026, read on Monday 26 Oct at 16:30. EEE closed at Rs 1,050.
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pandas as pd
import pytest

import core.intelligence.rl.workflows.daily_review as dr
import core.portfolio.pricing as pricing
import services.api.routes.portfolio_api as papi
from core.config import settings
from core.intelligence.rl import nse_calendar
from core.portfolio import corp_actions as ca
from services.data.fetchers import bhavcopy, close_verifier
from services.data.fetchers import corporate_action_list as cal
from tests.unit.test_corp_actions_unread_fix075 import DOWN, OTHER, _answers, _stored
from tests.unit.test_corp_actions_unread_fix075 import _world as _review_world
from tests.unit.test_corp_sync_fix017 import REGISTRY
from tests.unit.test_ex_date_count_fix079 import LISTING, SPLIT_10
from tests.unit.test_ex_date_count_fix079 import world as screen  # noqa: F401 (fixture)
from tests.unit.shared.test_decision_gate_sa003 import gate_mode  # noqa: F401 (fixture)
from tests.unit.test_paper_review_close_fix065 import _bhavcopy, _nse_module

THURSDAY, FRIDAY, MONDAY = date(2026, 10, 22), date(2026, 10, 23), date(2026, 10, 26)
REFUSED = dr.SessionClose(None, None, "none")


def _row(subject, ex=MONDAY, symbol="EEE"):
    return {"symbol": symbol, "series": "EQ", "subject": subject, "exDate": ex.strftime("%d-%b-%Y")}


BONUS = _row("Bonus 1:1")


class Yahoo:
    """yf.download as Yahoo answers. `raw` holds each session's close as it was struck; `divided`
    the restatements ({ex-date: by how much}), which are in every close from before the ex-date;
    `dividends` ({ex-date: rupees}) come off only when adjusted prices are asked for. It lists no
    split events, as for SBCL."""

    def __init__(self, raw, divided=None, dividends=None, only=""):
        self.raw, self.divided, self.dividends = raw, divided or {}, dividends or {}
        self.only, self.asked = only, []

    def __call__(self, symbol, start=None, end=None, auto_adjust=True, **_kw):
        self.asked.append(symbol)
        days = [d for d in sorted(self.raw) if start <= d.isoformat() < end]
        if not days or (self.only and not symbol.endswith(self.only)):
            return pd.DataFrame()
        closes = []
        for d in days:
            close = self.raw[d]
            for ex, by in self.divided.items():
                close = close / by if d < ex else close
            for ex, rupees in self.dividends.items():
                close = close - rupees if auto_adjust and d < ex else close
            closes.append(round(close, 2))
        return pd.DataFrame(
            [[c, c] for c in closes], index=pd.DatetimeIndex([pd.Timestamp(d) for d in days]),
            columns=pd.MultiIndex.from_tuples([("Close", symbol), ("Open", symbol)],
                                              names=["Price", "Ticker"]))


@pytest.fixture
def market(monkeypatch, tmp_path):
    """Monday 16:30, the 1:1 bonus ex that morning: Yahoo has restated Friday, NSE's history does
    not answer, no daily file is on disk and NSE's list names the bonus. NSE's stored listing says
    EEE is a main-board company. Each test changes what it needs."""
    close_verifier._NSE_CLOSE_CACHE.clear()
    monkeypatch.setattr(settings, "CLOSE_VERIFY_ENABLED", True, raising=False)
    monkeypatch.setattr(settings, "CLOSE_VERIFY_TOLERANCE_PCT", 1.0, raising=False)
    monkeypatch.setattr(settings, "DISCOVERY_BHAVCOPY_DIR", str(tmp_path / "bhavcopy"))
    monkeypatch.setattr(nse_calendar, "now_ist", lambda: datetime(
        2026, 10, 26, 16, 30, tzinfo=nse_calendar.IST))
    monkeypatch.setattr(pricing, "_RETRY_SLEEP_S", 0.0)
    listing = tmp_path / "nse_listing.json"
    listing.write_text(json.dumps({"as_of": "2026-10-23", "securities": LISTING}))
    monkeypatch.setattr(bhavcopy, "_listing_path", lambda: listing)
    w = SimpleNamespace(nse=TimeoutError("NSE read timed out"), asked=[], mp=monkeypatch)
    monkeypatch.setitem(sys.modules, "nse", _nse_module(w))
    monkeypatch.setattr(dr, "get_price_history", lambda *a, **k: pd.DataFrame())

    def yahoo(raw=None, **kw):
        w.yahoo = Yahoo(raw or {THURSDAY: 1_040.0, FRIDAY: 1_050.0}, **kw)
        monkeypatch.setattr("yfinance.download", w.yahoo)
        return w.yahoo

    def lists(*rows, answer=None, own=None):
        """`own`: NSE's answers for one stock by itself, {symbol: rows, or the exception}."""
        cal.forget_actions()
        w.list = _answers(monkeypatch, market=answer or [*rows, OTHER], stock=own or {})
        return w.list
    w.set_yahoo, w.lists = yahoo, lists
    yahoo(divided={MONDAY: 2.0})
    lists(BONUS)
    yield w
    close_verifier._NSE_CLOSE_CACHE.clear()


def _file(close=1_050.0, day=FRIDAY, symbol="EEE"):
    _bhavcopy(day, [(symbol, "EQ", close, 52_000)])


def _close(symbol="EEE", on=FRIDAY):
    return dr._fetch_session_close(symbol, on)


# -- NSE's own close, whenever one is in hand ------------------------------------------------

def test_the_cards_case_takes_the_days_own_file(market):
    """Yahoo says 525, NSE's history does not answer, Friday's file says 1,050."""
    _file()
    assert _close() == dr.SessionClose(1_050.0, FRIDAY, "nse")


def test_nses_close_is_taken_also_when_yahoos_is_within_the_tolerance(market):
    """A dividend of Rs 8 goes ex on Monday: 0.8% off Friday's adjusted close. Booked at 1,042 the
    buy is cheap by the Rs 8 it is then credited."""
    market.set_yahoo(dividends={MONDAY: 8.0})
    market.nse = {THURSDAY: 1_040.0, FRIDAY: 1_050.0}
    assert _close() == dr.SessionClose(1_050.0, FRIDAY, "agree")


def test_a_small_restatement_within_the_tolerance_is_not_taken(market):
    """CAMLINFINE's rights issue of 18 Dec moved Yahoo's close by 0.2%, which nothing named."""
    market.set_yahoo(divided={MONDAY: 1.002})
    market.nse = {FRIDAY: 1_050.0}
    assert _close() == dr.SessionClose(1_050.0, FRIDAY, "agree")


def test_yahoos_wrong_close_gives_way_to_the_file(market):
    """Another company's price, dated the right day, while NSE's history does not answer."""
    market.set_yahoo({FRIDAY: 13.1})
    market.lists()
    _file()
    assert _close() == dr.SessionClose(1_050.0, FRIDAY, "nse")


# -- Yahoo's close alone -----------------------------------------------------------------------

@pytest.mark.parametrize("subject", [
    "Bonus 1:1",
    "Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 5/- Per Share",
    "Rights 5:12 @ Premium Rs 855/-",
    "Demerger",
    "Agm/Div-Rs.2/Fv Rs10tors5",                          # a split in words we cannot read
    "Dividend - Rs 5 Per Share/Bonus 1:1",
])
def test_with_a_change_of_basis_after_it_there_is_no_close(market, subject, caplog):
    market.lists(_row(subject))
    with caplog.at_level(logging.WARNING, logger=dr.logger.name):
        assert _close() == REFUSED
    said = [r.getMessage() for r in caplog.records if "only Yahoo has one" in r.getMessage()]
    assert len(said) == 1 and "EEE" in said[0] and "2026-10-26" in said[0]


def test_the_portfolio_gets_no_price_and_asks_nse_once_more(market):
    with pytest.raises(pricing.PriceUnavailableError):
        pricing.session_close("EEE", FRIDAY)
    assert market.asked == [("EEE", FRIDAY)] * 2
    with pytest.raises(pricing.PriceUnavailableError):
        pricing.close_on("EEE", FRIDAY)


def test_nse_answering_the_second_ask_gives_the_close(market):
    first = dr._fetch_session_close("EEE", FRIDAY)
    market.nse = {FRIDAY: 1_050.0}
    assert (first, _close()) == (REFUSED, dr.SessionClose(1_050.0, FRIDAY, "nse"))


@pytest.mark.parametrize("rows", [
    [],                                                                # nothing for the stock
    [_row("Interim Dividend - Rs 8 Per Share")],
    [_row("Annual General Meeting")],
    [_row("Bonus 1:1", ex=FRIDAY)],                       # in Friday's close already
    [_row("Bonus 1:1", ex=THURSDAY)],
    [_row("Bonus 1:1", ex=MONDAY + timedelta(days=1))],   # still to come: nothing is restated
    [_row("Bonus 1:1", symbol="FFF")],
], ids=["none", "dividend", "agm", "ex-that-day", "ex-before", "to-come", "another-stock"])
def test_with_no_change_of_basis_after_it_yahoos_close_stands(market, rows):
    market.set_yahoo(dividends={MONDAY: 8.0})
    market.lists(*rows)
    assert _close() == dr.SessionClose(1_050.0, FRIDAY, "yfinance")


def test_a_stock_is_looked_up_under_nses_code(market, monkeypatch):
    monkeypatch.setenv("INSTRUMENT_REGISTRY_PATH", str(REGISTRY))
    market.lists(_row("Bonus 1:1", symbol="TVSMOTOR"))
    assert _close("TVSMOTORS") == REFUSED


@pytest.mark.parametrize("answer", [DOWN, []], ids=["down", "an empty answer"])
def test_when_no_list_answers_yahoos_close_stands_and_it_is_said(market, answer, caplog):
    """FIX-037, the owner's decision: a trade on Yahoo's close alone is not refused."""
    market.set_yahoo()
    market.list = _answers(market.mp, market=answer)
    with caplog.at_level(logging.WARNING, logger=dr.logger.name):
        assert _close() == dr.SessionClose(1_050.0, FRIDAY, "yfinance")
    assert [r for r in caplog.records if "EEE" in r.getMessage() and "list" in r.getMessage()]


# -- A stock the whole market's list never holds ---------------------------------------------------

def _warned(caplog):
    return [r.getMessage() for r in caplog.records
            if r.name == dr.logger.name and r.levelno >= logging.WARNING]


@pytest.mark.parametrize("symbol, subject, by", [
    ("GOLDBEES", SPLIT_10, 10.0),          # a fund: NSE keeps its splits in a list of its own
    ("ANLON", "Bonus 1:1", 2.0),           # a small company, should NSE answer for it
    ("NEWCO", "Bonus 1:1", 2.0),           # in no listing yet
])
def test_a_stock_the_markets_list_never_holds_is_asked_for_by_itself(market, symbol, subject, by):
    """100 units at Rs 1,000 and a close of Rs 1,050: after a 10-for-1 split Yahoo says 105, which
    the stop reads as 89.5% down."""
    market.set_yahoo(divided={MONDAY: by})
    market.lists(own={symbol: [_row(subject, symbol=symbol)]})
    assert _close(symbol) == REFUSED


def test_a_fund_with_no_change_since_keeps_yahoos_close(market, caplog):
    """Its split went ex on Friday, so it is in Friday's close already."""
    market.set_yahoo()
    market.lists(own={"GOLDBEES": [_row(SPLIT_10, ex=FRIDAY, symbol="GOLDBEES")]})
    with caplog.at_level(logging.WARNING, logger=dr.logger.name):
        assert _close("GOLDBEES") == dr.SessionClose(1_050.0, FRIDAY, "yfinance")
    assert not [m for m in _warned(caplog) if "restated" in m]


@pytest.mark.parametrize("own", [DOWN, []], ids=["down", "an empty answer"])
def test_a_stock_nobody_answers_for_keeps_yahoos_close_and_it_is_said(market, own, caplog):
    """FIX-037 again. NSE's own answer for ANLON was empty after its bonus of December (B-380)."""
    market.set_yahoo()
    market.lists(own={"ANLON": own})
    with caplog.at_level(logging.WARNING, logger=dr.logger.name):
        assert _close("ANLON") == dr.SessionClose(1_050.0, FRIDAY, "yfinance")
    [said] = [m for m in _warned(caplog) if "restated" in m]
    assert "ANLON" in said and "not known" in said


def test_a_main_board_company_the_list_does_not_name_had_no_change(market, caplog):
    """The list holds every action of one, so its silence is an answer: no second question."""
    market.set_yahoo()
    market.lists(own={"PAYTM": DOWN})
    with caplog.at_level(logging.WARNING, logger=dr.logger.name):
        assert _close("PAYTM") == dr.SessionClose(1_050.0, FRIDAY, "yfinance")
    assert "PAYTM" not in market.list.asked
    assert not [m for m in _warned(caplog) if "restated" in m]


def test_a_stock_the_list_names_is_not_asked_for_by_itself(market):
    market.lists(_row("Bonus 1:1", symbol="NEWCO"), own={"NEWCO": DOWN})
    assert _close("NEWCO") == REFUSED
    assert "NEWCO" not in market.list.asked


def test_the_review_and_the_portfolio_ask_for_a_fund_once(market):
    market.set_yahoo(divided={MONDAY: 10.0})
    market.lists(own={"GOLDBEES": [_row(SPLIT_10, symbol="GOLDBEES")]})
    assert _close("GOLDBEES") == REFUSED
    with pytest.raises(pricing.PriceUnavailableError):
        pricing.session_close("GOLDBEES", FRIDAY)
    assert market.list.asked.count("GOLDBEES") == 1 and len(market.list.market_reads) == 1


# -- When the list is read -------------------------------------------------------------------------

def test_the_stored_list_of_the_evening_before_does_not_answer_for_today(market):
    """Friday's 19:00 list cannot say what goes ex on Monday, so NSE is asked."""
    _stored([OTHER], to="2026-10-23", read="2026-10-23")
    assert _close() == REFUSED
    assert len(market.list.market_reads) == 1


def test_a_run_over_many_stocks_asks_for_the_list_once(market):
    for symbol in ("EEE", "FFF", "GGG"):
        _close(symbol)
    assert len(market.list.market_reads) == 1


def test_the_close_of_today_needs_no_list(market):
    """The screen after 15:30: nothing can have gone ex after today."""
    market.set_yahoo({FRIDAY: 1_050.0, MONDAY: 530.0}, divided={MONDAY: 2.0})
    assert _close(on=MONDAY) == dr.SessionClose(530.0, MONDAY, "yfinance")
    assert market.list.asked == []


def test_an_older_close_carried_forward_is_judged_from_its_own_day(market):
    """Yahoo's newest bar is Thursday's, restated for a bonus ex on Friday: in Thursday's shares it
    was 1,040, and 520 dated Thursday is no session's close."""
    market.set_yahoo({THURSDAY: 1_040.0}, divided={FRIDAY: 2.0})
    market.lists(_row("Bonus 1:1", ex=FRIDAY))
    assert _close() == REFUSED


def test_an_older_close_with_nothing_after_it_is_still_shown_as_old(market):
    market.set_yahoo({THURSDAY: 1_040.0})
    market.lists()
    assert _close() == dr.SessionClose(1_040.0, THURSDAY, "yfinance")


def test_an_older_close_both_have_is_nses(market):
    """A stock with no trade on Friday: Thursday's close, restated by Yahoo by 0.2%."""
    market.nse = {THURSDAY: 1_040.0}
    market.set_yahoo({THURSDAY: 1_040.0}, divided={MONDAY: 1.002})
    assert _close() == dr.SessionClose(1_040.0, THURSDAY, "agree")
    assert market.list.asked == []


def test_yahoos_close_beside_an_older_nse_row_is_judged_too(market):
    """NSE's newest row is Thursday's, within 1% of Yahoo's Friday. Nothing but Yahoo speaks for
    Friday, so it is not said to agree with NSE: the exit rule's grading keeps such a close."""
    market.nse = {THURSDAY: 1_045.0}
    market.set_yahoo()
    market.lists()
    assert _close() == dr.SessionClose(1_050.0, FRIDAY, "yfinance")
    market.lists(_row("Rights 51:290 @ Premium Rs 73/-"))
    assert _close() == REFUSED


def test_the_bse_and_the_last_reader_take_no_dividend_off_either(market, monkeypatch):
    market.lists(_row("Interim Dividend - Rs 8 Per Share"))
    market.set_yahoo(dividends={MONDAY: 8.0}, only=".BO")
    assert _close() == dr.SessionClose(1_050.0, FRIDAY, "yfinance")

    from core.intelligence.algorithms.indicators.fetcher import get_price_history
    last = Yahoo({THURSDAY: 1_040.0, FRIDAY: 1_050.0}, dividends={MONDAY: 8.0})
    calls = []

    def download(symbol, **kw):               # the two narrow asks fail, the year's answers
        calls.append(symbol)
        return pd.DataFrame() if len(calls) <= 2 else last(symbol, **kw)
    monkeypatch.setattr("yfinance.download", download)
    monkeypatch.setattr(dr, "get_price_history", get_price_history)
    assert _close() == dr.SessionClose(1_050.0, FRIDAY, "yfinance")
    assert calls == ["EEE.NS", "EEE.BO", "EEE.NS"]


def test_a_price_history_is_adjusted_unless_asked_otherwise(market):
    from core.intelligence.algorithms.indicators.fetcher import get_price_history
    market.set_yahoo(dividends={MONDAY: 8.0})
    assert list(get_price_history("EEE")["Close"]) == [1_032.0, 1_042.0]


# -- The trades ----------------------------------------------------------------------------------

def _friday_reviewed(market, monkeypatch, tmp_path):
    """Monday's portfolio run for Friday, its prices read as in production. 100 shares of EEE
    bought at Rs 1,000: 5% up at 1,050, and 47.5% down, far past the stop, at 525."""
    import core.portfolio.autopilot as autopilot
    import core.portfolio.pipeline as pipeline
    store = _review_world(monkeypatch, tmp_path)
    monkeypatch.setattr(pipeline, "session_close", pricing.session_close)
    monkeypatch.setattr(autopilot, "session_close", pricing.session_close)
    market.list = _answers(monkeypatch, market=[BONUS, OTHER], stock={"EEE": [BONUS]})
    pipeline.run_post_review_pipeline(FRIDAY)
    sells = [t for t in store.load_transactions() if t.side == "SELL"]
    advice = [(a.close, a.close_source, a.verdict) for a in store.load_advice()
              if a.symbol == "EEE"]
    return sells, advice, [(h.symbol, h.adj_qty) for h in store.load().holdings]


def test_the_stop_does_not_sell_on_the_day_after_a_bonus(market, monkeypatch, tmp_path):
    _file()
    sells, advice, held = _friday_reviewed(market, monkeypatch, tmp_path)
    assert (sells, held) == ([], [("EEE", 100.0)])
    assert [(close, source) for close, source, _v in advice] == [(1_050.0, "nse")]
    assert advice[0][2] != "EXIT"


def test_with_no_close_of_its_own_basis_the_holding_is_left_alone(market, monkeypatch, tmp_path):
    sells, advice, held = _friday_reviewed(market, monkeypatch, tmp_path)
    assert (sells, held) == ([], [("EEE", 100.0)])
    assert not [a for a in advice if a[2] == "EXIT"]


def _add(screen):
    screen.mp.setattr(papi, "close_on", pricing.close_on)
    screen.mp.setattr(nse_calendar, "now_ist", lambda: datetime(      # `screen`'s clock is Friday's
        2026, 10, 26, 16, 30, tzinfo=nse_calendar.IST))
    return screen.client.post("/portfolio/holdings", json={
        "symbol": "EEE", "sector": "automobile", "qty": 100, "buy_date": FRIDAY.isoformat()})


def test_a_holding_added_with_an_old_buy_date_gets_the_bonus_once(market, screen):
    """100 shares at Friday's 1,050 become 200 at 525. Added at 525, they became 200 at 262.50."""
    screen.book(_other(), cash=None)
    screen.listed([BONUS, OTHER])
    _file()
    added = _add(screen)
    assert added.status_code == 200, added.text
    screen.sync(MONDAY)
    held = next(h for h in screen.store.load().holdings if h.symbol == "EEE")
    assert (held.qty, held.avg_buy_price) == (100.0, 1_050.0)
    assert (held.adj_qty, held.adj_avg_price) == (200.0, 525.0)


def test_a_holding_added_with_no_such_close_is_refused(market, screen):
    screen.book(_other(), cash=None)
    screen.listed([BONUS, OTHER])
    before = screen.files()
    assert _add(screen).status_code == 422
    assert screen.files() == before


def _other():
    from tests.unit.test_ex_date_count_fix079 import _held
    return _held("ZZZ")


def test_the_reader_says_what_changed_and_when(market):
    market.lists(_row("Bonus 1:1"), _row("Interim Dividend - Rs 8 Per Share"))
    what, why = ca.basis_changed("EEE", FRIDAY, MONDAY)
    assert "2026-10-26" in what and why == ""
    assert ca.basis_changed("EEE", MONDAY, MONDAY) == ("", "")
    market.lists(answer=DOWN)
    what, why = ca.basis_changed("EEE", FRIDAY, MONDAY)
    assert what == "" and "could not be read" in why
