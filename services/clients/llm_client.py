"""
tools/llm_client.py
====================
Single factory for the OpenAI-compatible LLM client pointed at OpenRouter.

Every model call in the product goes through this factory, so the
provider/model can be swapped in one place via config. Token usage and cost
tracking is handled by tools/run_logger.py and record_llm_call below.

SA-035 step B: the clients it returns observe every chat completion
(services/clients/llm_failures.py). A failed call is classified (auth,
credits, rate_limit, network, invalid_output, other), logged once as
`[llm] CREDITS ...`, counted in the failure streak, and kept for the caller's
telemetry row; the first credits refusal of a day alerts the owner. What a
caller gets back, or the exception it sees, is unchanged.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import date, datetime, timezone
from pathlib import Path

from openai import AsyncOpenAI, OpenAI
from core.config import settings
from services.clients.llm_attempts import count_requests
from services.clients.llm_failures import failure_fields, observe_async, observe_sync

logger = logging.getLogger(__name__)
# LOG-1: on the volume, so a redeploy no longer erases it. Never pruned.
_LLM_LOG_DIR = Path(os.getenv("LOGS_DIR", "data/logs")) / "llm_log"


# OpenRouter extra_body for JSON-mode calls: disable upstream "thinking".
# 2026-07: OpenRouter silently rolled qwen3.7-max / qwen3.6-flash to snapshots
# that emit reasoning blocks by default. Reasoning burns the completion budget
# unpredictably, so json_object responses get truncated mid-string (the
# "Expecting value" / "Unterminated string" parse failures seen in prod).
# Structured-output calls gain nothing from emitted reasoning — disable it so
# output size is deterministic. Pass as `extra_body=JSON_MODE_EXTRA_BODY` on
# every chat.completions.create() that sets response_format=json_object.
JSON_MODE_EXTRA_BODY: dict = {"reasoning": {"enabled": False}}


def salvage_truncated_json(raw: str) -> dict:
    """
    Best-effort recovery of a partial top-level JSON object from `raw` when
    `json.loads(raw)` fails (e.g. the response was cut off mid-stream by a
    max_tokens cap).

    Strategy: walk the string tracking string/escape state and brace depth.
    Each time depth returns to 1 immediately after a `}` (i.e. a top-level
    key's object value has just fully closed), record that index as a
    candidate salvage point. Take the LAST such point, truncate the string
    there, close the top-level object. Returns {} if nothing salvageable
    (including on any error, or if `raw` doesn't even open a top-level `{`).

    Safe to call on valid, complete JSON too — callers only invoke this after
    `json.loads(raw)` has already failed.
    """
    if not raw:
        return {}

    depth = 0
    in_string = False
    escape = False
    last_complete_idx: int | None = None
    started = False

    for i, ch in enumerate(raw):
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue

        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
            started = True
        elif ch == "}":
            depth -= 1
            if started and depth == 1:
                # A top-level value's object just closed cleanly.
                last_complete_idx = i

    if last_complete_idx is None:
        return {}

    candidate = raw[: last_complete_idx + 1].rstrip()
    candidate = candidate.rstrip(",")
    candidate += "}"

    try:
        parsed = json.loads(candidate)
    except (json.JSONDecodeError, ValueError):
        return {}

    return parsed if isinstance(parsed, dict) else {}


def _observe_completions(client, observe) -> None:
    """Wrap the client's chat.completions.create. Should a later SDK refuse
    it, the client still works, unobserved, and says so: watching calls must
    never stop them."""
    try:
        completions = client.chat.completions
        completions.create = observe(completions.create)
    except Exception as exc:
        logger.warning("[llm_client] model calls NOT observed (SA-035 step B): %s",
                       type(exc).__name__)


class ObservedOpenAI(OpenAI):
    """OpenAI's sync client with every chat completion observed (SA-035 step
    B). The SDK builds a copy (`with_options`) with the instance's own class,
    so a copy is observed too."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        _observe_completions(self, observe_sync)
        count_requests(self)


class ObservedAsyncOpenAI(AsyncOpenAI):
    """The async client, observed the same way."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        _observe_completions(self, observe_async)
        count_requests(self)


def get_llm_client() -> OpenAI:
    """Return a configured sync OpenAI client pointed at OpenRouter."""
    return ObservedOpenAI(
        api_key=settings.OPENROUTER_API_KEY,
        base_url=settings.OPENROUTER_BASE_URL,
        timeout=settings.LLM_TIMEOUT_SECONDS,
    )


def get_async_llm_client() -> AsyncOpenAI:
    """Return a configured async OpenAI client pointed at OpenRouter."""
    return ObservedAsyncOpenAI(
        api_key=settings.OPENROUTER_API_KEY,
        base_url=settings.OPENROUTER_BASE_URL,
        timeout=settings.LLM_TIMEOUT_SECONDS,
    )


def record_llm_call(
    caller: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    latency_ms: int,
    success: bool,
    *,
    error_class: str | None = None,
    status_code: int | None = None,
) -> None:
    """Record one LLM call: permanent SQLite archive (data/telemetry.db, on the
    Railway volume — survives deploys) + a JSONL line under
    data/logs/llm_log/ (on the volume since LOG-1; kept for local tooling).
    Never raises.

    SA-035 step B: a failed call stores its class and status. A caller that
    knows the class names it (`error_class="invalid_output"` for an answer it
    could not parse); otherwise the class is the one the factory's observer
    saw for this call, else `other`. The failure streak (AUD-039) is fed by
    the observer, once per call, not here."""
    try:
        error_class, status_code = failure_fields(success, error_class, status_code)
    except Exception as exc:
        logger.debug("[llm_client] failure class unread (non-fatal): %s", type(exc).__name__)
        error_class, status_code = (None, None) if success else ("other", None)
    try:
        from services.data.stores.log_store import log_llm_call
        log_llm_call(caller, model, input_tokens, output_tokens, latency_ms, success,
                     error_class=error_class, status_code=status_code)
    except Exception as exc:
        logger.warning("[llm_client] telemetry DB write failed (non-fatal): %s", exc)
    try:
        _LLM_LOG_DIR.mkdir(parents=True, exist_ok=True)
        log_path = _LLM_LOG_DIR / f"{date.today().isoformat()}.jsonl"
        entry = json.dumps({
            "ts":            datetime.now(timezone.utc).isoformat(),
            "caller":        caller,
            "model":         model,
            "input_tokens":  input_tokens,
            "output_tokens": output_tokens,
            "latency_ms":    latency_ms,
            "success":       success,
            "error_class":   error_class,
            "status_code":   status_code,
        })
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(entry + "\n")
    except Exception as exc:
        logger.warning("[llm_client] telemetry write failed (non-fatal): %s", exc)
