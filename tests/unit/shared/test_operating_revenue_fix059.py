"""
tests/unit/shared/test_operating_revenue_fix059.py
==================================================
FIX-059 — revenue is read from "Operating Revenue" when Yahoo lists no
"Total Revenue".

Measured (8 Dec 2026, a read-only manual session and this story's probe):
Yahoo's quarterly income statement stopped listing "Total Revenue" for every
company (SUZLON, TCS, RELIANCE, YESBANK, HDFCBANK, TVSMOTOR, PAYTM; yfinance
1.3.0). `get_financials` read revenue only from "Total Revenue" or
"Revenue", substituted zeros, and the section became `fallback`: the 16:30
review of 7 Dec's session gated 42 of 43 stocks on
"essential fundamentals=fallback".

The invariant is a table of the statement shapes Yahoo lists today against
the status each one MEANS, written by hand, plus exact figures. Row names and
newest-quarter figures are the ones yfinance returned on 8 Dec for the Sep
2026 quarter (SUZLON: "Operating Revenue" 4,869.05 Cr, and gross profit
1,530.60 Cr = 4,869.05 - 3,338.45 cost of revenue, so the row is the top
line); the older quarters are made up. Every provider is patched by the
SA-002 fixtures, and their autouse guard fails any non-loopback connection.
"""
from __future__ import annotations

from datetime import timedelta

import pytest

import backend.shared.pipeline.decision_gate as dg
from core.config import settings
from services.data.context import fetch_result as fr
from services.data.fetchers.fundamentals import (
    get_financials, get_fundamentals_result, get_peer_margins,
)
from tests.unit.shared.test_bank_statement_fix003 import (
    FRESH, OLD, _frame, _series, _without,
)
from tests.unit.shared.test_data_health_contract import (  # noqa: F401  (fixtures)
    TODAY,
    _no_network,
    _quarter_ends,
    _run,
    fresh_db,
    health_log,
    market,
)

OK, STALE, FALLBACK = fr.STATUS_OK, fr.STATUS_STALE, fr.STATUS_FALLBACK
NOTE = 'revenue read from the "Operating Revenue" row (no "Total Revenue" row)'

# SUZLON's Sep 2026 quarter as Yahoo listed it on 8 Dec (₹ Cr; the rows the
# fetcher could read, and the two "Cost Of Revenue" rows it must not).
SUZLON = {
    "Operating Revenue": _series(4869.05),
    "Cost Of Revenue": _series(3338.45),
    "Reconciled Cost Of Revenue": _series(3338.45),
    "Gross Profit": _series(1530.60),
    "Operating Income": _series(618.46),
    "EBIT": _series(640.79),
    "Net Interest Income": _series(-122.58),
    "Interest Expense": _series(122.58),
    "Pretax Income": _series(518.21),
}
# YES Bank's Sep 2026 quarter as Yahoo listed it on 8 Dec: a bank-format
# statement (FIX-003) whose only revenue row is "Operating Revenue".
YES = {
    "Operating Revenue": _series(4772.23),
    "Interest Income": _series(8649.54),
    "Interest Expense": _series(5829.76),
    "Net Interest Income": _series(2819.78),
    "Operating Expense": _series(3088.84),
    "Pretax Income": _series(1366.00),
}
NO_REVENUE = _without(SUZLON, "Operating Revenue")

# case, statement rows, newest quarter end, blank cells, expected status,
# bank format?, the revenue row the reason must name (None: no revenue note)
SHAPES = [
    ("SUZLON 8 Dec: only Operating Revenue", SUZLON, FRESH, None, OK, False,
     "Operating Revenue"),
    ("YES Bank 8 Dec: only Operating Revenue, bank format", YES, FRESH, None, OK, True,
     "Operating Revenue"),
    ("only Operating Revenue, newest quarter 300 days old", SUZLON, OLD, None, STALE, False,
     "Operating Revenue"),
    ("only Operating Revenue, its newest quarter blank", SUZLON, FRESH,
     {"Operating Revenue": [0]}, FALLBACK, False, "Operating Revenue"),
    ("no revenue row; the cost-of-revenue rows are not revenue", NO_REVENUE, FRESH, None,
     FALLBACK, False, None),
    ("bank format, no revenue row", _without(YES, "Operating Revenue"), FRESH, None,
     FALLBACK, True, None),
    ("Total Revenue beside Operating Revenue: the old reading",
     {**SUZLON, "Total Revenue": _series(4869.05)}, FRESH, None, OK, False, None),
    ("Revenue beside Operating Revenue: Revenue is read",
     {**SUZLON, "Revenue": _series(4869.05)}, FRESH, None, OK, False, "Revenue"),
]


class TestTodaysShapes:
    """The shape decides, under two tickers: what Yahoo lists today reads
    `ok`, and a statement really missing its revenue still reads `fallback`
    (SA-002 unchanged)."""

    @pytest.mark.parametrize("ticker", ["SUZLON", "TATAMOTORS"])
    @pytest.mark.parametrize("case,rows,newest,blank,expected,bank,named_row",
                             SHAPES, ids=[s[0] for s in SHAPES])
    def test_status_follows_the_statement_shape(self, market, ticker, case, rows, newest, blank,
                                                expected, bank, named_row):
        market.statement[ticker] = _frame(rows, newest, blank)
        res = get_fundamentals_result(ticker)
        reason = res.reason or ""

        assert res.status == expected, (case, res.status, res.reason)
        assert ("bank-format statement" in reason) is bank, (case, res.reason)
        if named_row:
            assert f'revenue read from the "{named_row}" row (no "Total Revenue" row)' in reason, \
                (case, res.reason)
        else:
            assert "revenue read from" not in reason, (case, res.reason)
        missing = "statement rows absent, zeros substituted: revenue" in reason
        assert missing is (named_row is None and "Total Revenue" not in rows), (case, res.reason)

    def test_the_cases_are_not_vacuous(self):
        """The table holds today's two real shapes without "Total Revenue",
        and both of its fallbacks really lack every revenue row."""
        revenue = {"Total Revenue", "Revenue", "Operating Revenue"}
        assert "Total Revenue" not in SUZLON and "Total Revenue" not in YES
        for case, rows, _n, blank, expected, _b, named_row in SHAPES:
            if expected == FALLBACK and not blank:
                assert not revenue & set(rows), case
            if named_row:
                assert named_row in rows, case


class TestFigures:
    def test_suzlon_reads_its_figures_in_crores(self, market, monkeypatch):
        """SUZLON's Sep quarter, expected text written from the fixture's
        figures by hand: revenue 4869.05/4771.67/4674.29/4576.91 Cr (each
        older quarter 2% smaller), EBIT 640.79/627.97/615.16/602.34 Cr (Yahoo
        listed no EBITDA for it here, so none is claimed: FIX-098)."""
        monkeypatch.setattr(settings, "FINANCIALS_LOOKBACK_QUARTERS", 4)
        market.statement["SUZLON"] = _frame(SUZLON)
        q = [d.isoformat() for d in _quarter_ends(FRESH)]

        res = get_fundamentals_result("SUZLON")

        assert res.status == OK and res.as_of == q[0], res
        assert res.reason == NOTE, res.reason
        assert res.text.splitlines()[:5] == [
            "=== Fundamentals: SUZLON ===",
            f"Revenue (quarterly): {q[0]}: ₹4869.05Cr | {q[1]}: ₹4771.67Cr | "
            f"{q[2]}: ₹4674.29Cr | {q[3]}: ₹4576.91Cr",
            f"EBIT (after depreciation; EBITDA not reported) (quarterly): {q[0]}: ₹640.79Cr | "
            f"{q[1]}: ₹627.97Cr | {q[2]}: ₹615.16Cr | {q[3]}: ₹602.34Cr",
            f"Same quarter a year earlier ({q[4]}): Revenue ₹4479.53Cr | EBIT ₹589.53Cr",
            # 640.79 / 4869.05 = 13.16%; QoQ 4869.05 / 4771.67 - 1 = +2.04%;
            # YoY 4869.05 / 4479.53 and 640.79 / 589.53, both +8.70%.
            "Revenue QoQ: +2.0% | Revenue YoY: +8.7% | EBIT YoY: +8.7% | EBIT Margin: 13.2%",
        ]

    def test_the_prompt_is_the_same_under_either_row_name(self, market):
        """Only the row's name changed at Yahoo: the same figures under
        "Operating Revenue" give the analyst byte-identical text."""
        old = {"Total Revenue": [1000.0, 900.0, 850.0, 800.0, 750.0],
               "Operating Income": [200.0, 180.0, 170.0, 160.0, 150.0]}
        new = {"Operating Revenue": old["Total Revenue"],
               "Operating Income": old["Operating Income"]}
        market.statement["OLDSHAPE"] = _frame(old)
        market.statement["NEWSHAPE"] = _frame(new)

        before, after = get_fundamentals_result("OLDSHAPE"), get_fundamentals_result("NEWSHAPE")

        assert before.status == after.status == OK
        assert before.reason is None and after.reason == NOTE
        assert after.text.replace("NEWSHAPE", "OLDSHAPE") == before.text

    def test_total_revenue_wins_when_both_are_listed(self, market):
        """Where Yahoo lists both (as it did before 7 Dec), the reading is
        unchanged: "Total Revenue", never the later key."""
        market.statement["BOTH"] = _frame({"Total Revenue": _series(1000.0),
                                           "Operating Revenue": _series(900.0),
                                           "Operating Income": _series(200.0)})
        fin = get_financials("BOTH")
        assert fin["revenue_row"] == "Total Revenue"
        assert fin["quarterly_revenue_cr"][0][1] == 1000.0
        assert fin["profit_margin_pct"] == 20.0

    @pytest.mark.parametrize("rows,expected", [
        (SUZLON, "Operating Revenue"),
        (YES, "Operating Revenue"),
        ({**SUZLON, "Total Revenue": _series(4869.05)}, "Total Revenue"),
        (NO_REVENUE, None),
    ], ids=["standard", "bank", "both listed", "none"])
    def test_the_structured_result_names_its_revenue_row(self, market, rows, expected):
        market.statement["SUZLON"] = _frame(rows)
        fin = get_financials("SUZLON")
        assert fin["revenue_row"] == expected
        assert ("revenue" in fin["missing_rows"]) is (expected is None)

    def test_peer_margins_read_operating_revenue(self, market):
        """Before FIX-059 a peer read today had revenue 0 and a 0.0 margin."""
        market.statement["SUZLON"] = _frame({**SUZLON, "Normalized EBITDA": _series(700.0),
                                             "Reconciled Depreciation": _series(60.0)})
        assert get_peer_margins(["SUZLON"]) == {"SUZLON": 14.38}      # 700 / 4869.05


class TestTheGateFollows:
    """End to end through the real bundle, health record and gate: today's
    shape no longer makes the gate abstain on fundamentals; a statement with
    no revenue row still does."""

    @pytest.mark.parametrize("rows", [SUZLON, YES], ids=["SUZLON", "YESBANK"])
    def test_todays_shape_has_no_unusable_essential_section(self, market, health_log, fresh_db,
                                                            rows):
        market.statement["SUZLON"] = _frame(rows, TODAY - timedelta(days=88))

        bundle, record, payload = _run("SUZLON")
        gate = dg.gate_from_health_row(record)

        assert bundle.section_status["fundamentals"] == OK
        assert record["essential_unusable"] == {}, record["health_reasons"]
        assert payload["data_health"]["essential_unusable"] == {}
        assert gate.status in (dg.ACTIONABLE, dg.DEGRADED), gate.reasons
        assert not any("fundamentals" in r for r in gate.reasons), gate.reasons

    def test_a_statement_without_any_revenue_row_still_abstains(self, market, health_log,
                                                                fresh_db):
        market.statement["SUZLON"] = _frame(NO_REVENUE, TODAY - timedelta(days=88))

        bundle, record, _payload = _run("SUZLON")
        gate = dg.gate_from_health_row(record)

        assert bundle.section_status["fundamentals"] == FALLBACK
        assert record["essential_unusable"] == {"fundamentals": FALLBACK}
        assert gate.status == dg.ABSTAIN
        assert "essential fundamentals=fallback" in gate.reasons
