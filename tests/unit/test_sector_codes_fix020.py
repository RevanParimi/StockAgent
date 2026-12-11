"""FIX-020: the sector map names each company by the code NSE lists it under.

Seven configured codes were not in NSE's equity list (read on 11 Dec 2026), so
the app had no price for any of them; MAZDA is Mazda Ltd, a maker of vacuum
equipment, filed as a defence maker in the shipbuilder Mazagon Dock's place;
AAVAS is a housing-finance company filed under chemicals. The expected codes
and sectors below are typed from NSE's rows and the card, never read from the
map. The rest of the file checks what the map drives: the graph, a deep dive's
sector key, a valuation's peers, the Yahoo symbol a code may learn, and the
chat's stock lists.
"""
from __future__ import annotations

from datetime import date

import pytest

from backend.sectors.registry import TICKER_SECTOR, SectorRegistry
from backend.shared.data.fetchers import symbol_resolver as sr
from core.discovery import sector_naming as sn
from services.data.context import peers as P

TODAY = date(2026, 12, 11)
CR = 1e7      # one crore, in rupees

# (the old code, NSE's code for the company, the sector it stays in)
CORRECTED = [
    ("NIIT", "NIITLTD", "it_sector"),            # NIIT Limited
    ("DEEPAKNITRI", "DEEPAKNTR", "chemicals"),   # Deepak Nitrite Limited
    ("ACCCEMENT", "ACC", "infra"),               # ACC Limited
    ("MTAR", "MTARTECH", "defence"),             # Mtar Technologies Limited
    ("MAHINDHOTEL", "MHRIL", "hospitality"),     # Mahindra Holidays & Resorts India Limited
    ("BAYER", "BAYERCROP", "agrochem"),          # Bayer Cropscience Limited
    ("APL", "APLAPOLLO", "metals"),              # APL Apollo Tubes Limited
    ("MAZDA", "MAZDOCK", "defence"),             # Mazagon Dock Shipbuilders Limited
]
KEYS = sn.configured_sectors()


@pytest.mark.parametrize("old,new,sector", CORRECTED)
def test_the_map_holds_nse_s_code_and_not_the_old_one(old, new, sector):
    assert TICKER_SECTOR.get(new) == sector
    assert SectorRegistry.resolve(new) == sector
    assert old not in TICKER_SECTOR


@pytest.mark.parametrize("old,new,sector", CORRECTED)
def test_a_dive_of_the_new_code_takes_the_map_s_key_and_the_old_code_none(old, new, sector):
    assert sn.known_key(new, managed={}, idea=None, keys=KEYS) == (sector, "ticker_map")
    assert sn.known_key(old, managed={}, idea=None, keys=KEYS) == ("", "")


def test_aavas_is_a_lender_analysed_by_the_banking_graph():
    assert SectorRegistry.resolve("AAVAS") == "banking_bfsi"
    assert SectorRegistry.get_graph_sector("banking_bfsi") == "banking_bfsi"
    assert sn.known_key("AAVAS", managed={}, idea=None, keys=KEYS) == (
        "banking_bfsi", "ticker_map")


def test_of_the_corrected_codes_only_niitltd_runs_a_native_graph():
    """The other seven stay in sectors without one, on the generic graph."""
    native = {new for _, new, _ in CORRECTED
              if SectorRegistry.get_graph_sector(SectorRegistry.resolve(new)) != "generic"}
    assert native == {"NIITLTD"}


def test_ultracemco_has_three_cement_peers_once_acc_is_known_by_its_code():
    """Yahoo files four of the app's companies as building materials. Filed as
    ACCCEMENT, ACC had no profile, so ULTRACEMCO had two peers, under the three
    a comparison needs. Caps in crore: ACC's 33,000 is the farthest from
    ULTRACEMCO's 3,62,000, AMBUJACEM's 97,000 the nearest."""
    caps = {"ULTRACEMCO.NS": 362_000, "AMBUJACEM.NS": 97_000, "SHREECEM.NS": 91_000,
            "ACC.NS": 33_000}

    def yahoo(symbol: str) -> dict:
        cap = caps.get(symbol)
        return {"industry": "Building Materials" if cap else "", "sector": "",
                "market_cap": cap * CR if cap else None}

    choice = P.choose_peers("ULTRACEMCO", sector="generic", today=TODAY, lookup=yahoo)
    assert choice.symbols == ("AMBUJACEM", "SHREECEM", "ACC"), choice.note()


def test_a_corrected_code_never_learns_another_company_s_yahoo_symbol():
    assert sr._is_safe_mapping("ACC", "ACC.NS")
    assert not sr._is_safe_mapping("ACC", "ACCELYA.NS")
    assert not sr._is_safe_mapping("MAZDOCK", "MAZDA.NS")


def test_the_chat_lists_niit_by_its_code_and_the_same_banks_as_before():
    """The chat's movers and screen read an enabled sector's first 16 codes.
    AAVAS joins the banks after them, so it displaces none."""
    from services.api.routes.ui_data import _build_sector_tickers_map

    lists = _build_sector_tickers_map()
    assert "NIITLTD" in lists["it_sector"][:16] and "NIIT" not in lists["it_sector"]
    assert lists["banking_bfsi"][:16] == [
        "HDFCBANK", "ICICIBANK", "SBIN", "KOTAKBANK", "AXISBANK", "INDUSINDBK", "BANKBARODA",
        "PNB", "CANARABANK", "FEDERALBNK", "IDFCFIRSTB", "BANDHANBNK", "RBLBANK", "YESBANK",
        "HDFCAMC", "BAJAJFINSV"]
    assert "AAVAS" in lists["banking_bfsi"]
