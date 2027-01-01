"""FIX-099: a thesis review that could not be read is no review, never "intact".

The reviewer's answer was capped at 300 tokens. One cut there could not be read
and came back as thesis_intact=True, multiplier 1.0, so a warning was filed as
"all is well". The fake model below cuts its answer at the cap it is asked with,
as the provider does (about four characters a token).
"""
from __future__ import annotations

import json
import logging
from types import SimpleNamespace

import pytest

import core.intelligence.rl.workflows.daily_review as dr
from core.intelligence.rl.agents import thesis_reviewer as tr
from core.intelligence.rl.agents.feedback_agent import FeedbackAgent
from core.schemas.feedback import ThesisReview
from tests.unit.intelligence.rl import test_shock_path as sp

CHARS_PER_TOKEN = 4
REAL_CALL = tr.ThesisReviewer._call_llm         # the shock-path seams replace it
SECRET = "crude stays near 82 dollars"          # stands for the model's own words

# A long but whole answer: every list full, each assumption written out.
LONG = json.dumps({
    "assumptions_invalidated": [f"{SECRET}, reason {i}: " + "margins hold through the quarter " * 8
                                for i in range(5)],
    "assumptions_still_valid": [f"dispatches stay firm, reason {i}: " + "dealers restock on time " * 8
                                for i in range(5)],
    "thesis_intact": False,
    "revised_narrative": "The input-cost case broke today. " * 6,
    "horizon_confidence_multiplier": 0.5,
})


class FakeModel:
    """Answers `text`, cut at max_tokens (or at `cut_at` characters)."""

    def __init__(self, text: str | None, cut_at: int | None = None):
        self.text, self.cut_at, self.asked = text, cut_at, []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.asked.append(kwargs)
        room = kwargs["max_tokens"] * CHARS_PER_TOKEN if self.cut_at is None else self.cut_at
        text = self.text[:room] if self.text is not None else None
        cut = self.text is not None and len(self.text) > room
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=text),
                                     finish_reason="length" if cut else "stop")],
            usage=SimpleNamespace(prompt_tokens=250,
                                  completion_tokens=len(text or "") // CHARS_PER_TOKEN))


def _review(model, base_dir) -> ThesisReview | None:
    reviewer = tr.ThesisReviewer.__new__(tr.ThesisReviewer)
    reviewer._client = model
    return reviewer.review(sp.TICKER, sp.SECTOR, ["input costs stay stable"],
                           sp._fb_output("direction_flip"), "context",
                           price_error_pct=-4.0, base_dir=str(base_dir))


def _calls_logged(base_dir) -> list[dict]:
    path = base_dir / sp.SECTOR / sp.TICKER / "thesis_calls.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


# ---------------------------------------------------------------------------
# The reviewer
# ---------------------------------------------------------------------------

def test_a_long_answer_is_read_whole(tmp_path):
    assert len(LONG) > 2 * 300 * CHARS_PER_TOKEN          # over twice the old room
    review = _review(FakeModel(LONG), tmp_path)
    assert review is not None and review.thesis_intact is False
    assert review.horizon_confidence_multiplier == 0.5
    assert len(review.assumptions_invalidated) == len(review.assumptions_still_valid) == 5
    (row,) = _calls_logged(tmp_path)
    assert (row["thesis_intact"], row["multiplier"]) == (False, 0.5)


@pytest.mark.parametrize("model", [
    FakeModel(LONG, cut_at=700),                          # cut inside a list
    FakeModel(LONG, cut_at=len(LONG) - 1),                # only the last brace is missing
    FakeModel(""), FakeModel(None),                       # an empty answer
    FakeModel("{}"),                                      # whole, and says nothing
    FakeModel(json.dumps({"revised_narrative": "unclear"})),   # whole, no verdict
    FakeModel("[]"), FakeModel("null"),                   # not an answer's shape
    FakeModel(json.dumps({"thesis_intact": None, "horizon_confidence_multiplier": None})),
], ids=["cut-in-list", "cut-at-end", "empty", "none", "no-keys", "no-verdict", "list", "null",
        "null-verdict"])
def test_an_answer_that_cannot_be_read_is_no_review(model, tmp_path):
    assert _review(model, tmp_path) is None
    assert len(model.asked) == 1                          # and it is not asked, or paid, again
    (row,) = _calls_logged(tmp_path)
    assert (row["thesis_intact"], row["multiplier"]) == (None, None)


def test_a_call_that_fails_is_no_review(tmp_path):
    assert _review(None, tmp_path) is None


def test_an_answer_at_the_cap_that_is_whole_is_read(tmp_path):
    """finish_reason alone does not discard an answer whose JSON is complete."""
    model = FakeModel(LONG + " " * 50, cut_at=len(LONG))
    assert _review(model, tmp_path).horizon_confidence_multiplier == 0.5


def test_the_unread_answer_is_a_failed_call(monkeypatch, tmp_path):
    from services.clients import llm_client
    recorded = []
    monkeypatch.setattr(llm_client, "record_llm_call",
                        lambda *a, **k: recorded.append((a[-1], k.get("error_class"))))
    for model in (FakeModel(LONG, cut_at=700), FakeModel(""), FakeModel("[]"), FakeModel("{}"),
                  FakeModel(LONG)):
        _review(model, tmp_path)
    assert recorded == [(False, "invalid_output")] * 4 + [(True, None)]


def test_the_warning_holds_a_length_and_not_the_models_text(tmp_path, caplog):
    """Two different cut answers log the same words, so the operations backlog
    keeps them as one issue and not one issue each."""
    from core.ops.error_backlog import normalize
    seen = []
    for cut in (700, 900):
        caplog.clear()
        with caplog.at_level(logging.DEBUG):
            assert _review(FakeModel(LONG, cut_at=cut), tmp_path) is None
        lines = [r.getMessage() for r in caplog.records]
        assert not [m for m in lines if SECRET[:12] in m or "assumptions_invalidated" in m], lines
        (warning,) = [r.getMessage() for r in caplog.records
                      if r.name == tr.__name__ and r.levelno == logging.WARNING]
        assert f"{cut} characters" in warning
        seen.append(normalize(warning))
    assert seen[0] == seen[1]


# ---------------------------------------------------------------------------
# The daily review that reads it
# ---------------------------------------------------------------------------

def _daily_review(tmp_path, monkeypatch, model):
    store, cycle = sp._setup_store(tmp_path)
    sp._patch_common(dr, monkeypatch, tmp_path, actual_close=98.0)
    monkeypatch.setattr(dr.settings, "RL_REFORECAST_ENABLED", True)
    monkeypatch.setattr(FeedbackAgent, "run",
                        lambda self, fb_input, ledger: sp._fb_output("direction_flip"))
    if model is None:                                     # a day with no thesis review at all
        monkeypatch.setattr(tr.ThesisReviewer, "should_review", lambda self, *a, **k: False)
    else:
        monkeypatch.setattr(tr.ThesisReviewer, "should_review", lambda self, *a, **k: True)
        monkeypatch.setattr(tr.ThesisReviewer, "__init__",
                            lambda self: setattr(self, "_client", model))
    monkeypatch.setattr(tr.ThesisReviewer, "_call_llm", REAL_CALL)
    redrawn = []
    monkeypatch.setattr(dr, "regenerate_envelope",
                        lambda **kw: redrawn.append(kw["trigger"]))
    summary = dr.run_daily_review(sp.TICKER, sp.REVIEW_DATE, sector=sp.SECTOR)
    assert summary["status"] == "completed", summary
    rows = [f.confidence for f in store.load_envelope(cycle).daily_forecasts[1:]]
    return summary, store.load_feedback_log(cycle).entries[-1], rows, redrawn


def test_a_cut_review_is_stored_as_none_and_moves_nothing(tmp_path, monkeypatch):
    summary, entry, rows, redrawn = _daily_review(tmp_path / "cut", monkeypatch,
                                                  FakeModel(LONG, cut_at=700))
    assert entry.thesis_review is None
    assert summary["thesis_intact"] is None and summary["thesis_confidence_mult"] is None
    assert redrawn == []
    _, _, no_review_rows, _ = _daily_review(tmp_path / "none", monkeypatch, None)
    assert rows == no_review_rows                         # not cut, and not raised


@pytest.mark.parametrize("multiplier, triggers", [(0.5, ["thesis_break"]), (0.7, []), (1.0, [])])
def test_a_review_read_whole_acts_as_before(tmp_path, monkeypatch, multiplier, triggers):
    answer = json.dumps({**json.loads(LONG), "thesis_intact": multiplier == 1.0,
                         "horizon_confidence_multiplier": multiplier})
    _, entry, rows, redrawn = _daily_review(tmp_path / "read", monkeypatch, FakeModel(answer))
    assert entry.thesis_review.horizon_confidence_multiplier == multiplier
    assert entry.thesis_review.thesis_intact is (multiplier == 1.0)
    assert redrawn == triggers
    _, _, uncut, _ = _daily_review(tmp_path / "none", monkeypatch, None)
    assert rows == pytest.approx([c * multiplier for c in uncut], abs=1e-3)
