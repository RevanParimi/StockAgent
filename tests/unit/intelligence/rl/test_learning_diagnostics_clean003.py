"""
CLEAN-003 step B: the learner's parts that stand alone are switched off
(rl.learning_diagnostics_enabled: false).

Off means: the daily review computes no weight proposal and reads no 2023
factor table in observe mode, and the monthly job builds no forecast scorecard
and no learning evidence but still mails the money-side audit. Switching off
changes no decision, and never stops the adapter in adapt mode, whose weights
are the decision's.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

import core.intelligence.rl.algorithms.factor_regime as factor_regime_mod
import core.intelligence.rl.eval.learning_evidence as evidence_mod
import core.intelligence.rl.eval.scorecard as scorecard_mod
import services.scheduler.python.scheduler as sched
from core.intelligence.rl.agents.weight_adapter import WeightAdapter
from tests.unit.intelligence.rl import test_learning_mode_sa039 as sa039
from tests.unit.intelligence.rl.test_learning_mode_sa039 import mode, no_network  # noqa: F401

REPO = Path(__file__).resolve().parents[4]
SWITCH = "RL_LEARNING_DIAGNOSTICS_ENABLED"


def _switch(monkeypatch, value: bool) -> None:
    from core.config import settings
    monkeypatch.setattr(settings, SWITCH, value, raising=False)


def test_the_shipped_setting_is_off():
    import yaml
    from core.config import settings

    shipped = yaml.safe_load((REPO / "config.yaml").read_text(encoding="utf-8"))
    assert shipped["rl"]["learning_diagnostics_enabled"] is False
    assert settings.RL_LEARNING_DIAGNOSTICS_ENABLED is False


# ---------------------------------------------------------------------------
# The daily review
# ---------------------------------------------------------------------------

@pytest.fixture
def spies(monkeypatch):
    """Count the adapter's runs and the factor table's loads. The shared
    harness stubs the factor table itself, so the spy goes on after it."""
    seen = {"adapter": 0, "factor": 0}
    real_update = WeightAdapter.update
    real_patch = sa039._patch_common

    def update(self, *a, **k):
        seen["adapter"] += 1
        return real_update(self, *a, **k)

    def load(*a, **k):
        seen["factor"] += 1
        return None

    def patch(dr, mp, *a, **k):
        real_patch(dr, mp, *a, **k)
        mp.setattr(factor_regime_mod, "get_factor_regime", load)

    monkeypatch.setattr(WeightAdapter, "update", update)
    monkeypatch.setattr(sa039, "_patch_common", patch)
    return seen


def test_observe_with_the_switch_off_computes_no_proposal(
        tmp_path, monkeypatch, mode, spies, no_network):
    mode("observe")
    _switch(monkeypatch, False)
    # The same seed the fixture writes, serialised by the store: the reference bytes.
    ref = sa039.PredictionStore(sa039.TICKER, sector=sa039.SECTOR, base_dir=str(tmp_path / "ref"))
    ref.save_weight_memory(sa039._wm(sa039.TICKER, sa039.SECTOR, sa039.AUTOMOBILE_LEARNED,
                                     sa039.AUTOMOBILE_DEFAULTS))

    store, summary, rescoring, revisions = sa039._review(tmp_path / "off", monkeypatch)

    assert summary["status"] == "completed"
    assert spies == {"adapter": 0, "factor": 0}
    assert store.load_weight_observations() == []
    assert store._weight_memory_path().read_bytes() == ref._weight_memory_path().read_bytes()
    assert summary["weight_version"] == "v41"
    assert summary["weights"] == sa039.AUTOMOBILE_DEFAULTS
    assert rescoring == [sa039.AUTOMOBILE_DEFAULTS]
    assert len(revisions) == 1
    assert revisions[0]["new_weights"] == pytest.approx(sa039.AUTOMOBILE_DEFAULTS)
    assert no_network == []


def _stored(root: Path) -> dict:
    """Every store file a review leaves, less the proposal file and the times in them."""
    def untimed(value):
        if isinstance(value, dict):
            return {k: untimed(v) for k, v in value.items() if k != "ts" and not k.endswith("_at")}
        return [untimed(v) for v in value] if isinstance(value, list) else value

    return {p.relative_to(root).as_posix(): untimed(json.loads(p.read_text(encoding="utf-8")))
            for p in sorted(root.rglob("*.json")) if "weight_observations" not in p.name}


def test_switching_off_changes_no_decision(tmp_path, monkeypatch, mode, spies, no_network):
    mode("observe")
    _switch(monkeypatch, True)
    _, on, on_rescoring, on_revisions = sa039._review(tmp_path / "on", monkeypatch)
    assert spies == {"adapter": 1, "factor": 1}
    # The second review wraps the first one's spy, so it appends to the first list too.
    on_revisions = list(on_revisions)

    _switch(monkeypatch, False)
    _, off, off_rescoring, off_revisions = sa039._review(tmp_path / "off", monkeypatch)
    assert spies == {"adapter": 1, "factor": 1}          # nothing more ran

    for summary in (on, off):                   # each gate row carries the time it was made
        summary["data_gate"] = [{k: v for k, v in row.items() if k != "ts"}
                                for row in summary["data_gate"]]
    assert off == on
    assert off_rescoring == on_rescoring
    stored = _stored(tmp_path / "on")
    assert any("feedback_log" in name for name in stored)
    assert _stored(tmp_path / "off") == stored
    assert len(on_revisions) == len(off_revisions) == 1
    said = ("new_weights", "revised_context", "reversion_prior", "thesis_review")
    assert [[r[k] for k in said] for r in off_revisions] == \
        [[r[k] for k in said] for r in on_revisions]


def test_adapt_with_the_switch_off_still_writes_its_weights(
        tmp_path, monkeypatch, mode, spies, no_network):
    mode("adapt")
    _switch(monkeypatch, False)
    store, summary, *_ = sa039._review(tmp_path, monkeypatch)
    assert spies == {"adapter": 1, "factor": 1}
    assert summary["weight_version"] == "v42"
    assert store.load_weight_memory().weight_version == 42


def test_a_paper_review_loads_no_factor_table(tmp_path, monkeypatch, mode, spies, no_network):
    import core.intelligence.rl.workflows.daily_review as dr
    paper_root = tmp_path / "paper"
    monkeypatch.setattr(dr.settings, "PAPER_PREDICTION_DATA_DIR", str(paper_root))
    mode("adapt")
    _, summary, *_ = sa039._review(paper_root, monkeypatch, paper=True)
    assert summary["paper"] is True
    assert spies == {"adapter": 0, "factor": 0}


# ---------------------------------------------------------------------------
# The monthly job
# ---------------------------------------------------------------------------

AUDIT = {"verdict": "UNPROVEN"}


def _monthly(monkeypatch, *, sent=True, audit_error: Exception | None = None):
    """Run the monthly job with the switch off: what was built, what was mailed."""
    built: list = []
    mails: list = []
    _switch(monkeypatch, False)
    monkeypatch.setattr(scorecard_mod, "build_scorecard",
                        lambda *a, **k: built.append("scorecard") or "SC")
    monkeypatch.setattr(scorecard_mod, "save_scorecard", lambda sc: Path("x.json"))
    monkeypatch.setattr(evidence_mod, "build_learning_evidence",
                        lambda months: built.append("evidence") or {"verdict": "INERT"})
    monkeypatch.setattr(evidence_mod, "save_report", lambda r: (Path("a.json"), Path("a.txt")))
    monkeypatch.setattr(evidence_mod, "render_report", lambda r: "EVIDENCE BODY")

    def report():
        if audit_error:
            raise audit_error
        return AUDIT

    monkeypatch.setattr(sched, "build_audit_report", report)
    monkeypatch.setattr(sched, "render_audit_section", lambda r: "AUDIT SECTION")
    import core.delivery.channels as channels
    monkeypatch.setattr(channels, "send_email",
                        lambda subject, body: mails.append((subject, body)) or sent)
    out = sched.AutomobileScheduler.__new__(sched.AutomobileScheduler)._scorecard_monthly_job()
    return out, built, mails


def test_monthly_job_with_the_switch_off_mails_the_audit_alone(monkeypatch):
    out, built, mails = _monthly(monkeypatch)
    assert built == []
    # The report grades every call ever made: the date is the day it is sent, not a month it covers.
    assert mails == [(f"[StockAgent] Monthly audit, record to date {date.today().isoformat()}: UNPROVEN",
                      "AUDIT SECTION")]
    assert out["status"] == "ok"
    assert out["produced"] == {"audit_emails": 1}


def test_monthly_job_is_partial_when_the_audit_mail_is_not_accepted(monkeypatch):
    out, built, mails = _monthly(monkeypatch, sent=False)
    assert built == [] and len(mails) == 1
    assert out["status"] == "partial"
    assert out["produced"] == {"audit_emails": 0}
    assert out["note"] == "the audit email was not accepted"


def test_monthly_job_fails_when_the_audit_report_cannot_be_built(monkeypatch):
    out, built, mails = _monthly(monkeypatch, audit_error=RuntimeError("no rows"))
    assert built == [] and mails == []
    assert out["status"] == "failed"
    assert out["error_type"] == "RuntimeError"


# ---------------------------------------------------------------------------
# The watchdog
# ---------------------------------------------------------------------------

def test_watchdog_does_not_wait_for_a_switched_off_scorecard(monkeypatch, tmp_path):
    import core.ops.watchdog.checks as checks
    monkeypatch.setattr(checks, "_scorecard_dir", lambda: tmp_path)   # holds no scorecard
    _switch(monkeypatch, False)
    result = checks.run_check("monthly_scorecard_written")
    assert result.state == "satisfied"
    assert "switched off" in result.detail
