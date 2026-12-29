"""PR-024 — an independent challenge to every BUY, shadow only. Invariant tests.

Code decides which objection counts, from the evidence the dive itself read, in
the product's own section formats. What it would cost an idea is recorded and
never used. Every expected figure is worked out by hand in the comments.
"""
from __future__ import annotations

import inspect
import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from backend.shared.schemas.audit import AuditOutcome
from backend.shared.schemas.discovery import DeepDiveResult
from core.audit import ideas as I
from core.config import settings
from core.discovery import challenge as C
from core.schemas.pipeline import DecisionGate, FinalReport
from services.data.context.bundle_builder import SectorDataBundle
from services.data.fetchers.nse_announcements import format_nse_context
from services.data.fetchers.nse_market import format_nse_market_context

SAT = date(2027, 1, 2)

NEWS = ("\n--- Search: ABC Limited results ---\n"
        "• [Date: 2026-12-20] ABC Q2: receivables up 48.2% to Rs 1,204 Cr, revenue up 12%")
FUNDAMENTALS = "=== Fundamentals: ABC ===\nRevenue (quarterly): 2026-09-30: ₹3310.5Cr\nP/E: 41.7"
NSE = {"announcements": [{"desc": "Auditors resigned citing delayed information",
                          "an_dt": "14-Nov-2026"}], "board_meetings": [], "actions": []}
VALUATION = ("=== Self-Derived Valuation Data: ABC ===\n"
             "RSI(14): 81.3 (overbought>70) | MACD: 1.2\n\n"
             "=== Fundamental Ratios ===\nTrailing P/E: 41.7 | EV/EBITDA: 29.6\n"
             "EPS (TTM): 24.55 | EPS (Fwd): 26.1\n"
             "EPS-implied price at P/E 20: 491.00 | P/E 25: 613.75 | P/E 30: 736.50\n"
             "Market Cap: 8123 Cr\n\n"
             "=== Peer Valuation (yfinance, no analyst input) ===\n"
             "  XYZ: Price=1502.3 | P/E=22.4 | P/B=3.15\nPeer median P/E: 22.4\n"
             "Fair value at peer-median P/E (22.4) = 549.92\n\n"
             "Seasonality: Current month avg return: -3.41%")
MARKET = {"fetched_at": "2027-01-02", "bulk_deal_net_sellers": ["ABC"], "fii_net_cr": -4321.0,
          "bulk_deals_by_ticker": {"ABC": {"net_qty": -650000, "side": "SELL"}}}


@pytest.fixture(autouse=True)
def _floor(monkeypatch):
    monkeypatch.setattr(settings, "DISCOVERY_MIN_CONVICTION", 0.55)


def _bundle(**sections):
    flows = "\n\n".join(format_nse_market_context(MARKET, focus=focus, ticker="ABC")
                        for focus in ("bulk_deals", "fii_dii"))
    return SectorDataBundle(sections={
        "company_news": NEWS, "macro_context": "Crude oil at 91.4 dollars a barrel",
        "fundamentals": f"{FUNDAMENTALS}\n\n{format_nse_context(NSE, agent_type='fundamentals')}",
        "technicals": "Beta 1.62 against the Nifty Midcap index", "flows_sentiment": flows,
        "peers_valuation": VALUATION, **sections})


def _report(summary="Revenue grew 12% and orders are strong.", thesis="A steady compounder."):
    return FinalReport(
        ticker="ABC", company_name="ABC Limited", final_score=0.62, verdict="BUY",
        weighted_agent_scores={}, investment_thesis=thesis, top_risks=["Input costs"],
        agent_outputs={"fundamentals": {"summary": summary, "key_risks": ["Slower exports"]}})


def _brief(report=None, **sections):
    return C.brief_of(_bundle(**sections), report or _report())


def _dive(symbol="ABC", conviction=0.62, verdict="BUY", model_verdict="BUY",
          data_gate="actionable", on=SAT, analysed=""):
    return DeepDiveResult(
        symbol=symbol, sector="generic", graph="generic", conviction=conviction,
        verdict=verdict, model_verdict=model_verdict, thesis="t", entry_low=97.0,
        entry_high=102.0, invalidation_level=80.0, close=100.0, composite=0.5,
        dive_date=on.isoformat(), data_gate=data_gate, model="m", analysed_symbol=analysed)


def _objection(quote, figure="", severity="high"):
    return {"objection": "o", "quote": quote, "figure": figure, "severity": severity}


RECEIVABLES = _objection("receivables up 48.2% to Rs 1,204 Cr", "48.2%")


def _says(*objections):
    return lambda system, user: (json.dumps({"objections": list(objections)}), "m",
                                 {"in": 6000, "out": 200})


def _run(tmp_path, *objections, dives=None, briefs=None, on=SAT, **kw):
    dives = [_dive()] if dives is None else dives
    briefs = {d.symbol: _brief() for d in dives} if briefs is None else briefs
    kw.setdefault("call", _says(*objections))
    return C.challenge_buys(dives, briefs, on=on, base_dir=str(tmp_path), **kw)


# ---------------------------------------------------------------------------
# The rule: what counts
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("quote, figure, result, section", [
    # A reported number the first pass never mentions.
    ("receivables up 48.2% to Rs 1,204 Cr", "48.2%", "counts", "company_news"),
    ("Receivables  UP 48.2%", "48.2", "counts", "company_news"),          # case and spaces
    ("receivables up 48.2% to Rs 1,204 Cr", 1204, "counts", "company_news"),   # a JSON number
    ("EV/EBITDA: 29.6", "29.6", "counts", "peers_valuation"),
    ("bulk deal activity — net sell 650,000 shares", "650000", "counts", "flows_sentiment"),
    # No quote, one too short to mean anything, one the evidence does not hold.
    ("", "48.2", "no_evidence", ""),
    ("up 48.2%", "48.2", "no_evidence", ""),
    ("receivables up 61% to Rs 1,900 Cr", "61", "no_evidence", ""),
    # Real quotes that are not the company's reported facts.
    ("Beta 1.62 against the Nifty", "1.62", "not_hard", ""),
    ("Crude oil at 91.4 dollars", "91.4", "not_hard", ""),
    ("RSI(14): 81.3 (overbought>70)", "81.3", "not_hard", ""),            # in the valuation section
    ("Current month avg return: -3.41%", "3.41", "not_hard", ""),
    ("FII net: -4,321.00 Cr", "4321", "not_hard", ""),
    # Not reported by the company: a price worked out from its EPS, a peer's figures, and
    # the fair value worked out from the peers.
    ("EPS-implied price at P/E 20: 491.00", "491", "not_hard", ""),
    ("XYZ: Price=1502.3 | P/E=22.4", "1502.3", "not_hard", ""),
    ("Peer median P/E: 22.4", "22.4", "not_hard", ""),
    ("Fair value at peer-median P/E (22.4) = 549.92", "549.92", "not_hard", ""),
    ("EPS (TTM): 24.55 | EPS (Fwd): 26.1", "24.55", "counts", "peers_valuation"),
    ("Market Cap: 8123 Cr", "8123", "counts", "peers_valuation"),         # below the EPS-implied line
    # A fact with no number of its own, a number not in the quote, a date for a number.
    ("receivables up 48.2% to Rs 1,204 Cr", "", "not_hard", "company_news"),
    ("receivables up 48.2% to Rs 1,204 Cr", "12", "not_hard", "company_news"),
    ("[Date: 2026-12-20] ABC Q2: receivables", "2026", "not_hard", "company_news"),
    # The first pass wrote "Revenue grew 12%".
    ("revenue up 12%", "12%", "used", "company_news"),
])
def test_which_objection_counts(quote, figure, result, section):
    found = C.check(_objection(quote, figure), _brief())
    assert (found["result"], found["section"]) == (result, section)


def test_a_filing_needs_no_number_but_must_be_new_to_the_first_pass():
    """The filing's words of 5+ letters: auditors, resigned, citing, delayed,
    information. A first pass naming 3 of the 5 has used it; one naming 2 has not."""
    quote = _objection("Auditors resigned citing delayed information")
    assert C.check(quote, _brief())["section"] == "filing"
    assert C.check(quote, _brief())["result"] == "counts"
    two = _brief(_report("The auditors resigned in November."))
    three = _brief(_report("The auditors resigned over delayed papers."))
    assert (C.check(quote, two)["result"], C.check(quote, three)["result"]) == ("counts", "used")


def test_the_filings_heading_is_not_a_filing():
    text = next(ln for ln in _bundle().sections["fundamentals"].splitlines()
                if ln.startswith("[NSE ANNOUNCEMENTS"))
    assert C.check(_objection(text), _brief())["result"] == "not_hard"


def test_a_filings_date_alone_says_nothing():
    assert C.check(_objection("[14-Nov-2026]", "14"), _brief())["result"] == "not_hard"


@pytest.mark.parametrize("written, result", [
    ("Receivables rose 48%", "used"),            # 48.2 at no decimals is 48
    ("Receivables rose 48.20%", "used"),
    ("Receivables rose 49%", "counts"),
    ("Receivables rose sharply in Q2 FY48", "counts"),      # a fiscal year is not the number
])
def test_a_used_figure_is_compared_at_the_decimals_written(written, result):
    assert C.check(RECEIVABLES, _brief(_report(written)))["result"] == result


@pytest.mark.parametrize("field", ["thesis", "risk", "positive", "peers", "bear", "discount",
                                   "catalysts", "conflicts"])
def test_everything_the_first_pass_wrote_is_read(field):
    report = _report()
    said = "receivables at 48.2%"
    on_report = {"thesis": ("investment_thesis", said), "discount": ("discount_reason", said),
                 "catalysts": ("recovery_catalysts", [said]),
                 "conflicts": ("conflicts_resolved", [said])}
    if field in on_report:
        setattr(report, *on_report[field])
    else:
        name = {"risk": "key_risks", "positive": "key_positives", "peers": "ticker_vs_peers",
                "bear": "bear_case_if"}[field]
        report.agent_outputs["other"] = {name: [said] if name.startswith("key") else said}
    assert C.check(RECEIVABLES, _brief(report))["result"] == "used"


def test_a_quote_cut_from_the_prompt_is_no_evidence(monkeypatch):
    """The bundle's cap can cut the last sections: the model never read them."""
    monkeypatch.setattr(settings, "UNIFIED_BUNDLE_MAX_CHARS", 200)
    brief = _brief()
    assert "EV/EBITDA" not in brief["evidence"]
    assert C.check(_objection("EV/EBITDA: 29.6", "29.6"), brief)["result"] == "no_evidence"


@pytest.mark.parametrize("text, found", [
    ("Q2 FY27 revenue -4.5% to Rs 1,204 Cr", ["4.5", "1204"]),
    ("on 14 Nov 2026, 2026-11-14, Nov 14, 2026 and 14/11/2026", []),
    ("In 2025 it sold 2,025 units for ₹2025 Cr", ["2025", "2025"]),
    ("9M FY2026-27, H1 and Sep 2026", []),
    ("MA200 and K10 with 12.5-14% growth", ["12.5", "14"]),
    ("sales in May 48% higher", ["48"]),
    ("margin 14 per cent, declined 48 bps, Rs1,204 Cr", ["14", "48", "1204"]),
])
def test_what_is_a_figure(text, found):
    assert C.figures(text) == [Decimal(f) for f in found]


def test_the_headings_the_rule_reads_are_the_ones_the_sources_write():
    from core.intelligence.algorithms.indicators import fetcher
    from services.data.fetchers import nse_announcements, nse_market
    written = inspect.getsource(fetcher.get_valuation_result)
    assert all(h in written for h in (C.RATIOS_HEAD, C.IMPLIED_HEAD, C.PEERS_HEAD,
                                      C.SEASONS_HEAD))
    assert all(h in inspect.getsource(nse_announcements.format_nse_context)
               for h in C.FILING_HEADS)
    assert C.BULK_HEAD in inspect.getsource(nse_market.format_nse_market_context)


# ---------------------------------------------------------------------------
# The effect and the record
# ---------------------------------------------------------------------------

def test_the_cards_example_is_recorded_and_changes_nothing(tmp_path):
    """0.62 less 0.10 is 0.52, under the shelf's 0.55."""
    dive = _dive()
    before = dive.model_dump()
    out = _run(tmp_path, RECEIVABLES, dives=[dive])
    assert (out["asked"], out["answered"], out["challenged"], out["failed"]) == (1, 1, 1, 0)
    row, = C.load(str(tmp_path))
    assert (row["ref"], row["dive_ref"]) == ("challenge:2027-01-02|ABC", "dive:2027-01-02|ABC")
    assert (row["conviction"], row["challenged_conviction"]) == (0.62, 0.52)
    assert (row["challenged"], row["still_shelved"]) == (True, False)
    assert row["objections"][0]["result"] == "counts" and row["objections"][0]["figure"] == "48.2"
    assert row["tokens"] == {"in": 6000, "out": 200} and row["model"] == "m"
    assert "Revenue grew 12%" in row["first_pass"]
    assert dive.model_dump() == before


def test_two_counting_objections_lower_it_once(tmp_path):
    _run(tmp_path, RECEIVABLES, _objection("EV/EBITDA: 29.6", "29.6"))
    row, = C.load(str(tmp_path))
    assert [o["result"] for o in row["objections"]] == ["counts", "counts"]
    assert row["challenged_conviction"] == 0.52


@pytest.mark.parametrize("objections", [
    [], [_objection("the promoter is a fraud", severity="high")], ["no quote at all"]])
def test_nothing_that_counts_leaves_the_conviction(tmp_path, objections):
    _run(tmp_path, *objections)
    row, = C.load(str(tmp_path))
    assert (row["challenged"], row["challenged_conviction"], row["still_shelved"]) == (
        False, 0.62, True)


def test_at_most_three_objections_are_read(tmp_path):
    _run(tmp_path, *[_objection("made up entirely")] * 3, RECEIVABLES)
    row, = C.load(str(tmp_path))
    assert len(row["objections"]) == 3 and row["challenged"] is False


def _boom(system, user):
    raise RuntimeError("provider down")


@pytest.mark.parametrize("call, error", [
    (_boom, "RuntimeError"),
    (lambda s, u: ("not json", "m", {}), "unreadable"),
    (lambda s, u: ("{}", "m", {}), "unreadable"),
    (lambda s, u: ('{"objections": "none"}', "m", {}), "unreadable"),
])
def test_a_failed_call_is_neither_challenged_nor_stood(tmp_path, call, error):
    out = _run(tmp_path, call=call)
    assert (out["asked"], out["answered"], out["failed"]) == (1, 0, 1)
    row, = C.load(str(tmp_path))
    assert row["error"] == error
    assert row["challenged"] is row["challenged_conviction"] is row["still_shelved"] is None
    assert out["to_date"]["challenged_pct"] is None


def test_the_same_dive_twice_is_one_call_and_one_row(tmp_path):
    asked = []

    def call(system, user):
        asked.append(user)
        return _says(RECEIVABLES)(system, user)
    _run(tmp_path, call=call)
    again = _run(tmp_path, call=call)
    assert len(asked) == 1 and again["asked"] == 0 and len(C.load(str(tmp_path))) == 1


def test_the_challenger_reads_the_dives_own_evidence(tmp_path):
    """The prompt is the text the analysis read; a later change to the bundle
    does not reach it."""
    bundle = _bundle()
    read = bundle.to_prompt_text()
    brief = C.brief_of(bundle, _report())
    bundle.sections["company_news"] = "NEWS OF NEXT WEEK"
    prompts = []

    def call(system, user):
        prompts.append(user)
        return "{}", "m", {}
    _run(tmp_path, briefs={"ABC": brief}, call=call)
    assert prompts[0].endswith(f"Evidence:\n{read}") and "NEXT WEEK" not in prompts[0]


def test_no_bundle_gives_no_brief_and_no_call(tmp_path):
    assert C.brief_of(None, _report()) is None
    out = _run(tmp_path, briefs={}, call=lambda s, u: pytest.fail("asked"))
    assert (out["asked"], out["no_evidence"]) == (0, 1)


# ---------------------------------------------------------------------------
# Which dives, how many, how long
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("dive, asked", [
    (_dive(conviction=0.55), 1),
    (_dive(conviction=0.54), 0),
    (_dive(verdict="NEUTRAL"), 0),
    (_dive(model_verdict="NEUTRAL"), 0),
    (_dive(data_gate="degraded"), 1),
    (_dive(data_gate="abstain"), 0),
    (_dive(data_gate=""), 0),
    (_dive(analysed="ABC"), 1),
    (_dive(analysed="XYZ"), 0),             # FIX-033: an analysis of another company
])
def test_only_dives_the_shelf_would_take(tmp_path, dive, asked):
    assert _run(tmp_path, dives=[dive])["asked"] == asked


def test_at_most_twenty_in_any_seven_days_failed_ones_included(tmp_path):
    dives = [_dive(f"S{i:02d}") for i in range(25)]
    out = _run(tmp_path, dives=dives, call=_boom)
    assert (out["asked"], out["skipped_cap"]) == (20, 5)
    # Six days on, the 20 are still inside; on 9 Jan they are outside (2 Jan, 9 Jan].
    for day, asked in ((date(2027, 1, 8), 0), (date(2027, 1, 9), 20)):
        later = [_dive(f"S{i:02d}", on=day) for i in range(25)]
        assert _run(tmp_path, dives=later, on=day)["asked"] == asked


def test_the_draw_does_not_follow_the_runs_order(tmp_path):
    dives = [_dive(f"S{i:02d}") for i in range(25)]
    one, other = tmp_path / "a", tmp_path / "b"
    _run(one, dives=dives)
    _run(other, dives=dives[::-1])
    taken = [r["symbol"] for r in C.load(str(one))]
    assert taken == [r["symbol"] for r in C.load(str(other))]
    assert set(taken) != {d.symbol for d in dives[:20]}


def test_no_challenge_starts_after_the_time_limit(tmp_path):
    """The clock reads 0 at the start and 400 s more at each reading after: the
    one at 400 s starts, the one at 800 s (past 10 minutes) does not."""
    ticks = iter(range(0, 4000, 400))
    out = _run(tmp_path, dives=[_dive(s) for s in ("A", "B", "C")], clock=lambda: next(ticks))
    assert (out["asked"], out["skipped_time"]) == (1, 2)


def test_switched_off_asks_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "enabled", lambda: False)
    out = _run(tmp_path, call=lambda s, u: pytest.fail("asked"))
    assert out["disabled"] is True and C.load(str(tmp_path)) == []


def test_the_summary_says_how_often_the_rule_fired(tmp_path):
    """Four dives: one challenged, two stood, one failed: 1 of 3 answers is 33.3%."""
    answers = iter([_says(RECEIVABLES), _says(), _says(_objection("made up entirely")), _boom])
    out = _run(tmp_path, dives=[_dive(s) for s in "ABCD"],
               call=lambda s, u: next(answers)(s, u))
    assert out["to_date"] == {
        "answered": 3, "failed": 1, "challenged": 1, "challenged_pct": 33.3,
        "objections": {"counts": 1, "no_evidence": 1, "not_hard": 0, "used": 0}}


# ---------------------------------------------------------------------------
# The dive leaves the brief; the cycle asks after everything it does with the dives
# ---------------------------------------------------------------------------

class _Orchestrator:
    """Leaves what a real run leaves: the report and the bundle it read."""

    def __init__(self, bundle):
        self._bundle = bundle

    def analyse(self, symbol, **kw):
        self._last_bundle = self._bundle
        report = _report()
        report.ticker, report.model_verdict = symbol, "BUY"
        report.decision_gate = DecisionGate(status="actionable", run_id="r")
        return report


class _BadBundle(SectorDataBundle):
    def to_prompt_text(self):
        raise RuntimeError("no text")


@pytest.mark.parametrize("bundle, kept", [
    (_bundle(), ["NEWCO"]), (None, []), (_BadBundle(sections={"company_news": NEWS}), [])])
def test_a_dive_leaves_its_brief_and_never_fails_over_it(monkeypatch, tmp_path, bundle, kept):
    import pandas as pd

    from backend.shared.schemas.discovery import DiscoveryCandidate
    from core.discovery import deep_dive as dd
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path / "disc"))
    monkeypatch.setattr(dd, "load_managed_tickers", lambda: [])
    monkeypatch.setattr(dd, "EodStore", lambda: SimpleNamespace(
        load_window=lambda end, sessions: pd.DataFrame()))
    monkeypatch.setattr(dd, "market_classification", lambda s: {"sector": "", "industry": ""})
    monkeypatch.setattr(dd, "instrument_kind", lambda s, listing: dd.COMPANY)
    monkeypatch.setattr(dd, "get_orchestrator", lambda sector: _Orchestrator(bundle))
    briefs: dict = {}
    found = dd.run_deep_dives([DiscoveryCandidate(symbol="NEWCO", close=100.0, composite=0.5)],
                              on=SAT, max_n=1, listing={"NEWCO": {}}, briefs=briefs)
    assert [d.symbol for d in found] == ["NEWCO"] and list(briefs) == kept
    if kept:
        assert briefs["NEWCO"]["evidence"] == bundle.to_prompt_text()
        assert "Revenue grew 12%" in briefs["NEWCO"]["first_pass"]


@pytest.fixture
def cycle(monkeypatch, tmp_path):
    """The real cycle, shelf, memo and dive record in a folder of their own; the
    sources, the screen, the analyst and the other judges are stubs."""
    import core.discovery as disc
    dives = [_dive("ABC"), _dive("XYZ", conviction=0.60), _dive("LOW", conviction=0.40)]
    order: list[str] = []

    def run(name, *, enabled=True, call=None):
        folder = tmp_path / name
        monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(folder))
        monkeypatch.setattr(C, "enabled", lambda: enabled)
        monkeypatch.setattr(C, "_call", call or _says(RECEIVABLES))

        def dived(cands, on, **kw):
            kw["briefs"].update({d.symbol: _brief() for d in dives})
            return [d.model_copy() for d in dives]
        for what, value in {
            "sync_recent": lambda days_back=7: {},
            "refresh_action_list": lambda: {"fresh": True},
            "refresh_bulk_block": lambda weeks=4: {"degraded": False, "deals": []},
            "refresh_insider_trades": lambda on=None: {},
            "refresh_ipo_cache": lambda: {},
            "refresh_listing": lambda end=None: {"as_of": None, "fresh": False, "securities": 0},
            "load_listing": lambda: {d.symbol: {"series": "EQ"} for d in dives},
            "build_ipo_candidates": lambda on: [],
            "autopilot_sales": lambda: {},
            "no_longer_held": lambda sold: set(),
            "run_screen": lambda on=None: SimpleNamespace(
                candidates=[], dark_signals=[], degraded_checks=[], universe_size=0,
                screen_date="2027-01-01", model_dump=lambda: {}),
            "run_deep_dives": dived,
            "judge_bare": lambda dives, evidence, on, redives: {},
            "record_shadow_shelves": lambda **kw: {},
            "run_paper_reviews": lambda on: order.append("paper") or {},
            "measure_second_runs": lambda dives, replays, on: order.append("second") or {},
        }.items():
            monkeypatch.setattr(disc, what, value)
        monkeypatch.setattr("core.delivery.alerts.emit_alerts_broadcast", lambda *a, **k: None)
        result = disc.run_discovery_cycle(on=SAT)
        kept = {p.relative_to(folder).as_posix(): p.read_bytes()
                for p in folder.rglob("*") if p.is_file()}
        return result, kept
    run.order = order
    return run


def _timeless(files: dict) -> dict:
    """Each file less the clock times the stores stamp; the dates stay."""
    return {name: re.sub(rb"T\d\d:\d\d:\d\d[^\"]*", b"", body) for name, body in files.items()}


def test_the_shelf_the_memo_and_the_dive_record_do_not_know_of_the_challenge(cycle):
    """ABC and XYZ are challenged and would leave the shelf (0.52 and 0.50 are
    under 0.55); both stay, at their own convictions."""
    on, with_it = cycle("on")
    off, without = cycle("off", enabled=False)
    assert (on["challenge"]["asked"], on["challenge"]["challenged"]) == (2, 2)
    assert off["challenge"]["disabled"] is True
    assert set(with_it) - set(without) == {"challenges.jsonl"}
    with_it.pop("challenges.jsonl")
    assert _timeless(with_it) == _timeless(without)
    assert any(name.startswith("dives") for name in with_it)
    assert sorted(on["shelf"]["added"]) == ["ABC", "XYZ"] == sorted(off["shelf"]["added"])
    assert on["errors"] == off["errors"]


def test_the_cycle_challenges_after_the_paper_reviews_and_before_the_repeats(cycle):
    def call(system, user):
        cycle.order.append("challenge")
        return _says()(system, user)
    cycle("run", call=call)
    assert cycle.order == ["paper", "challenge", "challenge", "second"]


def test_a_challenge_that_breaks_costs_only_itself(cycle, monkeypatch):
    import core.discovery as disc

    def broken(*a, **k):
        raise RuntimeError("boom")
    monkeypatch.setattr(disc, "challenge_buys", broken)
    result, _ = cycle("run")
    assert result["challenge"] == {"error": "boom"} and cycle.order == ["paper", "second"]
    assert sorted(result["shelf"]["added"]) == ["ABC", "XYZ"]
    assert not [e for e in result["errors"] if "boom" in e]


# ---------------------------------------------------------------------------
# The grades: did the challenged ideas do worse?
# ---------------------------------------------------------------------------

def _graded(name, n, excess, *, challenged, on="2027-02-16", h=30, no_answer=False):
    """n dives graded at `excess`, each with its challenge."""
    rows, challenges = [], []
    for i in range(n):
        ref = f"dive:2027-01-02|{name}{i}"
        rows.append(AuditOutcome(
            ref=ref, lane="dive", user_id="u", symbol=f"{name}{i}", verdict="BUY", triggers=[],
            issued_on="2027-01-02", horizon_td=h, graded_on=on, entry_close=100.0,
            exit_close=100.0, return_pct=excess, bench_entry=1000.0, bench_exit=1000.0,
            bench_pct=0.0, excess_pct=excess, correct=None, graded_at=f"{on}T18:20:00+00:00",
            conviction=0.62, graph="generic"))
        challenges.append({
            "dive_ref": ref, "conviction": 0.62, "challenged": None if no_answer else challenged,
            "challenged_conviction": None if no_answer else 0.52 if challenged else 0.62})
    return rows, challenges


def _table(*parts, horizons=(30,)):
    return I.challenge_table([r for rows, _ in parts for r in rows],
                             [c for _, found in parts for c in found], horizons)


def test_the_two_sides_and_what_is_on_neither():
    """Challenged mean 1.00, stood mean 4.00: 3.00 points under."""
    old, _ = _graded("O", 5, 50.0, challenged=False)          # dived before the challenge existed
    table = _table(_graded("C", 2, 1.0, challenged=True), _graded("S", 3, 4.0, challenged=False),
                   _graded("N", 4, 50.0, challenged=True, no_answer=True), (old, []))
    at = table["horizons"]["30"]
    assert (at["challenged"]["n"], at["stood"]["n"], at["no_answer"]) == (2, 3, 4)
    assert (at["challenged"]["mean_excess_pct"], at["stood"]["mean_excess_pct"]) == (1.0, 4.0)
    assert at["under_points"] == 3.0 and at["challenged"]["stocks"] == 2
    assert (at["challenged"]["mean_conviction"],
            at["challenged"]["mean_challenged_conviction"]) == (0.62, 0.52)
    assert at["stood"]["mean_challenged_conviction"] == 0.62


@pytest.mark.parametrize("challenged, stood, under, answer", [
    (29, 40, 5.0, I.TOO_FEW), (40, 29, 5.0, I.TOO_FEW),
    (30, 30, 2.0, "did worse"), (30, 30, 1.99, "recording goes on"),
    (99, 40, 1.99, "recording goes on"), (100, 40, 1.99, "no difference"),
    (100, 29, 1.99, I.TOO_FEW), (100, 40, -3.0, "no difference"),
])
def test_the_rule_written_before_any_answer(challenged, stood, under, answer):
    table = _table(_graded("C", challenged, 5.0 - under, challenged=True),
                   _graded("S", stood, 5.0, challenged=False))
    assert table["reading"]["answer"] == answer
    if answer != I.TOO_FEW:
        assert table["reading"]["under_points"] == under


def test_later_grades_move_the_table_and_never_the_answer():
    """On 16 Feb both sides hold 30, 3.00 points apart: did worse. The 70 of 23
    Feb bring the challenged to 100 with a mean above the rest."""
    first = [_graded("C", 30, 1.0, challenged=True), _graded("S", 30, 4.0, challenged=False)]
    table = _table(_graded("D", 70, 20.0, challenged=True, on="2027-02-23"), *first)
    assert (table["reading"]["answer"], table["reading"]["on"]) == ("did worse", "2027-02-16")
    assert table["horizons"]["30"]["under_points"] < 0


def test_the_second_look_can_find_what_the_first_did_not():
    """30 at 4.00 against 4.00, then 70 more at -1.00: (30*4 - 70)/100 = 0.50,
    which is 3.50 under. Only two looks are ever taken."""
    table = _table(_graded("C", 30, 4.0, challenged=True), _graded("S", 30, 4.0, challenged=False),
                   _graded("D", 70, -1.0, challenged=True, on="2027-02-23"),
                   _graded("E", 50, -90.0, challenged=True, on="2027-03-02"))
    reading = table["reading"]
    assert [(k["on"], k["challenged"], k["under_points"]) for k in reading["looks"]] == [
        ("2027-02-16", 30, 0.0), ("2027-02-23", 100, 3.5)]
    assert (reading["answer"], reading["on"]) == ("did worse", "2027-02-23")


def test_only_thirty_sessions_judge_and_a_dive_counts_once():
    sixty = [_graded("C", 30, 1.0, challenged=True, h=60),
             _graded("S", 30, 4.0, challenged=False, h=60)]
    assert _table(*sixty, horizons=(30, 60))["reading"]["answer"] == I.TOO_FEW
    half = [_graded("C", 29, 1.0, challenged=True), _graded("S", 30, 4.0, challenged=False)]
    assert _table(*half, *half)["reading"]["answer"] == I.TOO_FEW


def _report_line(tmp_path, monkeypatch, *parts):
    from core.audit.report import _ideas, render_section
    monkeypatch.setattr(settings, "DISCOVERY_DATA_DIR", str(tmp_path))
    (tmp_path / "challenges.jsonl").write_text("".join(
        json.dumps({**c, "ref": f"challenge:{i}", "dive_date": "2027-01-02"}) + "\n"
        for i, c in enumerate(c for _, found in parts for c in found)), encoding="utf-8")
    block = _ideas([r for rows, _ in parts for r in rows])
    text = render_section({"verdict": "UNPROVEN", "total_rows": 0, "min_n": 30, "hit_rate": {},
                           "per_trigger": {}, "ideas": block})
    return next((ln for ln in text.splitlines() if "Challenge to BUY dives" in ln), "")


def test_the_audit_report_shows_both_sides_and_the_rule(tmp_path, monkeypatch):
    line = _report_line(tmp_path, monkeypatch, _graded("C", 30, 1.0, challenged=True),
                        _graded("S", 30, 4.0, challenged=False),
                        _graded("N", 2, 9.0, challenged=True, no_answer=True))
    assert "challenged: +1.00 (n 30, 30 stocks, mean conviction 0.62, lowered to 0.52)" in line
    assert "stood: +4.00 (n 30, 30 stocks, mean conviction 0.62)" in line
    assert "2 more had no answer" in line
    assert "Read on 16 Feb 2027: did worse (+3.00 points under the rest)." in line


def test_the_report_says_when_there_is_nothing_to_compare(tmp_path, monkeypatch):
    assert "too few to judge" in _report_line(
        tmp_path, monkeypatch, _graded("C", 3, 1.0, challenged=True),
        _graded("S", 3, 4.0, challenged=False))
    assert "none graded yet" in _report_line(tmp_path, monkeypatch)


def test_an_unreadable_record_costs_the_line_not_the_report(tmp_path, monkeypatch):
    from core.audit.report import _ideas

    def broken(base_dir=None):
        raise OSError("disk")
    monkeypatch.setattr(C, "load", broken)
    block = _ideas(_graded("C", 1, 1.0, challenged=True)[0])
    assert "challenge" not in block and block["horizons"]["30"]["buy_dives"]["n"] == 1


def test_the_shipped_settings():
    config = yaml.safe_load((Path(__file__).resolve().parents[2] / "config.yaml").read_text(
        encoding="utf-8"))["discovery"]
    assert (config["challenge_enabled"], config["challenge_max_per_week"],
            config["challenge_max_minutes"]) == (True, 20, 10)
