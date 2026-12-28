"""FIX-095: the words that let an NSE announcement sell are read more exactly.

FIX-092 lets an announcement the model calls high and negative sell only when
NSE's own words name a reason. Its review read a year of NSE's list, 181,786
filings, and found six ways the words were read wrongly: a region's chief
executive as the company's, a company with a longer name as the filer, "the
Company's subsidiary" as the company, a text cut at 600 characters, "Sales" in
a company's name as a sale, and a year as a count of shares.

The texts in capitals are NSE's own, whole; the rest are made up. The dates
are moved into the one holding of test_announcement_kinds_fix092.py, bought on
5 October 2026 and reviewed on session 10.
"""
from __future__ import annotations

import json
import time

import pytest

from core.events import sale_kinds
from core.events.classify import classify_items
from core.events.sources import SourceItem
from tests.unit.test_announcement_kinds_fix092 import _filing, _outcome, _review

BSOFT = ("Resignation", (
    "BIRLASOFT LIMITED has informed the Exchange regarding Resignation of Mr. Manjunath "
    "Kygonahally as Chief Executive Officer Rest of the World & Global Head - Strategic Growth "
    "Initiatives, a SMP of the Company w.e.f. March 31, 2026."))
PRICOLLTD = ("Press Release", (
    "Pricol Limited has informed the Exchange regarding a press release dated November 13, 2026, "
    "titled \"Pricol and Warburg Pincus Jointly Announce Agreement for Promoter Stake Sale in "
    "Pricol Autotech Limited\"."))
EUROPRATIK = ("General Updates", (
    "Euro Pratik Sales Limited has informed the Exchange about Intimation pursuant to the listing"
    " of the equity share of the Company on BSE SME Platform w.e.f. July 23, 2025, the Company''s"
    " CIN and status has been updated as Listed Public Company on the MCA Portal."))
SKYGOLD = ("Outcome of Board Meeting", (
    "We wish to inform you that the Board of Directors of the Company at its meeting held today "
    "i.e., 09th May, 2026 has considered and approved the appointment of M/s. M S K A & "
    "Associates LLP (Formerly known as M S K A & Associates), Chartered Accountants as the "
    "Statutory Auditors of the Company to hold office from the date of appointment until the "
    "conclusion of the ensuing Annual General Meeting of the Company; subject to approval of the "
    "members in the ensuing General Meeting of the Company, to fill the casual vacancy arising as"
    " a result of the stepping down of M/s. V J Shah & Co., the erstwhile / outgoing statutory "
    "auditors of the Company."))
BCONCEPTS = ("Updates", (
    "Brand Concepts Limited has informed the Exchange regarding 'Disclosure under Regulation 4(1)"
    " of the Securities and Exchange Board of India (Prohibition of Insider Trading) Regulations,"
    " 2015 ( Insider Trading Regulations ) paragraph 8.1(a) of the Code of Conduct for Prevention"
    " of Insider Trading of Brand Concepts Limited (the Code ); and under Regulation 7(2) of the "
    "Insider Trading Regulations by Mr. Pradeep Maheshwari (Seller) Promoter of the Company for "
    "disposing of 16,24,220 (Sixteen Lacs, Twenty Four Thousand & Two hundred & Twenty Only) "
    "equity shares constituting 13.01% of the shareholding of the company pursuant to inter se "
    "transfer of shares through off-market transactions'."))
AIAENG = ("Outcome of Board Meeting", (
    "AIA Engineering Limited has informed the Exchange regarding Outcome of Board Meeting held on"
    " April 20, 2026. - Pursuant to Regulation 30 of the SEBI (Listing Obligations and Disclosure"
    " Requirements) Regulations, 2015, we hereby inform you that based on the recommendations of "
    "the Nomination and Remuneration Committee, the Board of Directors of the Company has "
    "appointed Mr. Malay Jayendra Dalal (DIN: 01896746) as an Additional Director (Non-Executive,"
    " Independent) of the Company on April 20, 2026 for the first term of 5 years i.e. upto April"
    " 19, 2031, subject to approval of the shareholders to be obtained within three months "
    "hereof. Pursuant to regulation 30 of SEBI (Listing Obligations and Disclosure Requirements) "
    "Regulations, 2015, as amended from time to time, we wish to inform that Mr. Rajendra "
    "Shantilal Shah (DIN: 00061922), Non- Executive Non-Independent Director has tendered his "
    "resignation from the position of Non- Executive Non-Independent Director and Chairman of the"
    " Company with effect from the close of business hours on 20th April, 2026.This is also to "
    "inform you that Mr. Bhadresh Kantilal Shah, Managing Director of the Company is appointed as"
    " the Chairman of the Company with effect from 21st April, 2026.The composition of the Board "
    "of Directors of the Company is in compliance with the requirements prescribed under the "
    "Companies Act, 2013 and SEBI (Listing Obligations and Disclosure Requirements) Regulations, "
    "2015"))
PUNJLLOYD = ("Corporate Insolvency Resolution Process", (
    "Punj Lloyd Limited has informed the Exchange about Corporate Insolvency Resolution Process :"
    " In continution of the announcement(s) dated February 12, 2026 & February 13, 2026 Further a"
    " meeting of the Liquidator with the successful bidder was conducted on February 28, 2026 "
    "wherein the detailed steps of implementation of the acquisition plan were discussed & "
    "auhtorisations for implementation of the acquisition plan were noted and the Corporate "
    "Debtor ( CD) has entered into a Business Transfer Agreement dated February 28, 2026 (BTA) "
    "for sale of (i)the Defence Unit of the CD to Adani Defence Systems and Technologies Ltd. "
    "(ADSTL) & (ii) Punj Lloyd Aviation Ltd. ( a subsidiary of CD) has entered into a Share "
    "Purchase Agreement on February 28, 2026 (SPA) for sale of shares of Air Works India ( "
    "Engineering) Pvt. Ltd. held by it to ADSTL in furtherance of implementation of the "
    "Acquisition plan and the NCLT order."))
PUNJLLOYD_AGAIN = ("Corporate Insolvency Resolution Process", (
    "Punj Lloyd Limited has informed the Exchange about Corporate Insolvency Resolution Process :"
    " In terms of Securities and Exchange Board of India (Lisitng Obligations & Disclosure "
    "Requirements) Regulations, 2015 (LODR) read with Schedule III of LODR and in furtherance of "
    "disclsoure letter(s) dated February 12, 2026 , February 13, 2026 & further vide our "
    "disclosure letter dated 28, 2026 informing the Exchange that the Corporate Debtor (CD) has "
    "(i) entered into a Business Transfer Agreement dated February 28, 2026 (BTA) for sale of "
    "Defence Unit of the CD to Adani Defence Systems and Technologies Ltd. (ADSTL) (ii) Punj "
    "Lloyd Aviation Limited (PLAL) (a subsidiary of CD) had entered into a Sale Purchase "
    "Agreement dated February 28, 2026 (SPA) for sale of Shares of Air Works India "
    "(Engineering)Pvt. Ltd. (Air Works) to ADSTL, the \"closing date\" as provided under the BTA & "
    "the SPA has occured today (i.e. 10.03.26). The Defence Unit of the CD stands transferred to "
    "ADSTL and the shares of Air Works hled by PLAL are being processed for transfer to ADSTL. "
    "(detailed discl. letter attached)"))
SITINET = ("Corporate Insolvency Resolution Process", (
    "Siti Networks Limited has informed that this is in continuation of our earlier "
    "communications (i.e. dated October 13, 2026), pursuant to Regulation 30 of the Securities "
    "and Exchange Board of India (Listing Obligations and Disclosure Requirements) Regulations, "
    "2015, as amended from time to time ( Listing Regulations ), wherein we have informed that "
    "the Hon ble National Company Law Tribunal, Mumbai Bench ( NCLT ) vide order dated September "
    "28, 2026 (received on October 12, 2026) has appointed Mr. Trupalkumar Patel (having IP "
    "Registration No. IBBI/IPA-001/IP-P01186/2018-19/11907) as Resolution Professional of the "
    "Company"))


def _watched(title: str, text: str) -> list[str]:
    """The gaps of a review that keeps the stock and has the filing on record."""
    evidence, advice, asked = _review(_filing(title, text))
    assert (advice.verdict, evidence.negative_events, asked) == ("HOLD", [], [])
    assert [e["id"] for e in evidence.watch_events] == ["nse:1"]
    return evidence.gaps


def _told(who: str, by: str = "Shalby Limited") -> tuple[str, str]:
    return "Resignation", f"{by} has informed the Exchange regarding Resignation of {who}"


# -- 1. A region's chief executive -------------------------------------------------------------

@pytest.mark.parametrize("title, text", [
    BSOFT,
    _told("Mr. A B as Chief Executive Officer Rest of the World of the company"),
    _told("Mr. A B as CEO, Rest of World"),
    _told("Mr. A B as Chief Executive Officer for the Rest of the World"),
    _told("Mr. A B as Chief Executive Officer Europe of the company"),
    _told("Mr. A B as CEO (Asia Pacific) of the company"),
    _told("Mr. A B as Chief Executive Officer, a SMP of the Company"),
    _told("Mr. A B as Chief Executive Officer (Senior Managerial Personnel) of the company")])
def test_a_regions_chief_executive_is_not_the_companys(title, text):
    """BSOFT, 30 Mar 2026: the head of one region, "a SMP of the Company"."""
    assert _watched(title, text) == []


@pytest.mark.parametrize("region", [
    "India w.e.f. December 10, 2026", "International", "North America", "Africa", "Middle East", "UK", "USA",
    "APAC", "EMEA", "Overseas effective December 10, 2026"])
def test_each_region_is_known(region):
    assert _watched(*_told(f"Mr. A B as CEO, {region}")) == []


def test_a_regions_chief_who_has_resigned_is_not_the_companys():
    text = "Shalby Limited has informed the Exchange that Mr. A B, CEO Europe has resigned"
    assert _watched("Updates", text) == []


@pytest.mark.parametrize("who", [
    "Mr. A B as Chief Executive Officer (KMP/SMP) of the company",
    "Mr. A B as Global Chief Executive Officer and Whole-time Director, from the Company",
    "Mr. A B as Chief Executive Officer of India Shelter Limited"])
def test_the_companys_own_chief_executive_still_sells(who):
    assert _outcome(*_told(who, by="India Shelter Limited")) == "sells"


def test_a_cessation_gives_no_reason_and_is_watched():
    """NSE's list has many: a term that ended, a death, a move inside the group."""
    title, text = "Cessation", ("Shalby Limited has informed the Exchange regarding Cessation of Mr. A B as "
                                "Managing Director of the company")
    assert _watched(title, text) == []


# -- 2. A company whose name is longer than the filer's -------------------------------------------

@pytest.mark.parametrize("title, text", [
    PRICOLLTD,
    _told("Mr. A B as Chief Executive Officer of Shalby Medtech Limited w.e.f. September 04, 2026."),
    _told("Mr. A B as Chief Executive Officer of the Shalby Medtech Limited"),
    _told("M/s C D & Co. as Statutory Auditors of Shalby Private Limited"),
    _told("Mr. A B as Managing Director of Hazel Shalby Limited"),
    # "REC" stands inside "Precision": letters in the middle of a word are no part of a name.
    _told("Mr. A B as Managing Director of REC Limited", by="Precision Camshafts Limited"),
    ("Credit Rating", "JSW Energy Limited has informed the Exchange regarding 'Downgrade of Credit "
     "Rating - JSW Energy (Kutehr) Limited'")])
def test_a_longer_name_is_another_company(title, text):
    """PRICOLLTD, 13 Nov 2026: the promoters sold Pricol Autotech, not Pricol."""
    assert _watched(title, text) == []


def test_another_company_named_with_m_s_is_another():
    assert _watched(*_told("Mr. A B as Managing Director of M/s. Hazel Infra Limited")) == []


@pytest.mark.parametrize("by, named", [
    ("Garware Hi-Tech Films Limited", "Garware Hi-Tech Films Limited"),
    ("Garware Hi-Tech Films Limited", "Garware Hitech Limited"),                   # in part
    ("Steel Authority of India Limited", "Steel Authority of India Limited"),
    ("Steel Authority of India Limited", "M/s. Steel Authority of India Ltd"),
    ("Focus Lighting and Fixtures Limited", "Focus Lighting & Fixtures Limited"),
    ("The Andhra Cements Limited", "the Andhra Cements Limited"),
    ("Pricol Limited (formerly Pricol Autotech Limited)", "Pricol Autotech Limited")])
def test_the_filers_own_name_whole_or_in_part_is_still_the_filer(by, named):
    assert _outcome(*_told(f"Mr. A B as Managing Director of {named}", by=by)) == "sells"


@pytest.mark.parametrize("title, text", [
    ("Credit Rating", "JSW Energy Limited has informed the Exchange regarding 'Downgrade of Credit "
     "Rating JSW Energy Limited'"),
    ("Credit Rating", "The Andhra Cements Limited has informed the Exchange regarding 'Downgrade of Credit "
     "Rating Andhra Cements Limited'"),
    ("Updates", "Pricol Limited has informed the Exchange regarding Sale by a Promoter of 5% Stake in "
     "Equity Shares of Pricol Limited"),
    # The buyer's name behind "of the Company" is not whose shares they are.
    ("Updates", "Pricol Limited has informed the Exchange regarding Sale of 5% stake by a promoter of the "
     "Company to Hazel Infra Limited"),
    ("Updates", "Garware Hi-Tech Films Limited has informed the Exchange regarding Sale by a Promoter of "
     "5% Stake in Equity Shares of Garware Hitech Films Limited")])
def test_other_words_before_the_filers_name_do_not_make_it_another(title, text):
    assert _outcome(title, text) == "sells"


@pytest.mark.parametrize("word", ["by", "for", "from", "to"])
def test_the_filers_name_behind_any_of_these_words_is_the_filer(word):
    text = ("Shalby Limited has informed the Exchange regarding downgrade of credit rating of Facilities "
            f"{word} Shalby Limited")
    assert _outcome("Credit Rating", text) == "sells"


def test_the_filers_name_behind_its_board_of_directors_is_the_filer():
    assert _outcome(*_told("Mr. A B as Managing Director in the Board of Directors - Shalby Limited")) == "sells"


# -- 3. The company's subsidiary ------------------------------------------------------------------

@pytest.mark.parametrize("companys", ["the Company's", "the Company’s", "our Company's",
                                      "the Company''s", "the Company s"])       # as NSE prints them
@pytest.mark.parametrize("what", ["wholly owned subsidiary", "associate, Y Limited", "joint venture"])
def test_the_companys_subsidiary_is_not_the_company(companys, what):
    title, text = _told(f"M/s C D & Co. as Statutory Auditors of {companys} {what}")
    assert _watched(title, text) == []


@pytest.mark.parametrize("word", ["of", "in", "for"])
def test_the_companys_parent_is_not_the_company(word):
    assert _watched(*_told(f"M/s C D & Co. as Statutory Auditors {word} the Company's parent")) == []


@pytest.mark.parametrize("who", [
    "M/s C D & Co. as Statutory Auditors of the Company and its subsidiaries",
    "Mr. A B as Managing Director in the Company, and of Y Limited",
    "Mr. A B as Managing Director of the Company's.",
    "the Company's Statutory Auditors",
    "Mr. A B as Managing Director of the Company '.",
    "Managing Director of the Company S. Ramesh",                              # an initial
    "Managing Director of the Company S Ramesh"])
def test_the_companys_own_auditor_still_sells(who):
    assert _outcome(*_told(who)) == "sells"


@pytest.mark.parametrize("text", [
    "Mr. A B has resigned as Managing Director of a joint venture of the Company",
    "Mr. A B has resigned as Managing Director of an associate company of the Company",
    "Mr. A B, Managing Director of Y Limited, has resigned as Managing Director, says a letter of the "
    "Company's parent"])
def test_a_post_elsewhere_in_the_group_is_not_the_companys(text):
    assert _watched("Updates", f"Shalby Limited has informed the Exchange that {text}") == []


@pytest.mark.parametrize("whose, sells", [
    ("the Company's wholly owned subsidiary", False), ("the Company s material subsidiary", False),
    ("the Company's associate company, Y Limited", False),
    ("the Company's bank facilities", True), ("the Company", True),
    ("the Company's bank facilities and of Y Limited, a subsidiary", True)])
def test_a_rating_cut_is_the_companys_or_its_subsidiarys(whose, sells):
    text = f"Shalby Limited has informed the Exchange that ICRA has downgraded the rating of {whose}"
    found = _outcome("Credit Rating", text)
    assert found == ("sells" if sells else "watched")


def test_shares_of_the_company_at_the_end_of_a_quotation_are_its_own():
    text = "Shalby Limited has informed the Exchange regarding 'Sale of 5% of the shares of the Company'."
    assert _outcome("Updates", text) == "sells"


def test_shares_of_the_companys_parent_are_not_its_own():
    text = "Shalby Limited has informed the Exchange regarding sale of 5% shares of the Company's parent"
    assert _watched("Updates", text) == []


# -- 4. The whole text, not its first 600 characters ------------------------------------------------

def _stored(title: str, text: str, source: str = "nse_announcement"):
    """(the event the feed keeps of a filing, what the model was shown)."""
    shown = []

    def call(system, user):
        shown.append(user)
        return json.dumps({"events": [dict(item=1, about_company=True, category="other",
                                           direction="negative", materiality="high",
                                           what="Something happened.")]})
    item = SourceItem(source, "nse:1", title, text, None, "1", "2026-10-15T14:10:00+05:30", "")
    out = classify_items("AAA", "Triple A", [item], fetched_at="2026-10-15T18:30:00+05:30", call=call)
    return out.events[0], shown[0]


@pytest.mark.parametrize("filing, sells", [
    (SKYGOLD, True),             # the auditor stepped down: at character 560 of 646
    (BCONCEPTS, False),          # "inter se transfer": from one promoter to another
    (AIAENG, False),             # a director resigned; the managing director is the new chairman
    (PUNJLLOYD, True), (PUNJLLOYD_AGAIN, True),        # its liquidator sells it, a subsidiary too
    (SITINET, True)])            # a resolution professional runs it
def test_a_long_filing_is_kept_and_read_whole(filing, sells):
    title, text = filing
    assert len(text) > 600
    event, shown = _stored(title, text)
    assert event.text == text and text in shown
    evidence, advice, asked = _review(event)
    assert (advice.verdict == "EXIT") is sells
    assert evidence.gaps == [] and asked == []


def test_a_board_meetings_text_is_kept_whole_too():
    event, shown = _stored("Board Meeting", "x" * 900, source="nse_board_meeting")
    assert event.text == "x" * 900 and "x" * 900 in shown


def test_a_text_without_end_is_cut_for_the_model_and_the_store_alike():
    event, shown = _stored("Updates", "x" * 9000)
    assert event.text == "x" * 4000 and "x" * 4000 in shown and "x" * 4001 not in shown


def test_a_news_snippet_is_still_shown_600_characters_and_not_kept():
    event, shown = _stored("A title", "x" * 900, source="news")
    assert event.text == "" and "x" * 600 in shown and "x" * 601 not in shown


def test_a_sentence_that_starts_right_after_a_full_stop_is_another_sentence():
    text = ("Resignation of Ms. C D, Company Secretary, on 20th April, 2026.This is also to inform you that "
            "Mr. A B, Managing Director of the Company, will chair the Board")
    assert _watched("Updates", text) == []
    # Not after a short form.
    assert _outcome(*_told("Mr.Ashok Rao as Managing Director of the company")) == "sells"
    assert _outcome(*_told("M/s.Patwa and Messrs.Shah as Statutory Auditors of the Company")) == "sells"


def test_what_the_debtors_subsidiary_does_does_not_hide_the_debtors_insolvency():
    text = "The CoC met; Y Limited, a subsidiary of the Corporate Debtor, is sold with it"
    assert _outcome("Corporate Insolvency Resolution Process", text) == "sells"


def test_what_the_debtors_subsidiaries_do_does_not_hide_it_either():
    text = "The CoC met; the subsidiaries of the Corporate Debtor are sold with it"
    assert _outcome("Corporate Insolvency Resolution Process", text) == "sells"


@pytest.mark.parametrize("text", [
    "X Limited has informed the Exchange about admission of its material subsidiary, Y Limited",
    "The Corporate Debtor is a subsidiary of the Company", "The CoC met; Y, a subsidiary of X, is in it"])
def test_a_subsidiarys_insolvency_is_still_not_the_companys(text):
    assert _watched("Corporate Insolvency Resolution Process", text) == []


def test_the_longest_text_is_read_in_no_time():
    """4,000 characters of the words that cost the most, each read by the exit rule on every review."""
    for piece in ("resigned as Managing Director of ", "sold shares of A B C D E F G ", "Mr. A, CEO, ",
                  "Sales A & B of 2026 ", "of The Company s ", "December 10, "):
        began = time.perf_counter()
        sale_kinds.sale_kind("Updates", (piece * 400)[:4000])
        assert time.perf_counter() - began < 2.0, piece


# -- 5. "Sales" in a company's name -------------------------------------------------------------------

@pytest.mark.parametrize("title, text", [
    EUROPRATIK,
    ("Updates", "Arihant Sales & Services Private Limited, a promoter of the Company, has a new address "
     "and its shares of the Company are held there"),
    ("Updates", "Arihant Sales Ltd, a promoter of the Company, has a new address "
     "and its shares of the Company are held there")])
def test_sales_in_a_companys_name_is_no_sale(title, text):
    assert _watched(title, text) == []


@pytest.mark.parametrize("words", [
    "sale of 5% of the equity shares of the Company by a promoter",
    "Share Sales by Hazel Infra Limited, a promoter, of 5% of the equity shares of the Company",
    "Promoter Sales - Hazel Infra Limited: 5% of the equity shares of the Company"])
def test_a_sale_is_still_a_sale_whatever_the_company_is_called(words):
    text = f"Euro Pratik Sales Limited has informed the Exchange regarding {words}"
    assert _outcome("Updates", text) == "sells"


@pytest.mark.parametrize("word", ["by", "of", "in", "to", "from", "for", "through", "at", "on"])
def test_sales_before_a_company_is_a_sale(word):
    text = f"Promoter Sales {word} Hazel Infra Limited, 5% of the equity shares of the Company"
    assert _outcome("Updates", text) == "sells"


# -- 6. A year is no count of shares -------------------------------------------------------------------

@pytest.mark.parametrize("when", [
    "On December 10, 2026", "On December 10,2026", "On 10th December 2026", "On 10-Dec-2026",
    "On 10.12.2026", "On 10/12/2026", "In December 2026", "In 2026", "During FY 2025-2026", "In FY2026",
    # A law's year, and a number of two digits with a comma behind it.
    "Under the SEBI (Prohibition of Insider Trading) Regulations, 2015", "Under the Companies Act, 2013,",
    "Under the Employee Stock Option Plan 2021", "On December 10,", "In FY 2025-26,", "On 10-12-26,",
    "Under the SEBI Act, 1992", "On Dec. 10, 2026", "On December 10th, 2026", "Under the Takeover Rules, 2015",
    "Under the Employee Stock Option Scheme 2021", "Since 2025", "During 2026", "In the year 2026",
    "Under Regulation 31,"])
def test_a_date_or_a_laws_year_is_not_the_number_of_shares(when):
    (gap,) = _watched("Updates", f"{when} shares of the Company were sold by a promoter")
    assert "size is not known" in gap and "the filing gives no figure" in gap


@pytest.mark.parametrize("text, count", [
    ("On December 10, 2026 a promoter sold 5,00,000 equity shares of the Company", 500_000),
    ("A promoter sold 5,00,000 (Five Lakh) equity shares of the Company", 500_000),
    ("A promoter sold 2026 shares of the Company", 2026),
    ("On December 10, 2026, 1,00,000 shares of the Company were sold by a promoter", 100_000),
    ("On December 10, 2026,1,00,000 shares of the Company were sold by a promoter", 100_000),
    ("A promoter sold in the open market 2026 shares of the Company", 2026),
    # Of two counts the one behind "sold", however long the date before them.
    ("On December 10, 2026 a promoter with 90,00,000 equity shares sold 1,00,000 equity shares of the Company",
     100_000),
    ("On December 10, a promoter sold 500 shares of the Company", 500),
    ("Under the Companies Act, 2013, a promoter sold 5,00,000, fully paid-up equity shares of the Company",
     500_000)])
def test_a_count_beside_a_date_is_still_the_count(text, count):
    assert sale_kinds.sale_kind("Updates", text) == sale_kinds.SaleKind("shares_sold", None, count)
