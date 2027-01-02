"""
config/settings/base.py
========================
All static configuration values for the Automobile Agent system.
Edit this file (or set environment variables) to customize:
  - API keys
  - LLM model names and parameters
  - Agent weights
  - Data-source URLs / limits
  - Output paths

Environment variables take precedence over the defaults below.
Load a .env file by running `pip install python-dotenv` and calling
`load_dotenv()` before importing this module, or set vars in your shell.
"""

import os
from dotenv import load_dotenv

load_dotenv()  # reads .env in project root if present

from .loader import cfg  # env > config.yaml > fallback (loader.py)  # noqa: E402

# ---------------------------------------------------------------------------
# LLM  (OpenRouter — observability via tools/run_logger.py logs/agent_calls.jsonl)
# ---------------------------------------------------------------------------
OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "your-openrouter-api-key-here")
OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"

# Hybrid model tiers — rationale + retirement history documented in config.yaml.
LLM_MODEL_FAST: str      = cfg("llm.model_fast",      env="LLM_MODEL_FAST",      fallback="deepseek/deepseek-v4.1-flash-1214")
LLM_MODEL_REASONING: str = cfg("llm.model_reasoning", env="LLM_MODEL_REASONING", fallback="xiaomi/mimo-v2.6-pro")
LLM_MODEL_BULK: str      = cfg("llm.model_bulk",      env="LLM_MODEL_BULK",      fallback="deepseek/deepseek-v4-flash")
LLM_TEMPERATURE: float = cfg("llm.temperature", env="LLM_TEMPERATURE", fallback=0.2)
LLM_MAX_TOKENS: int = cfg("llm.max_tokens", env="LLM_MAX_TOKENS", fallback=2048)
LLM_TIMEOUT_SECONDS: int = cfg("llm.timeout_seconds", env="LLM_TIMEOUT_SECONDS", fallback=60)

# Token cost rates (USD per million tokens) for telemetry — BULK tier defaults
# (deepseek-v4-flash, OpenRouter 2026-07-02). Override if you repoint the tiers.
LLM_INPUT_COST_PER_M: float = cfg("llm.input_cost_per_m", env="LLM_INPUT_COST_PER_M", fallback=0.09)
LLM_OUTPUT_COST_PER_M: float = cfg("llm.output_cost_per_m", env="LLM_OUTPUT_COST_PER_M", fallback=0.18)

# Per-model cost rates (AUD-105) — the flat rates above remain the unknown-model
# fallback. Values: (input_usd_per_m, output_usd_per_m). Source of truth is
# config.yaml llm.cost_rates; this dict is the shipped default.
_DEFAULT_COST_RATES = {
    "deepseek/deepseek-v4.1-flash-1214": (0.019, 0.13),
    "xiaomi/mimo-v2.6-pro": (0.435, 0.87),
    "deepseek/deepseek-v4-flash": (0.09, 0.18),
    "deepseek/deepseek-v4.1-flash-1017": (0.045, 0.25),
    "z-ai/glm-5.2": (1.218, 3.828),
    "qwen/qwen3.6-flash": (0.1875, 1.125),
}
LLM_COST_RATES: dict[str, tuple[float, float]] = {
    str(k): (float(v[0]), float(v[1]))
    for k, v in (cfg("llm.cost_rates", fallback=_DEFAULT_COST_RATES) or {}).items()
    if isinstance(v, (list, tuple)) and len(v) == 2
}


def llm_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Tier-correct USD cost of one LLM call (AUD-105)."""
    in_rate, out_rate = LLM_COST_RATES.get(
        model, (LLM_INPUT_COST_PER_M, LLM_OUTPUT_COST_PER_M))
    return (prompt_tokens * in_rate + completion_tokens * out_rate) / 1_000_000


# ---------------------------------------------------------------------------
# Data / Search APIs
# ---------------------------------------------------------------------------
SERPER_API_KEY: str = os.getenv("SERPER_API_KEY", "")        # Google search via Serper — single paid key, all sectors
TAVILY_API_KEY: str = os.getenv("TAVILY_API_KEY", "")        # Full-page extraction (Policy agent)
ATEVE_API_KEY: str = os.getenv("ATEVE_API_KEY", "")          # PR-049: the search shadow's Ateve call only

# Dedicated Serper key for PI Prospect GMP capture. A SECRET, so env= is
# correct here — the carve-out in the no-env-for-toggles rule. Kept separate
# from SERPER_API_KEY on purpose: the shared key runs at ~83 calls/day against
# a 2,500/mo cap (measured 2026-08-13), leaving no room for IPO polling.
SERPER_API_KEY_IPO: str = os.getenv("SERPER_API_KEY_IPO", "")


def get_serper_key(sector: str) -> str:
    """
    Return the Serper API key for the given sector.

    Single paid key now serves all sectors — `sector` is kept for call-site
    compatibility (bundle_builder passes it) but no longer
    affects which key is returned.
    """
    return SERPER_API_KEY
NEWSAPI_KEY: str = os.getenv("NEWSAPI_KEY", "")

# ---------------------------------------------------------------------------
# Stock / Market defaults
# ---------------------------------------------------------------------------
DEFAULT_EXCHANGE: str = "NSE"          # NSE | BSE
DEFAULT_CURRENCY: str = "INR"
PRICE_HISTORY_YEARS: int = cfg("data_fetch.price_history_years", fallback=10)          # years of OHLCV history
TECHNICAL_REFRESH_INTERVAL_MIN: int = cfg("data_fetch.technical_refresh_interval_min", fallback=15)

# SA-010: the index each sector's technicals measure correlation and beta
# against, as (yfinance symbol, prompt label). The caller names the sector;
# there is no default index. "generic" is the deliberate policy for a stock
# with no sector index of its own, and for any sector not listed: the broad
# market, labelled as such, never another sector's index.
SECTOR_BENCHMARKS: dict[str, tuple[str, str]] = {
    "automobile":       ("^CNXAUTO",   "Nifty Auto"),
    "banking_bfsi":     ("^NSEBANK",   "Nifty Bank"),
    "it_sector":        ("^CNXIT",     "Nifty IT"),
    "renewable_energy": ("^CNXENERGY", "Nifty Energy"),
    "generic":          ("^NSEI",      "Nifty 50 (broad market)"),
}

# ---------------------------------------------------------------------------
# Agent execution
# ---------------------------------------------------------------------------
AGENT_TIMEOUT_SECONDS: int = cfg("agent_execution.timeout_seconds", env="AGENT_TIMEOUT_SECONDS", fallback=120)
MAX_RETRIES: int = cfg("agent_execution.max_retries", env="MAX_RETRIES", fallback=3)
RETRY_DELAY_SECONDS: float = cfg("agent_execution.retry_delay_seconds", env="RETRY_DELAY_SECONDS", fallback=2.0)

# ---------------------------------------------------------------------------
# Signal Aggregator – agent weights (must sum to 1.0)
# ---------------------------------------------------------------------------
_DEFAULT_AGENT_WEIGHTS: dict[str, float] = {
    "sales_demand":       0.15,
    "raw_materials":      0.09,
    "fundamentals":       0.18,
    "pattern_analysis":   0.11,
    "sentiment":          0.04,
    "policy_regulatory":  0.09,
    "competitive_intel":  0.09,
    "risk_macro":         0.13,
    "valuation_catalyst": 0.12,
}
AGENT_WEIGHTS: dict[str, float] = cfg("agent_weights", fallback=_DEFAULT_AGENT_WEIGHTS)

# Score thresholds for the final Automobile Stock Score
_DEFAULT_SCORE_THRESHOLDS: dict[str, tuple[float, float]] = {
    "strong_buy":  (0.75, 1.00),
    "buy":         (0.55, 0.75),
    "neutral":     (0.40, 0.55),
    "sell":        (0.20, 0.40),
    "strong_sell": (0.00, 0.20),
}
SCORE_THRESHOLDS: dict[str, tuple[float, float]] = {
    k: tuple(v) for k, v in cfg("score_thresholds", fallback=_DEFAULT_SCORE_THRESHOLDS).items()
}

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE: str = os.getenv("LOG_FILE", "logs/automobile_agent.log")

# Permanent log/telemetry archive (services/data/stores/log_store.py).
# Lives under data/ so it sits on the Railway volume and SURVIVES DEPLOYS —
# Railway console logs rotate per-deployment and are lost otherwise.
TELEMETRY_DB_PATH: str = cfg("logging.telemetry_db_path", env="TELEMETRY_DB_PATH", fallback="data/telemetry.db")
# DATA-2: the nightly bridge from logs to daily figures, and the request times
# it counts (config.yaml `metrics`).
METRICS_ENABLED: bool = bool(cfg("metrics.enabled", env="METRICS_ENABLED", fallback=True))
METRICS_DB_PATH: str = cfg("metrics.db_path", env="METRICS_DB_PATH", fallback="data/metrics.db")
PAGE_TIMES_ENABLED: bool = bool(cfg("metrics.page_times_enabled", env="PAGE_TIMES_ENABLED", fallback=True))
# DATA-3: closed months of the run logs go to the backup's bucket (config.yaml `history`).
HISTORY_ENABLED: bool = bool(cfg("history.enabled", env="HISTORY_ENABLED", fallback=True))
HISTORY_VOLUME_DAYS: int = int(cfg("history.volume_days", env="HISTORY_VOLUME_DAYS", fallback=90))
# LOG-1: the console archive on the volume (config.yaml `logging.console_archive`).
CONSOLE_ARCHIVE_ENABLED: bool = cfg("logging.console_archive.enabled", env="CONSOLE_ARCHIVE_ENABLED", fallback=True)
LOG_ARCHIVE_WARN_MB: int = cfg("logging.console_archive.warn_above_mb", env="LOG_ARCHIVE_WARN_MB", fallback=250)
# DATA-1: the archive stops writing while the volume has less than this free, so that a
# log loop cannot fill the disk the ledgers are on. 0 switches the brake off.
LOG_ARCHIVE_STOP_FREE_MB: int = cfg("logging.console_archive.stop_below_free_mb", env="LOG_ARCHIVE_STOP_FREE_MB", fallback=300)
# LOG-2 step B: nothing deletes records any more, so the watchdog warns when the
# data volume's free space falls below this (config.yaml `watchdog`).
VOLUME_FREE_WARN_MB: int = cfg("watchdog.volume_free_warn_mb", env="VOLUME_FREE_WARN_MB", fallback=500)
# DATA-1: ... and this many days before that will happen at the last month's pace.
VOLUME_WARN_DAYS_AHEAD: int = cfg("watchdog.volume_warn_days_ahead", env="VOLUME_WARN_DAYS_AHEAD", fallback=60)
# FIX-057: when the watchdog calls a delivery channel failing or stuck, and how
# long after the morning brief's or Sunday review's time it looks for the run.
OUTBOX_DEAD_WARN_ROWS: int = cfg("watchdog.outbox_dead_rows", env="OUTBOX_DEAD_WARN_ROWS", fallback=2)
OUTBOX_WAITING_WARN_MINUTES: int = cfg("watchdog.outbox_waiting_minutes", env="OUTBOX_WAITING_WARN_MINUTES", fallback=180)
DELIVERY_JOB_GRACE_HOURS: float = cfg("watchdog.delivery_job_grace_hours", env="DELIVERY_JOB_GRACE_HOURS", fallback=3)
# SA-042: the outside witness for missed jobs (core/ops/witness.py; config.yaml
# `ops.witness`). The ping key is a secret: Railway/.env only, never config.yaml.
# Unset, the witness is off (the default in tests and local runs).
HC_PING_KEY: str = os.getenv("HC_PING_KEY", "")
WITNESS_PING_URL: str = cfg("ops.witness.ping_url", fallback="https://hc-ping.com")
WITNESS_TIMEOUT_SECONDS: float = float(cfg("ops.witness.timeout_seconds", fallback=3))
WITNESS_CHECKS: dict = dict(cfg("ops.witness.checks", fallback=None) or {})
# SA-041: the check pinged while GET /ops/status is not RED; "" = none.
WITNESS_STATUS_GREEN: str = str(cfg("ops.witness.status_green", fallback="") or "")

# SA-040: per-source fetch health and new kinds of warning
# (services/data/stores/source_health.py).
SOURCE_HEALTH_ENABLED: bool = bool(cfg("ops.source_health_enabled", fallback=True))
SOURCE_HEALTH_SOURCES: list = list(cfg("ops.source_health.sources", fallback=None) or [])
SOURCE_HEALTH_LOGGERS: list = list(cfg("ops.source_health.signature_loggers", fallback=None) or [])
SOURCE_HEALTH_SEED_DAYS: int = int(cfg("ops.source_health.seed_days", fallback=30))
SOURCE_HEALTH_KNOWN_NOISE: list = list(cfg("ops.source_health.known_noise", fallback=None) or [])

# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------
OUTPUT_DIR: str = os.getenv("OUTPUT_DIR", "outputs")
REPORT_FORMAT: str = os.getenv("REPORT_FORMAT", "json")   # json | markdown

# ---------------------------------------------------------------------------
# Data-source URLs (customizable without touching agent code)
# ---------------------------------------------------------------------------
FADA_DATA_URL: str = "https://www.fada.in/news/monthly-reports"
SIAM_DATA_URL: str = "https://www.siam.in/statistics.aspx"
VAHAN_DATA_URL: str = "https://vahan.parivahan.gov.in/vahan4dashboard/"
DGFT_DATA_URL: str = "https://www.dgft.gov.in"
CARS24_PRICE_URL: str = "https://www.cars24.com/buy-used-cars/"
CARDEKHO_PRICE_URL: str = "https://www.cardekho.com/used-cars"

# News sources for NLP
NEWS_SOURCES: list[str] = [
    "reuters.com",
    "economictimes.indiatimes.com",
    "bloomberg.com",
    "moneycontrol.com",
    "livemint.com",
]

# ---------------------------------------------------------------------------
# Phase 2 – Live Data Feed settings
# ---------------------------------------------------------------------------

# yfinance: NSE tickers need ".NS" suffix (e.g. MARUTI → MARUTI.NS)
YFINANCE_SUFFIX: str = ".NS"

# Ticker → provider-symbol mappings (aliases, renames, demergers) live in the
# instrument registry, config/instruments.yaml (SA-008): effective-dated, with
# evidence, and read through symbol_resolver.resolve_identity. The former
# YF_SYMBOL_OVERRIDES dict here had no dates and no identity status.

# Number of news articles to fetch per Serper/NewsAPI query
NEWS_ARTICLES_PER_QUERY: int = cfg("data_fetch.news_articles_per_query", env="NEWS_ARTICLES_PER_QUERY", fallback=5)

# Max Serper search queries per agent run (to control API cost)
SERPER_MAX_QUERIES: int = cfg("data_fetch.serper_max_queries", env="SERPER_MAX_QUERIES", fallback=3)

# F1: when the RL daily review's /news query yields no in-window article, allow
# ONE extra /search call per blind ticker-day. Kill-switch — flip in config.yaml.
NEWS_CONTEXT_FALLBACK_SEARCH: bool = cfg("data_fetch.news_context_fallback_search", fallback=True)

# F1: Google recency bound for the RL news query ("qdr:d"/"qdr:w"/"qdr:m", ""
# disables). Must be at least as wide as the daily review's window_days=3.
NEWS_CONTEXT_RECENCY: str = cfg("data_fetch.news_context_recency", fallback="qdr:w")

# F6: recency bound for the shared fetch_news_context() path (analyst bundle,
# research loop, indicator price fallback). One month keeps quarterly-results
# context while cutting the months-to-years-old articles that path used to serve.
NEWS_SEARCH_RECENCY: str = cfg("data_fetch.news_search_recency", fallback="qdr:m")

# PR-043: the search shadow. After each unified analysis returns, the company
# search's query also goes to each engine in search_shadow.engines (through
# OpenRouter; Ateve directly, PR-049), and every result list is written to data/logs/search_shadow.jsonl.
# The analysis reads nothing from it. `enabled: false` is the rollback; the
# budget counts each engine's calls per week, Saturday 00:00 IST to Friday, so
# the Saturday deep dives come first.
SEARCH_SHADOW_ENABLED: bool = cfg("search_shadow.enabled", env="SEARCH_SHADOW_ENABLED", fallback=False)
SEARCH_SHADOW_ENGINES: list = cfg("search_shadow.engines", fallback=[])
SEARCH_SHADOW_WEEKLY_BUDGET: int = cfg("search_shadow.weekly_budget", env="SEARCH_SHADOW_WEEKLY_BUDGET", fallback=200)
SEARCH_SHADOW_MAX_RESULTS: int = cfg("search_shadow.max_results", fallback=10)
SEARCH_SHADOW_MODEL: str = cfg("search_shadow.model", fallback="") or LLM_MODEL_BULK
SEARCH_SHADOW_PAGE_TIMEOUT_SECONDS: float = cfg("search_shadow.page_timeout_seconds", fallback=12)

# PR-021: reported financials. After each unified analysis returns, NSE's
# results filings of the company (Yahoo where NSE has none) go to the dated
# store, and the block they would have given goes to
# data/logs/reported_financials.jsonl. The analysis reads nothing from it.
# `enabled: false` is the rollback.
REPORTED_FINANCIALS_ENABLED: bool = cfg("reported_financials.enabled", env="REPORTED_FINANCIALS_ENABLED", fallback=False)
REPORTED_FINANCIALS_DATA_DIR: str = cfg("reported_financials.data_dir", fallback="data/financials")
REPORTED_FINANCIALS_MAX_DOCUMENTS: int = cfg("reported_financials.max_documents_per_run", fallback=40)

# F6: the preopen shock rater scores OVERNIGHT moves — it gets a tighter bound
# (a week, not a day, so Monday still sees Friday-night and weekend news).
PREOPEN_NEWS_RECENCY: str = cfg("data_fetch.preopen_news_recency", fallback="qdr:w")

# Quarterly financials: how many quarters to look back
FINANCIALS_LOOKBACK_QUARTERS: int = cfg("data_fetch.financials_lookback_quarters", env="FINANCIALS_LOOKBACK_QUARTERS", fallback=4)

# Technical indicators
RSI_PERIOD: int = 14
MACD_FAST: int = 12
MACD_SLOW: int = 26
MACD_SIGNAL: int = 9
BB_PERIOD: int = 20
BB_STD: float = 2.0

# yfinance tickers for macro data (no API key needed)
CRUDE_OIL_TICKER: str = "CL=F"          # WTI Crude Oil Futures
INR_USD_TICKER: str = "INR=X"           # INR per USD
STEEL_TICKER: str = "SLX"               # Steel ETF (proxy)
ALUMINIUM_TICKER: str = "AA"            # Alcoa (proxy for aluminium price)
PLATINUM_TICKER: str = "PPLT"           # Aberdeen Platinum ETF (catalytic converters)
PALLADIUM_TICKER: str = "PALL"          # Aberdeen Palladium ETF (catalytic converters)
BRENT_TICKER: str = "BZ=F"             # Brent Crude Futures (polymer cost proxy)

# RBI policy repo rate (FIX-040): a reviewed figure, the only one the analyst is told; nothing
# is parsed from search results. After each MPC decision, copy the rate, the stance and the
# decision day from RBI's own press release (rbi.org.in) and name it in RBI_REPO_RATE_SOURCE.
# The figure is told, with its date, only until the next scheduled decision day below (or for
# RBI_REPO_RATE_MAX_AGE_DAYS when the calendar lists none after it); then the analyst reads
# "unavailable", the macro section is `stale` and a "[macro] RBI repo rate not told" warning
# is logged on every analysis until the figure is updated.
RBI_REPO_RATE_PCT: str = "6.00"
RBI_REPO_RATE_STANCE: str = "calibrated tightening"
RBI_REPO_RATE_DATE: str = "2026-12-04"   # the MPC decision day that set the two lines above
RBI_REPO_RATE_SOURCE: str = (
    "RBI, Monetary Policy Statement, 2026-27: Resolution of the MPC, 2 to 4 Dec 2026 "
    "(press release 2026-2027/1638, 4 Dec 2026): the policy repo rate increased by 50 bps "
    "to 6.00 per cent; the MPC decided to retain the stance of calibrated tightening"
)
# The last day of each scheduled MPC meeting, its decision day: RBI's schedule for 2026-27,
# press release of 23 Mar 2026 (RBI Act, Section 45ZI). Add the next year's when RBI
# publishes it.
RBI_MPC_DECISION_DATES: tuple[str, ...] = (
    "2026-04-08", "2026-06-05", "2026-08-05", "2026-10-07", "2026-12-04", "2027-02-05",
)
RBI_REPO_RATE_MAX_AGE_DAYS: int = 70     # the MPC's longest scheduled gap is about 65 days

# Peer OEM tickers for correlation (NSE .NS suffix applied automatically)
PEER_TICKERS: list[str] = [
    "MARUTI", "TATAMOTORS", "M&M", "HEROMOTOCO",
    "BAJAJ-AUTO", "EICHERMOT", "TVSMOTORS",
]

# ---------------------------------------------------------------------------
# Phase 4 – Scheduler
# ---------------------------------------------------------------------------

# Master switch — set to true in .env to activate periodic runs
SCHEDULER_ENABLED: bool = cfg("scheduler.enabled", env="SCHEDULER_ENABLED", fallback=False)

# SA-037: a critical job that fell due while the app was away runs once when it
# is back, if it is not too late (services/scheduler/python/catch_up.py). The
# critical jobs are ops.witness.checks; ALSO names those that decide buys.
SCHEDULER_CATCH_UP_ENABLED: bool = cfg("scheduler.catch_up.enabled", env="SCHEDULER_CATCH_UP_ENABLED", fallback=True)
SCHEDULER_CATCH_UP_ALSO: list = list(cfg("scheduler.catch_up.also", fallback=None) or [])

# Cron expression for scheduled runs (default: weekdays at 8:30am IST)
# Format: "minute hour day-of-month month day-of-week"
SCHEDULER_CRON: str = cfg("scheduler.cron", env="SCHEDULER_CRON", fallback="30 8 * * 1-5")

# Tickers to analyse on each scheduled run
SCHEDULER_TICKERS: list[str] = list(cfg(
    "scheduler.tickers", env="SCHEDULER_TICKERS",
    fallback=["MARUTI", "TATAMOTORS", "M&M", "HEROMOTOCO", "BAJAJ-AUTO"],
))

# SQLite database path for storing historical scores
SCORE_DB_PATH: str = os.getenv("SCORE_DB_PATH", "data/scores.db")

# Alert thresholds — fire an alert when score changes by this much between runs
ALERT_SCORE_CHANGE_THRESHOLD: float = cfg("scheduler.alert_score_change_threshold", env="ALERT_SCORE_CHANGE_THRESHOLD", fallback=0.10)

# Alert when verdict changes (e.g. BUY → NEUTRAL)
ALERT_ON_VERDICT_CHANGE: bool = cfg("scheduler.alert_on_verdict_change", env="ALERT_ON_VERDICT_CHANGE", fallback=True)

# Notification channels — comma-separated list: console,file,webhook
ALERT_CHANNELS: list[str] = list(cfg("scheduler.alert_channels", env="ALERT_CHANNELS", fallback=["console", "file"]))

# Webhook URL for alert notifications (Slack, Discord, custom)
ALERT_WEBHOOK_URL: str = os.getenv("ALERT_WEBHOOK_URL", "")

# Path to write alert log file (used when "file" is in ALERT_CHANNELS)
ALERT_LOG_FILE: str = os.getenv("ALERT_LOG_FILE", "outputs/alerts.log")

# How many past run records to retain per ticker in the DB
SCORE_HISTORY_MAX_ROWS: int = cfg("scheduler.score_history_max_rows", env="SCORE_HISTORY_MAX_ROWS", fallback=90)  # ~3 months daily

# ---------------------------------------------------------------------------
# Phase 5 – RL Feedback / Adaptive Prediction Loop
# ---------------------------------------------------------------------------

# Root directory for all prediction JSON files
PREDICTION_DATA_DIR: str = os.getenv("PREDICTION_DATA_DIR", "data/predictions")

# How many trading days forward to forecast on month-start
FORECAST_HORIZON_DAYS: int = cfg("rl.forecast_horizon_days", fallback=30)

# Maximum weight change applied in a single daily adaptation step (per agent)
WEIGHT_MAX_STEP: float = cfg("rl.weight_max_step", fallback=0.05)

# Maximum total drift any agent weight is allowed to move from its base value
WEIGHT_MAX_DRIFT: float = cfg("rl.weight_max_drift", fallback=0.15)

# Minimum rolling days required before weight adaptation kicks in
WEIGHT_MIN_OBSERVATIONS: int = cfg("rl.weight_min_observations", fallback=3)

# SA-039 learning containment: "adapt" (learned weights and lesson emphasis act)
# or "observe" (sector default weights, no weight writes, lessons recorded only).
# Read at call time through core.intelligence.rl.learning_mode, which fails
# closed to "observe" on any other value; a missing key is "observe" too.
RL_LEARNING_MODE: str = cfg("rl.learning_mode", env="RL_LEARNING_MODE", fallback="observe")

# SA-003 decision gate: "record" (compute and record which analyses, forecasts,
# reviews and buys the essential-data gate would stop; change nothing) or
# "enforce" (stop them). Read at call time through
# backend.shared.pipeline.decision_gate, which fails closed to "enforce" on any
# other value.
DECISION_GATE_MODE: str = cfg("decision_gate.mode", env="DECISION_GATE_MODE", fallback="record")

# Accuracy window: how many recent days are used to judge agent direction accuracy
WEIGHT_ACCURACY_WINDOW: int = cfg("rl.weight_accuracy_window", fallback=7)

# Thresholds for weight boost / penalty
WEIGHT_BOOST_HIT_RATE: float = cfg("rl.weight_boost_hit_rate", fallback=0.70)    # ≥70% hit rate → apply weight boost
WEIGHT_PENALTY_HIT_RATE: float = cfg("rl.weight_penalty_hit_rate", fallback=0.40)  # ≤40% hit rate → apply weight penalty

# Cron expression for the daily feedback review job. Fields are fed RAW into
# an APScheduler CronTrigger with timezone="Asia/Kolkata" — write IST times and
# NAMED days only. (AUD-038: the old "0 11 * * 1-5" was meant as 16:30-IST-as-UTC,
# but APScheduler read it as 11:00 IST Tue–Sat — numeric cron days are 0=Mon.)
FEEDBACK_CRON: str = cfg("scheduler.feedback_cron", env="FEEDBACK_CRON", fallback="30 16 * * mon-fri")

# ---------------------------------------------------------------------------
# P5 — Regime Detection Thresholds
# ---------------------------------------------------------------------------

# Regime detection thresholds — algorithm constants, not env-configurable
VIX_VOLATILE_THRESHOLD: float  = cfg("regime.vix_volatile_threshold", fallback=22.0)   # VIX above this → volatile macro
VIX_LOW_VOL_THRESHOLD: float   = cfg("regime.vix_low_vol_threshold", fallback=14.0)   # VIX below this → calm/trending
FII_PROXY_THRESHOLD_PCT: float = cfg("regime.fii_proxy_threshold_pct", fallback=1.0)    # Nifty 5-day move threshold for FII proxy
RSI_OVERBOUGHT: float          = cfg("regime.rsi_overbought", fallback=70.0)   # RSI above this → overbought
RSI_OVERSOLD: float            = cfg("regime.rsi_oversold", fallback=30.0)   # RSI below this → oversold
# Global-stress escalation (spec 2026-07-27): direct crude/rupee/US inputs so
# a world shock can escalate the regime before India VIX fully reacts.
REGIME_BRENT_SHOCK_PCT: float   = cfg("regime.brent_shock_pct", fallback=8.0)    # Brent 5d % ≥ this → oil shock (India imports)
REGIME_USDINR_STRESS_PCT: float = cfg("regime.usdinr_stress_pct", fallback=1.5)  # USDINR 5d % ≥ this → rupee stress
REGIME_SPX_DROP_PCT: float      = cfg("regime.spx_drop_pct", fallback=-2.0)      # S&P last session % ≤ this → global risk-off
REGIME_GLOBAL_STRESS_MIN_SIGNALS: int = cfg("regime.global_stress_min_signals", fallback=2)

# Direction classification threshold for RL feedback (see STATIC_AUDIT.md #5)
RL_FLAT_THRESHOLD_PCT: float = cfg("rl.flat_threshold_pct", fallback=0.3)     # moves within ±0.3% classified as FLAT

# Early-exit: skip orchestrator re-run when direction correct + error below this %
# Set to 0.0 to disable early exit entirely.
RL_AGENT_RERUN_THRESHOLD_PCT: float = cfg("rl.agent_rerun_threshold_pct", fallback=0.5)

# Scheduler parallelism: how many tickers can be reviewed concurrently.
# Default 1 = sequential (safe without file locking).
# Set to 2-4 in .env once shared ledger locking (P1-7) is confirmed stable.
RL_SCHEDULER_MAX_WORKERS: int = cfg("rl.scheduler_max_workers", env="RL_SCHEDULER_MAX_WORKERS", fallback=1)

# ---------------------------------------------------------------------------
# Conviction Streak (P3) — tracker.py
# ---------------------------------------------------------------------------

# Streak length at which FeedbackAgent prompt receives a streak warning block
RL_STREAK_WARNING_THRESHOLD: int = cfg("rl.streak_warning_threshold", fallback=8)

# RSI amplifier applied to reversion_prior when sector RSI contradicts verdict
RL_RSI_AMPLIFIER: float = cfg("rl.rsi_amplifier", fallback=1.50)

# Absolute cap on reversion_prior including any amplification
RL_MAX_REVERSION_PRIOR: float = cfg("rl.max_reversion_prior", fallback=0.30)

# ---------------------------------------------------------------------------
# ThesisReviewer (Section 21) — thesis_reviewer.py
# ---------------------------------------------------------------------------

# ATR-relative trigger: threshold = max(floor, multiplier × atr_pct)
RL_ATR_THRESHOLD_FLOOR: float = cfg("rl.atr_threshold_floor", fallback=1.5)       # minimum trigger % regardless of ATR
RL_ATR_THRESHOLD_MULTIPLIER: float = cfg("rl.atr_threshold_multiplier", fallback=1.5)  # multiplier applied to ticker ATR%

# ---------------------------------------------------------------------------
# Lesson Propagation (P2) — ledger_propagator.py
# ---------------------------------------------------------------------------

# Confidence blend weights when merging a repeated lesson pattern
RL_LESSON_BLEND_EXISTING: float = cfg("rl.lesson_blend_existing", fallback=0.70)   # weight given to the accumulated signal
RL_LESSON_BLEND_INCOMING: float = cfg("rl.lesson_blend_incoming", fallback=0.30)   # weight given to the new confirmation

# Confidence bonus per new ticker independently confirming a shared lesson
RL_CROSS_TICKER_BOOST: float = cfg("rl.cross_ticker_boost", fallback=0.05)

VIX_FALLBACK: float = 17.0              # NORMAL regime midpoint; used on yfinance error
FII_PROXY_FALLBACK: float = 0.0         # Neutral; used on yfinance error
RSI_FALLBACK: float = 50.0              # Neutral; used on computation error

# Sector index tickers for RSI computation (yfinance symbols)
REGIME_SECTOR_TICKERS: dict[str, str] = {
    "automobile":      "^CNXAUTO",
    "banking_bfsi":    "^NSEBANK",
    "it_sector":       "^CNXIT",
    "renewable_energy": "^CNXENERGY",
}
REGIME_SECTOR_FALLBACK_TICKER: str = "^NSEI"    # Nifty 50 fallback
REGIME_VIX_TICKER: str = "^INDIAVIX"
REGIME_FII_PROXY_TICKER: str = "^NSEI"          # Nifty 50 for 5-day momentum proxy
REGIME_BRENT_TICKER: str  = "BZ=F"
REGIME_USDINR_TICKER: str = "INR=X"
REGIME_SPX_TICKER: str    = "^GSPC"

# P5 — Regime Multiplier Table
# Applied on top of learned WeightMemory weights (not stored, daily-only modifier).
# Agents not listed default to 1.0 (passthrough).
# Columns: MACRO_CRISIS, RISK_OFF, NORMAL, RISK_ON, MOMENTUM_EXTENDED, OVERSOLD
# ---------------------------------------------------------------------------
# P3-12 — Sector-Agent → Regime-Multiplier Role Mapping
#
# REGIME_MULTIPLIERS uses automobile agent names as canonical keys.
# For other sectors, map each agent to the automobile role it most closely
# represents so apply_regime_multipliers() can look up the right multiplier.
#
# If an agent is NOT listed here for its sector, it defaults to multiplier 1.0.
# ---------------------------------------------------------------------------
_DEFAULT_SECTOR_AGENT_REGIME_ROLE: dict[str, dict[str, str]] = {
    "banking_bfsi": {
        "fundamentals":  "fundamentals",       # earnings quality → fundamentals
        "risk":          "risk_macro",          # credit risk, NPA → risk_macro
        "macro_policy":  "policy_regulatory",  # RBI policy → policy_regulatory
        "institutional": "sentiment",           # FII/DII flows → sentiment
        "technical":     "pattern_analysis",   # chart patterns → pattern_analysis
        "business":      "valuation_catalyst", # loan book growth → valuation_catalyst
    },
    "it_sector": {
        "fundamentals":   "fundamentals",
        "risk_macro":     "risk_macro",
        "global_macro":   "risk_macro",         # US tech spend risk → risk_macro
        "peer_benchmark": "competitive_intel",  # TCS vs Infosys → competitive_intel
        "transcript_nlp": "sentiment",          # earnings call NLP → sentiment
        "technical":      "pattern_analysis",
        "valuation":      "valuation_catalyst",
    },
    "renewable_energy": {
        "fundamentals":     "fundamentals",
        "business":         "sales_demand",      # capacity pipeline → sales_demand
        "valuation":        "valuation_catalyst",
        "sentiment_policy": "policy_regulatory", # MNRE/CERC policy → policy_regulatory
        "technical":        "pattern_analysis",
        "risk":             "risk_macro",         # DISCOM/curtailment risk → risk_macro
    },
    "automobile": {
        # Identity mapping — automobile agents already match the canonical names
        "sales_demand":       "sales_demand",
        "raw_materials":      "raw_materials",
        "fundamentals":       "fundamentals",
        "pattern_analysis":   "pattern_analysis",
        "sentiment":          "sentiment",
        "policy_regulatory":  "policy_regulatory",
        "competitive_intel":  "competitive_intel",
        "risk_macro":         "risk_macro",
        "valuation_catalyst": "valuation_catalyst",
    },
    "generic": {
        "business": "sales_demand", "fundamentals": "fundamentals",
        "valuation": "valuation_catalyst", "technical": "pattern_analysis",
        "macro": "risk_macro", "risk": "risk_macro",
        "management": "competitive_intel", "earnings": "fundamentals",
    },
}

SECTOR_AGENT_REGIME_ROLE: dict[str, dict[str, str]] = cfg(
    "sector_agent_regime_role", fallback=_DEFAULT_SECTOR_AGENT_REGIME_ROLE,
)

_DEFAULT_REGIME_MULTIPLIERS: dict[str, dict[str, float]] = {
    "MACRO_CRISIS": {
        "risk_macro":         1.40,
        "fundamentals":       0.80,
        "sales_demand":       0.70,
        "sentiment":          0.80,
        "pattern_analysis":   0.90,
        "competitive_intel":  1.00,
        "valuation_catalyst": 0.90,
        "raw_materials":      1.00,
        "policy_regulatory":  1.00,
    },
    "RISK_OFF": {
        "risk_macro":         1.20,
        "fundamentals":       0.90,
        "sales_demand":       0.85,
        "sentiment":          0.90,
        "pattern_analysis":   0.95,
        "competitive_intel":  1.00,
        "valuation_catalyst": 0.95,
        "raw_materials":      1.00,
        "policy_regulatory":  1.00,
    },
    "NORMAL": {
        "risk_macro":         1.00,
        "fundamentals":       1.00,
        "sales_demand":       1.00,
        "sentiment":          1.00,
        "pattern_analysis":   1.00,
        "competitive_intel":  1.00,
        "valuation_catalyst": 1.00,
        "raw_materials":      1.00,
        "policy_regulatory":  1.00,
    },
    "RISK_ON": {
        "risk_macro":         0.90,
        "fundamentals":       1.10,
        "sales_demand":       1.10,
        "sentiment":          1.15,
        "pattern_analysis":   0.95,
        "competitive_intel":  1.00,
        "valuation_catalyst": 1.10,
        "raw_materials":      1.00,
        "policy_regulatory":  1.00,
    },
    "MOMENTUM_EXTENDED": {
        "risk_macro":         0.85,
        "fundamentals":       1.05,
        "sales_demand":       0.95,
        "sentiment":          0.80,
        "pattern_analysis":   1.20,
        "competitive_intel":  1.00,
        "valuation_catalyst": 1.10,
        "raw_materials":      1.00,
        "policy_regulatory":  1.00,
    },
    "OVERSOLD": {
        "risk_macro":         1.10,
        "fundamentals":       1.00,
        "sales_demand":       1.00,
        "sentiment":          0.90,
        "pattern_analysis":   1.30,
        "competitive_intel":  1.00,
        "valuation_catalyst": 1.05,
        "raw_materials":      1.00,
        "policy_regulatory":  1.00,
    },
}
REGIME_MULTIPLIERS: dict[str, dict[str, float]] = cfg(
    "regime_multipliers", fallback=_DEFAULT_REGIME_MULTIPLIERS,
)

# ---------------------------------------------------------------------------
# STATIC_AUDIT #4 — RL weight delta constants (moved from weight_adapter.py)
# These are algorithm parameters — plain constants, not env-configurable.
# ---------------------------------------------------------------------------

RL_BOOST: float               =  cfg("rl.boost", fallback=0.02)   # weight delta when hit_rate ≥ WEIGHT_BOOST_HIT_RATE
RL_PENALTY: float             = cfg("rl.penalty", fallback=-0.03)   # weight delta when hit_rate ≤ WEIGHT_PENALTY_HIT_RATE
RL_MISS_STREAK_PENALTY: float = cfg("rl.miss_streak_penalty", fallback=-0.05)   # base bias penalty at full bias_score
RL_BIAS_TRIGGER: float        =  cfg("rl.bias_trigger", fallback=0.55)   # bias score at which penalty starts scaling
RL_BIAS_FULL: float           =  cfg("rl.bias_full", fallback=0.70)   # bias score at which full penalty applies
RL_TIMING_FREE_WINDOW: int    =  cfg("rl.timing_free_window", fallback=3)      # lag ≤ N trading days → 0× timing penalty
RL_TIMING_PARTIAL_WINDOW: int =  cfg("rl.timing_partial_window", fallback=7)      # lag ≤ N trading days → 0.20× timing penalty

# Multi-window bias detection (Wave I: last hardcoded WeightAdapter constants).
# Parallel lists: rolling trading-day windows and their blend weights — recent
# windows dominate so one good day can't zero out a bad-run signal.
RL_BIAS_WINDOWS: list        = cfg("rl.bias_windows", fallback=[5, 10, 21])
RL_BIAS_WINDOW_WEIGHTS: list = cfg("rl.bias_window_weights", fallback=[0.50, 0.30, 0.20])

# Weight drift ceiling escape hatch: agents with ≥ N consecutive correct days
# are allowed to drift up to ESCAPE_MULTIPLIER × WEIGHT_MAX_DRIFT.
# Prevents the 0.15 cap from blocking learning on clearly reliable agents.
RL_WEIGHT_DRIFT_ESCAPE_DAYS: int = cfg("rl.weight_drift_escape_days", env="RL_WEIGHT_DRIFT_ESCAPE_DAYS", fallback=14)
RL_WEIGHT_DRIFT_ESCAPE_MULTIPLIER: float = cfg("rl.weight_drift_escape_multiplier", env="RL_WEIGHT_DRIFT_ESCAPE_MULTIPLIER", fallback=1.5)

# ---------------------------------------------------------------------------
# RL Intelligence Phase, Component 2 — Per-Agent Calibration Reward
# An agent earns a "calibration hit" when its own predicted_agent_scores[agent]
# lean (bullish if >= AGENT_BULLISH_THRESHOLD) matches the realized direction,
# independent of whether the ensemble verdict was correct. WeightAdapter blends
# this into the hit_rate that drives boost/penalty deltas. Flag default ON
# (user-confirmed); when False, behavior is byte-identical to pre-Component-2.
# ---------------------------------------------------------------------------
RL_CALIBRATION_REWARD_ENABLED: bool = cfg("rl.calibration_reward_enabled", env="RL_CALIBRATION_REWARD_ENABLED", fallback=True)
RL_CALIBRATION_WEIGHT: float = cfg("rl.calibration_weight", env="RL_CALIBRATION_WEIGHT", fallback=0.5)

# ---------------------------------------------------------------------------
# AUD-117 / AUD-077 — Hard-bind the graded/acted-on verdict to the learned
# composite. When True: (1) SignalAggregator.run rebinds report.verdict to
# verdict_from_composite(composite) (final_score untouched); (2) daily_review
# grades direction_correct against the FRESH daily (threshold) verdict instead
# of the frozen month-start predicted_verdict. Default OFF ⇒ byte-identical.
# config.yaml-only (no env override) — enable by flipping the yaml flag, not a
# Railway env var. Not a secret, so it belongs in config.yaml as the sole source.
# ---------------------------------------------------------------------------
RL_HARD_BIND_VERDICT_ENABLED: bool = cfg(
    "rl.hard_bind_verdict_enabled", fallback=False)

# ---------------------------------------------------------------------------
# F2 — market-wide fallback context for the daily review. When a ticker has no
# company-specific news, HIGH/MEDIUM items from the macro news cache (already
# fetched 4x a day by MacroNewsFetcher) are injected into market_context_today
# under an explicit market-wide header. Zero new API calls. Flag off ⇒ the
# blind ticker sees nothing, exactly as before F2. config.yaml-only (no env).
# ---------------------------------------------------------------------------
RL_MACRO_FALLBACK_CONTEXT_ENABLED: bool = cfg(
    "rl.macro_fallback_context_enabled", fallback=True)
RL_MACRO_FALLBACK_MAX_ITEMS: int = cfg("rl.macro_fallback_max_items", fallback=5)

# ---------------------------------------------------------------------------
# Absurd price-error guard. |price_error_pct| beyond this is not a forecast
# miss — no model predicts 15x wrong — it is a stale envelope across a
# corporate action, a split, or a bad fetch. TATAMOTORS 2026-06-01..06-11 ran
# predicted ~5920 against actual ~380 for nine sessions and every row was
# learned from as `magnitude`. Above the threshold the miss is recorded as
# `data_stale` (NO_PENALTY) and the weight update is skipped entirely.
# Set very high to disable. config.yaml-only (no env).
# ---------------------------------------------------------------------------
RL_ABSURD_PRICE_ERROR_PCT: float = cfg("rl.absurd_price_error_pct", fallback=50.0)

# ---------------------------------------------------------------------------
# Zero-weight recovery. hit_rate() blends calibration at RL_CALIBRATION_WEIGHT,
# and calibration hits are sparse (typically 1/7), which drags directionally
# excellent agents into the (WEIGHT_PENALTY_HIT_RATE, WEIGHT_BOOST_HIT_RATE)
# dead band. Harmless hysteresis at a normal weight; permanent silence at 0.0,
# where there is no boost to lift the agent and no penalty left to apply.
# Prod 2026-08-24: KPITTECH pattern_analysis sat at 0.0 for 25 weight versions
# on a 7/7 direction record. When an agent is pinned at exactly 0.0 and its RAW
# direction hit rate earns a boost, let it climb back. false = pre-fix
# behaviour. config.yaml-only (no env).
# ---------------------------------------------------------------------------
RL_ZERO_WEIGHT_RECOVERY_ENABLED: bool = cfg(
    "rl.zero_weight_recovery_enabled", fallback=True)

# ---------------------------------------------------------------------------
# F3 — provenance retention on learned artifacts. Lessons and dossier
# observations keep the dated headlines they were learned from ("2026-08-04 —
# headline"), so an audit can separate evidence-grounded learning from claims
# written on a newsless day. Retention only — nothing re-fetches or verifies a
# URL. Flag off ⇒ pre-F3 behaviour (fields stay empty). config.yaml-only.
# ---------------------------------------------------------------------------
RL_PROVENANCE_ENABLED: bool = cfg("rl.provenance_enabled", fallback=True)
RL_LESSON_EVIDENCE_MAX_ITEMS: int = cfg("rl.lesson_evidence_max_items", fallback=3)
RL_LESSON_EVIDENCE_MAX_CHARS: int = cfg("rl.lesson_evidence_max_chars", fallback=160)

# ---------------------------------------------------------------------------
# STATIC_AUDIT #9 — News geo: removed country filter entirely
# Serper query now omits "gl" — Google surfaces globally relevant results
# based on query specificity. A query like "TCS Q4 2026 deal wins" returns
# Indian + US + global sources ranked by relevance without geo restriction.
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# STATIC_AUDIT #15 — Serper timeout (moved from news.py _TIMEOUT = 10)
# STATIC_AUDIT #16 — Tavily content truncation (moved from tavily_fetcher.py)
# ---------------------------------------------------------------------------

SERPER_TIMEOUT_SECONDS: int   = cfg("data_fetch.serper_timeout_seconds", fallback=10)    # Serper HTTP timeout
TAVILY_MAX_CONTENT_CHARS: int = cfg("data_fetch.tavily_max_content_chars", fallback=600)  # Tavily content cap

# ---------------------------------------------------------------------------
# Chat Reviewer Loop
# Max number of synthesize→review cycles before accepting the answer as-is.
# Set to 0 to disable the reviewer entirely (useful for dev / low-latency mode).
# Reviewer checks: date integrity, price grounding, question relevance.
# Each extra cycle costs ~300 tokens (reviewer) + ~600 tokens (re-synthesis).
# ---------------------------------------------------------------------------
CHAT_MAX_REVIEW_CYCLES: int = cfg("chat.max_review_cycles", fallback=0)  # Reviewer loop removed in 3-node redesign

# ---------------------------------------------------------------------------
# Macro News Background Feed
# Two APScheduler jobs: market-hours (3×/day) + daily policy (1×/day)
# ---------------------------------------------------------------------------

# Retain daily JSON feed files for this many days before deleting
MACRO_NEWS_RETAIN_DAYS: int = cfg("macro_news.retain_days", env="MACRO_NEWS_RETAIN_DAYS", fallback=90)

# Max HIGH-severity items injected into the chat context per synthesize call
MACRO_NEWS_CONTEXT_MAX_ITEMS: int = cfg("macro_news.context_max_items", env="MACRO_NEWS_CONTEXT_MAX_ITEMS", fallback=3)

# Max HIGH-severity items passed to the reviewer criterion-4 check
MACRO_NEWS_REVIEWER_MAX_ITEMS: int = cfg("macro_news.reviewer_max_items", env="MACRO_NEWS_REVIEWER_MAX_ITEMS", fallback=5)

# Set to "false" to disable the macro news scheduler jobs without removing them
MACRO_NEWS_ENABLED: bool = cfg("macro_news.enabled", env="MACRO_NEWS_ENABLED", fallback=True)

# ---------------------------------------------------------------------------
# RL Intelligence Phase, Component 3 — Forgetting & Recency
#
# (a) Recency-weighted miss ranking (LearningLedger.recency_weighted_miss_scores,
#     PromptEnhancer.enhance): recent misses should outrank old, frequent ones.
#     score(factor) = sum over miss_events of exp(-age_days / HALFLIFE) x
#                      (1.0 if penalizable else PENALIZABLE_DISCOUNT)
#     Falls back to raw miss_counter ranking when miss_events is empty (legacy
#     ledgers) or when RL_FORGETTING_ENABLED is False (byte-identical to prior
#     behavior).
#
# (b) Stale-lesson archival with resurrection (ledger_propagator.archive_stale_lessons):
#     invalidated lessons that are low-confidence, low-effectiveness, and stale
#     are moved to a per-ticker cold-store JSON. Resurrection restores them if a
#     matching pattern/semantic-tag lesson is about to be re-created.
#
# (c) Recency-weighted feedback aggregation (PredictionStore.load_recent_feedback_entries,
#     compute_historical_avg_return): more recent monthly cycles are weighted
#     higher when computing historical average returns.
#     weight = exp(-cycle_age_months / FEEDBACK_HALFLIFE_MONTHS)
# ---------------------------------------------------------------------------
RL_FORGETTING_ENABLED: bool = cfg("rl.forgetting_enabled", env="RL_FORGETTING_ENABLED", fallback=True)

# Half-life (days) for recency decay of miss events — score halves every N days.
MISS_RECENCY_HALFLIFE_DAYS: float = cfg("rl.miss_recency_halflife_days", env="MISS_RECENCY_HALFLIFE_DAYS", fallback=21.0)

# Multiplier applied to non-penalizable miss types (e.g. external_shock) when
# computing recency-weighted miss scores.
MISS_PENALIZABLE_DISCOUNT: float = cfg("rl.miss_penalizable_discount", env="MISS_PENALIZABLE_DISCOUNT", fallback=0.3)

# Archival thresholds — a still_valid=False lesson is archived only when ALL
# three conditions hold: effective confidence at/below floor, effectiveness
# below floor, AND stale for longer than ARCHIVE_STALE_DAYS.
ARCHIVE_CONF_FLOOR: float = cfg("rl.archive_conf_floor", env="ARCHIVE_CONF_FLOOR", fallback=0.12)
ARCHIVE_EFFECTIVENESS_FLOOR: float = cfg("rl.archive_effectiveness_floor", env="ARCHIVE_EFFECTIVENESS_FLOOR", fallback=0.25)
ARCHIVE_STALE_DAYS: int = cfg("rl.archive_stale_days", env="ARCHIVE_STALE_DAYS", fallback=60)

# Half-life (months) for recency-weighted feedback cycle aggregation.
FEEDBACK_HALFLIFE_MONTHS: float = cfg("rl.feedback_halflife_months", env="FEEDBACK_HALFLIFE_MONTHS", fallback=3.0)

# ── RL Knowledge Layer — Ticker Dossier + executable claims (2026-06) ──────
RL_DOSSIER_ENABLED: bool = cfg("rl.dossier_enabled", env="RL_DOSSIER_ENABLED", fallback=True)
DOSSIER_MAX_OBSERVATIONS: int = cfg("rl.dossier_max_observations", env="DOSSIER_MAX_OBSERVATIONS", fallback=30)
DOSSIER_DIGEST_MAX_CHARS: int = cfg("rl.dossier_digest_max_chars", env="DOSSIER_DIGEST_MAX_CHARS", fallback=2500)
DOSSIER_AGENT_DIGEST_CHARS: int = cfg("rl.dossier_agent_digest_chars", env="DOSSIER_AGENT_DIGEST_CHARS", fallback=1500)
DOSSIER_MAX_NEW_OBS_PER_DAY: int = cfg("rl.dossier_max_new_obs_per_day", env="DOSSIER_MAX_NEW_OBS_PER_DAY", fallback=3)
# Post-cap dossiers (30 obs/20 guidance/12 questions/10 catalysts) serialize well under this
# limit, so this cut is a safety net only — not expected to bite in normal operation.
DOSSIER_DISTILL_INPUT_MAX_CHARS: int = cfg("rl.dossier_distill_input_max_chars", env="DOSSIER_DISTILL_INPUT_MAX_CHARS", fallback=20000)
RL_CLAIMS_ENABLED: bool = cfg("rl.claims_enabled", env="RL_CLAIMS_ENABLED", fallback=True)
RL_LESSON_EMPHASIS_DELTA: float = cfg("rl.lesson_emphasis_delta", env="RL_LESSON_EMPHASIS_DELTA", fallback=0.03)
RL_LESSON_EMPHASIS_CAP: float = cfg("rl.lesson_emphasis_cap", env="RL_LESSON_EMPHASIS_CAP", fallback=0.06)
RL_LESSON_MATCH_MIN_CONF: float = cfg("rl.lesson_match_min_conf", env="RL_LESSON_MATCH_MIN_CONF", fallback=0.45)

# ── RL Phase 3 — Event-driven dossier ingestion (2026-06-12) ───────────────
# Weekly scan + on-demand CLI: digest qualifying NSE corporate events
# (results, concalls, guidance, investor presentations) into the existing
# TickerDossier via the same bounded merge the daily curator uses.
RL_EVENT_INGEST_ENABLED: bool = cfg("rl.event_ingest_enabled", env="RL_EVENT_INGEST_ENABLED", fallback=True)
EVENT_INGEST_LOOKBACK_DAYS: int = cfg("rl.event_ingest_lookback_days", env="EVENT_INGEST_LOOKBACK_DAYS", fallback=8)
EVENT_INGEST_MAX_EVENTS_PER_SCAN: int = cfg("rl.event_ingest_max_events_per_scan", env="EVENT_INGEST_MAX_EVENTS_PER_SCAN", fallback=3)
EVENT_INGEST_TEXT_MAX_CHARS: int = cfg("rl.event_ingest_text_max_chars", env="EVENT_INGEST_TEXT_MAX_CHARS", fallback=6000)

# ── RL Phase 4 — Research Loop (active open-question resolution) (2026-06-13) ─
# Weekly per-ticker pass: select unresolved dossier open_questions, run targeted
# Serper/Tavily searches built from the question text, judge via one batched LLM
# call, and write results back through the same bounded merge. Stale questions
# expire after RL_RESEARCH_MAX_ATTEMPTS. Flag off -> zero I/O.
RL_RESEARCH_LOOP_ENABLED: bool = cfg("rl.research_loop_enabled", env="RL_RESEARCH_LOOP_ENABLED", fallback=True)
RL_RESEARCH_MAX_QUESTIONS_PER_RUN: int = cfg("rl.research_max_questions_per_run", env="RL_RESEARCH_MAX_QUESTIONS_PER_RUN", fallback=2)
RL_RESEARCH_MAX_ATTEMPTS: int = cfg("rl.research_max_attempts", env="RL_RESEARCH_MAX_ATTEMPTS", fallback=3)
RL_RESEARCH_CONTEXT_MAX_CHARS: int = cfg("rl.research_context_max_chars", env="RL_RESEARCH_CONTEXT_MAX_CHARS", fallback=6000)

# ---------------------------------------------------------------------------
# RL Phase 1 — Monthly Scorecard (2026-06-12)
#
# The monthly scorecard compares StockAgent's daily direction calls with naive
# baselines (persistence, always-up, always-down) and with the stored control
# logs of the months when a bare model was also asked (the control lane,
# removed in Nov 2026). Flag off means no monthly job.
# ---------------------------------------------------------------------------

# Monthly scorecard scheduler job (CronTrigger day 1, 02:00 IST).
SCORECARD_ENABLED: bool = cfg("rl.scorecard_enabled", env="SCORECARD_ENABLED", fallback=True)

# CLEAN-003: the learner's parts that change no decision. Off: the daily review
# computes no weight proposal in observe mode (adapt mode always runs the
# adapter), and the monthly job builds no scorecard and no learning evidence
# and mails the money-side audit alone.
RL_LEARNING_DIAGNOSTICS_ENABLED: bool = cfg(
    "rl.learning_diagnostics_enabled", env="RL_LEARNING_DIAGNOSTICS_ENABLED", fallback=False)

# Persisted scorecard time series (PERMANENT — improvement history; volume).
SCORECARD_DIR: str = os.getenv("SCORECARD_DIR", "data/eval/scorecards")

# Learning Evidence Report output (self-ablation experiment, design 2026-07-19).
LEARNING_EVIDENCE_DIR: str = os.getenv("LEARNING_EVIDENCE_DIR", "data/eval/learning_evidence")

# ---------------------------------------------------------------------------
# Living Envelope (RL Phase 2.5) — shock-robust forecasting (2026-06-13)
#
# Sticky regime hysteresis + shock-triggered mid-month re-forecast + pre-open
# sanity check. All flag-gated; flags off => byte-identical current behavior.
# ---------------------------------------------------------------------------

# Shock-triggered re-forecast (Component 2): regenerate the envelope mid-month
# when external_shock / thesis_break / regime_flip fires.
RL_REFORECAST_ENABLED: bool = cfg("rl.reforecast_enabled", env="RL_REFORECAST_ENABLED", fallback=True)

# Hard cap on regenerate_envelope() calls per ticker per calendar month.
RL_REFORECAST_MAX_PER_MONTH: int = cfg("rl.reforecast_max_per_month", env="RL_REFORECAST_MAX_PER_MONTH", fallback=2)

# thesis_break trigger fires when ThesisReviewer's horizon_confidence_multiplier
# drops to/below this threshold.
RL_REFORECAST_THESIS_MULT_THRESHOLD: float = cfg("rl.reforecast_thesis_mult_threshold", env="RL_REFORECAST_THESIS_MULT_THRESHOLD", fallback=0.5)

# Sticky regime (Component 1): hysteresis on top of the raw daily RegimeDetector
# label so a single calm day doesn't immediately exit RISK_OFF/MACRO_CRISIS.
RL_REGIME_STICKY_ENABLED: bool = cfg("rl.regime_sticky_enabled", env="RL_REGIME_STICKY_ENABLED", fallback=True)

# Consecutive milder-than-sticky detections required before exiting to the
# milder label.
RL_REGIME_CALM_DAYS: int = cfg("regime.calm_days", env="RL_REGIME_CALM_DAYS", fallback=3)

# Pre-open sanity check (Component 3): scheduler job at 08:45 IST on trading
# days, 1 Serper + 1 fast-tier LLM call market-wide.
RL_PREOPEN_CHECK_ENABLED: bool = cfg("rl.preopen_check_enabled", env="RL_PREOPEN_CHECK_ENABLED", fallback=True)

# Severity threshold (0.0-1.0) above which contradicted tickers trigger
# regenerate_envelope(reason="preopen_shock").
RL_PREOPEN_SHOCK_SEVERITY: float = cfg("rl.preopen_shock_severity", env="RL_PREOPEN_SHOCK_SEVERITY", fallback=0.7)

# ---------------------------------------------------------------------------
# Data integrity — NSE official close cross-check (2026-06)
#
# yfinance (get_price_history) is the sole source for RL scoring closes
# (daily_review actual close + generate_forecast re-forecast base close) but
# is an unofficial scraper that has served the WRONG COMPANY's price under
# symbol-cache poisoning and has regular outage days. NSE's official EOD
# close (fetch_equity_historical_data) is used as a cross-check via
# services/data/fetchers/close_verifier.get_verified_close().
# ---------------------------------------------------------------------------
CLOSE_VERIFY_ENABLED: bool = cfg("rl.close_verify_enabled", env="CLOSE_VERIFY_ENABLED", fallback=True)

# Max % difference between yfinance and NSE closes considered "agreement".
# Differences beyond this trigger a WARNING log and use the NSE value
# (poisoning detector).
CLOSE_VERIFY_TOLERANCE_PCT: float = cfg("rl.close_verify_tolerance_pct", env="CLOSE_VERIFY_TOLERANCE_PCT", fallback=1.0)

# ---------------------------------------------------------------------------
# The analysis: one data bundle + one reasoning-model call per stock, on every
# path. There is no switch back to the per-analyst method and no backup
# analysis (CLEAN-005 removed both, with their two settings).
# ---------------------------------------------------------------------------
UNIFIED_ANALYST_MAX_TOKENS: int = cfg("unified_analyst.max_tokens", env="UNIFIED_ANALYST_MAX_TOKENS", fallback=6000)
UNIFIED_SECTION_MAX_CHARS: int = cfg("unified_analyst.section_max_chars", env="UNIFIED_SECTION_MAX_CHARS", fallback=2500)
UNIFIED_BUNDLE_MAX_CHARS: int = cfg("unified_analyst.bundle_max_chars", env="UNIFIED_BUNDLE_MAX_CHARS", fallback=18000)


# ---------------------------------------------------------------------------
# Compass Phase A — Portfolio Core + Position Advisor (spec 2026-07-06)
# ---------------------------------------------------------------------------
PORTFOLIO_DATA_DIR: str = cfg("portfolio.data_dir", env="PORTFOLIO_DATA_DIR", fallback="data/portfolio")
PORTFOLIO_DEFAULT_USER_ID: str = cfg("portfolio.default_user_id", env="PORTFOLIO_DEFAULT_USER_ID", fallback="primary")
PORTFOLIO_MAX_MANAGED_TICKERS: int = cfg("portfolio.max_managed_tickers", env="PORTFOLIO_MAX_MANAGED_TICKERS", fallback=40)
PORTFOLIO_WEEKLY_REVIEW_WEEKDAY: int = cfg("portfolio.weekly_review_weekday", fallback=4)
# SA-048: trading-cost and tax rates, dated. No fallback rates: a missing key
# fails the trade loudly (core/portfolio/costs.py) instead of charging nothing.
PORTFOLIO_COSTS: dict = cfg("portfolio.costs", fallback={})
PORTFOLIO_TAX: dict = cfg("portfolio.tax", fallback={})
# SA-049, FIX-025: the holdings idle-cash deployment works with
# (core/portfolio/deployment.py). `overrides` maps a portfolio's user id to its
# own values of these three keys, of autopilot.deploy_idle_cash, of
# autopilot.deploy_target_invested_pct and of autopilot.loss_limit_pct.
PORTFOLIO_MIN_HOLDINGS: int = int(cfg("portfolio.min_holdings", fallback=10))
PORTFOLIO_TARGET_HOLDINGS: int = int(cfg("portfolio.target_holdings", fallback=12))
PORTFOLIO_MAX_HOLDINGS: int = int(cfg("portfolio.max_holdings", fallback=15))
PORTFOLIO_OVERRIDES: dict = dict(cfg("portfolio.overrides", fallback={}) or {})
# FRESH-1: where the stocks only a guest book holds are read and reviewed.
GUEST_DATA_DIR: str = cfg("portfolio.guest_data_dir", fallback="data/guest")
# Minutes into its evening job after which no review or forecast of a guest's stock starts.
GUEST_REVIEW_BUDGET_MINUTES: int = int(cfg("portfolio.guest_review_budget_minutes", fallback=120))
# FLOOR-1: idle cash above the floor held in a NIFTY 50 ETF (core/portfolio/parking.py);
# off unless switched on, per portfolio through portfolio.overrides.
PORTFOLIO_PARK_IDLE_CASH_IN_INDEX: bool = bool(cfg("portfolio.park_idle_cash_in_index",
                                                   fallback=False))
PORTFOLIO_PARK_MIN_TRADE_INR: float = float(cfg("portfolio.park_min_trade_inr", fallback=25000.0))
# FLOOR-2: the active-share rule's daily shadow row (core/portfolio/active_share.py),
# for a portfolio that parks its idle cash; it trades nothing. Off stops the rows.
PORTFOLIO_ACTIVE_SHARE_SHADOW: bool = bool(cfg("portfolio.active_share_shadow", fallback=True))
# YARD-1: each idea against its size-matched index (core/audit/size_yard.py).
AUDIT_SIZE_YARD_ENABLED: bool = bool(cfg("audit.size_yard_enabled", fallback=True))
AUDIT_SIZE_YARD_DIR: str = cfg("audit.size_yard_dir", fallback="data/market_cache/size_yard")

ADVISOR_ENABLED: bool = bool(cfg("advisor.enabled", env="ADVISOR_ENABLED", fallback=True))
ADVISOR_NARRATE: bool = bool(cfg("advisor.narrate", fallback=True))
ADVISOR_ATR_PERIOD: int = cfg("advisor.atr_period", fallback=20)
ADVISOR_STOP_ATR_MULT: float = cfg("advisor.stop_atr_mult", fallback=3.0)
_DEFAULT_STOP_BUCKETS: dict[str, tuple[float, float]] = {
    "large": (8.0, 12.0),
    "mid":   (12.0, 18.0),
    "small": (15.0, 22.0),
}
ADVISOR_STOP_BUCKETS: dict[str, tuple[float, float]] = {
    k: tuple(v) for k, v in cfg("advisor.stop_buckets", fallback=_DEFAULT_STOP_BUCKETS).items()
}
ADVISOR_LARGE_CAP_FLOOR_CR: float = float(cfg("advisor.large_cap_floor_cr", fallback=65000))
ADVISOR_MID_CAP_FLOOR_CR: float = float(cfg("advisor.mid_cap_floor_cr", fallback=20000))
ADVISOR_TRIM_PROFIT_PCT: float = cfg("advisor.trim_profit_pct", fallback=25.0)
ADVISOR_TRAIL_ARM_PCT: float = cfg("advisor.trail_arm_pct", fallback=10.0)  # peak P&L % that arms the trailing stop
ADVISOR_REVERSION_PRIOR_ELEVATED: float = cfg("advisor.reversion_prior_elevated", fallback=0.20)
ADVISOR_CONFIDENCE_DECLINE_THRESHOLD: float = cfg("advisor.confidence_decline_threshold", fallback=0.05)
ADVISOR_ENVELOPE_FLAT_BAND_PCT: float = cfg("advisor.envelope_flat_band_pct", fallback=1.0)
ADVISOR_ADD_MIN_DIRECTION_ACCURACY: float = cfg("advisor.add_min_direction_accuracy", fallback=0.60)
ADVISOR_MAX_POSITION_PCT: float = cfg("advisor.max_position_pct", fallback=10.0)
ADVISOR_MAX_SECTOR_PCT: float = cfg("advisor.max_sector_pct", fallback=30.0)
ADVISOR_LTCG_WAIT_MIN_MONTHS: int = cfg("advisor.ltcg_wait_min_months", fallback=10)
ADVISOR_EARNINGS_GAP_DAYS: int = cfg("advisor.earnings_gap_days", fallback=3)
# PR-009: case_broken (the evidence exit rule) waits this many exchange
# sessions after the buy; stops never wait. The rule's mode, advisor.exit_rule,
# is read per run (core/portfolio/exit_shadow.py).
ADVISOR_MIN_HOLD_SESSIONS: int = int(cfg("advisor.min_hold_sessions", fallback=10))
# PR-005: the investment case written for each buy that opens a position
# (core/portfolio/cases.py). case_write off is the rollback: no case or version
# is written, and the evidence rule reads the shelf idea's level again (stored
# cases stay as history); case_model off writes the deterministic case without the
# reasoning-tier call. The case's invalidation price is used only at least
# case_noise_atr_mult x ATR% below the entry (and above the stop).
ADVISOR_CASE_WRITE: bool = bool(cfg("advisor.case_write", fallback=True))
ADVISOR_CASE_MODEL: bool = bool(cfg("advisor.case_model", fallback=True))
ADVISOR_CASE_NOISE_ATR_MULT: float = float(cfg("advisor.case_noise_atr_mult", fallback=1.5))
# PR-007: plain four-part explanations, drafted once per trade and per review and
# stored beside the audit text (core/portfolio/explain.py). A purchase's company
# sentence and the morning brief's words are one call each to narrate_model
# (PR-012's bench chose it); "" = the reasoning tier. plain_reasons
# false (the rollback) drafts and stores nothing, and the API, the brief and the
# weekly review show the audit text.
ADVISOR_PLAIN_REASONS: bool = bool(cfg("advisor.plain_reasons", fallback=True))
ADVISOR_NARRATE_MODEL: str = cfg("advisor.narrate_model", fallback="") or LLM_MODEL_REASONING

# ---------------------------------------------------------------------------
# M0 — Multi-user foundation (spec 2026-07-26)
# ---------------------------------------------------------------------------
AUTH_REQUIRED: bool = bool(cfg("auth.required", env="AUTH_REQUIRED", fallback=False))
CHAT_DAILY_QUOTA: int = int(cfg("chat.daily_quota", env="CHAT_DAILY_QUOTA", fallback=30))
# On-demand pipeline runs (POST /analyse, WS /ws/stream). One run ≈ 8 LLM calls,
# so this is metered far tighter than chat. Owner exempt; 0 = unlimited.
ANALYSE_DAILY_QUOTA: int = int(cfg("analyse.daily_quota", fallback=10))

# ---------------------------------------------------------------------------
# Compass Phase B — Discovery funnel + generic sector graph (spec 2026-07-06)
# ---------------------------------------------------------------------------
DISCOVERY_ENABLED: bool = bool(cfg("discovery.enabled", env="DISCOVERY_ENABLED", fallback=False))
DISCOVERY_HISTORY_DAYS: int = int(cfg("discovery.history_days", fallback=550))

# --- Compass Autopilot (spec docs/superpowers/specs/2026-07-10-compass-autopilot-design.md)
AUTOPILOT_ENABLED: bool = bool(cfg("autopilot.enabled", env="AUTOPILOT_ENABLED", fallback=True))
AUTOPILOT_ADD_TRANCHE_PCT: float = cfg("autopilot.add_tranche_pct", fallback=25.0)
AUTOPILOT_TRIM_PCT: float = cfg("autopilot.trim_pct", fallback=25.0)
AUTOPILOT_MIN_CASH_FLOOR: float = cfg("autopilot.min_cash_floor", fallback=10000.0)
AUTOPILOT_ADD_COOLDOWN_TD: int = int(cfg("autopilot.add_cooldown_td", fallback=5))
# SA-049: idle cash goes into the day's buy candidates up to the market
# regime's target invested share; off until the owner switches it on.
AUTOPILOT_DEPLOY_IDLE_CASH: bool = bool(cfg("autopilot.deploy_idle_cash", fallback=False))
AUTOPILOT_DEPLOY_MAX_NEW_PER_DAY: int = int(cfg("autopilot.deploy_max_new_per_day", fallback=2))
_DEPLOY_TARGET_FALLBACK: dict[str, float] = {
    "NORMAL": 80.0, "RISK_ON": 80.0, "MOMENTUM_EXTENDED": 80.0, "OVERSOLD": 80.0,
    "RISK_OFF": 50.0, "MACRO_CRISIS": 0.0,
}
AUTOPILOT_DEPLOY_TARGET_PCT: dict[str, float] = {
    str(k).strip().upper(): float(v)
    for k, v in (cfg("autopilot.deploy_target_invested_pct",
                     fallback=_DEPLOY_TARGET_FALLBACK) or {}).items()
}
# PR-028: kept as written: core/portfolio/loss_limit.py `limit` reads it, and a
# value it cannot read must not stop the process or the day's sells.
AUTOPILOT_LOSS_LIMIT_PCT = cfg("autopilot.loss_limit_pct", fallback=0)

DISCOVERY_BHAVCOPY_DIR: str = cfg("discovery.bhavcopy_dir", fallback="data/market_cache/bhavcopy")
DISCOVERY_DATA_DIR: str = cfg("discovery.data_dir", fallback="data/discovery")
PAPER_PREDICTION_DATA_DIR: str = cfg(
    "discovery.paper_data_dir", env="PAPER_PREDICTION_DATA_DIR",
    fallback="data/rl/paper/predictions",
)
DISCOVERY_LIQUIDITY_FLOOR_CR: float = float(cfg("discovery.liquidity_floor_cr", fallback=5.0))
DISCOVERY_FLOAT_MCAP_FLOOR_CR: float = float(cfg("discovery.float_mcap_floor_cr", fallback=500.0))
DISCOVERY_MIN_PRICE: float = float(cfg("discovery.min_price", fallback=20.0))
DISCOVERY_MAX_PLEDGE_PCT: float = float(cfg("discovery.max_promoter_pledge_pct", fallback=25.0))
DISCOVERY_CIRCUIT_STREAK_MAX: int = int(cfg("discovery.circuit_streak_max", fallback=3))
DISCOVERY_SHORTLIST_SIZE: int = int(cfg("discovery.shortlist_size", fallback=80))
DISCOVERY_MAX_CANDIDATES: int = int(cfg("discovery.max_candidates", fallback=40))
DISCOVERY_DEEP_DIVE_COUNT: int = int(cfg("discovery.deep_dive_count", fallback=10))
# PR-037: analyst calls the week's re-dives leave for the screen's new
# companies; a re-dive behind them takes only what they leave. 0 = off.
DISCOVERY_NEW_DIVE_FLOOR: int = int(cfg("discovery.new_dive_floor", fallback=0))
DISCOVERY_SHELF_SIZE: int = int(cfg("discovery.shelf_size", fallback=10))
DISCOVERY_MAX_IDEAS_PER_SECTOR: int = int(cfg("discovery.max_ideas_per_sector", fallback=0))
DISCOVERY_REDIVE_AFTER_DAYS: int = int(cfg("discovery.redive_after_days", fallback=0))
# FIX-030: re-dives in a row that leave an idea with no sector key before it
# is dropped with the reason; 0 = no limit (re-dived every week while unnamed).
DISCOVERY_MAX_UNNAMED_REDIVES: int = int(cfg("discovery.max_unnamed_redives", fallback=2))
DISCOVERY_WATCHLIST_BUYS: bool = bool(cfg("discovery.watchlist_buys", fallback=False))
DISCOVERY_STALE_DAYS: int = int(cfg("discovery.stale_days", fallback=60))
DISCOVERY_MIN_CONVICTION: float = float(cfg("discovery.min_conviction", fallback=0.55))
DISCOVERY_INCLUDE_SME: bool = bool(cfg("discovery.include_sme", fallback=False))
# SHADOW-1: two shadow shelves recorded beside the live one each run (the dive as
# a veto, size-balanced); nothing is bought from them (core/discovery/shadow_shelves.py).
DISCOVERY_SHADOW_SHELVES: bool = bool(cfg("discovery.shadow_shelves", fallback=True))
# PR-044: the deep dive reads a second search engine's dated excerpts beside
# Serper's snippets, but for a control share of the dives
# (services/data/fetchers/second_search.py). `engine` holds OpenRouter's
# web_search parameters; none is the same as off.
DISCOVERY_SECOND_SEARCH_ENABLED: bool = bool(cfg("discovery.second_search.enabled", fallback=False))
DISCOVERY_SECOND_SEARCH_ENGINE: dict = cfg("discovery.second_search.engine", fallback={})
DISCOVERY_SECOND_SEARCH_CONTROL_SHARE: float = float(cfg("discovery.second_search.control_share", fallback=0.5))
DISCOVERY_SECOND_SEARCH_MAX_AGE_DAYS: int = int(cfg("discovery.second_search.max_age_days", fallback=30))
DISCOVERY_SECOND_SEARCH_MAX_ITEMS: int = int(cfg("discovery.second_search.max_items", fallback=6))
DISCOVERY_SECOND_SEARCH_ITEM_MAX_CHARS: int = int(cfg("discovery.second_search.item_max_chars", fallback=1000))
DISCOVERY_SECOND_SEARCH_MAX_CHARS: int = int(cfg("discovery.second_search.max_chars", fallback=5000))
DISCOVERY_SECOND_SEARCH_WEEKLY_BUDGET: int = int(cfg("discovery.second_search.weekly_budget", fallback=100))
DISCOVERY_SECOND_SEARCH_DEADLINE_SECONDS: float = float(cfg("discovery.second_search.deadline_seconds", fallback=40))

_DISCOVERY_SIGNAL_WEIGHTS_FALLBACK: dict[str, float] = {
    "momentum": 0.30, "delivery_surge": 0.15, "volume_breakout": 0.15,
    "bulk_block": 0.15, "high_52wk_rs": 0.10, "insider_buying": 0.10,
}
DISCOVERY_SIGNAL_WEIGHTS: dict[str, float] = {
    str(k): float(v)
    for k, v in cfg("discovery.signal_weights", fallback=_DISCOVERY_SIGNAL_WEIGHTS_FALLBACK).items()
}
# PR-011: insider_buying reads every company's insider-trade filings over this
# window (core/discovery/insider.py), at most this many new documents a run;
# the pledge guard is switched off with discovery.pledge_guard false.
DISCOVERY_INSIDER_WINDOW_DAYS: int = int(cfg("discovery.insider_window_days", fallback=28))
DISCOVERY_INSIDER_MAX_DOCUMENTS: int = int(cfg("discovery.insider_max_documents", fallback=600))
DISCOVERY_PLEDGE_GUARD: bool = bool(cfg("discovery.pledge_guard", fallback=False))

# ---------------------------------------------------------------------------
# Company-event feed (config.yaml events.*; core/events)
# ---------------------------------------------------------------------------
EVENTS_ENABLED: bool = bool(cfg("events.enabled", env="EVENTS_ENABLED", fallback=False))
EVENTS_DATA_DIR: str = cfg("events.data_dir", fallback="data/events")
# PR-012: the classifier's own model, chosen by the role bench; "" = the bulk tier.
# A "high" plus "negative" reading of an NSE filing can sell a holding (the evidence
# exit rule), so this changes only with a bench on the labelled set.
EVENTS_MODEL: str = cfg("events.model", fallback="") or LLM_MODEL_BULK
EVENTS_MORNING: str = str(cfg("events.morning", fallback="08:15"))
EVENTS_EVENING: str = str(cfg("events.evening", fallback="18:30"))
EVENTS_MAX_SYMBOLS: int = int(cfg("events.max_symbols", fallback=60))
EVENTS_NEWS_QUERIES_PER_DAY: int = int(cfg("events.news_queries_per_day", fallback=60))
EVENTS_NEWS_ARTICLES_PER_QUERY: int = int(cfg("events.news_articles_per_query", fallback=5))
EVENTS_NEWS_RECENCY: str = str(cfg("events.news_recency", fallback="qdr:d"))
EVENTS_LOOKBACK_DAYS: int = int(cfg("events.lookback_days", fallback=7))
EVENTS_MAX_ITEMS_PER_SYMBOL: int = int(cfg("events.max_items_per_symbol", fallback=24))
EVENTS_MAX_ITEMS_PER_CALL: int = int(cfg("events.max_items_per_call", fallback=12))
EVENTS_SEEN_DAYS: int = int(cfg("events.seen_days", fallback=30))
EVENTS_INGEST_ON_RESULTS: bool = bool(cfg("events.ingest_on_results", fallback=True))
# PR-011: NSE disclosures typed by rules (core/events/disclosures.py); each
# source is switched off on its own (rollback).
EVENTS_DISCLOSE_INSIDER: bool = bool(cfg("events.disclosures.insider", fallback=False))
EVENTS_DISCLOSE_SAST: bool = bool(cfg("events.disclosures.sast", fallback=False))
EVENTS_DISCLOSE_PLEDGE: bool = bool(cfg("events.disclosures.pledge", fallback=False))
EVENTS_DISCLOSE_OWNERSHIP: bool = bool(cfg("events.disclosures.ownership", fallback=False))
EVENTS_OWNERSHIP_MOVE_POINTS: float = float(cfg("events.ownership_move_points", fallback=1.0))
EVENTS_MAX_DOCUMENTS_PER_SYMBOL: int = int(cfg("events.max_documents_per_symbol", fallback=10))

# ---------------------------------------------------------------------------
# Compass Phase C — IPO tracker + M4 proactive delivery (spec §6.2 / §7)
# ---------------------------------------------------------------------------
DISCOVERY_IPO_ENABLED: bool = bool(cfg("discovery.ipo_enabled", fallback=False))
DISCOVERY_IPO_LISTING_WINDOW_DAYS: int = int(cfg("discovery.ipo_listing_window_days", fallback=90))
DISCOVERY_IPO_MAX_DEEP_DIVES: int = int(cfg("discovery.ipo_max_deep_dives", fallback=2))
DISCOVERY_IPO_LOCKIN_WARN_DAYS: int = int(cfg("discovery.ipo_lockin_warn_days", fallback=7))
DISCOVERY_IPO_QIB_WEIGHT: float = float(cfg("discovery.ipo_qib_weight", fallback=3.0))

# ---------------------------------------------------------------------------
# PI Prospect — IPO intelligence (design 2026-08-11)
# ---------------------------------------------------------------------------
IPO_ENABLED: bool = bool(cfg("ipo.enabled", fallback=True))
IPO_REFRESH_HOUR: int = int(cfg("ipo.refresh_hour", fallback=8))
IPO_REFRESH_HOUR_LIVE: int = int(cfg("ipo.refresh_hour_live", fallback=17))
IPO_REFRESH_MINUTE_LIVE: int = int(cfg("ipo.refresh_minute_live", fallback=45))
IPO_BID_LADDER_ENABLED: bool = bool(cfg("ipo.bid_ladder_enabled", fallback=True))
IPO_MAX_LADDER_FETCHES: int = int(cfg("ipo.max_ladder_fetches", fallback=10))
IPO_CACHE_MAX_AGE_HOURS: int = int(cfg("ipo.cache_max_age_hours", fallback=48))
IPO_SIGNALS_ENABLED: bool = bool(cfg("ipo.signals_enabled", fallback=True))
IPO_SIGNAL_RETENTION_DAYS: int = int(cfg("ipo.signal_retention_days", fallback=400))
# P2 GMP capture — built dark. Reads SERPER_API_KEY_IPO (above), not the
# shared SERPER_API_KEY. Stays disabled until that key exists.
IPO_GMP_ENABLED: bool = bool(cfg("ipo.gmp_enabled", fallback=False))
IPO_GMP_MIN_SOURCES: int = int(cfg("ipo.gmp_min_sources", fallback=2))
IPO_GMP_AGREEMENT_TOLERANCE: float = float(cfg("ipo.gmp_agreement_tolerance", fallback=0.25))
# P3 Substance research (plan 2026-09-21 Sprint 2). All via cfg(), no env=.
IPO_RESEARCH_ENABLED: bool = bool(cfg("ipo.research_enabled", fallback=True))
IPO_RESEARCH_MAX_FETCHES: int = int(cfg("ipo.research_max_fetches", fallback=6))
IPO_RESEARCH_RESULTS_PER_QUERY: int = int(cfg("ipo.research_results_per_query", fallback=3))
IPO_RESEARCH_MAX_CONTENT_CHARS: int = int(cfg("ipo.research_max_content_chars", fallback=6000))
IPO_RESEARCH_EXTRACT_MAX_TOKENS: int = int(cfg("ipo.research_extract_max_tokens", fallback=900))
IPO_RESEARCH_MIN_SOURCES: int = int(cfg("ipo.research_min_sources", fallback=2))
IPO_RESEARCH_AGREEMENT_TOLERANCE: float = float(cfg("ipo.research_agreement_tolerance", fallback=0.25))
IPO_RESEARCH_MAX_PEERS: int = int(cfg("ipo.research_max_peers", fallback=5))
IPO_RESEARCH_MAX_ANCHORS: int = int(cfg("ipo.research_max_anchors", fallback=8))
IPO_RESEARCH_MAX_PROCEEDS: int = int(cfg("ipo.research_max_proceeds", fallback=5))
IPO_RESEARCH_MAX_FLAGS: int = int(cfg("ipo.research_max_flags", fallback=6))
# P3 Hype (IPO-3a). Spec §5 P3: all weights via cfg(), no env=. Fallbacks are
# EMPTY so a missing config block yields a dark reading, not a hidden model.
IPO_DEMAND_WEIGHTS: dict = dict(cfg("ipo.demand_weights", fallback={}) or {})
IPO_DEMAND_ANCHORS: dict = dict(cfg("ipo.demand_anchors", fallback={}) or {})
IPO_HYPE_WEIGHTS: dict = dict(cfg("ipo.hype_weights", fallback={}) or {})
IPO_HYPE_ANCHORS: dict = dict(cfg("ipo.hype_anchors", fallback={}) or {})
IPO_INDEX_MIN_COVERAGE: float = float(cfg("ipo.index_min_coverage", fallback=0.5))
IPO_SUBSTANCE_WEIGHTS: dict = dict(cfg("ipo.substance_weights", fallback={}) or {})
IPO_SUBSTANCE_ANCHORS: dict = dict(cfg("ipo.substance_anchors", fallback={}) or {})
# P3 verdict (IPO-3c). The two thresholds carry real fallbacks — a lean has to
# split somewhere, and 70/30 is the split the spine cohorts were measured at.
# The cohort and band TABLES fall back EMPTY: with no config the verdict states
# a lean and quotes no hit-rate and no band, rather than inventing either.
IPO_SHORT_STRONG: float = float(cfg("ipo.short_strong", fallback=70.0))
IPO_SHORT_WEAK: float = float(cfg("ipo.short_weak", fallback=30.0))
IPO_FROTH_HIGH: float = float(cfg("ipo.froth_high", fallback=50.0))
IPO_QUADRANT_HIGH: float = float(cfg("ipo.quadrant_high", fallback=50.0))
IPO_SHORT_COHORTS: dict = dict(cfg("ipo.short_cohorts", fallback={}) or {})
IPO_SHORT_BANDS: dict = dict(cfg("ipo.short_bands", fallback={}) or {})
IPO_SHORT_BANDS_HIGH_FROTH: dict = dict(cfg("ipo.short_bands_high_froth", fallback={}) or {})
IPO_VERDICT_RETENTION_DAYS: int = int(cfg("ipo.verdict_retention_days", fallback=1200))
# P3 deep dive (IPO-4a). The daily sweep that wires Sprints 2-3 to the clock:
# 19:00 IST, after the 17:45 live refresh has captured the evening book.
IPO_DEEP_DIVE_ENABLED: bool = bool(cfg("ipo.deep_dive_enabled", fallback=True))
IPO_DEEP_DIVE_HOUR: int = int(cfg("ipo.deep_dive_hour", fallback=19))
IPO_DEEP_DIVE_MINUTE: int = int(cfg("ipo.deep_dive_minute", fallback=0))
IPO_DEEP_DIVE_LEAD_DAYS: int = int(cfg("ipo.deep_dive_lead_days", fallback=1))
IPO_DEEP_DIVE_MAX_ISSUES: int = int(cfg("ipo.deep_dive_max_issues", fallback=5))
# P3 narrator (IPO-4b). The model narrates structured findings; it never
# decides, and the verdict is never passed to it. Disabled -> the
# deterministic template, which is a complete note, not a degraded one.
IPO_NARRATE_ENABLED: bool = bool(cfg("ipo.narrate_enabled", fallback=True))
IPO_NARRATE_MAX_WORDS: int = int(cfg("ipo.narrate_max_words", fallback=220))
IPO_NARRATE_MAX_TOKENS: int = int(cfg("ipo.narrate_max_tokens", fallback=600))

ADVISOR_SWITCH_CONVICTION_GAP: float = float(cfg("advisor.switch_conviction_gap", fallback=0.15))

DELIVERY_ENABLED: bool = bool(cfg("delivery.enabled", env="DELIVERY_ENABLED", fallback=False))
DELIVERY_DATA_DIR: str = cfg("delivery.data_dir", fallback="data/delivery")
DELIVERY_EMAIL_ENABLED: bool = bool(cfg("delivery.email_enabled", env="DELIVERY_EMAIL_ENABLED", fallback=False))
DELIVERY_PUSH_ENABLED: bool = bool(cfg("delivery.push_enabled", env="DELIVERY_PUSH_ENABLED", fallback=True))
DELIVERY_INDEX_WATCH: list[str] = list(cfg(
    "delivery.index_watch",
    fallback=["NIFTY 50", "NIFTY NEXT 50", "NIFTY MIDCAP 150", "NIFTY SMALLCAP 250"],
))

# Morning-brief rendering (redesign 2026-07-27)
DELIVERY_BRIEF_MAX_OVERNIGHT: int = int(cfg("delivery.brief_max_overnight", fallback=3))
DELIVERY_BRIEF_OVERNIGHT_DEDUP_THRESHOLD: float = float(cfg("delivery.brief_overnight_dedup_threshold", fallback=0.6))
DELIVERY_BRIEF_OVERNIGHT_MAXLEN: int = int(cfg("delivery.brief_overnight_maxlen", fallback=240))
DELIVERY_BRIEF_OVERNIGHT_DEDUP_MIN_SHARED: int = int(cfg("delivery.brief_overnight_dedup_min_shared_entities", fallback=2))
DELIVERY_BRIEF_OVERNIGHT_STOPWORDS: list = list(cfg("delivery.brief_overnight_stopwords", fallback=[
    "the", "a", "an", "of", "for", "to", "in", "on", "and", "or", "as", "at", "by",
    "with", "from", "up", "its", "into", "over", "without", "amid", "new", "plan",
    "move", "step", "measure", "raise", "boost", "increase", "hike", "support", "ease",
    "rbi", "govt", "government", "india", "indian", "market", "stock", "share",
    "sensex", "nifty",
]))
# PR-003: overnight news is what was PUBLISHED since the previous brief (never
# further back than max_lookback_days) and was not shown in the user's last
# repeat_lookback_briefs briefs. A different-URL story counts as shown when it
# shares >= repeat_min_shared salient entities with a shown one, at most
# repeat_max_new_share of its own salient entities are new, and it carries no
# figure the shown one lacked.
DELIVERY_BRIEF_OVERNIGHT_MAX_LOOKBACK_DAYS: int = int(cfg("delivery.brief_overnight_max_lookback_days", fallback=4))
DELIVERY_BRIEF_OVERNIGHT_REPEAT_LOOKBACK_BRIEFS: int = int(cfg("delivery.brief_overnight_repeat_lookback_briefs", fallback=5))
DELIVERY_BRIEF_OVERNIGHT_REPEAT_MIN_SHARED: int = int(cfg("delivery.brief_overnight_repeat_min_shared", fallback=3))
DELIVERY_BRIEF_OVERNIGHT_REPEAT_MAX_NEW_SHARE: float = float(cfg("delivery.brief_overnight_repeat_max_new_share", fallback=0.34))
# PR-003 "Before the open": Yahoo daily bars per instrument. session: us_close
# = the last session dated before the brief; asia_live = only a session dated
# the brief's day (otherwise "closed"); 24h = the latest bar up to the brief's
# day. unit: index | usd | inr | yield (yield change in basis points). Bars
# dated Saturday or Sunday are ignored: list no weekend-trading market here.
# An empty list removes the section.
DELIVERY_BRIEF_MARKETS: list = list(cfg("delivery.brief_markets", fallback=[
    {"label": "S&P 500", "ticker": "^GSPC", "session": "us_close", "unit": "index"},
    {"label": "Nasdaq Composite", "ticker": "^IXIC", "session": "us_close", "unit": "index"},
    {"label": "Nikkei 225", "ticker": "^N225", "session": "asia_live", "unit": "index"},
    {"label": "Hang Seng", "ticker": "^HSI", "session": "asia_live", "unit": "index"},
    {"label": "Brent crude", "ticker": "BZ=F", "session": "24h", "unit": "usd"},
    {"label": "USD/INR", "ticker": "INR=X", "session": "24h", "unit": "inr"},
    {"label": "US 10-year yield", "ticker": "^TNX", "session": "us_close", "unit": "yield"},
]))
DELIVERY_BRIEF_MARKET_MAX_AGE_DAYS: int = int(cfg("delivery.brief_market_max_age_days", fallback=4))
# PR-008 "Your stocks": the company events (PR-006) published since the
# previous brief, holdings first, then the watchlist, then shelf ideas, at
# most max_company_items lines. An event below min_materiality ("low": the
# classifier's routine filings) takes no line. Rollback: max_company_items 0
# removes the lines and keeps the results-due rows.
DELIVERY_BRIEF_MAX_COMPANY_ITEMS: int = int(cfg("delivery.brief_max_company_items", fallback=8))
DELIVERY_BRIEF_COMPANY_MIN_MATERIALITY: str = str(cfg("delivery.brief_company_min_materiality", fallback="medium"))
DELIVERY_BRIEF_MAX_IDEAS: int = int(cfg("delivery.brief_max_ideas", fallback=5))
DELIVERY_BRIEF_IDEA_REASON_MAXLEN: int = int(cfg("delivery.brief_idea_reason_maxlen", fallback=180))
DELIVERY_BRIEF_MAX_IPOS: int = int(cfg("delivery.brief_max_ipos", fallback=3))
DELIVERY_WEEKLY_MAX_IPOS: int = int(cfg("delivery.weekly_max_ipos", fallback=6))
# Brief enhancements (2026-07-28)
DELIVERY_BRIEF_IPO_STRONG_DEMAND_X: float = float(cfg("delivery.brief_ipo_strong_demand_x", fallback=10.0))
DELIVERY_BRIEF_IPO_STRONG_QIB_X: float = float(cfg("delivery.brief_ipo_strong_qib_x", fallback=15.0))
DELIVERY_BRIEF_IPO_SOFT_DEMAND_X: float = float(cfg("delivery.brief_ipo_soft_demand_x", fallback=2.0))
# IPO-0b: size-tiered bands, largest min_cr first; the three scalars above are
# the fallback band when issue size is unknown. No env= by design (spec §5 P3).
DELIVERY_BRIEF_IPO_SIZE_TIERS: list = list(cfg("delivery.brief_ipo_size_tiers", fallback=[]))
DELIVERY_BRIEF_EARNINGS_WATCH_MAXLEN: int = int(cfg("delivery.brief_earnings_watch_maxlen", fallback=120))
# HTML email (redesign 2026-07-30) — kill-switch for the styled HTML part
DELIVERY_BRIEF_HTML_ENABLED: bool = bool(cfg("delivery.brief_html_enabled", fallback=True))

# Public base URL of the deployed app — appended as a footer link to every
# notification email so each one is one tap from opening the app. Railway sets
# RAILWAY_PUBLIC_DOMAIN automatically; APP_PUBLIC_URL overrides it explicitly.
APP_PUBLIC_URL: str = (
    os.getenv("APP_PUBLIC_URL")
    or (f"https://{os.getenv('RAILWAY_PUBLIC_DOMAIN')}" if os.getenv("RAILWAY_PUBLIC_DOMAIN") else "")
    or "https://stockagent-ai.up.railway.app"
).rstrip("/")

# Delivery secrets — .env ONLY (never config.yaml), same pattern as OPENROUTER_API_KEY.
SMTP_HOST: str = os.getenv("SMTP_HOST", "")
SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER: str = os.getenv("SMTP_USER", "")
SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
DELIVERY_EMAIL_TO: str = os.getenv("DELIVERY_EMAIL_TO", "")

# D6/SA-006 — HTTPS email transport. Railway disables outbound SMTP (ports 25/
# 465/587) on Free, Trial and Hobby; the symptom is `[Errno 101] Network is
# unreachable` on every send, which is what production has logged since
# 2026-07-16. An HTTPS API is the supported way out WITHOUT upgrading to Pro.
#   EMAIL_TRANSPORT: "auto" (default) picks resend when RESEND_API_KEY is set,
#   else falls back to smtp. Force one with "resend" or "smtp".
EMAIL_TRANSPORT: str = os.getenv("EMAIL_TRANSPORT", "auto").strip().lower()
RESEND_API_KEY: str = os.getenv("RESEND_API_KEY", "")
# Resend's shared sender works with no domain, but only delivers to the address
# that owns the Resend account — which is exactly DELIVERY_EMAIL_TO here. Set a
# verified domain sender before fanning out to other recipients.
RESEND_FROM: str = os.getenv("RESEND_FROM", "StockAgent <onboarding@resend.dev>")
VAPID_PRIVATE_KEY: str = os.getenv("VAPID_PRIVATE_KEY", "")
VAPID_PUBLIC_KEY: str = os.getenv("VAPID_PUBLIC_KEY", "")
VAPID_CLAIM_EMAIL: str = os.getenv("VAPID_CLAIM_EMAIL", "admin@stockagent.app")

# SA-007 — independent off-site backup (services/data/offsite.py). Each nightly
# archive that passes its restore drill is encrypted and pushed to storage the
# app volume does not host. Nothing is provisioned by code: the owner creates
# the bucket and a key scoped to it. Unset target = off, and the watchdog's
# backup_recoverable check reports that every day.
#   BACKUP_OFFSITE_TARGET: "s3" (any S3-compatible store: Backblaze B2,
#   Cloudflare R2, AWS S3) or "dir" (a separately mounted directory).
#   BACKUP_ENCRYPTION_KEY: base64 of 32 random bytes. Keep a copy OUTSIDE
#   Railway (a password manager): without it no off-site copy can be read.
#   BACKUP_OFFSITE_KEEP: the newest nights kept off-site (<= 0 keeps every copy).
#   One copy a week for 4 weeks and one a month for 12 months stay as well.
BACKUP_OFFSITE_TARGET: str = os.getenv("BACKUP_OFFSITE_TARGET", "")
BACKUP_ENCRYPTION_KEY: str = os.getenv("BACKUP_ENCRYPTION_KEY", "")
BACKUP_OFFSITE_KEEP: str = os.getenv("BACKUP_OFFSITE_KEEP", "7")
BACKUP_OFFSITE_DIR: str = os.getenv("BACKUP_OFFSITE_DIR", "")
BACKUP_S3_ENDPOINT: str = os.getenv("BACKUP_S3_ENDPOINT", "")
BACKUP_S3_BUCKET: str = os.getenv("BACKUP_S3_BUCKET", "")
BACKUP_S3_REGION: str = os.getenv("BACKUP_S3_REGION", "auto")
BACKUP_S3_PREFIX: str = os.getenv("BACKUP_S3_PREFIX", "stockagent/")
BACKUP_S3_ACCESS_KEY_ID: str = os.getenv("BACKUP_S3_ACCESS_KEY_ID", "")
BACKUP_S3_SECRET_ACCESS_KEY: str = os.getenv("BACKUP_S3_SECRET_ACCESS_KEY", "")

_GENERIC_AGENT_WEIGHTS_FALLBACK: dict[str, float] = {
    "business": 0.14, "fundamentals": 0.18, "valuation": 0.14, "technical": 0.12,
    "macro": 0.12, "risk": 0.12, "management": 0.09, "earnings": 0.09,
}
GENERIC_AGENT_WEIGHTS: dict[str, float] = {
    str(k): float(v)
    for k, v in cfg("generic_graph.agent_weights", fallback=_GENERIC_AGENT_WEIGHTS_FALLBACK).items()
}
