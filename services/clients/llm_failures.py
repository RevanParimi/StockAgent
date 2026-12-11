"""
services/clients/llm_failures.py
================================
SA-035 step B: say what a failed model call was, once, where every model call
passes (the client factory in services/clients/llm_client.py).

In September the OpenRouter balance fell to $0.97. Large requests were refused
with 402 while small ones went through, the logs said only
"[agent] API error: Error code: 402 ...", `llm_calls` stored success 0 with no
reason, and any success reset the ten-in-a-row failure streak, so nothing told
the owner. This module names each failure's class, logs one labelled line for
it, keeps the class for the caller's telemetry row, feeds the streak with
every call's outcome, and sends the owner one alert on the first credits
refusal of a day (core.delivery.ops_alerts.alert_llm_credits).

Classes (OpenRouter's documented errors, read 29 Nov 2026):

    credits         402: the account or key has too few credits, including
                    the in-flight budget form ("would exceed your available
                    credits given your current in-flight requests") and the
                    "requires more credits, or fewer max_tokens ... can only
                    afford N" form. A 403 whose metadata names a limit_source
                    (the key's own limit, a workspace or guardrail budget is
                    spent). Any other status whose message says the credits
                    ran out.
    auth            401, and any other 403 (permission): the key is missing,
                    wrong or disabled.
    rate_limit      429.
    network         no answer: a timeout or a failed connection; 408 and 504.
    invalid_output  an answer that could not be read: the SDK's own response
                    validation; a caller that cannot parse the model's JSON
                    reports it (record_llm_call(error_class=...)).
    other           everything else: 400, 404, 5xx, a moderation 403, an
                    answer with no choices, an unexpected exception.

Where the provider puts a failure:

    status     an HTTP error status: the SDK raises it.
    body       an HTTP 200 whose body holds the error. OpenRouter reports a
               failure that happens after generation started this way: a body
               with only `error` and no choices, or a choice whose
               finish_reason is "error" with its own `error`. The SDK returns
               it as an ordinary answer.
    transport  no answer at all (a timeout, a refused connection).

Rules:
- The observer never changes what a caller gets: the same answer or the same
  exception, unchanged. Its own work is guarded and never raises, and it never
  waits on delivery (the credits alert goes out on its own thread).
- One labelled line per failure: `[llm] CREDITS class=credits status=402 ...`.
  The upper-case label is for a person reading the log. The lower-case
  `class=` keeps each class its own error-backlog issue (SA-011's template
  masks unknown upper-case words).
- No key or token is logged, stored or alerted: provider messages are
  redacted and cut to 200 characters; for an exception that is not the
  provider's, only its class name is kept.
- The last failure is kept per thread and per asyncio task (a ContextVar) for
  at most two minutes. Each call clears it when it starts, so a caller that
  records right after its call reads that call's failure and no other.
"""
from __future__ import annotations

import functools
import json
import logging
import re
import time
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Callable

logger = logging.getLogger(__name__)

AUTH = "auth"
CREDITS = "credits"
RATE_LIMIT = "rate_limit"
NETWORK = "network"
INVALID_OUTPUT = "invalid_output"
OTHER = "other"
CLASSES = (AUTH, CREDITS, RATE_LIMIT, NETWORK, INVALID_OUTPUT, OTHER)

STATUS = "status"
BODY = "body"
TRANSPORT = "transport"
OUTPUT = "output"

# Credits and auth need someone to act; the rest pass or are retried.
_LEVEL = {CREDITS: logging.ERROR, AUTH: logging.ERROR}

NEXT_STEP = {
    CREDITS: ("add credits at openrouter.ai/settings/credits, or raise this key's "
              "limit at openrouter.ai/settings/keys"),
    AUTH: "check OPENROUTER_API_KEY: the key is missing, wrong or disabled",
    RATE_LIMIT: "the provider is rate limiting; the call is retried or fails",
    NETWORK: "no answer from the provider (timeout or connection)",
    INVALID_OUTPUT: "the answer could not be read",
    OTHER: "the provider refused or failed the call",
}

# The phrases OpenRouter uses when the credits are short, whatever the status.
_CREDITS_RE = re.compile(
    r"can only afford|requires more credits|insufficient credits?|add (?:more )?credits"
    r"|out of credits|negative credit|exceed your available credits|credit limit")
# A 403 is a permission refusal unless it names a spent limit or budget.
_LIMIT_403_RE = re.compile(r"key limit|budget|spend limit|limit exceeded|limit reached")
_KEY_RE = re.compile(r"sk-[A-Za-z0-9_\-]{6,}")
_BEARER_RE = re.compile(r"(?i)\bbearer\s+\S+")
_REASON_RE = re.compile(r"[^a-z0-9_]")

MESSAGE_MAX = 200
MAX_AGE_S = 120.0


@dataclass(frozen=True)
class LLMFailure:
    """One failed model call, as recorded: no key, no request, no answer."""
    error_class: str
    status: int | None      # the HTTP status, or a body error's code
    where: str              # status | body | transport | output
    message: str            # redacted, at most MESSAGE_MAX characters
    reason: str | None      # the provider's metadata reason or limit source
    model: str | None
    at: float = field(default_factory=time.monotonic, compare=False)


_last: ContextVar[LLMFailure | None] = ContextVar("sa035_last_llm_failure", default=None)


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------

def sanitize(text: Any, limit: int = MESSAGE_MAX) -> str:
    """Provider text with any key or bearer token removed, on one line, cut
    to `limit` characters."""
    s = str(text or "")
    try:
        from core.config import settings
        key = str(getattr(settings, "OPENROUTER_API_KEY", "") or "")
    except ImportError:
        key = ""
    if len(key) >= 8:
        s = s.replace(key, "[key]")
    s = _KEY_RE.sub("[key]", s)
    s = _BEARER_RE.sub("Bearer [key]", s)
    return " ".join(s.split())[:limit]


def _int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


def _reason(metadata: Any) -> str | None:
    if not isinstance(metadata, dict):
        return None
    for key in ("reason", "limit_source", "error_type"):
        value = metadata.get(key)
        if isinstance(value, str) and value.strip():
            return _REASON_RE.sub("_", value.strip().lower())[:60]
    return None


def class_for(status: int | None, message: str | None, metadata: Any = None) -> str:
    """The class of a provider error from its status, message and metadata."""
    text = (message or "").lower()
    meta = metadata if isinstance(metadata, dict) else {}
    names_limit = bool(meta.get("limit_source"))
    if status == 402:
        return CREDITS
    if status == 401:
        return AUTH
    if status == 429:
        return RATE_LIMIT
    if status == 403:
        if names_limit or _CREDITS_RE.search(text) or _LIMIT_403_RE.search(text):
            return CREDITS
        if meta.get("reasons") or meta.get("flagged_input"):
            return OTHER                 # a moderation refusal, not the key
        return AUTH
    if status in (408, 504):
        return NETWORK
    if names_limit or _CREDITS_RE.search(text):
        return CREDITS
    return OTHER


def _from_error_object(err: dict, where: str, model: str | None,
                       status: int | None = None) -> LLMFailure:
    code = _int(err.get("code"))
    status = status if status is not None else code
    message = err.get("message")
    message = message if isinstance(message, str) else ""
    metadata = err.get("metadata")
    return LLMFailure(class_for(status, message, metadata), status, where,
                      sanitize(message), _reason(metadata), model)


def classify_exception(exc: BaseException, model: str | None = None) -> LLMFailure:
    """The failure an exception from a model call stands for."""
    import openai
    if isinstance(exc, openai.APIStatusError):
        body = exc.body
        err = body if isinstance(body, dict) else {}
        if isinstance(err.get("error"), dict):     # a body the SDK did not unwrap
            err = err["error"]
        if not isinstance(err.get("message"), str):
            err = {**err, "message": getattr(exc, "message", "") or ""}
        return _from_error_object(err, STATUS, model, status=_int(exc.status_code))
    if isinstance(exc, openai.APIResponseValidationError):
        return LLMFailure(INVALID_OUTPUT, _int(getattr(exc, "status_code", None)), BODY,
                          "the answer did not match the expected shape", None, model)
    if isinstance(exc, openai.APITimeoutError):
        return LLMFailure(NETWORK, None, TRANSPORT, "timed out", None, model)
    if isinstance(exc, openai.APIConnectionError):
        return LLMFailure(NETWORK, None, TRANSPORT, "no connection", None, model)
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return LLMFailure(NETWORK, None, TRANSPORT, type(exc).__name__, None, model)
    if isinstance(exc, json.JSONDecodeError):
        return LLMFailure(INVALID_OUTPUT, None, BODY, "the answer was not JSON", None, model)
    # Not the provider's error: only the class name, never its text.
    return LLMFailure(OTHER, None, TRANSPORT, type(exc).__name__, None, model)


def _extra(obj: Any, key: str) -> Any:
    extra = getattr(obj, "model_extra", None)
    return extra.get(key) if isinstance(extra, dict) else None


def classify_response(response: Any, model: str | None = None) -> LLMFailure | None:
    """The failure an HTTP 200 answer holds in its body, or None. Only a chat
    completion is read; anything else (a stream, a raw response) is left
    alone."""
    from openai.types.chat import ChatCompletion
    if not isinstance(response, ChatCompletion):
        return None
    err = _extra(response, "error")
    if isinstance(err, dict):
        return _from_error_object(err, BODY, model)
    choices = getattr(response, "choices", None)
    if not choices:
        return LLMFailure(OTHER, None, BODY, "an answer with no choices", None, model)
    for choice in choices:
        if getattr(choice, "finish_reason", None) == "error":
            err = _extra(choice, "error")
            if isinstance(err, dict):
                return _from_error_object(err, BODY, model)
            return LLMFailure(OTHER, None, BODY, "a choice ended in error", None, model)
    return None


# ---------------------------------------------------------------------------
# The last failure, for the caller's telemetry row
# ---------------------------------------------------------------------------

def last_failure(max_age_s: float = MAX_AGE_S) -> LLMFailure | None:
    """The failure of the latest model call in this thread or task, if it
    failed less than `max_age_s` ago."""
    failure = _last.get()
    if failure is None or time.monotonic() - failure.at > max_age_s:
        return None
    return failure


def take_failure(max_age_s: float = MAX_AGE_S) -> LLMFailure | None:
    """last_failure(), and forget it: one failure names one record."""
    failure = last_failure(max_age_s)
    _last.set(None)
    return failure


def failure_fields(success: bool, error_class: str | None,
                   status_code: int | None) -> tuple[str | None, int | None]:
    """The (error_class, status_code) a telemetry row stores. A success has
    neither. A failure keeps what its caller named; otherwise the failure the
    observer saw for this call; otherwise `other`, status unknown. The kept
    failure is forgotten either way."""
    seen = take_failure()
    if success:
        return None, None
    if error_class is not None:
        cls = error_class if error_class in CLASSES else OTHER
        return cls, _int(status_code)
    if seen is not None:
        return seen.error_class, seen.status
    return OTHER, _int(status_code)


# ---------------------------------------------------------------------------
# Observing calls
# ---------------------------------------------------------------------------

def _label_line(failure: LLMFailure, caller: str | None = None) -> None:
    who = f" caller={caller}" if caller else ""
    why = f" reason={failure.reason}" if failure.reason else ""
    logger.log(
        _LEVEL.get(failure.error_class, logging.WARNING),
        "[llm] %s class=%s status=%s where=%s model=%s%s%s: %s (%s)",
        failure.error_class.upper(), failure.error_class,
        failure.status if failure.status is not None else "none", failure.where,
        failure.model or "unknown", who, why, failure.message or "no message",
        NEXT_STEP.get(failure.error_class, NEXT_STEP[OTHER]))


def _feed_streak(success: bool) -> None:
    try:
        from core.delivery.ops_alerts import record_llm_result
        record_llm_result(success)
    except Exception as exc:
        logger.debug("[llm] failure streak not fed (non-fatal): %s", type(exc).__name__)


def _record_health(ok: bool, error_class: str | None = None) -> None:
    """SA-040: count this call for `openrouter`. Never raises."""
    try:
        from services.data.stores.source_health import record_source_result
        record_source_result("openrouter", ok, error_class)
    except Exception as exc:
        logger.debug("[llm] source health not recorded (non-fatal): %s", type(exc).__name__)


def note_failure(failure: LLMFailure) -> None:
    """A failed call, seen by the observer: keep it for the caller's row, log
    its line, count it in the streak, and alert on credits. Never raises."""
    _last.set(failure)
    try:
        _label_line(failure)
    except Exception as exc:
        logger.debug("[llm] label line failed (non-fatal): %s", type(exc).__name__)
    _feed_streak(False)
    _record_health(False, failure.error_class)
    if failure.error_class == CREDITS:
        try:
            from core.delivery.ops_alerts import alert_llm_credits
            alert_llm_credits(failure)
        except Exception as exc:
            logger.warning("[llm] credits alert not raised (non-fatal): %s",
                           type(exc).__name__)


def note_invalid_output(caller: str, model: str | None, detail: str) -> None:
    """A caller's answer that could not be read (the call itself succeeded):
    its labelled line only. It is not the provider failing, so the streak and
    the alerts are left alone. Never raises."""
    try:
        _label_line(LLMFailure(INVALID_OUTPUT, None, OUTPUT, sanitize(detail), None, model),
                    caller=caller)
    except Exception as exc:
        logger.debug("[llm] label line failed (non-fatal): %s", type(exc).__name__)


def _model_of(kwargs: dict) -> str | None:
    model = kwargs.get("model")
    return model if isinstance(model, str) else None


def _after_exception(exc: BaseException, kwargs: dict) -> None:
    try:
        note_failure(classify_exception(exc, _model_of(kwargs)))
    except Exception as err:
        logger.debug("[llm] failure not classified (non-fatal): %s", type(err).__name__)


def _after_response(response: Any, kwargs: dict) -> None:
    try:
        failure = classify_response(response, _model_of(kwargs))
        if failure is None:
            _feed_streak(True)
            _record_health(True)
        else:
            note_failure(failure)
    except Exception as err:
        logger.debug("[llm] answer not inspected (non-fatal): %s", type(err).__name__)


def observe_sync(create: Callable) -> Callable:
    """`create` with every outcome observed; what it returns or raises is
    passed on unchanged."""
    @functools.wraps(create)
    def create_observed(*args, **kwargs):
        _last.set(None)
        try:
            response = create(*args, **kwargs)
        except Exception as exc:
            _after_exception(exc, kwargs)
            raise
        _after_response(response, kwargs)
        return response

    create_observed.sa035_observed = True
    return create_observed


def observe_async(create: Callable) -> Callable:
    """The async form of observe_sync. A cancelled call is not a failure (it
    is a BaseException, not caught here)."""
    @functools.wraps(create)
    async def create_observed(*args, **kwargs):
        _last.set(None)
        try:
            response = await create(*args, **kwargs)
        except Exception as exc:
            _after_exception(exc, kwargs)
            raise
        _after_response(response, kwargs)
        return response

    create_observed.sa035_observed = True
    return create_observed
