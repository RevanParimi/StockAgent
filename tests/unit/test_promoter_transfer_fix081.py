"""FIX-081: shares that move between two promoters are not a promoter sale.

SEBI's Regulation 29 filing names how the shares moved (`acquisitionMode`). In
the year to 25 Dec 2026 NSE wrote one text for a transfer inside a group,
"Inter-se transfer" (526 of 5,288 rows, 169 of them promoters' sales). Such a
row is neutral, on the giving and on the taking side, and says so; the exit
rule then has no reason to sell. A sale in the market, or one whose mode is
"Others" or missing, is read as before.

The two rows are the Bombay Burmah filings of 12 Nov 2026 (NSE's public list,
read 25 Dec 2026): 22,45,000 shares, 3.22% of the company, from one promoter
to another on 16 Oct. Names replaced.
"""
from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from backend.shared.schemas.portfolio import Holding
from core.events import disclosures as dz
from core.portfolio import exit_shadow as xs
from core.portfolio.advisor import case_broken_fires, case_broken_reasons

IST = ZoneInfo("Asia/Kolkata")
NOW = datetime(2026, 11, 13, 8, 15, tzinfo=IST)
REVIEW = date(2026, 11, 13)         # Friday; the filings were published on Thursday

GIVEN = {
    "acqSaleType": "Sale", "acqType": "Equity shares",
    "acquirerDate": "16-OCT-2026 to 16-OCT-2026", "acquirerName": "Promoter One",
    "acquisitionMode": "Inter-se transfer", "application_no": "179804",
    "noOfShareAcq": None, "noOfShareAft": "1286356", "noOfShareSale": "2245000",
    "promoterType": "Y", "regType": "Reg29(2)", "remarks": None, "symbol": "BBTC",
    "sysTime": "12-Nov-2026 17:08", "timestamp": "12-Nov-2026 17:08",
    "totAcqShare": None, "totAftShare": "1.84", "totSaleShare": "3.22",
}
TAKEN = dict(GIVEN, acqSaleType="Acquisition", acquirerName="Promoter Two Limited",
             application_no="179807", noOfShareAcq="2245000", noOfShareAft="34954826",
             noOfShareSale=None, sysTime="12-Nov-2026 12:25", timestamp="12-Nov-2026 12:25",
             totAcqShare="3.22", totAftShare="50.1", totSaleShare=None)


def _event(row: dict):
    (event,), foreign, ahead = dz.sast_events([row], "BBTC", "BBTC", NOW, NOW.isoformat(),
                                              date(2026, 11, 6))
    assert (foreign, ahead) == (0, 0)
    return event


def _evidence(event):
    """The exit rule's evidence on the 13 Nov review, for a stock held since 1 Oct."""
    held = Holding(symbol="BBTC", sector="fmcg", qty=10, avg_buy_price=1900.0,
                   adj_avg_price=1900.0, adj_qty=10, buy_date="2026-10-01")
    return xs.exit_evidence(held, REVIEW, events=[event])


def test_the_giving_side_is_neutral_and_says_why():
    event = _event(GIVEN)
    assert event.direction == "neutral"
    assert event.what == (
        "Promoter One (promoter group) sold 3.22% of the company (22,45,000 shares) by "
        "inter-se transfer on 16 Oct 2026 and now holds 1.84%. SAST Regulation 29(2) filing, "
        "filed with NSE on 12 Nov 2026. Shares moved inside one group of holders, so this is "
        "not read as promoter buying or selling.")
    assert event.facts["mode"] == "Inter-se transfer"
    assert event.materiality == "high"      # its size still decides whether it is shown


def test_the_taking_side_is_neutral_too():
    event = _event(TAKEN)
    assert event.direction == "neutral"
    assert " acquired 3.22% of the company (22,45,000 shares) by inter-se transfer on " in event.what
    assert event.materiality == "high"


def test_an_outsiders_transfer_is_not_called_a_promoters():
    event = _event(dict(GIVEN, promoterType="N"))
    assert event.direction == "neutral"
    assert " by inter-se transfer on " in event.what and "promoter" not in event.what.lower().replace(
        "promoter one", "")


def test_a_transfer_between_promoters_does_not_sell_a_holding():
    evidence = _evidence(_event(GIVEN))
    assert evidence.sessions_held >= 10
    assert case_broken_reasons(evidence, 1900.0) == []
    assert not case_broken_fires(evidence, 1900.0)


def test_the_same_shares_sold_in_the_market_still_sell_it():
    evidence = _evidence(_event(dict(GIVEN, acquisitionMode="Open Market")))
    assert case_broken_fires(evidence, 1900.0)


@pytest.mark.parametrize("mode", ["Inter-se Transfer", "INTER SE TRANSFER", " Interse  transfer "])
def test_the_text_is_matched_however_it_is_spelled(mode):
    assert _event(dict(GIVEN, acquisitionMode=mode)).direction == "neutral"


@pytest.mark.parametrize("change", [
    {"acqSaleType": "Both"},                                        # how 100 of the year's 499 were filed
    {"acqSaleType": "Both", "noOfShareAcq": "2245000", "totAcqShare": "3.22"},
    {"totSaleShare": "1.20", "noOfShareSale": "836672"},            # medium: it would challenge a case
    {"totSaleShare": "0.40", "noOfShareSale": "278891"},
    {"regType": "Reg29(1)"},
])
def test_every_transfer_of_a_promoter_is_neutral(change):
    event = _event(dict(GIVEN, **change))
    assert event.direction == "neutral"
    assert " by inter-se transfer on " in event.what
    assert event.what.endswith("not read as promoter buying or selling.")


# "Internal transfer" is not a text of NSE's: a mode the code does not know is read as before.
@pytest.mark.parametrize("mode", ["Open Market", "Others", "Preferential Allotment", "Internal transfer",
                                  "", None])
def test_any_other_mode_is_read_as_before(mode):
    sale, purchase = _event(dict(GIVEN, acquisitionMode=mode)), _event(dict(TAKEN, acquisitionMode=mode))
    assert (sale.direction, sale.materiality) == ("negative", "high")
    assert (purchase.direction, purchase.materiality) == ("positive", "high")
    for event in (sale, purchase):
        assert "inter-se" not in event.what and "not read as" not in event.what
