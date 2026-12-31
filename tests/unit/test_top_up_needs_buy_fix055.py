"""FIX-055 — a top-up needs the latest analysis's BUY (owner, 8 Dec 2026).

The rule, checked apart from the code that applies it: an ADD fires only when
the holding's newest analysis made before the review session's close is a BUY
or STRONG BUY by its band AND by its own model. Anything else holds it and the
advice says why. It only ever takes a buy away: EXIT and TRIM do not change.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime
from types import SimpleNamespace

import pytest

from backend.shared.schemas.portfolio import Holding
from core.discovery.candidates import top_up_wait
from core.portfolio import narrative_cache, narrator
from core.portfolio.advisor import AdvisorSignals, decide
from core.portfolio.narrator import fallback_narrative
from core.portfolio.plain_words import notes_sentence
from services.data.stores.score_store import ScoreStore
from tests.unit.test_decision_gate_portfolio_sa003 import (  # noqa: F401 — fixtures
    _buys,
    _chain,
    fresh_db,
    gate_mode,
    market,
    no_network,
)
from tests.unit.test_sizing_rule_sa050 import D as REVIEWED, _pipeline_day

SYMBOL = "NAVINFLUOR"
MON = date(2026, 11, 30)          # a trading Monday; its close is 10:00 UTC
BEFORE_CLOSE = "2026-11-30T09:59:00"      # 15:29 IST, naive UTC as stored
AFTER_CLOSE = "2026-11-30T10:01:00"       # 15:31 IST


def _history(tmp_path, *rows):
    """A real score history holding `rows` of (run_at, band, model_verdict);
    a model verdict of None is a report made before reports kept one."""
    store = ScoreStore(str(tmp_path / "scores.db"))
    with sqlite3.connect(str(tmp_path / "scores.db")) as conn:
        for run_at, band, model in rows:
            report = {} if model is None else {"model_verdict": model}
            conn.execute(
                "INSERT INTO score_history (ticker, company_name, run_at, final_score, "
                "verdict, agent_scores, investment_thesis, conviction_drivers, top_risks, "
                "report_json) VALUES (?, ?, ?, ?, ?, '{}', '', '[]', '[]', ?)",
                (SYMBOL, "Navin", run_at, 0.7, band, json.dumps(report)))
    return store.get_latest_before


@pytest.mark.parametrize("band, model", [
    ("BUY", "BUY"), ("BUY", "STRONG BUY"), ("BUY", "strong_buy"), ("STRONG BUY", "BUY"),
])
def test_a_buy_by_band_and_by_model_may_be_topped_up(tmp_path, band, model):
    history = _history(tmp_path, ("2026-11-27T05:00:00", band, model))
    assert top_up_wait(SYMBOL, MON, history) == ""


@pytest.mark.parametrize("band, model, says", [
    ("BUY", "NEUTRAL", "own verdict is NEUTRAL"),        # the 7 Dec case
    ("BUY", "SELL", "own verdict is SELL"),
    ("NEUTRAL", "BUY", "latest analysis is NEUTRAL"),
    ("INSUFFICIENT DATA", "BUY", "latest analysis is INSUFFICIENT DATA"),
    ("BUY", None, "no verdict of the model's own"),      # before reports kept it
    ("BUY", "", "no verdict of the model's own"),
])
def test_anything_less_than_both_holds_it_and_says_why(tmp_path, band, model, says):
    history = _history(tmp_path, ("2026-11-27T05:00:00", band, model))
    assert says in top_up_wait(SYMBOL, MON, history)


def test_the_newest_analysis_decides_not_an_older_buy(tmp_path):
    history = _history(tmp_path, ("2026-11-20T05:00:00", "BUY", "BUY"),
                       ("2026-11-27T05:00:00", "BUY", "NEUTRAL"))
    assert "NEUTRAL" in top_up_wait(SYMBOL, MON, history)


def test_an_analysis_after_the_sessions_close_is_not_the_one_read(tmp_path):
    """A re-run of Monday's review reads what Monday's close could know."""
    (tmp_path / "a").mkdir(), (tmp_path / "b").mkdir()
    later_neutral = _history(tmp_path / "a", (BEFORE_CLOSE, "BUY", "BUY"),
                             (AFTER_CLOSE, "NEUTRAL", "NEUTRAL"))
    later_buy = _history(tmp_path / "b", (BEFORE_CLOSE, "BUY", "NEUTRAL"),
                         (AFTER_CLOSE, "BUY", "BUY"))
    assert top_up_wait(SYMBOL, MON, later_neutral) == ""
    assert "NEUTRAL" in top_up_wait(SYMBOL, MON, later_buy)


def test_a_reader_that_answers_from_after_the_close_is_refused():
    row = {"run_at": AFTER_CLOSE, "verdict": "BUY",
           "report_json": '{"model_verdict": "BUY"}'}
    assert "after the close" in top_up_wait(SYMBOL, MON, lambda s, at: row)


@pytest.mark.parametrize("row, says", [
    (None, "no analysis in the score history before the close of 2026-11-30"),
    ({"run_at": "", "verdict": "BUY", "report_json": '{"model_verdict": "BUY"}'}, "undated"),
    ({"run_at": BEFORE_CLOSE, "verdict": "BUY", "report_json": "{not json"},
     "no verdict of the model's own"),
])
def test_no_usable_analysis_holds_it(row, says):
    assert says in top_up_wait(SYMBOL, MON, lambda s, at: row)


def test_a_history_that_cannot_be_read_holds_it_and_does_not_raise():
    def broken(symbol, at):
        raise sqlite3.OperationalError("database is locked")
    assert top_up_wait(SYMBOL, MON, broken) == "latest analysis could not be read"


def test_the_symbol_and_the_session_close_asked_for():
    asked = []
    top_up_wait(" navinfluor ", MON, lambda s, at: asked.append((s, at)))
    [(symbol, at)] = asked
    assert symbol == SYMBOL
    assert at.utctimetuple()[:5] == (2026, 11, 30, 10, 0)


# ---------------------------------------------------------------------------
# The advisor
# ---------------------------------------------------------------------------

WAIT = "latest analysis's own verdict is NEUTRAL, not a BUY (the composite's band says BUY)"


def _holding() -> Holding:
    return Holding(symbol=SYMBOL, sector="chemicals", qty=10, avg_buy_price=100.0,
                   adj_avg_price=100.0, adj_qty=10, buy_date="2026-06-01")


def _signals(**over) -> AdvisorSignals:
    base = dict(symbol=SYMBOL, sector="chemicals", close=100.0, atr_stop_pct=10.0,
                unrealised_pnl_pct=0.0, holding_age_days=100, envelope_direction="UP",
                direction_accuracy_7d=0.8, position_weight_pct=2.0, top_up_wait="")
    base.update(over)
    return AdvisorSignals(**base)


def test_the_add_is_held_with_the_note_and_the_words():
    added = decide(_signals(), _holding(), "balanced")
    assert (added.verdict, added.notes, added.top_up_wait) == ("ADD", [], "")

    held = decide(_signals(top_up_wait=WAIT), _holding(), "balanced")
    assert (held.verdict, held.triggers, held.notes) == ("HOLD", [], ["ADD_NEEDS_BUY"])
    assert held.top_up_wait == WAIT and held.data_gate is None
    assert f"an add was withheld: {WAIT}" in fallback_narrative(held)
    assert "did not confirm a buy" in notes_sentence(held.notes, {})


def test_the_narrating_model_is_told_in_words_not_by_the_code(monkeypatch):
    """"ADD_NEEDS_BUY" on a HOLD could be written up as a call to buy."""
    asked = []

    def create(**kw):
        asked.append(kw["messages"][0]["content"])
        message = SimpleNamespace(content='{"narrative": "Held."}')
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=None)

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(narrator.settings, "ADVISOR_NARRATE", True)
    monkeypatch.setattr(narrator, "get_llm_client", lambda: client)
    monkeypatch.setattr(narrator, "record_llm_call", lambda *a, **k: None)
    monkeypatch.setattr(narrative_cache, "get", lambda key: None)
    monkeypatch.setattr(narrative_cache, "put", lambda key, text: None)
    held = decide(_signals(top_up_wait=WAIT), _holding(), "balanced")
    held.notes.append("POSITION_LARGE")          # worded too (FIX-097)

    narrator.narrate(held, _signals(top_up_wait=WAIT))

    [prompt] = asked
    assert "ADD_NEEDS_BUY" not in prompt
    assert ("Remarks: an add was withheld because the latest analysis does not rate "
            "the stock a buy; this holding is above the position cap") in prompt


def test_signals_nobody_read_an_analysis_for_top_nothing_up():
    bare = AdvisorSignals(
        symbol=SYMBOL, sector="chemicals", close=100.0, atr_stop_pct=10.0,
        unrealised_pnl_pct=0.0, holding_age_days=100, envelope_direction="UP",
        direction_accuracy_7d=0.8, position_weight_pct=2.0)
    assert decide(bare, _holding(), "balanced").verdict == "HOLD"


def test_no_note_where_no_add_was_on_the_table():
    flat = decide(_signals(envelope_direction="FLAT", top_up_wait=WAIT), _holding(), "balanced")
    assert (flat.verdict, flat.notes, flat.top_up_wait) == ("HOLD", [], "")


@pytest.mark.parametrize("over, verdict", [
    (dict(unrealised_pnl_pct=-12.0), "EXIT"),
    (dict(unrealised_pnl_pct=40.0, confidence_trend=-0.5), "TRIM"),
])
def test_a_sale_is_the_same_with_or_without_the_buy(over, verdict):
    with_buy = decide(_signals(**over), _holding(), "balanced")
    without = decide(_signals(top_up_wait=WAIT, **over), _holding(), "balanced")
    assert with_buy.verdict == without.verdict == verdict
    assert (with_buy.triggers, with_buy.notes) == (without.triggers, without.notes)


# ---------------------------------------------------------------------------
# The whole chain: analysis, forecast, advisor pipeline, autopilot
# ---------------------------------------------------------------------------

def _latest(band: str, model: str):
    """The score history answering one analysis of long before any close."""
    row = {"run_at": "2026-01-05T05:00:00", "verdict": band,
           "report_json": json.dumps({"model_verdict": model})}
    return lambda self, ticker, before: row


def _unreadable(self, ticker, before: datetime):
    raise sqlite3.OperationalError("database is locked")


@pytest.mark.parametrize("history, verdict, bought", [
    (_latest("BUY", "BUY"), "ADD", [("TATAMOTORS", 2.0)]),
    (_latest("BUY", "NEUTRAL"), "HOLD", []),
    (_unreadable, "HOLD", []),
])
def test_the_daily_review_books_a_top_up_only_on_a_buy(
        market, fresh_db, monkeypatch, tmp_path, gate_mode, no_network,
        history, verdict, bought):
    gate_mode("enforce")
    monkeypatch.setattr(ScoreStore, "get_latest_before", history)

    _, _, advice, txns = _chain(market, monkeypatch, tmp_path, analysis_given=False)

    rec = advice["TATAMOTORS"]         # advised even when the history is unreadable
    assert rec.verdict == verdict and _buys(txns) == bought
    assert ("ADD_NEEDS_BUY" in rec.notes) == (verdict == "HOLD")
    assert bool(rec.top_up_wait) == (verdict == "HOLD")


def test_the_daily_review_asks_about_the_session_it_reviews(tmp_path, monkeypatch, gate_mode):
    """A re-run of a past day must read what that day's close could know: the
    pipeline asks for each holding as of the reviewed session, not today."""
    gate_mode("record")
    asked = []
    monkeypatch.setattr("core.discovery.candidates.top_up_wait",
                        lambda symbol, on: asked.append((symbol, on)) or "")
    _pipeline_day(tmp_path, monkeypatch, cand_price=500.0)
    assert asked and {on for _, on in asked} == {REVIEWED} and REVIEWED != date.today()
    assert "ACMESOLAR" in {symbol for symbol, _ in asked}
