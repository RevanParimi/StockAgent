"""PR-021: a results filing at NSE, read as dated rows.

The documents are real filings cut down to the lines the parser may read (and
two facts of a segment or an expense, which it may not); the list rows beside
them are NSE's own. Expected figures were read off the documents by hand."""
from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path

import pytest

from services.data.financials.filings import FIELDS, listings, parse_filing

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "financials"
ROWS = json.loads((FIXTURES / "nse_list_rows.json").read_text(encoding="utf-8"))

POLYCAB_SEP26 = "INTEGRATED_FILING_INDAS_1738868_15102026035523_WEB.xml"
POLYCAB_MAR24 = "INDAS_105605_1120043_10052024042154.xml"
HINDALCO_DEC21 = "INDAS_82318_608038_11022022053630_WEB.xml"
HDFCBANK_JUN18 = "BANKING_37206_29076_26072018063602_WEB.xml"
KOTAK_SEP21 = "BANKING_76788_546463_26102021090317_WEB.xml"
SBIN_MAR24 = "BANKING_105529_1119098_09052024052132.xml"
SWASTIKA_SEP26 = "INTEGRATED_FILING_INDAS_1743365_21102026062732_WEB.xml"
BAJ_OLD_MAR18 = "NONINDAS_35272_9888_17052018060424_WEB.xml"
BAJ_MAR24 = "NBFC_INDAS_104720_1108490_25042024091121.xml"
AARON_MAR24 = "INDAS_106483_1131135_21052024115409.xml"
ADVANI_MAR18 = "INDAS_35275_9907_17052018064944_WEB.xml"
ADVANI_MAR24 = "INDAS_106818_1135275_23052024032706.xml"
HDFCLIFE_SEP26 = "INTEGRATED_FILING_LI_1739355_15102026072525_WEB.xml"
ICICIGI_SEP26 = "INTEGRATED_FILING_GI_1738196_14102026103636_WEB.xml"
ZOMATO_MAR23 = "INDAS_92160_847517_19052023092145.xml"
DOCUMENTS = [name for name in ROWS if name != "revision"]


def text_of(document: str) -> str:
    return (FIXTURES / document).read_text(encoding="utf-8")


def listed(document: str):
    rows = ROWS[document]
    found, left_out = listings(rows, rows[0]["symbol"])
    assert len(found) == 1 and not left_out
    return found[0]


def read(document: str, text: str | None = None, listing=None):
    return parse_filing(text_of(document) if text is None else text, listing or listed(document))


def by_kind(filing) -> dict[str, dict]:
    return {row["kind"]: row for row in filing.rows}


def test_a_quarter_is_read_line_by_line():
    filing = read(POLYCAB_SEP26)
    (row,) = filing.rows
    assert (row["basis"], row["kind"], row["start"], row["end"]) == (
        "consolidated", "quarter", "2026-07-01", "2026-09-30")
    assert row["figures"] == {
        "sales": 98_989_010_000, "net_profit": 9_899_970_000, "other_income": 883_670_000,
        # 98,989.01 - 86,810.48 + 936.04 + 1,110.41 million
        "operating_profit": 14_224_980_000,
        "receivables": 5_355_190_000 + 34_592_700_000,
        "debt": 260_080_000 + 855_950_000, "share_count": 150_692_000}
    assert row["missing"] == {"cash_from_operations": "filed for the year to date, not for a quarter"}
    assert "neither a quarter nor a year" in filing.skipped["FourD"]      # the half-year


def test_the_year_column_is_dated_by_its_own_facts_not_its_context():
    """The document's FourD context repeats January to March 2024."""
    text = text_of(POLYCAB_MAR24)
    context = re.search(r'<xbrli:context id="FourD">.*?</xbrli:context>', text, re.S).group(0)
    assert "2024-01-01" in context and "2023-04-01" not in context
    rows = by_kind(read(POLYCAB_MAR24))
    assert (rows["year"]["start"], rows["year"]["end"]) == ("2023-04-01", "2024-03-31")
    assert rows["quarter"]["start"] == "2024-01-01"
    assert rows["year"]["figures"]["sales"] > 3 * rows["quarter"]["figures"]["sales"]
    assert "cash_from_operations" in rows["year"]["figures"]


def test_a_column_left_at_zero_is_not_given():
    """HINDALCO left its year to date at zero in December 2021. Its days are
    moved here to a full year, so only the zeros can keep it out."""
    text = text_of(HINDALCO_DEC21).replace(
        'DateOfStartOfReportingPeriod contextRef="FourD">2021-04-01',
        'DateOfStartOfReportingPeriod contextRef="FourD">2021-01-01')
    filing = read(HINDALCO_DEC21, text)
    assert [row["kind"] for row in filing.rows] == ["quarter"]
    assert filing.skipped["FourD"].endswith("the column is blank")


def test_a_bank_that_leaves_out_the_first_day_takes_nses_quarter():
    for document, start, end in ((HDFCBANK_JUN18, "2018-04-01", "2018-06-30"),
                                 (KOTAK_SEP21, "2021-07-01", "2021-09-30")):
        (row,) = read(document).rows
        assert (row["kind"], row["start"], row["end"]) == ("quarter", start, end)
    assert "NSE's list does not settle it" in read(KOTAK_SEP21).skipped["FourD"]


def test_the_older_format_takes_both_periods_from_nses_list():
    rows = by_kind(read(BAJ_OLD_MAR18))
    assert (rows["quarter"]["start"], rows["quarter"]["end"]) == ("2018-01-01", "2018-03-31")
    assert (rows["year"]["start"], rows["year"]["end"]) == ("2017-04-01", "2018-03-31")
    assert rows["quarter"]["figures"]["sales"] == 35_347_600_000
    assert rows["year"]["figures"]["sales"] == 132_877_700_000
    assert "lender" in rows["year"]["missing"]["operating_profit"]


def test_two_quarters_listed_for_an_undated_column_settle_nothing():
    listing = listed(BAJ_OLD_MAR18)
    twice = replace(listing, periods=(*listing.periods, ("2017-01-01", "2017-03-31")))
    filing = read(BAJ_OLD_MAR18, listing=twice)
    assert [row["kind"] for row in filing.rows] == ["year"]
    assert "OneD" in filing.skipped


def test_a_half_year_in_the_quarters_column_is_no_quarter():
    filing = read(SWASTIKA_SEP26)
    assert filing.rows == () and filing.refused is None
    assert "neither a quarter nor a year" in filing.skipped["OneD"]


def test_last_years_quarter_in_the_second_column_is_a_quarter_known_from_this_filing():
    first, second = read(ADVANI_MAR18).rows
    assert (first["end"], second["end"]) == ("2018-03-31", "2017-03-31")
    assert first["kind"] == second["kind"] == "quarter"
    assert second["figures"]["sales"] == 179_693_000
    # NSE lists the document four times, within 45 seconds: the last one counts.
    assert first["published_at"] == second["published_at"] == "2018-06-19T18:26:47+05:30"


def test_a_period_nse_does_not_list_for_the_document_is_refused():
    text = text_of(POLYCAB_SEP26).replace(
        'DateOfEndOfReportingPeriod contextRef="OneD">2026-09-30',
        'DateOfEndOfReportingPeriod contextRef="OneD">2025-09-30').replace(
        'DateOfStartOfReportingPeriod contextRef="OneD">2026-07-01',
        'DateOfStartOfReportingPeriod contextRef="OneD">2025-07-01')
    filing = read(POLYCAB_SEP26, text)
    assert filing.rows == () and "does not list" in filing.skipped["OneD"]


def test_paid_up_capital_that_the_balance_sheet_denies_gives_no_share_count():
    for row in read(AARON_MAR24).rows:      # ₹10,47,323.9 crore against ₹10.5 crore
        assert "share_count" not in row["figures"]
        assert "balance sheet" in row["missing"]["share_count"]
        assert row["figures"]["debt"] == 99_056_000 + 216_568_000


def test_receivables_without_the_non_current_line_need_the_sheets_own_total():
    assert "TradeReceivablesNoncurrent" not in text_of(ADVANI_MAR24)
    assert by_kind(read(ADVANI_MAR24))["year"]["figures"]["receivables"] == 7_310_000
    text = re.sub(r"(<[\w-]+:NoncurrentFinancialAssets [^>]*>)[\d.]+", r"\g<1>90000000", text_of(ADVANI_MAR24))
    row = by_kind(read(ADVANI_MAR24, text))["year"]
    assert "receivables" not in row["figures"]
    assert "TradeReceivablesNoncurrent" in row["missing"]["receivables"]


def test_a_bank_a_lender_and_the_insurers():
    bank = by_kind(read(SBIN_MAR24))["year"]
    assert bank["figures"]["debt"] == 5_975_609_100_000          # never the deposits
    assert "receivables" in bank["missing"] and "operating_profit" in bank["figures"]
    lender = by_kind(read(BAJ_MAR24))["year"]
    assert lender["figures"]["debt"] == 875_960_900_000 + 692_380_000_000 + 599_666_600_000 + 35_779_000_000
    assert "operating_profit" in lender["missing"]
    for document, sales, profit in ((HDFCLIFE_SEP26, 224_024_900_000, 5_080_000_000),
                                    (ICICIGI_SEP26, 77_020_900_000, 9_464_000_000)):
        (row,) = read(document).rows
        assert row["figures"] == {"sales": sales, "net_profit": profit}


def test_a_company_that_changed_its_name_keeps_its_past():
    text = text_of(ZOMATO_MAR23)
    assert ">ZOMATO<" in text and listed(ZOMATO_MAR23) and ROWS[ZOMATO_MAR23][0]["symbol"] == "ETERNAL"
    assert set(by_kind(read(ZOMATO_MAR23))) == {"quarter", "year"}


@pytest.mark.parametrize("document", DOCUMENTS)
def test_every_field_is_given_or_named_as_missing(document):
    for row in read(document).rows:
        assert set(row["figures"]) | set(row["missing"]) == set(FIELDS)
        assert not set(row["figures"]) & set(row["missing"])
        assert all(row["missing"].values())
        assert row["published_at"][:10] > row["end"]


def test_a_column_that_is_a_part_of_the_company_is_never_its_total():
    member = ('<xbrli:scenario><xbrldi:explicitMember dimension="x:SegmentAxis">x:Cables'
              '</xbrldi:explicitMember></xbrli:scenario></xbrli:context>')
    text = re.sub(r'(<xbrli:context id="OneD">.*?)</xbrli:context>',
                  lambda m: m.group(1) + member, text_of(POLYCAB_MAR24), count=1, flags=re.S)
    assert text != text_of(POLYCAB_MAR24)
    assert [row["kind"] for row in read(POLYCAB_MAR24, text).rows] == ["year"]


def test_a_revision_is_dated_by_itself():
    (item,), _ = listings(ROWS["revision"], "PPAP")
    assert ROWS["revision"][0]["broadcast_Date"] is None
    assert item.published_at == "2026-11-16T17:22:38+05:30"
    assert item.periods == ((None, "2026-03-31"),)


def test_rows_without_a_document_a_time_or_the_company_are_counted():
    good = ROWS[POLYCAB_MAR24][0]
    rows = [good, {**good, "symbol": "KEI"}, {**good, "xbrl": "https://nsearchives.nseindia.in/corporate/xbrl/-"},
            {**good, "exchdisstime": None, "broadCastDate": None}, {**good, "toDate": "-"}]
    found, left_out = listings(rows, "POLYCAB")
    assert [item.document for item in found] == [POLYCAB_MAR24]
    assert left_out == {"another company": 1, "no machine-readable document": 1,
                        "no publication time": 1, "no period end": 1}


@pytest.mark.parametrize("text, why", [
    ("", "empty"), (None, "empty"), ("<html><p>Resource not found", "not readable XML"),
    ('<!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>', "DTD"), ("<x/>", "no company-wide figures")])
def test_what_is_no_filing_is_refused_with_a_reason(text, why):
    filing = parse_filing(text, listed(POLYCAB_SEP26))
    assert filing.rows == () and why in filing.refused


def test_an_unknown_format_is_refused():
    listing = replace(listed(POLYCAB_SEP26), document="GOVERNANCE_1_2_WEB.xml")
    assert "format" in read(POLYCAB_SEP26, listing=listing).refused


def test_a_document_in_an_encoding_nobody_knows_is_refused_not_raised():
    text = text_of(POLYCAB_SEP26)
    declared = '<?xml version="1.0" encoding="no-such-code"?>' + re.sub(r"^\s*<\?xml.*?\?>", "", text)
    assert "not readable XML" in parse_filing(declared, listed(POLYCAB_SEP26)).refused
