"""
services/data/fetchers/serper_errors.py
=======================================
SA-035 step C: why a Serper search failed, on one labelled log line, so that
spent credits read differently from a network fault.

Before this step a web search logged "Serper search failed" for every cause,
and the news search called every HTTP 400 "exhausted". What the search returns
to its caller is unchanged here; only what is logged is new. What is left on the
account is the daily balance read's job (core/ops/provider_budget.py).

Classes:
    credits         402, or a 4xx whose message names credits. What a key with
                    nothing left answers has not been seen from here ("Not
                    enough credits" with a 400 is what others report), so a 400
                    that does not name credits is `other`, with Serper's
                    message quoted.
    auth            401 or 403. A wrong key answered 403 "Unauthorized." (read
                    in production, 29 Nov 2026).
    rate_limit      429.
    network         no answer: a timeout, or a failed or broken connection;
                    408 and 504.
    invalid_output  an answer that cannot be read.
    other           everything else.

One line per failed search, ERROR for credits and auth, WARNING otherwise:
    [serper] CREDITS class=credits status=400 search=news query='...': Not enough credits (...)
The upper-case label is for a person; the lower-case `class=` keeps each class
its own operations-backlog issue (SA-011), as step B's [llm] line does.

What is quoted is Serper's own message, with the key removed. For anything that
is not Serper's answer only the error's class name is logged: the text of a
requests error can carry a request header, and with it the key. An `other` error
that requests did not raise is a fault in this code, so its line carries the
traceback; a UnicodeError, raised while the header is being built, does not.

This module imports only the standard library and requests, so every Serper
caller can import it at module level.
"""
from __future__ import annotations

import logging
import re

import requests

logger = logging.getLogger(__name__)

CREDITS = "credits"
AUTH = "auth"
RATE_LIMIT = "rate_limit"
NETWORK = "network"
INVALID_OUTPUT = "invalid_output"
OTHER = "other"

MESSAGE_MAX = 160

NEXT_STEP = {
    CREDITS: "buy credits at serper.dev; the daily balance read shows what is left",
    AUTH: "check SERPER_API_KEY: the key is missing, wrong or disabled",
    RATE_LIMIT: "Serper is rate limiting",
    NETWORK: "no answer from Serper: a timeout or a connection fault",
    INVALID_OUTPUT: "the answer could not be read",
    OTHER: "Serper refused or failed the search",
}

_CREDITS_RE = re.compile(r"\bcredits?\b", re.IGNORECASE)
_NO_ANSWER = (requests.Timeout, requests.ConnectionError,
              requests.exceptions.ChunkedEncodingError, TimeoutError, ConnectionError)


def _message(response, key: str | None) -> str:
    """Serper's own message from an error answer, the key removed, on one line."""
    try:
        body = response.json()
    except ValueError:                           # not JSON: quote the text
        body = None
    text = body.get("message") if isinstance(body, dict) else None
    text = str(text or getattr(response, "text", "") or "")
    if key:
        text = text.replace(key, "<key>")        # before the cut, so none of it survives
    return " ".join(text.split())[:MESSAGE_MAX] or "no message"


def _status_class(status: int, message: str) -> str:
    if status == 402 or (400 <= status < 500 and _CREDITS_RE.search(message)):
        return CREDITS
    if status in (401, 403):
        return AUTH
    if status == 429:
        return RATE_LIMIT
    if status in (408, 504):
        return NETWORK
    return OTHER


def classify(exc: BaseException, key: str | None = None) -> tuple[str, int | None, str]:
    """(class, HTTP status or None, what may be logged) for one failed call."""
    if isinstance(exc, requests.HTTPError):
        response = exc.response
        status = getattr(response, "status_code", None)
        if status is None:
            return OTHER, None, type(exc).__name__
        message = _message(response, key)
        return _status_class(int(status), message), int(status), message
    if isinstance(exc, _NO_ANSWER):
        return NETWORK, None, type(exc).__name__
    # requests' own JSONDecodeError is a RequestException and a ValueError; its
    # other ValueErrors (a bad header or URL) are not the answer's fault, nor is
    # a UnicodeError (a key that cannot go into a header: nothing was sent).
    if isinstance(exc, requests.exceptions.JSONDecodeError) or (
            isinstance(exc, ValueError)
            and not isinstance(exc, (requests.RequestException, UnicodeError))):
        return INVALID_OUTPUT, None, type(exc).__name__
    return OTHER, None, type(exc).__name__


def log_serper_failure(exc: BaseException, *, search: str, query: str,
                       key: str | None = None) -> str:
    """Log one failed Serper search (`search`: web, news or macro) and return
    its class. Never raises: it runs inside `except` blocks on the search
    path."""
    try:
        error_class, status, detail = classify(exc, key)
        # Not for a requests error or a UnicodeError: both can quote the header.
        unexpected = error_class == OTHER and not isinstance(
            exc, (requests.RequestException, UnicodeError))
        logger.log(
            logging.ERROR if error_class in (CREDITS, AUTH) else logging.WARNING,
            "[serper] %s class=%s status=%s search=%s query=%r: %s (%s)",
            error_class.upper(), error_class, "none" if status is None else status,
            search, query, detail, NEXT_STEP[error_class],
            exc_info=exc if unexpected else None)
        return error_class
    except Exception as err:
        logger.warning("[serper] a failed %s search was not classified (non-fatal): %s",
                       search, type(err).__name__)
        return OTHER
