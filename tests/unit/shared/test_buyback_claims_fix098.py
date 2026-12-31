"""FIX-098, step 2: a buyback the analyst reads in the news is this company's,
and no larger than one can be.

Two of the buys of 22 and 23 Dec 2026 rested on one that was not. VRLLOG: a
headline had "₹2800 cr" where the company's buyback was ₹280 Cr. DALMIASUG: a
post about the sugar company carried the ₹700 Cr buyback of Dalmia Bharat, the
cement maker; none of the sugar company's 656 NSE filings names a buyback.

The lines, filings, market values and book values are those of the two dives
and of 31 Dec 2026.
"""
from __future__ import annotations

import sys
import types
from datetime import date

import pytest

from backend.shared.schemas.pipeline import StockQuery
from services.data.context import buyback_check
from services.data.context.bundle_builder import build_sector_bundle
from services.data.fetchers import fundamentals, news, nse_announcements, second_search

TODAY = date(2026, 12, 12)
VRL_LINE = ("• [Date: 2026-08-04] VRL Logistics posts record Q1FY27 profit, approves ₹2800 cr "
            "buyback: VRL Logistics Limited reported a strong quarter ...")
DALMIA_LINE = ("• [Date: date unknown] DALMIA BHARAT SUGAR INDUSTRIES CMP: ₹524.15: Dalmia Bharat "
               "Share Buyback: ₹700 Crore at 18.28% Premium Over BSE Price Dalmia Bharat approved "
               "a share buyback of up to ₹700 crore, representing an 18.28% ...")
OTHER_LINE = "• [Date: 2026-11-19] Q2 Results: revenue ₹1,060.81 crore, up 7% on the year"
FILED = {"error": None, "buyback": {"filings_read": 608, "newest": "2026-08-04"}}
NONE_FILED = {"error": None, "buyback": {"filings_read": 656, "newest": None}}
VRL = {"market_cap_cr": 5060.39, "pb_ratio": 4.02}        # book ₹1,259 Cr
DALMIA = {"market_cap_cr": 3814.26, "pb_ratio": 1.16}


@pytest.fixture
def company(monkeypatch):
    """The company's market value and P/B; counts how often Yahoo is asked."""
    box = {"info": VRL, "asked": 0}

    def info(ticker):
        box["asked"] += 1
        return dict(box["info"])

    monkeypatch.setattr(fundamentals, "get_company_info", info)
    return box


def _check(text, nse_data, ticker="VRLLOG", today=TODAY):
    return buyback_check.check_buybacks(text, ticker, nse_data, today=today)


class TestAnotherCompanysBuyback:
    @pytest.fixture(autouse=True)
    def _dalmia(self, company):
        company["info"] = DALMIA

    def test_a_buyback_nse_never_heard_of_is_marked(self, company):
        text, note = _check(f"{OTHER_LINE}\n{DALMIA_LINE}", NONE_FILED, "DALMIASUG")
        first, second = text.split("\n")
        assert first == OTHER_LINE
        assert second.startswith(DALMIA_LINE)
        assert "NSE has no share buyback filed by DALMIASUG in the last 12 months" in second
        assert "Do not count it" in second
        assert note == "1 buyback line without an NSE filing by this company"

    def test_an_old_buyback_does_not_vouch_for_a_new_one(self, company):
        old = {"error": None, "buyback": {"filings_read": 90, "newest": "2024-08-05"}}
        assert "Do not count it" in _check(DALMIA_LINE, old, "DALMIASUG")[0]

    @pytest.mark.parametrize("case,nse_data", [
        ("the prefetch never ran", {}),
        ("it failed", {"error": "ReadTimeout", "announcements": []}),
        ("it answered without a filing", {"error": None,
                                          "buyback": {"filings_read": 0, "newest": None}}),
    ])
    def test_without_nses_list_nothing_is_said_about_it(self, company, case, nse_data):
        """No answer from NSE is not "NSE has none"."""
        assert _check(DALMIA_LINE, nse_data, "DALMIASUG") == (DALMIA_LINE, None), case


class TestAnAmountNoBuybackCanHave:
    def test_the_misprint_does_not_reach_the_analyst(self, company):
        text, note = _check(VRL_LINE, FILED)
        assert "2800" not in text and "buyback" in text
        assert "[amount left out: over half the company's book value; the law allows a " \
               "buyback of a quarter]" in text
        assert text.endswith("buyback: VRL Logistics Limited reported a strong quarter ...")
        assert note == "1 buyback amount left out as impossible"

    @pytest.mark.parametrize("claim", [
        "approves Rs 2,800 crore share buyback", "buyback of up to ₹2,800 crore approved",
        "Rs. 2,800-crore buyback opens", "share buy-back worth INR 2800 crores",
        "Share Buyback: ₹2,800 Crore at a premium", "buyback of 87,50,000 shares for ₹28 billion",
    ])
    def test_however_it_is_written(self, company, claim):
        text, _ = _check(f"• [Date: 2026-08-04] {claim}", FILED)
        assert "amount left out" in text and "800" not in text and "28 billion" not in text, text

    @pytest.mark.parametrize("claim", [
        "approves ₹280 crore buyback at ₹320 a share",                       # the true one
        "revenue rises to ₹2,800 crore; board approves buyback",
        "buyback opens, Q1 revenue ₹2,800 crore",
        "buyback approved and ₹2,800 crore capex planned",
        "announces buyback; order book ₹2,800 crore",
        "market value of ₹5,060 crore, buyback on 22 October",
    ])
    def test_a_possible_amount_or_another_figure_stays(self, company, claim):
        line = f"• [Date: 2026-08-04] {claim}"
        assert _check(line, FILED) == (line, None)

    def test_the_book_after_the_buyback_still_allows_it(self, company):
        """A completed buyback has left the book: ₹280 Cr of ₹880 Cr is 32%."""
        company["info"] = {"market_cap_cr": 5060.39, "pb_ratio": 5.75}
        line = "• [Date: 2026-11-12] completes ₹280 crore buyback"
        assert _check(line, FILED) == (line, None)

    def test_a_book_value_in_dollars_refuses_nothing(self, company):
        """Yahoo has given book value in dollars for companies that report in
        them. A buyback of 3% of the market value is then no misprint."""
        company["info"] = {"market_cap_cr": 600_000.0, "pb_ratio": 210.0}
        line = "• [Date: 2026-11-12] Infosys approves ₹18,000 crore buyback"
        assert _check(line, FILED, "INFY") == (line, None)

    @pytest.mark.parametrize("info", [{}, {"market_cap_cr": 0.0, "pb_ratio": 0.0},
                                      {"market_cap_cr": 5060.39, "pb_ratio": -3.0}])
    def test_without_a_book_value_no_amount_is_judged(self, company, info):
        company["info"] = info
        assert _check(VRL_LINE, FILED) == (VRL_LINE, None)


class TestTheRestIsUntouched:
    def test_no_buyback_no_change_and_no_call(self, company):
        text = f"\n--- Search: VRL buyback ---\n{OTHER_LINE}"
        assert _check(text, NONE_FILED) == (text, None)
        assert company["asked"] == 0

    def test_both_faults_in_one_line(self, company):
        text, note = _check(VRL_LINE, NONE_FILED)
        assert "2800" not in text and text.endswith("Do not count it.]")
        assert note == ("1 buyback line without an NSE filing by this company; "
                        "1 buyback amount left out as impossible")

    def test_a_failure_leaves_the_text(self, company, monkeypatch):
        def broken(ticker):
            raise RuntimeError("yahoo down")
        monkeypatch.setattr(fundamentals, "get_company_info", broken)
        assert _check(VRL_LINE, FILED) == (VRL_LINE, None)


# ---------------------------------------------------------------------------
# NSE's list, and the way to the prompt
# ---------------------------------------------------------------------------

def _nse(monkeypatch, *, announcements=(), board=(), actions=(), fail=None):
    class NSE:
        def __init__(self, download_folder):
            pass

        def announcements(self, symbol):
            return list(announcements)

        def boardMeetings(self, symbol):
            return list(board)

        def actions(self, symbol):
            if fail:
                raise fail
            return list(actions)

        def exit(self):
            pass

    monkeypatch.setitem(sys.modules, "nse", types.SimpleNamespace(NSE=NSE))
    monkeypatch.setattr(nse_announcements, "_SLEEP_BETWEEN_CALLS", 0)
    import services.data.fetchers.nse_key_registry as registry
    monkeypatch.setattr(registry, "get_mapping", lambda *a: {"desc": "desc"})


ROUTINE = [{"an_dt": f"{d:02d}-Nov-2026 10:00:00", "desc": "General Updates",
            "attchmntText": "newspaper publication"} for d in range(28, 13, -1)]


class TestNsesList:
    def test_a_filing_past_the_ten_rows_kept_is_found(self, monkeypatch):
        rows = ROUTINE + [{"an_dt": "26-Oct-2026 13:32:39", "desc": "Buyback", "attchmntText": "x"},
                          {"an_dt": "04-Aug-2026 12:54:25", "desc": "Outcome of Board Meeting",
                           "attchmntText": "held on August 04, 2026, regarding buy back."}]
        _nse(monkeypatch, announcements=rows)
        got = nse_announcements.prefetch_nse_data("VRLLOG")
        assert got["error"] is None and len(got["announcements"]) == 10
        assert got["buyback"] == {"filings_read": 17, "newest": "2026-10-26"}

    @pytest.mark.parametrize("source", [
        {"board": [{"bm_date": "23-Nov-2026", "bm_purpose": "Buyback/Other business matters",
                    "bm_desc": "To consider buyback for equity shares"}]},
        {"actions": [{"subject": "Buy Back", "exDate": "23-Nov-2026"}]},
    ])
    def test_a_board_meeting_or_an_action_counts_too(self, monkeypatch, source):
        _nse(monkeypatch, announcements=ROUTINE, **source)
        assert nse_announcements.prefetch_nse_data("DALBHARAT")["buyback"]["newest"] == "2026-11-23"

    def test_none_filed(self, monkeypatch):
        _nse(monkeypatch, announcements=ROUTINE, actions=[{"subject": "Demerger",
                                                          "exDate": "31-Oct-2025"}])
        got = nse_announcements.prefetch_nse_data("DALMIASUG")
        assert got["buyback"] == {"filings_read": 15, "newest": None}

    def test_a_failed_read_claims_nothing(self, monkeypatch):
        _nse(monkeypatch, announcements=ROUTINE, fail=TimeoutError("slow"))
        got = nse_announcements.prefetch_nse_data("DALMIASUG")
        assert got["error"] and "buyback" not in got


class TestThePrompt:
    @pytest.fixture(autouse=True)
    def _only_the_company_section(self, monkeypatch, company):
        company["info"] = DALMIA
        import services.data.context.bundle_builder as bb
        for name in ("_fetch_sector_policy_news", "_fetch_macro_context", "_fetch_policy_deep_dive",
                     "_fetch_fundamentals", "_fetch_technicals", "_fetch_commodities",
                     "_fetch_flows_sentiment", "_fetch_peers_valuation", "_fetch_dossier"):
            monkeypatch.setattr(bb, name, lambda *a, **k: "x")

    def _query(self, nse_data):
        return StockQuery(ticker="DALMIASUG", company_name="Dalmia Bharat Sugar and Industries",
                          nse_data=nse_data)

    def test_the_analyst_reads_the_mark_and_the_shadow_keeps_the_raw_line(self, monkeypatch):
        row = {"title": "DALMIA BHARAT SUGAR INDUSTRIES", "date": "", "link": "u",
               "snippet": "Dalmia Bharat approved a share buyback of up to ₹700 crore"}
        monkeypatch.setattr(news, "search_serper", lambda *a, **k: [dict(row)])
        bundle = build_sector_bundle(self._query(NONE_FILED), "generic")
        assert "NSE has no share buyback filed by DALMIASUG" in bundle.to_prompt_text()
        assert bundle.section_status["company_news"] == "ok"
        assert "without an NSE filing" in bundle.section_provenance["company_news"]["reason"]
        assert bundle.company_search["results"] == [row]

    def test_the_second_searchs_excerpts_are_checked_too(self, monkeypatch):
        monkeypatch.setattr(news, "search_serper", lambda *a, **k: [
            {"title": "t", "date": "", "link": "u", "snippet": "s"}])
        line = "• [Date: 2026-12-01] Dalmia Bharat (https://x): approves ₹700 crore buyback"
        monkeypatch.setattr(second_search, "read", lambda *a, **k: {
            "status": "ok", "engine": "exa", "reason": None, "cost_usd": 0, "seconds": 0,
            "items": [{}], "left_out": {}, "block": f"Web pages\n{line}", "entry": {}})
        bundle = build_sector_bundle(self._query(NONE_FILED), "generic", second_search_on=TODAY)
        assert f"{line} [Check: NSE has no share buyback filed by DALMIASUG" in bundle.company_excerpts
        record = bundle.section_provenance["company_news"]["second_search"]
        assert record["buyback_check"] == "1 buyback line without an NSE filing by this company"
