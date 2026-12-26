"""FIX-093: the pledge rule works while NSE's pledge table is empty, and says so.

What was seen (production, read-only, 26 and 27 Dec 2026): NSE's table of
pledged promoter shares (`corporate-pledgedata`) answered every call with
status 200 and `{"comNameList":[],"data":[]}`. The screen's guard keeps a stock
it cannot check, so it rejected nobody: GOKEX, INDUSINDBK and THELEELA, out on
11 and 18 Dec, were among that week's candidates, and the job read `ok`.

The invariants, with values worked by hand, not read back from the code:

- IndusInd Bank's filing for 30 Sep 2026 (shp_indusindbk_20260930.xml): its
  promoters hold 117,516,010 shares and pledged 50,267,535 of them, 42.78%;
- a stock rejected on one Saturday is rejected on the next too when NSE says
  nothing, for as long as its last read is at most 200 days old;
- of two reads the later quarter counts, whichever place it came from;
- a stock nobody ever answered for is kept and named, as before;
- a table with no row for any stock makes the job `partial`, its note says so,
  and one notice tells the owner that day.

NSE is a fake client behind the real fetchers; no test waits.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

import core.discovery as disc
import core.discovery.guards as guards
from backend.shared.schemas.discovery import ScreenResult
from core.config import settings
from core.discovery import pledges
from core.events import disclosures as dz
from core.ops.watchdog import checks as C
from core.ops.watchdog import runner as R
from core.ops.watchdog.registry import load_registry
from services.data.fetchers import nse_client
from services.data.fetchers import nse_disclosures as nd
from services.scheduler.python import scheduler as sched
from tests.unit.ops.test_watchdog_after_job_sa034 import (  # noqa: F401 — fixtures
    about, box, hooked, ist, registry_of,
)

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "company_events"
ENTRY = "discovery_pledge_table"
ARCHIVE = "https://nsearchives.nseindia.com/corporate/xbrl"
SAT_18, SAT_26 = date(2026, 12, 18), date(2026, 12, 24)      # the screens' sessions
HIGH = ["promoter_pledge_high"]


def _doc(name: str) -> str:
    return (FIX / name).read_text("utf-8")


def filing(symbol: str, share: str | None, on: str = "2026-09-30") -> str:
    """IndusInd's recorded filing with another company, share and day; no
    share: one that says nothing is pledged and gives no figure, as Maruti's."""
    text = _doc("shp_indusindbk_20260930.xml").replace(">INDUSINDBK<", f">{symbol}<")
    text = text.replace(">2026-09-30</in-bse-shp:DateOfReport>", f">{on}</in-bse-shp:DateOfReport>")
    if share is None:
        text = re.sub(r"<in-bse-shp:(NumberOfSharesEncumbered|EncumberedShare)\w+ .*\n", "", text)
        return text.replace(">true</in-bse-shp:Whether", ">false</in-bse-shp:Whether")
    return text.replace(">0.4278<", f">{share}<")


def table_row(pct: str, quarter: str = "30-Sep-2026") -> dict:
    rec = json.loads(_doc("nse_disclosures_20261023.json"))["pledge_snapshot"]["MARUTI"][0]
    return dict(rec, percPromoterShares=f"    {pct}", shp=quarter)


class _Resp:
    def __init__(self, payload=None, text=""):
        self._payload, self.content = payload, text.encode("utf-8")

    def json(self):
        return self._payload


class Nse:
    """NSE's pledge table, its list of shareholding filings, and its archive."""

    def __init__(self):
        self.table: dict[str, list[dict]] = {}
        self.filings: dict[str, list[dict]] = {}
        self.docs: dict[str, str] = {}
        self.down: set[str] = set()              # endpoints, or endpoint:SYMBOL
        self.asked: list[tuple[str, str]] = []

    def file(self, symbol: str, share: str | None, on: date = date(2026, 9, 30)) -> str:
        url = f"{ARCHIVE}/SHP_{symbol}_{on.isoformat()}.xml"
        self.docs[url] = filing(symbol, share, on.isoformat())
        self.filings.setdefault(symbol, []).append({
            "symbol": symbol, "date": on.strftime("%d-%b-%Y").upper(), "pr_and_prgrp": "58.72",
            "broadcastDate": (on + timedelta(days=14)).strftime("%d-%b-%Y").upper() + " 10:01:23",
            "xbrl": url})
        return url

    def _req(self, url, params=None):
        name = url.rsplit("/", 1)[-1]
        symbol = (params or {}).get("symbol", "")
        self.asked.append((name, symbol))
        if {name, f"{name}:{symbol}"} & self.down:
            raise ConnectionError("503: Service Unavailable")
        if name == "corporate-pledgedata":
            return _Resp({"comNameList": [], "data": self.table.get(symbol, [])})   # as recorded
        if name == "corporate-share-holdings-master":
            return _Resp(self.filings.get(symbol, []))
        return _Resp(text=self.docs[url])

    def lists_asked(self) -> list[str]:
        return [s for n, s in self.asked if n == "corporate-share-holdings-master"]

    def documents(self) -> list[str]:
        return [n for n, _ in self.asked if n.endswith(".xml")]


@pytest.fixture()
def nse(tmp_path, monkeypatch):
    fake = Nse()
    monkeypatch.setattr(nse_client, "make_nse", lambda *a, **k: fake)
    monkeypatch.setattr(nse_client, "close_nse", lambda n: None)
    monkeypatch.setattr(nd, "_SLEEP_BETWEEN_CALLS", 0)
    monkeypatch.setattr(pledges, "_pause", lambda: None)
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path / "discovery"))
    monkeypatch.setattr(settings, "DISCOVERY_PLEDGE_GUARD", True)
    monkeypatch.setattr(settings, "DISCOVERY_MAX_PLEDGE_PCT", 25.0)

    class _Clear(dict):                          # NSE's surveillance report: all active, clear
        def get(self, symbol, default=None):
            return {"status": "A", "measures": []}
    monkeypatch.setattr(guards, "surveillance_list", lambda on: (_Clear(), on.isoformat()))
    monkeypatch.setattr(guards, "float_mcap_cr", lambda s: 2000.0)
    return fake


def screen(symbols: list[str], session: date):
    """(passed, rejected, checks) of the guards for a screen of that session."""
    rows = [{"symbol": s, "series": "EQ", "date": (session - timedelta(days=i)).isoformat(),
             "prev_close": 100.0, "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0,
             "volume": 10000.0, "traded_value_cr": 6.0, "delivery_qty": 4000.0,
             "delivery_pct": 40.0} for s in symbols for i in range(70)]
    return guards.apply_guards(symbols, pd.DataFrame(rows))


def kept_file() -> Path:
    return Path(settings.DISCOVERY_DATA_DIR) / "pledges.json"


def keep(**reads) -> None:
    kept_file().parent.mkdir(parents=True, exist_ok=True)
    kept_file().write_text(json.dumps(reads), encoding="utf-8")


# ---------------------------------------------------------------------------
# What a filing says
# ---------------------------------------------------------------------------

def test_the_recorded_filing_gives_the_promoters_pledged_share():
    """50,267,535 of 117,516,010 is 42.78%. The same document gives 6.45% of
    the whole company, and 14.06% and 100% for two of the promoters."""
    text = _doc("shp_indusindbk_20260930.xml")
    assert round(50_267_535 / 117_516_010 * 100, 2) == 42.78
    assert dz.pledged_from_shareholding_xbrl(text, "INDUSINDBK") == (42.78, "2026-09-30")
    assert dz.pledged_from_shareholding_xbrl(text, "indusindbk") == (42.78, "2026-09-30")


def test_a_filing_that_says_nothing_is_pledged_is_zero():
    assert dz.pledged_from_shareholding_xbrl(filing("ACME", None), "ACME") == (0.0, "2026-09-30")


@pytest.mark.parametrize("text", [
    filing("OTHERCO", "0.4278"),                                        # another company's
    filing("ACME", None).replace(">false</in-bse-shp:Whether", ">true</in-bse-shp:Whether"),
    _doc("shp_maruti_20260930.xml").replace(">MARUTI<", ">ACME<"),      # says neither
    filing("ACME", "42.78"),                                            # a percent, not a share
    filing("ACME", "-0.1"),
    filing("ACME", "0.4278", on="soon"),
    "<html><body>Resource not found</body></html>", "", None,
])
def test_a_document_that_does_not_say_is_unknown_never_zero(text):
    assert dz.pledged_from_shareholding_xbrl(text, "ACME") is None


def test_one_promoters_own_figure_is_not_the_groups():
    """A figure for one named promoter: the category of the whole group, and
    his name as a typed member. He pledged all of his; the group 42.78%."""
    text = _doc("shp_indusindbk_20260930.xml")
    group = re.search(r'<xbrli:context id="ShareholdingOfPromoter\w+">.*?</xbrli:context>', text, re.S)[0]
    one = re.sub(r'id="\w+"', 'id="OnePromoter"', group, count=1).replace(
        "</xbrli:scenario>", '<xbrldi:typedMember dimension="in-bse-shp:DetailsAxis"><in-bse-shp:Domain>'
                             "Holder1</in-bse-shp:Domain></xbrldi:typedMember></xbrli:scenario>")
    said = ('<in-bse-shp:EncumberedShareUnderPledgedAsPercentageOfTotalNumberOfShares contextRef='
            '"OnePromoter" decimals="INF" unitRef="pure">1</in-bse-shp:EncumberedShareUnder'
            "PledgedAsPercentageOfTotalNumberOfShares>\n")
    text = text.replace(group, group + one).replace("</xbrli:xbrl>", said + "</xbrli:xbrl>")
    assert "Holder1" in text and text.count('"OnePromoter"') == 2
    assert dz.pledged_from_shareholding_xbrl(text, "INDUSINDBK") == (42.78, "2026-09-30")


# ---------------------------------------------------------------------------
# The card's cases
# ---------------------------------------------------------------------------

def test_a_stock_rejected_last_week_is_rejected_while_the_table_is_empty(nse):
    """No filing answers here: the last read alone holds the rule."""
    symbols = ["PLEDGED", "CLEAN", "NEVERREAD"]
    nse.table = {"PLEDGED": [table_row("40.00")], "CLEAN": [table_row("0.00")]}
    passed, rejected, checks = screen(symbols, SAT_18)
    assert (passed, rejected) == (["CLEAN", "NEVERREAD"], {"PLEDGED": HIGH})
    assert checks == ["promoter_pledge:NEVERREAD"]              # the table did answer

    nse.table = {}
    passed, rejected, checks = screen(symbols, SAT_26)
    assert (passed, rejected) == (["CLEAN", "NEVERREAD"], {"PLEDGED": HIGH})
    assert checks == [
        "pledge_table: NSE's pledge table gave no row for any of the 3 stocks: 0 judged on their "
        "latest shareholding filing, 2 on an earlier read, 1 not checked",
        "promoter_pledge:NEVERREAD"]


def test_with_no_earlier_read_the_filing_rejects(nse):
    """The first screen after the deploy: nothing was ever kept."""
    nse.file("INDUSINDBK", "0.4278")
    nse.file("MARUTI", None)
    passed, rejected, checks = screen(["INDUSINDBK", "MARUTI"], SAT_26)
    assert (passed, rejected) == (["MARUTI"], {"INDUSINDBK": HIGH})
    assert checks == [
        "pledge_table: NSE's pledge table gave no row for any of the 2 stocks: 2 judged on their "
        "latest shareholding filing, 0 on an earlier read, 0 not checked"]


def test_exactly_a_quarter_pledged_passes(nse):
    nse.file("EDGE", "0.25")
    nse.file("OVER", "0.2501")
    assert screen(["EDGE", "OVER"], SAT_26)[:2] == (["EDGE"], {"OVER": HIGH})


def test_a_stock_the_table_leaves_out_is_judged_on_its_filing(nse):
    """38 to 52 of the 120 had no row while the table worked (B-160)."""
    nse.table = {"CLEAN": [table_row("0.00")], "TWOROWS": [table_row("0.00"), table_row("90.00")]}
    nse.file("NOROW", "0.7365")
    nse.file("TWOROWS", "0.3")
    passed, rejected, checks = screen(["CLEAN", "NOROW", "TWOROWS"], SAT_18)
    assert (passed, rejected, checks) == (["CLEAN"], {"NOROW": HIGH, "TWOROWS": HIGH}, [])
    assert nse.lists_asked() == ["NOROW", "TWOROWS"]            # CLEAN was answered


def test_a_read_filing_is_not_fetched_again(nse):
    first = nse.file("INDUSINDBK", "0.4278")
    screen(["INDUSINDBK"], SAT_26)
    assert screen(["INDUSINDBK"], date(2027, 1, 1))[1] == {"INDUSINDBK": HIGH}
    assert nse.documents() == [first.rsplit("/", 1)[-1]]
    assert nse.lists_asked() == ["INDUSINDBK"] * 2              # a new quarter is still looked for

    nse.file("INDUSINDBK", None, on=date(2026, 12, 31))
    assert screen(["INDUSINDBK"], date(2027, 1, 22))[:2] == (["INDUSINDBK"], {})


# ---------------------------------------------------------------------------
# Which read counts
# ---------------------------------------------------------------------------

def test_the_later_quarter_counts_whichever_place_it_came_from(nse):
    """SHALPAINTS: above 25% in the table for 30 Sep, nothing pledged in its
    filing of 17 Dec. The table's old row, back a week later, does not undo it."""
    nse.table = {"SHALPAINTS": [table_row("60.00")]}
    assert screen(["SHALPAINTS"], date(2026, 12, 11))[1] == {"SHALPAINTS": HIGH}
    nse.table = {}
    nse.file("SHALPAINTS", None, on=date(2026, 12, 17))
    assert screen(["SHALPAINTS"], SAT_26)[0] == ["SHALPAINTS"]
    nse.table = {"SHALPAINTS": [table_row("60.00")]}
    assert screen(["SHALPAINTS"], date(2027, 1, 1))[0] == ["SHALPAINTS"]
    nse.table = {"SHALPAINTS": [table_row("60.00", "31-Dec-2026")]}
    assert screen(["SHALPAINTS"], date(2027, 1, 22))[1] == {"SHALPAINTS": HIGH}


def test_a_read_more_than_200_days_old_is_not_used_and_not_kept(nse):
    """200 days before Thu 24 Dec 2026 is 7 Jun 2026."""
    keep(DAY200={"pct": 90.0, "quarter": "2026-06-07"}, DAY201={"pct": 90.0, "quarter": "2026-06-06"},
         ELSEWHERE={"pct": 1.0, "quarter": "2026-06-06"})
    passed, rejected, checks = screen(["DAY200", "DAY201"], SAT_26)
    assert (passed, rejected) == (["DAY201"], {"DAY200": HIGH})
    assert "promoter_pledge:DAY201" in checks
    assert list(json.loads(kept_file().read_text("utf-8"))) == ["DAY200"]


def test_a_stock_off_the_shortlist_for_a_week_keeps_its_read(nse):
    nse.table = {"PLEDGED": [table_row("40.00")]}
    screen(["PLEDGED"], date(2026, 12, 11))
    nse.table = {"OTHER": [table_row("0.00")]}
    screen(["OTHER"], SAT_18)
    nse.table = {}
    assert screen(["PLEDGED", "OTHER"], SAT_26)[:2] == (["OTHER"], {"PLEDGED": HIGH})


def test_a_revised_filing_of_the_same_quarter_replaces_the_first(nse):
    nse.file("ACME", None)
    assert screen(["ACME"], SAT_18)[0] == ["ACME"]
    url = f"{ARCHIVE}/SHP_ACME_revised.xml"
    nse.docs[url] = filing("ACME", "0.6")
    nse.filings["ACME"].append(dict(nse.filings["ACME"][0], xbrl=url,
                                    broadcastDate="20-DEC-2026 10:00:00"))
    assert screen(["ACME"], SAT_26)[1] == {"ACME": HIGH}


def test_a_document_of_an_older_day_than_the_list_says_is_not_used(nse):
    """NSE lists it for 30 Sep 2026; the document itself is of 31 Mar, 268 days old."""
    nse.docs[nse.file("ACME", "0.6")] = filing("ACME", "0.6", on="2026-03-31")
    nse.file("OK", None)
    passed, rejected, checks = screen(["ACME", "OK"], SAT_26)
    assert (passed, rejected) == (["ACME", "OK"], {}) and "promoter_pledge:ACME" in checks


def test_an_old_filing_is_not_fetched(nse):
    """MCX: its latest listed filing is from 2018."""
    nse.file("MCX", "0.9", on=date(2018, 3, 31))
    nse.file("OK", None)
    passed, _, checks = screen(["MCX", "OK"], SAT_26)
    assert passed == ["MCX", "OK"] and "promoter_pledge:MCX" in checks
    assert nse.documents() == ["SHP_OK_2026-09-30.xml"]


@pytest.mark.parametrize("content", [
    b"{not json", b"[1, 2]", b"\xff\xfe\x00",
    b'{"PLEDGED": 90.0}', b'{"PLEDGED": {"pct": "90", "quarter": "2026-09-30"}}',
    b'{"PLEDGED": {"pct": 90.0}}',
])
def test_a_damaged_file_is_no_read_and_the_screen_goes_on(nse, content):
    keep()
    kept_file().write_bytes(content)
    nse.file("INDUSINDBK", "0.4278")
    passed, rejected, checks = screen(["PLEDGED", "INDUSINDBK"], SAT_26)
    assert (passed, rejected) == (["PLEDGED"], {"INDUSINDBK": HIGH})
    assert "promoter_pledge:PLEDGED" in checks
    assert list(json.loads(kept_file().read_text("utf-8"))) == ["INDUSINDBK"]


def test_reads_that_cannot_be_written_still_judge(nse, monkeypatch, caplog):
    def full(*a, **k):
        raise OSError("No space left on device")
    monkeypatch.setattr(pledges, "atomic_write_json", full)
    nse.file("INDUSINDBK", "0.4278")
    with caplog.at_level(logging.WARNING):
        assert screen(["INDUSINDBK"], SAT_26)[1] == {"INDUSINDBK": HIGH}
    assert "the reads were not kept" in caplog.text


# ---------------------------------------------------------------------------
# NSE does not answer
# ---------------------------------------------------------------------------

def test_an_nse_that_is_down_is_asked_for_five_filings_and_no_more(nse):
    nse.down = {"corporate-pledgedata", "corporate-share-holdings-master"}
    keep(S1={"pct": 60.0, "quarter": "2026-09-30"}, S8={"pct": 61.0, "quarter": "2026-09-30"})
    symbols = [f"S{i}" for i in range(1, 9)]
    passed, rejected, checks = screen(symbols, SAT_26)
    assert rejected == {"S1": HIGH, "S8": HIGH} and passed == symbols[1:7]
    assert nse.lists_asked() == ["S1", "S2", "S3", "S4", "S5"]
    assert checks[0].endswith("0 judged on their latest shareholding filing, 2 on an earlier read, "
                              "6 not checked")


def test_an_archive_that_is_down_is_asked_for_five_documents_and_no_more(nse):
    """The list of filings answers; the documents do not open."""
    symbols = [f"S{i}" for i in range(1, 9)]
    nse.down = {nse.file(s, "0.6").rsplit("/", 1)[-1] for s in symbols}
    assert screen(symbols, SAT_26) == (symbols, {}, ["promoter_pledge"])
    assert len(nse.documents()) == 5


def test_every_nse_client_is_closed_also_after_a_reader_that_breaks(nse, monkeypatch):
    made, closed = [], []
    monkeypatch.setattr(nse_client, "make_nse", lambda *a, **k: made.append(nse) or nse)
    monkeypatch.setattr(nse_client, "close_nse", closed.append)

    def broken(text, symbol):
        raise ValueError("unexpected shape")
    monkeypatch.setattr(pledges, "pledged_from_shareholding_xbrl", broken)
    nse.file("ACME", "0.6")
    screen(["ACME"], SAT_26)
    assert len(made) == len(closed) == 2                       # the table's and the filings'


def test_with_no_prices_the_guard_asks_nse_nothing(nse):
    """No session: no day to count a read's age from."""
    keep(ACME={"pct": 60.0, "quarter": "2026-09-30"})
    got = guards.apply_guards(["ACME"], pd.DataFrame())
    assert got == ([], {"ACME": ["no_eod_history"]}, ["promoter_pledge"])
    assert nse.asked == []


def test_failures_with_an_answer_between_them_do_not_stop_the_reading(nse):
    symbols = [f"S{i}" for i in range(1, 11)]
    nse.down = {f"corporate-share-holdings-master:S{i}" for i in (1, 2, 3, 4, 6, 7, 8, 9)}
    nse.file("S5", None)
    nse.file("S10", "0.5")
    assert screen(symbols, SAT_26)[1] == {"S10": HIGH}
    assert nse.lists_asked() == symbols


def test_a_filing_that_does_not_open_leaves_the_earlier_read(nse):
    url = nse.file("ACME", None, on=date(2026, 12, 17))
    nse.down = {url.rsplit("/", 1)[-1]}
    keep(ACME={"pct": 60.0, "quarter": "2026-09-30"})
    assert screen(["ACME"], SAT_26)[1] == {"ACME": HIGH}


def test_one_filing_that_breaks_the_reader_does_not_stop_the_others(nse, monkeypatch, caplog):
    nse.file("BROKEN", "0.9")
    nse.file("INDUSINDBK", "0.4278")
    real = pledges.pledged_from_shareholding_xbrl

    def reader(text, symbol):
        if symbol == "BROKEN":
            raise ValueError("unexpected shape")
        return real(text, symbol)
    monkeypatch.setattr(pledges, "pledged_from_shareholding_xbrl", reader)
    with caplog.at_level(logging.WARNING):
        passed, rejected, checks = screen(["BROKEN", "INDUSINDBK"], SAT_26)
    assert (passed, rejected) == (["BROKEN"], {"INDUSINDBK": HIGH})
    assert "promoter_pledge:BROKEN" in checks
    assert "BROKEN: its filing cannot be read: unexpected shape" in caplog.text


def test_without_an_nse_client_the_earlier_reads_still_judge(nse, monkeypatch):
    def none(*a, **k):
        raise RuntimeError("no NSE client")
    monkeypatch.setattr(nse_client, "make_nse", none)
    keep(PLEDGED={"pct": 60.0, "quarter": "2026-09-30"})
    passed, rejected, checks = screen(["PLEDGED", "OTHER"], SAT_26)
    assert (passed, rejected) == (["OTHER"], {"PLEDGED": HIGH})
    assert pledges.table_fault(checks).endswith("1 on an earlier read, 1 not checked")


def test_no_read_from_anywhere_is_the_one_check_the_guard_always_had(nse):
    assert screen(["AAA", "BBB"], SAT_26) == (["AAA", "BBB"], {}, ["promoter_pledge"])


def test_the_rule_switched_off_asks_nse_nothing(nse, monkeypatch):
    monkeypatch.setattr(settings, "DISCOVERY_PLEDGE_GUARD", False)
    keep(PLEDGED={"pct": 60.0, "quarter": "2026-09-30"})
    assert screen(["PLEDGED"], SAT_26) == (["PLEDGED"], {}, ["promoter_pledge"])
    assert nse.asked == []


# ---------------------------------------------------------------------------
# The weekly job
# ---------------------------------------------------------------------------

STOOD_IN = ("pledge_table: NSE's pledge table gave no row for any of the 120 stocks: 117 judged on "
            "their latest shareholding filing, 0 on an earlier read, 3 not checked")


def job(monkeypatch, checks: list[str]) -> dict:
    """The Saturday job over the real cycle, whose screen ended with `checks`
    and whose every other stage went well."""
    monkeypatch.setattr(settings, "DISCOVERY_IPO_ENABLED", False)
    ranked = ScreenResult(screen_date="2026-12-24", universe_size=2183, shortlist_size=120,
                          degraded_checks=checks)
    for name, value in {"sync_recent": {}, "refresh_bulk_block": {},
                        "load_listing": {"MCX": {"series": "EQ", "isin": "INE000000000"}},
                        "refresh_action_list": {"fresh": True}, "run_deep_dives": [],
                        "refresh_insider_trades": {"complete": True},
                        "refresh_listing": {"as_of": "2026-12-24", "fresh": True,
                                            "securities": 3000},
                        "run_paper_reviews": {"reviewed": [], "failed": [], "skipped": []},
                        "run_screen": ranked}.items():
        monkeypatch.setattr(disc, name, lambda *a, _v=value, **k: _v)
    return sched.AutomobileScheduler.__new__(sched.AutomobileScheduler)._discovery_weekly_job()


def test_the_job_is_partial_and_its_note_says_the_table_was_empty(nse, monkeypatch):
    got = job(monkeypatch, [STOOD_IN, "promoter_pledge:MCX"])
    assert got["status"] == "partial"
    assert ("promoter pledges: NSE's pledge table gave no row for any of the 120 stocks: 117 judged "
            "on their latest shareholding filing, 0 on an earlier read, 3 not checked") in got["note"]


def test_the_job_says_when_no_stock_could_be_checked(nse, monkeypatch):
    got = job(monkeypatch, ["promoter_pledge"])
    assert got["status"] == "partial"
    assert ("promoter pledges: no stock could be checked for pledged promoter shares, so all passed "
            "that rule") in got["note"]


def test_a_table_that_answered_or_a_rule_switched_off_adds_nothing(nse, monkeypatch):
    healthy = job(monkeypatch, [])
    assert (healthy["status"], healthy["note"]) == ("ok", None)    # so `partial` above is the table's
    one_unknown = job(monkeypatch, ["promoter_pledge:MCX"])
    assert (one_unknown["status"], one_unknown["note"]) == (healthy["status"], healthy["note"])
    monkeypatch.setattr(settings, "DISCOVERY_PLEDGE_GUARD", False)
    off = job(monkeypatch, ["promoter_pledge"])
    assert (off["status"], off["note"]) == (healthy["status"], healthy["note"])


# ---------------------------------------------------------------------------
# The owner is told
# ---------------------------------------------------------------------------

@pytest.fixture()
def screens(nse):
    folder = Path(settings.DISCOVERY_DATA_DIR) / "screens"
    folder.mkdir(parents=True)

    def write(day, checks=(), shortlist=120):
        rec = ScreenResult(screen_date=day, universe_size=2183, shortlist_size=shortlist,
                           degraded_checks=list(checks))
        (folder / f"{day}_screen.json").write_text(rec.model_dump_json(), encoding="utf-8")
    return write


def mornings(first: str, last: str) -> None:
    day = date.fromisoformat(first)
    while day <= date.fromisoformat(last):
        R.run_watchdog(now=ist(day.isoformat()))
        day += timedelta(days=1)


def test_an_empty_table_is_told_that_day_then_only_after_four_weeks(
        hooked, screens, monkeypatch, tmp_path):  # noqa: F811
    registry_of(monkeypatch, tmp_path, ENTRY)
    screens("2026-12-18")
    screens("2026-12-24", ["promoter_pledge"])                 # production's, before this fix
    mornings("2026-12-28", "2027-01-01")
    (first,) = about(hooked, ENTRY)
    assert "no stock could be checked" in first.status and first.next_step

    screens("2027-01-01", [STOOD_IN])
    R.run_after_job("discovery_weekly", now=ist("2027-01-02", 14, 5))
    assert len(about(hooked, ENTRY)) == 2                      # another fault: told at once
    assert "117 judged on their latest shareholding filing" in about(hooked, ENTRY)[1].status
    assert "empty in every screen since 2026-12-24" in about(hooked, ENTRY)[1].status

    for day in ("2027-01-08", "2027-01-15", "2027-01-22"):
        screens(day, [STOOD_IN])
        saturday = date.fromisoformat(day) + timedelta(days=1)
        R.run_after_job("discovery_weekly", now=ist(saturday.isoformat(), 14, 5))
        mornings((saturday + timedelta(days=1)).isoformat(),
                 (saturday + timedelta(days=5)).isoformat())
    assert len(about(hooked, ENTRY)) == 2
    screens("2027-01-29", [STOOD_IN])
    mornings("2027-01-29", "2027-02-03")
    assert len(about(hooked, ENTRY)) == 3

    screens("2027-02-05")
    mornings("2027-02-07", "2027-02-08")
    assert [e.kind.rsplit("_", 1)[1] for e in about(hooked, ENTRY)][3:] == ["resolved"]


def test_another_fault_is_told_the_next_morning_when_the_job_did_not_tell_it(
        hooked, screens, monkeypatch, tmp_path):  # noqa: F811
    """A restart right after the job: only the morning runs look."""
    registry_of(monkeypatch, tmp_path, ENTRY)
    screens("2026-12-24", ["promoter_pledge"])
    mornings("2026-12-28", "2027-01-01")
    screens("2027-01-01", [STOOD_IN])
    mornings("2027-01-03", "2027-01-07")
    assert len(about(hooked, ENTRY)) == 2
    assert "117 judged" in about(hooked, ENTRY)[1].status


def test_an_answer_in_between_ends_an_empty_spell(screens):
    for day, checks in (("2026-12-11", [STOOD_IN]), ("2026-12-18", []), ("2026-12-24", [STOOD_IN])):
        screens(day, checks)
    alone = C.run_check(ENTRY)
    assert alone.state == "pending" and "in every screen since" not in alone.detail
    screens("2027-01-01", [STOOD_IN])
    assert "empty in every screen since 2026-12-24" in C.run_check(ENTRY).detail


def test_each_screen_that_checked_no_stock_is_told(
        hooked, screens, monkeypatch, tmp_path):  # noqa: F811
    registry_of(monkeypatch, tmp_path, ENTRY)
    for count, (day, saturday) in enumerate((("2027-01-01", "2027-01-02"),
                                             ("2027-01-08", "2027-01-09")), start=1):
        screens(day, ["promoter_pledge"])
        R.run_after_job("discovery_weekly", now=ist(saturday, 14, 5))
        assert len(about(hooked, ENTRY)) == count
        assert day in about(hooked, ENTRY)[-1].status


@pytest.mark.parametrize("history", [
    [],
    [("2026-12-18", ["promoter_pledge"]), ("2026-12-24", [])],            # it answered again
    [("2026-12-24", ["promoter_pledge:MCX", "surveillance"])],            # one stock unknown
    [("2026-12-18", []), ("2026-12-24", ["promoter_pledge"], 0)],         # no shortlist: no guards
])
def test_it_is_satisfied_while_the_table_answers(screens, history):
    for args in history:
        screens(*args)
    assert C.run_check(ENTRY).state == "satisfied"


def test_it_is_not_judged_while_the_rule_is_off(screens, monkeypatch):
    screens("2026-12-24", ["promoter_pledge"])
    monkeypatch.setattr(settings, "DISCOVERY_PLEDGE_GUARD", False)
    assert C.run_check(ENTRY).state == "satisfied"


def test_the_shipped_registry_and_config_wire_it():
    entry = {e.id: e for e in load_registry("config/milestones.yaml")}[ENTRY]
    assert (entry.kind, entry.check, entry.deadline, entry.window) == (
        "invariant", ENTRY, None, None)
    from backend.shared.config.settings.loader import cfg
    assert ENTRY in cfg("watchdog.degradation.after_job")["discovery_weekly"]
