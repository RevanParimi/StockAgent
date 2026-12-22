"""FIX-036: the screen reads insider buying again, and keeps why a filing
could not be read.

What was seen (production, read-only, 28 Nov 2026): the Saturday runs of 21
and 28 Nov listed NSE's insider filings but read none of the new documents
(0 of 341 on 28 Nov), so `insider_buying` ranked nothing for two weeks, and
the run kept no cause. Read on 28 Nov from NSE's public list: every document
address is now on https://nsearchives.nseindia.in/ (the certificate names
the National Stock Exchange of India), while the fetcher allowed only
https://nsearchives.nseindia.com/, a refusal that logged nothing.

The invariants, each with expected values worked by hand from the card and
the recorded fixture (tests/fixtures/company_events/nse_pit_list_20261128.json
and pit_studds_20261127.xml: a real list row and its document, the person's
name, the signatory's and the director number replaced), not read back from
the code:

- a document on NSE's new archive host, as a real list gives it, is read;
- any other host is still refused, and nothing is requested for it;
- each document not read is counted by kind (refused, too large, request
  failed) with its first texts, which name the document's file and host and
  nothing else of the address; the run logs one warning with both;
- a window with any unread filing leaves `insider_buying` dark, as before:
  a partial read never ranks.

Transports are blocked by tests/hermetic.py; NSE is a fake client behind the
real fetchers.
"""
from __future__ import annotations

import json
import logging
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

import core.discovery.screen as scr
from core.config import settings
from core.discovery import insider as ins
from core.discovery import signals
from core.events import disclosures as dz
from services.data.fetchers import nse_disclosures as nd

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "company_events"
ON = date(2026, 11, 28)                    # the Saturday run of the 27 Nov screen
NEW_HOST = "https://nsearchives.nseindia.in/corporate/xbrl/"
STUDDS_URL = NEW_HOST + "IT_25886_WebXMLFile_20261127_182632288.xml"


def _studds_row() -> dict:
    return json.loads((FIX / "nse_pit_list_20261128.json").read_text("utf-8"))["insider_list"][0]


def _studds_doc() -> str:
    return (FIX / "pit_studds_20261127.xml").read_text("utf-8")


class _Resp:
    def __init__(self, payload=None, body: bytes = b""):
        self._payload, self.content = payload, body

    def json(self):
        return self._payload


class FakeNse:
    """`_req` as the nse client has it: the insider list, and each document
    by its exact address. A document in `fail` raises as the client does on
    a 503; one in `sizes` answers that many bytes. Every address asked is
    recorded."""

    def __init__(self, rows: list[dict], docs: dict[str, str],
                 fail: set | None = None, sizes: dict | None = None):
        self.rows, self.docs = rows, docs
        self.fail, self.sizes = fail or set(), sizes or {}
        self.asked: list[str] = []

    def _req(self, url, params=None):
        self.asked.append(url)
        if url.endswith("/api/corporates-pit-gg"):
            return _Resp({"data": self.rows})
        if url in self.fail:
            raise ConnectionError(f"{url} 503: Service Unavailable")
        if url in self.sizes:
            return _Resp(body=b"x" * self.sizes[url])
        return _Resp(body=self.docs[url].encode("utf-8"))


def _row(symbol: str, app_id: str, url: str) -> dict:
    return dict(_studds_row(), symbol=symbol, appId=app_id, xmlFileName=url)


def _doc_for(symbol: str) -> str:
    return _studds_doc().replace(">STUDDS<", f">{symbol}<")


@pytest.fixture()
def market(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "DISCOVERY_INSIDER_WINDOW_DAYS", 28)
    monkeypatch.setattr(settings, "DISCOVERY_INSIDER_MAX_DOCUMENTS", 600)
    env = {"nse": FakeNse([_studds_row()], {STUDDS_URL: _studds_doc()})}
    monkeypatch.setattr(ins, "_make_nse", lambda: env["nse"])
    monkeypatch.setattr(ins, "_close_nse", lambda n: None)
    monkeypatch.setattr(ins, "_wait", lambda seconds: None)
    return env


# ---------------------------------------------------------------------------
# NSE's new archive host
# ---------------------------------------------------------------------------

def test_the_recorded_list_gives_the_new_host():
    """The fixture is what NSE's list sent on 28 Nov: the address is on the
    .in host, and the document parses with the parser as it was."""
    row = _studds_row()
    assert row["xmlFileName"] == STUDDS_URL
    filing = dz.parse_pit_xml(_studds_doc())
    assert filing.symbol == "STUDDS"
    assert [(t.who, t.action, t.market, t.shares, t.value_inr, t.from_day, t.to_day)
            for t in filing.trades] == [
        ("promoter", "buy", True, 18501.0, 7577632.0, "2026-11-25", "2026-11-26")]


def test_a_document_on_the_new_host_is_read_at_its_listed_address():
    nse = FakeNse([], {STUDDS_URL: _studds_doc()})
    text, error = nd.fetch_document(nse, STUDDS_URL)
    assert error is None and ">STUDDS<" in text
    assert nse.asked == [STUDDS_URL]


def test_a_document_on_the_old_host_is_still_read():
    old = "https://nsearchives.nseindia.com/corporate/xbrl/IT_539_WebXMLFile.xml"
    nse = FakeNse([], {old: _studds_doc()})
    assert nd.fetch_document(nse, old)[1] is None


def test_the_real_list_reads_and_nets_end_to_end(market):
    """One filing listed in the window 31 Oct to 28 Nov: STUDDS's promoter
    bought 18,501 shares for Rs 75,77,632 in the market on 25-26 Nov. It is
    read now, nothing fails, and the signal is usable: +0.7577632 crore. No
    promoter-group sale, so no shareholding read."""
    summary = ins.refresh_insider_trades(ON)
    assert (summary["listed"], summary["read_now"], summary["failed"], summary["unread"],
            summary["complete"]) == (1, 1, 0, 0, True)
    assert summary["failures"] == {} and summary["failure_examples"] == {}
    assert market["nse"].asked[1:] == [STUDDS_URL]
    cache, why = ins.usable_insider_trades(ON)
    assert why is None
    assert ins.net_by_symbol(cache, ["STUDDS", "QUIETCO"]).to_dict() == {
        "STUDDS": 0.7577632, "QUIETCO": 0.0}


# ---------------------------------------------------------------------------
# Any other host is refused
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("url", [
    "https://evil.example.com/corporate/xbrl/x.xml",
    "https://nsearchives.nseindia.in.evil.com/corporate/xbrl/x.xml",
    "https://nsearchives.nseindia.com.evil.com/corporate/xbrl/x.xml",
    "https://nsearchives.nseindia.in@evil.com/corporate/xbrl/x.xml",
    "https://nsearchives.nseindia.in:8443/corporate/xbrl/x.xml",
    "https://evil.nseindia.in/corporate/xbrl/x.xml",
    "https://nsearchives.nse.in/corporate/xbrl/x.xml",       # an alias no list gives
    "https://nsearchives.nseindia.co/corporate/xbrl/x.xml",
    "http://nsearchives.nseindia.in/corporate/xbrl/x.xml",
    "http://nsearchives.nseindia.com/corporate/xbrl/x.xml",
    "//nsearchives.nseindia.in/corporate/xbrl/x.xml",
    "file:///etc/passwd",
    "",
    None,
    7,
])
def test_a_foreign_address_is_refused_and_never_asked(url):
    nse = FakeNse([], {})
    text, error = nd.fetch_document(nse, url)
    assert text is None and error.startswith("refused: ")
    assert nd.document_error_kind(error) == "refused"
    assert nse.asked == []


# ---------------------------------------------------------------------------
# Why a document was not read
# ---------------------------------------------------------------------------

def test_each_kind_is_named_by_the_documents_file_and_host_only():
    """The texts the run keeps, worked by hand. The refused address carries
    a user, a password, a port, a folder and a query: none is kept."""
    hostile = "https://user:secret@evil.example.com:8443/private/folder/IT_1.xml?token=abc"
    raising, big = NEW_HOST + "IT_2_WebXMLFile.xml", NEW_HOST + "IT_3_WebXMLFile.xml"
    nse = FakeNse([], {}, fail={raising}, sizes={big: 5_000_001})
    assert nd.fetch_document(nse, hostile) == (
        None, "refused: IT_1.xml on https://evil.example.com is not NSE's archive")
    assert nd.fetch_document(nse, raising) == (
        None, "request failed: IT_2_WebXMLFile.xml on https://nsearchives.nseindia.in: "
              "ConnectionError: 503: Service Unavailable")
    assert nd.fetch_document(nse, big) == (
        None, "too large: IT_3_WebXMLFile.xml on https://nsearchives.nseindia.in, "
              "5000001 bytes")
    assert nd.fetch_document(nse, None) == (None, "refused: no document address (NoneType)")


def test_the_kind_of_any_other_text_is_other():
    assert [nd.document_error_kind(e) for e in (
        "refused: x", "too large: x", "request failed: x", "document: x", "", None,
        "refusedx: y")] == ["refused", "too large", "request failed", "other", "other",
                            "other", "other"]


def test_a_run_counts_each_failure_by_kind_and_logs_one_warning(market, caplog):
    """Four filings listed: STUDDS reads; a foreign host is refused; one
    request fails (503); one document is 5,000,001 bytes. 3 failed, each
    kind once, each text kept; the signal is dark and says why."""
    refused = "https://evil.example.com/corporate/xbrl/IT_1.xml"
    raising, big = NEW_HOST + "IT_2_WebXMLFile.xml", NEW_HOST + "IT_3_WebXMLFile.xml"
    market["nse"] = FakeNse(
        [_studds_row(), _row("AAA", "9001", refused), _row("BBB", "9002", raising),
         _row("CCC", "9003", big)],
        {STUDDS_URL: _studds_doc()}, fail={raising}, sizes={big: 5_000_001})
    with caplog.at_level(logging.WARNING):
        summary = ins.refresh_insider_trades(ON)
    assert (summary["listed"], summary["read_now"], summary["failed"], summary["unread"],
            summary["complete"]) == (4, 1, 3, 3, False)
    assert summary["failures"] == {"refused": 1, "request failed": 1, "too large": 1}
    assert summary["failure_examples"] == {
        "refused": ["refused: IT_1.xml on https://evil.example.com is not NSE's archive"],
        "request failed": ["request failed: IT_2_WebXMLFile.xml on "
                           "https://nsearchives.nseindia.in: ConnectionError: "
                           "503: Service Unavailable"],
        "too large": ["too large: IT_3_WebXMLFile.xml on https://nsearchives.nseindia.in, "
                      "5000001 bytes"]}
    run_warnings = [r for r in caplog.records
                    if r.name == "core.discovery.insider" and r.levelno == logging.WARNING]
    assert len(run_warnings) == 1
    message = run_warnings[0].getMessage()
    assert message.startswith("[discovery.insider] 3 of 4 new filing documents not read")
    assert "'refused': 1" in message and "IT_3_WebXMLFile.xml" in message
    # the cache keeps the summary, and the dark reason names the counts
    stored = ins.load_insider_trades()
    assert stored["failures"] == summary["failures"]
    assert ins.usable_insider_trades(ON) == (
        None, "insider_buying: 3 of 4 filings unread "
              "(1 refused, 1 request failed, 1 too large)")


def test_the_first_two_texts_of_each_kind_are_kept(market):
    rows = [_row(f"S{i}", str(9100 + i), f"https://evil.example.com/IT_{i}.xml")
            for i in range(5)]
    market["nse"] = FakeNse(rows, {})
    summary = ins.refresh_insider_trades(ON)
    assert summary["failures"] == {"refused": 5}
    assert summary["failure_examples"] == {"refused": [
        "refused: IT_0.xml on https://evil.example.com is not NSE's archive",
        "refused: IT_1.xml on https://evil.example.com is not NSE's archive"]}
    assert ins.usable_insider_trades(ON)[1] == "insider_buying: 5 of 5 filings unread (5 refused)"


def test_a_cache_from_before_keeps_its_reason():
    """A cache written before FIX-036 has no `failures`: its reason is the
    old text."""
    cache = {"complete": False, "listed": 567, "unread": 341, "failed": 341}
    assert ins.usable_insider_trades(ON, cache) == (
        None, "insider_buying: 341 of 567 filings unread")


def test_a_capped_read_names_no_failure(market, monkeypatch):
    """Over `insider_max_documents` a filing waits for the next run: unread,
    but not failed, so the reason names no kind."""
    market["nse"] = FakeNse([_studds_row(), _row("DDD", "9004", NEW_HOST + "IT_9.xml")],
                            {STUDDS_URL: _studds_doc(), NEW_HOST + "IT_9.xml": _doc_for("DDD")})
    monkeypatch.setattr(settings, "DISCOVERY_INSIDER_MAX_DOCUMENTS", 1)
    summary = ins.refresh_insider_trades(ON)
    assert (summary["read_now"], summary["failed"], summary["unread"]) == (1, 0, 1)
    assert ins.usable_insider_trades(ON)[1] == "insider_buying: 1 of 2 filings unread"


# ---------------------------------------------------------------------------
# A partial read never ranks
# ---------------------------------------------------------------------------

def _win(symbols) -> pd.DataFrame:
    return pd.DataFrame([{"symbol": s, "series": "EQ", "date": "2026-11-27", "prev_close": 99.0,
                          "open": 99.0, "high": 101.0, "low": 98.0, "close": 100.0,
                          "volume": 1.0, "traded_value_cr": 6.0, "delivery_qty": 1.0,
                          "delivery_pct": 40.0} for s in symbols])


@pytest.fixture()
def screen(market, monkeypatch):
    """run_screen over AAA..DDD: momentum ranks AAA > BBB > CCC > DDD. DDD's
    promoters bought in the market (the STUDDS document, as DDD's, on the
    new host); CCC's filing is listed too."""
    monkeypatch.setattr(scr.settings, "DISCOVERY_SHORTLIST_SIZE", 4)
    monkeypatch.setattr(scr.settings, "DISCOVERY_MAX_CANDIDATES", 4)
    monkeypatch.setattr(scr.settings, "DISCOVERY_SIGNAL_WEIGHTS",
                        dict(settings.DISCOVERY_SIGNAL_WEIGHTS))
    win = _win(["AAA", "BBB", "CCC", "DDD"])

    class _Store:
        def load_window(self, end, sessions):
            return win

        def latest_day(self):
            return date(2026, 11, 27)
    monkeypatch.setattr(scr, "EodStore", lambda: _Store())
    monkeypatch.setattr(scr, "build_universe", lambda w: ["AAA", "BBB", "CCC", "DDD"])
    monkeypatch.setattr(scr, "load_listing", lambda: None)
    monkeypatch.setattr(scr, "load_bulk_block", lambda: {"degraded": True, "deals": []})
    monkeypatch.setattr(scr, "apply_guards", lambda shortlist, w: (list(shortlist), {}, []))

    def compute(w, u, c, insider_cache=None):
        out = signals.compute_signals(w, u, c, insider_cache)      # the real slots
        out["momentum"] = pd.Series({"AAA": 4.0, "BBB": 3.0, "CCC": 2.0, "DDD": 1.0})
        return out
    monkeypatch.setattr(scr, "compute_signals", compute)
    ddd, ccc = NEW_HOST + "IT_10_WebXMLFile.xml", NEW_HOST + "IT_11_WebXMLFile.xml"
    market["nse"] = FakeNse([_row("DDD", "9010", ddd), _row("CCC", "9011", ccc)],
                            {ddd: _doc_for("DDD"), ccc: _doc_for("CCC")})
    market["ccc"] = ccc
    return market


def _composite(result) -> dict:
    return {c.symbol: c.composite for c in result.candidates}


def test_every_filing_read_ranks_insider_buying(screen):
    """Both filings read: CCC and DDD each have a promoter market purchase of
    Rs 75,77,632, so they tie at the top of insider_buying (.875) and AAA and
    BBB tie below (.375). Weights 0.30 and 0.10 renormalise to 0.75 and 0.25:
    AAA .75 + .09375 = .84375; BBB .5625 + .09375 = .65625;
    CCC .375 + .21875 = .59375; DDD .1875 + .21875 = .40625."""
    assert ins.refresh_insider_trades(ON)["complete"] is True
    result = scr.run_screen(on=ON)
    assert "insider_buying" not in result.dark_signals
    # the screen keeps 4 places
    assert _composite(result) == pytest.approx({"AAA": 0.84375, "BBB": 0.65625,
                                                "CCC": 0.59375, "DDD": 0.40625}, abs=1e-4)


@pytest.mark.parametrize("how", ["request failed", "refused", "too large"])
def test_a_partial_read_never_ranks(screen, how):
    """DDD's filing reads, CCC's does not (any kind). DDD's buying is real,
    but CCC's may be too: the signal is left out and named, and the
    composite is momentum alone (1, .75, .5, .25), not the ranking above
    with CCC scored as nobody's trade."""
    nse = screen["nse"]
    if how == "request failed":
        nse.fail = {screen["ccc"]}
    elif how == "too large":
        nse.sizes = {screen["ccc"]: 5_000_001}
    else:
        nse.rows[1] = dict(nse.rows[1], xmlFileName="https://evil.example.com/IT_11.xml")
    summary = ins.refresh_insider_trades(ON)
    assert (summary["read_now"], summary["failed"], summary["complete"]) == (1, 1, False)
    assert "net_inr" not in ins.load_insider_trades()
    result = scr.run_screen(on=ON)
    assert "insider_buying" in result.dark_signals
    assert f"insider_buying: 1 of 2 filings unread (1 {how})" in result.degraded_checks
    assert _composite(result) == {"AAA": 1.0, "BBB": 0.75, "CCC": 0.5, "DDD": 0.25}
