"""MODEL-1: a tier or role runs DeepSeek V4.1 Flash 1214 only where its own gate
passed (docs/planning/PI-2026-09/evidence/MODEL-1.md), and the code's defaults say
the same as config.yaml, so a missing file or a broken settings import does not
bring an older model back.
"""
from __future__ import annotations

import importlib
import importlib.util
from pathlib import Path

import pytest
import yaml

from core.config import settings

REPO = Path(__file__).resolve().parents[2]
CONFIG = yaml.safe_load((REPO / "config.yaml").read_text(encoding="utf-8"))
NEW = "deepseek/deepseek-v4.1-flash-1214"
TIERS = {"LLM_MODEL_FAST": "model_fast", "LLM_MODEL_REASONING": "model_reasoning",
         "LLM_MODEL_BULK": "model_bulk"}


def test_each_role_runs_the_model_its_gate_chose():
    assert settings.LLM_MODEL_FAST == NEW                  # shock check and chat
    assert settings.ADVISOR_NARRATE_MODEL == NEW           # role bench of 15 Dec
    assert settings.EVENTS_MODEL == NEW                    # role bench of 15 Dec
    # Reasoning failed on the whole chain: 1214's analyst scores lower, so other stocks are bought.
    assert settings.LLM_MODEL_REASONING == "xiaomi/mimo-v2.6-pro"
    # Bulk failed on the weekly distillation: 1214's answers run past its token limit.
    assert settings.LLM_MODEL_BULK == "deepseek/deepseek-v4-flash"


def test_the_code_defaults_name_the_models_of_the_config(monkeypatch):
    from backend.shared.config.settings import base, loader
    real = loader.cfg

    def no_file(path, *args, **kwargs):
        return kwargs["fallback"] if path.startswith("llm.model_") else real(path, *args, **kwargs)

    monkeypatch.setattr(loader, "cfg", no_file)
    try:
        importlib.reload(base)
        assert {n: getattr(base, n) for n in TIERS} == {n: CONFIG["llm"][k] for n, k in TIERS.items()}
    finally:
        monkeypatch.undo()
        importlib.reload(base)


def test_the_chat_without_its_settings_uses_the_same_two_models(monkeypatch):
    """The module's own literals, reached when the settings import fails."""
    from services.api.routes import ui_data as ui
    shared = importlib.import_module("backend.shared.config")
    real = shared.settings

    class Broken:
        def __getattr__(self, name):
            if name == "LLM_MODEL_FAST":
                raise ValueError("no settings")
            return getattr(real, name)

    monkeypatch.setattr(shared, "settings", Broken())
    spec = importlib.util.spec_from_file_location(ui.__name__, ui.__file__)
    copy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(copy)
    assert (copy._CHAT_MODEL, copy._CHAT_FALLBACK_MODEL) == (ui._CHAT_MODEL, ui._CHAT_FALLBACK_MODEL)


def test_the_chat_falls_back_to_another_vendor():
    from services.api.routes import ui_data as ui
    first, second = (m.split("/")[0] for m in (ui._CHAT_MODEL, ui._CHAT_FALLBACK_MODEL))
    assert first != second


@pytest.mark.parametrize("tokens, expected", [((7440, 2957), 0.00052577), ((0, 0), 0.0)])
def test_the_new_model_costs_its_list_price(tokens, expected):
    # list price of 23 Dec 2026: 7440 x 0.019 + 2957 x 0.13, in millionths
    assert settings.llm_cost_usd(NEW, *tokens) == pytest.approx(expected)
