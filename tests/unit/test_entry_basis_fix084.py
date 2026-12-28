"""
tests/unit/test_entry_basis_fix084.py
=====================================
FIX-084: a shelf idea's price line, stored before a bonus or a split, is
converted before a buy is set against it.

The rule, checked apart from the code that applies it: a bonus of `new` shares
for `held` divides every earlier price by (new + held) / held, and a split from
face value `a` to `b` by a / b. An idea's three prices (the band's two ends and
the invalidation level) are in the rupees of its deep dive, the close in those
of its session, so the prices are divided by every ratio that went ex after the
dive and on or before the session. When that cannot be told, nothing is bought.

The figures are the card's. The dive at Rs 1,000 on Mon 29 Jun 2026 gives the
band Rs 970 to Rs 1,020 and the level Rs 850; the session is Mon 13 Jul, ten
sessions later; the action goes ex on Wed 8 Jul, three before it.
  1:10 bonus: / 1.1 = Rs 881.82 to Rs 927.27, level Rs 772.73; a close of
  Rs 1,000 is 1,000 / 927.2727 - 1 = 7.8% above the band.
  1:1 bonus: / 2 = Rs 485 to Rs 510, level Rs 425; a close of Rs 500 is inside.

NSE's list for the whole market never names a small company (SME; measured on
26 Dec 2026), so its silence says "no change" only of a main-board company.
"""
from __future__ import annotations

import json
import random
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from backend.shared.schemas.portfolio import AdviceRecord, AppliedCorpAction, WatchlistItem
from core.config import settings
from core.discovery import candidates as cands_mod
from core.portfolio import autopilot as ap
from core.portfolio import cases as C
from core.portfolio import entry_basis as eb
from core.portfolio import exit_shadow as xs
from core.portfolio import explain, sizing
from core.portfolio import plain_words as words
from core.portfolio.corp_actions import action_record
from core.portfolio.pricing import SessionClose
from services.data.fetchers import bhavcopy, corporate_events
from services.data.fetchers import corporate_action_list as cal
from tests.unit.test_corp_actions_unread_fix075 import DOWN, _Nse, _Turns
from tests.unit.test_deploy_idle_cash_sa049 import (D, _h, _idea, _outcomes, _pinned,  # noqa: F401
                                                    _pipeline_world, _prices, _run, _store)
from tests.unit.test_plain_reasons_pr007 import buy, case, explained, holding, parts_text, rec
from tests.unit.test_price_view_fix034 import COLUMNS, _list

REAL = {name: getattr(eb, name) for name in ("listed_actions", "rows_of_unnamed")
        if hasattr(eb, name)}                # before conftest's stubs are applied
DIVED = "2026-06-29"
OTHER = {"symbol": "ZZZ", "series": "EQ", "subject": "Dividend - Rs 2 Per Share",
         "exDate": "01-Jul-2026"}
# What NSE's stored listing says each stock is: SMALL trades on the small-company board.
LISTING = {code: {"series": "EQ", "isin": "INE000A01010"}
           for code in ("NEWX", "NEWXY", "RUNX", "OLDX", "CANBK", *(f"I{i}" for i in range(8)))}
LISTING["SMALL"] = {"series": "SM", "isin": "INE01WM01018"}


@pytest.fixture(autouse=True)
def _the_real_reader(monkeypatch, tmp_path):
    for name, real in REAL.items():
        monkeypatch.setattr(eb, name, real)
    listing = tmp_path / "nse_listing.json"
    listing.write_text(json.dumps({"as_of": "2026-07-13", "securities": LISTING}))
    monkeypatch.setattr(bhavcopy, "_listing_path", lambda: listing)


def _row(subject, ex="08-Jul-2026", symbol="NEWX"):
    return {"symbol": symbol, "series": "EQ", "subject": subject, "exDate": ex}


def _nse_lists(monkeypatch, *rows, market=None, own=DOWN):
    """NSE's list for the whole market answers with `rows` (and another stock's dividend, as it
    always lists something), or with `market` as it is; NSE asked for one stock, with `own`."""
    nse = _Nse(stock=own, market=[OTHER, *rows] if market is None else market)
    monkeypatch.setattr(cal, "_make_nse_client", lambda: nse)
    monkeypatch.setattr(corporate_events, "_make_nse_client", lambda: nse)
    return nse


def _newx(symbol="NEWX", dived=DIVED, **kw):
    return _idea(symbol, 1000.0, dived=dived, lo=970.0, hi=1020.0, inval=850.0, **kw)


def _switch_into(symbol="NEWX", sold="AAA", close=100.0):
    return AdviceRecord(date=D.isoformat(), user_id="u", symbol=sold, verdict="SWITCH",
                        close=close, unrealised_pnl_pct=-9.0, stop_pct=8.0, confidence=0.4,
                        switch_candidate=symbol, triggers=["stop_breach"], rationale_hash="h1")


def _by_switch(tmp_path, monkeypatch, close, idea=None, **kw):
    """AAA (500 x Rs 100) is sold for the idea at `close`: (the BUY's rows, why not)."""
    monkeypatch.setattr(settings, "AUTOPILOT_DEPLOY_IDLE_CASH", False)
    idea = idea or _newx()
    store = _store(tmp_path, [_h("AAA", 500, 100.0, "it_sector")], cash=950_000.0)
    _prices(monkeypatch, {idea.symbol: close})
    txns = ap.execute_advice(store, store.load(), [_switch_into(idea.symbol)], {"AAA": 100.0}, D,
                             sector_lookup={idea.symbol: idea.sector},
                             shelf_index={idea.symbol: idea}, **kw)
    sell = next(t for t in txns if t.side == "SELL")
    return [t for t in txns if t.side == "BUY"], ap.switch_skip_reason(sell.note), store


def _by_cash(tmp_path, monkeypatch, close, idea=None):
    """The idea is offered to idle cash at `close`: (the BUY's rows, why not)."""
    idea = idea or _newx()
    store = _store(tmp_path, [], cash=1_000_000.0)
    _prices(monkeypatch, {idea.symbol: close})
    txns, record = _run(store, [idea], {})
    return [t for t in txns if t.side == "BUY"], _outcomes(record)[idea.symbol][1], store


PATHS = pytest.mark.parametrize("path", [_by_switch, _by_cash], ids=["switch", "idle cash"])


@PATHS
def test_a_price_run_up_before_a_bonus_is_not_inside_the_old_band(path, tmp_path, monkeypatch):
    """Rs 1,100 before the 1:10 bonus is Rs 1,000 after it: 7.8% above the band in today's
    rupees, though it sits inside the stored Rs 970 to Rs 1,020."""
    _nse_lists(monkeypatch, _row("Bonus 1:10"))
    bought, why, store = path(tmp_path, monkeypatch, 1000.0)
    assert bought == []
    assert "7.8% above entry band (₹881.82–₹927.27, " in why
    assert "₹970–₹1,020 at the dive, adjusted for the bonus ex 2026-07-08 (÷1.1)" in why
    assert store.load().cash_deployable == 1_000_000.0 and store.load().holdings == []


@PATHS
def test_a_price_halved_by_a_bonus_is_bought(path, tmp_path, monkeypatch):
    """Rs 500 after a 1:1 bonus is the dive's own Rs 1,000, not a fall through Rs 850."""
    _nse_lists(monkeypatch, _row("Bonus 1:1"))
    bought, why, store = path(tmp_path, monkeypatch, 500.0)
    assert [(t.symbol, t.price) for t in bought] == [("NEWX", 500.0)], why
    assert [h.symbol for h in store.load().holdings] == ["NEWX"]


# ---------------------------------------------------------------------------
# What NSE lists, by day and by kind
# ---------------------------------------------------------------------------

SPLIT = "Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share"
# (NSE's rows, a close, is it bought there, words of the refusal or of the BUY's note)
LISTED = {
    "a split of 10 into 2 (5 for 1)": ([_row(SPLIT)], 200.0, True, ""),
    "the same split, the price run up": (
        [_row(SPLIT)], 220.0, False, "7.8% above entry band (₹194–₹204, ₹970–₹1,020 at the dive, "
                                     "adjusted for the split ex 2026-07-08 (÷5))"),
    "two actions, 2 x 5": ([_row("Bonus 1:1", "02-Jul-2026"), _row(SPLIT)], 100.0, True, ""),
    "two actions, below the level of 85": (
        [_row("Bonus 1:1", "02-Jul-2026"), _row(SPLIT)], 85.0, False,
        "at or below its invalidation level ₹85 (₹850 at the dive, adjusted for the bonus ex "
        "2026-07-02 (÷2), the split ex 2026-07-08 (÷5)); the idea's case no longer holds"),
    "cheaper than planned, in today's rupees": (
        [_row("Bonus 1:1")], 460.0, True,
        "5.2% below entry band (₹485–₹510, ₹970–₹1,020 at the dive, adjusted for the bonus ex "
        "2026-07-08 (÷2)): cheaper than planned"),
    "ex before the dive": ([_row("Bonus 1:1", "26-Jun-2026")], 1000.0, True, ""),
    "ex on the dive day": (
        [_row("Bonus 1:1", "29-Jun-2026")], 1000.0, False, "went ex on the dive day, 2026-06-29"),
    "ex on the session": ([_row("Bonus 1:1", "13-Jul-2026")], 500.0, True, ""),
    "ex after the session": ([_row("Bonus 1:1", "14-Jul-2026")], 1000.0, True, ""),
    "a dividend moves no price line": (
        [_row("Interim Dividend - Rs 5 Per Share")], 1000.0, True, ""),
    "a rights issue": ([_row("Rights 1:5 @ Premium Rs 90/-")], 1000.0, False,
                       "a rights issue went ex on 2026-07-08"),
    "a demerger": ([_row("Demerger")], 1000.0, False, "a demerger went ex on 2026-07-08"),
    "a row nobody can read": ([_row("Bonus Preference Shares 21:1")], 1000.0, False,
                              "that could not be read"),
    "another stock's bonus": ([_row("Bonus 1:1", symbol="NEWXY")], 1000.0, True, ""),
}


@PATHS
@pytest.mark.parametrize("listed", LISTED)
def test_what_nse_lists_decides_the_buy(listed, path, tmp_path, monkeypatch):
    rows, close, bought, said = LISTED[listed]
    _nse_lists(monkeypatch, *rows)
    buys, why, _store_ = path(tmp_path, monkeypatch, close)
    assert [t.symbol for t in buys] == (["NEWX"] if bought else []), why
    assert said in (buys[0].note if bought else why)
    # The row that says what a SWITCH's money did agrees with the executor.
    lands = xs.switch_buy_lands(SessionClose(close, D, "agree"), D, _newx())
    assert lands is bought


@PATHS
def test_an_alias_is_looked_up_under_nses_own_code(path, tmp_path, monkeypatch):
    """The registry's CANARABANK is CANBK on NSE's list."""
    monkeypatch.setenv("INSTRUMENT_REGISTRY_PATH", str(
        Path(__file__).resolve().parents[2] / "config" / "instruments.yaml"))
    nse = _nse_lists(monkeypatch, _row("Bonus 1:1", symbol="CANBK"))
    bought, why, _ = path(tmp_path, monkeypatch, 500.0, idea=_newx("CANARABANK"))
    assert [t.symbol for t in bought] == ["CANARABANK"], why
    assert len(nse.asked) == 1


def test_two_price_bases_in_the_registry_are_not_compared(tmp_path, monkeypatch):
    """A demerger the registry records and NSE's list does not show."""
    _nse_lists(monkeypatch)
    monkeypatch.setattr(xs, "registry_break", lambda symbol, start, until: (
        f"the instrument registry says the basis changed ({start} to {until})"))
    bought, why, _ = _by_cash(tmp_path, monkeypatch, 1000.0)
    assert bought == [] and "says the basis changed (2026-06-29 to 2026-07-13)" in why


def test_a_close_at_the_top_of_a_converted_band_is_inside_it(monkeypatch):
    """133.10 / 1.1 is 121, and by the ratio's inverse in floating point 120.99999999999999. The
    level: 110 / 1.1 is 100, at which nothing is bought."""
    _nse_lists(monkeypatch, _row("Bonus 1:10"))
    idea = _idea("NEWX", 130.0, dived=DIVED, lo=126.5, hi=133.1, inval=110.0)
    band = eb.EntryBands(D)(idea)
    assert sizing.entry_check(121.0, band) == (True, "")
    assert sizing.entry_check(121.01, band)[0] is False
    assert sizing.entry_check(100.0, band)[0] is False and sizing.entry_check(100.01, band)[0]


@pytest.mark.parametrize("seed", range(40))
def test_random_actions_convert_the_line_by_every_ratio_between(seed, monkeypatch):
    """Against exact fractions: the ratios ex after the dive and by the session, no other; an
    action on the dive day leaves the basis unknown."""
    rng = random.Random(seed)
    for _ in range(10):
        dived = D - timedelta(days=rng.randint(1, 30))
        rows, factor, on_dive_day = [], Fraction(1), False
        for ex in sorted(rng.sample(range(-35, 6), rng.randint(0, 3))):
            day = D + timedelta(days=ex)
            if rng.random() < 0.5:
                new, held = rng.randint(1, 5), rng.randint(1, 10)
                ratio, said = Fraction(new + held, held), f"Bonus {new}:{held}"
            else:
                old, now = rng.choice([(10, 1), (10, 2), (10, 5), (5, 1), (2, 1)])
                ratio = Fraction(old, now)
                said = f"Face Value Split (Sub-Division) - From Rs {old}/- Per Share To Rs " \
                       f"{now}/- Per Share"
            rows.append(_row(said, f"{day:%d-%b-%Y}"))
            on_dive_day = on_dive_day or day == dived
            if dived < day <= D:
                factor *= ratio
        _nse_lists(monkeypatch, *rows)
        price = Fraction(rng.randint(5_000, 500_000), 100)
        lo, hi, inval = (round(float(price * m), 2) for m in
                         (Fraction(97, 100), Fraction(102, 100), Fraction(85, 100)))
        idea = _idea("NEWX", 1.0, dived=dived.isoformat(), lo=lo, hi=hi, inval=inval)
        stored = idea.model_dump()
        band = eb.EntryBands(D)(idea)
        assert idea.model_dump() == stored            # the case writer converts it again
        if on_dive_day:
            assert band.gap and sizing.entry_check(float(price), band)[0] is False
            continue
        assert band.gap == ""
        for close_ in (float(price), float(price / factor), float(price / factor) * 1.05,
                       float(price / factor) * 0.8, float(price / factor) * 0.9):
            exact = Fraction(str(inval)) / factor < Fraction(close_) <= Fraction(str(hi)) / factor
            assert sizing.entry_check(close_, band)[0] is exact, (rows, dived, close_, band)


# ---------------------------------------------------------------------------
# No answer from NSE: no new position, and the reason is on the record
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mode", ["record", "enforce"])
@PATHS
def test_without_nses_list_no_position_opens(path, mode, tmp_path, monkeypatch):
    """The close sits inside the stored band and may still be another basis's."""
    monkeypatch.setattr(settings, "DECISION_GATE_MODE", mode)
    nse = _nse_lists(monkeypatch, market=DOWN)
    bought, why, store = path(tmp_path, monkeypatch, 1000.0)
    assert bought == [] and store.load().cash_deployable == 1_000_000.0
    assert "its planned price range cannot be set against this close: the whole market's list " \
           "could not be read (ConnectionError), and none is stored" in why
    assert words.plain_skip(why) == \
        "we could not check whether a share split or bonus had changed its price"
    assert len(nse.asked) == 2                        # asked twice, once for the whole run
    assert xs.switch_buy_lands(SessionClose(1000.0, D, "agree"), D, _newx()) is False


def test_the_days_record_says_the_data_could_not_be_checked(tmp_path, monkeypatch):
    _nse_lists(monkeypatch, market=DOWN)
    store = _store(tmp_path, [], cash=1_000_000.0)
    _prices(monkeypatch, {"NEWX": 1000.0})
    _txns, record = _run(store, [_newx()], {})
    assert _outcomes(record)["NEWX"][0] == "gate"
    assert explain.held_back_clause(record["ideas"]) == "1 idea had data we could not fully check."


def test_an_idea_with_no_readable_date_is_not_bought(monkeypatch):
    _nse_lists(monkeypatch)
    idea = SimpleNamespace(symbol="NEWX", entry_low=970.0, entry_high=1020.0,
                           invalidation_level=850.0, dived="", source_screen_date="", added="?")
    allowed, why = sizing.entry_check(1000.0, eb.EntryBands(D)(idea))
    assert allowed is False and "the day of its deep dive cannot be read" in why


def test_a_reader_that_breaks_costs_the_buy_and_never_the_sale(tmp_path, monkeypatch):
    def broken(first, on):
        raise RuntimeError("no")
    monkeypatch.setattr(eb, "listed_actions", broken)
    bought, why, store = _by_switch(tmp_path, monkeypatch, 1000.0)
    assert bought == [] and "NSE's list failed (RuntimeError)" in why
    assert [t.side for t in store.load_transactions()] == ["SELL"]


def test_a_code_that_cannot_be_resolved_costs_the_buy_and_never_the_sale(tmp_path, monkeypatch):
    _nse_lists(monkeypatch)

    def broken(ticker, on=None):
        raise ValueError("registry")
    monkeypatch.setattr("backend.shared.data.fetchers.symbol_resolver.nse_symbol", broken)
    bought, why, store = _by_switch(tmp_path, monkeypatch, 1000.0)
    assert bought == [] and "its price basis could not be worked out (ValueError)" in why
    assert [t.side for t in store.load_transactions()] == ["SELL"]


# ---------------------------------------------------------------------------
# A stock the whole market's list does not name
# ---------------------------------------------------------------------------

BEFORE = _row("Annual General Meeting", "01-Jun-2026", "SMALL")
# (NSE's own list for SMALL, a close, is it bought there, words of the refusal)
OWN = {
    "empty, as for a small company that had a bonus": (
        [], 1000.0, False, "NSE's own list for SMALL is empty, as it is for a small company that "
                           "had a bonus"),
    "not read": (DOWN, 1000.0, False, "NSE's own list for SMALL could not be read "
                                      "(ConnectionError)"),
    "a 1:1 bonus": ([BEFORE, _row("Bonus 1:1", symbol="SMALL")], 500.0, True, ""),
    "a 1:1 bonus, the price run up": (
        [BEFORE, _row("Bonus 1:1", symbol="SMALL")], 1000.0, False, "96.1% above entry band"),
    "rows, and no change": ([BEFORE], 1000.0, True, ""),
    "rows from after the dive alone": (
        [_row("Bonus 1:1", symbol="SMALL")], 500.0, False, "NSE's list read today starts "
                                                          "2026-07-08"),
}


@PATHS
@pytest.mark.parametrize("own", OWN)
def test_a_small_company_is_asked_for_by_itself(own, path, tmp_path, monkeypatch):
    """The whole market's list answers and holds no small company, so its silence is no answer:
    a 1:1 bonus of SMALL would leave a run-up to Rs 1,000 inside the band of Rs 970 to 1,020."""
    rows, close, bought, said = OWN[own]
    nse = _nse_lists(monkeypatch, own={"SMALL": rows})
    buys, why, _store_ = path(tmp_path, monkeypatch, close, idea=_newx("SMALL"))
    assert [t.symbol for t in buys] == (["SMALL"] if bought else []), why
    assert said in why
    assert nse.asked.count("SMALL") == 1 and len(nse.market_reads) == 1
    assert xs.switch_buy_lands(SessionClose(close, D, "agree"), D, _newx("SMALL")) is bought


@pytest.mark.parametrize("symbol, listing, asked", [
    ("NEWX", LISTING, []),                         # on the main board: the market's list has all
    ("NEWX", {}, ["NEWX"]),                        # no listing on this box: nobody knows
    ("FRESH", LISTING, ["FRESH"])], ids=["main board", "no listing", "not in the listing"])
def test_only_a_main_board_companys_silence_is_an_answer(symbol, listing, asked, monkeypatch):
    nse = _nse_lists(monkeypatch, own={})
    monkeypatch.setattr(bhavcopy, "load_listing", lambda: listing or None)
    band = eb.EntryBands(D)(_newx(symbol))
    assert bool(band.gap) is bool(asked) and sizing.entry_check(1000.0, band)[0] is not bool(asked)
    assert [a for a in nse.asked if isinstance(a, str)] == asked


def test_a_stock_the_markets_list_names_needs_no_listing(monkeypatch):
    nse = _nse_lists(monkeypatch, _row("Bonus 1:1", symbol="FRESH"))
    assert eb.EntryBands(D)(_newx("FRESH")).entry_high == 510.0
    assert [a for a in nse.asked if isinstance(a, str)] == []


def test_a_small_companys_own_list_is_read_with_the_markets_and_once(monkeypatch):
    """Before the lock, for every idea of the run, the earlier-dived one's list first: an answer
    or a failure stands for the whole run."""
    nse = _nse_lists(monkeypatch, own={"SMALL": [], "TINY": DOWN})
    now = [0.0]
    monkeypatch.setattr(cal, "_now", lambda: now[0])
    bands = eb.EntryBands(D)
    bands.read([_newx(), _newx("SMALL", dived="2026-07-06"), _newx("TINY")])
    bands.read([_newx("SMALL", dived="2026-07-06"), _newx("LATER", dived="2026-07-06")])
    said = ["SMALL", "TINY", "LATER"]
    assert [a for a in nse.asked if isinstance(a, str)] == said
    now[0] = 10_000.0                                # long after a failure may be asked again
    assert [bool(bands(_newx(s)).gap) for s in ["NEWX", *said]] == [False, True, True, True]
    assert [a for a in nse.asked if isinstance(a, str)] == said and len(nse.market_reads) == 1


# ---------------------------------------------------------------------------
# How often NSE is asked
# ---------------------------------------------------------------------------

def test_the_list_is_asked_for_once_and_again_only_for_an_earlier_dive(monkeypatch):
    asked = []

    def listed(first, on):
        asked.append(first.isoformat())
        return {"NEWX": [_row("Bonus 1:1")]}, first.isoformat(), ""
    monkeypatch.setattr(eb, "listed_actions", listed)
    bands = eb.EntryBands(D)
    bands.read([])
    bands.read([_newx(dived="2026-07-06"), _newx("OLDX")])
    bands.read([_newx()])
    assert (bands(_newx()).entry_high, bands(_newx("OLDX")).entry_high) == (510.0, 1020.0)
    assert bands(None) is None and asked == ["2026-06-29"]
    assert bands(_newx(dived="2026-06-20")).entry_high == 510.0
    assert asked == ["2026-06-29", "2026-06-20"]


def test_the_first_buy_asks_for_the_whole_runs_ideas(monkeypatch):
    """With no `read` before it (a caller that passes no bands), the first idea judged was dived
    last: NSE is asked once, from the earliest dive of the run, not again at the next buy."""
    asked = []

    def listed(first, on):
        asked.append(first.isoformat())
        return {"NEWX": [_row("Bonus 1:1")]}, first.isoformat(), ""
    monkeypatch.setattr(eb, "listed_actions", listed)
    late, early = _newx(dived="2026-07-06"), _newx("OLDX")
    bands = eb.EntryBands(D, [late, early])
    assert (bands(late).entry_high, bands(early).entry_high) == (510.0, 1020.0)
    assert asked == ["2026-06-29"]


def test_an_earlier_list_that_fails_leaves_the_one_read(monkeypatch):
    """A second portfolio's idea was dived earlier and NSE no longer answers: that idea is not
    bought, the first portfolio's still are, and NSE is not asked a third time."""
    asked = []

    def listed(first, on):
        asked.append(first.isoformat())
        if len(asked) > 1:
            return None, "", "no answer"
        return {"NEWX": [_row("Bonus 1:1")]}, first.isoformat(), ""
    monkeypatch.setattr(eb, "listed_actions", listed)
    bands = eb.EntryBands(D)
    assert bands(_newx()).entry_high == 510.0
    for _ in range(2):
        assert "NSE's list read today starts 2026-06-29" in bands(_newx(dived="2026-06-20")).gap
        assert bands(_newx()).entry_high == 510.0
    assert len(asked) == 2


def test_a_failed_list_is_not_asked_for_again_by_the_next_buy(monkeypatch):
    nse = _nse_lists(monkeypatch, market=_Turns([DOWN, DOWN, [OTHER], [OTHER]]))
    bands = eb.EntryBands(D, [_newx(), _newx("OLDX")])
    assert bands(_newx()).gap and bands(_newx("OLDX")).gap and len(nse.asked) == 2


def test_a_run_asks_nse_once_and_before_any_lock(tmp_path, monkeypatch):
    """The real pipeline, two portfolios, idle cash on, one NSE client for the run: NEWX (1:1
    bonus, close Rs 500) is bought by both and RUNX (1:10 bonus, close Rs 1,000) by neither."""
    import core.portfolio.pipeline as pipeline
    from core.portfolio.store import PortfolioStore
    monkeypatch.setattr(ap, "_today_ist", lambda: D)
    ideas = [_newx(conviction=0.8), _newx("RUNX", conviction=0.9)]
    first, _ = _pipeline_world(tmp_path, monkeypatch, [], 1_000_000.0, ideas,
                               {"NEWX": 500.0, "RUNX": 1000.0})
    second = _store(tmp_path, [], cash=1_000_000.0, name="v")
    monkeypatch.setattr(pipeline, "active_user_ids", lambda: ["u", "v"])
    nse = _nse_lists(monkeypatch, _row("Bonus 1:1"), _row("Bonus 1:10", symbol="RUNX"))
    held, asked_under_lock = [], []
    real_lock, real_ask = PortfolioStore.locked, nse.actions

    def locked(self):
        inner = real_lock(self)

        class Seen:
            def __enter__(self):
                held.append(1)
                return inner.__enter__()

            def __exit__(self, *exc):
                held.pop()
                return inner.__exit__(*exc)
        return Seen()

    def ask(*a, **k):
        asked_under_lock.append(bool(held))
        return real_ask(*a, **k)
    monkeypatch.setattr(PortfolioStore, "locked", locked)
    nse.actions = ask
    assert pipeline.run_post_review_pipeline(D)["status"] == "completed"
    for store in (first, second):
        assert [(t.symbol, t.price) for t in store.load_transactions()] == [("NEWX", 500.0)]
        why = _outcomes(store.load_latest_digest()["deployment"])["RUNX"]
        assert why[0] == "band" and why[1].startswith("7.8% above entry band (₹881.82–₹927.27, ")
    assert asked_under_lock == [False]


def test_a_switchs_buy_in_the_pipeline_is_judged_by_the_same_band(tmp_path, monkeypatch):
    """Idle cash off: the run still reads the list before the lock for a SWITCH, and passes the
    same bands to the shadow row and to the executor. A holding's words get what NSE listed
    for it that day."""
    import core.portfolio.pipeline as pipeline
    monkeypatch.setattr(ap, "_today_ist", lambda: D)
    monkeypatch.setattr(settings, "AUTOPILOT_DEPLOY_IDLE_CASH", False)
    _pipeline_world(tmp_path, monkeypatch, [_h("AAA", 500, 100.0, "it_sector")], 950_000.0,
                    [_newx()], {"AAA": 100.0, "NEWX": 1000.0})
    nse = _nse_lists(monkeypatch, _row("Bonus 1:10"))
    monkeypatch.setattr(pipeline, "gated_decide", lambda *a, **k: (_switch_into(), []))
    seen, real_run = {}, ap.execute_advice

    def execute(*a, **k):
        seen["bands"], seen["asked"] = k["bands"], len(nse.asked)
        seen["txns"] = real_run(*a, **k)
        return seen["txns"]
    monkeypatch.setattr(ap, "execute_advice", execute)
    lands = []
    real_lands = xs.switch_buy_lands
    monkeypatch.setattr(xs, "switch_buy_lands", lambda *a, **k: (
        lands.append((k["bands"], real_lands(*a, **k))) or lands[-1][1]))
    real_row = xs.shadow_row
    monkeypatch.setattr(xs, "shadow_row", lambda **k: (
        k["switch_lands"]("NEWX"), real_row(**k))[1])
    listed_for_aaa, contexts, real_context = action_record([OTHER], "AAA"), [], explain.Context
    monkeypatch.setattr(pipeline, "sync_corp_actions", lambda s, d: {
        "applied": 0, "records": {"AAA": listed_for_aaa}, "unread": {}})
    monkeypatch.setattr(explain, "Context", lambda **k: contexts.append(k) or real_context(**k))
    pipeline.run_post_review_pipeline(D)
    assert [k["actions"] for k in contexts if k] == [listed_for_aaa]
    assert [t.side for t in seen["txns"]] == ["SELL"]
    assert "7.8% above entry band" in ap.switch_skip_reason(seen["txns"][0].note)
    assert seen["asked"] == len(nse.asked) == 1
    assert [answer for _bands, answer in lands] == [False]
    assert lands[0][0] is seen["bands"]


def test_a_switch_with_no_exit_record_still_reads_before_the_lock(tmp_path, monkeypatch):
    """Idle cash off, and the exit record broke before it asked whether the switch lands: the run
    reads NSE's list itself, before the portfolio's lock."""
    import core.portfolio.pipeline as pipeline
    from core.portfolio.store import PortfolioStore
    monkeypatch.setattr(ap, "_today_ist", lambda: D)
    monkeypatch.setattr(settings, "AUTOPILOT_DEPLOY_IDLE_CASH", False)
    _pipeline_world(tmp_path, monkeypatch, [_h("AAA", 500, 100.0, "it_sector")], 950_000.0,
                    [_newx()], {"AAA": 100.0, "NEWX": 500.0})
    nse = _nse_lists(monkeypatch, _row("Bonus 1:1"))
    monkeypatch.setattr(pipeline, "gated_decide", lambda *a, **k: (_switch_into(), []))

    def broken(**k):
        raise RuntimeError("no row today")
    monkeypatch.setattr(xs, "shadow_row", broken)
    asked_by_then, real = [], ap.execute_advice
    monkeypatch.setattr(ap, "execute_advice", lambda *a, **k: (
        asked_by_then.append(len(nse.asked)), real(*a, **k))[1])
    pipeline.run_post_review_pipeline(D)
    bought = [(t.symbol, t.price) for t in
              PortfolioStore("u", str(tmp_path / "pf")).load_transactions() if t.side == "BUY"]
    assert bought == [("NEWX", 500.0)] and asked_by_then == [1] and len(nse.asked) == 1


def test_the_exit_record_asks_for_every_idea_of_the_run(tmp_path, monkeypatch):
    """The exit record asks first, about the switch's own destination, dived on 6 Jul. The other
    idea was dived on 29 Jun: NSE is asked once, from 29 Jun, and not again for idle cash."""
    import core.portfolio.pipeline as pipeline
    monkeypatch.setattr(ap, "_today_ist", lambda: D)
    _pipeline_world(tmp_path, monkeypatch, [_h("AAA", 500, 100.0, "it_sector")], 950_000.0,
                    [_newx(dived="2026-07-06"), _newx("OLDX")],
                    {"AAA": 100.0, "NEWX": 1000.0, "OLDX": 1000.0})
    asked, real_row = [], xs.shadow_row

    def listed(first, on):
        asked.append(first.isoformat())
        return {}, first.isoformat(), ""
    monkeypatch.setattr(eb, "listed_actions", listed)
    monkeypatch.setattr(pipeline, "gated_decide", lambda *a, **k: (_switch_into(), []))
    lands = []
    monkeypatch.setattr(xs, "shadow_row", lambda **k: (
        lands.append(k["switch_lands"]("NEWX")), real_row(**k))[1])
    pipeline.run_post_review_pipeline(D)
    assert lands == [True] and asked == [DIVED]


# ---------------------------------------------------------------------------
# A watchlist BUY: its band is made at every review, from the closes its analysis could read
# (the cases of the fresh review, 27 Dec 2026)
# ---------------------------------------------------------------------------

def _watchlist(monkeypatch, ex, run_at, before, after):
    for name, value in {"DISCOVERY_STALE_DAYS": 60, "DISCOVERY_REDIVE_AFTER_DAYS": 30,
                        "DISCOVERY_MIN_CONVICTION": 0.55}.items():
        monkeypatch.setattr(settings, name, value)
    days = [d.date().isoformat() for d in pd.bdate_range(end=D.isoformat(), periods=40)]
    raw = [before if d < ex else after for d in days]
    rows = [{"symbol": "NEWX", "series": "EQ", "date": d, "prev_close": raw[i - 1] if i else c, "open": c,
             "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1000.0, "traded_value_cr": 10.0,
             "delivery_qty": 400.0, "delivery_pct": 40.0} for i, (d, c) in enumerate(zip(days, raw))]
    record = {"ticker": "NEWX", "run_at": run_at, "final_score": 0.80, "verdict": "BUY",
              "investment_thesis": "x", "report_json": json.dumps({"model_verdict": "BUY", "decision_gate": {
                  "status": "actionable", "run_id": "r", "reasons": []}})}
    item = WatchlistItem(symbol="NEWX", sector="pharma", added="2026-06-01", source="user")
    idea, why = cands_mod.watchlist_idea(
        item, D, lambda s, at: record, pd.DataFrame(rows, columns=COLUMNS), {"NEWX": LISTING["NEWX"]},
        {"NEWX": "pharma"}, actions=_list(("NEWX", "Bonus 1:1", ex), fetched_on=D.isoformat()))
    assert why == ""
    return idea


@pytest.mark.parametrize("ex, run_at, stored, bands", [
    # analysed after the ex day: the price view halves the old closes, the band is not halved again
    ("2026-07-08", "2026-07-10T18:00:00", (485.0, 510.0), (485.0, 510.0)),
    # analysed before it: stored in the old rupees though the panel now ends in the new ones
    ("2026-07-08", "2026-06-29T18:00:00", (970.0, 1020.0), (485.0, 510.0)),
    # analysed on the morning of the day before it, from the close before that
    ("2026-07-08", "2026-07-07T04:30:00", (970.0, 1020.0), (485.0, 510.0)),
], ids=["analysed after", "analysed before", "analysed the day before"])
def test_a_watchlist_buys_band_is_halved_once_wherever_its_analysis_lies(ex, run_at, stored, bands, monkeypatch):
    idea = _watchlist(monkeypatch, ex, run_at, 1000.0, 500.0)
    assert (idea.entry_low, idea.entry_high) == stored
    _nse_lists(monkeypatch, _row("Bonus 1:1"))
    band = eb.EntryBands(D)(idea)
    assert (band.entry_low, band.entry_high, band.gap) == (*bands, "")


def test_a_watchlist_analysis_on_the_ex_morning_is_not_guessed(monkeypatch):
    """Analysed at 10:00 on the ex day, from the last close in the old rupees: unknown, refused."""
    idea = _watchlist(monkeypatch, "2026-07-08", "2026-07-08T04:30:00", 1000.0, 500.0)      # stored in UTC: 10:00 IST
    assert idea.entry_high == 1020.0
    _nse_lists(monkeypatch, _row("Bonus 1:1"))
    for close in (500.0, 1000.0):
        ok, why = sizing.entry_check(close, eb.EntryBands(D)(idea))
        assert not ok and "went ex on the dive day, 2026-07-08" in why


# ---------------------------------------------------------------------------
# What must not change
# ---------------------------------------------------------------------------

class _AsStored:
    """The rule before the fix: the idea's own prices, whatever NSE lists."""

    def __call__(self, idea):
        return None if idea is None else SimpleNamespace(
            entry_low=idea.entry_low, entry_high=idea.entry_high,
            invalidation_level=idea.invalidation_level, gap="")


@pytest.mark.parametrize("seed", range(12))
def test_with_nothing_listed_every_buy_is_what_it_was(seed, tmp_path, monkeypatch):
    """Random shelves and closes, a SWITCH and idle cash together: the same trades, notes and
    outcomes as with the prices as stored."""
    rng = random.Random(seed)
    sectors = ["pharma", "chemicals", "capgoods", "fmcg", "realty"]
    ideas, prices = [], {}
    for i in range(rng.randint(1, 8)):
        base = rng.uniform(50, 3000)
        idea = _idea(f"I{i}", base, round(rng.uniform(0.5, 1.0), 2), rng.choice(sectors),
                     dived=(D - timedelta(days=rng.randint(1, 30))).isoformat())
        ideas.append(idea)
        prices[idea.symbol] = round(base * rng.uniform(0.85, 1.1), 2)
    _nse_lists(monkeypatch)
    _prices(monkeypatch, prices)
    switch = _switch_into("I0")

    def run(name, **kw):
        store = _store(tmp_path / name, [_h("AAA", 500, 100.0, "it_sector")], cash=950_000.0)
        report: dict = {}
        txns = ap.execute_advice(store, store.load(), [switch], {"AAA": 100.0}, D,
                                 sector_lookup={i.symbol: i.sector for i in ideas},
                                 shelf_index={i.symbol: i for i in ideas}, report=report, **kw)
        return ([t.model_dump() for t in txns], report["deployment"],
                store.load().model_dump(exclude={"updated_at"}))
    assert run("now") == run("before", bands=_AsStored())


def test_the_case_written_after_the_buy_converts_the_level_once(tmp_path, monkeypatch):
    """Rs 850 at the dive is Rs 425 in the case, not Rs 212.50: the idea the case writer reads
    still holds the dive's own price. ATR 6% of Rs 500 leaves room for it between the stop and
    the noise line."""
    monkeypatch.setattr(settings, "ADVISOR_CASE_WRITE", True)
    days = pd.bdate_range(end=pd.Timestamp(D), periods=60)
    history = pd.DataFrame([(515.0, 485.0, 500.0)] * 60, columns=["High", "Low", "Close"],
                           index=days)
    row = _row("Bonus 1:1")
    _nse_lists(monkeypatch, row)
    idea = _newx()
    bought, why, store = _by_switch(
        tmp_path, monkeypatch, 500.0, idea=idea,
        cases={"history": lambda s: history, "corp_record": lambda s: action_record(
            [_row("Dividend - Rs 1 Per Share", "01-Jun-2026"), row], s),
            "bundle_reader": lambda symbol, as_of, **k: C.build_bundle(symbol, as_of, **{
                "ideas": k.get("ideas", ())}),
            "model": lambda system, user: "", "mcap": lambda s: (None, "")})
    assert bought, why
    (written,) = C.CaseStore("u", str(store._dir.parent)).versions("NEWX")
    assert written.invalidation.price_at_dive == 850.0
    assert written.invalidation.price == 425.0, written.invalidation
    assert (idea.entry_low, idea.entry_high, idea.invalidation_level) == (970.0, 1020.0, 850.0)


# ---------------------------------------------------------------------------
# A top-up's words
# ---------------------------------------------------------------------------

def _applied(kind="bonus", ratio=2.0, ex="2026-11-10"):
    return AppliedCorpAction(key=f"XYZ|{ex}|{kind}", ex_date=ex, kind=kind, desc=kind,
                             ratio=ratio, applied_on=ex)


def _top_up_words(applied=(), held=True, nse=()):
    """XYZ, bought 1 Oct with the level Rs 850 and the target Rs 1,200, topped up at Rs 530 on
    12 Nov."""
    txn = buy("ADD", "XYZ", 10.0, 530.0, "add_tranche", ("add_bullish_healthy",),
              "2026-11-12|XYZ|h1", held=50.0)
    before = holding("XYZ", 500.0, 40.0)
    before.applied_actions = list(applied)
    own = case("XYZ", stop=800.0, level=850.0, target=1200.0).model_copy(
        update={"opened_on": "2026-10-01"})
    ctx = explain.Context(holding=before if held else None,
                          rec=rec("ADD", ("add_bullish_healthy",), close=530.0, pnl=6.0),
                          actions=action_record(list(nse), "XYZ") if nse else None)
    return parts_text(explained(txn, ctx=ctx, the_case=own)["parts"])


def test_a_top_up_after_a_bonus_says_todays_prices():
    said = _top_up_words([_applied()])
    assert "a close at or below ₹425.00" in said and "expects about ₹600.00 within" in said
    assert "850" not in said and "1,200" not in said


def test_a_top_up_with_no_bonus_since_says_the_cases_own_prices():
    for applied in ([], [_applied(ex="2026-11-13")], [_applied(ex="2026-10-01")],
                    [_applied("dividend", 1.0)]):
        said = _top_up_words(applied)
        assert "a close at or below ₹850.00" in said and "expects about ₹1,200.00 within" in said


@pytest.mark.parametrize("kw", [
    dict(held=False), dict(applied=[_applied("demerger", 1.0)]),
    dict(nse=[_row("Demerger", "10-Nov-2026", "XYZ")]),
    dict(nse=[_row("Bonus Preference Shares 21:1", "10-Nov-2026", "XYZ")])],
    ids=["no holding", "a demerger applied", "a demerger listed", "a row nobody can read"])
def test_a_top_up_whose_basis_is_unknown_says_neither_price(kw):
    said = _top_up_words(**kw)
    for figure in ("850", "1,200", "425", "600", "expects about", "a close at or below"):
        assert figure not in said, said
    assert "bad news in the company's own filings" in said
