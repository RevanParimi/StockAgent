"""
services/clients/llm_attempts.py
================================
SA-025 step A: count every model request where it is sent.

`llm_calls` has one row for what a caller asked. The SDK retries a timeout, a
429 or a 5xx on its own, so one such row can be three requests (B-105). Here the
HTTP client's `send` is wrapped: one `request_attempts` row for each request
that leaves, with the run it belonged to, the SDK's retry number and what made
it retry, the latency, and the tokens and cost the provider itself reported.
What it did not report stays NULL (unknown): no price is assumed. A streamed
answer is read by the caller, so its tokens and cost are unknown here, its
latency is the time to the headers, and a stream that breaks later stays `ok`.
A redirect the HTTP client follows inside `send` is one row; a connection that
could not be made is a row for a request that did not arrive.

Rules:
- The request and the answer (or exception) pass through unchanged, and nothing
  here may stop a call: its own work is guarded.
- No header, URL path or query, prompt or answer is stored. From the request
  only the model's name and the SDK's retry number are read.
"""
from __future__ import annotations

import asyncio
import inspect
import json
import logging
import time
from contextvars import ContextVar

import httpx

from services.clients.llm_failures import sanitize
from services.data.stores import log_store

logger = logging.getLogger(__name__)

_RETRY_HEADER = "x-stainless-retry-count"
_MARK = "_sa025_counted"
_NAME_MAX = 100
# How the previous request of this thread or asyncio task ended, if badly.
_previous: ContextVar[str | None] = ContextVar("sa025_previous_attempt", default=None)


def count_requests(client) -> None:
    """Wrap the `send` of the SDK client's HTTP client. `with_options` copies
    share that HTTP client, so it is wrapped once. Should a later SDK refuse
    it, the client still works, uncounted, and says so."""
    try:
        http = client._client
        if getattr(http, _MARK, False):
            return
        send = http.send
        if inspect.iscoroutinefunction(send):
            async def counted(request, *args, **kwargs):
                sent = _start(request)
                try:
                    response = await send(request, *args, **kwargs)
                except BaseException as exc:
                    _finish(sent, exc=exc)
                    raise
                _finish(sent, response=response, streamed=bool(kwargs.get("stream")))
                return response
        else:
            def counted(request, *args, **kwargs):
                sent = _start(request)
                try:
                    response = send(request, *args, **kwargs)
                except BaseException as exc:
                    _finish(sent, exc=exc)
                    raise
                _finish(sent, response=response, streamed=bool(kwargs.get("stream")))
                return response
        http.send = counted
        setattr(http, _MARK, True)
    except Exception as exc:
        logger.warning("[llm_client] model requests NOT counted (SA-025): %s",
                       type(exc).__name__)


def _start(request) -> dict | None:
    try:
        attempt = int(request.headers.get(_RETRY_HEADER) or 0)
        try:
            model = json.loads(request.content).get("model")
        except (ValueError, AttributeError, httpx.RequestNotRead):
            model = None
        return {
            "provider": request.url.host or "unknown",
            "model": _name(model),
            "attempt": attempt,
            "retry_cause": (_previous.get() or "unknown") if attempt else None,
            "started": time.monotonic(),
        }
    except Exception as exc:
        logger.debug("[llm_client] request not read for counting: %s", type(exc).__name__)
        return None


def _finish(sent: dict | None, *, response=None, exc: BaseException | None = None,
            streamed: bool = False) -> None:
    if sent is None:
        return
    try:
        latency_ms = int((time.monotonic() - sent.pop("started")) * 1000)
        seen: dict = {}
        if exc is not None:
            outcome = _exception_outcome(exc)
        else:
            seen["status_code"] = response.status_code
            body = None if streamed else _json_body(response)
            if response.status_code >= 400:
                outcome = f"http_{response.status_code}"
            else:
                outcome = "ok" if streamed else _body_outcome(body, response)
            if body is not None:
                seen.update(_reported(body))
        _previous.set(None if outcome == "ok" else outcome)
        log_store.log_request_attempt(
            kind="model", outcome=outcome, latency_ms=latency_ms,
            streamed=streamed, **sent, **seen)
    except Exception as failed:
        logger.warning("[llm_client] request not counted (non-fatal): %s",
                       type(failed).__name__)


def _exception_outcome(exc: BaseException) -> str:
    if isinstance(exc, asyncio.CancelledError) or not isinstance(exc, Exception):
        return "cancelled"
    if isinstance(exc, httpx.TimeoutException):
        return "timeout"
    if isinstance(exc, httpx.TransportError):
        return "network"
    return "error"


def _json_body(response) -> dict | None:
    try:
        body = response.json()
    except (ValueError, httpx.ResponseNotRead):
        return None
    return body if isinstance(body, dict) else None


def _body_outcome(body: dict | None, response) -> str:
    """A 200 the caller cannot use is not `ok`."""
    if body is None:
        return "unreadable"
    if _holds_error(body):
        return "body_error"
    chat = response.request.url.path.endswith("/chat/completions")
    return "no_choices" if chat and not body.get("choices") else "ok"


def _holds_error(body: dict) -> bool:
    """OpenRouter's failure after generation began: a 200 with `error` in the
    body, or in a choice (see llm_failures)."""
    if body.get("error"):
        return True
    choices = body.get("choices")
    return isinstance(choices, list) and any(
        isinstance(c, dict) and (c.get("error") or c.get("finish_reason") == "error")
        for c in choices)


def _reported(body: dict) -> dict:
    """What the provider says about this request; absent means unknown."""
    usage = body.get("usage") if isinstance(body.get("usage"), dict) else {}
    cost = usage.get("cost")
    return {
        "served_by": _name(body.get("provider")),
        "input_tokens": _count(usage.get("prompt_tokens")),
        "output_tokens": _count(usage.get("completion_tokens")),
        "cost_usd": float(cost) if _is_number(cost) and cost >= 0 else None,
    }


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _count(value) -> int | None:
    return value if _is_number(value) and isinstance(value, int) and value >= 0 else None


def _name(value) -> str | None:
    return sanitize(value, _NAME_MAX) or None if isinstance(value, str) else None
