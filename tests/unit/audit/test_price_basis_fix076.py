"""FIX-076: a grade compares two closes in one price basis. A bonus or a split between the call
and its horizon cuts the raw close by its ratio and leaves the holder's value alone.

Figures by hand; the Nifty is flat, so the excess is the return."""
from __future__ import annotations

import json
from datetime import date

import pytest

from backend.shared.schemas.portfolio import SwitchEvaluation
from core.audit.outcomes import grade_advice_lane, grade_shelf_lane, grade_switch_lane
from core.audit.store import AuditOutcomeStore
from core.portfolio.store import PortfolioStore

MON = date(2026, 10, 5)            # 10 sessions: 19 Oct; 30: 18 Nov
EX = "2026-10-26"                  # between the two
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
