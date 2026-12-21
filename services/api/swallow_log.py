"""One warning for an error an API handler swallows on purpose (FIX-068).

The handler keeps its fallback; this only leaves a trace. The line names the place, the
error's TYPE and, where there is one, the stock symbol. It never carries the exception's
text or any value: pydantic and JSON errors quote the input, and an input may be private.
"""
from __future__ import annotations

import logging


def error_type(error: BaseException | type[BaseException]) -> str:
    """The error's type name. Only an exception or its class is taken, never a string, so a
    caller cannot pass the exception's text by mistake."""
    return error.__name__ if isinstance(error, type) else type(error).__name__


def warn_swallowed(log: logging.Logger, where: str, error: BaseException | type[BaseException],
                   symbol: str | None = None, count: int | None = None) -> None:
    """Warn that `where` swallowed an error and used its fallback.

    `count` is for a loop over rows: warn once after it with how many failed and the first
    error's type, not once a row. Pass the exception's CLASS (`type(exc)`), not the exception, so
    the frame it came from is not kept alive.
    """
    parts = [f"[{where}] swallowed {error_type(error)}"]
    if count is not None:
        parts.append(f"({count} failed)")
    if symbol:
        parts.append(f"for {symbol}")
    parts.append("— carried on")
    log.warning(" ".join(parts))
