"""PR-024 — an independent challenge to every BUY, shadow only. Invariant tests.

Code decides which objection counts, from the evidence the dive itself read, in
the product's own section formats. What it would cost an idea is recorded and
never used. Every expected figure is worked out by hand in the comments.
"""
from __future__ import annotations

import inspect
import json
from datetime import date
from decimal import Decimal

import pytest

from backend.shared.schemas.discovery import DeepDiveResult
from core.config import settings
from core.discovery import challenge as C
from core.schemas.pipeline import FinalReport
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
             "=== Fundamental Ratios ===\nTrailing P/E: 41.7 | EV/EBITDA: 29.6\n\n"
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
          data_gate="actionable", on=SAT):
    return DeepDiveResult(
        symbol=symbol, sector="generic", graph="generic", conviction=conviction,
        verdict=verdict, model_verdict=model_verdict, thesis="t", entry_low=97.0,
        entry_high=102.0, invalidation_level=80.0, close=100.0, composite=0.5,
        dive_date=on.isoformat(), data_gate=data_gate, model="m")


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


@pytest.mark.parametrize("field", ["thesis", "risk", "positive", "peers", "bear"])
def test_everything_the_first_pass_wrote_is_read(field):
    report = _report()
    said = "receivables at 48.2%"
    if field == "thesis":
        report.investment_thesis = said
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
    assert C.RATIOS_HEAD in written and C.SEASONS_HEAD in written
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
