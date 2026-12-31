"""FIX-098: "YoY" means a year, and "EBITDA" means EBITDA.

Three buys of 22 and 23 Dec 2026 rested on figures the company never reported.
`get_financials` compared the newest quarter with the OLDEST of the four it
reads, three quarters back, and called it "Revenue YoY"; and it printed Yahoo's
"Operating Income" row (or gross profit, where that was missing) as "EBITDA".

The figures below are Yahoo's statements of 31 Dec 2026 (₹ Cr) for quarters
that end 30 Sep, 30 Jun, 31 Mar, 31 Dec, 30 Sep. What each company itself
reported for the September 2026 quarter is written beside it.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

import services.data.context.fetch_result as fr
from core.config import settings
from services.data.fetchers.fundamentals import get_financials, get_fundamentals_result
from tests.unit.shared.test_data_health_contract import (  # noqa: F401  (fixtures)
    _no_network,
    _run,
    fresh_db,
    health_log,
    market,
)

CR = 1e7
QUARTERS = ["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31", "2025-09-30"]
NAN = np.nan

# The company: revenue +7% to ₹1,061 Cr, EBITDA ₹144 Cr.
DALMIASUG = {
    "Operating Revenue": [1060.81, 848.20, 990.70, 697.80, 988.72],
    "Operating Income": [78.54, 8.89, 133.30, 76.40, 21.80],
    "EBIT": [108.10, 36.40, 167.60, 105.20, 41.50],
    "Normalized EBITDA": [143.20, 70.80, 204.50, 138.10, 76.00],
    "Reconciled Depreciation": [35.20, 34.40, 36.90, 33.00, 34.50],
    "Gross Profit": [242.80, 157.50, 329.10, 256.50, 187.80],
}
# The company: EBITDA margin 12.9%, up about 600 bps.
WELSPUNLIV = {
    "Operating Revenue": [2838.10, 2795.40, 2435.40, 2262.20, 2440.90],
    "Operating Income": [868.40, 885.30, 148.30, 650.90, 674.00],
    "EBIT": [259.70, 254.70, 161.80, 53.50, 67.20],
    "Normalized EBITDA": [369.60, 355.10, 264.90, 174.80, 168.10],
    "Reconciled Depreciation": [102.80, 100.40, 103.10, 102.20, 100.90],
    "Gross Profit": [1280.80, 1263.70, 1158.40, 1036.20, 1073.90],
}
# The company: EBITDA ₹226 Cr on total income ₹967 Cr. Yahoo lists no
# depreciation for it, so its "Normalized EBITDA" is its EBIT again.
VRLLOG = {
    "Operating Revenue": [961.90, 878.80, 852.90, 827.00, 797.00],
    "Operating Income": [157.09, 124.20, 114.00, 101.88, 86.40],
    "EBIT": [161.80, 130.20, 120.30, 105.70, 93.40],
    "Normalized EBITDA": [161.80, 130.20, 120.30, 105.70, 93.40],
    "Gross Profit": [170.90, 140.90, 126.40, 115.60, 104.70],
}
BANK = {
    "Operating Revenue": [4772.23, 4655.98, 4500.00, 4400.00, 4300.00],
    "Interest Income": [8649.54, 8054.49, 8000.00, 7900.00, 7800.00],
    "Net Interest Income": [2819.78, 2785.48, 2700.00, 2600.00, 2500.00],
}


def _statement(rows: dict, quarters: list[str] = QUARTERS) -> pd.DataFrame:
    """The statement as yfinance returns it: rupees, newest quarter first."""
    ends = [pd.Timestamp(q) for q in quarters]
    return pd.DataFrame({k: [v * CR for v in vals] for k, vals in rows.items()}, index=ends).T


def _drop(rows: dict, quarter: int) -> dict:
    return {k: v[:quarter] + v[quarter + 1:] for k, v in rows.items()}


@pytest.fixture(autouse=True)
def _four_quarters(monkeypatch):
    monkeypatch.setattr(settings, "FINANCIALS_LOOKBACK_QUARTERS", 4)


class TestAYearIsAYear:
    @pytest.mark.parametrize("ticker,rows,revenue_yoy", [
        ("DALMIASUG", DALMIASUG, 7.29),      # was +52.0: against December's quarter
        ("WELSPUNLIV", WELSPUNLIV, 16.27),   # was +25.5
        ("VRLLOG", VRLLOG, 20.69),           # was +16.3
    ])
    def test_growth_is_measured_against_the_same_quarter_last_year(self, market, ticker, rows,
                                                                    revenue_yoy):
        market.statement[ticker] = _statement(rows)
        fin = get_financials(ticker)
        assert fin["revenue_yoy_pct"] == pytest.approx(revenue_yoy, abs=0.01)
        assert fin["year_ago_quarter"] == "2025-09-30"

    def test_the_analyst_reads_the_year_ago_figures(self, market):
        """Four quarters are shown, none of them a year old, so the model
        called the oldest one "a year ago" itself. It is now given the real one."""
        market.statement["DALMIASUG"] = _statement(DALMIASUG)
        assert get_fundamentals_result("DALMIASUG").text.splitlines()[1:5] == [
            "Revenue (quarterly): 2026-09-30: ₹1060.81Cr | 2026-06-30: ₹848.2Cr | "
            "2026-03-31: ₹990.7Cr | 2025-12-31: ₹697.8Cr",
            "EBITDA  (quarterly): 2026-09-30: ₹143.2Cr | 2026-06-30: ₹70.8Cr | "
            "2026-03-31: ₹204.5Cr | 2025-12-31: ₹138.1Cr",
            "Same quarter a year earlier (2025-09-30): Revenue ₹988.72Cr | EBITDA ₹76.0Cr",
            # 1060.81/848.2, 1060.81/988.72, 143.2/76.0, 143.2/1060.81
            "Revenue QoQ: +25.1% | Revenue YoY: +7.3% | EBITDA YoY: +88.4% | EBITDA Margin: 13.5%",
        ]

    @pytest.mark.parametrize("case,rows,quarters", [
        ("Yahoo lists no year-ago column (26 of 106 stocks on 31 Dec)",
         {k: v[:4] + [v[4] * 0.9] for k, v in DALMIASUG.items()}, QUARTERS[:4] + ["2025-06-30"]),
        ("the year-ago column is blank (14 of 106)",
         {k: v[:4] + [NAN] for k, v in DALMIASUG.items()}, QUARTERS),
        ("only four quarters", {k: v[:4] for k, v in DALMIASUG.items()}, QUARTERS[:4]),
        ("the year-ago revenue is zero",
         {**DALMIASUG, "Operating Revenue": [1060.81, 848.2, 990.7, 697.8, 0.0]}, QUARTERS),
    ])
    def test_no_year_ago_figure_gives_no_growth_figure(self, market, case, rows, quarters):
        market.statement["X"] = _statement(rows, quarters)
        fin, res = get_financials("X"), get_fundamentals_result("X")
        assert fin["revenue_yoy_pct"] is None, case
        assert "Revenue YoY: not available" in res.text, case
        assert res.status == fr.STATUS_OK, (case, res.reason)      # the newest quarter is whole
        assert "nan" not in res.text.lower(), case

    def test_a_missing_quarter_is_not_the_quarter_before(self, market):
        """June missing: March is not "QoQ", and September 2025 is still a year ago."""
        market.statement["X"] = _statement(_drop(DALMIASUG, 1), QUARTERS[:1] + QUARTERS[2:])
        fin = get_financials("X")
        assert fin["revenue_qoq_pct"] is None
        assert fin["revenue_yoy_pct"] == pytest.approx(7.29, abs=0.01)
        assert "Revenue QoQ: not available" in get_fundamentals_result("X").text

    def test_a_profit_after_a_loss_has_no_growth_figure(self, market):
        rows = {**DALMIASUG, "Normalized EBITDA": [143.2, 70.8, 204.5, 138.1, -20.0]}
        market.statement["X"] = _statement(rows)
        text = get_fundamentals_result("X").text
        assert "EBITDA ₹-20.0Cr" in text and "EBITDA YoY: not available" in text

    def test_a_bank_grows_against_last_year_too(self, market):
        market.statement["BANK"] = _statement(BANK)
        text = get_fundamentals_result("BANK").text
        assert "Same quarter a year earlier (2025-09-30): Revenue ₹4300.0Cr | " \
               "Net interest income ₹2500.0Cr" in text
        # 4772.23/4300 = +11.0%; 2819.78/2500 = +12.8%
        assert "Revenue YoY: +11.0% | Net interest income YoY: +12.8%" in text
        assert "EBITDA" not in text


class TestEbitdaIsEbitda:
    @pytest.mark.parametrize("ticker,rows,margin", [
        ("WELSPUNLIV", WELSPUNLIV, 13.02),   # was 30.6; the company says 12.9
        ("DALMIASUG", DALMIASUG, 13.50),     # was 7.4; the company says ₹144 Cr of ₹1,061 Cr
    ])
    def test_the_margin_is_the_companys(self, market, ticker, rows, margin):
        market.statement[ticker] = _statement(rows)
        fin = get_financials(ticker)
        assert fin["ebitda_margin_pct"] == pytest.approx(margin, abs=0.01)
        assert fin["profit_line"] == "EBITDA"

    def test_without_depreciation_it_is_called_ebit(self, market):
        """VRL's EBITDA margin is 23%. Yahoo has only its EBIT, 16.8%: the
        prompt says so and never calls it EBITDA."""
        market.statement["VRLLOG"] = _statement(VRLLOG)
        fin, text = get_financials("VRLLOG"), get_fundamentals_result("VRLLOG").text
        assert fin["profit_line"] == "EBIT"
        assert fin["ebitda_margin_pct"] is None and fin["quarterly_ebitda_cr"] is None
        assert "EBIT (after depreciation; EBITDA not reported) (quarterly): " \
               "2026-09-30: ₹161.8Cr" in text
        assert "EBIT YoY: +73.2% | EBIT Margin: 16.8%" in text        # 161.8/93.4, 161.8/961.9
        assert "EBITDA Margin" not in text

    @pytest.mark.parametrize("row,label", [
        ("Operating Income", "Operating income"), ("Gross Profit", "Gross profit")])
    def test_any_other_row_goes_by_its_own_name(self, market, row, label):
        market.statement["X"] = _statement({"Total Revenue": [1000.0, 900.0, 850.0, 800.0, 750.0],
                                            row: [400.0, 380.0, 370.0, 360.0, 320.0]})
        text = get_fundamentals_result("X").text
        assert f"{label} Margin: 40.0%" in text and f"{label} YoY: +25.0%" in text
        assert "EBITDA Margin" not in text

    def test_a_blank_newest_ebitda_reads_the_next_row_and_stays_usable(self, market):
        """The other rows have the newest quarter: the statement is not
        `fallback` (the gate would abstain) for one blank derived row."""
        rows = {**DALMIASUG, "Normalized EBITDA": [NAN] + DALMIASUG["Normalized EBITDA"][1:]}
        market.statement["X"] = _statement(rows)
        res = get_fundamentals_result("X")
        assert res.status == fr.STATUS_OK, res.reason
        assert "EBIT Margin: 10.2%" in res.text                       # 108.1 / 1060.81

    def test_an_older_quarter_without_depreciation_is_not_shown_as_ebitda(self, market):
        """March without depreciation: Yahoo's "EBITDA" of that quarter is its
        EBIT, and a trend across the two would be invented."""
        rows = {**DALMIASUG, "Reconciled Depreciation": [35.2, 34.4, NAN, 33.0, 34.5],
                "Normalized EBITDA": [143.2, 70.8, 167.6, 138.1, 76.0]}
        market.statement["X"] = _statement(rows)
        res = get_fundamentals_result("X")
        assert res.status == fr.STATUS_OK, res.reason
        assert "2026-03-31: not reported | 2025-12-31: ₹138.1Cr" in res.text
        assert "167.6" not in res.text
