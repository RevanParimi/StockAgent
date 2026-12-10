"""PR-012: each benched role runs the model the bench chose for it, and no other
role's model moves with it.

The event classifier shared `llm.model_bulk` with ten other modules and the
purchase sentence and the brief share `advisor.narrate_model`. The bench
measured three roles only, so a pick for one of them must not repoint the rest.
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

import services.clients.llm_client as llm
from core.config import settings
from core.delivery import brief
from core.events import classify as cl
from core.events.sources import SourceItem
from core.portfolio import explain
from scripts import role_bench

REPO = Path(__file__).resolve().parents[2]
_REAL_PURCHASE_CALL = explain._call_model      # tests/conftest.py stubs it in every test
EVENTS, BULK, NARRATE = "test/events-model", "test/bulk-model", "test/narrate-model"


@pytest.fixture()
def calls(monkeypatch):
    """Every request the three roles send, and every call they record, with each
    role's model set apart. `fail` makes the provider refuse."""
    seen = SimpleNamespace(sent=[], recorded=[], fail=False, answer="{}")

    class _Client:
        def with_options(self, **_k):
            return self

        class chat:
            class completions:
                @staticmethod
                def create(**kw):
                    seen.sent.append(kw["model"])
                    if seen.fail:
                        raise RuntimeError("refused")
                    return SimpleNamespace(
                        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
                        choices=[SimpleNamespace(message=SimpleNamespace(content=seen.answer))])

    monkeypatch.setattr(llm, "get_llm_client", lambda: _Client())
    monkeypatch.setattr(llm, "record_llm_call",
                        lambda caller, model, *a, **k: seen.recorded.append((caller, model)))
    monkeypatch.setattr(settings, "EVENTS_MODEL", EVENTS)
    monkeypatch.setattr(settings, "LLM_MODEL_BULK", BULK)
    monkeypatch.setattr(settings, "ADVISOR_NARRATE_MODEL", NARRATE)
    return seen


def _filing() -> SourceItem:
    return SourceItem(source_id="nse:1", source="nse_announcement", title="Wins an order",
                      text="The company has won an order.", url="https://example.test/1",
                      announcement_id="1", published_at="2026-12-09T10:00:00+05:30",
                      published_raw="09-Dec-2026 10:00:00")


def test_the_classifier_sends_stores_and_records_the_events_model(calls):
    calls.answer = json.dumps({"events": [{
        "item": 1, "about_company": True, "category": "order", "direction": "positive",
        "materiality": "medium", "what": "The company won an order."}]})
    out = cl.classify_items("AAA", "Triple A", [_filing()], fetched_at="2026-12-09T18:30:00+05:30")
    assert calls.sent == [EVENTS]
    assert calls.recorded == [(cl.CALLER, EVENTS)]
    assert [e.classifier for e in out.events] == [EVENTS]     # the store says which model typed it


def test_a_refused_classifier_call_is_recorded_under_the_events_model(calls):
    calls.fail = True
    out = cl.classify_items("AAA", "Triple A", [_filing()], fetched_at="2026-12-09T18:30:00+05:30")
    assert out.failed and not out.events
    assert calls.sent == [EVENTS] and calls.recorded == [(cl.CALLER, EVENTS)]


def test_the_bench_compares_with_the_models_the_three_roles_send(calls):
    """`decide` gates a model against today's, so "today's" must be what each
    call site really sends."""
    cl._call_llm("system", "user")
    _REAL_PURCHASE_CALL("system", "user")
    brief._call_narrator("prompt")
    events, purchase, morning = calls.sent
    assert role_bench.current_models() == {"events": events, "explain": purchase, "brief": morning}
    assert (events, purchase, morning) == (EVENTS, NARRATE, NARRATE)


@pytest.mark.parametrize("value, expected", [("", "x/bulk"), (None, "x/bulk"), ("x/own", "x/own")])
def test_an_empty_events_model_is_the_bulk_tier(monkeypatch, value, expected):
    """The rollback: `events.model: ""` gives the classifier the bulk tier again."""
    from backend.shared.config.settings import base, loader
    real = loader.cfg
    given = {"events.model": value, "llm.model_bulk": "x/bulk"}

    def cfg(path, *a, **k):
        return given[path] if path in given else real(path, *a, **k)

    monkeypatch.setattr(loader, "cfg", cfg)
    try:
        assert importlib.reload(base).EVENTS_MODEL == expected
    finally:
        monkeypatch.undo()
        importlib.reload(base)


def test_every_model_in_use_is_priced_and_the_code_defaults_match_the_config():
    """A model missing from `llm.cost_rates` is costed at the flat fallback, and a
    default that drifted from config.yaml prices differently when the file is absent."""
    from backend.shared.config.settings import base
    written = yaml.safe_load((REPO / "config.yaml").read_text(encoding="utf-8"))["llm"]["cost_rates"]
    assert {m: tuple(r) for m, r in written.items()} == base._DEFAULT_COST_RATES
    for model in (settings.LLM_MODEL_FAST, settings.LLM_MODEL_REASONING, settings.LLM_MODEL_BULK,
                  settings.EVENTS_MODEL, settings.ADVISOR_NARRATE_MODEL):
        assert model in settings.LLM_COST_RATES, model
