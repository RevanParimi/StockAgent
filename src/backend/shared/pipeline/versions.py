"""
src/backend/shared/pipeline/versions.py — what was running when a record was made (DATA-4).

One small stamp, kept on every analysis, forecast, deep dive and advice, so that
a change in the results can be set against a change in the product:

  code     the git commit Railway deployed; "" off Railway
  model    the reasoning model the analysis asks (settings.LLM_MODEL_REASONING)
  prompt   8 characters of a hash of the sector's analyst prompt and the
           aggregator's: it changes when their text does
  config   the switches that decide, by name and value

Example: {"code": "04907ed…", "model": "deepseek-v4.1-flash", "prompt": "9f2c41aa",
"config": {"decision_gate.mode": "enforce", …}}.

A record only: nothing reads it into a decision. A part that cannot be read is
"", and an old record without the stamp stays "not known"; nothing is guessed.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import logging
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Callable

logger = logging.getLogger(__name__)

_AGGREGATOR_PROMPTS = "backend.shared.prompts.signal_aggregator"


def _prompt_texts(module_name: str) -> dict[str, Any]:
    """The prompt text of a module: its upper-case names (`_VALUATION_JOB` too)
    that hold a text, or texts by key."""
    module = importlib.import_module(module_name)
    return {name: value for name, value in vars(module).items()
            if name.isupper() and isinstance(value, (str, dict, list, tuple))}


@lru_cache(maxsize=None)
def _prompt_version(sector: str) -> str:
    """Kept per process: the prompts are code, so they change only by a deploy."""
    from backend.shared.pipeline.unified_analyst import SECTOR_SPECS
    spec = SECTOR_SPECS.get(sector) or SECTOR_SPECS["generic"]
    texts = [_prompt_texts(spec.prompts_module), _prompt_texts(_AGGREGATOR_PROMPTS)]
    return hashlib.sha256(json.dumps(texts, sort_keys=True, default=str)
                          .encode("utf-8")).hexdigest()[:8]


def _code() -> str:
    from services.data.stores.job_outcomes import deploy_identity
    return deploy_identity()[1] or ""


def _model() -> str:
    from core.config import settings
    return str(settings.LLM_MODEL_REASONING or "")


def _config() -> dict[str, Any]:
    from backend.shared.config.settings.loader import cfg
    from backend.shared.pipeline import decision_gate as dg
    from core.config import settings
    return {
        "decision_gate.mode": dg.gate_mode(),
        "advisor.exit_rule": str(cfg("advisor.exit_rule", fallback="shadow") or ""),
        "rl.hard_bind_verdict_enabled": bool(settings.RL_HARD_BIND_VERDICT_ENABLED),
        "rl.learning_mode": str(settings.RL_LEARNING_MODE or ""),
    }


def _part(name: str, read: Callable[[], Any]) -> Any:
    try:
        return read()
    except Exception as exc:
        logger.warning("[versions] %s could not be read, left empty (non-fatal): %s", name, exc)
        return ""


def current(sector: str = "") -> dict[str, Any]:
    """What is running now, for a record about a stock of `sector` (a sector
    without a prompt of its own reads the generic one's). Never raises."""
    key = (sector or "").strip().lower()
    return {
        "code": _part("code", _code),
        "model": _part("model", _model),
        "prompt": _part("prompt", lambda: _prompt_version(key)),
        "config": _part("config", _config),
    }


def now_iso() -> str:
    """This moment with its zone (UTC), as DATA-4's new times are written."""
    return datetime.now(timezone.utc).isoformat()


def stamp(report: Any, sector: str = "") -> None:
    """Set `versions` and `made_at` on an analysis's report. Never raises: a
    missing stamp must not cost the analysis."""
    try:
        report.versions = current(sector)
        report.made_at = now_iso()
    except Exception as exc:
        logger.warning("[versions] report not stamped (non-fatal): %s", exc)
