"""FRESH-1 part B — a stock only a guest book holds is reviewed in stores of its own.

The daily review, the forecast and the re-forecast run for real, with only the
model, the prices, the news and the market reading fixed. Each test runs in an
empty folder of its own (tests/hermetic.py) laid out as production is, so
"nothing of the main book's changed" is read from the disk: every file under
that folder, path and bytes, before and after. What a guest's run may write is
named by hand: the files under data/guest/.

Why it matters: the main book's later reviews load the sector and market
lessons, its exits read a stock's forecasts and feedback, and its top-ups read
the newest analysis in the score history. A guest's review of a stock the main
book does not hold must leave all of them as they were.
"""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.config import settings
from core.intelligence.regime import state as regime_state
from core.intelligence.rl.stores.prediction_store import PredictionStore
from core.schemas.feedback import (
    FeedbackAgentOutput, LearningLedger, RawLesson, RegimeSnapshot, RevisedContext,
    SeasonalContext, SeasonalPattern)
from core.schemas.pipeline import FinalReport, WeightedAgentScore
from services.data.stores.score_store import ScoreStore
from tests.unit.intelligence.rl import test_paper_lane_isolation as pl

TICKER, SECTOR, DAY = pl.TICKER, pl.SECTOR, pl.REVIEW_DATE        # PAPERCO, pharma, today
DAY_STR = DAY.isoformat()
MAIN, GUEST = Path("data/predictions"), Path("data/guest/predictions")
MAIN_SCORES, GUEST_SCORES = Path("data/scores.db"), Path("data/guest/scores.db")
CYCLE = f"{TICKER}_{DAY:%Y-%m}"
OWN = f"{SECTOR}/{TICKER}"

# What one review with everything on writes, relative to its predictions root.
REVIEW_FILES = {
    f"{OWN}/{CYCLE}_daily_feedback_log.json", f"{OWN}/{TICKER}_agent_weight_memory.json",
    f"{OWN}/{TICKER}_learning_ledger.json", f"{OWN}/thesis_calls.jsonl",
    f"{SECTOR}/_shared_ledger.json", f"{SECTOR}/_seasonal_validation.json",
    "_market_ledger.json",
}


def _files(root: str | Path = ".") -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in Path(root).rglob("*") if p.is_file()}


def _outside_the_lane(files: dict[str, bytes]) -> dict[str, bytes]:
    """Everything but the guest's own files and data/telemetry.db, the log and
    call counts every run of the app adds to (no decision reads it)."""
    return {k: v for k, v in files.items()
            if not k.startswith(("data/guest/", "data/telemetry.db"))}


def _score_rows(path: Path) -> list[str]:
    return [r["verdict"] for r in ScoreStore(str(path)).get_records(TICKER)]


def _score_row(verdict: str = "BUY") -> FinalReport:
    return FinalReport(ticker=TICKER, company_name=TICKER, final_score=0.7, verdict=verdict,
                       model_verdict=verdict,
                       weighted_agent_scores={"risk": WeightedAgentScore(
                           raw=0.5, weight=1.0, weighted=0.5)})


def _record_score(verdict: str = "BUY") -> FinalReport:
    """One score-history row, written by the orchestrator's own writer."""
    from backend.shared.pipeline.base_orchestrator import BaseSectorOrchestrator
    report = _score_row(verdict)
    BaseSectorOrchestrator._record_score_history(SimpleNamespace(SECTOR_NAME=SECTOR), report)
    return report


def _envelope(root: Path) -> None:
    PredictionStore(TICKER, sector=SECTOR, base_dir=str(root)).save_envelope(pl._make_envelope())


PATTERN = SeasonalPattern(id="P1", name="P1", evidence="e", months=[DAY.month],
                          direction_bias="up", confidence=0.6, agents_affected={"risk": 0.05},
                          narrative="n")
LESSON = RawLesson(category="macro", pattern="fresh1-pattern", observation="obs", rule="rule",
                   confidence=0.8, scope="market_wide")


@pytest.fixture
def review(monkeypatch):
    """The review module with its outside world fixed and everything that
    writes left on: a wrong BUY (100.0 against 98.0), a lesson for the whole
    market, the thesis review, the dossier, the month-end check and the
    re-analysis's score row."""
    import core.intelligence.rl.workflows.daily_review as dr
    import core.intelligence.rl.workflows.month_end_validation as mev
    from core.intelligence.rl.agents.dossier_curator import DossierCurator
    from core.intelligence.rl.agents.feedback_agent import FeedbackAgent
    from core.intelligence.rl.agents.thesis_reviewer import ThesisReviewer
    pl._patch_common(dr, monkeypatch)
    for name, value in {"RL_DOSSIER_ENABLED": True, "RL_REFORECAST_ENABLED": False,
                        "RL_REGIME_STICKY_ENABLED": True, "RL_REGIME_CALM_DAYS": 3,
                        "RL_LEARNING_MODE": "adapt", "DECISION_GATE_MODE": "record"}.items():
        monkeypatch.setattr(settings, name, value)
    dr.miss = "direction_flip"
    monkeypatch.setattr(FeedbackAgent, "run", lambda self, fb_input, ledger: FeedbackAgentOutput(
        primary_miss_agent="risk", miss_type=dr.miss, new_lessons=[LESSON],
        revised_context=RevisedContext(headline="Test.", horizon_confidence_adjustment=0.0)))
    monkeypatch.setattr(ThesisReviewer, "should_review", lambda self, *a, **k: True)
    monkeypatch.setattr(ThesisReviewer, "_call_llm", lambda self, prompt: json.dumps(
        {"thesis_intact": True, "horizon_confidence_multiplier": 0.9}))
    monkeypatch.setattr(DossierCurator, "_call_llm", lambda self, system, user: "{}")
    monkeypatch.setattr(mev, "_is_last_trading_day_of_month", lambda d: True)
    monkeypatch.setattr(dr.SeasonalCalendar, "get_context", lambda self, d, ledger=None:
                        SeasonalContext(target_date=d, is_seasonal_period=True,
                                        active_pattern_ids=["P1"]))
    monkeypatch.setattr(dr.SeasonalCalendar, "active_patterns_on", lambda self, d: [PATTERN])

    def rerun(*a, **k):
        _record_score()
        return {"risk": 0.5, "fundamentals": 0.5}
    monkeypatch.setattr(dr, "_run_todays_agent_scores", rerun)
    return dr


# ---------------------------------------------------------------------------
# The daily review
# ---------------------------------------------------------------------------

def test_a_guest_review_leaves_every_file_of_the_main_books_as_it_was(review):
    """The main book reviews the stock first (the control: it writes every
    file named above, and a score row). The guest's review of the same stock
    and day then writes the same files under data/guest/, and nothing else on
    the disk is created, changed or removed."""
    _envelope(MAIN)
    main = review.run_daily_review(TICKER, DAY, sector=SECTOR)
    assert main["status"] == "completed"
    assert REVIEW_FILES <= set(_files(MAIN)) and _score_rows(MAIN_SCORES) == ["BUY"]
    market = json.loads((MAIN / "_market_ledger.json").read_text(encoding="utf-8"))
    assert [x["pattern"] for x in market["lessons"]] == ["fresh1-pattern"]

    _envelope(GUEST)
    before = _outside_the_lane(_files())
    guest = review.run_daily_review(TICKER, DAY, sector=SECTOR, guest=True)

    assert guest["status"] == "completed" and guest["paper"] is False
    assert _outside_the_lane(_files()) == before
    assert REVIEW_FILES <= set(_files(GUEST)) and _score_rows(GUEST_SCORES) == ["BUY"]
    assert set(_files(GUEST)) == set(_files(MAIN)) - {"_regime_state.json"}


def test_a_guest_review_learns_from_the_guests_own_records(review):
    """Two lessons taught by the same miss twice count two occurrences in the
    guest's ledger; the main book's, reviewed once, still counts one. A guest
    reading main's ledger would show two there, or three here."""
    for root in (MAIN, GUEST):
        _envelope(root)
    review.run_daily_review(TICKER, DAY, sector=SECTOR)
    for _ in range(2):
        review.run_daily_review(TICKER, DAY, sector=SECTOR, guest=True)

    def seen(root):
        ledger = PredictionStore(TICKER, sector=SECTOR, base_dir=str(root)).load_learning_ledger()
        return [x.occurrences for x in ledger.lessons if x.pattern == "fresh1-pattern"]
    assert (seen(MAIN), seen(GUEST)) == ([1], [2])


def test_a_guest_review_needs_the_guests_own_forecast(review):
    """The main book's envelope for the stock is not the guest's."""
    _envelope(MAIN)
    before = _files(MAIN)
    out = review.run_daily_review(TICKER, DAY, sector=SECTOR, guest=True)
    assert out["status"] == "no_envelope" and _files(MAIN) == before


@pytest.mark.parametrize("lane, level", [({"guest": True}, logging.INFO), ({}, logging.ERROR),
                                         ({"paper": True}, logging.ERROR)])
def test_only_a_guests_missing_forecast_is_no_error(review, caplog, lane, level):
    """FIX-072: a guest book forecasts a new stock after its first review, so
    there is none to read yet; the main book and the paper lane should have
    had one."""
    caplog.set_level(logging.INFO, logger=review.__name__)
    out = review.run_daily_review(TICKER, DAY, sector=SECTOR, **lane)
    assert out["status"] == "no_envelope"
    said = [r for r in caplog.records if "No prediction envelope" in r.getMessage()]
    assert [r.levelno for r in said] == [level]


def test_a_review_is_a_guests_or_the_paper_lanes_never_both(review):
    before = _outside_the_lane(_files())
    with pytest.raises(ValueError, match="paper"):
        review.run_daily_review(TICKER, DAY, sector=SECTOR, paper=True, guest=True)
    assert _outside_the_lane(_files()) == before and not Path("data/guest").exists()


def test_the_gate_names_a_guests_review_as_its_own(review, monkeypatch):
    """An abstained forecast row, enforced: the review stops, and its record
    says whose it was."""
    named = []
    monkeypatch.setattr(settings, "DECISION_GATE_MODE", "enforce")
    monkeypatch.setattr(review.dg, "record_gate_decision",
                        lambda **kw: named.append(kw["consumer"]) or {"enforced": True})
    for root in (MAIN, GUEST):
        _envelope(root)
    review.run_daily_review(TICKER, DAY, sector=SECTOR)
    review.run_daily_review(TICKER, DAY, sector=SECTOR, guest=True)
    assert named == ["daily_review", "guest_review"]


def test_a_guest_review_is_not_in_the_index_of_blind_calls(review, monkeypatch):
    """Whether news was there for a call, by stock and day, says which of the
    main book's calls were made blind: a guest's review adds no line to it."""
    from core.audit import evidence
    kept = []
    monkeypatch.setattr(evidence, "record_news_availability", lambda *a, **k: kept.append(a[0]))
    for root in (MAIN, GUEST):
        _envelope(root)
    review.run_daily_review(TICKER, DAY, sector=SECTOR, guest=True)
    assert kept == []
    review.run_daily_review(TICKER, DAY, sector=SECTOR)
    assert kept == [TICKER]


# ---------------------------------------------------------------------------
# The market label: what main's reviews used that day, and never a write
# ---------------------------------------------------------------------------

def _label(root: Path) -> tuple[str, str]:
    log = PredictionStore(TICKER, sector=SECTOR, base_dir=str(root)).load_feedback_log(CYCLE)
    return log.entries[-1].regime_label, log.entries[-1].regime_unavailable


VIX = "India VIX did not answer"
# (the day's raw reading, the sticky label before it) -> what a review of the day records.
DAYS = {
    # A calm reading one day after RISK_OFF was entered: RISK_OFF holds.
    "established": (RegimeSnapshot(), ("RISK_OFF", -1), ("RISK_OFF", "")),
    # Not established: main's reviews keep the sticky label and say why.
    "unavailable": (RegimeSnapshot(unavailable=VIX), ("RISK_OFF", -1), ("RISK_OFF", VIX)),
    # Older than the state's last update: the day's own reading.
    "older": (RegimeSnapshot(), ("RISK_OFF", +1), ("NORMAL", "")),
    "older, unavailable": (RegimeSnapshot(unavailable=VIX), ("RISK_OFF", +1), ("NORMAL", VIX)),
}


@pytest.mark.parametrize("case", list(DAYS))
def test_a_guest_takes_the_label_the_main_books_reviews_took(review, monkeypatch, case):
    """Main's review runs first, as it does in production; the guest's entry
    for the day then says the same label and the same reason, and the market's
    state file is not touched. The guest's own reading is MACRO_CRISIS, so a
    guest that read the market itself would say that."""
    snap, (label, offset), want = DAYS[case]
    monkeypatch.setattr(regime_state, "_today_ist", lambda: (DAY + timedelta(days=5)).isoformat())
    regime_state.update_sticky_regime(label, (DAY + timedelta(days=offset)).isoformat())
    for root in (MAIN, GUEST):
        _envelope(root)
    monkeypatch.setattr(review.RegimeDetector, "detect", lambda self, d, s: snap)
    review.run_daily_review(TICKER, DAY, sector=SECTOR)
    assert _label(MAIN) == want
    state = (MAIN / "_regime_state.json").read_bytes()

    if not case.startswith("older"):      # an older day's label is its own reading
        monkeypatch.setattr(review.RegimeDetector, "detect",
                            lambda self, d, s: RegimeSnapshot(regime_label="MACRO_CRISIS"))
    review.run_daily_review(TICKER, DAY, sector=SECTOR, guest=True)
    assert _label(GUEST) == want
    assert (MAIN / "_regime_state.json").read_bytes() == state


def test_a_guest_never_enters_the_market_into_a_crisis(review, monkeypatch):
    """No main review has recorded the day. The guest reads MACRO_CRISIS: its
    own entry says so, the market's state stays yesterday's NORMAL."""
    regime_state.update_sticky_regime("NORMAL", (DAY - timedelta(days=1)).isoformat())
    state = (MAIN / "_regime_state.json").read_bytes()
    monkeypatch.setattr(review.RegimeDetector, "detect",
                        lambda self, d, s: RegimeSnapshot(regime_label="MACRO_CRISIS"))
    _envelope(GUEST)
    review.run_daily_review(TICKER, DAY, sector=SECTOR, guest=True)
    assert _label(GUEST) == ("MACRO_CRISIS", "")
    assert (MAIN / "_regime_state.json").read_bytes() == state


def test_the_label_read_back_for_a_day(monkeypatch):
    """`label_read_on`, the read-only half: None unless the state's last
    update is that day; the sticky layer off means no label to read."""
    read = regime_state.label_read_on
    monkeypatch.setattr(settings, "RL_REGIME_STICKY_ENABLED", True)
    assert read("2026-10-29") is None                                   # no file
    regime_state.update_sticky_regime("RISK_OFF", "2026-10-29")          # fresh, no marker yet
    assert read("2026-10-29") == ("RISK_OFF", "") and read("2026-10-30") is None
    regime_state.record_unavailable_day("2026-10-30", VIX)
    assert read("2026-10-30") == ("RISK_OFF", VIX) and read("2026-10-29") is None
    monkeypatch.setattr(settings, "RL_REGIME_STICKY_ENABLED", False)
    assert read("2026-10-30") is None


# ---------------------------------------------------------------------------
# The forecast and the re-forecast
# ---------------------------------------------------------------------------

class _Orchestrator:
    """Stands in for the sector graph: a neutral report and its score row."""

    def set_aggregator_weights(self, weights, ticker):
        pass

    def analyse(self, ticker, exact_symbol=False):
        return _record_score("NEUTRAL")


@pytest.fixture
def forecast(monkeypatch):
    import core.intelligence.rl.workflows.generate_forecast as gf
    monkeypatch.setattr(settings, "DECISION_GATE_MODE", "record")
    monkeypatch.setattr(gf, "get_orchestrator", lambda sector: _Orchestrator())
    monkeypatch.setattr(gf, "_fetch_actual_close", lambda ticker: 100.0)
    monkeypatch.setattr(gf, "_review_session_close", lambda ticker, d: 98.0)
    monkeypatch.setattr(gf, "_compute_forecast_profile", lambda *a, **k: (None, "NORMAL"))
    monkeypatch.setattr(gf, "_fetch_fno_snapshot", lambda *a, **k: None)
    monkeypatch.setattr(gf, "_closed_by", lambda day, at: False)
    return gf


def _misses(root: Path, factor: str) -> None:
    """A recurring miss with a query template, so hints are made with no model."""
    PredictionStore(TICKER, sector=SECTOR, base_dir=str(root)).save_learning_ledger(
        LearningLedger(ticker=TICKER, sector=SECTOR, last_updated=DAY_STR,
                       miss_counter={factor: 4}))


def test_a_guest_forecast_is_written_in_the_guests_store_alone(forecast):
    _misses(MAIN, "FII_outflow_spike")
    forecast.generate_forecast(TICKER, sector=SECTOR)
    _misses(GUEST, "crude_oil_spot_price")
    before = _outside_the_lane(_files())

    envelope = forecast.generate_forecast(TICKER, sector=SECTOR, guest=True)

    assert _outside_the_lane(_files()) == before
    saved = PredictionStore(TICKER, sector=SECTOR, base_dir=str(GUEST)).load_envelope(CYCLE)
    assert saved is not None and saved.cycle_id == envelope.cycle_id
    hints = json.loads((GUEST / OWN / f"{CYCLE}_prompt_enhancements.json").read_text("utf-8"))
    assert hints["based_on_miss_counter"] == {"crude_oil_spot_price": 4}
    assert (_score_rows(MAIN_SCORES), _score_rows(GUEST_SCORES)) == (["NEUTRAL"], ["NEUTRAL"])


def test_a_guest_reviews_shock_reforecasts_the_guests_envelope_alone(review, forecast, monkeypatch):
    """An external shock on a wrong call re-forecasts. The review calls the
    re-forecast with no word of the guest; it stays in the guest's store."""
    monkeypatch.setattr(settings, "RL_REFORECAST_ENABLED", True)
    for root in (MAIN, GUEST):
        _envelope(root)
    before = _outside_the_lane(_files())
    review.miss = "external_shock"
    out = review.run_daily_review(TICKER, DAY, sector=SECTOR, guest=True)
    assert (out["reforecast_trigger"], out["reforecast_count"]) == ("external_shock", 1)
    assert _outside_the_lane(_files()) == before
    assert len(list((GUEST / OWN / "archived_envelopes").glob("*.json"))) == 1


def test_a_reforecast_asked_for_a_guest_leaves_the_main_books(forecast, monkeypatch):
    monkeypatch.setattr(settings, "RL_REFORECAST_ENABLED", True)
    for root in (MAIN, GUEST):
        _envelope(root)
    before = _outside_the_lane(_files())
    out = forecast.regenerate_envelope(TICKER, SECTOR, "by hand", "manual", review_date=DAY,
                                       guest=True)
    assert out is not None and out.reforecast_count == 1
    assert _outside_the_lane(_files()) == before
    again = forecast.regenerate_envelope(TICKER, SECTOR, "by hand", "manual", review_date=DAY)
    assert again.reforecast_count == 1                # the main book's first, not its second


def test_the_gate_names_a_guests_forecasts_as_its_own(forecast, monkeypatch):
    monkeypatch.setattr(settings, "RL_REFORECAST_ENABLED", True)
    named = []
    monkeypatch.setattr(forecast, "_forecast_gated",
                        lambda report, ticker, consumer, skipped: named.append(consumer) or False)
    for guest in (False, True):
        forecast.generate_forecast(TICKER, sector=SECTOR, guest=guest)
        _envelope(GUEST if guest else MAIN)
        forecast.regenerate_envelope(TICKER, SECTOR, "r", "manual", review_date=DAY, guest=guest)
    assert named == ["forecast", "reforecast", "guest_forecast", "guest_reforecast"]


# ---------------------------------------------------------------------------
# The lane itself
# ---------------------------------------------------------------------------

def _roots() -> tuple[str, str]:
    """Where a store opened with no folder named would read and write."""
    return (PredictionStore(TICKER, sector=SECTOR)._base_dir.as_posix(),
            ScoreStore()._db_path.as_posix())


ON_MAIN = (MAIN.as_posix(), MAIN_SCORES.as_posix())
IN_LANE = (GUEST.as_posix(), GUEST_SCORES.as_posix())


def test_the_lane_moves_the_default_stores_and_ends_with_its_caller():
    from services.data.stores import guest_lane
    seen = []

    @guest_lane.enters_lane
    def inner(*, guest=False):
        seen.append((guest, _roots()))

    @guest_lane.enters_lane
    def outer(fail=False, *, guest=False):
        inner()                                # no flag: it stays in the caller's lane
        if fail:
            raise RuntimeError("stop")

    assert _roots() == ON_MAIN
    outer(guest=True)
    with pytest.raises(RuntimeError):
        outer(fail=True, guest=True)
    outer()
    assert seen == [(True, IN_LANE), (True, IN_LANE), (False, ON_MAIN)]
    assert guest_lane.active() is False and _roots() == ON_MAIN


def test_the_lane_follows_the_async_analysis_to_its_worker_thread():
    """The async path hands its work to `asyncio.to_thread`; another task of
    the same loop, the main book's, is not in the lane."""
    from services.data.stores import guest_lane

    async def guests():
        with guest_lane.guest_lane():
            await asyncio.sleep(0)
            return await asyncio.to_thread(_roots)

    async def both():
        return await asyncio.gather(guests(), asyncio.to_thread(_roots))
    assert asyncio.run(both()) == [IN_LANE, ON_MAIN]


def test_a_folder_named_by_the_caller_wins_in_the_lane(tmp_path):
    from services.data.stores import guest_lane
    with guest_lane.guest_lane():
        assert PredictionStore(TICKER, base_dir=str(tmp_path))._base_dir == tmp_path
        assert ScoreStore(str(tmp_path / "s.db"))._db_path == tmp_path / "s.db"


def test_a_guests_analysis_is_not_put_to_the_search_comparison(monkeypatch):
    """The comparison has one weekly budget an engine; only the main book's
    analyses may spend it."""
    from backend.shared.pipeline import base_orchestrator as bo
    from services.data.fetchers import search_shadow
    from services.data.stores import guest_lane
    queued = []
    monkeypatch.setattr(search_shadow, "submit_shadow", lambda **kw: queued.append(kw["run_id"]))
    monkeypatch.setattr(bo, "scored_nothing", lambda outputs: False)

    def analysis(run_id):
        bo.BaseSectorOrchestrator._shadow_company_search(
            SimpleNamespace(SECTOR_NAME=SECTOR), SimpleNamespace(ticker=TICKER),
            SimpleNamespace(company_search={}, section_status={}), {}, run_id)
    analysis("main")
    with guest_lane.guest_lane():
        analysis("guest")
    assert queued == ["main"]


def test_a_guests_analysis_does_not_speak_for_a_shelf_ideas_own_dive():
    """The log of every analysis's own verdict is read back for a shelf idea
    that kept none, and decides whether the main book may buy it. A guest's
    analysis of the stock on that day, at the same score, neither contradicts
    the dive's verdict nor stands in for one that is missing."""
    from datetime import datetime
    from backend.shared.pipeline.verdict_shadow import log_verdict_shadow
    from backend.shared.schemas.discovery import ShelfIdea
    from core.discovery.shelf import with_model_verdicts
    from core.intelligence.rl.nse_calendar import IST
    from services.data.stores import guest_lane

    def analysis(ticker, verdict):
        log_verdict_shadow(ticker, 0.62, verdict, 0.62, False, sector=SECTOR)

    def read():
        today = datetime.now(IST).date().isoformat()
        ideas = [ShelfIdea(symbol=s, sector=SECTOR, added=today, conviction=0.62, verdict="BUY")
                 for s in ("DIVED", "UNREAD")]
        return [i.model_verdict for i in with_model_verdicts(ideas)]

    analysis("DIVED", "BUY")
    assert read() == ["BUY", ""]
    with guest_lane.guest_lane():
        analysis("DIVED", "NEUTRAL")
        analysis("UNREAD", "BUY")
    assert read() == ["BUY", ""]
    assert len(Path("data/guest/verdict_shadow.jsonl").read_text(encoding="utf-8").splitlines()) == 2
    analysis("DIVED", "NEUTRAL")            # the control: the main book's own second run does count
    assert read() == ["", ""]
