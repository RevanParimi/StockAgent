"""FIX-076: a grade compares two closes in one price basis. A bonus or a split between the call
and its horizon cuts the raw close by its ratio and leaves the holder's value alone.

Figures by hand; the Nifty is flat, so the excess is the return."""
from __future__ import annotations

import json
import logging
from datetime import date

import pytest

from backend.shared.schemas.audit import AuditOutcome
from backend.shared.schemas.portfolio import SwitchEvaluation
from core.audit import price_basis
from core.audit.outcomes import (
    grade_advice_lane,
    grade_alert_lane,
    grade_due,
    grade_shelf_lane,
    grade_switch_lane,
)
from core.audit.store import WRONG_GRADES, AuditOutcomeStore
from core.portfolio import pricing
from core.portfolio.store import PortfolioStore
from services.data.fetchers import bhavcopy, corporate_action_list

MON = date(2026, 10, 5)            # the sessions around it: Thu 1 Oct and Tue 6 Oct
AT_10 = date(2026, 10, 19)
EX = "2026-10-26"
AT_30 = date(2026, 11, 18)
SPLIT_5 = "Face Value Split (Sub-Division) - From Rs 5/- Per Share To Re 1/- Per Share"


class FlatNifty:
    def close_on(self, d):
        return 1000.0

    def pct_change(self, a, b):
        return 0.0


def closes(**by_symbol):
    """price_fn: SYMBOL=(raw close before the ex-day, raw close from it on, ex-day)."""
    def price(symbol, on):
        before, after, ex = by_symbol[symbol]
        return after if on.isoformat() >= ex else before
    return price


def rows_of(tmp_path, user="primary"):
    """{horizon: row}, as written to the file."""
    return {r.horizon_td: r for r in AuditOutcomeStore(user, str(tmp_path)).load_raw()}


def advise(tmp_path, verdict, *, symbol="AAA", close=1000.0, issued=MON, **more):
    folder = tmp_path / "primary"
    folder.mkdir(parents=True, exist_ok=True)
    row = {"date": issued.isoformat(), "symbol": symbol, "verdict": verdict, "close": close,
           "rationale_hash": "h", **more}
    (folder / "advice_ledger.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")


def alert(tmp_path, *, symbol="AAA", issued=MON):
    log = tmp_path / "alerts_sent.jsonl"
    log.write_text(json.dumps({"date": issued.isoformat(), "kind": "advisor_exit", "symbol": symbol,
                               "user_id": "primary", "advice_ref": f"{issued}|{symbol}|h"}) + "\n",
                   encoding="utf-8")
    return str(log)


def shelve(tmp_path, *, symbol="AAA", close=1000.0, added=MON):
    shelf = tmp_path / "shelf.json"
    shelf.write_text(json.dumps({"ideas": [{"symbol": symbol, "added": added.isoformat(),
                                            "close_at_add": close, "conviction": 0.7}]}),
                     encoding="utf-8")
    return str(shelf)


def pair(tmp_path, origin="AAA", candidate="NEW", *, closes_then=(1000.0, 200.0)):
    PortfolioStore(user_id="primary", base_dir=str(tmp_path)).append_switch_evaluations([
        SwitchEvaluation(date=MON.isoformat(), user_id="primary", origin=origin,
                         origin_close=closes_then[0], candidate=candidate,
                         candidate_close=closes_then[1], decision="rejected",
                         reason="not_best")])


def grade(lane, tmp_path, on, price_fn, symbol="AAA"):
    """One call of 5 Oct on `symbol`, in the lane named, graded on `on`."""
    common = dict(bench=FlatNifty(), base_dir=str(tmp_path), price_fn=price_fn)
    if lane == "advice":
        advise(tmp_path, "HOLD", symbol=symbol)
        return grade_advice_lane(on, "primary", **common)
    if lane == "alert":
        return grade_alert_lane(on, "primary", sent_log=alert(tmp_path, symbol=symbol), **common)
    if lane == "shelf":
        return grade_shelf_lane(on, "primary", shelf_path=shelve(tmp_path, symbol=symbol),
                                **common)
    pair(tmp_path, *((symbol, "NEW") if lane == "switch" else ("OLD", symbol)),
         closes_then=(1000.0, 1000.0))
    return grade_switch_lane(on, "primary", **common)


def recorder(answer=1000.0):
    """A price_fn that keeps what it was asked. (A raise would be counted by the lane, not seen.)"""
    asked = []

    def price(symbol, on):
        asked.append((symbol, on))
        return answer
    return price, asked


STORED = ["advice", "shelf", "switch", "candidate"]       # lanes whose call stored its close


@pytest.mark.parametrize("verdict, right", [("HOLD", True), ("EXIT", False)])
def test_advice_across_a_one_to_one_bonus(tmp_path, action_list, verdict, right):
    """Rs 1,000, a 1:1 bonus, Rs 530 at 30 sessions: 530 x 2 = 1,060, +6%, not -47%."""
    action_list([("AAA", EX, "Bonus 1:1")])
    advise(tmp_path, verdict)
    out = grade_advice_lane(AT_30, "primary", bench=FlatNifty(), base_dir=str(tmp_path),
                            price_fn=closes(AAA=(1000.0, 530.0, EX)))
    assert out["graded"] == 2
    row = rows_of(tmp_path)[30]
    assert (row.return_pct, row.excess_pct, row.correct) == (6.0, 6.0, right)
    assert row.entry_close == 1000.0 and row.exit_close == 1060.0
    assert "bonus" in row.basis and EX in row.basis
    assert rows_of(tmp_path)[10].return_pct == 0.0 and rows_of(tmp_path)[10].basis == ""


def test_switch_pair_with_a_bonus_on_the_holding(tmp_path, action_list):
    """The holding made +6% (530 x 2 on 1,000), the candidate +5% (200 to 210): staying won."""
    action_list([("OLD", EX, "Bonus 1:1")])
    PortfolioStore(user_id="u1", base_dir=str(tmp_path)).append_switch_evaluations([
        SwitchEvaluation(date=MON.isoformat(), user_id="u1", origin="OLD", origin_close=1000.0,
                         candidate="NEW", candidate_close=200.0, decision="rejected",
                         reason="not_best")])
    grade_switch_lane(AT_30, "u1", bench=FlatNifty(), base_dir=str(tmp_path),
                      price_fn=closes(OLD=(1000.0, 530.0, EX), NEW=(200.0, 210.0, EX)))
    row = rows_of(tmp_path, "u1")[30]
    assert (row.excess_pct, row.switch_excess_pct) == (6.0, 5.0)
    assert row.correct is False
    assert "OLD" in row.basis and "NEW" not in row.basis


def test_shelf_idea_across_a_five_for_one_split_ex_on_the_horizons_day(tmp_path, action_list):
    """Production, 6 Nov 2026: 3,149.70 to 652.80 read -79.27%. 652.80 x 5 = 3,264.00, +3.63%."""
    action_list([("FIVE", "2026-11-06", SPLIT_5)])
    shelf = tmp_path / "shelf.json"
    shelf.write_text(json.dumps({"ideas": [{"symbol": "FIVE", "added": "2026-10-24",
                                            "close_at_add": 3149.7, "conviction": 0.7}]}),
                     encoding="utf-8")
    grade_shelf_lane(date(2026, 11, 6), "primary", bench=FlatNifty(), base_dir=str(tmp_path),
                     shelf_path=str(shelf), price_fn=closes(FIVE=(3149.7, 652.8, "2026-11-06")))
    row = rows_of(tmp_path)[10]
    assert row.return_pct == pytest.approx(3.63, abs=0.005)
    assert row.exit_close == pytest.approx(3264.0)


# -- The other legs ----------------------------------------------------------------

def test_switch_pair_with_a_bonus_on_each_side(tmp_path, action_list):
    """The holding 1,000 to 515 (x 2 = 1,030, +3%), the candidate 200 to 70 (x 3 = 210, +5%):
    rotating won. Raw, the candidate reads -65% against the holding's -48.5%, and staying wins."""
    action_list([("OLD", EX, "Bonus 1:1"), ("NEW", EX, "Bonus 2:1")])
    pair(tmp_path, "OLD", "NEW")
    grade_switch_lane(AT_30, "primary", bench=FlatNifty(), base_dir=str(tmp_path),
                      price_fn=closes(OLD=(1000.0, 515.0, EX), NEW=(200.0, 70.0, EX)))
    row = rows_of(tmp_path)[30]
    assert (row.excess_pct, row.switch_excess_pct, row.correct) == (3.0, 5.0, True)
    old, new = row.basis.split("; ")
    assert old.startswith("OLD ×2") and new.startswith("NEW ×3")


def test_alert_across_a_bonus(tmp_path, action_list):
    """The alert stored no close: 1,000 is read now for its day, 530 x 2 = 1,060 at 30 sessions."""
    action_list([("AAA", EX, "Bonus 1:1")])
    out = grade("alert", tmp_path, AT_30, closes(AAA=(1000.0, 530.0, EX)))
    assert out["graded"] == 2
    row = rows_of(tmp_path)[30]
    assert (row.entry_close, row.exit_close, row.return_pct) == (1000.0, 1060.0, 6.0)
    assert "×2" in row.basis


@pytest.mark.parametrize("subject, points, basis", [("Bonus 1:1", 5.0, "NEW ×2"),
                                                    ("Demerger", None, "")])
def test_a_switchs_destination_across_a_change(tmp_path, action_list, subject, points, basis):
    """Leave AAA (flat) for NEW, 200 to 105: +5% across a 1:1 bonus. Across a demerger the
    destination has no figure, and the grade of AAA stands on its own."""
    action_list([("NEW", EX, subject)])
    advise(tmp_path, "SWITCH", switch_candidate="NEW")
    out = grade_advice_lane(AT_30, "primary", bench=FlatNifty(), base_dir=str(tmp_path),
                            price_fn=closes(AAA=(1000.0, 1000.0, EX), NEW=(200.0, 105.0, EX)))
    assert out["graded"] == 2 and out["no_basis"] == 0
    row = rows_of(tmp_path)[30]
    assert (row.return_pct, row.switch_excess_pct) == (0.0, points)
    assert row.basis.startswith(basis) and bool(row.basis) == bool(basis)


# -- Which day the change is ex ----------------------------------------------------

@pytest.mark.parametrize("ex, horizon_close, graded", [
    ("2026-10-01", 1020.0, 1020.0),      # the session before the call: the stored close has it
    ("2026-10-07", 510.0, 1020.0),       # two sessions after the call: x 2
    ("2026-10-19", 510.0, 1020.0),       # the horizon's own day: its close is in the new shares
    ("2026-10-21", 1020.0, 1020.0),      # the session after the horizon: NSE's close is raw
])
@pytest.mark.parametrize("lane", ["advice", "alert", "shelf", "switch"])
def test_the_ex_day_decides_whether_the_ratio_applies(tmp_path, action_list, lane, ex,
                                                      horizon_close, graded):
    """1,000 at the call and 2% more at 10 sessions, whichever side of a 1:1 bonus each is on."""
    action_list([("AAA", ex, "Bonus 1:1")])

    def price(symbol, on):
        return horizon_close if on == AT_10 and symbol == "AAA" else 1000.0
    assert grade(lane, tmp_path, date(2026, 10, 21), price)["graded"] == 1
    row = rows_of(tmp_path)[10]
    assert (row.entry_close, row.exit_close, row.return_pct) == (1000.0, graded, 2.0)
    assert bool(row.basis) == (horizon_close != graded)


@pytest.mark.parametrize("ex, entry", [("2026-10-05", 500.0), ("2026-10-06", 1000.0)])
def test_an_alert_is_graded_across_a_change_on_its_own_day(tmp_path, action_list, ex, entry):
    """Its first close is read now and dated, so an ex-day on the call's session (500, already in
    the new shares) or on the next (1,000, in the old) leaves no doubt: 510 is +2% either way."""
    action_list([("AAA", ex, "Bonus 1:1")])
    raw = {MON: entry, AT_10: 510.0}
    assert grade("alert", tmp_path, AT_10, lambda symbol, on: raw[on])["graded"] == 1
    row = rows_of(tmp_path)[10]
    assert (row.entry_close, row.return_pct) == (entry, 2.0)


# -- No grade ----------------------------------------------------------------------

NEAR_THE_CALL = [("2026-10-05", "Bonus 1:1"),        # its day: the stored close may be either side
                 ("2026-10-06", "Bonus 1:1")]        # the next session: the same
NO_RATIO = [("2026-10-13", "Demerger"), ("2026-10-13", "Rights 1:4 @ Premium Rs 90/-"),
            ("2026-10-13", "Face Value Split")]


@pytest.mark.parametrize("lane, ex, subject", [
    (lane, *change) for lane in STORED for change in NEAR_THE_CALL + NO_RATIO] + [
    ("alert", *change) for change in NO_RATIO])
def test_a_change_no_ratio_converts_gives_no_grade_and_reads_no_price(tmp_path, action_list, lane,
                                                                      ex, subject):
    action_list([("AAA", ex, subject)])
    price, asked = recorder()
    out = grade(lane, tmp_path, AT_10, price)
    assert out == {"graded": 0, "skipped_unpriceable": 0, "already_present": 0, "no_basis": 1}
    assert rows_of(tmp_path) == {} and asked == []


REGISTRY = """
version: 1
instruments:
  AAA:
    segments:
      - {{until: 2026-10-13, status: active, symbol: AAA.NS, basis: AAA}}
      - {{from: 2026-10-13, status: active, symbol: AAAX.NS, basis: {basis}, via: {via},
         evidence: [{{source: test fixture, ref: "fixture-fix076", date: 2026-10-10}}]}}
"""


@pytest.mark.parametrize("lane", STORED + ["alert"])
def test_a_demerger_only_the_instrument_registry_records_gives_no_grade(tmp_path, monkeypatch,
                                                                        lane):
    registry = tmp_path / "instruments.yaml"
    registry.write_text(REGISTRY.format(basis="AAAX", via="demerger"), encoding="utf-8")
    monkeypatch.setenv("INSTRUMENT_REGISTRY_PATH", str(registry))
    price, asked = recorder()
    out = grade(lane, tmp_path, AT_10, price)
    assert (out["graded"], out["no_basis"], asked) == (0, 1, [])


def test_a_renamed_stocks_bonus_is_found_under_its_new_code(tmp_path, monkeypatch, action_list):
    registry = tmp_path / "instruments.yaml"
    registry.write_text(REGISTRY.format(basis="AAA", via="rename"), encoding="utf-8")
    monkeypatch.setenv("INSTRUMENT_REGISTRY_PATH", str(registry))
    action_list([("AAAX", "2026-10-15", "Bonus 1:1")])
    grade("advice", tmp_path, AT_10, closes(AAA=(1000.0, 530.0, "2026-10-15")))
    assert rows_of(tmp_path)[10].return_pct == 6.0


# -- No grade tonight, tried again -------------------------------------------------

TRY_AGAIN = {"graded": 0, "skipped_unpriceable": 1, "already_present": 0, "no_basis": 0}


@pytest.mark.parametrize("lane", ["advice", "alert", "shelf", "switch", "candidate"])
def test_yahoos_close_alone_waits_when_a_change_went_ex_after_it(tmp_path, action_list,
                                                                 monkeypatch, lane):
    """Graded on 21 Oct for 19 Oct, a 1:1 bonus ex on the 21st. Yahoo has already halved its 1,020
    of the 19th; NSE's raw close says 1,020. Through the reader the nightly job uses."""
    action_list([("AAA", "2026-10-21", "Bonus 1:1")])
    source = "yfinance"

    def session_close(symbol, on):
        halved = source == "yfinance" and symbol == "AAA"
        value = (1020.0 if on == AT_10 else 1000.0) / (2 if halved else 1)
        return pricing.SessionClose(value, on, source), on
    monkeypatch.setattr(pricing, "session_close", session_close)
    assert grade(lane, tmp_path, date(2026, 10, 21), None) == TRY_AGAIN
    assert rows_of(tmp_path) == {}
    source = "nse"
    (tmp_path / "primary" / "switch_evaluations.jsonl").unlink(missing_ok=True)
    assert grade(lane, tmp_path, date(2026, 10, 22), None)["graded"] == 1
    row = rows_of(tmp_path)[10]
    assert (row.switch_excess_pct if lane == "candidate" else row.return_pct) == 2.0


@pytest.mark.parametrize("bar, source", [(MON, "yfinance"), (None, "nse")])
@pytest.mark.parametrize("lane", ["alert", "destination"])
def test_a_first_close_read_now_in_no_known_basis_waits(tmp_path, action_list, lane, bar, source):
    """A 1:1 bonus ex 7 Oct; 1,000 on 5 Oct, NSE's 510 at 10 sessions (+2%). Yahoo gives the 5th
    as 500, already halved: against 510 x 2 it would read +104%. An undated close may be either."""
    action_list([("AAA", "2026-10-07", "Bonus 1:1")])

    def price(symbol, on):
        if symbol != "AAA":
            return 1000.0
        return price_basis.Close(500.0, bar, source) if on == MON else 510.0
    if lane == "alert":
        assert grade("alert", tmp_path, AT_10, price) == TRY_AGAIN
        assert rows_of(tmp_path) == {}
        return
    advise(tmp_path, "SWITCH", symbol="OLD", switch_candidate="AAA")
    grade_advice_lane(AT_10, "primary", bench=FlatNifty(), base_dir=str(tmp_path), price_fn=price)
    assert rows_of(tmp_path)[10].switch_excess_pct is None


def test_a_first_close_carried_forward_is_converted_from_its_own_day(tmp_path, action_list):
    """No trade on the call's day: 1,000 is Thursday 1 Oct's. A 1:1 bonus ex on the 5th lies
    after it, so 510 at 10 sessions is 1,020: +2%, not -49%."""
    action_list([("AAA", "2026-10-05", "Bonus 1:1")])

    def price(symbol, on):
        return price_basis.Close(1000.0, date(2026, 10, 1), "nse") if on == MON else 510.0
    assert grade("alert", tmp_path, AT_10, price)["graded"] == 1
    assert rows_of(tmp_path)[10].return_pct == 2.0


def test_a_row_with_no_readable_ex_date_is_tried_again(tmp_path, action_list):
    path = action_list()
    listed = json.loads(path.read_text(encoding="utf-8"))
    listed["rows"].append({"symbol": "AAA", "series": "EQ", "subject": "Bonus 1:1", "exDate": "-"})
    path.write_text(json.dumps(listed), encoding="utf-8")
    price, asked = recorder()
    assert grade("advice", tmp_path, AT_10, price) == TRY_AGAIN
    assert asked == []


def test_a_close_from_before_the_call_is_not_the_horizons(tmp_path):
    """A stock that has not traded since 30 Sep: its old close carried forward is no 0% return."""
    def price(symbol, on):
        return price_basis.Close(1000.0, date(2026, 9, 30), "nse")
    assert grade("advice", tmp_path, AT_10, price) == TRY_AGAIN


# -- NSE's list --------------------------------------------------------------------

class Nse:
    """NSE's whole-market answer, cut to the days asked for."""

    def __init__(self, *rows):
        self.rows, self.asked = rows, 0

    def actions(self, segment, from_date=None, to_date=None):
        self.asked += 1
        return [{"symbol": s, "series": "EQ", "subject": text,
                 "exDate": date.fromisoformat(ex).strftime("%d-%b-%Y")}
                for s, ex, text in self.rows
                if from_date.date() <= date.fromisoformat(ex) <= to_date.date()]

    def exit(self):
        pass


@pytest.fixture(params=["missing", "no rows", "a day behind"])
def stale_list(request, action_list, monkeypatch):
    """The stored list on the evening of 18 Nov when the 19:00 read did not do its work."""
    from services.data.stores.eod_store import EodStore
    monkeypatch.setattr(EodStore, "earliest_day", lambda self: date(2026, 1, 1))
    monkeypatch.setattr(corporate_action_list, "_SLEEP_BETWEEN_CALLS", 0)
    if request.param == "missing":
        path = action_list()
        path.unlink()
        return path
    if request.param == "no rows":
        return action_list(covers_from="2026-01-01", others=False)
    return action_list(covers_from="2026-01-01", read_on="2026-11-17")


def test_a_list_that_is_behind_is_read_again_and_the_shared_file_left_alone(tmp_path, monkeypatch,
                                                                           stale_list):
    """NSE answers now, with a bonus the stored list does not hold: +6%. The 16:30 review reads
    the stored file, so the audit does not write it."""
    nse = Nse(("AAA", EX, "Bonus 1:1"), ("OTHERCO", "2026-11-02", "Annual General Meeting"))
    monkeypatch.setattr(corporate_action_list, "_make_nse_client", lambda: nse)
    before = stale_list.read_bytes() if stale_list.exists() else None
    assert grade("advice", tmp_path, AT_30, closes(AAA=(1000.0, 530.0, EX)))["graded"] == 2
    assert rows_of(tmp_path)[30].return_pct == 6.0
    assert (stale_list.read_bytes() if stale_list.exists() else None) == before


@pytest.mark.parametrize("answer", ["no client", "nothing"])
def test_with_no_list_to_go_by_every_grade_waits(tmp_path, monkeypatch, caplog, stale_list,
                                                 answer):
    """NSE cannot be reached, or answers with no row at all: no grade, no price read, NSE asked
    once for the night and one warning, however many calls wait."""
    nse, opened = Nse(), []

    def client():
        opened.append(1)
        if answer == "no client":
            raise RuntimeError("NSE is not answering")
        return nse
    monkeypatch.setattr(corporate_action_list, "_make_nse_client", client)
    price, asked = recorder()
    with caplog.at_level(logging.WARNING, logger=price_basis.logger.name):
        out = grade("advice", tmp_path, AT_30, price)
    assert out == {**TRY_AGAIN, "skipped_unpriceable": 2}
    assert asked == [] and len(opened) == 1
    said = [r for r in caplog.records if r.name == price_basis.logger.name]
    assert len(said) == 1 and "2026-11-18" in said[0].getMessage()


def test_a_list_that_starts_after_the_call_cannot_vouch_for_it(tmp_path, action_list):
    action_list(covers_from="2026-10-12")
    price, asked = recorder()
    out = grade("advice", tmp_path, AT_10, price)
    assert (out["graded"], out["no_basis"], asked) == (0, 1, [])


def test_a_night_with_nothing_due_does_not_read_the_list(tmp_path, monkeypatch):
    monkeypatch.setattr(corporate_action_list, "load_action_list",
                        lambda path=None: pytest.fail("the list was read"))
    assert grade("advice", tmp_path, date(2026, 10, 16), recorder()[0])["graded"] == 0


# -- A stock NSE's list does not name ------------------------------------------------

NEVER_IN_THE_LIST = {            # NSE keeps funds and small companies in lists of their own
    "fund": {"series": "EQ", "isin": "INF204KB14I2"},
    "small company": {"series": "SM", "isin": "INE0LR101013"},
    "small company, trade for trade": {"series": "ST", "isin": "INE1FL101016"},
    "REIT": {"series": "RR", "isin": "INE041025011"},
    "in no listing": None,
}


@pytest.mark.parametrize("kind", NEVER_IN_THE_LIST)
@pytest.mark.parametrize("lane", STORED + ["alert"])
def test_a_stock_the_list_never_holds_gives_no_grade(tmp_path, listing, lane, kind):
    """A fund's units, Rs 1,000 before a 10:1 split and Rs 102 after it: +2% to the holder. The
    list for every equity has no row of it, split or not, so -89.8% must not be written."""
    listing(AAA=NEVER_IN_THE_LIST[kind])
    price, asked = recorder(102.0)
    out = grade(lane, tmp_path, AT_10, price)
    assert out == {"graded": 0, "skipped_unpriceable": 0, "already_present": 0, "no_basis": 1}
    assert rows_of(tmp_path) == {} and asked == []


@pytest.mark.parametrize("series", ["EQ", "BE", "BZ"])
@pytest.mark.parametrize("lane", STORED + ["alert"])
def test_a_main_board_company_with_no_row_had_no_change(tmp_path, listing, lane, series):
    """A company that pays no dividend is in no row for years (17 of the 112 stocks graded by
    26 Dec 2026): the list holds every change of a main-board company, so its fall is a fall."""
    listing(AAA={"series": series, "isin": "INE982J01020"})
    assert grade(lane, tmp_path, AT_10,
                 lambda symbol, on: 800.0 if on == AT_10 and symbol == "AAA" else 1000.0
                 )["graded"] == 1
    row = rows_of(tmp_path)[10]
    assert (row.switch_excess_pct if lane == "candidate" else row.return_pct) == -20.0
    assert row.basis == ""


def test_a_fund_is_known_by_the_code_its_ticker_has_now(tmp_path, monkeypatch, listing):
    registry = tmp_path / "instruments.yaml"
    registry.write_text(REGISTRY.format(basis="AAA", via="rename"), encoding="utf-8")
    monkeypatch.setenv("INSTRUMENT_REGISTRY_PATH", str(registry))
    listing(AAAX=NEVER_IN_THE_LIST["fund"])
    assert grade("advice", tmp_path, AT_10, recorder()[0])["no_basis"] == 1


def test_with_no_listing_a_stock_the_list_does_not_name_waits(tmp_path, listing, action_list,
                                                              caplog):
    """Nobody can say whether AAA is a fund: its grades wait, with one warning for the night. A
    stock the list names needs no listing."""
    listing().unlink()
    price, asked = recorder()
    with caplog.at_level(logging.WARNING, logger=price_basis.logger.name):
        out = grade("advice", tmp_path, AT_30, price)
    assert out == {**TRY_AGAIN, "skipped_unpriceable": 2} and asked == []
    said = [r for r in caplog.records if r.name == price_basis.logger.name]
    assert len(said) == 1 and "listing" in said[0].getMessage()
    action_list([("AAA", "2025-08-01", "Dividend - Rs 5 Per Share")])
    assert grade("advice", tmp_path, AT_30, price)["graded"] == 2


def test_the_listing_is_read_once_a_night_and_only_when_it_is_needed(tmp_path, action_list,
                                                                     monkeypatch):
    reads, load = [], bhavcopy.load_listing
    monkeypatch.setattr(bhavcopy, "load_listing", lambda: reads.append(1) or load())
    lookup = price_basis.market_actions(AT_10)
    assert [lookup(s).covers_from for s in ("AAA", "NEW", "AAA")] == ["2024-10-04"] * 3
    assert len(reads) == 1
    action_list([("AAA", "2025-08-01", "Dividend - Rs 5 Per Share")])
    price_basis.market_actions(AT_10)("AAA")
    assert len(reads) == 1


# -- The run and the file ----------------------------------------------------------

def _one_of_each(tmp_path):
    """One call of 5 Oct in each of the four lanes, all on AAA; the arguments to grade them."""
    advise(tmp_path, "HOLD")
    pair(tmp_path)
    return dict(bench=FlatNifty(), base_dir=str(tmp_path), sent_log=alert(tmp_path),
                shelf_path=shelve(tmp_path), verdicts_dir=str(tmp_path / "ipo"),
                discovery_dir=str(tmp_path / "discovery"),
                price_fn=closes(AAA=(1000.0, 530.0, EX), NEW=(200.0, 200.0, EX)))


def test_grade_due_reads_one_list_for_the_four_lanes(tmp_path, action_list, monkeypatch):
    """The idea lanes read NSE stock by stock: they get the caller's lookup or none, never this
    one."""
    from core.audit import idea_lanes
    action_list([("AAA", EX, "Bonus 1:1")])
    kw = _one_of_each(tmp_path)
    reads, ideas = [], []
    load = corporate_action_list.load_action_list
    monkeypatch.setattr(corporate_action_list, "load_action_list",
                        lambda path=None: reads.append(1) or load(path))
    monkeypatch.setattr(idea_lanes, "grade_idea_lanes", lambda on, uid, **k: ideas.append(k) or {})
    out = grade_due(AT_30, "primary", **kw)
    assert out["graded"] == 8 and out["skipped_unpriceable"] == 0 and len(reads) == 1
    at_30 = [r for r in AuditOutcomeStore("primary", str(tmp_path)).load_all()
             if r.horizon_td == 30]
    assert {r.lane: r.return_pct for r in at_30} == {"advice": 6.0, "alert": 6.0, "shelf": 6.0,
                                                     "switch": 6.0}
    assert "corp_actions" not in ideas[0]
    own = price_basis.market_actions(AT_30)
    grade_due(AT_30, "primary", **kw, corp_actions=own)
    assert ideas[1]["corp_actions"] is own


def test_a_lasting_refusal_is_not_a_shortfall_of_the_night(tmp_path, action_list, monkeypatch):
    """`skipped_unpriceable` makes the nightly job read partial; `no_basis` stays in its lane."""
    from core.audit import idea_lanes
    monkeypatch.setattr(idea_lanes, "grade_idea_lanes", lambda on, uid, **k: {})
    action_list([("AAA", "2026-10-13", "Demerger")])
    out = grade_due(AT_10, "primary", **_one_of_each(tmp_path))
    assert (out["graded"], out["skipped_unpriceable"]) == (0, 0)
    assert {n: out["lanes"][n]["no_basis"] for n in ("advice", "alert", "shelf", "switch")} == {
        "advice": 1, "alert": 1, "shelf": 1, "switch": 1}


def test_a_second_night_writes_nothing_twice(tmp_path, action_list):
    action_list([("AAA", EX, "Bonus 1:1")])
    price = closes(AAA=(1000.0, 530.0, EX))
    grade("advice", tmp_path, AT_30, price)
    path = AuditOutcomeStore("primary", str(tmp_path)).path
    before = path.read_bytes()
    out = grade("advice", tmp_path, AT_30, price)
    assert (out["graded"], out["already_present"]) == (0, 2) and path.read_bytes() == before
    ten, thirty = (json.loads(line) for line in before.splitlines())
    assert "basis" not in ten and "×2" in thirty["basis"]      # a row with no ratio is as it was


# -- The wrong grades on file ------------------------------------------------------

def _graded(ref, horizon, **more):
    symbol = ref.split("|")[1]
    return AuditOutcome(ref=ref, lane="shelf", user_id="primary", symbol=symbol,
                        issued_on=ref[6:16], horizon_td=horizon, graded_on="2026-12-08",
                        entry_close=100.0, exit_close=21.0, return_pct=-79.0, bench_entry=1.0,
                        bench_exit=1.0, bench_pct=0.0, excess_pct=-79.0, correct=None,
                        graded_at="2026-12-08T18:15:00+00:00", **more)


def test_the_three_wrong_grades_are_left_out_where_grades_are_read(tmp_path):
    """The file keeps them and `existing_keys` sees them, so no run writes them again. The same
    call at another horizon is read, and so is the same key where the row names its ratio."""
    assert WRONG_GRADES == {("shelf:2026-10-24|KMEW", 10), ("shelf:2026-10-24|KMEW", 30),
                            ("shelf:2026-10-31|TECHM", 30)}
    store = AuditOutcomeStore("primary", str(tmp_path))
    good = [("shelf:2026-10-24|KMEW", 60), ("shelf:2026-10-31|TECHM", 10)]
    for ref, horizon in [*sorted(WRONG_GRADES), *good]:
        store.append(_graded(ref, horizon))
    before = store.path.read_bytes()
    assert sorted(r.key() for r in store.load_all()) == sorted(good)
    assert len(store.load_raw()) == 5 and store.existing_keys() == WRONG_GRADES | set(good)
    out = grade_shelf_lane(date(2026, 12, 8), "primary", store=store, bench=FlatNifty(),
                           price_fn=recorder()[0], shelf_path=shelve(
                               tmp_path, symbol="KMEW", close=3149.7, added=date(2026, 10, 24)))
    assert (out["graded"], out["already_present"]) == (0, 3)
    assert store.path.read_bytes() == before

    other = AuditOutcomeStore("other", str(tmp_path))
    other.append(_graded("shelf:2026-10-24|KMEW", 10, basis="×5 for the split ex 2026-11-06"))
    assert len(other.load_all()) == 1
