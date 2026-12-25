"""
tests/test_phase0_llm_migration.py
====================================
Phase 0 — LLM migration: Groq → OpenRouter + Qwen.

Verifies that:
  - No `groq` SDK imports remain in any agent file
  - All agents use the OpenAI-compatible client pointed at OpenRouter
  - settings.py exposes OPENROUTER_API_KEY and OPENROUTER_BASE_URL
  - The model is a Qwen variant (accuracy-first selection)
  - The orchestrator, signal_aggregator and feedback_agent all
    instantiate OpenAI (not Groq) clients
  - No GROQ_API_KEY references remain in settings

These tests run without making any real LLM calls.
"""

from __future__ import annotations

import importlib
import inspect
import pkgutil
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

AGENTS_DIR = Path(__file__).parent.parent.parent / "core" / "pipeline"
AGENT_FILES = [p for p in AGENTS_DIR.glob("*.py") if not p.name.startswith("__")]


# ---------------------------------------------------------------------------
# 1. No groq imports anywhere in the agents package
# ---------------------------------------------------------------------------

class TestNoGroqImports:
    @pytest.mark.parametrize("agent_file", AGENT_FILES, ids=lambda p: p.name)
    def test_no_groq_import_in_agent_files(self, agent_file: Path):
        source = agent_file.read_text(encoding="utf-8")
        assert "from groq" not in source, (
            f"{agent_file.name} still has 'from groq' import — must use openai SDK"
        )
        assert "import groq" not in source, (
            f"{agent_file.name} still has 'import groq' — must use openai SDK"
        )

    def test_no_groq_in_settings(self):
        settings_path = Path(__file__).parents[2] / "src" / "backend" / "shared" / "config" / "settings" / "base.py"
        source = settings_path.read_text(encoding="utf-8")
        assert "GROQ_API_KEY" not in source, "settings.py still references GROQ_API_KEY"
        assert "groq.com" not in source, "settings.py still references Groq base URL"


# ---------------------------------------------------------------------------
# 2. settings.py exposes correct OpenRouter config
# ---------------------------------------------------------------------------

class TestOpenRouterSettings:
    def test_openrouter_api_key_exists(self):
        from core.config import settings
        assert hasattr(settings, "OPENROUTER_API_KEY"), "OPENROUTER_API_KEY missing from settings"

    def test_openrouter_base_url_exists(self):
        from core.config import settings
        assert hasattr(settings, "OPENROUTER_BASE_URL"), "OPENROUTER_BASE_URL missing from settings"

    def test_openrouter_base_url_value(self):
        from core.config import settings
        assert "openrouter.ai" in settings.OPENROUTER_BASE_URL, (
            f"Expected openrouter.ai in base URL, got: {settings.OPENROUTER_BASE_URL}"
        )

    def test_model_is_approved_openrouter_slug(self):
        from core.config import settings
        assert any(fam in settings.LLM_MODEL_BULK.lower() for fam in ("qwen", "deepseek")), (
            f"Expected an approved OpenRouter model family (qwen/deepseek), "
            f"got: {settings.LLM_MODEL_BULK}"
        )

    def test_no_groq_api_key_attribute(self):
        from core.config import settings
        assert not hasattr(settings, "GROQ_API_KEY"), (
            "settings still has GROQ_API_KEY — remove it to avoid confusion"
        )


# ---------------------------------------------------------------------------
# 4. Orchestrator uses OpenAI client
# ---------------------------------------------------------------------------

class TestOrchestratorUsesOpenAI:
    # The orchestrator builds its client via get_llm_client() (in
    # base_orchestrator), which constructs services.clients.llm_client's
    # ObservedOpenAI (the SDK's OpenAI, observed: SA-035 step B) uncached — so
    # patching it there still intercepts self._llm. The
    # aggregator now lives in base_orchestrator, so it (not the migration shim)
    # is the seam to stub out.
    @patch("services.clients.llm_client.ObservedOpenAI")
    @patch("backend.shared.pipeline.base_orchestrator.SignalAggregator")
    def test_orchestrator_instantiates_openai(self, mock_agg, mock_openai_cls):
        mock_openai_cls.return_value = MagicMock()
        mock_agg.return_value = MagicMock()
        from core.pipeline.orchestrator import AutomobileAgentOrchestrator
        AutomobileAgentOrchestrator()
        mock_openai_cls.assert_called_once()

    @patch("services.clients.llm_client.ObservedOpenAI")
    @patch("backend.shared.pipeline.base_orchestrator.SignalAggregator")
    def test_orchestrator_uses_openrouter_url(self, mock_agg, mock_openai_cls):
        from core.config import settings
        mock_openai_cls.return_value = MagicMock()
        mock_agg.return_value = MagicMock()
        from core.pipeline.orchestrator import AutomobileAgentOrchestrator
        AutomobileAgentOrchestrator()
        _, kwargs = mock_openai_cls.call_args
        assert kwargs.get("base_url") == settings.OPENROUTER_BASE_URL


# ---------------------------------------------------------------------------
# 5. SignalAggregator uses OpenAI client
# ---------------------------------------------------------------------------

class TestSignalAggregatorUsesOpenAI:
    @patch("services.clients.llm_client.ObservedOpenAI")
    def test_signal_aggregator_instantiates_openai(self, mock_openai_cls):
        mock_openai_cls.return_value = MagicMock()
        from backend.shared.pipeline.signal_aggregator import SignalAggregator
        SignalAggregator()
        mock_openai_cls.assert_called_once()

    @patch("services.clients.llm_client.ObservedOpenAI")
    def test_signal_aggregator_uses_openrouter_url(self, mock_openai_cls):
        from core.config import settings
        mock_openai_cls.return_value = MagicMock()
        from backend.shared.pipeline.signal_aggregator import SignalAggregator
        SignalAggregator()
        _, kwargs = mock_openai_cls.call_args
        assert kwargs.get("base_url") == settings.OPENROUTER_BASE_URL


# ---------------------------------------------------------------------------
# 6. FeedbackAgent uses OpenAI client
# ---------------------------------------------------------------------------

class TestFeedbackAgentUsesOpenAI:
    # SA-035 step B: the agent takes its client from the one factory.
    @patch("services.clients.llm_client.ObservedOpenAI")
    def test_feedback_agent_instantiates_openai(self, mock_openai_cls):
        mock_openai_cls.return_value = MagicMock()
        from core.intelligence.rl.agents.feedback_agent import FeedbackAgent
        FeedbackAgent()
        mock_openai_cls.assert_called_once()


# ---------------------------------------------------------------------------
# 7. progress_callback wiring in orchestrator
# ---------------------------------------------------------------------------

class TestProgressCallback:
    def test_analyse_accepts_progress_callback_param(self):
        from core.pipeline.orchestrator import AutomobileAgentOrchestrator
        sig = inspect.signature(AutomobileAgentOrchestrator.analyse)
        assert "progress_callback" in sig.parameters, (
            "analyse() must accept progress_callback for WebSocket streaming"
        )

    def test_progress_callback_default_is_none(self):
        from core.pipeline.orchestrator import AutomobileAgentOrchestrator
        sig = inspect.signature(AutomobileAgentOrchestrator.analyse)
        default = sig.parameters["progress_callback"].default
        assert default is None
