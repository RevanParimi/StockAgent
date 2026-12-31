"""
services/data/fetchers/close_verifier.py
=========================================
NSE official close cross-check for RL scoring paths.

The RL loop's most important inputs — the daily actual close (daily_review
scoring) and the re-forecast base close (generate_forecast) — come solely
from yfinance (get_price_history), an unofficial scraper that has served the
WRONG COMPANY's price under symbol-cache poisoning (e.g. MARUTI returning a
~131 quote instead of ~13000) and has regular outage days.

get_verified_close() cross-checks the yfinance close against NSE's official
EOD close (NSE.fetch_equity_historical_data — the "Next API" historical
endpoint, which remains reliable even when NSE's quote-equity endpoint 403s).

Logic (gated by settings.CLOSE_VERIFY_ENABLED):
  1. Fetch yfinance close (via get_price_history — same helper callers use today).
  2. Fetch NSE official close (an answer with a close is day-cached
     in-process; a failed ask is asked again, at most _NSE_ASKS_PER_DAY
     asks for each ticker and date in a day: FIX-037).
  3. Both present, within CLOSE_VERIFY_TOLERANCE_PCT  -> (yfinance_close, "agree")
     Both present, beyond tolerance                   -> (nse_close, "nse") + WARNING
  4. yfinance missing, NSE present  -> (nse_close, "nse")
     NSE missing, yfinance present  -> (yfinance_close, "yfinance")
     both missing                   -> (None, "none")
  5. Flag off -> pure yfinance passthrough (yfinance_close, "yfinance"), NSE never called.

NEVER raises.
"""

from __future__ import annotations

import logging
import math
import threading
from datetime import date, timedelta

from core.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# In-process daily cache for NSE closes — avoids hammering NSE for every
# ticker on every call within the same process/day.
# ---------------------------------------------------------------------------

# { "YYYY-MM-DD": { "TICKER:target": (close, bar_date) | asks } }
#   (close, bar_date)  the day's answer: a close, and the session of the NSE
#                      row it came from (SA-003: a close carried forward from
#                      an earlier session must be recognisable as such).
#   asks               FIX-037: the asks made so far that brought no close. A
#                      failure is not the day's answer: a later caller asks
#                      NSE again, up to _NSE_ASKS_PER_DAY asks in all for the
#                      ticker and date that day, then gets (None, None).
# Example: the 16:30 review's ask times out; the portfolio run minutes later,
# in the same process, asks again and prices the holding on NSE's close.
_NSE_CLOSE_CACHE: dict[str, dict[str, tuple[float | None, date | None] | int]] = {}
# Two asks: the review's, and the portfolio run's after it. An ask is one or two
# NSE requests (cookies, then the history) with the client's 15 s timeout, so
# an NSE that hangs all day adds at most one ask, 15 to 30 s, for each ticker
# and date a process prices; one that refuses at once adds about a second.
_NSE_ASKS_PER_DAY = 2
_NSE_CACHE_LOCK = threading.Lock()   # an ask is counted before it is made


def _today_key() -> str:
    return date.today().isoformat()


# ---------------------------------------------------------------------------
# Individual fetchers
# ---------------------------------------------------------------------------

def _sanitize(close: float | None) -> float | None:
    """NaN/inf/non-positive closes are data failures, not prices — a NaN last
    row from yfinance (RISHABH 2026-07-18) passed the `is None` guard in
    generate_forecast and was saved into an envelope as base_close=nan."""
    if close is None or not math.isfinite(close) or close <= 0:
        return None
    return close


def _fetch_yfinance_close(ticker: str) -> float | None:
    """Most recent close via the existing yfinance/C++ fetcher. Never raises."""
    try:
        from core.intelligence.algorithms.indicators.fetcher import get_price_history
        df = get_price_history(ticker, years=1)
        if df.empty:
            return None
        close = df["Close"]                     # FIX-001: no squeeze() (one bar -> scalar)
        if hasattr(close, "columns"):           # multi-level columns — take first
            close = close.iloc[:, 0]
        return _sanitize(float(close.iloc[-1]))  # a NaN last row stays a failure
    except Exception as exc:
        logger.debug("[close_verifier] yfinance close fetch failed for %s: %s", ticker, exc)
        return None


def _fetch_nse_close(ticker: str, target_date: date | None = None) -> float | None:
    """Official NSE EOD close via NSE.fetch_equity_historical_data.

    With target_date=None, returns the most recent available close. With a
    target_date, returns the close for that specific trading date (falling
    back to the most recent prior trading day within the lookback window).

    Uses the "Next API" historical endpoint, which has remained reliable even
    when NSE's quote-equity endpoint returns 403. An answer with a close is
    day-cached in-process per (ticker, target_date); a failure is not (FIX-037,
    `_fetch_nse_session`). Never raises.
    """
    return _fetch_nse_session(ticker, target_date)[0]


def nse_session_close(ticker: str, target_date: date | None = None) -> tuple[float | None, date | None]:
    """(close, bar_date) of the NSE row `_fetch_nse_close` uses — the same
    cached fetch, so after an answer with a close, asking for the date costs
    no extra NSE call (after a failure it is another ask). Never raises."""
    return _safe_call(_fetch_nse_session, ticker, target_date,
                      default=(None, None), label="NSE session close")


def _fetch_nse_session(ticker: str, target_date: date | None = None) -> tuple[float | None, date | None]:
    """The fetch behind `_fetch_nse_close`, also returning the row's session.

    SA-008: NSE is asked for the code of the instrument the ticker resolves to
    (a registry alias or successor: TVSMOTORS -> TVSMOTOR), so the two close
    sources price the same security; the cache is keyed by that code.

    FIX-037: only an answer with a close is kept for the day. A failed ask
    (an error, no row, no valid price) is logged at WARNING and asked again by
    the next caller, up to `_NSE_ASKS_PER_DAY` asks for the ticker and date
    that day; past that, (None, None) with no call, as before.
    """
    from datetime import datetime as _dt
    from backend.shared.data.fetchers.symbol_resolver import nse_symbol

    ticker = nse_symbol(ticker, target_date)
    asked_for = target_date.isoformat() if target_date else "latest"
    cache_key = f"{ticker}:{asked_for}"
    with _NSE_CACHE_LOCK:
        cache = _NSE_CLOSE_CACHE.setdefault(_today_key(), {})
        entry = cache.get(cache_key)
        if isinstance(entry, tuple):
            return entry
        ask = (entry or 0) + 1
        if ask > _NSE_ASKS_PER_DAY:
            return None, None
        cache[cache_key] = ask       # counted before it is made: the bound holds across threads

    close: float | None = None
    bar_date: date | None = None
    failure = "no row"
    try:
        from nse import NSE
        import pathlib
        import tempfile

        dl_folder = pathlib.Path(tempfile.mkdtemp())
        nse = NSE(download_folder=dl_folder)
        try:
            anchor = target_date or date.today()
            data = nse.fetch_equity_historical_data(
                ticker, from_date=anchor - timedelta(days=10), to_date=anchor,
            )
            if data:
                if target_date is not None:
                    target_str = target_date.strftime("%d-%b-%Y")
                    match = next((d for d in data if d.get("mtimestamp") == target_str), None)
                    row = match or data[-1]
                else:
                    row = data[-1]
                failure = "no valid price"
                close = _sanitize(float(row["chClosingPrice"]))
                try:
                    bar_date = _dt.strptime(str(row.get("mtimestamp")), "%d-%b-%Y").date()
                except (TypeError, ValueError):
                    bar_date = None      # undated: never taken as the session's close
        finally:
            from services.data.fetchers.nse_client import close_nse
            close_nse(nse)  # exit() + rmtree(download_folder) — AUD-017
    except Exception as exc:
        failure = f"{type(exc).__name__}: {exc}"
        close = None

    if close is None:
        # B-116: at WARNING, so app_logs keeps it; at most _NSE_ASKS_PER_DAY a day.
        logger.warning("[close_verifier] %s: NSE gave no close for %s (ask %d of %d today): %s",
                       ticker, asked_for, ask, _NSE_ASKS_PER_DAY, failure[:200])
        return None, None
    with _NSE_CACHE_LOCK:
        cache[cache_key] = (close, bar_date)
    return close, bar_date


def bhavcopy_session_close(ticker: str, session: date) -> float | None:
    """FIX-065: NSE's official close of `session` from the bhavcopy already on
    disk (the 19:00 IST sync, and again at the start of the Saturday run), or
    None. Local: no network, no ask counted against `_NSE_ASKS_PER_DAY`.

    Only that session's own file, and in it only the row of the instrument the
    ticker resolves to (SA-008: TVSMOTORS reads TVSMOTOR's row, never a row
    named TVSMOTORS), in its equity series (EQ, BE, BZ, SM, ST, in that order),
    dated the session, with a trade (a row with no volume carries an older
    close) and a valid price. A missing folder is not created. Never raises.

    Example: Sat 12 Dec 13:00, Yahoo's last bar is Thursday's 1,000.00 and
    NSE's answer cannot be read; Friday's file holds the stock's EQ row at
    1,004.00 with 52,000 shares traded: 1,004.00. Without that row: None.
    """
    return bhavcopy_session_closes([ticker], session).get(ticker)


def bhavcopy_session_closes(tickers: list[str], session: date) -> dict[str, float]:
    """`bhavcopy_session_close` of many stocks from one read of the day's file
    (FIX-101): {ticker: close}, a stock without one left out. Never raises."""
    out: dict[str, float] = {}
    try:
        import pathlib
        from backend.shared.data.fetchers.symbol_resolver import nse_symbol
        from services.data.fetchers.bhavcopy import _SERIES_PREFERENCE
        from services.data.stores.eod_store import EodStore

        folder = pathlib.Path(settings.DISCOVERY_BHAVCOPY_DIR)
        if not tickers or not folder.is_dir():
            return out
        day = EodStore(str(folder)).load_day(session)
        if day is None or day.empty:
            return out
        dated = day[day["date"].astype(str) == session.isoformat()]
    except Exception as exc:
        logger.warning("[close_verifier] bhavcopy closes for %s unread: %s", session, exc)
        return out
    for ticker in tickers:
        try:
            rows = dated[dated["symbol"] == nse_symbol(ticker, session)]
            for series in _SERIES_PREFERENCE:
                for _, row in rows[rows["series"] == series].iterrows():
                    volume = float(row["volume"])
                    if math.isfinite(volume) and volume > 0:
                        close = _sanitize(float(row["close"]))
                        if close is not None:
                            out.setdefault(ticker, close)
        except Exception as exc:
            logger.warning("[close_verifier] %s: bhavcopy close for %s unread: %s",
                           ticker, session, exc)
    return out


# ---------------------------------------------------------------------------
# Shared comparison logic
# ---------------------------------------------------------------------------

def _compare(ticker: str, yf_close: float | None, nse_close: float | None) -> tuple[float | None, str]:
    """Apply the agree/disagree/fallback rules given two already-fetched closes."""
    if yf_close is not None and nse_close is not None:
        tolerance_pct = getattr(settings, "CLOSE_VERIFY_TOLERANCE_PCT", 1.0)
        diff_pct = abs(yf_close - nse_close) / nse_close * 100 if nse_close else 0.0
        if diff_pct <= tolerance_pct:
            return (yf_close, "agree")
        logger.warning(
            "[close_verifier] %s: yfinance close (%.2f) and NSE close (%.2f) "
            "disagree by %.2f%% (tolerance=%.2f%%) — using NSE value. "
            "Possible yfinance symbol-cache poisoning or stale data.",
            ticker, yf_close, nse_close, diff_pct, tolerance_pct,
        )
        return (nse_close, "nse")

    if yf_close is None and nse_close is not None:
        return (nse_close, "nse")

    if yf_close is not None and nse_close is None:
        return (yf_close, "yfinance")

    return (None, "none")


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def _safe_call(fn, *args, default=None, label: str = ""):
    """Call fn(*args), swallowing any exception and returning default. Logs at debug."""
    try:
        return fn(*args)
    except Exception as exc:
        logger.debug("[close_verifier] %s failed: %s", label or getattr(fn, "__name__", "call"), exc)
        return default


def get_verified_close(ticker: str) -> tuple[float | None, str]:
    """Authoritative MOST RECENT close for RL scoring paths.

    Used by generate_forecast for the day-0 / re-forecast base close.

    Returns (close, source) where source in {"agree", "nse", "yfinance", "none"}.
    NEVER raises.
    """
    try:
        yf_close = _safe_call(_fetch_yfinance_close, ticker, label="yfinance close fetch")

        if not getattr(settings, "CLOSE_VERIFY_ENABLED", True):
            return (yf_close, "yfinance") if yf_close is not None else (None, "none")

        nse_close = _safe_call(_fetch_nse_close, ticker, label="NSE close fetch")
        return _compare(ticker, yf_close, nse_close)
    except Exception as exc:
        logger.warning("[close_verifier] get_verified_close failed for %s: %s", ticker, exc)
        return (None, "none")


def cross_check_close(
    ticker: str,
    yf_close: float | None,
    target_date: date | None = None,
) -> tuple[float | None, str]:
    """Cross-check an ALREADY-FETCHED yfinance close against NSE's official close.

    Used by daily_review, which has its own multi-attempt yfinance fetch
    (yf.download + BSE fallback + C++ fetcher) for a specific target_date —
    this avoids a second yfinance fetch while still applying the NSE
    cross-check / poisoning detector. FIX-080: on "agree" daily_review takes
    NSE's own figure when its row is of the session.

    Returns (close, source) where source in {"agree", "nse", "yfinance", "none"}.
    NEVER raises.
    """
    try:
        yf_close = _sanitize(yf_close)
        if not getattr(settings, "CLOSE_VERIFY_ENABLED", True):
            return (yf_close, "yfinance") if yf_close is not None else (None, "none")

        nse_close = _safe_call(_fetch_nse_close, ticker, target_date, label="NSE close fetch")
        return _compare(ticker, yf_close, nse_close)
    except Exception as exc:
        logger.warning("[close_verifier] cross_check_close failed for %s: %s", ticker, exc)
        return (yf_close, "yfinance") if yf_close is not None else (None, "none")
