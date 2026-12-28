"""FIX-092: a "high" negative label on an NSE announcement does not sell a
holding by itself.

The label is the model's reading of a headline and a sentence. On 30 Nov 2026
it called a gift of 0.20% of a company's shares high and negative, and only
the holding's age kept the stock. Now the filing's own words must also name
one of five things: the statutory auditor or the chief executive left, the
rating was cut, 2% of the company or more was sold, or the company defaulted
or is in insolvency. Every other announcement is watched, as a news article is.

Every sentence in FILINGS is NSE's own, from its list of 1 May to 25 December
2026; the 23 stored filings are in the story's receipt. The dates
are moved into one holding: bought at the close of Monday 5 October 2026,
reviewed on session 10, Monday 19 October (test_early_bad_news_fix082.py
counts the sessions by hand).
"""
from __future__ import annotations

import json
from datetime import date
from types import SimpleNamespace

import pytest

from backend.shared.schemas.events import CompanyEvent
from backend.shared.schemas.portfolio import Holding
from core.events.store import EventStore
from core.portfolio import exit_shadow as xs
from core.portfolio.advisor import AdvisorSignals, case_broken_reasons, decide
from services.data.fetchers import surveillance as sv

REVIEW = date(2026, 10, 19)
MOTILAL_SHARES = 603_539_748          # what Yahoo gave on 26 Dec 2026
THYROCARE_SHARES = 159_359_604

GIFT = ("Updates", "We wish to inform the Exchanges that Motilal Oswal Foundation, Mr. Motilal "
        "Oswal and Mr. Raamdeo Agarawal have collectively sold an aggregate of 12,29,600 Equity "
        "Shares of the Company during the period from November 26, 2026 to November 30, 2026, "
        "pursuant to their aforesaid commitment made by them towards philanthropic goal")
THYROCARE = ("Updates", "Thyrocare Technologies Limited has informed the Exchange regarding "
             "communication received from Promoter regarding sale of 1,57,69,696 Equity Shares of "
             "the Company by Promoter - Docon Technologies Private Limited.")
AUDITOR = ("Resignation of Statutory Auditor", "Sadbhav Engineering Limited has informed the "
           "Exchange about Resignation of Statutory Auditor")
CHIEF = ("Resignation", "Garware Hi-Tech Films Limited has informed the Exchange regarding "
         "Resignation of Dr. Shashikant B. Garware as Chairman & Managing Director and Director of "
         "the company w.e.f. November 30, 2026.")
UNNAMED = ("Resignation of Director/KMP/SMP", "Motilal Oswal Financial Services Limited has "
           "informed the Exchange about Resignation of Director/KMP/SMP")


def _holding(**over) -> Holding:
    return Holding(**{**dict(symbol="AAA", sector="automobile", qty=10, avg_buy_price=500.0,
                             adj_avg_price=500.0, adj_qty=10, buy_date="2026-10-05"), **over})


def _filing(title: str, text: str, n: int = 1, day: str = "2026-10-15", **over) -> CompanyEvent:
    fields = dict(id=f"nse:{n}", symbol="AAA", what="The model's own sentence.", title=title,
                  text=text, category="other", direction="negative", materiality="high",
                  source="nse_announcement", published_at=f"{day}T14:10:00+05:30",
                  fetched_at="2026-10-15T18:30:00+05:30", classifier="a model")
    return CompanyEvent(**{**fields, **over})


def _review(*events, shares=None, holding=None, actions=None):
    """(the evidence, the verdict, the stocks Yahoo was asked about) of the
    review of session 10, read as the pipeline reads it: a flat stock under
    the evidence rule, so only a filing can sell it. `shares`: the share count
    in Yahoo's reply, None for a reply without one, or an error."""
    asked: list[str] = []

    def reply(symbol):
        asked.append(symbol)
        if isinstance(shares, Exception):
            raise shares
        return {"floatShares": 5, **({} if shares is None else {"sharesOutstanding": shares})}

    holding = holding or _holding()
    reader = xs.EvidenceReader(event_store=SimpleNamespace(load=lambda s: list(events)),
                               score_records=lambda s: [],
                               corp_actions={"AAA": actions} if actions else None)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(sv, "_yf_info", reply)
        evidence = reader.read(holding, REVIEW)
    signals = AdvisorSignals(symbol="AAA", sector="automobile", close=500.0, atr_stop_pct=12.0,
                             unrealised_pnl_pct=0.0, holding_age_days=14,
                             forecast_gate="actionable")
    return evidence, decide(signals, holding, "balanced", exit_rule="evidence",
                            evidence=evidence), asked


def _outcome(title, text, **over) -> str:
    evidence, advice, _ = _review(_filing(title, text, **over))
    assert evidence.sessions_held == 10
    sold = advice.verdict == "EXIT"
    assert sold == (len(evidence.negative_events) == 1) == (advice.triggers == ["case_broken"])
    assert len(evidence.watch_events) == (not sold)       # never dropped: sold on, or watched
    return "sells" if sold else "watched"


# -- The card's two cases -------------------------------------------------------------------

def test_a_gift_of_a_fifth_of_a_percent_does_not_sell():
    """30 Nov 2026, MOTILALOFS: 12,29,600 of 60,35,39,748 shares is 0.20%."""
    evidence, advice, asked = _review(_filing(*GIFT), shares=MOTILAL_SHARES)
    assert advice.verdict == "HOLD" and evidence.negative_events == []
    assert [e["id"] for e in evidence.watch_events] == ["nse:1"]
    assert asked == ["AAA"] and evidence.gaps == []       # the size is known, and small


def test_a_promoter_who_sells_a_tenth_of_the_company_does():
    """13 Aug 2026, THYROCARE: 1,57,69,696 of 15,93,59,604 shares is 9.9%."""
    evidence, advice, _ = _review(_filing(*THYROCARE), shares=THYROCARE_SHARES)
    assert (advice.verdict, advice.triggers) == ("EXIT", ["case_broken"])
    assert case_broken_reasons(evidence, 500.0) == [
        "negative other event of 2026-10-15: The model's own sentence."]


# -- The size of a share sale ----------------------------------------------------------------

@pytest.mark.parametrize("outstanding, sold", [
    (1_000_000, True), (5_000_000, True), (5_000_001, False), (50_000_000, False)])
def test_two_percent_is_the_line_as_for_regulation_29(outstanding, sold):
    text = "The promoter has sold 1,00,000 equity shares of the Company in the open market."
    _, advice, _ = _review(_filing("Updates", text), shares=outstanding)
    assert (advice.verdict == "EXIT") is sold


@pytest.mark.parametrize("shares, why", [
    (None, "Yahoo gave no share count"), (RuntimeError("no answer"), "no answer")])
def test_an_unknown_share_count_sells_nothing_and_is_named_never_small(shares, why):
    evidence, advice, _ = _review(_filing(*THYROCARE), shares=shares)
    assert advice.verdict == "HOLD" and evidence.negative_events == []
    assert len(evidence.watch_events) == 1
    (gap,) = evidence.gaps
    assert "2026-10-15" in gap and "size is not known" in gap and why in gap


def test_a_sale_with_no_figure_is_a_named_gap_and_asks_no_share_count():
    evidence, advice, asked = _review(
        _filing("Updates", "The Promoter Group has sold equity shares of the Company."))
    assert advice.verdict == "HOLD" and asked == []
    (gap,) = evidence.gaps
    assert "size is not known" in gap and "the filing gives no figure" in gap


@pytest.mark.parametrize("text, sold", [
    ("Promoters sold 3% stake in the Company through a block deal.", True),
    ("Promoter group has sold 1.4% of the paid-up equity share capital of the Company.", False),
    # A share of the seller's own holding, or a level before and after, is not a size.
    ("The promoter has sold 10% of his shareholding.", False),
    ("Sale by promoter: holding in the Company reduced from 45.2% to 44.9%.", False)])
def test_a_stated_percentage_is_used_without_asking_for_the_share_count(text, sold):
    _, advice, asked = _review(_filing("Updates", text), shares=1_000)
    assert (advice.verdict == "EXIT") is sold and asked == []


@pytest.mark.parametrize("left", [
    ", after which the promoter holding is 45.2% of the paid-up capital",
    " and now holds only 45.2% stake in it", ", and the holding stands at 45.2% of the capital",
    ", leaving a holding of what is now 45.2% of the capital",
    ", and what remains 45.2% of the capital"])
def test_what_the_seller_still_holds_is_not_the_size_of_the_sale(left):
    """1,00,000 of 5 crore shares is 0.2%, whatever the promoter keeps."""
    text = f"The promoter has sold 1,00,000 equity shares of the Company{left}."
    evidence, advice, asked = _review(_filing("Updates", text), shares=50_000_000)
    assert advice.verdict == "HOLD" and asked == ["AAA"] and evidence.gaps == []


def test_a_promise_not_to_sell_that_ended_is_no_sale():
    """27 Jul 2026, RTNPOWER: "disposal" stands in it, and nothing was sold."""
    evidence, advice, asked = _review(_filing(
        "General Updates", "RattanIndia Power Limited has informed the Exchange about release of "
        "Non Disposal Undertaking (NDU) on the shares of the Company."))
    assert advice.verdict == "HOLD" and asked == [] and evidence.gaps == []


@pytest.mark.parametrize("ex, known", [
    ("16-Oct-2026", False),      # after the filing: its count is in the old shares
    ("07-Oct-2026", False),      # just before it: Yahoo's count may still be the old one
    ("14-Aug-2026", True),       # long before: both are in the new shares
    ("20-Oct-2026", True)])      # after the review: neither has changed yet
def test_a_bonus_about_the_filing_leaves_the_size_unknown(ex, known):
    """A 1:1 bonus doubles the shares: 3% sold before it would read as 1.5%."""
    from core.portfolio.corp_actions import action_record
    listed = action_record([{"subject": "Bonus 1:1", "exDate": ex}], "AAA")
    evidence, advice, _ = _review(_filing(*THYROCARE), shares=THYROCARE_SHARES,
                                  actions=listed)
    assert (advice.verdict == "EXIT") is known
    assert [("bonus or split" in g) for g in evidence.gaps] == ([] if known else [True])


def test_a_bonus_near_the_first_of_two_sales_leaves_both_sizes_unknown():
    """The bonus of 10 September is 27 days before the first sale and 35 before the second."""
    from core.portfolio.corp_actions import action_record
    listed = action_record([{"subject": "Bonus 1:1", "exDate": "10-Sep-2026"}], "AAA")
    evidence, advice, _ = _review(_filing(*THYROCARE, n=1, day="2026-10-07"), _filing(*THYROCARE, n=2),
                                  shares=THYROCARE_SHARES, actions=listed)
    assert advice.verdict == "HOLD" and ["2026-09-10" in g for g in evidence.gaps] == [True, True]


def test_a_bonus_only_the_holding_knows_leaves_the_size_unknown():
    """Booked by an earlier review; NSE's list was not read on this one."""
    from backend.shared.schemas.portfolio import AppliedCorpAction
    booked = AppliedCorpAction(key="AAA|2026-10-16|Bonus 1:1", ex_date="2026-10-16", kind="bonus",
                               desc="Bonus 1:1", ratio=2.0, applied_on="2026-10-16")
    evidence, advice, asked = _review(_filing(*THYROCARE), shares=THYROCARE_SHARES,
                                      holding=_holding(applied_actions=[booked]))
    assert advice.verdict == "HOLD" and asked == [] and "bonus or split" in evidence.gaps[0]


def test_a_split_nse_words_unreadably_leaves_the_size_unknown():
    from core.portfolio.corp_actions import action_record
    listed = action_record([{"subject": "Agm/Div-Rs.2/Fv Rs10tors5", "exDate": "16-Oct-2026"}], "AAA")
    assert listed.unparsed == ("2026-10-16",) and listed.actions == ()
    evidence, advice, asked = _review(_filing(*THYROCARE), shares=THYROCARE_SHARES, actions=listed)
    assert advice.verdict == "HOLD" and asked == [] and "bonus or split" in evidence.gaps[0]


def test_a_sale_filed_in_the_holdings_first_days_is_sized_on_session_10():
    """Filed on session 2 and kept for session 10 (FIX-082): its size is asked for then."""
    evidence, advice, asked = _review(_filing(*THYROCARE, day="2026-10-07"), shares=THYROCARE_SHARES)
    assert advice.verdict == "EXIT" and asked == ["AAA"] and evidence.gaps == []


def test_the_percentage_a_filing_states_goes_before_its_count():
    """17 Mar 2026, SWANDEF gives both. Over a share count of 100 crore the count would be 0.26%."""
    text = ("Swan Defence and Heavy Industries Limited has informed the Exchange about  Notice of Offer "
            "for Sale  dated 17th March, 2026 as received from Hazel Infra Limited, Promoters of the "
            "Company relating to the Offer for Sale through Stock Exchange Mechanism upto 26,38,747 "
            "equity shares of Swan Defence and Heavy Industries Limited (the Company) representing upto "
            "5.01% of the total paid up share capital of the Company")
    _, advice, asked = _review(_filing("General Updates", text), shares=1_000_000_000)
    assert advice.verdict == "EXIT" and asked == []


def test_a_sale_that_names_the_company_itself_is_of_its_own_shares():
    """19 Jun 2026, TICL: the sentence says the company's name, not "the Company"."""
    text = ("Twamev Construction and Infrastructure Limited has informed the Exchange regarding "
            "'Intimation of Proposed Sale of 30,00,000 Equity Shares of Twamev Construction and "
            "Infrastructure Limited by one of Promoter through Open Market for Achieving Minimum Public "
            "Shareholding (MPS)'.")
    _, advice, asked = _review(_filing("Updates", text), shares=100_000_000)
    assert advice.verdict == "EXIT" and asked == ["AAA"]                # 3%


def test_yahoos_share_count_is_read_and_a_missing_one_says_why(monkeypatch):
    for info, want in (
            ({"sharesOutstanding": 603539748}, (603539748.0, "")),
            ({}, (None, "Yahoo's company details could not be read")),
            ({"floatShares": 5}, (None, "Yahoo gave no share count")),
            ({"sharesOutstanding": 0}, (None, "Yahoo gave no share count")),
            ({"sharesOutstanding": float("nan")}, (None, "Yahoo gave no share count")),
            ({"sharesOutstanding": "n/a"}, (None, "Yahoo's share count is not a number"))):
        monkeypatch.setattr(sv, "_yf_info", lambda symbol, i=info: i)
        assert sv.shares_outstanding_read("AAA") == want


# -- Which words sell: NSE's own sentences ------------------------------------------------------

FILINGS = {
    "the auditor left": (*AUDITOR, "sells"),
    "a named auditor": (
        "Resignation", "Focus Lighting and Fixtures Limited has informed the Exchange regarding "
        "resignation of M/s. Patwa and Shah as Statutory Auditors of the Company w.e.f. August 11, "
        "2026.", "sells"),
    "an auditor NSE's form calls Other": (
        "Resignation", "IL&FS Investment Managers Limited has informed the Exchange regarding "
        "Resignation of KKC & Associates LLP, Statutory Auditors of the Company as Other of the "
        "company w.e.f. August 13, 2026.", "sells"),
    "a subsidiary's auditor": (
        "Resignation", "TARC Limited has informed the Exchange regarding Resignation of Doogar & "
        "Associates as the statutory auditors of TARC Projects Limited, a material subsidiary of "
        "the Company, vide its letter dated August 12, 2026.", "watched"),
    "an unnamed subsidiary's auditor": (
        "Resignation", "Popular Vehicles and Services Limited has informed the Exchange regarding "
        "Resignation of Ms B S R and Co as Statutory Auditor of Material Subsidiary of the company "
        "w.e.f. November 11, 2026.", "watched"),
    "an internal auditor": (
        "Resignation", "BLB Limited has informed the Exchange regarding Resignation of M/s. Sarat "
        "Jain and Associates as Internal Auditors of the company w.e.f. October 01, 2026.",
        "watched"),
    "a cost auditor": (
        "Updates", "Vineet Laboratories Limited has informed the Exchange regarding 'Intimation "
        "regarding Resignation of the Cost Auditor of the Company'.", "watched"),
    "the managing director left": (*CHIEF, "sells"),
    "a chief executive on the board": (
        "Resignation", "Trent Renewables Limited has informed the Exchange regarding Resignation of "
        "Mr. Ram Walase as a Whole Time Director in the category of Executive Director and Chief "
        "Executive Officer of the Company w.e.f. February 05, 2027", "sells"),
    "a managing director replaced": (
        "Change in Management", "Kingfa Science & Technology (India) Limited has informed the "
        "Exchange about the following changes in the Management of the Company:1. Appointment of "
        "Mr. Wang Dazhong (DIN: 11849911) as Additional Director andChairman & Managing Director in "
        "place of Mr. Bo Jingen who has resigned from theposition of Chairman & Managing "
        "Director.2. Appointment of Mr. Sethuraman Shanmugasundaram as Additional Director",
        "sells"),
    "a deputy": (
        "Resignation", "GMR AIRPORTS LIMITED has informed the Exchange regarding Resignation of Mr. "
        "Alexis Benjamin Riols as Executive Director & Deputy CEO and Continuation as Non-Executive "
        "Director of the Company", "watched"),
    "a joint managing director": (
        "Resignation", "G-TEC JAINX EDUCATION LIMITED has informed the Exchange regarding "
        "Resignation of Sudhakar sonawane resigned from the directorship as joint Managing Director "
        "of the company w.e.f. November 19, 2026.", "watched"),
    "a division's chief executive": (
        "Resignation", "Further to our intimation dated 18th May 2026, we hereby inform you that "
        "Mr. Surender Bhatia, Chief Executive Officer Paints Division and designated Key Managerial "
        "Personnel, resigned vide letter dated 15th May 2026.", "watched"),
    "a rank that only sounds like the head": (            # made up: brokers have several
        "Resignation", "Motilal Oswal Financial Services Limited has informed the Exchange "
        "regarding Resignation of Mr. A B as Managing Director - Institutional Equities of the "
        "company w.e.f. November 30, 2026.", "watched"),
    "a brand's chief executive": (
        "Resignation", "Mr. Matthew Gennone, one of the Senior Management of the Company designated "
        "as Chief Commercial Officer & CEO Cogentiq, has tendered his resignation dated September "
        "22, 2026.", "watched"),
    "a subsidiary's chief executive": (
        "Resignation", "Shalby Limited has informed the Exchange regarding Resignation of Mr Deepak "
        "Anand as Chief Executive Officer of Shalby Medtech Limited (a wholly-owned subsidiary) "
        "w.e.f. September 04, 2026.", "watched"),
    "another company's chief executive": (
        "Updates", "Eros International Media Limited has informed the Exchange regarding 'Pursuant "
        "to Regulation 30, that Mr. Pradeep Kumar Dwivedi, Group Chief Executive Officer (CEO) of "
        "Eros Media World PLC, (Isle of Man Company No: 007466V) has tendered his resignation from "
        "the said position'", "watched"),
    "a manager in the chief executive's office": (
        "Resignation", "Sambhv Steel Tubes Limited has informed the Exchange regarding Resignation "
        "of Mr Mayank Agrawal as AVP - CEO's Office & Investor Relations of the company w.e.f. May "
        "31, 2026.", "watched"),
    "a subsidiary's managing director, whose company is named first": (
        "Resignation", "Amber Enterprises India Limited has informed you that Mr. Manjunath "
        "Punyamurthy, Managing Director of Ascent Circuits Private Limited, a subsidiary of IL JIN "
        "Electronics (India) Private Limited and a step-down subsidiary of the Company, has "
        "resigned from his position as Managing Director in Ascent, with effect from the close of "
        "business hours on 18th June 2026.", "watched"),
    "a term that ended beside a subsidiary's resignation": (
        "Outcome of Board Meeting", "Kesoram Industries Limited has informed the Exchange regarding "
        "Outcome of Board Meeting held on August 06, 2026. 2. Completion of term of Mr. P "
        "Radhakrishnan, Wholetime director and CEO w.e.f the closing hours of 7th August 2026.3. "
        "Resignation of Mr. Vineet Rai, CEO of Cygnet Industries Limited (being material "
        "subsidiary) w.e.f 6th August, 2026.4. Resignation of Ms. Snehaa Shaw, Company Secretary",
        "watched"),
    "a retirement": (
        "Retirement", "Allcargo Terminals Limited has informed the Exchange about stepping down of "
        "Mr. Suresh Kumar Ramiah (DIN: 07019419) from the position of Managing Director (Key "
        "Managerial Personnel) of the Company", "watched"),
    "a resignation taken back": (
        "Updates", "Rajnandini Metal Limited has informed the Exchange regarding 'Intimation "
        "regarding withdrawal/recall of Resignation of Mr. Ashok Kalra, Managing Director of "
        "Rajnandini Metal Limited'.", "watched"),
    "the finance head": (
        "Resignation", "Indo Count Industries Limited has informed the Exchange regarding "
        "Resignation of Mr. Manish Bhatia as Chief Financial Officer of the company w.e.f. November "
        "20, 2026.", "watched"),
    "a whole-time director": (
        "Resignation", "We hereby intimate the Exchanges regarding the resignation of Mr. Ajay "
        "Menon as a Whole-time Director of the Company.", "watched"),
    "nobody named": (*UNNAMED, "watched"),
    "a rating cut": (
        "Credit Rating- Revision", "In continuation to our earlier disclosure dated 27/11/2026, the "
        "Company has informed the Exchange about revision in Credit Rating & reason for downgrade.",
        "sells"),
    "a rating revised, no direction": (
        "Credit Rating- Revision", "Intimation under Regulation 30 of the SEBI (Listing Obligations "
        "and Disclosure Requirements) Regulations, 2015 Revision and withdrawal of credit ratings "
        "by CRISIL Ratings Limited", "watched"),
    "an order with no amount": (
        "Action(s) taken or orders passed", "We wish to inform the Exchanges that the Securities "
        "and Exchange Board of India haspassed an Adjudication Order dated November 25, 2026",
        "watched"),
    # 13% moved from one promoter to another: none of it was sold (FIX-081).
    "shares passed between promoters": (
        "Updates", "Brand Concepts Limited has informed the Exchange regarding 'Disclosure under "
        "Regulation 7(2) of the Insider Trading Regulations by Mr. Pradeep Maheshwari (Seller) "
        "Promoter of the Company for disposing of 16,24,220 (Sixteen Lacs, Twenty Four Thousand & "
        "Two hundred & Twenty Only) equity shares constituting 13.01% of the shareholding of the "
        "company pursuant to inter se transfer of shares through off-market transactions'.",
        "watched"),
    "a question about a news item": (
        "News Verification", "The Exchange has sought clarification from Whirlpool of India Limited "
        "with respect to recent news item captioned Whirlpool of India promoter set to sell entire "
        "stake, reports CNBC-Awaaz; shares surge 17%. The response from the Company is awaited.",
        "watched"),
    "a stake in a subsidiary sold": (
        "Sale or disposal", "Bikaji Foods International Limited has informed the Exchange about "
        "Sale of 30 % Equity Stake in Bikaji Bakes Private Limited, a non-material Wholly -Owned "
        "Subsidiary", "watched"),
    "another company sold to the promoter": (             # made up from the two above
        "Sale or disposal", "Bikaji Foods International Limited has informed the Exchange about "
        "Sale of 100% stake in Bikaji Bakes Private Limited to the Promoter Group", "watched"),
    "a stake the company held sold": (
        "Sale or disposal", "SWELECT Energy Systems Limited has informed the Exchange about "
        "Transfer of 26% equity shares held in ESG Solar Energy Private Limited", "watched"),
    "a default on a loan": (
        "Defaults on Payment of Interest/Principal", "Submitted defaults on payment of interest and "
        "repayment of loans to banks for the quarter ended 30th September 2026.", "sells"),
    "no default, under another subject": (
        "Updates", "Vardhman Polytex Limited has informed the Exchange regarding 'status regarding "
        "default in payment of interest for the quarter ended 30 June 2026 with no default'.",
        "watched"),
    "creditors in charge": (
        "Corporate Insolvency Resolution Process", "Premier Limited has informed the Exchange about "
        "Intimation of the Twenty-Fifth Meeting of Committee of Creditors ( CoC ) of Premier "
        "Limited, the Corporate Debtor was held on Thursday, October 15th, 2026", "sells"),
    # Polycab, a healthy company, filed 7 under this subject: the subject alone proves nothing.
    "the insolvency subject and nothing more": (
        "Corporate Insolvency Resolution Process", "Polycab India Limited has informed the Exchange "
        "about Corporate Insolvency Resolution Process", "watched"),
    "a creditor's petition": (
        "Corporate Insolvency Resolution Process", "GTL Infrastructure Limited has informed the "
        "Exchange about filing of application by Indian Bank under Section 7 of the Insolvency and "
        "Bankruptcy Code, 2016", "watched"),
}


# Sentences NSE's list did not have in those eight months, for branches the rule needs.
MADE_UP = {
    "removed by the board": ("Change in Management", "X Limited has informed the Exchange about removal "
                             "of Mr. A B as Managing Director of the company", "sells"),
    "only NSE's subject says it": (
        "Resignation of Statutory Auditor", "Please find the letter enclosed", "sells"),
    "a contract ended by the managing director": (
        "Updates", "X Limited has informed the Exchange about termination of the supply agreement "
        "signed by the Managing Director", "watched"),
    "named before the resignation": (
        "Updates", "Mr. A B, Managing Director and CEO of the Company, has resigned.", "sells"),
    "head of a subsidiary and of the company": (
        "Updates", "Mr. A B, Managing Director of Y Limited, a subsidiary, has resigned as Managing "
        "Director of the Company.", "sells"),
    "an assistant to the managing director": (
        "Resignation", "Resignation of Mr. C D as Executive Assistant to the Chairman and Managing "
        "Director", "watched"),
    "the managing director's resignation": (
        "Updates", "X Limited has informed the Exchange about the Managing Director's resignation",
        "sells"),
    "a promoter disposing of a part": (
        "Updates", "Mr. A B, Promoter, is disposing of 3% of the equity of the Company", "sells"),
    "a sale from one promoter to another": (
        "Updates", "A promoter has sold 3% stake in the Company by an inter-se transfer among the "
        "promoters", "watched"),
    "another person beside the managing director": (
        "Updates", "The Managing Director of the Company informed the Board that Mr. C D, Company "
        "Secretary, has resigned.", "watched"),
    "the managing director tells of another's resignation": (
        "Updates", "The Managing Director of the Company informed the Board about the resignation of "
        "the Company Secretary", "watched"),
    "a news item about the managing director": (
        "News Verification", "The Exchange has sought clarification from X Limited with respect to "
        "recent news item captioned Managing Director of the company has resigned", "watched"),
    "stepping down when the term ends": (
        "Updates", "Mr. A B, Managing Director of the Company, will step down on completion of his "
        "term", "watched"),
    "a joint venture sold to the promoters": (
        "Sale or disposal", "Sale of 30% stake in a joint venture to the Promoter Group", "watched"),
    "the next sentence names the managing director": (
        "Resignation", "Resignation of Ms. C D, Company Secretary. The Managing Director has been "
        "authorised to sign.", "watched"),
    "a short form is no end of a sentence": (
        "Resignation", "Resignation of Prof. A. B. Rao as Managing Director of the company", "sells"),
    "the letter went to the managing director": (
        "Resignation", "Resignation of Mr. C D by a letter to the Managing Director", "watched"),
    "key managerial and senior management both": (
        "Resignation", "Resignation of Mr. A B as Chief Executive Officer (Key Managerial Personnel "
        "and Senior Management) of the company", "sells"),
    "an outlook cut": ("Credit Rating", "CRISIL has reaffirmed the rating and lowered the outlook to "
                       "Negative", "watched"),
    "an ESG rating cut": ("Updates", "SES ESG has downgraded the ESG rating of the Company", "watched"),
    "a subsidiary's rating cut": ("Credit Rating", "ICRA has downgraded the rating of the material "
                                  "subsidiary of the Company", "watched"),
    "a subsidiary's default": ("Defaults on Payment of Interest/Principal", "Default by X Projects, a "
                               "subsidiary, on a term loan", "watched"),
}


@pytest.mark.parametrize("name", MADE_UP)
def test_the_branches_nses_list_did_not_show(name):
    title, text, want = MADE_UP[name]
    assert _outcome(title, text) == want


@pytest.mark.parametrize("name", FILINGS)
def test_only_the_filings_own_words_can_make_it_sell(name):
    title, text, want = FILINGS[name]
    assert _outcome(title, text) == want


def test_the_governments_offer_for_sale_is_a_share_sale():
    text = ("The President of India, acting through and represented by Ministry of Steel, "
            "Government of India has informed the Exchange about an announcement with respect to "
            "offer for sale through Stock Exchange Mechanism for sale upto 14,45,68,385 Equity "
            "shares of face value of INR 10/- each of Steel Authority of India Limited.")
    _, advice, _ = _review(_filing("Offer for sale", text), shares=4_130_525_289)
    assert advice.verdict == "EXIT"                       # 3.5% of SAIL


@pytest.mark.parametrize("over", [{"materiality": "medium"}, {"direction": "neutral"},
                                  {"source": "news"}, {"published_at": None}])
def test_the_models_label_stays_needed(over):
    evidence, advice, _ = _review(_filing(*AUDITOR, **over))
    assert advice.verdict == "HOLD" and evidence.negative_events == []


def test_a_disclosure_typed_by_rule_is_not_asked_for_words():
    """ALIVUS, 23 Nov 2026: a promoter group's 2.99% under Regulation 29."""
    evidence, advice, asked = _review(_filing("Regulation 29(2)", "", source="nse_sast",
                                              what="Promoter group sold 2.99%."))
    assert advice.verdict == "EXIT" and asked == []


def test_a_board_meeting_is_read_by_the_same_words():
    assert _outcome("Board Meeting Intimation", "To consider the results", source=(
        "nse_board_meeting")) == "watched"
    assert _outcome(*CHIEF, source="nse_board_meeting") == "sells"


# -- NSE's words, not the model's -----------------------------------------------------------------

def test_the_models_sentence_cannot_add_what_nse_did_not_say():
    wrong = "The managing director resigned with immediate effect."
    assert _outcome(*UNNAMED, what=wrong) == "watched"


@pytest.mark.parametrize("what, want", [
    ("Dr. Shashikant B. Garware resigned as Chairman & Managing Director and Director effective "
     "November 30, 2026.", "sells"),
    ("Mr. Rakesh Mehta resigned as CHRO (SMP) of Welspun Corp.", "watched")])
def test_an_event_stored_before_kept_no_text_so_its_sentence_is_read(what, want):
    assert _outcome("Resignation", "", what=what) == want


def test_the_feed_keeps_nses_text_with_the_event_and_none_for_news():
    from core.events.classify import classify_items
    from core.events.sources import SourceItem
    items = [SourceItem("nse_announcement", "nse:1", "Resignation", "x" * 700, None, "1",
                        "2026-10-15T14:10:00+05:30", ""),
             SourceItem("news", "news:2", "A title", "A snippet", "https://n/2", None,
                        "2026-10-15", "")]
    answer = [dict(item=n, about_company=True, category="management", direction="negative",
                   materiality="high", what="Someone left.") for n in (1, 2)]
    out = classify_items("AAA", "Triple A", items, fetched_at="2026-10-15T18:30:00+05:30",
                         call=lambda system, user: json.dumps({"events": answer}))
    assert [e.text for e in out.events] == ["x" * 700, ""]


# -- One thing filed twice is one reason (B-317) -----------------------------------------------------

def test_one_resignation_filed_twice_is_one_reason():
    first = _filing(*CHIEF, n=1, day="2026-10-14")
    again = _filing("Outcome of Board Meeting", CHIEF[1], n=2, day="2026-10-15")
    evidence, advice, _ = _review(again, first)
    assert advice.verdict == "EXIT" and len(case_broken_reasons(evidence, 500.0)) == 1
    assert [e["id"] for e in evidence.negative_events] == ["nse:1"]
    assert [e["id"] for e in evidence.watch_events] == ["nse:2"]


def test_two_different_things_are_two_reasons():
    evidence, _, _ = _review(_filing(*CHIEF, n=1), _filing(*AUDITOR, n=2))
    assert len(case_broken_reasons(evidence, 500.0)) == 2 and evidence.watch_events == []


def test_a_watched_resignation_does_not_hide_the_managing_directors():
    hr = "Resignation of Mr. C D as Chief Human Resources Officer of the company w.e.f. October 31, 2026."
    evidence, advice, _ = _review(_filing("Resignation", hr, n=1, day="2026-10-14"), _filing(*CHIEF, n=2))
    assert advice.verdict == "EXIT"
    assert [e["id"] for e in evidence.negative_events] == ["nse:2"]


def test_every_watched_filing_is_on_record():
    evidence, _, _ = _review(_filing(*UNNAMED, n=1, day="2026-10-14"), _filing(*UNNAMED, n=2))
    assert [e["id"] for e in evidence.watch_events] == ["nse:1", "nse:2"]


def test_a_small_sale_does_not_hide_a_large_one():
    evidence, advice, _ = _review(_filing(*GIFT, n=1, day="2026-10-14"), _filing(*THYROCARE, n=2),
                                  shares=THYROCARE_SHARES)
    assert advice.verdict == "EXIT"
    assert [e["id"] for e in evidence.negative_events] == ["nse:2"]


# -- The path it takes: the stored filing, the autopilot, the ledger ----------------------------------

def test_the_autopilot_keeps_the_gift_and_sells_the_real_sale(monkeypatch, tmp_path):
    """The real pipeline over a real event store: DDD, held 20 sessions, up
    3.3%. Yahoo's reply is the only thing between the filing and the sale."""
    import core.portfolio.pipeline as pipeline
    from tests.unit.test_exit_evidence_pr009 import D, _pipeline_world
    sold = {}
    for name, (title, text), outstanding in (("gift", GIFT, MOTILAL_SHARES),
                                             ("sale", THYROCARE, THYROCARE_SHARES)):
        monkeypatch.setattr(sv, "_yf_info", lambda s, n=outstanding: {"sharesOutstanding": n})
        store = _pipeline_world(monkeypatch, tmp_path / name, "evidence")
        EventStore(tmp_path / name / "events").append_new("DDD", [
            _filing(title, text, symbol="DDD", id=f"nse:{name}", day="2026-10-21")])
        assert pipeline.run_post_review_pipeline(D)["status"] == "completed"
        sold[name] = [t.triggers for t in store.load_transactions()
                      if t.side == "SELL" and t.symbol == "DDD"]
        seen = next(r for r in store.load_exit_shadow() if r["symbol"] == "DDD")["evidence"]
        sells = name == "sale"
        assert (seen["event_ids"], seen["watch_event_ids"]) == (
            ([f"nse:{name}"], []) if sells else ([], [f"nse:{name}"]))
    assert sold == {"gift": [], "sale": [["case_broken"]]}
