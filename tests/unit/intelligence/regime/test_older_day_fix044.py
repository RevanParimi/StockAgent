"""FIX-044 — a review of an older day does not move the market regime.

The market-wide sticky regime (core/intelligence/regime/state.py) moves only
with a day not older than its last update, and never stores a day after
today. Every expected state below is worked by hand from the hysteresis rule
(a severe label is entered at once; it is left after 3 calm days in a row;
NORMAL, RISK_ON, MOMENTUM_EXTENDED and OVERSOLD are all calm), never asked of
the code under test. "Today" is pinned at 10 Dec 2026 (IST).

Independent invariants:
- the card's three reproduced cases: after older-day calls (calm, severe,
  unavailable) every file the regime state keeps (the state file and its
  dropped-record archive) is byte-for-byte unchanged, and the newer day's
  label is still the one recorded;
- the same day stays idempotent, and a newer day still moves the state: a
  RISK_OFF spell ends on its third real calm session however many older days
  are read in between;
- a day after today is never stored, with or without a state; a last update
  stored for a day after today (from before FIX-044) freezes nothing;
- through run_daily_review: an older day's review leaves the market state as
  it is; a crisis read on an older day fires no regime_flip re-forecast and
  the review records the day's own reading, while the same reading on a
  newer day still fires it (the control).
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest

from core.config import settings
from core.intelligence.regime import state
from core.intelligence.regime.state import RegimeState

TODAY = "2026-12-10"


@pytest.fixture(autouse=True)
def _world(tmp_path, monkeypatch):
    """The regime state in tmp, the sticky layer on with 3 calm days, and
    today pinned (raising=False: the old code has no clock to pin)."""
    monkeypatch.setattr(settings, "PREDICTION_DATA_DIR", str(tmp_path / "pred"))
    monkeypatch.setattr(settings, "RL_REGIME_STICKY_ENABLED", True)
    monkeypatch.setattr(settings, "RL_REGIME_CALM_DAYS", 3)
    monkeypatch.setattr(state, "_today_ist", lambda: TODAY, raising=False)


def _files(root: Path) -> dict[str, bytes]:
    """Every file under `root`, by relative path, with its bytes."""
    return {str(p.relative_to(root)): p.read_bytes()
            for p in sorted(root.rglob("*")) if p.is_file()}


def _stored(tmp_path) -> RegimeState:
    return state._read_state(tmp_path / "pred" / "_regime_state.json")


# ---------------------------------------------------------------------------
# The card's reproduced cases
# ---------------------------------------------------------------------------

def test_a_stock_by_stock_walk_does_not_lift_risk_off_early(tmp_path):
    """RISK_OFF entered 8 Dec; 9 Dec read calm: day 1 of the 3 calm days.
    Then two stocks each review 1 Dec (calm, older) and 9 Dec (calm, again).
    Neither counts: RISK_OFF since 8 Dec, one calm day, recorded for 9 Dec.
    (Before FIX-044: 1 Dec counted as day 2 and 9 Dec again as day 3, so the
    first stock turned the label NORMAL, recorded as 9 Dec's.)"""
    state.update_sticky_regime("RISK_OFF", "2026-12-08")
    state.update_sticky_regime("NORMAL", "2026-12-09")
    before = _files(tmp_path)
    for _stock in range(2):
        assert state.update_sticky_regime("NORMAL", "2026-12-01") == RegimeState(
            "RISK_OFF", "2026-12-08", 1)
        assert state.update_sticky_regime("NORMAL", "2026-12-09") == RegimeState(
            "RISK_OFF", "2026-12-08", 1)
    assert _files(tmp_path) == before
    assert state.label_recorded_for("2026-12-09") == "RISK_OFF"
    assert state.label_recorded_for("2026-12-01") is None


def test_an_older_crisis_day_does_not_put_a_calm_market_back_in_crisis(tmp_path):
    """NORMAL recorded for 9 Dec; a MACRO_CRISIS review of 1 Dec, then 9 Dec
    again: NORMAL stays, recorded for 9 Dec. (Before: MACRO_CRISIS "since
    1 Dec", recorded as 9 Dec's label: no new position, the crisis exit on.)"""
    state.update_sticky_regime("NORMAL", "2026-12-09")
    before = _files(tmp_path)
    assert state.update_sticky_regime("MACRO_CRISIS", "2026-12-01") == RegimeState(
        "NORMAL", "2026-12-09", 0)
    assert state.update_sticky_regime("NORMAL", "2026-12-09") == RegimeState(
        "NORMAL", "2026-12-09", 0)
    assert _files(tmp_path) == before
    assert state.label_recorded_for("2026-12-09") == "NORMAL"


def test_three_calm_november_days_read_late_do_not_end_a_spell_or_erase_its_day(tmp_path):
    """RISK_OFF recorded for 30 Nov; calm reviews of 3, 4 and 5 Nov: three
    calm days, but all older. RISK_OFF stays, and 30 Nov keeps its label.
    (Before: NORMAL "since 5 Nov", and no label for 30 Nov.)"""
    state.update_sticky_regime("RISK_OFF", "2026-11-30")
    before = _files(tmp_path)
    for day in ("2026-11-03", "2026-11-04", "2026-11-05"):
        assert state.update_sticky_regime("NORMAL", day) == RegimeState(
            "RISK_OFF", "2026-11-30", 0)
    assert _files(tmp_path) == before
    assert state.label_recorded_for("2026-11-30") == "RISK_OFF"


def test_an_older_day_without_a_reading_moves_nothing_even_with_a_severer_floor(tmp_path):
    """NORMAL recorded for 9 Dec. 2 Dec read with India VIX dark and the
    Nifty down enough that MACRO_CRISIS is the floor: the day is older, so no
    crisis is entered and 9 Dec is not marked unavailable."""
    state.update_sticky_regime("NORMAL", "2026-12-09")
    before = _files(tmp_path)
    got = state.record_unavailable_day("2026-12-02", "India VIX did not answer", "MACRO_CRISIS")
    assert got == RegimeState("NORMAL", "2026-12-09", 0)
    assert _files(tmp_path) == before
    assert state.label_recorded_for("2026-12-09") == "NORMAL"
    assert state.unrecorded_reason("2026-12-02") == "no market regime recorded for 2026-12-02"


# ---------------------------------------------------------------------------
# The same day and newer days behave as before
# ---------------------------------------------------------------------------

def test_older_days_between_real_sessions_do_not_count_toward_leaving_risk_off(tmp_path):
    """RISK_OFF entered 3 Dec. Calm sessions 4, 7 and 9 Dec, each followed by
    a calm older day read again (1, 2 and 4 Dec). Only the newer days count:
    the label turns NORMAL on the third of them, 9 Dec, and not before."""
    state.update_sticky_regime("RISK_OFF", "2026-12-03")
    walk = [("2026-12-04", RegimeState("RISK_OFF", "2026-12-03", 1)),
            ("2026-12-01", RegimeState("RISK_OFF", "2026-12-03", 1)),
            ("2026-12-07", RegimeState("RISK_OFF", "2026-12-03", 2)),
            ("2026-12-02", RegimeState("RISK_OFF", "2026-12-03", 2)),
            ("2026-12-09", RegimeState("NORMAL", "2026-12-09", 0)),
            ("2026-12-04", RegimeState("NORMAL", "2026-12-09", 0))]
    for day, want in walk:
        assert state.update_sticky_regime("NORMAL", day) == want, day
    assert state.label_recorded_for("2026-12-09") == "NORMAL"


def test_the_same_day_stays_idempotent_and_its_dark_mark_is_still_replaced(tmp_path):
    """RISK_OFF entered 8 Dec. 9 Dec read dark first (marked), then calm:
    the calm reading replaces the mark and counts once; reading 9 Dec again
    changes nothing."""
    state.update_sticky_regime("RISK_OFF", "2026-12-08")
    state.record_unavailable_day("2026-12-09", "India VIX did not answer")
    assert state.label_recorded_for("2026-12-09") is None
    assert state.update_sticky_regime("NORMAL", "2026-12-09") == RegimeState(
        "RISK_OFF", "2026-12-08", 1)
    before = _files(tmp_path)
    assert state.update_sticky_regime("NORMAL", "2026-12-09") == RegimeState(
        "RISK_OFF", "2026-12-08", 1)
    assert _files(tmp_path) == before
    assert state.label_recorded_for("2026-12-09") == "RISK_OFF"


def test_a_fresh_state_counts_for_its_own_day_and_an_older_one_does_not_move_it(tmp_path):
    """No state: 9 Dec writes RISK_OFF fresh (no last-update mark, so it
    counts for 9 Dec). 8 Dec, calm and older, moves nothing."""
    state.update_sticky_regime("RISK_OFF", "2026-12-09")
    before = _files(tmp_path)
    assert state.update_sticky_regime("NORMAL", "2026-12-08") == RegimeState(
        "RISK_OFF", "2026-12-09", 0)
    assert _files(tmp_path) == before


# ---------------------------------------------------------------------------
# Days after today
# ---------------------------------------------------------------------------

def test_a_day_after_today_is_never_stored(tmp_path):
    """Today is 10 Dec. With no state, a hand run for 11 Dec writes nothing
    and answers its own label; with NORMAL recorded for 9 Dec, a crisis read
    for 11 Dec (or a dark 11 Dec) changes nothing, so 10 Dec still moves it."""
    assert state.update_sticky_regime("MACRO_CRISIS", "2026-12-11") == RegimeState(
        "MACRO_CRISIS", "2026-12-11", 0)
    assert _files(tmp_path) == {}
    assert state.record_unavailable_day("2026-12-11", "India VIX did not answer") is None
    assert _files(tmp_path) == {}

    state.update_sticky_regime("NORMAL", "2026-12-09")
    before = _files(tmp_path)
    assert state.update_sticky_regime("MACRO_CRISIS", "2026-12-11") == RegimeState(
        "NORMAL", "2026-12-09", 0)
    assert state.record_unavailable_day(
        "2026-12-11", "India VIX did not answer", "MACRO_CRISIS") == RegimeState(
        "NORMAL", "2026-12-09", 0)
    assert _files(tmp_path) == before
    assert state.update_sticky_regime("RISK_OFF", "2026-12-10") == RegimeState(
        "RISK_OFF", "2026-12-10", 0)
    assert state.label_recorded_for("2026-12-10") == "RISK_OFF"


def test_a_last_update_stored_for_a_future_day_freezes_nothing(tmp_path):
    """Written before FIX-044 by a hand run for 20 Dec: NORMAL, last updated
    20 Dec. Today (10 Dec) is older than that mark, but the mark is after
    today, so it holds nothing back: 10 Dec's RISK_OFF is entered and
    recorded, and the mark becomes 10 Dec."""
    path = tmp_path / "pred" / "_regime_state.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"label": "NORMAL", "since": "2026-11-02", "calm_streak": 0, '
                    '"_last_update": "2026-12-20"}', encoding="utf-8")
    assert state.why_not_moved("2026-12-10") == ""
    assert state.update_sticky_regime("RISK_OFF", "2026-12-10") == RegimeState(
        "RISK_OFF", "2026-12-10", 0)
    assert state.label_recorded_for("2026-12-10") == "RISK_OFF"
    assert state._read_last_update(path) == "2026-12-10"


def test_why_not_moved_names_the_day_and_what_it_is_measured_against(tmp_path):
    assert state.why_not_moved("2026-12-01") == ""            # no state yet
    state.update_sticky_regime("NORMAL", "2026-12-09")
    assert state.why_not_moved("2026-12-01") == (
        "2026-12-01 is older than the market regime's last update (2026-12-09)")
    assert state.why_not_moved("2026-12-11") == "2026-12-11 is after today (2026-12-10)"
    assert state.why_not_moved("2026-12-09") == ""
    assert state.why_not_moved("2026-12-10") == ""
    assert state.why_not_moved("not a date") == ""


def test_with_the_sticky_layer_off_nothing_is_read_or_written(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "RL_REGIME_STICKY_ENABLED", False)
    assert state.update_sticky_regime("RISK_OFF", "2026-12-11") == RegimeState(
        "RISK_OFF", "2026-12-11", 0)
    assert state.record_unavailable_day("2026-12-01", "India VIX did not answer") is None
    assert _files(tmp_path) == {}


# ---------------------------------------------------------------------------
# Through the daily review
# ---------------------------------------------------------------------------

def _detect_as(monkeypatch, dr, readings: dict):
    """RegimeDetector.detect answers the RegimeSnapshot fields `readings`
    holds for the day asked."""
    from core.schemas.feedback import RegimeSnapshot
    monkeypatch.setattr(dr.RegimeDetector, "detect",
                        lambda self, on, sector: RegimeSnapshot(**readings[on]))


def test_an_older_days_review_leaves_the_market_state_as_it_is(tmp_path, monkeypatch):
    """RISK_OFF entered 8 Dec and 9 Dec read calm (day 1), by the review
    itself. Then the review of 1 Dec reads calm and the review of 2 Dec reads
    dark with a crisis floor: neither moves the state (with no forecast
    envelope the review stops right after the regime step)."""
    import core.intelligence.rl.workflows.daily_review as dr
    calm = {"regime_label": "NORMAL"}
    _detect_as(monkeypatch, dr, {
        date(2026, 12, 8): {"regime_label": "RISK_OFF"}, date(2026, 12, 9): calm,
        date(2026, 12, 1): calm,
        date(2026, 12, 2): {"vix_value": None, "unavailable": "India VIX did not answer",
                            "floor_label": "MACRO_CRISIS"}})
    for day in (date(2026, 12, 8), date(2026, 12, 9)):
        assert dr.run_daily_review("TICK", day, sector="pharma")["status"] == "no_envelope"
    assert _stored(tmp_path) == RegimeState("RISK_OFF", "2026-12-08", 1)
    before = _files(tmp_path)
    for day in (date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 1)):
        assert dr.run_daily_review("TICK", day, sector="pharma")["status"] == "no_envelope"
    assert _files(tmp_path) == before
    assert state.label_recorded_for("2026-12-09") == "RISK_OFF"


def _full_review_with_a_crisis_reading(tmp_path, monkeypatch, stored_day: date):
    """The real daily review of the shock-path harness's review day (today,
    the live cycle; no LLM, no network), reading MACRO_CRISIS, after NORMAL
    was recorded for `stored_day`. Today is pinned three days after the
    review day. Returns the summary, the re-forecast calls, the review's
    feedback entry and the regime state's files before and after."""
    import core.intelligence.rl.workflows.daily_review as dr
    from tests.unit.intelligence.rl import test_shock_path as sp
    sp._setup_store(tmp_path)
    sp._patch_common(dr, monkeypatch, tmp_path, actual_close=100.1)
    monkeypatch.setattr(dr.settings, "RL_REFORECAST_ENABLED", True)
    monkeypatch.setattr(state, "_today_ist",
                        lambda: (sp.REVIEW_DATE + timedelta(days=3)).isoformat(), raising=False)
    from core.intelligence.rl.agents.feedback_agent import FeedbackAgent as FA
    monkeypatch.setattr(FA, "run", lambda self, fb_input, ledger: sp._fb_output("magnitude"))
    from core.intelligence.rl.agents.thesis_reviewer import ThesisReviewer
    monkeypatch.setattr(ThesisReviewer, "should_review", lambda self, *a, **k: False)
    _detect_as(monkeypatch, dr, {sp.REVIEW_DATE: {"regime_label": "MACRO_CRISIS"}})
    calls = []
    monkeypatch.setattr(dr, "regenerate_envelope",
                        lambda **kw: calls.append(kw) or sp._regenerated_envelope())
    state.update_sticky_regime("NORMAL", stored_day.isoformat())
    regime_files = lambda: {k: v for k, v in _files(tmp_path).items() if "_regime_state" in k}
    before = regime_files()
    summary = dr.run_daily_review(sp.TICKER, sp.REVIEW_DATE, sector=sp.SECTOR)
    assert summary["status"] == "completed", summary
    from core.intelligence.rl.stores.prediction_store import PredictionStore
    ps = PredictionStore(sp.TICKER, sector=sp.SECTOR, base_dir=tmp_path)
    entry = ps.load_feedback_log(ps.cycle_id_for(sp.REVIEW_DATE)).entries[-1]
    return summary, calls, entry, before, regime_files()


def test_a_crisis_read_on_an_older_day_fires_no_regime_flip(tmp_path, monkeypatch):
    """NORMAL recorded two days after the review day; the review day reads
    MACRO_CRISIS. It is older: no regime_flip, no state written, and the
    review records the day's own reading, MACRO_CRISIS. (Before: the state
    entered MACRO_CRISIS since the older day and the envelope was
    regenerated.)"""
    from tests.unit.intelligence.rl import test_shock_path as sp
    summary, calls, entry, before, after = _full_review_with_a_crisis_reading(
        tmp_path, monkeypatch, sp.REVIEW_DATE + timedelta(days=2))
    assert calls == []
    assert summary["reforecast_trigger"] is None
    assert after == before
    assert (summary["regime_label"], entry.regime_label, entry.regime_unavailable) == (
        "MACRO_CRISIS", "MACRO_CRISIS", "")
    assert state.label_recorded_for((sp.REVIEW_DATE + timedelta(days=2)).isoformat()) == "NORMAL"


def test_control_the_same_crisis_read_on_a_newer_day_still_fires_regime_flip(tmp_path, monkeypatch):
    """NORMAL recorded the day before the review day: the review day is newer,
    so MACRO_CRISIS is entered on it and regime_flip fires, as before."""
    from tests.unit.intelligence.rl import test_shock_path as sp
    summary, calls, entry, before, after = _full_review_with_a_crisis_reading(
        tmp_path, monkeypatch, sp.REVIEW_DATE - timedelta(days=1))
    assert [c["trigger"] for c in calls] == ["regime_flip"]
    assert summary["reforecast_trigger"] == "regime_flip"
    assert after != before
    assert state.label_recorded_for(sp.DATE_STR) == "MACRO_CRISIS"
    assert entry.regime_label == "MACRO_CRISIS"
