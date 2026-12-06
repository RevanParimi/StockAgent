"""FIX-052 — a paper run keeps what it writes in the paper tree.

B-142: a paper forecast built its prompt hints ("recurring blindspots") from the
paper lane's lesson ledger and saved them under the LIVE prediction root, over
the live forecast's hints for the same stock; every live review of that stock
then read the paper list into its miss analysis. B-132: a paper review's thesis
review appended its telemetry line to the live tree too.

Independent invariants, not implementation echoes:

- The live tree (PREDICTION_DATA_DIR and its archive) is compared file by file,
  path and bytes, before and after a paper run.
- Where the paper files belong is named by hand: <paper root>/<sector>/<TICKER>/.
- End to end: the hints a paper forecast makes reach the paper review's prompt,
  and the live review of the same stock still reads the live forecast's hints.
- A live forecast and a live review write where they always did.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date

import pytest

from core.config import settings
from core.intelligence.rl.stores.prediction_store import PredictionStore
from core.schemas.feedback import LearningLedger
from services.data.stores import record_archive
from tests.unit.intelligence.rl import test_paper_lane_isolation as pl

TICKER, SECTOR = pl.TICKER, pl.SECTOR          # PAPERCO, pharma
CYCLE = f"{TICKER}_{date.today():%Y-%m}"
HINTS = f"{CYCLE}_prompt_enhancements.json"
LIVE_SENTINEL = "LIVE-HINT: ask how the live forecast's own reviews missed the rupee"
LIVE_HINTS_BYTES = json.dumps({
    "ticker": TICKER, "sector": SECTOR, "cycle_id": CYCLE, "generated_at": "2026-12-01",
    "based_on_miss_counter": {"currency_move": 2},
    "agent_enhancements": {"macro": [LIVE_SENTINEL]},
}, indent=2).encode("utf-8")
PAPER_MISSES = {"crude_oil_spot_price": 4}     # a factor with a query template: no model call
LIVE_MISSES = {"FII_outflow_spike": 3}

_GENERIC_AGENTS = ("business", "fundamentals", "valuation", "technical",
                   "macro", "risk", "management", "earnings")


@pytest.fixture
def roots(tmp_path, monkeypatch):
    """The production layout under tmp: data/predictions (live, and the thesis
    reviewer's fixed relative path, so the test runs from tmp) and
    data/rl/paper/predictions (paper)."""
    live = tmp_path / "data" / "predictions"
    paper = tmp_path / "data" / "rl" / "paper" / "predictions"
    live.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(settings, "PREDICTION_DATA_DIR", str(live))
    monkeypatch.setattr(settings, "PAPER_PREDICTION_DATA_DIR", str(paper))
    return live, paper


def _live_tree(live) -> dict[str, str]:
    """Every file under the live root and its archive: relative path -> sha256."""
    out = {}
    for root in (live, record_archive.archive_dir_for(live)):
        if root.exists():
            for p in root.rglob("*"):
                if p.is_file():
                    out[f"{root.name}:{p.relative_to(root).as_posix()}"] = hashlib.sha256(
                        p.read_bytes()).hexdigest()
    return out


def _seed_live_hints(live):
    folder = live / SECTOR / TICKER
    folder.mkdir(parents=True, exist_ok=True)
    (folder / HINTS).write_bytes(LIVE_HINTS_BYTES)


def _seed_ledger(root, misses):
    PredictionStore(TICKER, sector=SECTOR, base_dir=str(root)).save_learning_ledger(
        LearningLedger(ticker=TICKER, sector=SECTOR,
                       last_updated=date.today().isoformat(), miss_counter=dict(misses)))


class _Orchestrator:
    """Stands in for the sector graph: a neutral report, no research."""

    def set_aggregator_weights(self, weights, ticker):
        pass

    def analyse(self, ticker, exact_symbol=False):
        from core.schemas.pipeline import FinalReport, WeightedAgentScore
        return FinalReport(
            ticker=ticker, company_name=ticker, verdict="NEUTRAL", final_score=0.5,
            weighted_agent_scores={a: WeightedAgentScore(raw=0.5, weight=0.125, weighted=0.0625)
                                   for a in _GENERIC_AGENTS},
            agent_outputs={},
        )


def _patch_forecast(gf, monkeypatch):
    monkeypatch.setattr(gf, "get_orchestrator", lambda sector: _Orchestrator())
    monkeypatch.setattr(gf, "_fetch_actual_close", lambda ticker: 100.0)
    monkeypatch.setattr(gf, "_compute_forecast_profile", lambda *a, **k: (None, "NORMAL"))
    monkeypatch.setattr(gf, "_fetch_fno_snapshot", lambda *a, **k: None)


def _capture_review_context(monkeypatch) -> list[str]:
    """Replace the feedback agent (after pl._patch_common) with one that keeps
    what it was given, as text."""
    from core.intelligence.rl.agents.feedback_agent import FeedbackAgent
    seen: list[str] = []

    def run(self, fb_input, ledger):
        seen.append(json.dumps(fb_input.model_dump(), default=str))
        return pl._fb_output()
    monkeypatch.setattr(FeedbackAgent, "run", run)
    return seen


# ---------------------------------------------------------------------------
# B-142: the forecast's hints
# ---------------------------------------------------------------------------

def test_a_paper_forecast_leaves_the_live_tree_and_keeps_its_hints_in_the_paper_root(
        roots, monkeypatch):
    import core.intelligence.rl.workflows.generate_forecast as gf
    live, paper = roots
    _seed_live_hints(live)
    _seed_ledger(paper, PAPER_MISSES)
    _patch_forecast(gf, monkeypatch)
    before = _live_tree(live)

    envelope = gf.generate_forecast(TICKER, sector=SECTOR, paper=True)

    assert envelope.cycle_id == CYCLE
    # Nothing under the live root or its archive was created, changed or removed.
    assert _live_tree(live) == before
    assert (live / SECTOR / TICKER / HINTS).read_bytes() == LIVE_HINTS_BYTES
    # The paper forecast's hints are in the paper store's folder, from the paper ledger.
    saved = json.loads((paper / SECTOR / TICKER / HINTS).read_text(encoding="utf-8"))
    assert saved["based_on_miss_counter"] == PAPER_MISSES
    assert saved["agent_enhancements"]


def test_a_live_forecast_still_writes_its_hints_in_the_live_root(roots, monkeypatch):
    import core.intelligence.rl.workflows.generate_forecast as gf
    live, paper = roots
    _seed_ledger(live, LIVE_MISSES)
    _patch_forecast(gf, monkeypatch)

    gf.generate_forecast(TICKER, sector=SECTOR)

    saved = json.loads((live / SECTOR / TICKER / HINTS).read_text(encoding="utf-8"))
    assert saved["based_on_miss_counter"] == LIVE_MISSES
    assert saved["agent_enhancements"]
    assert not paper.exists() or not [p for p in paper.rglob("*") if p.is_file()]


def test_the_paper_review_reads_the_paper_hints_and_the_live_review_the_live_ones(
        roots, monkeypatch):
    """The whole path: a paper forecast makes hints; the paper review of the
    stock reads them; the live review of the same stock still reads the hints
    the live forecast wrote."""
    import core.intelligence.rl.workflows.daily_review as dr
    import core.intelligence.rl.workflows.generate_forecast as gf
    live, paper = roots
    _seed_live_hints(live)
    _seed_ledger(paper, PAPER_MISSES)
    _patch_forecast(gf, monkeypatch)
    gf.generate_forecast(TICKER, sector=SECTOR, paper=True)

    paper_file = paper / SECTOR / TICKER / HINTS
    assert paper_file.exists(), "the paper forecast's hints are not in the paper store"
    paper_tips = json.loads(paper_file.read_text(encoding="utf-8"))["agent_enhancements"]
    first_paper_tip = next(iter(paper_tips.values()))[0]
    assert LIVE_SENTINEL not in first_paper_tip

    # A row for today in each store (the forecast's own rows follow the trading calendar).
    PredictionStore(TICKER, sector=SECTOR, base_dir=str(paper)).save_envelope(pl._make_envelope())
    PredictionStore(TICKER, sector=SECTOR, base_dir=str(live)).save_envelope(pl._make_envelope())
    pl._patch_common(dr, monkeypatch)
    monkeypatch.setattr(dr.settings, "RL_REFORECAST_ENABLED", False)
    seen = _capture_review_context(monkeypatch)

    paper_summary = dr.run_daily_review(TICKER, pl.REVIEW_DATE, sector=SECTOR, paper=True)
    live_summary = dr.run_daily_review(TICKER, pl.REVIEW_DATE, sector=SECTOR)

    assert paper_summary["status"] == "completed" and paper_summary["paper"] is True
    assert live_summary["status"] == "completed" and live_summary["paper"] is False
    paper_context, live_context = seen
    assert "RECURRING BLINDSPOTS" in paper_context
    assert json.dumps(first_paper_tip)[1:-1] in paper_context
    assert LIVE_SENTINEL not in paper_context
    assert LIVE_SENTINEL in live_context
    assert json.dumps(first_paper_tip)[1:-1] not in live_context


# ---------------------------------------------------------------------------
# B-132: the thesis reviewer's telemetry line
# ---------------------------------------------------------------------------

def _thesis_fires(monkeypatch):
    from core.intelligence.rl.agents.thesis_reviewer import ThesisReviewer
    monkeypatch.setattr(ThesisReviewer, "should_review", lambda self, *a, **k: True)
    monkeypatch.setattr(ThesisReviewer, "_call_llm", lambda self, prompt: json.dumps(
        {"thesis_intact": True, "horizon_confidence_multiplier": 0.9}))


def _thesis_lines(path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_a_paper_review_keeps_its_thesis_calls_in_the_paper_root(roots, monkeypatch):
    import core.intelligence.rl.workflows.daily_review as dr
    live, paper = roots
    PredictionStore(TICKER, sector=SECTOR, base_dir=str(paper)).save_envelope(pl._make_envelope())
    pl._patch_common(dr, monkeypatch)
    _thesis_fires(monkeypatch)
    before = _live_tree(live)

    summary = dr.run_daily_review(TICKER, pl.REVIEW_DATE, sector=SECTOR, paper=True)

    assert summary["status"] == "completed"
    assert _live_tree(live) == before
    assert not list(live.rglob("thesis_calls.jsonl"))
    lines = _thesis_lines(paper / SECTOR / TICKER / "thesis_calls.jsonl")
    assert [(r["ticker"], r["multiplier"], r["thesis_intact"]) for r in lines] == [
        (TICKER, 0.9, True)]


def test_a_live_review_keeps_its_thesis_calls_where_they_were(roots, monkeypatch):
    import core.intelligence.rl.workflows.daily_review as dr
    live, paper = roots
    PredictionStore(TICKER, sector=SECTOR, base_dir=str(live)).save_envelope(pl._make_envelope())
    pl._patch_common(dr, monkeypatch)
    monkeypatch.setattr(dr.settings, "RL_REFORECAST_ENABLED", False)
    _thesis_fires(monkeypatch)

    summary = dr.run_daily_review(TICKER, pl.REVIEW_DATE, sector=SECTOR)

    assert summary["status"] == "completed"
    # The live path is the fixed data/predictions/<sector>/<ticker>/, as before.
    lines = _thesis_lines(live / SECTOR / TICKER / "thesis_calls.jsonl")
    assert [(r["ticker"], r["multiplier"]) for r in lines] == [(TICKER, 0.9)]
    assert not paper.exists() or not list(paper.rglob("thesis_calls.jsonl"))
