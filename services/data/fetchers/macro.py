"""
tools/macro_fetcher.py
======================
Macro-economic data via yfinance (no API key needed).
Covers INR/USD, crude oil, steel and aluminium prices, and the RBI policy
repo rate from a reviewed setting (FIX-040).

Public API
----------
get_commodity_prices()      → dict
get_inr_usd_rate()          → float
get_rbi_repo_rate()         → dict  (the reviewed figure, or why it is not told)
get_macro_context()         → str   (formatted for prompt injection)
get_macro_result() / get_raw_materials_result() → FetchResult (SA-002)
get_overnight_markets(on)   → list[dict]  (the brief's "Before the open", PR-003)
"""

from __future__ import annotations

import logging
import math
from datetime import date, timedelta

import yfinance as yf

from core.config import settings
from services.data.stores.source_health import observed_download

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# In-memory daily cache for shared commodity tickers (avoids duplicate yfinance calls)
# ---------------------------------------------------------------------------
_COMMODITY_CACHE: dict = {}  # {ticker: {"data": {...}, "date": "YYYY-MM-DD"}}

# Map of macro indicator → yfinance ticker
_MACRO_TICKERS: dict[str, str] = {
    "crude_oil_usd":   settings.CRUDE_OIL_TICKER,   # WTI Crude Futures
    "inr_usd":         settings.INR_USD_TICKER,      # INR per 1 USD
    "steel_etf":       settings.STEEL_TICKER,        # SLX Steel ETF (USD proxy)
    "aluminium_stock": settings.ALUMINIUM_TICKER,    # Alcoa as aluminium proxy
}

# Raw material tickers for the Raw Materials agent
_RAW_MATERIAL_TICKERS: dict[str, str] = {
    "steel_etf":       settings.STEEL_TICKER,        # SLX — body/frame cost
    "aluminium_stock": settings.ALUMINIUM_TICKER,    # AA (Alcoa) — structural cost
    "platinum_etf":    settings.PLATINUM_TICKER,     # PPLT — catalytic converters
    "palladium_etf":   settings.PALLADIUM_TICKER,    # PALL — catalytic converters
    "crude_oil_wti":   settings.CRUDE_OIL_TICKER,   # CL=F — polymer cost proxy
    "crude_oil_brent": settings.BRENT_TICKER,        # BZ=F — global benchmark
}

_LOOKBACK_DAYS = 90  # 3 months for trend


def _fetch_latest(yf_ticker: str) -> dict[str, float]:
    """
    Fetch latest price and 3-month % change for a yfinance ticker.
    Returns {"current": x, "change_3m_pct": y}
    """
    end = date.today()
    start = end - timedelta(days=_LOOKBACK_DAYS + 10)
    try:
        df = observed_download(
            yf.download,
            yf_ticker,
            start=start.isoformat(),
            end=end.isoformat(),
            progress=False,
            auto_adjust=True,
        )
        if df.empty or len(df) < 2:
            logger.warning("[macro] No price data returned for %s (empty or too short)", yf_ticker)
            return {"current": None, "change_3m_pct": None, "error": "no data returned"}

        close = df["Close"]
        if hasattr(close, "columns"):   # DataFrame (multi-ticker or multi-level columns)
            close = close.iloc[:, 0]
        close = close.dropna().astype(float)
        if len(close) < 2:
            logger.warning("[macro] Insufficient close prices for %s after dropna", yf_ticker)
            return {"current": None, "change_3m_pct": None, "error": "insufficient data after dropna"}
        current = float(close.iloc[-1])
        start_val = float(close.iloc[0])
        change_pct = (current - start_val) / start_val * 100 if start_val != 0 else 0.0
        return {
            "current": round(current, 4),
            "change_3m_pct": round(change_pct, 2),
        }
    except Exception as exc:
        logger.warning("[macro] Fetch failed for %s: %s", yf_ticker, exc)
        return {"current": None, "change_3m_pct": None, "error": str(exc)}


def _fetch_latest_cached(yf_ticker: str) -> dict[str, float]:
    """_fetch_latest with daily cache — avoids duplicate yfinance calls for shared tickers."""
    today = str(date.today())
    cached = _COMMODITY_CACHE.get(yf_ticker)
    if cached and cached.get("date") == today:
        return cached["data"]
    result = _fetch_latest(yf_ticker)
    _COMMODITY_CACHE[yf_ticker] = {"data": result, "date": today}
    return result


# ---------------------------------------------------------------------------
# Public functions
# ---------------------------------------------------------------------------

def get_inr_usd_rate() -> dict[str, float]:
    """Returns current INR/USD rate and 3-month trend."""
    return _fetch_latest(settings.INR_USD_TICKER)


def get_crude_oil_price() -> dict[str, float]:
    """Returns current WTI crude oil price (USD/barrel) and 3-month trend."""
    return _fetch_latest(settings.CRUDE_OIL_TICKER)


def get_commodity_prices() -> dict[str, dict[str, float]]:
    """
    Returns latest price + 3-month change for all tracked macro commodities.

    Note on proxies:
      - Steel: uses SLX (VanEck Steel ETF, USD)
      - Aluminium: uses AA (Alcoa stock, USD) as a price-direction proxy
      - Rubber: none. FIX-040 removed the figure taken from the first
                percentage in a search snippet; no price series is read.
    """
    result: dict[str, dict[str, float]] = {}
    for name, ticker in _MACRO_TICKERS.items():
        result[name] = _fetch_latest_cached(ticker)
    return result


def get_raw_material_prices() -> dict[str, dict[str, float]]:
    """
    Returns latest price + 3-month change for raw materials relevant to auto OEMs.

    Covers:
      Steel (SLX ETF), Aluminium (Alcoa proxy), Platinum (PPLT ETF),
      Palladium (PALL ETF), WTI Crude (CL=F), Brent Crude (BZ=F)
    """
    result: dict[str, dict[str, float]] = {}
    for name, ticker in _RAW_MATERIAL_TICKERS.items():
        result[name] = _fetch_latest_cached(ticker)
    return result


def get_raw_materials_context() -> str:
    """
    Returns a formatted string summarising raw material prices for prompt injection.
    Used by ContextBuilder._build_raw_materials().
    """
    return _format_raw_materials(get_raw_material_prices())


def _format_raw_materials(prices: dict) -> str:
    """The prompt text, byte-identical to the pre-SA-002 context string."""
    steel     = prices.get("steel_etf", {})
    aluminium = prices.get("aluminium_stock", {})
    platinum  = prices.get("platinum_etf", {})
    palladium = prices.get("palladium_etf", {})
    wti       = prices.get("crude_oil_wti", {})
    brent     = prices.get("crude_oil_brent", {})

    def fmt(d: dict, prefix: str = "$") -> str:
        cur = d.get("current", "N/A")
        chg = d.get("change_3m_pct", "N/A")
        if isinstance(chg, float):
            return f"{prefix}{cur} (3m: {chg:+.2f}%)"
        return f"{prefix}{cur} (3m: {chg})"

    return (
        f"=== Raw Material Prices ===\n"
        f"Steel (SLX ETF):         {fmt(steel)}\n"
        f"Aluminium (Alcoa proxy): {fmt(aluminium)}\n"
        f"Platinum (PPLT ETF):     {fmt(platinum)}\n"
        f"Palladium (PALL ETF):    {fmt(palladium)}\n"
        f"Crude Oil WTI:           {fmt(wti)}/bbl\n"
        f"Crude Oil Brent:         {fmt(brent)}/bbl"
    )


# What get_rbi_repo_rate says about the reviewed figure (FIX-040).
RBI_CURRENT = "current"        # told, with its decision date
RBI_OLD = "old"                # a scheduled MPC decision has passed since, or too old
RBI_UNREADABLE = "unreadable"  # the setting is missing, malformed or dated ahead


def _rbi_setting_problem(today: date) -> tuple[str, str] | None:
    """(kind, reason) when the reviewed repo-rate setting may not be told on
    `today`, else None. Pure: reads only the settings and `today`.

    The figure stands from its MPC decision day until the next scheduled
    decision day, which already counts as old: the decision is announced that
    morning. With no scheduled decision after it in the calendar, it stands for
    at most RBI_REPO_RATE_MAX_AGE_DAYS. An off-cycle decision is not seen.
    """
    try:
        as_of = date.fromisoformat(str(settings.RBI_REPO_RATE_DATE))
        rate = float(str(settings.RBI_REPO_RATE_PCT))
        stance = str(settings.RBI_REPO_RATE_STANCE).strip()
        decisions = sorted(date.fromisoformat(str(d)) for d in settings.RBI_MPC_DECISION_DATES)
        max_age = int(settings.RBI_REPO_RATE_MAX_AGE_DAYS)
    except (AttributeError, TypeError, ValueError) as exc:
        return RBI_UNREADABLE, f"the reviewed setting cannot be read ({type(exc).__name__})"
    if not (math.isfinite(rate) and 0 < rate < 20) or not stance:
        return RBI_UNREADABLE, "the reviewed setting holds no usable rate and stance"
    if as_of > today:
        return RBI_UNREADABLE, f"the reviewed setting is dated {as_of}, after today"
    passed = [d for d in decisions if as_of < d <= today]
    if passed:
        return RBI_OLD, (f"the reviewed setting holds the MPC decision of {as_of}; "
                         f"the MPC decided again on {passed[-1]}")
    age = (today - as_of).days
    if not any(d > as_of for d in decisions) and age > max_age:
        return RBI_OLD, (f"the reviewed setting holds the MPC decision of {as_of}, {age} days "
                         f"old, and the calendar lists no MPC decision after it")
    return None


def get_rbi_repo_rate(today: date | None = None) -> dict[str, str]:
    """
    The RBI policy repo rate the analyst is told (FIX-040).

    The figure is a reviewed setting (`RBI_REPO_RATE_*`), updated from RBI's
    own press release after each MPC decision; nothing is parsed from search
    results and the stance is the one RBI states, never guessed from words.
    It is told only while it is current (see `_rbi_setting_problem`); after
    that the analyst reads "unavailable" and the section names why.

    Returns {"status": RBI_CURRENT, "repo_rate_pct", "stance", "as_of",
    "source"} or {"status": RBI_OLD | RBI_UNREADABLE, "reason"}.
    """
    problem = _rbi_setting_problem(today or date.today())
    if problem is None:
        return {
            "status": RBI_CURRENT,
            "repo_rate_pct": f"{float(str(settings.RBI_REPO_RATE_PCT)):.2f}",
            "stance": str(settings.RBI_REPO_RATE_STANCE).strip(),
            "as_of": str(settings.RBI_REPO_RATE_DATE),
            "source": str(getattr(settings, "RBI_REPO_RATE_SOURCE", "") or ""),
        }
    kind, reason = problem
    logger.warning("[macro] RBI repo rate not told: %s", reason)
    return {"status": kind, "reason": reason}


# ---------------------------------------------------------------------------
# Convenience: full macro context string
# ---------------------------------------------------------------------------

def get_macro_context() -> str:
    """
    Returns a formatted string summarising macro indicators for prompt injection.

    Raises (TypeError/ValueError from the format specs) when a core indicator
    has no value — callers rely on that; `get_macro_result` reports it instead.
    No caller in production (BACKLOG B-8).
    """
    inr = get_inr_usd_rate()
    crude = get_crude_oil_price()
    commodities = get_commodity_prices()
    rbi = get_rbi_repo_rate()
    return _format_macro(inr, crude, commodities, rbi)


_MACRO_CORE = (("INR/USD", "inr"), ("crude WTI", "crude"),
               ("steel", "steel_etf"), ("aluminium", "aluminium_stock"))


def get_macro_result(today: date | None = None):
    """
    `get_macro_context` as a `FetchResult` (SA-002). A core indicator without
    a value is reported as `empty`, naming it, instead of surfacing as a
    format-spec TypeError; the bundle then renders the section `unavailable`,
    as it did when this raised.

    FIX-040: when the repo rate is not told, the text keeps every other figure
    and says "unavailable" for the rate; the status is `stale` (a scheduled MPC
    decision has passed since the reviewed figure) or `fallback` (the setting
    cannot be used), with the reason. The repo rate is not a core indicator,
    so the bundle keeps the section's text either way.
    """
    from services.data.context.fetch_result import (
        STATUS_EMPTY, STATUS_FALLBACK, STATUS_OK, STATUS_STALE, FetchResult,
    )

    inr = get_inr_usd_rate()
    crude = get_crude_oil_price()
    commodities = get_commodity_prices()
    rbi = get_rbi_repo_rate(today)

    core = {"inr": inr, "crude": crude, **commodities}
    missing = [label for label, key in _MACRO_CORE
               if (core.get(key) or {}).get("current") is None
               or (core.get(key) or {}).get("change_3m_pct") is None]
    if missing:
        return FetchResult("", STATUS_EMPTY, "yfinance",
                           reason="no value for " + ", ".join(missing))
    text = _format_macro(inr, crude, commodities, rbi)
    if rbi.get("status") == RBI_CURRENT:
        return FetchResult(text, STATUS_OK, "yfinance")
    status = STATUS_STALE if rbi.get("status") == RBI_OLD else STATUS_FALLBACK
    return FetchResult(text, status, "yfinance",
                       reason=f"RBI repo rate unavailable: {rbi.get('reason')}")


def get_raw_materials_result():
    """
    `get_raw_materials_context` as a `FetchResult` (SA-002): `empty` when no
    raw-material price came back (the text then shows `$None` on every line),
    `ok` otherwise with the missing ones named in `reason`.
    """
    from services.data.context.fetch_result import STATUS_EMPTY, STATUS_OK, FetchResult

    prices = get_raw_material_prices()
    text = _format_raw_materials(prices)
    missing = [name for name in _RAW_MATERIAL_TICKERS
               if (prices.get(name) or {}).get("current") is None]
    if len(missing) == len(_RAW_MATERIAL_TICKERS):
        return FetchResult(text, STATUS_EMPTY, "yfinance", reason="no raw-material price returned")
    return FetchResult(text, STATUS_OK, "yfinance",
                       reason=("no price for " + ", ".join(missing)) if missing else None)


def _rbi_line(rbi: dict) -> str:
    """The repo-rate line: the reviewed figure with its decision date, or
    "unavailable" with no figure at all (FIX-040)."""
    if rbi.get("status") == RBI_CURRENT:
        return (f"RBI Repo Rate: {rbi['repo_rate_pct']}% | Stance: {rbi['stance']} | "
                f"as of the MPC decision of {rbi['as_of']}")
    return "RBI Repo Rate: unavailable (no current reviewed figure)"


def _format_macro(inr: dict, crude: dict, commodities: dict, rbi: dict) -> str:
    """The prompt text. FIX-040 removed the rubber line and dated the repo rate."""
    steel = commodities.get("steel_etf", {})
    aluminium = commodities.get("aluminium_stock", {})

    return (
        f"=== Macro & Commodity Data ===\n"
        f"INR/USD: {inr['current']} (3m change: {inr['change_3m_pct']:+.2f}%)\n"
        f"Crude Oil (WTI): ${crude['current']}/bbl (3m: {crude['change_3m_pct']:+.2f}%)\n"
        f"Steel (SLX ETF): ${steel.get('current', 'N/A')} (3m: {steel.get('change_3m_pct', 'N/A'):+.2f}%)\n"
        f"Aluminium (Alcoa proxy): ${aluminium.get('current', 'N/A')} "
        f"(3m: {aluminium.get('change_3m_pct', 'N/A'):+.2f}%)\n"
        f"{_rbi_line(rbi)}"
    )


# ---------------------------------------------------------------------------
# Overnight market figures for the morning brief (PR-003)
# ---------------------------------------------------------------------------

def _yahoo_daily_bars(ticker: str):
    """About a fortnight of Yahoo daily bars, indexed in the exchange's zone."""
    return observed_download(yf.Ticker(ticker).history,
                             period="10d", interval="1d", auto_adjust=False)


def _closes_by_date(df) -> list[tuple[date, float]]:
    """(exchange-local date, close) per bar, oldest first: finite positive
    closes on weekdays only, the last row kept when Yahoo repeats a date.
    Yahoo carries weekend quotes for some currencies (INR=X), but none of the
    brief's instruments has a weekend session, so a Saturday or Sunday bar is
    neither a level nor a previous session."""
    close = df["Close"]
    if hasattr(close, "columns"):   # multi-level columns
        close = close.iloc[:, 0]
    by_day: dict[date, float] = {}
    for ts, value in close.items():
        try:
            v = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(v) and v > 0:
            day = ts.date() if hasattr(ts, "date") else date.fromisoformat(str(ts)[:10])
            if day.weekday() < 5:
                by_day[day] = v
    return sorted(by_day.items())


def _overnight_row(inst: dict, on: date, history, max_age_days: int) -> dict:
    row = {"label": inst["label"], "ticker": inst["ticker"],
           "unit": inst.get("unit", "index"), "session": inst.get("session", "24h")}
    try:
        bars = _closes_by_date(history(inst["ticker"]))
    except Exception as exc:
        logger.warning("[macro] overnight figure %s failed: %s", inst["ticker"], exc)
        return {**row, "status": "unavailable", "reason": "fetch failed"}
    # Issue-time rule: nothing dated after the brief; a US session dated the
    # brief's own day has not closed by 08:50 IST.
    last_ok = on - timedelta(days=1) if row["session"] == "us_close" else on
    bars = [b for b in bars if b[0] <= last_ok]
    if len(bars) < 2:
        return {**row, "status": "unavailable", "reason": "too few sessions"}
    (prev_day, prev), (day, value) = bars[-2], bars[-1]
    if row["session"] == "asia_live" and day != on:
        return {**row, "status": "closed", "as_of": day.isoformat()}
    if (on - day).days > max_age_days:
        return {**row, "status": "unavailable", "reason": f"latest session {day.isoformat()}"}
    out = {**row, "status": "ok", "value": round(value, 4), "as_of": day.isoformat(),
           "prev_as_of": prev_day.isoformat()}
    if row["unit"] == "yield":
        if not (0 < value < 20 and 0 < prev < 20):
            return {**row, "status": "unavailable", "reason": "implausible yield"}
        out["change_bp"] = round((value - prev) * 100, 1)
    else:
        out["change_pct"] = round((value / prev - 1) * 100, 2)
    return out


def get_overnight_markets(on: date, instruments: list[dict] | None = None,
                          history=None, max_age_days: int | None = None) -> list[dict]:
    """
    The brief's "Before the open" figures: one row per instrument with the
    latest close (or live level) up to `on`, its change on the previous
    session and the exchange-local date it is as of.

    status "ok" carries value, change_pct (change_bp for a yield) and as_of;
    "unavailable" (fetch failed, too few sessions, older than max_age_days,
    an implausible yield) carries no figure at all — never a zero; "closed"
    marks an asia_live market with no session on `on`. `history(ticker)` is
    injectable for tests; the default reads Yahoo.
    """
    instruments = settings.DELIVERY_BRIEF_MARKETS if instruments is None else instruments
    history = history or _yahoo_daily_bars
    max_age = settings.DELIVERY_BRIEF_MARKET_MAX_AGE_DAYS if max_age_days is None else max_age_days
    return [_overnight_row(inst, on, history, max_age) for inst in instruments]
