"""
tools/yfinance_fetcher.py
=========================
OHLCV price data and technical indicator computation via yfinance.
No API key required — uses Yahoo Finance public data.

Public API
----------
get_price_history(ticker, years) → pd.DataFrame
compute_technicals(df)           → dict
get_peer_correlation(ticker, index_ticker, period) → dict (SA-010: no default index)
sector_benchmark(sector)         → (index symbol, label)
get_price_summary(ticker)        → dict   (latest price + 52w range)
get_technical_result(ticker, sector=) / get_valuation_result(ticker, peers)
                                 → FetchResult (context text + status/as-of, SA-002)
"""

from __future__ import annotations

import logging
import time
from datetime import date, timedelta

import numpy as np
import pandas as pd
import yfinance as yf

from core.config import settings
from services.data.stores.source_health import observed_download

logger = logging.getLogger(__name__)


def _nse_ticker(ticker: str) -> str:
    """Convert bare NSE ticker to yfinance format, e.g. MARUTI → MARUTI.NS.
    Cheap (no network): curated override → learned cache → naive "{TICKER}.NS"."""
    from backend.shared.data.fetchers.symbol_resolver import resolve_yf_symbol
    return resolve_yf_symbol(ticker)


# ---------------------------------------------------------------------------
# Price history
# ---------------------------------------------------------------------------

def get_price_history(ticker: str, years: int = settings.PRICE_HISTORY_YEARS, *,
                      through: date | None = None, auto_adjust: bool = True) -> pd.DataFrame:
    """
    Fetch daily OHLCV data for `years` years.

    Returns
    -------
    pd.DataFrame with one level of columns: Open, High, Low, Close, Volume
    (FIX-038: yfinance 1.3.0 returns two levels, field and ticker, even for
    one ticker; on them `df["Close"]` is a one-column table, and every reader
    that took it for a list of closes returned nothing).
    Empty DataFrame on failure.

    The last session is the day before today, as Yahoo's `end` is exclusive;
    `through` names another last day (the daily review's session).

    Closes are adjusted for dividends unless `auto_adjust` is False (FIX-080:
    a session's own close); for bonuses and splits always.

    SA-008: `df.attrs["symbol"]` names the provider symbol the frame was
    downloaded for (the resolved one, or a self-healed one), so a consumer can
    check the prices belong to the instrument it meant.
    """
    df, symbol = _price_history(ticker, years, through, auto_adjust)
    df.attrs["symbol"] = symbol
    return df


def one_ticker_columns(df: pd.DataFrame, symbol: str) -> pd.DataFrame:
    """FIX-038: the frame with one level of columns (Close, High, ...).

    yfinance names each column (field, ticker). With one ticker the ticker
    level is dropped; with several, `symbol`'s columns are kept, and a frame
    without them is empty (another instrument's prices are never read as
    `symbol`'s). A frame with one level already is returned unchanged."""
    if not isinstance(df.columns, pd.MultiIndex):
        return df
    fields = next((n for n in range(df.columns.nlevels)
                   if "Close" in df.columns.get_level_values(n)), None)
    if fields is None or df.columns.nlevels != 2:
        logger.warning("[yfinance] %s: columns of an unknown shape %s; no prices read",
                       symbol, list(df.columns)[:6])
        return pd.DataFrame()
    other = 1 - fields
    tickers = list(dict.fromkeys(df.columns.get_level_values(other)))
    if len(tickers) == 1:
        keep = tickers[0]
    elif symbol in tickers:
        keep = symbol
    else:
        logger.warning("[yfinance] %s: the download holds %s, not this symbol; no prices read",
                       symbol, tickers)
        return pd.DataFrame()
    out = df.xs(keep, axis=1, level=other)
    out.columns = list(out.columns)
    return out


def _price_history(ticker: str, years: int, through: date | None = None,
                   auto_adjust: bool = True) -> tuple[pd.DataFrame, str]:
    end = date.today() if through is None else through + timedelta(days=1)
    start = end - timedelta(days=years * 365)

    def _download(sym: str) -> tuple[pd.DataFrame, Exception | None]:
        # Yahoo intermittently rate-limits / returns transient empties even for
        # valid symbols. Retry with exponential backoff before giving up.
        exc: Exception | None = None
        for attempt in range(3):
            try:
                df = observed_download(
                    yf.download, sym, start=start.isoformat(), end=end.isoformat(),
                    progress=False, auto_adjust=auto_adjust,
                )
                if not df.empty:
                    df = one_ticker_columns(df, sym)
                if not df.empty:
                    return df, None
                logger.warning("[yfinance] No price data for %s (attempt %d/3)", sym, attempt + 1)
            except Exception as e:
                exc = e
                logger.warning(
                    "[yfinance] Price history error for %s (attempt %d/3): %s",
                    sym, attempt + 1, e,
                )
            if attempt < 2:
                time.sleep(0.5 * (2 ** attempt))   # 0.5s, 1.0s
        return pd.DataFrame(), exc

    yf_ticker = _nse_ticker(ticker)
    df, last_exc = _download(yf_ticker)
    if not df.empty:
        return df, yf_ticker

    # Still empty after retries → the symbol may be stale (rename / demerger /
    # Yahoo code quirk). Self-heal ONCE: search Yahoo, validate, cache, retry.
    # SA-008: a ticker in the instrument registry is never healed.
    try:
        from backend.shared.data.fetchers.symbol_resolver import heal_symbol
        healed = heal_symbol(ticker)
        if healed and healed != yf_ticker:
            logger.info("[yfinance] self-healed %s: %s → %s", ticker, yf_ticker, healed)
            df, last_exc = _download(healed)
            if not df.empty:
                return df, healed
    except Exception as exc:
        logger.debug("[yfinance] self-heal failed for %s: %s", ticker, exc)

    if last_exc is not None:
        logger.error("[yfinance] Price history failed for %s: %s", yf_ticker, last_exc)
    return pd.DataFrame(), yf_ticker


# ---------------------------------------------------------------------------
# Technical indicators
# ---------------------------------------------------------------------------

def compute_rsi(close: pd.Series, period: int = settings.RSI_PERIOD) -> float:
    delta = close.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
    avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return float(rsi.iloc[-1]) if not rsi.empty else 50.0


def compute_macd(close: pd.Series) -> dict[str, float]:
    ema_fast = close.ewm(span=settings.MACD_FAST, adjust=False).mean()
    ema_slow = close.ewm(span=settings.MACD_SLOW, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=settings.MACD_SIGNAL, adjust=False).mean()
    histogram = macd_line - signal_line
    return {
        "macd": round(float(macd_line.iloc[-1]), 4),
        "signal": round(float(signal_line.iloc[-1]), 4),
        "histogram": round(float(histogram.iloc[-1]), 4),
        "bullish_crossover": bool(
            macd_line.iloc[-1] > signal_line.iloc[-1]
            and macd_line.iloc[-2] <= signal_line.iloc[-2]
        ),
    }


def compute_bollinger_bands(
    close: pd.Series, period: int = settings.BB_PERIOD, std_dev: float = settings.BB_STD
) -> dict[str, float]:
    ma = close.rolling(period).mean()
    std = close.rolling(period).std()
    upper = ma + std_dev * std
    lower = ma - std_dev * std
    current = float(close.iloc[-1])
    upper_val = float(upper.iloc[-1])
    lower_val = float(lower.iloc[-1])
    band_width = upper_val - lower_val
    pct_b = (current - lower_val) / band_width if band_width != 0 else 0.5
    return {
        "upper": round(upper_val, 2),
        "middle": round(float(ma.iloc[-1]), 2),
        "lower": round(lower_val, 2),
        "current": round(current, 2),
        "pct_b": round(pct_b, 4),   # >0.8 overbought, <0.2 oversold
    }


def compute_support_resistance(close: pd.Series, window: int = 20) -> dict[str, float]:
    """Simple pivot-based support/resistance using recent highs/lows."""
    recent = close.tail(252)  # 1 year
    support = float(recent.rolling(window).min().iloc[-1])
    resistance = float(recent.rolling(window).max().iloc[-1])
    current = float(close.iloc[-1])
    dist_to_support_pct = round((current - support) / support * 100, 2) if support else 0
    dist_to_resistance_pct = round((resistance - current) / current * 100, 2) if current else 0
    return {
        "support": round(support, 2),
        "resistance": round(resistance, 2),
        "current": round(current, 2),
        "dist_to_support_pct": dist_to_support_pct,
        "dist_to_resistance_pct": dist_to_resistance_pct,
    }


def compute_technicals(df: pd.DataFrame) -> dict:
    """
    Run all technical indicators on a price DataFrame.

    Parameters
    ----------
    df : pd.DataFrame from get_price_history()

    Returns
    -------
    dict with keys: rsi, macd, bollinger_bands, support_resistance,
                    price_vs_52w_high_pct, price_vs_52w_low_pct
    """
    if df.empty or len(df) < 30:
        return {"error": "Insufficient price data for technical analysis"}

    # yfinance ≥0.2 returns MultiIndex columns for single-ticker downloads;
    # squeeze() + iloc fallback ensures we always get a 1-D Series.
    close = df["Close"].squeeze()
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    # FIX-038: complete sessions only; Yahoo sends the newest one without prices for hours.
    close = close.dropna()
    if len(close) < 30:
        return {"error": "Insufficient price data for technical analysis"}

    yr_high = float(close.tail(252).max())
    yr_low = float(close.tail(252).min())
    current = float(close.iloc[-1])

    return {
        "current_price": round(current, 2),
        "52w_high": round(yr_high, 2),
        "52w_low": round(yr_low, 2),
        "price_vs_52w_high_pct": round((current - yr_high) / yr_high * 100, 2),
        "price_vs_52w_low_pct": round((current - yr_low) / yr_low * 100, 2),
        "rsi": round(compute_rsi(close), 2),
        "macd": compute_macd(close),
        "bollinger_bands": compute_bollinger_bands(close),
        "support_resistance": compute_support_resistance(close),
    }


# ---------------------------------------------------------------------------
# Seasonal / cycle analysis
# ---------------------------------------------------------------------------

def get_seasonal_pattern(df: pd.DataFrame) -> dict:
    """
    Compute average monthly return over the full history.
    Highlights historically strong/weak months for the stock.
    """
    if df.empty:
        return {}
    # FIX-038: no squeeze(): on one day of history it gave a number, and the
    # technicals and the valuation of a stock listed that day both failed (B-18).
    close = df["Close"]
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    close = close.resample("ME").last()
    monthly_returns = close.pct_change().dropna()
    avg_by_month = monthly_returns.groupby(monthly_returns.index.month).mean()
    return {
        int(month): round(float(ret) * 100, 2)
        for month, ret in avg_by_month.items()
    }


# ---------------------------------------------------------------------------
# Peer correlation
# ---------------------------------------------------------------------------

# Fewest paired daily returns a correlation or beta is measured from.
MIN_CORRELATION_SESSIONS = 30


def sector_benchmark(sector: str) -> tuple[str, str]:
    """
    SA-010: (symbol, label) of the index `sector`'s technicals are measured
    against, from `settings.SECTOR_BENCHMARKS`. A sector without its own entry
    ("generic", "", or any unregistered name) gets the generic policy: the
    broad market, labelled as such. Never another sector's index.
    """
    benchmarks = settings.SECTOR_BENCHMARKS
    return benchmarks.get(sector) or benchmarks["generic"]


def get_peer_correlation(
    ticker: str,
    index_ticker: str,
    period_days: int = 252,
) -> dict:
    """
    Pearson correlation and beta of the stock's daily returns against
    `index_ticker`. SA-010: the caller names the benchmark; there is no default.

    Returns are paired over the sessions both series have a close for, so a
    session missing from either one never pairs a one-day return with a
    two-day one. With equal sessions this is the earlier calculation exactly.

    Measured: {"benchmark", "correlation", "beta", "sessions"}, where
    `sessions` counts the paired returns. Not measured (no data for either
    symbol, fewer than MIN_CORRELATION_SESSIONS paired returns, a flat series,
    or a failed download): correlation and beta are None and "unavailable"
    says why. No neutral number stands in for a missing measurement.
    """
    yf_ticker = _nse_ticker(ticker)
    end = date.today()
    start = end - timedelta(days=period_days + 30)

    try:
        data = observed_download(
            yf.download, [yf_ticker, index_ticker],
            start=start.isoformat(),
            end=end.isoformat(),
            progress=False,
            auto_adjust=True,
        )
        close = data["Close"] if not data.empty else pd.DataFrame()
        return _measure_correlation(close, yf_ticker, index_ticker)
    except Exception as exc:
        logger.error("[yfinance] Correlation failed for %s vs %s: %s",
                     yf_ticker, index_ticker, exc)
        return _unmeasured(index_ticker, f"correlation failed ({type(exc).__name__})")


def _unmeasured(index_ticker: str, why: str, sessions: int = 0) -> dict:
    return {"benchmark": index_ticker, "correlation": None, "beta": None,
            "sessions": sessions, "unavailable": why}


def _measure_correlation(close: pd.DataFrame, stock: str, index: str) -> dict:
    """`get_peer_correlation`'s measurement over a frame of closes, one column per symbol."""
    absent = [
        f"{who} {sym} returned no price data"
        for who, sym in (("benchmark", index), ("stock", stock))
        if not isinstance(close, pd.DataFrame) or sym not in close.columns
        or not close[sym].notna().any()
    ]
    if absent:
        return _unmeasured(index, "; ".join(absent))

    paired = close[[stock, index]].dropna()
    returns = paired.pct_change().replace([np.inf, -np.inf], np.nan).dropna()
    sessions = len(returns)
    if sessions < MIN_CORRELATION_SESSIONS:
        return _unmeasured(
            index, f"only {sessions} paired daily returns with {index} "
                   f"(needs {MIN_CORRELATION_SESSIONS})", sessions)

    stock_ret, index_ret = returns[stock], returns[index]
    var_index = float(index_ret.var())
    if var_index == 0 or float(stock_ret.var()) == 0:
        return _unmeasured(index, "a flat price series has no return variance", sessions)
    corr = float(stock_ret.corr(index_ret))
    beta = float(returns[[stock, index]].cov().iloc[0, 1]) / var_index
    if not (np.isfinite(corr) and np.isfinite(beta)):
        return _unmeasured(index, "correlation is not a finite number", sessions)
    return {
        "benchmark": index,
        "correlation": round(corr, 4),
        "beta": round(beta, 4),
        "sessions": sessions,
    }


# ---------------------------------------------------------------------------
# Valuation context — deep pattern data, no analyst opinion
# ---------------------------------------------------------------------------

def get_valuation_context(ticker: str, peer_tickers: list[str] | None = None, *,
                          peer_industry: str = "") -> str:
    """
    Build a rich pattern + valuation context for the valuation_catalyst agent.

    Priority: yfinance (structured, free) → Serper (text snippets, API call) for each
    section that yfinance fails to provide.  No analyst opinions — Serper is used only
    to recover raw price/ratio facts when yfinance returns nothing.

    Returns a formatted string for prompt injection (the text of
    `get_valuation_result`).
    """
    return get_valuation_result(ticker, peer_tickers=peer_tickers,
                                peer_industry=peer_industry).text


def _serper_fallback(queries: list[str], max_queries: int):
    """One Serper fallback, as (prompt text, whether any article came back)."""
    from services.data.context.fetch_result import STATUS_OK
    from services.data.fetchers.news import fetch_news_result
    from services.data.stores.log_store import because
    with because("fallback:yahoo_no_data"):          # SA-025: a paid stand-in
        res = fetch_news_result(queries, max_queries=max_queries)
    return res.text, res.status == STATUS_OK


def get_valuation_result(ticker: str, peer_tickers: list[str] | None = None, *,
                         peer_industry: str = ""):
    """
    `get_valuation_context` with its outcome (SA-002). The section's core data
    are the stock's own price history and its own valuation ratios; each is
    tracked as it is fetched, and so is every Serper fallback that replaced
    one — including whether that fallback found anything at all:

    - both core data verified: `ok`, or `stale` when the newest bar is older
      than the price freshness bound;
    - neither verified and no fallback found anything: `empty` (the text is
      headers and "[No results for: ...]" lines only);
    - otherwise `fallback`: a core datum was replaced by search snippets, or
      is simply missing beside one that is present. `reason` says which.

    Peers are context for the core ratios, not a core datum, so they never
    change the status. `reason` names what is missing: "no peers to compare
    with" when none are given, and peer P/E replaced by search snippets. SA-044:
    those snippets are searched for the given peers and `peer_industry`, their
    Yahoo industry, never a fixed sector's names; the caller chooses the peers
    (services/data/context/peers.py).
    """
    import yfinance as yf
    from datetime import date as _date
    from services.data.context.fetch_result import (
        STATUS_EMPTY, STATUS_FALLBACK, STATUS_OK, STATUS_STALE, FetchResult,
        is_stale, join_reasons, price_max_age_days,
    )

    today = _date.today()
    yf_ticker = _nse_ticker(ticker)
    notes: list[str | None] = []
    fallback_found = False

    # --- 2-year price history for trend analysis ---
    df = get_price_history(ticker, years=2)
    lines: list[str] = [f"=== Self-Derived Valuation Data: {ticker} ==="]
    price_history_available = (not df.empty and "Close" in df.columns
                               and int(df["Close"].notna().sum()) >= 30)   # FIX-038

    if not price_history_available:
        lines.append("[yfinance] Price history unavailable — falling back to Serper for price data.")
        try:
            fallback, found = _serper_fallback([
                f"{ticker} NSE current stock price 52 week high low {today.year}",
                f"{ticker} share price trend momentum {today.strftime('%B')} {today.year}",
                f"{ticker} NSE stock performance chart support resistance {today.year}",
            ], max_queries=3)
            lines.append(f"[Serper fallback — price/technical]\n{fallback}")
            fallback_found = fallback_found or found
            notes.append("price history unavailable; Serper fallback "
                         + ("found results" if found else "found nothing"))
        except Exception as exc:
            lines.append(f"Serper price fallback also failed: {exc}")
            notes.append(f"price history unavailable; Serper fallback failed ({type(exc).__name__})")
    else:
        # FIX-038: complete sessions only (Yahoo's newest row comes without prices).
        close = df["Close"].squeeze().dropna()
        volume = df["Volume"].squeeze().dropna() if "Volume" in df.columns else None

        current = float(close.iloc[-1])
        ath_2yr = float(close.max())
        atl_2yr = float(close.min())

        # Multi-timeframe price anchors
        p1m  = float(close.iloc[-21])  if len(close) >= 21  else current
        p3m  = float(close.iloc[-63])  if len(close) >= 63  else current
        p6m  = float(close.iloc[-126]) if len(close) >= 126 else current
        p1y  = float(close.iloc[-252]) if len(close) >= 252 else current

        lines.append(
            f"Current: {current:.2f} | 1M ago: {p1m:.2f} ({(current/p1m-1)*100:+.1f}%) | "
            f"3M ago: {p3m:.2f} ({(current/p3m-1)*100:+.1f}%) | "
            f"6M ago: {p6m:.2f} ({(current/p6m-1)*100:+.1f}%) | "
            f"1Y ago: {p1y:.2f} ({(current/p1y-1)*100:+.1f}%)"
        )
        lines.append(
            f"2Y High: {ath_2yr:.2f} ({(current/ath_2yr-1)*100:+.1f}% from ATH) | "
            f"2Y Low: {atl_2yr:.2f} ({(current/atl_2yr-1)*100:+.1f}% from ATL)"
        )

        # Moving averages and their slopes
        ma20  = float(close.rolling(20).mean().iloc[-1])
        ma50  = float(close.rolling(50).mean().iloc[-1])
        ma200 = float(close.rolling(200).mean().iloc[-1]) if len(close) >= 200 else None

        # Slope: % change in MA over last 20 bars — direction of trend
        ma50_20d_ago  = float(close.rolling(50).mean().iloc[-21]) if len(close) >= 70  else ma50
        ma200_20d_ago = float(close.rolling(200).mean().iloc[-21]) if len(close) >= 220 else (ma200 or ma50)

        ma50_slope  = (ma50  - ma50_20d_ago)  / ma50_20d_ago  * 100
        ma200_slope = ((ma200 or ma50) - ma200_20d_ago) / ma200_20d_ago * 100 if ma200 else 0.0

        ma200_str = f"{ma200:.2f} (slope {ma200_slope:+.2f}%/20d)" if ma200 else "N/A (<200 bars)"
        lines.append(
            f"MA20: {ma20:.2f} | MA50: {ma50:.2f} (slope {ma50_slope:+.2f}%/20d) | "
            f"MA200: {ma200_str}"
        )
        lines.append(
            f"Price vs MA20: {(current/ma20-1)*100:+.1f}% | "
            f"Price vs MA50: {(current/ma50-1)*100:+.1f}% | "
            + (f"Price vs MA200: {(current/(ma200)-1)*100:+.1f}%" if ma200 else "Price vs MA200: N/A")
        )

        # Golden/death cross
        if ma200:
            cross = "GOLDEN (MA50>MA200, bullish)" if ma50 > ma200 else "DEATH (MA50<MA200, bearish)"
            lines.append(f"MA Cross: {cross}")

        # RSI, MACD, BB
        rsi = round(compute_rsi(close), 2)
        macd = compute_macd(close)
        bb = compute_bollinger_bands(close)
        sr = compute_support_resistance(close)

        lines.append(
            f"RSI(14): {rsi} {'(oversold<30)' if rsi < 30 else '(overbought>70)' if rsi > 70 else '(neutral)'} | "
            f"MACD: {macd['macd']:.3f} / Signal: {macd['signal']:.3f} | "
            f"Histogram: {macd['histogram']:.3f} {'(bullish cross)' if macd['bullish_crossover'] else ''}"
        )
        lines.append(
            f"Bollinger: Upper={bb['upper']:.2f} Mid={bb['middle']:.2f} Lower={bb['lower']:.2f} "
            f"| %B={bb['pct_b']:.3f} {'(near upper band)' if bb['pct_b'] > 0.8 else '(near lower band)' if bb['pct_b'] < 0.2 else ''}"
        )
        lines.append(
            f"Support: {sr['support']:.2f} ({sr['dist_to_support_pct']:+.1f}%) | "
            f"Resistance: {sr['resistance']:.2f} ({sr['dist_to_resistance_pct']:+.1f}%)"
        )

        # Volume trend: 20-day avg vs 90-day avg
        if volume is not None and len(volume) >= 90:
            vol_20d = float(volume.tail(20).mean())
            vol_90d = float(volume.tail(90).mean())
            vol_trend = (vol_20d / vol_90d - 1) * 100
            lines.append(
                f"Volume trend: 20d avg {vol_20d:,.0f} vs 90d avg {vol_90d:,.0f} "
                f"({vol_trend:+.1f}%) {'(rising volume = confirmation)' if vol_trend > 10 else ''}"
            )

        # Trend channel estimate: linear regression on 6-month close
        try:
            y = close.tail(126).values.astype(float)
            x = np.arange(len(y))
            slope, intercept = np.polyfit(x, y, 1)
            channel_proj_1q = intercept + slope * (len(y) + 63)   # ~1 quarter forward
            channel_proj_2q = intercept + slope * (len(y) + 126)
            lines.append(
                f"6M Linear trend slope: {slope:+.3f}/day | "
                f"Channel projection: 1Q={channel_proj_1q:.2f}  2Q={channel_proj_2q:.2f}"
            )
        except Exception as exc:
            logger.debug(
                "[fetcher] polyfit trend projection failed for %s (non-fatal): %s", ticker, exc,
            )

    # --- Fundamental valuation ratios (yfinance .info) ---
    lines.append("")
    lines.append("=== Fundamental Ratios ===")
    fundamentals_available = False
    eps_ttm_val: float | None = None
    try:
        info = yf.Ticker(yf_ticker).info or {}
        trailing_pe  = info.get("trailingPE")
        forward_pe   = info.get("forwardPE")
        pb           = info.get("priceToBook")
        eps_ttm      = info.get("trailingEps")
        eps_fwd      = info.get("forwardEps")
        mktcap       = info.get("marketCap", 0)
        ev_ebitda    = info.get("enterpriseToEbitda")
        price_sales  = info.get("priceToSalesTrailingTwelveMonths")

        fundamentals_available = any(v is not None for v in [trailing_pe, eps_ttm, pb, price_sales])
        if fundamentals_available:
            lines.append(
                f"Trailing P/E: {round(trailing_pe,2) if trailing_pe else 'N/A'} | "
                f"Forward P/E: {round(forward_pe,2) if forward_pe else 'N/A'} | "
                f"P/B: {round(pb,2) if pb else 'N/A'} | "
                f"EV/EBITDA: {round(ev_ebitda,2) if ev_ebitda else 'N/A'} | "
                f"P/S: {round(price_sales,2) if price_sales else 'N/A'}"
            )
            if eps_ttm:
                eps_ttm_val = eps_ttm
                lines.append(f"EPS (TTM): {eps_ttm:.2f} | EPS (Fwd): {eps_fwd or 'N/A'}")
                if trailing_pe:
                    lines.append(
                        f"EPS-implied price at P/E 20: {eps_ttm*20:.2f} | "
                        f"P/E 25: {eps_ttm*25:.2f} | P/E 30: {eps_ttm*30:.2f}"
                    )
            if mktcap:
                lines.append(f"Market Cap: {mktcap/1e7:.0f} Cr")
    except Exception as exc:
        logger.warning("[valuation_context] yfinance fundamentals failed for %s: %s", ticker, exc)

    if not fundamentals_available:
        lines.append("[yfinance] Fundamentals unavailable — falling back to Serper for ratio data.")
        try:
            fallback, found = _serper_fallback([
                f"{ticker} NSE PE ratio EPS earnings revenue {today.year}",
                f"{ticker} P/E price to earnings market cap valuation {today.year}",
            ], max_queries=2)
            lines.append(f"[Serper fallback — fundamentals]\n{fallback}")
            fallback_found = fallback_found or found
            notes.append("valuation ratios unavailable; Serper fallback "
                         + ("found results" if found else "found nothing"))
        except Exception as exc:
            lines.append(f"Serper fundamentals fallback also failed: {exc}")
            notes.append(f"valuation ratios unavailable; Serper fallback failed ({type(exc).__name__})")

    # --- Peer P/E from yfinance (data-driven, no opinion) ---
    peer_pes: list[float] = []
    if peer_tickers:
        lines.append("")
        lines.append("=== Peer Valuation (yfinance, no analyst input) ===")
        for peer in peer_tickers[:6]:
            try:
                p_info = yf.Ticker(_nse_ticker(peer)).info or {}
                p_pe  = p_info.get("trailingPE")
                p_pb  = p_info.get("priceToBook")
                p_cur = p_info.get("currentPrice") or p_info.get("previousClose")
                if p_pe:
                    peer_pes.append(p_pe)
                lines.append(
                    f"  {peer}: Price={round(p_cur,2) if p_cur else 'N/A'} | "
                    f"P/E={round(p_pe,1) if p_pe else 'N/A'} | "
                    f"P/B={round(p_pb,2) if p_pb else 'N/A'}"
                )
            except Exception as exc:
                logger.debug(
                    "[fetcher] Peer valuation data unavailable for %s (non-fatal): %s", peer, exc,
                )
                lines.append(f"  {peer}: data unavailable")

        if peer_pes:
            median_pe = float(np.median(peer_pes))
            lines.append(f"Peer median P/E: {median_pe:.1f}")
            if eps_ttm_val and eps_ttm_val > 0:
                lines.append(
                    f"Fair value at peer-median P/E ({median_pe:.1f}) = "
                    f"{eps_ttm_val * median_pe:.2f}"
                )
        else:
            # SA-044: the search follows the chosen peers and their industry,
            # never a fixed sector's names.
            lines.append("[yfinance] No peer P/E data — falling back to Serper for the chosen peers.")
            queries = [f"{' '.join(peer_tickers[:3])} NSE PE ratio valuation {today.year}"]
            if peer_industry:
                queries.insert(0, f"India NSE {peer_industry} companies PE ratio peer comparison "
                                  f"{today.year}")
            try:
                fallback, found = _serper_fallback(queries, max_queries=len(queries))
                lines.append(f"[Serper fallback — peer P/E]\n{fallback}")
                notes.append("peer P/E unavailable; Serper fallback (chosen peers) "
                             + ("found results" if found else "found nothing"))
            except Exception as exc:
                lines.append(f"Serper peer fallback also failed: {exc}")
                notes.append(f"peer P/E unavailable; Serper fallback failed ({type(exc).__name__})")

    # --- Seasonal pattern ---
    if not df.empty:
        seasonal = get_seasonal_pattern(df)
        today_month = date.today().month
        strong = [m for m, r in seasonal.items() if r > 1.5]
        weak   = [m for m, r in seasonal.items() if r < -1.5]
        cur_avg = seasonal.get(today_month)
        lines.append("")
        lines.append(
            f"Seasonality: Historically strong months={strong} | Weak months={weak} | "
            f"Current month avg return: {cur_avg:+.2f}%" if cur_avg is not None
            else f"Seasonality: Historically strong={strong} | Weak={weak}"
        )

    text = "\n".join(lines)
    as_of = _last_bar_date(df) if price_history_available else None
    source = "yfinance" if not notes else "yfinance+serper"   # every note so far is a search
    if not peer_tickers:
        notes.append("no peers to compare with")
    if price_history_available and fundamentals_available:
        max_age = price_max_age_days()
        stale = is_stale(as_of, max_age)
        return FetchResult(
            text, STATUS_STALE if stale else STATUS_OK, source, as_of=as_of,
            reason=join_reasons([
                f"last price bar {as_of} is older than {max_age} days" if stale else None,
                *notes,
            ]),
        )
    if not price_history_available and not fundamentals_available and not fallback_found:
        return FetchResult(text, STATUS_EMPTY, source, reason=join_reasons(notes))
    return FetchResult(text, STATUS_FALLBACK, source, as_of=as_of, reason=join_reasons(notes))


# ---------------------------------------------------------------------------
# Convenience: full technical context string for prompt injection
# ---------------------------------------------------------------------------

def _last_bar_date(df: pd.DataFrame) -> str | None:
    """ISO date of a price frame's newest bar with a close; None when it cannot
    be read (FIX-038: a newest row without prices is not the as-of)."""
    try:
        if "Close" in df.columns:
            df = df.dropna(subset=["Close"])
        return pd.Timestamp(df.index[-1]).date().isoformat()
    except Exception:
        return None


def get_technical_context(ticker: str, *, sector: str) -> str:
    """
    Returns a formatted string summarising technical indicators for prompt injection.
    `sector` chooses the benchmark index (SA-010; see `sector_benchmark`).
    """
    return get_technical_result(ticker, sector=sector).text


def get_technical_result(ticker: str, *, sector: str):
    """
    `get_technical_context` with its outcome (SA-002), from the structured
    `compute_technicals` result rather than the sentence it renders:

    - no usable history (`error`): `empty` — the TATAMOTORS 404 case, which
      rendered "Technical data unavailable for ..." and was recorded `ok`;
    - newest bar older than the price freshness bound: `stale` (a delisted
      or frozen symbol still returns its last bars);
    - otherwise `ok`, with `as_of` the newest bar.

    SA-010: correlation and beta are measured against `sector`'s benchmark,
    which `benchmark` in the provenance names. When they cannot be measured
    the prompt says "unavailable" and `reason` says why; the status stays the
    stock's own, because the benchmark is context for its price history.
    """
    from services.data.context.fetch_result import (
        STATUS_EMPTY, STATUS_OK, STATUS_STALE, FetchResult, is_stale, join_reasons,
        price_max_age_days,
    )

    index_ticker, label = sector_benchmark(sector)
    df = get_price_history(ticker, years=settings.PRICE_HISTORY_YEARS)
    # SA-008: the symbol the bars were downloaded for; the decision gate checks
    # it against the instrument the ticker resolves to.
    symbol = (getattr(df, "attrs", None) or {}).get("symbol")
    tech = compute_technicals(df)
    seasonal = get_seasonal_pattern(df)
    corr = get_peer_correlation(ticker, index_ticker)
    missing = corr.get("unavailable")
    logger.info(
        "[technicals] %s sector=%s benchmark=%s (%s): %s", ticker, sector or "-",
        index_ticker, label,
        f"unavailable — {missing}" if missing else
        f"correlation {corr['correlation']} beta {corr['beta']} over {corr['sessions']} returns",
    )

    if "error" in tech:
        return FetchResult(
            f"Technical data unavailable for {ticker}: {tech['error']}",
            STATUS_EMPTY, "yfinance",
            as_of=_last_bar_date(df) if not df.empty else None,
            reason=f"{tech['error']} ({len(df)} bars)", symbol=symbol,
            benchmark=index_ticker,
        )

    as_of = _last_bar_date(df)
    max_age = price_max_age_days()
    stale = is_stale(as_of, max_age)
    reason = join_reasons([
        f"last price bar {as_of} is older than {max_age} days" if stale else None,
        f"{label} correlation unavailable: {missing}" if missing else None,
    ])
    return FetchResult(
        _format_technicals(ticker, tech, seasonal, corr, label),
        STATUS_STALE if stale else STATUS_OK, "yfinance", as_of=as_of, reason=reason,
        symbol=symbol, benchmark=index_ticker,
    )


def _format_technicals(ticker: str, tech: dict, seasonal: dict, corr: dict,
                       benchmark_label: str) -> str:
    """The prompt text. With a measured Nifty Auto correlation it is
    byte-identical to the pre-SA-010 string; any other benchmark is named by
    its own label, and an unmeasured one reads "unavailable", not a number."""
    strong_months = [m for m, r in seasonal.items() if r > 1.0]
    weak_months = [m for m, r in seasonal.items() if r < -1.0]
    if corr.get("unavailable"):
        corr_line = (f"{benchmark_label} Correlation: unavailable | Beta: unavailable "
                     f"({corr['unavailable']})")
    else:
        corr_line = f"{benchmark_label} Correlation: {corr['correlation']} | Beta: {corr['beta']}"

    return (
        f"=== Technical Data: {ticker} ===\n"
        f"Current Price: ₹{tech['current_price']} | "
        f"52W High: ₹{tech['52w_high']} ({tech['price_vs_52w_high_pct']}%) | "
        f"52W Low: ₹{tech['52w_low']} ({tech['price_vs_52w_low_pct']}%)\n"
        f"RSI(14): {tech['rsi']} | "
        f"MACD: {tech['macd']['macd']} / Signal: {tech['macd']['signal']} | "
        f"Histogram: {tech['macd']['histogram']}\n"
        f"Bollinger Bands: Upper={tech['bollinger_bands']['upper']} | "
        f"Middle={tech['bollinger_bands']['middle']} | "
        f"Lower={tech['bollinger_bands']['lower']} | %B={tech['bollinger_bands']['pct_b']}\n"
        f"Support: ₹{tech['support_resistance']['support']} "
        f"({tech['support_resistance']['dist_to_support_pct']}% away) | "
        f"Resistance: ₹{tech['support_resistance']['resistance']} "
        f"({tech['support_resistance']['dist_to_resistance_pct']}% away)\n"
        f"{corr_line}\n"
        f"Seasonally strong months: {strong_months or 'None'} | "
        f"Weak months: {weak_months or 'None'}"
    )
