"""PR-021: the job behind an analysis that reads a company's filings and
records the block they would have given.

NSE is a stand-in that answers its two lists and its documents, and counts
what it was asked. What must hold: one basis, each document once, a bounded
number a run, a source that is away harms nothing, and the analysis itself is
byte for byte what it was."""
from __future__ import annotations

import contextlib
import json
import logging
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
import yaml

from core.events.sources import IST
from core.schemas.pipeline import AgentOutput, StockQuery
from services.data.context import bundle_builder as bb
from services.data.context import fetch_result as fr
from services.data.fetchers import nse_disclosures as nd
from services.data.fetchers.search_shadow import _Worker
from services.data.financials import shadow as sh
from services.data.financials import store as st
from services.data.financials import yahoo

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "tests" / "fixtures" / "financials"
YAHOO = json.loads((FIXTURES / "yahoo_statements.json").read_text(encoding="utf-8"))
NOW = datetime(2026, 12, 29, 12, 0, tzinfo=IST)
ARCHIVE = "https://nsearchives.nseindia.com/corporate/xbrl/"


def xbrl(start: str, end: str, sales: int, column: str = "OneD", **lines) -> str:
    """The smallest document the parser reads."""
    facts = {"DateOfStartOfReportingPeriod": start, "DateOfEndOfReportingPeriod": end,
             "RevenueFromOperations": sales, "ProfitLossForPeriod": sales // 10, "OtherIncome": 1, **lines}
    body = "".join(f'<in:{name} contextRef="{column}">{value}</in:{name}>' for name, value in facts.items())
    return f'<x:xbrl xmlns:x="x" xmlns:in="in">{body}</x:xbrl>'


class Nse:
    """NSE for one company: `add` files a document, `away` names what fails."""

    def __init__(self, symbol: str = "TCS") -> None:
        self.symbol, self.documents, self.asked, self.away = symbol, {}, [], set()
        self.old: dict[str, list] = {"Quarterly": [], "Annual": []}
        self.new: list = []

    def add(self, end: str, filed: str, sales: int = 100, *, basis: str = "Consolidated",
            kind: str = "quarter", text: str | None = None) -> str:
        last = pd.Timestamp(end)
        start = (last + timedelta(days=1) - pd.DateOffset(months=3 if kind == "quarter" else 12)).date().isoformat()
        name = f"INDAS_{len(self.documents) + 1}_{end.replace('-', '')}_{basis[0]}.xml"
        self.documents[name] = text if text is not None else xbrl(start, end, sales)
        stamp = pd.Timestamp(filed).strftime("%d-%b-%Y %H:%M:%S")
        row = {"symbol": self.symbol, "consolidated": basis, "xbrl": ARCHIVE + name}
        if end > "2024-12-31":
            self.new.append({**row, "qe_Date": last.strftime("%d-%b-%Y"), "creation_Date": stamp})
        else:
            self.old["Quarterly" if kind == "quarter" else "Annual"].append(
                {**row, "fromDate": pd.Timestamp(start).strftime("%d-%b-%Y"),
                 "toDate": last.strftime("%d-%b-%Y"), "exchdisstime": stamp})
        return name

    def _req(self, url, params=None):
        if params is None:
            asked = url.rsplit("/", 1)[1]
            answer = self.documents.get(asked)
        elif url.endswith("/integrated-filing-results"):
            asked, answer = "since_2025", json.dumps({"data": self.new})
        else:
            assert url.endswith("/corporates-financial-results")
            asked, answer = params["period"], json.dumps(self.old[params["period"]])
        if params is not None:
            assert params["symbol"] == self.symbol
        self.asked.append(asked)
        if asked in self.away or answer is None:
            raise ConnectionError(f"{url} 503: away")
        return SimpleNamespace(content=answer.encode(), json=lambda: json.loads(answer))

    def take_asked(self) -> list[str]:
        """What it was asked since the last call."""
        out, self.asked = self.asked, []
        return out


LISTS = ["Quarterly", "Annual", "since_2025"]


@pytest.fixture
def nse(monkeypatch):
    stand_in = Nse()
    monkeypatch.setattr(sh, "nse_session", lambda: contextlib.nullcontext(stand_in))
    monkeypatch.setattr(sh, "PAUSE_S", 0)
    monkeypatch.setattr(sh.yahoo, "read", MagicMock(return_value=[]))
    return stand_in


@pytest.fixture
def store(tmp_path):
    return st.FinancialStore(tmp_path / "financials")


def fill(store, at: datetime = NOW, limit: int = 40) -> dict:
    return sh.fill("TCS", store, limit=limit, clock=lambda: at)


def quarters(count: int, last: str = "2024-12-31") -> list[str]:
    """`count` quarter ends, newest first."""
    return [d.date().isoformat() for d in pd.date_range(end=last, periods=count, freq="QE")][::-1]


# ---------------------------------------------------------------------------
# Filling
# ---------------------------------------------------------------------------

def test_the_first_fill_reads_one_basis_newest_first(nse, store):
    old = [nse.add(end, end[:4] + "-12-31" if end[5:7] != "12" else f"{int(end[:4]) + 1}-02-01")
           for end in quarters(4)]
    new = nse.add("2026-09-30", "2026-10-15 15:55:23", 990)
    nse.add("2026-09-30", "2026-10-15 15:50:00", 700, basis="Standalone")
    out = fill(store)
    assert nse.take_asked() == [*LISTS, new, *old]
    assert (out["asked"], out["read"], out["failed"], out["left"], out["errors"]) == (5, 5, 0, 0, [])
    answer = st.as_known_on(store.load("TCS")["rows"], NOW)
    assert (answer["basis"], len(answer["quarters"])) == ("consolidated", 5)
    assert answer["quarters"][0]["published_at"] == "2026-10-15T15:55:23+05:30"
    assert answer["quarters"][0]["figures"]["sales"] == 990


def test_the_same_day_asks_nothing_and_the_next_only_the_running_list(nse, store):
    nse.add("2024-12-31", "2025-01-20")
    fill(store)
    nse.take_asked()
    fill(store, NOW + timedelta(hours=3))
    assert nse.take_asked() == []
    late = nse.add("2026-09-30", "2026-12-30 09:00:00")
    out = fill(store, NOW + timedelta(days=1))
    assert nse.take_asked() == ["since_2025", late] and out["read"] == 1


def test_a_run_reads_at_most_its_limit_and_the_next_goes_on(nse, store):
    names = [nse.add(end, "2025-01-20") for end in quarters(7)]
    out = fill(store, limit=3)
    assert (out["read"], out["left"]) == (3, 4) and nse.take_asked()[3:] == names[:3]
    out = fill(store, limit=3)
    assert (out["read"], out["left"]) == (3, 1) and nse.take_asked() == names[3:6]


def test_a_document_that_fails_is_tried_again_after_the_others(nse, store):
    names = [nse.add(end, "2025-01-20") for end in quarters(3)]
    nse.away = {names[0]}
    out = fill(store)
    assert (out["read"], out["failed"], out["left"]) == (2, 1, 1) and "503" in out["errors"][0]
    older = nse.add("2019-03-31", "2019-05-10")
    store.update("TCS", lambda company: company["lists"].pop("to_2024"))
    nse.away = set()
    nse.take_asked()
    assert fill(store, NOW + timedelta(days=1))["failed"] == 0
    assert nse.take_asked()[3:] == [older, names[0]]
    assert store.load("TCS")["failed"] == {}


def test_three_failures_in_a_row_end_the_reading(nse, store):
    names = [nse.add(end, "2025-01-20") for end in quarters(8)]
    nse.away = {names[0], names[2], names[3], names[4]}
    out = fill(store)
    assert nse.take_asked()[3:] == names[:5]            # the second one answered: the count began again
    assert (out["asked"], out["read"], out["failed"], out["left"]) == (5, 1, 4, 7)


@pytest.mark.parametrize("page, why", [
    ("<html><head><title>Resource not found</head>", "not readable XML"),
    ("<html><head><title>Resource not found</title></head></html>", "no company-wide figures"),
    ("", "an empty document")])
def test_nses_error_page_is_asked_again_and_says_so(nse, store, page, why):
    name = nse.add("2024-12-31", "2025-01-20")
    good, nse.documents[name] = nse.documents[name], page
    out = fill(store)
    assert out["failed"] == 1 and out["errors"] == [f"{name}: {why}"]
    assert store.load("TCS")["documents"] == {}
    nse.documents[name] = good
    assert fill(store)["read"] == 1 and store.load("TCS")["rows"]


def test_too_large_or_an_unknown_format_is_recorded_and_not_asked_again(nse, store, monkeypatch):
    large = nse.add("2024-12-31", "2025-01-20", text="x" * 4000)
    nse.add("2024-09-30", "2024-10-20")
    odd = "GOVERNANCE_1.xml"
    nse.documents[odd] = "<x/>"
    nse.old["Quarterly"].append({**nse.old["Quarterly"][0], "xbrl": ARCHIVE + odd, "toDate": "30-Jun-2024"})
    monkeypatch.setattr(sh, "MAX_DOCUMENT_BYTES", 3000)
    out = fill(store)
    assert (out["failed"], out["left"], out["read"]) == (0, 0, 3)
    kept = store.load("TCS")["documents"]
    assert "too large" in kept[large]["why"] and "format" in kept[odd]["why"]
    nse.take_asked()
    fill(store)
    assert nse.take_asked() == []


def test_a_large_filing_that_the_events_feed_refuses_is_read_here():
    """KOTAKBANK's and ADANIPORTS's September 2026 filings are 6.8 and 9.5 MB."""
    body = SimpleNamespace(_req=lambda url: SimpleNamespace(content=b"x" * 9_500_000))
    assert nd.fetch_document(body, ARCHIVE + "a.xml")[1].startswith(nd.TOO_LARGE)
    text, error = nd.fetch_document(body, ARCHIVE + "a.xml", sh.MAX_DOCUMENT_BYTES)
    assert error is None and len(text) == 9_500_000


def test_half_a_list_is_no_list(nse, store):
    """The yearly half fails: taking the quarters alone would close the old
    list for good and lose every year's cash."""
    year = nse.add("2024-03-31", "2024-05-10", kind="year")
    quarter = nse.add("2024-12-31", "2025-01-20")
    nse.away = {"Annual"}
    out = fill(store)
    company = store.load("TCS")
    assert nse.take_asked() == LISTS and out["asked"] == 0 and "corporates-financial-results" in out["errors"][0]
    assert company["lists"] == {"since_2025": "2026-12-29"} and company["listed"] == {}
    nse.away = set()
    fill(store)
    assert nse.take_asked() == ["Quarterly", "Annual", quarter, year]


def test_an_empty_past_is_asked_for_again_each_week(nse, store, monkeypatch):
    """Seven of 30 companies have nothing in the list to 2024, most of them
    listed since. An empty answer looks the same when NSE fails to say, so it
    does not close the company's past for good."""
    nse.add("2026-09-30", "2026-10-15")
    fill(store)
    nse.take_asked()
    past = [nse.add("2024-12-31", "2025-01-20"), nse.add("2024-03-31", "2024-05-10", kind="year")]
    fill(store, NOW + timedelta(days=6))
    assert nse.take_asked() == ["since_2025"]
    fill(store, NOW + timedelta(days=7))
    assert nse.take_asked() == [*LISTS, *past]
    fill(store, NOW + timedelta(days=30))
    assert nse.take_asked() == ["since_2025"]           # quarters and years are there: closed


@pytest.mark.parametrize("kind", ["quarter", "year"])
def test_a_past_with_one_half_empty_is_asked_for_again_too(nse, store, kind):
    nse.add("2024-03-31", "2024-05-10", kind=kind)
    fill(store)
    nse.take_asked()
    fill(store, NOW + timedelta(days=7))
    assert nse.take_asked() == LISTS


def test_nse_away_altogether_harms_nothing(store, monkeypatch, caplog):
    monkeypatch.setattr(sh, "nse_session", MagicMock(side_effect=ConnectionError("no route")))
    monkeypatch.setattr(sh.yahoo, "read", MagicMock(side_effect=AssertionError("not asked")))
    with caplog.at_level(logging.WARNING):
        out = fill(store)
    assert out["errors"] == ["nse: ConnectionError: no route"] and "NSE's filings not read" in caplog.text
    assert store.symbols() == []


def test_a_revision_is_read_beside_the_filing_it_corrects(nse, store):
    nse.add("2026-09-30", "2026-10-15", 990)
    fill(store)
    nse.add("2026-09-30", "2026-12-30 09:00:00", 900)
    fill(store, NOW + timedelta(days=1))
    rows = store.load("TCS")["rows"]
    assert [st.as_known_on(rows, d)["quarters"][0]["figures"]["sales"]
            for d in (date(2026, 12, 29), date(2026, 12, 30))] == [990, 900]


# ---------------------------------------------------------------------------
# Yahoo
# ---------------------------------------------------------------------------

def yahoo_answers(symbol="POLYCAB"):
    frames = [pd.DataFrame(YAHOO[symbol][k]) for k in ("quarterly_income_stmt", "income_stmt", "cashflow")]
    return MagicMock(side_effect=lambda _symbol, lender=False: yahoo.rows(*frames, lender=lender))


def test_yahoo_is_asked_once_a_week_and_only_for_a_short_history(nse, store, monkeypatch):
    read = yahoo_answers()
    monkeypatch.setattr(sh.yahoo, "read", read)
    nse.add("2026-09-30", "2026-10-15")
    assert fill(store)["yahoo"] == 8
    assert fill(store, NOW + timedelta(days=6))["yahoo"] is None and read.call_count == 1
    assert fill(store, NOW + timedelta(days=7))["yahoo"] == 0 and read.call_count == 2      # read, nothing new

    for end in quarters(12):
        nse.add(end, "2025-01-20")
    for year in range(2020, 2025):
        nse.add(f"{year}-03-31", f"{year}-05-10", kind="year")
    store.update("TCS", lambda company: company["lists"].clear())
    fill(store, NOW + timedelta(days=15))
    assert read.call_count == 2                 # 13 quarters and 5 years of NSE's own: enough


def test_yahoo_waits_until_nse_has_said_what_it_has(nse, store, monkeypatch):
    read = yahoo_answers()
    monkeypatch.setattr(sh.yahoo, "read", read)
    nse.away = {"Quarterly"}
    fill(store)
    assert read.call_count == 0
    nse.away = set()
    fill(store)
    assert read.call_count == 1


def test_a_lenders_sales_are_not_taken_from_yahoo(nse, store, monkeypatch):
    monkeypatch.setattr(sh.yahoo, "read", yahoo_answers())
    name = nse.add("2026-09-30", "2026-10-15")
    lender = f"NBFC_{name}"
    nse.documents[lender] = nse.documents.pop(name)
    nse.new[0]["xbrl"] = ARCHIVE + lender
    fill(store)
    theirs = [r for r in store.load("TCS")["rows"] if r["source"] == "yahoo"]
    assert theirs and all("sales" not in r["figures"] for r in theirs)


def test_yahoo_away_is_named_and_asked_again(nse, store, monkeypatch):
    read = MagicMock(side_effect=RuntimeError("rate limited"))
    monkeypatch.setattr(sh.yahoo, "read", read)
    nse.add("2026-09-30", "2026-10-15")
    assert "yahoo: RuntimeError: rate limited" in fill(store)["errors"]
    fill(store)
    assert read.call_count == 2 and store.load("TCS")["yahoo_asked"] is None


# ---------------------------------------------------------------------------
# One analysis's row
# ---------------------------------------------------------------------------

def record(store, tmp_path, **kw) -> dict:
    return sh.record(**{"run_id": "ab12cd34", "ticker": "TCS", "sector": "it_sector", "now": NOW,
                        "today": {"status": "ok", "text": "Revenue up 4%"}, "store": store,
                        "log_path": tmp_path / "logs" / "rows.jsonl", **kw})


def test_the_row_holds_the_block_beside_the_text_that_was_read(nse, store, tmp_path):
    nse.add("2026-09-30", "2026-10-15", 990 * 10 ** 7)
    row = record(store, tmp_path)
    (line,) = (tmp_path / "logs" / "rows.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(line) == row
    assert (row["v"], row["time"], row["run_id"], row["ticker"], row["sector"], row["status"]) == (
        1, "2026-12-29T12:00:00+05:30", "ab12cd34", "TCS", "it_sector", "ok")
    assert (row["basis"], row["quarters"], row["years"], row["newest_quarter"]) == (
        "consolidated", 1, 0, "2026-09-30")
    assert "2026-09-30 | 2026-10-15 | 990.0 | " in row["block"]
    assert row["today"] == {"status": "ok", "text": "Revenue up 4%"}
    assert row["fill"]["read"] == 1


@pytest.fixture
def shipped_names(monkeypatch):
    """The suite reads an empty registry of company names; these tests need the shipped one."""
    monkeypatch.setenv("INSTRUMENT_REGISTRY_PATH", str(REPO / "config" / "instruments.yaml"))


@pytest.mark.parametrize("ticker, code", [("ZOMATO", "ETERNAL"), ("TVSMOTORS", "TVSMOTOR")])
def test_a_renamed_company_is_asked_for_under_the_code_nse_uses_today(
        shipped_names, nse, store, tmp_path, monkeypatch, ticker, code):
    """NSE lists nothing under the old code (config/instruments.yaml has both),
    and the company has one file whichever name the analysis used."""
    read = yahoo_answers()
    monkeypatch.setattr(sh.yahoo, "read", read)
    nse.symbol = code
    nse.add("2026-09-30", "2026-10-15", 990 * 10 ** 7)
    row = record(store, tmp_path, ticker=ticker)
    assert (row["ticker"], row["nse"], row["status"], row["newest_quarter"]) == (ticker, code, "ok", "2026-09-30")
    assert row["block"].startswith(f"=== Reported financials: {code} (")
    assert store.symbols() == [code] and read.call_args.args == (code,)
    assert record(store, tmp_path, ticker=code)["fill"]["asked"] == 0


def test_a_day_before_the_renaming_is_asked_under_todays_code_too(shipped_names, nse, store, tmp_path):
    """Renamed on 9 April 2025: NSE moved the whole past to the new code, so
    the old one finds nothing, also for a day on which it was the right one."""
    nse.symbol = "ETERNAL"
    nse.add("2024-12-31", "2025-01-20", 990 * 10 ** 7)
    row = record(store, tmp_path, ticker="ZOMATO", now=datetime(2025, 4, 8, 12, 0, tzinfo=IST))
    assert (row["nse"], row["quarters"]) == ("ETERNAL", 1)


def test_what_was_filed_after_the_analysis_is_not_in_its_block(nse, store, tmp_path):
    """The job runs minutes after the analysis: results that came out in
    between are kept, and shown from the next analysis on."""
    nse.add("2026-06-30", "2026-07-20", 800 * 10 ** 7)
    nse.add("2026-09-30", "2026-12-29 12:00:01", 990 * 10 ** 7)
    row = record(store, tmp_path)
    assert (row["newest_quarter"], row["quarters"]) == ("2026-06-30", 1) and "990.0" not in row["block"]
    later = record(store, tmp_path, now=NOW + timedelta(seconds=1))
    assert later["newest_quarter"] == "2026-09-30" and "990.0" in later["block"]


def test_yahoos_first_reading_shows_from_the_next_analysis_on(nse, store, tmp_path, monkeypatch):
    monkeypatch.setattr(sh.yahoo, "read", yahoo_answers())
    first = record(store, tmp_path, now=datetime.now(IST) - timedelta(minutes=2))
    assert (first["status"], first["reason"], first["block"], first["fill"]["yahoo"]) == (
        "empty", "no reported figure was known", "", 8)
    second = record(store, tmp_path, now=datetime.now(IST))
    assert second["status"] == "ok" and "(Yahoo, first read)" in second["block"]


def test_a_job_that_raises_writes_a_failure_row(monkeypatch, tmp_path):
    monkeypatch.setattr(sh, "SHADOW_LOG", tmp_path / "rows.jsonl")
    monkeypatch.setattr(sh, "record", MagicMock(side_effect=OSError("disk full")))
    sh._job({"run_id": "r1", "ticker": "TCS", "sector": "it_sector", "now": NOW, "today": {}})
    row = json.loads((tmp_path / "rows.jsonl").read_text(encoding="utf-8"))
    assert (row["status"], row["reason"], row["run_id"], row["ticker"]) == (
        "failed", "OSError: disk full", "r1", "TCS")


# ---------------------------------------------------------------------------
# Queueing: at once, never raising, off means off
# ---------------------------------------------------------------------------

@pytest.fixture
def queued(monkeypatch):
    jobs = []
    monkeypatch.setattr(sh.settings, "REPORTED_FINANCIALS_ENABLED", True)
    monkeypatch.setattr(sh, "_get_worker", lambda: SimpleNamespace(submit=lambda fn, kw: jobs.append((fn, kw))))
    return jobs


def submit(**kw) -> bool:
    return sh.submit_shadow(**{"run_id": "r1", "ticker": "TCS", "sector": "it_sector",
                               "fundamentals_text": "text", "fundamentals_status": "ok", **kw})


def test_the_job_takes_the_moment_of_the_analysis_with_it(queued):
    before = datetime.now(IST)
    assert submit() is True
    ((job, kwargs),) = queued
    assert job is sh._job and before <= kwargs["now"] <= datetime.now(IST)
    assert kwargs["today"] == {"status": "ok", "text": "text"}


@pytest.mark.parametrize("ticker", ["^NSEI", "a/b", "", None])
def test_what_is_no_nse_symbol_is_not_queued(queued, ticker):
    assert submit(ticker=ticker) is False and queued == []


def test_the_switch_off_queues_nothing_and_ships_on(queued, monkeypatch):
    monkeypatch.setattr(sh.settings, "REPORTED_FINANCIALS_ENABLED", False)
    assert submit() is False and queued == []
    shipped = yaml.safe_load((REPO / "config.yaml").read_text(encoding="utf-8"))["reported_financials"]
    assert shipped == {"enabled": True, "data_dir": "data/financials", "max_documents_per_run": 40}
    from core.config import settings
    assert Path(settings.REPORTED_FINANCIALS_DATA_DIR).parts[0] == "data"       # the volume
    assert settings.REPORTED_FINANCIALS_MAX_DOCUMENTS == 40


def test_a_full_queue_drops_the_row_and_says_so(queued, monkeypatch, caplog):
    import queue
    full = SimpleNamespace(submit=MagicMock(side_effect=queue.Full()))
    monkeypatch.setattr(sh, "_get_worker", lambda: full)
    with caplog.at_level(logging.WARNING):
        assert submit() is False
    assert "TCS: not queued" in caplog.text


def test_a_slow_nse_does_not_hold_the_analysis(monkeypatch):
    """The real worker thread, with a job that takes a second."""
    done = []
    worker = _Worker(4, name="reported-financials-test")
    monkeypatch.setattr(sh.settings, "REPORTED_FINANCIALS_ENABLED", True)
    monkeypatch.setattr(sh, "_get_worker", lambda: worker)
    monkeypatch.setattr(sh, "record", lambda **kw: (time.sleep(1), done.append(kw["ticker"])))
    began = time.monotonic()
    assert submit() and submit(ticker="INFY")
    assert time.monotonic() - began < 0.5 and done == []
    deadline = time.monotonic() + 20
    while len(done) < 2 and time.monotonic() < deadline:
        time.sleep(0.05)
    assert done == ["TCS", "INFY"]


# ---------------------------------------------------------------------------
# The analysis path: the prompt does not change
# ---------------------------------------------------------------------------

FUNDAMENTALS = "Revenue: 64,259 crore, up 4% on the year"


def analyse(monkeypatch, *, reply='{"fundamentals": {"score": 0.6}}'):
    """The real `_run_unified` on a minimal sector. Returns (outputs, prompts,
    the order of the model call and the queueing)."""
    from backend.shared.pipeline import unified_analyst as ua
    from backend.shared.pipeline.base_orchestrator import BaseSectorOrchestrator

    class IT(BaseSectorOrchestrator):
        SECTOR_NAME = "it_sector"

    events, prompts = [], []

    def call_llm(self, system_prompt, user_prompt):
        events.append("model")
        prompts.append((system_prompt, user_prompt))
        return reply
    fetchers = [name for name in vars(bb) if name.startswith("_fetch_")]
    stubs = {n: (lambda *a, _n=n, **k: fr.FetchResult(
        FUNDAMENTALS if _n == "_fetch_fundamentals" else "x", fr.STATUS_OK, "fixture")) for n in fetchers}
    query = StockQuery(ticker="COFORGE", company_name="Coforge Ltd", analysis_date=date(2026, 12, 29))
    with patch.multiple(bb, **stubs):
        bundle = bb.build_sector_bundle(query, "it_sector")
    monkeypatch.setattr(ua, "get_llm_client", lambda: MagicMock())
    monkeypatch.setattr(ua.UnifiedAnalyst, "_call_llm", call_llm)
    with patch("backend.shared.pipeline.base_orchestrator.get_llm_client", return_value=MagicMock()):
        orchestrator = IT()
    real = sh.submit_shadow
    with patch("services.data.context.bundle_builder.build_sector_bundle", return_value=bundle), \
            patch.object(sh, "submit_shadow", side_effect=lambda **kw: (events.append("queued"), real(**kw))[1]):
        outputs = orchestrator._run_unified(query, run_id="ab12cd34")
    return outputs, prompts, events


def test_the_prompt_is_byte_identical_with_the_shadow_on_and_off(queued, monkeypatch):
    out_on, prompts_on, events = analyse(monkeypatch)
    assert events == ["model", "queued"]
    ((_, kwargs),) = queued
    assert (kwargs["run_id"], kwargs["ticker"], kwargs["sector"]) == ("ab12cd34", "COFORGE", "it_sector")
    assert kwargs["today"] == {"status": "ok", "text": FUNDAMENTALS}
    monkeypatch.setattr(sh.settings, "REPORTED_FINANCIALS_ENABLED", False)
    out_off, prompts_off, _ = analyse(monkeypatch)
    assert len(queued) == 1
    assert [tuple(part.encode() for part in p) for p in prompts_on] == \
           [tuple(part.encode() for part in p) for p in prompts_off] and len(prompts_on) == 1
    assert FUNDAMENTALS in prompts_on[0][1]
    assert {k: v.model_dump() for k, v in out_on.items()} == {k: v.model_dump() for k, v in out_off.items()}
    assert out_on and all(isinstance(o, AgentOutput) for o in out_on.values())


def test_a_failed_analysis_queues_nothing(queued, monkeypatch):
    outputs, _, events = analyse(monkeypatch, reply="not json at all")
    assert outputs == {} and events == ["model"] and queued == []


def test_a_shadow_that_raises_leaves_the_analysis_alone(queued, monkeypatch):
    monkeypatch.setattr(sh, "submit_shadow", MagicMock(side_effect=RuntimeError("boom")))
    outputs, prompts, events = analyse(monkeypatch)
    assert outputs and len(prompts) == 1 and events == ["model", "queued"]


def test_a_guests_analysis_is_not_recorded(monkeypatch):
    from backend.shared.pipeline import base_orchestrator as bo
    from services.data.stores import guest_lane
    seen = []
    monkeypatch.setattr(sh, "submit_shadow", lambda **kw: seen.append(kw["run_id"]))
    monkeypatch.setattr(bo, "scored_nothing", lambda outputs: False)

    def analysis(run_id):
        bo.BaseSectorOrchestrator._shadow_reported_financials(
            SimpleNamespace(SECTOR_NAME="it_sector"), SimpleNamespace(ticker="TCS"),
            SimpleNamespace(sections={}, section_status={}), {}, run_id)
    analysis("main")
    with guest_lane.guest_lane():
        analysis("guest")
    assert seen == ["main"]


# ---------------------------------------------------------------------------
# NSE's two lists
# ---------------------------------------------------------------------------

def test_the_two_lists_are_asked_as_nse_takes_them():
    calls = []

    def answer(url, params):
        calls.append((url.rsplit("/", 1)[1], params))
        return SimpleNamespace(json=lambda: [{"a": 1}] if "corporates" in url else {"data": [{"b": 2}]})
    client = SimpleNamespace(_req=answer)
    assert nd.results_filings(client, "M&M", "Annual") == ([{"a": 1}], None)
    assert nd.integrated_results(client, "M&M") == ([{"b": 2}], None)
    assert calls == [
        ("corporates-financial-results", {"index": "equities", "symbol": "M&M", "period": "Annual"}),
        ("integrated-filing-results", {"index": "equities", "symbol": "M&M",
                                       "type": "Integrated Filing- Financials", "page": 1, "size": 100})]
