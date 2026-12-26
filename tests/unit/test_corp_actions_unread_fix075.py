"""
tests/unit/test_corp_actions_unread_fix075.py
=============================================
FIX-075: a corporate-action read that failed does not sell a holding.

The rule, checked apart from the code that applies it: a close can be judged
against a holding's cost only when it is known whether a bonus or a split went
ex since the buy. NSE is asked for the stock; if that fails, NSE's list for the
whole market answers in its place, read now or, failing that, as it was stored
on or after the review session. That list holds no fund and no small-company
(SME) stock, so it answers only for a stock it names, whatever the row: then a
bonus is applied, and a fall with no share action behind it still sells. With
no answer from any of them the holding is left alone for the day, whatever rule
fires, and the run says so.

The review day is Friday 23 Oct 2026 and the holding 100 shares bought at
Rs 1,000 on 23 Sep. It closes at Rs 520. After a 1:1 bonus ex 21 Oct that is
200 shares at Rs 520 on a cost of Rs 500, 4% up; with no bonus it is 48% down,
far past the 12% stop.
"""
from __future__ import annotations

import json
from datetime import date, datetime

import pytest

from backend.shared.schemas.discovery import Shelf
from backend.shared.schemas.portfolio import Holding, Portfolio
from core.config import settings
from core.intelligence.rl.workflows.review_outcomes import (pipeline_shortfall,
                                                            pipeline_status)
from core.portfolio import corp_actions as ca
from core.portfolio import exit_shadow as xs
from core.portfolio import narrator, parking
from core.portfolio import plain_words as words
from core.portfolio.advisor import decide
from services.data.fetchers import corporate_action_list as cal
from services.data.fetchers import corporate_events as ce
from tests.unit.shared.test_decision_gate_sa003 import gate_mode  # noqa: F401 (fixture)
from tests.unit.test_exit_evidence_pr009 import (D, DIVIDEND_AUG, _event, _evidence, _holding,
                                                 _idea, _pipeline_world, _signals)

DOWN = ConnectionError("NSE did not answer")
BONUS = {"symbol": "EEE", "series": "EQ", "subject": "Bonus 1:1", "exDate": "21-Oct-2026"}
OTHER = {"symbol": "ZZZ", "series": "EQ", "subject": "Dividend - Rs 2 Per Share",
         "exDate": "12-Oct-2026"}
# A row of the holding's own stock that changes neither its shares nor any cash: the list knows it.
MEETING = {"symbol": "EEE", "series": "EQ", "subject": "Annual General Meeting",
           "exDate": "12-Aug-2026"}
THURSDAY, MONDAY = date(2026, 10, 22), date(2026, 10, 26)


class _Nse:
    """NSE's actions(): `stock` answers a question for one symbol (a dict maps the symbol to
    its answer), `market` one for every equity. An exception is raised; a list of answers in
    `market` is given out one a question."""

    def __init__(self, stock=DOWN, market=DOWN):
        self.stock, self.market = stock, market
        self.asked: list = []

    def actions(self, segment="equities", symbol=None, from_date=None, to_date=None):
        if symbol is not None:
            self.asked.append(symbol)
            answer = self.stock.get(symbol, []) if isinstance(self.stock, dict) else self.stock
        else:
            self.asked.append((from_date.date(), to_date.date()))
            answer = self.market.pop(0) if isinstance(self.market, _Turns) else self.market
        if isinstance(answer, Exception):
            raise answer
        return answer

    def exit(self):
        pass

    @property
    def market_reads(self):
        return [a for a in self.asked if not isinstance(a, str)]


class _Turns(list):
    """Answers given one after another."""


class _Dated(_Nse):
    """The whole market's rows with an ex-date inside the days asked for, as NSE gives them."""

    def actions(self, segment="equities", symbol=None, from_date=None, to_date=None):
        rows = super().actions(segment, symbol, from_date, to_date)
        return rows if symbol is not None else [
            r for r in rows if from_date.date() <= _day(r["exDate"]) <= to_date.date()]


def _day(said: str) -> date:
    return datetime.strptime(said, "%d-%b-%Y").date()


def _answers(monkeypatch, kind=_Nse, **kw) -> _Nse:
    nse = kind(**kw)
    monkeypatch.setattr(ce, "_make_nse_client", lambda: nse)
    monkeypatch.setattr(cal, "_make_nse_client", lambda: nse)
    return nse


def _stored(rows, *, first="2025-01-01", to="2026-10-23", read="2026-10-23"):
    """The list the 19:00 job stored on `read`, asked from `first` to `to`."""
    cal._cache_path().write_text(json.dumps(
        {"fetched_at": f"{read}T13:30:00+00:00", "fetched_on": read, "from": first, "to": to,
         "rows": rows}), encoding="utf-8")


def _held(symbol="EEE", price=1000.0, qty=100.0):
    return _holding(symbol, price, sessions=20, qty=qty)


def _world(monkeypatch, tmp_path, *, closes=None, holdings=None, mode="evidence", parked=None):
    """The exit rule's pipeline world with the real corporate-action sync, and each holding's
    gain or loss worked from its own adjusted cost, as the advisor's signals do."""
    import core.portfolio.pipeline as pipeline
    from core.portfolio.pricing import SessionClose
    closes = closes or {"EEE": 520.0}
    store = _pipeline_world(monkeypatch, tmp_path, mode)
    store.save(Portfolio(user_id="u1", cash_deployable=10_000.0, capital_in=200_000.0,
                         autopilot=True, holdings=holdings or [_held()], parked=parked))
    monkeypatch.setattr(pipeline, "sync_corp_actions", ca.sync_corp_actions)
    monkeypatch.setattr(pipeline, "session_close",
                        lambda sym, d: (SessionClose(closes[sym], d, "agree"), d))
    monkeypatch.setattr(pipeline, "build_signals", lambda h, p, d, ps, cal_, close, **k: _signals(
        h.symbol, close=close, pnl=(close / h.adj_avg_price - 1) * 100))
    return store


def _run(day=D):
    import core.portfolio.pipeline as pipeline
    return pipeline.run_post_review_pipeline(day)


def _outcome(store):
    """(quantity, average cost, cash, verdict, sides traded) of EEE after the run."""
    book = store.load()
    held = next((h for h in book.holdings if h.symbol == "EEE"), None)
    advice = [a for a in store.load_advice() if a.symbol == "EEE"][-1]
    return ((held.adj_qty, held.adj_avg_price) if held else None, book.cash_deployable,
            advice.verdict, [t.side for t in store.load_transactions() if t.symbol == "EEE"])


# -- The card's example ------------------------------------------------------------------

@pytest.mark.parametrize("mode", ["shadow", "evidence"])
@pytest.mark.parametrize("gate", ["record", "enforce"])
def test_a_failed_read_sells_nothing_and_names_the_gap(monkeypatch, tmp_path, mode, gate,
                                                       gate_mode):  # noqa: F811
    """No source answers. On the old code the stop fired at -48% and 100 shares were sold for
    Rs 52,000, a holding worth Rs 1,04,000 after its bonus."""
    gate_mode(gate)
    store = _world(monkeypatch, tmp_path, mode=mode)
    nse = _answers(monkeypatch)
    result = _run()
    assert _outcome(store) == ((100.0, 1000.0), 10_000.0, "HOLD", [])
    advice = store.load_advice()[-1]
    assert (advice.triggers, advice.notes) == ([], ["ACTIONS_UNREAD"])
    assert "could not be read" in advice.actions_unread
    assert result["actions_unread"] == [{"symbol": "EEE", "why": advice.actions_unread}]
    assert pipeline_status(result) == "partial"
    assert "corporate actions unread" in pipeline_shortfall(result)
    assert "EEE" in pipeline_shortfall(result)
    assert nse.asked[0] == "EEE" and len(nse.market_reads) == 2       # asked again, then stopped


# -- NSE's list for the whole market answers in its place ---------------------------------

@pytest.mark.parametrize("source", ["asked now", "stored last evening"])
@pytest.mark.parametrize("rows, outcome", [
    ([OTHER, BONUS], ((200.0, 500.0), 10_000.0, "HOLD", [])),
    ([OTHER, MEETING], (None, None, "EXIT", ["SELL"])),
], ids=["a 1:1 bonus", "no share action, a real fall"])
def test_the_whole_market_list_settles_it_either_way(monkeypatch, tmp_path, source, rows, outcome):
    store = _world(monkeypatch, tmp_path)
    if source == "asked now":
        _answers(monkeypatch, market=rows)
    else:
        _answers(monkeypatch)
        _stored(rows)
    result = _run()
    got = _outcome(store)
    if outcome[1] is None:                       # sold: the cash is the sale's, less its charges
        sale = next(t for t in store.load_transactions() if t.side == "SELL")
        assert (sale.qty, sale.price) == (100.0, 520.0) and got[1] > 10_000.0
        got = (got[0], None, *got[2:])
    assert got == outcome
    assert result["actions_unread"] == [] and pipeline_status(result) == "completed"
    assert store.load_advice()[-1].actions_unread == ""


@pytest.mark.parametrize("stored, why", [
    (dict(to="2026-10-22", read="2026-10-22"), "ends before the review session"),
    (dict(to="2026-11-06", read="2026-10-22"), "reaches the session but was read before it"),
    (dict(first="2026-09-24"), "starts after the buy"),
    (dict(rows=[]), "an empty answer, stored like any other"),
    (dict(rows=[dict(OTHER, exDate="12-Jun-2026"), dict(MEETING, exDate="12-Jun-2026")]),
     "its last year came back empty"),
], ids=lambda v: v if isinstance(v, str) else "")
def test_a_stored_list_that_cannot_answer_for_the_session_is_not_used(monkeypatch, tmp_path,
                                                                      stored, why):
    store = _world(monkeypatch, tmp_path)
    _answers(monkeypatch)
    _stored(**{"rows": [OTHER, MEETING], **stored})
    _run()
    assert _outcome(store) == ((100.0, 1000.0), 10_000.0, "HOLD", []), why


@pytest.mark.parametrize("source", ["asked now", "stored last evening"])
def test_a_list_that_does_not_name_the_stock_says_nothing_about_it(monkeypatch, tmp_path, source):
    """NSE keeps funds and small-company (SME) stocks out of the list for every equity. EEE
    stands for one: its own list fails, the market's answers, and has no row of it at all."""
    store = _world(monkeypatch, tmp_path)
    _answers(monkeypatch, market=[OTHER] if source == "asked now" else DOWN)
    if source == "stored last evening":
        _stored([OTHER])
    result = _run()
    assert _outcome(store) == ((100.0, 1000.0), 10_000.0, "HOLD", [])
    assert [r["symbol"] for r in result["actions_unread"]] == ["EEE"]
    assert "does not name it" in result["actions_unread"][0]["why"]
    assert pipeline_status(result) == "partial"


@pytest.mark.parametrize("ex, sold", [("25-Oct-2025", True), ("22-Oct-2025", False)])
def test_the_list_is_asked_for_a_year_so_that_it_names_a_stock_bought_last_month(
        monkeypatch, tmp_path, ex, sold):
    """The one row that names EEE is its yearly dividend, from long before the buy: the list
    knows the stock and holds nothing since, so the fall is real. Past a year it is not asked."""
    store = _world(monkeypatch, tmp_path)
    nse = _answers(monkeypatch, kind=_Dated, market=[OTHER, dict(
        MEETING, subject="Final Dividend - Rs 5 Per Share", exDate=ex)])
    _run()
    assert _outcome(store)[2:] == (("EXIT", ["SELL"]) if sold else ("HOLD", []))
    assert len(nse.market_reads) == 1                         # a year is one request


def test_a_list_that_starts_on_the_buy_day_is_enough(monkeypatch, tmp_path):
    store = _world(monkeypatch, tmp_path)
    _answers(monkeypatch)
    _stored([OTHER, BONUS], first="2026-09-23")
    _run()
    assert _outcome(store)[0] == (200.0, 500.0)


def test_the_market_list_is_asked_a_second_time_and_never_a_third(monkeypatch, tmp_path):
    store = _world(monkeypatch, tmp_path)
    nse = _answers(monkeypatch, market=_Turns([DOWN, [OTHER, BONUS]]))
    _run()
    assert _outcome(store)[0] == (200.0, 500.0) and len(nse.market_reads) == 2
    first, last = nse.market_reads[0]
    assert first <= date(2026, 9, 23) and last == D


@pytest.mark.parametrize("answer", [[], {"data": []}, "<html>", None, [{"foo": 1}],
                                    [dict(OTHER, exDate="12-Jun-2026"),
                                     dict(MEETING, exDate="12-Jun-2026")]],
                         ids=["empty", "empty data", "a page", "nothing", "rows of no stock",
                              "old rows"])
def test_a_market_answer_that_lists_no_stock_is_a_failed_read(monkeypatch, tmp_path, answer):
    """Two months of the whole market always hold rows, so an empty answer proves nothing."""
    store = _world(monkeypatch, tmp_path)
    _answers(monkeypatch, market=answer)
    _run()
    assert _outcome(store) == ((100.0, 1000.0), 10_000.0, "HOLD", [])


def test_one_market_read_serves_every_failed_stock(monkeypatch, tmp_path):
    """Three stocks fail. EEE was bought in August 2025 and its bonus went ex that September: a
    list asked from the newest buy, or for the last year only, would miss it."""
    old = _held().model_copy(update={"buy_date": "2025-08-01"})
    young = Holding(symbol="YYY", sector="fmcg", qty=10, avg_buy_price=100.0, adj_avg_price=100.0,
                    adj_qty=10, buy_date="2026-10-22")
    store = _world(monkeypatch, tmp_path, holdings=[young, old, _held("FFF", 300.0)],
                   closes={"EEE": 520.0, "FFF": 310.0, "YYY": 101.0})
    nse = _answers(monkeypatch, kind=_Dated, market=[
        OTHER, dict(OTHER, exDate="15-Jul-2026"), dict(BONUS, exDate="10-Sep-2025"),
        *(dict(MEETING, symbol=s) for s in ("EEE", "FFF", "YYY"))])
    result = _run()
    assert min(first for first, _last in nse.market_reads) == date(2025, 8, 1)
    assert len(nse.market_reads) == 2                          # two spans of one read
    assert result["actions_unread"] == []
    assert {h.symbol: h.adj_qty for h in store.load().holdings} == {
        "EEE": 200.0, "FFF": 100.0, "YYY": 10.0}


def test_a_stock_nse_answers_for_never_asks_for_the_market(monkeypatch, tmp_path):
    """An empty answer for one stock is an answer: a young listing has no row."""
    store = _world(monkeypatch, tmp_path)
    nse = _answers(monkeypatch, stock=[])
    _run()
    assert nse.market_reads == [] and _outcome(store)[2:] == ("EXIT", ["SELL"])


def test_a_code_nse_lists_under_another_name_is_looked_up_under_it(monkeypatch, tmp_path):
    """CANARABANK is CANBK on NSE. Looked up under the app's own code the list shows no split,
    and the holding would be sold at -80%."""
    from pathlib import Path
    monkeypatch.setenv("INSTRUMENT_REGISTRY_PATH", str(
        Path(__file__).resolve().parents[2] / "config" / "instruments.yaml"))
    from core.portfolio.store import PortfolioStore
    store = PortfolioStore(user_id="u1", base_dir=str(tmp_path))
    store.save(Portfolio(user_id="u1", holdings=[_held("CANARABANK", 500.0)]))
    _answers(monkeypatch, market=[OTHER, {
        "symbol": "CANBK", "series": "EQ", "exDate": "21-Oct-2026",
        "subject": "Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share"}])
    out = ca.sync_corp_actions(store, D)
    held = store.load().holdings[0]
    assert (held.adj_qty, held.adj_avg_price) == (500.0, 100.0) and out["unread"] == {}
    assert out["records"]["CANARABANK"].covers_from <= "2026-09-23"


def test_a_dividend_credited_from_the_market_list_is_not_credited_again(monkeypatch, tmp_path):
    """The next day NSE answers for the stock itself, with the row's other fields too."""
    from core.portfolio.store import PortfolioStore
    store = PortfolioStore(user_id="u1", base_dir=str(tmp_path))
    store.save(Portfolio(user_id="u1", cash_deployable=10_000.0, holdings=[_held()]))
    paid = {"symbol": "EEE", "series": "EQ", "subject": " Interim Dividend - Rs 5 Per Share",
            "exDate": "12-Oct-2026"}
    nse = _answers(monkeypatch, market=[OTHER, paid])
    assert ca.sync_corp_actions(store, D)["applied"] == 1
    assert store.load().cash_deployable == 10_500.0
    nse.stock = [dict(paid, comp="Eee Limited", faceVal="10", recDate="12-Oct-2026")]
    assert ca.sync_corp_actions(store, MONDAY)["applied"] == 0
    assert store.load().cash_deployable == 10_500.0
    assert [t.side for t in store.load_transactions()] == ["DIV"]


# -- While it is unread -----------------------------------------------------------------------

EVENTS = [_event("AAA")]
FIRES = {
    "the stop": (dict(pnl=-48.0), {}, "EXIT"),
    "the case broke": (dict(), dict(evidence=_evidence(events=EVENTS)), "EXIT"),
    "a shock": (dict(reforecast_reason="external_shock", envelope_direction="DOWN"), {}, "EXIT"),
    "another company's analysis": (dict(bought_on_other="bought on BBB's analysis"), {}, "EXIT"),
    "a switch": (dict(pnl=-48.0), dict(shelf_ideas=[_idea("NEW", status="active").model_copy(
        update={"sector": "fmcg", "conviction": 0.95})],
        sector_weights={"automobile": 20.0, "fmcg": 0.0}, held_symbols={"AAA"}), "SWITCH"),
    "a profit to take": (dict(pnl=40.0, reversion_prior=0.9), {}, "TRIM"),
    "a top-up": (dict(envelope_direction="UP", direction_accuracy_7d=0.9, top_up_wait=""), {},
                 "ADD"),
}


@pytest.mark.parametrize("name", FIRES)
def test_every_verdict_waits_not_only_the_stop(name):
    """The number of shares is as unknown as the loss: any sale could credit half of it, and
    shares bought today would be multiplied by the bonus later."""
    over, more, verdict = FIRES[name]
    signals = _signals("AAA", **over)
    holding = _holding("AAA")
    kwargs = dict(exit_rule="evidence", **more)
    assert decide(signals, holding, "balanced", **kwargs).verdict == verdict
    signals.actions_unread = "NSE's list could not be read"
    held = decide(signals, holding, "balanced", **kwargs)
    assert (held.verdict, held.triggers, held.notes, held.switch_candidate) == (
        "HOLD", [], ["ACTIONS_UNREAD"], "")
    assert held.actions_unread == "NSE's list could not be read"


def test_the_other_holdings_trade_and_the_next_answer_frees_the_one_held(monkeypatch, tmp_path):
    import core.portfolio.autopilot as ap
    store = _world(monkeypatch, tmp_path, holdings=[_held(), _held("FFF", 300.0)],
                   closes={"EEE": 520.0, "FFF": 200.0})
    nse = _answers(monkeypatch, stock={"EEE": DOWN, "FFF": [DIVIDEND_AUG]})
    result = _run()
    assert {a.symbol: a.verdict for a in store.load_advice()} == {"EEE": "HOLD", "FFF": "EXIT"}
    assert [h.symbol for h in store.load().holdings] == ["EEE"]
    assert "1 position(s)" in pipeline_shortfall(result)
    nse.stock = {"EEE": []}                      # no share action: the fall is real
    monkeypatch.setattr(ap, "_today_ist", lambda: MONDAY)
    assert _run(MONDAY)["actions_unread"] == []
    assert _outcome(store)[2:] == ("EXIT", ["SELL"])


def test_a_day_nobody_judged_does_not_let_a_trim_sell_again(monkeypatch, tmp_path):
    """FIX-073: a position is trimmed once, until a review finds no reason to trim. A day on
    which no rule was asked is not that review; the next one, 1% up, is."""
    import core.portfolio.autopilot as ap
    trimmed = _held().model_copy(update={"trimmed_on": "2026-10-20"})
    store = _world(monkeypatch, tmp_path, holdings=[trimmed], closes={"EEE": 1010.0})
    nse = _answers(monkeypatch)
    _run()
    advice = store.load_advice()[-1]
    assert (advice.notes, advice.trim_rule) == (["ACTIONS_UNREAD"], "")
    assert store.load().holdings[0].trimmed_on == "2026-10-20"
    nse.stock = []
    monkeypatch.setattr(ap, "_today_ist", lambda: MONDAY)
    _run(MONDAY)
    assert store.load_advice()[-1].trim_rule == "clear"
    assert store.load().holdings[0].trimmed_on == ""


def test_a_sync_that_breaks_leaves_every_holding_alone(monkeypatch, tmp_path):
    import core.portfolio.pipeline as pipeline
    store = _world(monkeypatch, tmp_path, holdings=[_held(), _held("FFF", 300.0)],
                   closes={"EEE": 520.0, "FFF": 200.0})

    def broken(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(pipeline, "sync_corp_actions", broken)
    result = _run()
    assert store.load_transactions() == []
    assert sorted(r["symbol"] for r in result["actions_unread"]) == ["EEE", "FFF"]


def test_a_bonus_read_but_not_saved_leaves_the_holding_alone(monkeypatch, tmp_path):
    """The stored holding still has the old quantity, and the price is the new one."""
    from core.portfolio.store import PortfolioStore
    store = _world(monkeypatch, tmp_path)
    _answers(monkeypatch, stock=[BONUS])
    real, failed = PortfolioStore.save, []

    def save(self, portfolio):
        if not failed:
            failed.append(1)
            raise OSError("disk full")
        return real(self, portfolio)
    monkeypatch.setattr(PortfolioStore, "save", save)
    _run()
    assert failed and _outcome(store)[2:] == ("HOLD", [])


def test_a_holding_added_while_the_actions_were_read_is_left_alone(monkeypatch, tmp_path):
    """Nobody asked NSE about it, so nothing is known of its shares either."""
    store = _world(monkeypatch, tmp_path, holdings=[_held("FFF", 300.0)],
                   closes={"EEE": 520.0, "FFF": 310.0})

    class _AddsOne(_Nse):
        def actions(self, *a, **k):
            book = store.load()
            if len(book.holdings) == 1:
                book.holdings.append(_held())
                store.save(book)
            return [DIVIDEND_AUG]
    monkeypatch.setattr(ce, "_make_nse_client", _AddsOne)
    result = _run()
    assert _outcome(store)[2:] == ("HOLD", [])
    assert [r["symbol"] for r in result["actions_unread"]] == ["EEE"]


def test_one_unreadable_buy_date_does_not_hold_the_rest(monkeypatch, tmp_path):
    odd = _held("FFF", 300.0)
    odd.buy_date = "last month"
    from core.portfolio.store import PortfolioStore
    store = PortfolioStore(user_id="u1", base_dir=str(tmp_path))
    store.save(Portfolio(user_id="u1", holdings=[odd, _held()]))
    _answers(monkeypatch, stock={"EEE": [BONUS], "FFF": [dict(BONUS, symbol="FFF")]})
    out = ca.sync_corp_actions(store, D)
    assert list(out["unread"]) == ["FFF"] and "buy date" in out["unread"]["FFF"]
    assert {h.symbol: h.adj_qty for h in store.load().holdings} == {"FFF": 100.0, "EEE": 200.0}


def test_the_index_units_are_not_traded_on_an_unread_list(monkeypatch, tmp_path):
    """Units are sold at a close too, by the stored quantity: after a split nobody read, that
    is the old one. Parking is switched off here, so a run sells the units back to cash."""
    import core.portfolio.autopilot as ap
    monkeypatch.setattr(settings, "PORTFOLIO_PARK_IDLE_CASH_IN_INDEX", False)
    monkeypatch.setattr(ap, "session_close", _close)
    monkeypatch.setattr(ap, "symbol_identity_issue", lambda s, d: "")
    etf = parking.PARK_SYMBOL
    units = Holding(symbol=etf, sector="index", qty=100, avg_buy_price=250.0,
                    adj_avg_price=250.0, adj_qty=100, buy_date="2026-10-01")
    for name, stock, sold in (("unread", {"EEE": [], etf: DOWN}, False),
                              ("read", {"EEE": [], etf: []}, True)):
        store = _world(monkeypatch, tmp_path / name, closes={"EEE": 1000.0, etf: 250.0},
                       parked=units.model_copy(deep=True))
        _answers(monkeypatch, stock=stock)
        result = _run()
        trades = [(t.side, t.qty) for t in store.load_transactions() if parking.is_parking(t)]
        assert trades == ([("SELL", 100.0)] if sold else []), name
        assert [r["symbol"] for r in result["actions_unread"]] == ([] if sold else [etf])
        parked = store.load_latest_digest()["parked"]
        assert (parked["action"], "could not be read" in parked["why"]) == (
            ("sold", False) if sold else ("waiting", True))


def _close(sym, d):
    from core.portfolio.pricing import SessionClose
    return SessionClose(250.0, d, "agree"), d


@pytest.mark.parametrize("source", ["asked now", "stored last evening"])
def test_split_units_are_not_sold_on_a_list_that_holds_no_funds(monkeypatch, tmp_path, source):
    """The units are a fund. 100 bought at Rs 250, a 10:1 split, close Rs 25: they are 1,000
    units worth Rs 25,000. The fund's own list fails and the market's, which holds no fund,
    answers. Before, 100 units were sold for Rs 2,500 and the run named nothing."""
    import core.portfolio.autopilot as ap
    from core.portfolio.pricing import SessionClose
    monkeypatch.setattr(settings, "PORTFOLIO_PARK_IDLE_CASH_IN_INDEX", False)
    monkeypatch.setattr(ap, "session_close", lambda s, d: (SessionClose(25.0, d, "agree"), d))
    monkeypatch.setattr(ap, "symbol_identity_issue", lambda s, d: "")
    etf = parking.PARK_SYMBOL
    units = Holding(symbol=etf, sector="index", qty=100, avg_buy_price=250.0, adj_avg_price=250.0,
                    adj_qty=100, buy_date="2026-10-01")
    store = _world(monkeypatch, tmp_path, closes={"EEE": 1000.0, etf: 25.0}, parked=units)
    _answers(monkeypatch, stock={"EEE": [], etf: DOWN},
             market=[OTHER, MEETING] if source == "asked now" else DOWN)
    if source == "stored last evening":
        _stored([OTHER, MEETING])
    result = _run()
    assert [t.side for t in store.load_transactions() if parking.is_parking(t)] == []
    assert [r["symbol"] for r in result["actions_unread"]] == [etf]
    assert store.load().parked.adj_qty == 100.0
    assert pipeline_status(result) == "partial"


# -- What it says --------------------------------------------------------------------------------

def test_the_exit_record_uses_no_price_level_on_an_unread_list():
    """The level is in the dive's rupees; whether the close is too is not known."""
    holding = _holding("AAA", 500.0, sessions=20)
    ideas = [_idea("AAA", 455.0, dived="2026-10-05")]
    from core.portfolio.corp_actions import action_record
    record = action_record([DIVIDEND_AUG], "AAA")
    assert xs.exit_evidence(holding, D, ideas=ideas, actions=record).invalidation_level == 455.0
    evidence = xs.exit_evidence(holding, D, ideas=ideas, actions=record, actions_unread="no answer")
    assert (evidence.invalidation_level, evidence.invalidation_level_at_dive) == (0.0, 455.0)
    assert any("no answer" in gap for gap in evidence.gaps)


@pytest.mark.parametrize("answered", [False, True])
def test_the_exit_record_of_an_unread_day_holds_no_price_level(monkeypatch, tmp_path, answered):
    """Through the pipeline: the idea, dived after the buy, puts the level at Rs 455. On a day
    nobody read the actions, the close may be in new shares and the level in old ones."""
    store = _world(monkeypatch, tmp_path, closes={"EEE": 990.0})
    monkeypatch.setattr("core.discovery.shelf.ShelfStore.load", lambda self: Shelf(
        ideas=[_idea("EEE", 455.0, dived="2026-10-05")]))
    _answers(monkeypatch, stock=[] if answered else DOWN)
    _run()
    row = next(r for r in store.load_exit_shadow() if r["symbol"] == "EEE")
    evidence = row["evidence"]
    assert evidence["invalidation_level_at_dive"] == 455.0
    assert evidence["invalidation_level"] == (455.0 if answered else 0.0)
    assert any("could not be read" in gap for gap in evidence["gaps"]) is not answered


def test_the_screen_says_why_nothing_was_done(monkeypatch, tmp_path):
    store = _world(monkeypatch, tmp_path)
    _answers(monkeypatch)
    _run()
    row = next(r for r in store.load_latest_digest()["holdings"] if r["symbol"] == "EEE")
    plain = row["plain"]
    assert words.check_parts(plain) == ""
    said = " ".join(str(plain[k]) for k in words.PARTS)
    assert "bonus" in said and "split" in said and "none of our selling rules" not in said
    assert "48" not in said                       # the loss it cannot vouch for is not told


def test_the_audit_line_is_ours_and_gives_no_loss(monkeypatch):
    def model(*a, **k):
        raise AssertionError("the model was asked")
    monkeypatch.setattr(narrator, "get_llm_client", model)
    monkeypatch.setattr(settings, "ADVISOR_NARRATE", True)
    signals = _signals("AAA", close=520.0, pnl=-48.0, actions_unread="NSE did not answer")
    said = narrator.narrate(decide(signals, _holding("AAA"), "balanced"), signals)
    assert said.startswith("HOLD") and "48" not in said and "thesis intact" not in said
    assert "split" in said and "bonus" in said


# -- The list itself -----------------------------------------------------------------------------

class _Market(_Nse):
    """NSE's whole-market answers: one dividend on the 15th of each month asked for, and none
    for a request ending on a day in `silent`."""
    silent: tuple = ()

    def actions(self, segment="equities", symbol=None, from_date=None, to_date=None):
        a, b = from_date.date(), to_date.date()
        self.asked.append((a, b))
        days = [date(y, m, 15) for y in range(a.year, b.year + 1) for m in range(1, 13)]
        return [] if b in self.silent else [
            {"symbol": "ZZZ", "series": "EQ", "subject": "Dividend - Rs 2 Per Share",
             "exDate": d.strftime("%d-%b-%Y"), "comp": "not kept"} for d in days if a <= d <= b]


def test_the_market_is_asked_for_a_year_or_more_in_requests_of_two_months_to_a_year(monkeypatch):
    nse = _Market()
    monkeypatch.setattr(cal, "_make_nse_client", lambda: nse)
    listed, why = cal.actions_between(THURSDAY, D)            # bought yesterday
    assert why == "" and (listed.covers_from, listed.covers_to) == ("2025-10-24", "2026-10-23")
    assert nse.asked == [(date(2025, 10, 24), D)]
    nse.asked.clear()
    listed, _ = cal.actions_between(date(2024, 10, 20), D)    # two years and four days ago
    assert nse.asked[0][0] == date(2024, 10, 20) and nse.asked[-1][1] == D
    assert all(60 <= (b - a).days < 365 for a, b in nse.asked) and len(nse.asked) == 3
    assert all((later[0] - earlier[1]).days <= 1        # no day between two requests
               for earlier, later in zip(nse.asked, nse.asked[1:]))
    days = [r["exDate"] for r in listed.rows]                 # 15 Nov 2024 to 15 Oct 2026
    assert len(days) == len(set(days)) == 24


def test_one_silent_request_of_several_fails_the_whole_read(monkeypatch):
    """The last days came back empty: a bonus in them would go unseen."""
    nse = _Market()
    nse.silent = (D,)
    monkeypatch.setattr(cal, "_make_nse_client", lambda: nse)
    listed, why = cal.actions_between(date(2024, 10, 20), D)
    assert listed is None and "could not be read" in why
