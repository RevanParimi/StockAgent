"""
services/clients/request_attempts.py
====================================
SA-025 step B: count every search and market-data request where it is sent, in
the same `request_attempts` table as the model requests (llm_attempts.py).

- `sent` wraps one `requests.get` / `requests.post`: every Serper, Tavily,
  NewsAPI and mfapi request, the search shadow's search through OpenRouter.
- `count_curl_cffi` wraps the `curl_cffi` session class every yfinance and
  nsepython request leaves through (cookie, crumb, warm-up and the libraries'
  own second tries included); `count_nse` wraps the `nse` package's two request
  methods. The app installs both at startup, so a script run outside it counts
  neither.

`outcome` is how the request ended: `ok`, `http_429`, `timeout`, `network`,
`cancelled`, `error`, and for a search also `unreadable`, `body_error` or
`no_choices`. A search answer's own tokens, cost and `credits` are kept; NULL =
the provider did not say. yfinance's bulk download runs on threads of its own,
so its rows carry no run id.

Rules: the request and the answer (or exception) pass through unchanged, and
nothing here may stop a call. Of a request only the host and, for a model, its
name are stored: no path, query, header or search text.
"""
from __future__ import annotations

import asyncio
import functools
import logging
import re
import time
from urllib.parse import urlsplit

from services.clients import llm_attempts
from services.data.stores import log_store

logger = logging.getLogger(__name__)

_MARK = "_sa025_counted"
# `nse` reports a refused request only as ConnectionError("<url> 403: <reason>").
_NSE_STATUS = re.compile(r" (\d{3}): ")


def sent(kind: str, send, url: str, *, served_by: str | None = None, **kwargs):
    """`send(url, **kwargs)`, counted. Returns and raises exactly what it does."""
    started = time.monotonic()
    model = None
    if isinstance(kwargs.get("json"), dict):
        model = kwargs["json"].get("model")
    try:
        response = send(url, **kwargs)
    except BaseException as exc:
        _record(kind, url, started, exc=exc, model=model, served_by=served_by)
        raise
    _record(kind, url, started, response=response, model=model, served_by=served_by,
            read_body=kind == "search")
    return response


def count_market_requests() -> None:
    """Hook the two transports the market-data libraries use. Safe to call again."""
    count_curl_cffi()
    count_nse()


def count_curl_cffi(cls=None) -> None:
    """Wrap `request` of the `curl_cffi` session class. The class, not a
    session: yfinance makes a new session for every download and every Ticker,
    and nsepython keeps one of its own."""
    try:
        if cls is None:
            from curl_cffi.requests import Session as cls
        if cls.__dict__.get(_MARK):
            return
        request = cls.request

        @functools.wraps(request)
        def counted(self, method, url, *args, **kwargs):
            started = time.monotonic()
            try:
                response = request(self, method, url, *args, **kwargs)
            except BaseException as exc:
                _record("market", url, started, exc=exc)
                raise
            _record("market", url, started, response=response)
            return response

        cls.request = counted
        setattr(cls, _MARK, True)
    except Exception as exc:
        logger.warning("[request_attempts] Yahoo and nsepython requests NOT counted (SA-025): %s",
                       type(exc).__name__)


def count_nse(cls=None) -> None:
    """Wrap `_req` and `_download` of `nse.NSE`, which every client of it uses
    for its requests, the cookie request of a new client included."""
    try:
        if cls is None:
            from nse import NSE as cls
        if cls.__dict__.get(_MARK):
            return
        originals = {name: getattr(cls, name) for name in ("_req", "_download")}
        for name, original in originals.items():
            setattr(cls, name, _counted_nse(original))
        setattr(cls, _MARK, True)
    except Exception as exc:
        logger.warning("[request_attempts] NSE requests NOT counted (SA-025): %s",
                       type(exc).__name__)


def _counted_nse(original):
    @functools.wraps(original)
    def counted(self, url, *args, **kwargs):
        started = time.monotonic()
        try:
            result = original(self, url, *args, **kwargs)
        except BaseException as exc:
            refused = _NSE_STATUS.search(str(exc)) if isinstance(exc, ConnectionError) else None
            _record("market", url, started, exc=exc,
                    status=int(refused.group(1)) if refused else None)
            raise
        _record("market", url, started, response=result)   # a download's path has no status
        return result
    return counted


def _record(kind: str, url: str, started: float, *, response=None,
            exc: BaseException | None = None, status: int | None = None,
            model=None, served_by: str | None = None,
            read_body: bool = False) -> None:
    try:
        latency_ms = int((time.monotonic() - started) * 1000)
        if status is None:
            code = getattr(response, "status_code", None)
            status = code if isinstance(code, int) else None
        seen: dict = {}
        if status is not None and status >= 400:
            outcome = f"http_{status}"
        elif exc is not None:
            outcome = _exception_outcome(exc)
        else:
            outcome = "ok"
        if read_body and status is not None:
            body = llm_attempts.json_body(response)
            if body is not None:
                seen = llm_attempts.reported(body)
                seen["credits"] = _amount(body.get("credits"))
            seen.pop("served_by", None)
            if outcome == "ok":
                if body is None:
                    outcome = "unreadable"
                elif llm_attempts.holds_error(body):
                    outcome = "body_error"
                elif str(url).endswith("/chat/completions") and not body.get("choices"):
                    outcome = "no_choices"
        log_store.log_request_attempt(
            kind=kind, provider=urlsplit(str(url)).hostname or "unknown",
            outcome=outcome, latency_ms=latency_ms, status_code=status,
            model=llm_attempts.name_of(model), served_by=served_by, **seen)
    except Exception as failed:
        logger.warning("[request_attempts] request not counted (non-fatal): %s",
                       type(failed).__name__)


def _exception_outcome(exc: BaseException) -> str:
    """requests, curl_cffi and the builtins name their errors alike."""
    if isinstance(exc, asyncio.CancelledError) or not isinstance(exc, Exception):
        return "cancelled"
    names = " ".join(c.__name__ for c in type(exc).__mro__)
    if "Timeout" in type(exc).__name__ or "TimeoutError" in names.split():
        return "timeout"
    if "ConnectionError" in names or "DNSError" in names:
        return "network"
    return "error"


def _amount(value) -> float | None:
    number = isinstance(value, (int, float)) and not isinstance(value, bool)
    return float(value) if number and value >= 0 else None
