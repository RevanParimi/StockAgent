"""FIX-098, step 2: a buyback the analyst reads in the news is this company's,
and no larger than one can be.

Two of the buys of 22 and 23 Dec 2026 rested on one that was not. VRLLOG: a
headline had "₹2800 cr" where the company's buyback was ₹280 Cr. DALMIASUG: a
post about the sugar company carried the ₹700 Cr buyback of Dalmia Bharat, the
cement maker; none of the sugar company's 656 NSE filings names a buyback.

The lines, filings, market values and book values are those of the two dives
and of 31 Dec 2026.

What stands in their place says nothing the analyst can score. A first version
said why ("NSE has no share buyback filed by DALMIASUG", "over half the
company's book value"); in a replay of 8 analyses each, three then counted "no
buyback filed" as a risk and one the book-value rule as a fact of the company.
The second said "not this company's" of whatever went, and the review of
31 Dec 2026 found it said of the company's own headline, dividend and pledge:
`TestTheCompanysOwnNewsStays` holds production's lines, titles as printed.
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
VRL_HEAD = "VRL Logistics posts record Q1FY27 profit, approves ₹2800 cr buyback"
VRL_LINE = f"• [Date: 2026-08-04] {VRL_HEAD}: VRL Logistics Limited reported a strong quarter ..."
DALMIA_HEAD = "🚀 DALMIA BHARAT SUGAR INDUSTRIES CMP: ₹524.15 📊 ..."
DALMIA_TITLE = f"• [Date: date unknown] {DALMIA_HEAD}: "
DALMIA_TEXT = ("Dalmia Bharat Share Buyback: ₹700 Crore at 18.28% Premium Over BSE Price Dalmia Bharat "
               "approved a share buyback of up to ₹700 crore, representing an 18.28% ...")
DALMIA_LINE = DALMIA_TITLE + DALMIA_TEXT
LEFT_OUT = "[left out]"
# The two pages of the second search and three rows of the company news that
# the first filter spoiled (8 to 28 Dec 2026). SIS's sentence stands on every
# results page of that site.
SIS = ("SIS Limited will also consider a share buyback, Pearl Global Industries a bonus issue and "
       "stock split, Industrial Investment Trust a buyback, and Tips Music a buyback alongside their "
       "results. ")
EMCURE = {"url": "https://www.cnbctv18.com/market/earnings/emcure-pharma-growth-outlook-domestic-"
                 "global-pipeline-alpha-article-20026649.htm",
          "title": "Emcure confident of 20% FY27 growth as domestic business and global pipeline gain "
                   "traction - CNBC TV18",
          "text": "Summary Samit Mehta, COO and Whole-time Director of Emcure Pharmaceuticals sees "
                  "sustained growth ahead, backed by a stronger domestic business."}
GULF = {"url": "https://www.cnbctv18.com/market/earnings/gulf-oil-lubricants-capacity-expansion-march-"
               "results-boardroom-alpha-article-20023153.htm",
        "title": "Gulf Oil to invest ₹55 crore in expansion as plants run near full capacity - CNBC TV18",
        "text": "Summary ## Gulf Oil Lubricants India is investing ₹55 crore to expand its Chennai and "
                "Silvassa facilities as strong demand pushes existing plants close to full capacity."}
METROPOLIS = {"title": "She quit her job and built a Rs 13000 crore company. ...",
              "snippet": "At 36, Metropolis Healthcare's Ameera Shah pledged all her company shares to "
                         "secure a Rs 600 crore loan at 20% interest and buy back Warburg Pincus' stake."}
SHARDA = {"title": "Sharda Motor Industries Dividends and Buybacks",
          "snippet": "Sharda Motor Industries' (NSEI:SHARDAMOTR) dividend yield is 1.74%. Dividend "
                     "payments have increased over the last 10 years and are covered by earnings with ..."}
ALIVUS = {"title": "Stock Market Today: All You Need To Know Before Going ...",
          "snippet": "Alivus Life Sciences: Acquired an additional 10.99% stake in IQGEN-X Pharma. "
                     "Holding in the company now stands at 76%. Buyback opens Dec. 1 and closes Dec. 7."}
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


def _check(text, nse_data, ticker="VRLLOG", today=TODAY, heads=(DALMIA_HEAD,)):
    return buyback_check.check_buybacks(text, ticker, nse_data, heads, today=today)


def _news(nse_data, text, head="A post", ticker="DALMIASUG"):
    """(what the analyst reads after the date of one result, the note)."""
    tag = "• [Date: 2026-12-01] "
    out, note = _check(f"{tag}{head}: {text}", nse_data, ticker, heads=(head,))
    assert out.startswith(tag)
    return out[len(tag):], note


class TestAnotherCompanysBuyback:
    @pytest.fixture(autouse=True)
    def _dalmia(self, company):
        company["info"] = DALMIA

    def test_a_buyback_nse_never_heard_of_is_taken_out(self, company):
        text, note = _check(f"{OTHER_LINE}\n{DALMIA_LINE}", NONE_FILED, "DALMIASUG")
        assert text == f"{OTHER_LINE}\n{DALMIA_TITLE}{LEFT_OUT}"
        assert note == "1 buyback sentence left out: no NSE filing by this company"

    @pytest.mark.parametrize("news,left", [
        ("Q2 profit up 9% on the year. Dalmia Bharat Ltd. approves a Rs. 700 crore buyback. Sugar "
         "prices rose in November.",
         f"Q2 profit up 9% on the year. {LEFT_OUT} Sugar prices rose in November."),
        ("Dalmia Bharat buyback opens! The buyback closes on 9 Dec. Ethanol output rose 12.5% ...",
         f"{LEFT_OUT} Ethanol output rose 12.5% ..."),
        ("Crushing began on 2 Nov ... Dalmia Bharat buys back shares; buyback at ₹2,300 ... "
         "The mill at Ramgarh reopened",
         f"Crushing began on 2 Nov ... {LEFT_OUT} The mill at Ramgarh reopened"),
        ("Buyback at Dalmia Bharat", LEFT_OUT),
        ("Dalmia Bharat Ltd to buy back 30.4 lakh shares at ₹2,300 each. Sugar prices rose.",
         f"{LEFT_OUT} Sugar prices rose."),
        ("Dalmia Bharat approves buy back worth ₹700 crore. Sugar prices rose.",
         f"{LEFT_OUT} Sugar prices rose."),
        ("Dalmia Bharat approves a buyback of approx. ₹700 crore. Sugar prices rose.",
         f"{LEFT_OUT} Sugar prices rose."),
        ("Dalmia Bharat approves a buyback of equity shares and debt repayment. Sugar prices rose.",
         f"{LEFT_OUT} Sugar prices rose."),
        ("Dalmia Bharat may pay a dividend or buyback of ₹700 crore. Sugar prices rose.",
         f"{LEFT_OUT} Sugar prices rose."),
        ("Buyback opens Dec. 1 and closes Dec. 7. Ethanol output rose in Dec. Sugar prices too",
         f"{LEFT_OUT} Ethanol output rose in Dec. Sugar prices too"),
        ("Crushing rose 9% • Dalmia Bharat approves a ₹700 crore buyback • Ethanol output rose",
         f"Crushing rose 9% {LEFT_OUT} • Ethanol output rose"),
    ])
    def test_the_other_sentences_stay(self, company, news, left):
        text, _ = _check(f"• [Date: 2026-12-01] {news}", NONE_FILED, "DALMIASUG")
        assert text == f"• [Date: 2026-12-01] {left}"

    def test_what_stands_there_says_nothing_of_a_buyback(self, company):
        """Nor whose it is: the check does not know, it only has no filing."""
        text, _ = _check(DALMIA_LINE, NONE_FILED, "DALMIASUG")
        assert not buyback_check.BUYBACK.search(text)
        assert not any(word in text for word in ("700", "NSE", "company", "filed", "filing"))

    def test_a_headline_that_names_it_goes_and_its_text_stays(self, company):
        text, note = _news(NONE_FILED, "Sugar prices rose in November.",
                           head="Dalmia Bharat approves ₹700 crore buyback")
        assert text == f"{LEFT_OUT}: Sugar prices rose in November."
        assert note == "1 buyback sentence left out: no NSE filing by this company"

    def test_a_link_that_names_it_goes_too(self, company):
        head = ("Dalmia Bharat approves ₹700 crore buyback - X "
                "(https://x.example/dalmia-bharat-share-buyback-700-crore)")
        assert _news(NONE_FILED, "Sugar prices rose.", head=head)[0] == f"{LEFT_OUT}: Sugar prices rose."

    def test_a_line_break_inside_a_result_hides_nothing(self, company):
        text, _ = _news(NONE_FILED, "Sugar prices rose.\nDalmia Bharat approves a ₹700 crore buyback.")
        assert text == f"A post: Sugar prices rose.\n{LEFT_OUT}"

    def test_an_old_buyback_does_not_vouch_for_a_new_one(self, company):
        old = {"error": None, "buyback": {"filings_read": 90, "newest": "2024-08-05"}}
        assert _check(DALMIA_LINE, old, "DALMIASUG")[0] == DALMIA_TITLE + LEFT_OUT

    @pytest.mark.parametrize("case,nse_data", [
        ("the prefetch never ran", {}),
        ("it failed", {"error": "ReadTimeout", "announcements": []}),
        ("it answered without a filing", {"error": None,
                                          "buyback": {"filings_read": 0, "newest": None}}),
    ])
    def test_without_nses_list_nothing_is_said_about_it(self, company, case, nse_data):
        """No answer from NSE is not "NSE has none"."""
        assert _check(DALMIA_LINE, nse_data, "DALMIASUG") == (DALMIA_LINE, None), case


class TestTheCompanysOwnNewsStays:
    """No buyback filed, and the words that name one are not another's news."""

    @pytest.mark.parametrize("row", [METROPOLIS, SHARDA], ids=["METROPOLIS", "SHARDAMOTR"])
    def test_the_rows_of_the_company_news(self, company, row):
        text, note = _news(NONE_FILED, row["snippet"], head=row["title"])
        assert (text, note) == (f"{row['title']}: {row['snippet']}", None)

    @pytest.mark.parametrize("page", [EMCURE, GULF], ids=["EMCURE", "GULFOILLUB"])
    def test_the_pages_of_the_second_search_keep_headline_link_and_text(self, company, page):
        head = f"{page['title']} ({page['url']})"
        text, note = _news(NONE_FILED, SIS + page["text"], head=head)
        assert text == f"{head}: {LEFT_OUT} {page['text']}"
        assert note == "1 buyback sentence left out: no NSE filing by this company"

    def test_a_short_month_does_not_end_the_sentence(self, company):
        text, _ = _news(NONE_FILED, ALIVUS["snippet"], head=ALIVUS["title"])
        assert text == (f"{ALIVUS['title']}: Alivus Life Sciences: Acquired an additional 10.99% stake "
                        f"in IQGEN-X Pharma. Holding in the company now stands at 76%. {LEFT_OUT}")

    @pytest.mark.parametrize("own", [
        # Production's words on IGIL, MOTILALOFS, GHCLTEXTIL and PVRINOX.
        "Cash priorities are reinvestment, M&A, then dividends or buybacks.",
        "Net worth compounded at 25%, after three buybacks and consistent dividend payouts.",
        "Focus on growth and reinvestment; no current plans for buyback despite healthy cash flow.",
        "It returns 30% of annual surplus cash via dividend and/or buyback at Board's discretion.",
        # The same faults in other words.
        "The founder will buy back his 12% holding from the fund.",
        "It approved a buyback of its 9.5% debentures due in 2028.",
        # What a company sells or orders, taken back: no share is meant.
        "It offers a 60% assured buyback on the Windsor EV.",
        "Every electric scooter comes with a buyback guarantee of three years.",
        "A buy-back agreement covers 80% of the plant's output.",
        "The order has a buy back arrangement for engines worth ₹700 crore.",
        "Gold buyback was 40% of jewellery sales.",
        "The buyback of used batteries starts in May.",
        "The founder may buy back the 26% equity stake sold to Actis.",
    ])
    def test_a_policy_or_a_purchase_from_others_is_no_buyback(self, company, own):
        assert _news(NONE_FILED, own) == (f"A post: {own}", None)

    def test_a_result_whose_headline_is_not_known_is_still_checked(self, company):
        text, _ = _check(DALMIA_LINE, NONE_FILED, "DALMIASUG", heads=())
        assert "700" not in text and "18.28" not in text


class TestAnAmountNoBuybackCanHave:
    def test_the_misprint_does_not_reach_the_analyst(self, company):
        text, note = _check(VRL_LINE, FILED, heads=(VRL_HEAD,))
        assert "2800" not in text and "buyback" in text
        assert text == VRL_LINE.replace("₹2800 cr", "[amount unclear]")
        assert note == "1 buyback amount left out as impossible"

    @pytest.mark.parametrize("claim", [
        "approves Rs 2,800 crore share buyback", "buyback of up to ₹2,800 crore approved",
        "Rs. 2,800-crore buyback opens", "share buy-back worth INR 2800 crores",
        "Share Buyback: ₹2,800 Crore at a premium", "buyback of 87,50,000 shares for ₹28 billion",
    ])
    def test_however_it_is_written(self, company, claim):
        text, _ = _check(f"• [Date: 2026-08-04] {claim}", FILED)
        assert "[amount unclear]" in text and "800" not in text and "28 billion" not in text, text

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

    @pytest.mark.parametrize("own", [
        "The founders buy back Warburg Pincus' stake for ₹2,800 crore",
        "It returned cash by buybacks of ₹2,800 crore since 2010",
    ])
    def test_the_price_of_something_else_stays(self, company, own):
        assert _news(FILED, own, ticker="VRLLOG") == (f"A post: {own}", None)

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
        """The headline goes, and its amount with it."""
        text, note = _check(VRL_LINE, NONE_FILED, heads=(VRL_HEAD,))
        assert text == f"• [Date: 2026-08-04] {LEFT_OUT}: VRL Logistics Limited reported a strong quarter ..."
        assert note == "1 buyback sentence left out: no NSE filing by this company"
        assert company["asked"] == 0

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

    @pytest.mark.parametrize("day", ["-", "", None, "2026-10-26 13:32:39"])
    def test_a_buyback_on_a_day_that_cannot_be_read_is_not_none_filed(self, monkeypatch, company, day):
        """The company did file one. Were its day passed over, NSE writing days
        another way would take every true buyback out of the news."""
        _nse(monkeypatch, announcements=ROUTINE + [{"an_dt": day, "desc": "Buyback"}])
        got = nse_announcements.prefetch_nse_data("VRLLOG")
        assert "buyback" not in got and got["error"] is None
        line = "• [Date: 2026-10-26] VRL Logistics opens its ₹280 crore buyback"
        assert _check(line, got) == (line, None)

    def test_a_failed_read_claims_nothing(self, monkeypatch):
        _nse(monkeypatch, announcements=ROUTINE, fail=TimeoutError("slow"))
        got = nse_announcements.prefetch_nse_data("DALMIASUG")
        assert got["error"] and "buyback" not in got


class TestThePrompt:
    """Production's rows, through the code that prints them."""

    @pytest.fixture(autouse=True)
    def _only_the_company_section(self, monkeypatch, company):
        company["info"] = DALMIA
        import services.data.context.bundle_builder as bb
        for name in ("_fetch_sector_policy_news", "_fetch_macro_context", "_fetch_policy_deep_dive",
                     "_fetch_fundamentals", "_fetch_technicals", "_fetch_commodities",
                     "_fetch_flows_sentiment", "_fetch_peers_valuation", "_fetch_dossier"):
            monkeypatch.setattr(bb, name, lambda *a, **k: "x")

    @staticmethod
    def _bundle(monkeypatch, rows, **kw):
        monkeypatch.setattr(news, "search_serper", lambda *a, **k: [dict(r) for r in rows])
        query = StockQuery(ticker="DALMIASUG", company_name="Dalmia Bharat Sugar and Industries",
                           nse_data=NONE_FILED)
        return build_sector_bundle(query, "generic", **kw)

    def test_the_analyst_never_reads_it_and_the_shadow_keeps_the_raw_line(self, monkeypatch):
        rows = [{"title": DALMIA_HEAD, "date": "", "link": "u", "snippet": DALMIA_TEXT},
                {**SHARDA, "date": "", "link": "u"}, {**METROPOLIS, "date": "", "link": "u"}]
        bundle = self._bundle(monkeypatch, rows)
        prompt = bundle.to_prompt_text()
        assert f"{DALMIA_HEAD}: {LEFT_OUT}\n" in prompt and "₹700 crore" not in prompt
        for row in (SHARDA, METROPOLIS):
            assert f"{row['title']}: {row['snippet']}" in prompt
        assert bundle.section_status["company_news"] == "ok"
        assert "no NSE filing" in bundle.section_provenance["company_news"]["reason"]
        assert bundle.company_search["results"] == rows

    def test_a_result_with_only_a_description_has_a_headline_too(self, monkeypatch):
        """The printer's own fallback: the description stands for both."""
        row = {"description": "Sugar prices rose. Dalmia Bharat approves a ₹700 crore buyback",
               "publishedAt": "", "url": "u"}
        monkeypatch.setattr(news, "search_newsapi", lambda *a, **k: [dict(row)])
        prompt = self._bundle(monkeypatch, []).to_prompt_text()
        kept = f"Sugar prices rose. {LEFT_OUT}"
        assert f"{kept}: {kept}" in prompt

    def test_the_second_searchs_pages_keep_their_headline(self, monkeypatch, tmp_path):
        from services.data.fetchers import search_shadow as ss
        for where in (second_search.settings, ss.settings):
            monkeypatch.setattr(where, "OPENROUTER_API_KEY", "sk-or-test-never-sent")
        monkeypatch.setattr(second_search.settings, "DISCOVERY_SECOND_SEARCH_ENGINE", {"engine": "exa"})
        monkeypatch.setattr(ss, "BUDGET_FILE", tmp_path / "budget.json")
        monkeypatch.setattr("services.clients.llm_client.record_llm_call", lambda *a, **k: None)
        pages = [{"url": p["url"], "title": p["title"], "excerpt": SIS + p["text"]} for p in (EMCURE, GULF)]
        monkeypatch.setattr(ss, "search_web", lambda *a, **k: {
            "engine": "exa", "params": {"engine": "exa"}, "status": "ok", "reason": None, "model": "m",
            "cost_usd": 0.0, "seconds": 1.0, "http_status": 200, "tokens": {"in": 1, "out": 1},
            "results": [dict(p) for p in pages]})
        monkeypatch.setattr(ss, "read_page_date", lambda url: {
            "date": "2026-12-01", "date_source": "page metadata", "date_strength": "strong", "fetch": "html"})
        bundle = self._bundle(monkeypatch, [{"title": "t", "date": "", "link": "u", "snippet": "s"}],
                              second_search_on=TODAY)
        for page in (EMCURE, GULF):
            assert (f"• [Date: 2026-12-01] {page['title']} ({page['url']}): {LEFT_OUT} "
                    f"{page['text'][:60]}") in bundle.company_excerpts
        assert "SIS Limited" not in bundle.company_excerpts
        record = bundle.section_provenance["company_news"]["second_search"]
        assert record["buyback_check"] == "2 buyback sentences left out: no NSE filing by this company"
        assert SIS in bundle.company_search["engines"][0]["results"][0]["excerpt"]
