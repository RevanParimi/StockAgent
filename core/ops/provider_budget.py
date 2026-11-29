"""
core/ops/provider_budget.py
===========================
SA-035 steps A and C: read what the model provider and the search provider
have left, once a day, and tell the owner before one runs out.

In September the OpenRouter balance fell to $0.97 and nothing read it. Large
requests were refused with 402 while small ones went through, so the alert
for ten failures in a row never fired. This module reads the key's own
figures (owner decision D3, 24 Sep 2026):

    GET {OPENROUTER_BASE_URL}/key, with the normal API key as the bearer
      data.limit            the key's credit limit in USD; null when unlimited
      data.limit_remaining  what is left under it; null when unlimited
      data.limit_reset      e.g. "monthly"; null when it never resets
      data.usage            the key's all-time usage in USD
      data.usage_daily, usage_weekly, usage_monthly
                            the current UTC day, week (from Monday) and month
      data.effective_budget a workspace budget, when one binds the key
                            (remaining_usd, limit_usd, reset_interval)

The account balance (GET /credits) needs a management key, which can create
and delete keys and must never be stored in production (D3), so it is not
read. Step B's first-402 alert covers an account that empties before the
key's limit does.

Step C reads the search provider's credits the same way:

    GET https://google.serper.dev/account, with SERPER_API_KEY as X-API-KEY
      balance               the credits left on the account
      rateLimit             requests a second (not recorded)

Serper's own documentation of it was not found; the shape was read in
production on 29 Nov 2026. Two reads five seconds apart gave the same balance,
which suggests a read costs no credit; a wrong key answered 403 "Unauthorized.".
Serper gives no usage figure, so spend is the fall of the balance between
readings.

Rules:
- One attempt per provider, a short timeout, in the job's own thread: a read
  never blocks or slows the pipeline, and nothing in the pipeline calls it.
- A read that fails, times out, is malformed or has no key to send is
  `dark`, and its remaining is None, never 0. A key with no limit reads `ok`
  with remaining None: unknown, not empty. Serper's answer without a balance
  is malformed, never unlimited.
- Each key travels in its request header only (Authorization, X-API-KEY). It
  is never logged, stored or alerted, and no exception text (which could carry
  a request) is logged either: only its class.
- Spend per day comes from ok readings at least about a day apart. OpenRouter:
  from the all-time usage, not usage_daily, since at 06:25 IST the UTC day is
  under an hour old; a lower all-time usage than the reading before means a
  new key. Serper: from the fall of the balance; a rise means credits were
  bought. Either way the sum starts again from there.
- At most one notice a day per provider and level reaches the owner (the
  alerts layer dedupes on date and kind): a warning below the configured
  amount or days of runway, critical when nothing is left.
"""
from __future__ import annotations

import logging
import math
from datetime import datetime, timedelta, timezone
from typing import Any, Callable
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata")

PROVIDER = "openrouter"
SERPER = "serper"
OK = "ok"
DARK = "dark"
UNIT = "usd"
SERPER_UNIT = "credits"
SERPER_ACCOUNT_URL = "https://google.serper.dev/account"
# One kind per provider and severity: the alerts layer dedupes on date and
# kind, so a morning warning must not swallow the same day's "nothing left",
# nor one provider's notice the other's.
ALERT_KINDS = {
    PROVIDER: {"warning": "provider_budget_low_openrouter",
               "critical": "provider_budget_empty_openrouter"},
    SERPER: {"warning": "provider_budget_low_serper",
             "critical": "provider_budget_empty_serper"},
}
_TITLES = {PROVIDER: "OpenRouter balance", SERPER: "Serper balance"}

# Readings closer together than this give no spend figure: a re-run the
# same morning would turn minutes of usage into a daily rate.
MIN_SPAN_DAYS = 0.9
SPEND_WINDOW_DAYS = 8

# settings' fallback when OPENROUTER_API_KEY is unset: not a key, never sent
# (search_shadow treats it the same way).
_PLACEHOLDER_KEY = "your-openrouter-api-key-here"

DEFAULT_TIMEOUT_S = 10.0
DEFAULT_WARN_BELOW_USD = 2.0
DEFAULT_WARN_BELOW_DAYS = 5.0
DEFAULT_SERPER_WARN_BELOW_CREDITS = 1000.0
DEFAULT_SERPER_WARN_BELOW_DAYS = 7.0

_BUY = "buy credits at serper.dev"
_TOP_UP = ("add credits at openrouter.ai/settings/credits, or raise this key's limit "
           "at openrouter.ai/settings/keys")


def _number(value: Any) -> float | None:
    """A JSON number as a float; None for null. Anything else (a string, a
    bool, NaN or infinity) is malformed and raises ValueError."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"not a number: {type(value).__name__}")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("not a finite number")
    return number


def _text(value: Any) -> str | None:
    return value[:20] if isinstance(value, str) and value else None


def _binding_budget(data: dict) -> tuple[float | None, float | None, str | None]:
    """(remaining, limit, reset) of whichever cap leaves the key least: its own
    limit, or a workspace budget that binds it. (None, None, None) when
    neither caps it. A malformed workspace budget is ignored; the key's own
    figures are the contract."""
    caps: list[tuple[float, float | None, str | None]] = []
    remaining = _number(data.get("limit_remaining"))
    if remaining is not None:
        caps.append((remaining, _number(data.get("limit")), _text(data.get("limit_reset"))))
    budget = data.get("effective_budget")
    if isinstance(budget, dict):
        try:
            b_remaining = _number(budget.get("remaining_usd"))
            b_limit = _number(budget.get("limit_usd"))
        except ValueError:
            b_remaining = None
        if b_remaining is not None:
            caps.append((b_remaining, b_limit, _text(budget.get("reset_interval"))))
    if not caps:
        return None, _number(data.get("limit")), _text(data.get("limit_reset"))
    return min(caps, key=lambda cap: cap[0])


def parse_key_payload(payload: Any) -> dict:
    """The reading's figures from GET /key's JSON. Raises ValueError when the
    body has no `data` object or a figure is not a number."""
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), dict):
        raise ValueError("no data object")
    data = payload["data"]
    remaining, limit, reset = _binding_budget(data)
    if limit is not None and limit < 0:
        raise ValueError("negative limit")
    return {
        "remaining": remaining,
        "limit_amount": limit,
        "limit_reset": reset,
        "usage_daily": _number(data.get("usage_daily")),
        "usage_weekly": _number(data.get("usage_weekly")),
        "usage_monthly": _number(data.get("usage_monthly")),
        "usage_total": _number(data.get("usage")),
    }


def parse_account_payload(payload: Any) -> dict:
    """The reading's figures from Serper's GET /account. Raises ValueError
    unless the body is an object with a number `balance`: Serper has no
    "unlimited", so a missing or null balance is malformed."""
    if not isinstance(payload, dict):
        raise ValueError("not an object")
    balance = _number(payload.get("balance"))
    if balance is None:
        raise ValueError("no balance")
    return {"remaining": balance}


def _blank_reading(now: datetime, provider: str = PROVIDER, unit: str = UNIT) -> dict:
    return {"provider": provider, "ts": now.astimezone(timezone.utc).isoformat(),
            "status": DARK, "remaining": None, "limit_amount": None, "unit": unit,
            "usage_daily": None, "usage_weekly": None, "usage_monthly": None,
            "usage_total": None, "limit_reset": None, "error_type": None}


def _request(reading: dict, url: str, headers: dict, parse: Callable[[Any], dict],
             get: Callable | None, timeout: float) -> dict:
    """One GET into `reading`: ok with `parse`'s figures, else dark with the
    error's class. Never the request or an exception's text."""
    if get is None:
        import requests
        get = requests.get
    try:
        response = get(url, headers=headers, timeout=timeout)
    except Exception as exc:              # the class only: never the request
        reading["error_type"] = _transport_error(exc)
        return reading
    code = getattr(response, "status_code", None)
    if code != 200:
        reading["error_type"] = f"http_{code}"
        return reading
    try:
        figures = parse(response.json())
    except (TypeError, ValueError):       # not JSON (requests' JSONDecodeError is a
        reading["error_type"] = "malformed"   # ValueError), or not the documented shape
        return reading
    reading.update(figures, status=OK)
    return reading


def read_openrouter(*, get: Callable | None = None, now: datetime | None = None,
                    api_key: str | None = None, base_url: str | None = None,
                    timeout: float = DEFAULT_TIMEOUT_S) -> dict:
    """One read of the key's balance. Returns a reading (the budget_readings
    columns); never raises. `get` is requests.get's shape, for tests."""
    reading = _blank_reading(now or datetime.now(timezone.utc))
    try:
        from core.config import settings
        key = settings.OPENROUTER_API_KEY if api_key is None else api_key
        base = settings.OPENROUTER_BASE_URL if base_url is None else base_url
        if not key or key == _PLACEHOLDER_KEY:
            reading["error_type"] = "no_key"
            return reading
        return _request(reading, f"{str(base).rstrip('/')}/key",
                        {"Authorization": f"Bearer {key}"}, parse_key_payload, get, timeout)
    except Exception as exc:                  # defence in depth: still dark, never 0
        reading.update(status=DARK, remaining=None, error_type=type(exc).__name__)
        return reading


def read_serper(*, get: Callable | None = None, now: datetime | None = None,
                api_key: str | None = None, timeout: float = DEFAULT_TIMEOUT_S) -> dict:
    """One read of the Serper account's credits (`remaining`, unit credits).
    The shape and the rules of `read_openrouter`; never raises."""
    reading = _blank_reading(now or datetime.now(timezone.utc), SERPER, SERPER_UNIT)
    try:
        from core.config import settings
        key = settings.SERPER_API_KEY if api_key is None else api_key
        if not key:
            reading["error_type"] = "no_key"
            return reading
        return _request(reading, SERPER_ACCOUNT_URL, {"X-API-KEY": key},
                        parse_account_payload, get, timeout)
    except Exception as exc:                  # defence in depth: still dark, never 0
        reading.update(status=DARK, remaining=None, error_type=type(exc).__name__)
        return reading


def _transport_error(exc: BaseException) -> str:
    import requests
    if isinstance(exc, requests.Timeout):
        return "timeout"
    if isinstance(exc, requests.RequestException):
        return "network"
    if isinstance(exc, TimeoutError):
        return "timeout"
    return type(exc).__name__


def _when(reading: dict) -> datetime | None:
    try:
        ts = datetime.fromisoformat(str(reading.get("ts")))
        return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def _daily_rate(readings: list[dict], field: str,
                consumed: Callable[[float, float], float]) -> float | None:
    """What was used a day over the ok readings given newest first, where
    `consumed(newer, older)` is what `field` says was used between two of
    them. The span stops at a pair where that is negative (a new key, a
    top-up) or that is out of order. None when fewer than two readings at
    least MIN_SPAN_DAYS apart are left."""
    chain: list[tuple[datetime, float]] = []
    for reading in readings:
        when, value = _when(reading), reading.get(field)
        if reading.get("status") != OK or when is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(value):
            continue
        if chain and (consumed(chain[-1][1], value) < 0 or when > chain[-1][0]):
            break
        chain.append((when, float(value)))
    if len(chain) < 2:
        return None
    (newest, value_now), (oldest, value_then) = chain[0], chain[-1]
    span_days = (newest - oldest).total_seconds() / 86400
    if span_days < MIN_SPAN_DAYS:
        return None
    return max(0.0, consumed(value_now, value_then) / span_days)


def spend_per_day(readings: list[dict]) -> float | None:
    """OpenRouter's dollars a day, from the key's all-time usage; a drop in it
    is a new key. See `_daily_rate`."""
    return _daily_rate(readings, "usage_total", lambda newer, older: newer - older)


def serper_spend_per_day(readings: list[dict]) -> float | None:
    """Serper's credits a day, from the fall of the balance; a rise is credits
    bought. See `_daily_rate`."""
    return _daily_rate(readings, "remaining", lambda newer, older: older - newer)


def runway_days(remaining: float | None, spend: float | None) -> float | None:
    """Days left at the current spend; 0 when nothing is left; None when
    either is unknown or nothing is being spent."""
    if remaining is None:
        return None
    if remaining <= 0:
        return 0.0
    if not spend or spend <= 0:
        return None
    return remaining / spend


def _money(value: float | None) -> str:
    return "unknown" if value is None else f"${value:,.2f}"


def assess(reading: dict, spend: float | None, *, warn_below_usd: float,
           warn_below_days: float) -> dict | None:
    """The notice a reading calls for, or None. Only an ok reading with a
    known remaining can warn: unknown is never read as empty."""
    if reading.get("status") != OK or reading.get("remaining") is None:
        return None
    remaining = float(reading["remaining"])
    days = runway_days(remaining, spend)
    limit, reset = reading.get("limit_amount"), reading.get("limit_reset")
    cap = (f" of the key's {_money(limit)} limit" if limit is not None else "")
    cap += f" (resets {reset})" if reset else ""
    pace = (f", about {days:.1f} days at {_money(spend)} a day"
            if days is not None and remaining > 0 else "")
    if remaining <= 0:
        return {"severity": "critical", "remaining": remaining, "runway_days": days,
                "headline": f"Nothing left: {_money(remaining)}{cap}.",
                "next_step": f"Model calls are refused (402) until you {_TOP_UP}."}
    if remaining < warn_below_usd or (days is not None and days < warn_below_days):
        return {"severity": "warning", "remaining": remaining, "runway_days": days,
                "headline": f"{_money(remaining)} left{cap}{pace}.",
                "next_step": (f"At $0 model calls are refused (402) and the analyses and "
                              f"reviews stop: {_TOP_UP}.")}
    return None


def assess_serper(reading: dict, spend: float | None, *, warn_below_credits: float,
                  warn_below_days: float) -> dict | None:
    """`assess` for Serper's credits."""
    if reading.get("status") != OK or reading.get("remaining") is None:
        return None
    remaining = float(reading["remaining"])
    days = runway_days(remaining, spend)
    pace = (f", about {days:.1f} days at {spend:,.0f} a day"
            if days is not None and remaining > 0 else "")
    if remaining <= 0:
        return {"severity": "critical", "remaining": remaining, "runway_days": days,
                "headline": f"Nothing left: {remaining:,.0f} credits.",
                "next_step": f"Serper refuses searches until you {_BUY}."}
    if remaining < warn_below_credits or (days is not None and days < warn_below_days):
        return {"severity": "warning", "remaining": remaining, "runway_days": days,
                "headline": f"{remaining:,.0f} credits left{pace}.",
                "next_step": (f"At 0 Serper refuses searches, and the analyses, reviews "
                              f"and company news lose its results: {_BUY}.")}
    return None


def _setting(key: str, fallback: float) -> float:
    """A number from config.yaml; the fallback when it is missing or not a
    finite number."""
    from backend.shared.config.settings.loader import cfg
    try:
        value = float(cfg(key, fallback=fallback))
    except (TypeError, ValueError):
        return fallback
    return value if math.isfinite(value) else fallback


def _notify(notice: dict, now: datetime, provider: str = PROVIDER) -> bool:
    """One owner notice; True when the alerts layer took it. Never raises."""
    try:
        from core.delivery.alerts import AlertEvent, emit_owner_alerts
        title = _TITLES[provider]
        message = f"{title}: {notice['headline']} {notice['next_step']}"
        out = emit_owner_alerts([AlertEvent(
            date=now.astimezone(IST).date().isoformat(),
            kind=ALERT_KINDS[provider][notice["severity"]], symbol="",
            message=message, severity=notice["severity"], title=title,
            headline=notice["headline"], next_step=notice["next_step"],
            docs="docs/planning/PI-2026-09/stories/SA-035.md")],
            title="StockAgent ops alert")
        return bool(isinstance(out, dict) and out.get("emitted"))
    except Exception as exc:
        logger.warning("[budget] owner notice failed (non-fatal): %s", type(exc).__name__)
        return False


def _record_and_warn(reading: dict, now: datetime,
                     spend_of: Callable[[list[dict]], float | None],
                     judge: Callable[[dict, float | None], dict | None],
                     describe: Callable[[dict, float | None, float | None], None]) -> dict:
    """Store one reading, work out spend and runway, log it and send the notice
    it calls for. Returns what happened."""
    from services.data.stores.log_store import budget_reading_rows, log_budget_reading
    provider = reading["provider"]
    since = (now - timedelta(days=SPEND_WINDOW_DAYS)).astimezone(timezone.utc).isoformat()
    history = budget_reading_rows(provider, since=since)
    stored = log_budget_reading(**reading)
    spend = spend_of([reading] + history)
    days = runway_days(reading["remaining"], spend)
    notice = judge(reading, spend)
    describe(reading, spend, days)
    notified = _notify(notice, now, provider) if notice else False
    if notice:
        # INFO, not WARNING: the notice is the alert. A WARNING would also open
        # an error-backlog issue (SA-011) and nag the owner a second time. A
        # dark read stays a WARNING: no notice is sent for it, so the backlog
        # is how it surfaces.
        logger.info("[budget] %s %s notice: %s", provider, notice["severity"].upper(),
                    notice["headline"])
    return {"status": reading["status"], "error_type": reading["error_type"],
            "remaining": reading["remaining"], "limit": reading["limit_amount"],
            "spend_per_day": spend, "runway_days": days, "stored": stored,
            "notice": notice["severity"] if notice else None, "notified": notified}


def _days(days: float | None) -> str:
    return "unknown" if days is None else f"{days:.1f} days"


def _describe_openrouter(reading: dict, spend: float | None, days: float | None) -> None:
    if reading["status"] == DARK:
        logger.warning("[budget] openrouter read DARK (%s): balance unknown, not $0",
                       reading["error_type"])
    elif reading["remaining"] is None:
        logger.info("[budget] openrouter ok: the key has no limit, remaining unknown; "
                    "used %s today (UTC), %s this month",
                    _money(reading["usage_daily"]), _money(reading["usage_monthly"]))
    else:
        logger.info("[budget] openrouter ok: %s left of %s; spend %s a day; runway %s",
                    _money(reading["remaining"]), _money(reading["limit_amount"]),
                    _money(spend), _days(days))


def _describe_serper(reading: dict, spend: float | None, days: float | None) -> None:
    if reading["status"] == DARK:
        logger.warning("[budget] serper read DARK (%s): credits unknown, not 0",
                       reading["error_type"])
    else:
        logger.info("[budget] serper ok: %s credits left; spend %s a day; runway %s",
                    f"{reading['remaining']:,.0f}",
                    "unknown" if spend is None else f"{spend:,.0f}", _days(days))


def run_budget_read(*, now: datetime | None = None, get: Callable | None = None) -> dict:
    """OpenRouter's part of the provider_budget_read job: read, record, and
    warn when low. Returns what happened; never raises."""
    now = now or datetime.now(timezone.utc)
    reading = read_openrouter(get=get, now=now,
                              timeout=_setting("provider_budget.timeout_seconds",
                                               DEFAULT_TIMEOUT_S))
    return _record_and_warn(
        reading, now, spend_per_day,
        lambda r, spend: assess(
            r, spend,
            warn_below_usd=_setting("provider_budget.openrouter.warn_below_usd",
                                    DEFAULT_WARN_BELOW_USD),
            warn_below_days=_setting("provider_budget.openrouter.warn_below_days",
                                     DEFAULT_WARN_BELOW_DAYS)),
        _describe_openrouter)


def run_serper_read(*, now: datetime | None = None, get: Callable | None = None) -> dict:
    """Serper's part of the job, the shape of `run_budget_read`."""
    now = now or datetime.now(timezone.utc)
    reading = read_serper(get=get, now=now,
                          timeout=_setting("provider_budget.timeout_seconds",
                                           DEFAULT_TIMEOUT_S))
    return _record_and_warn(
        reading, now, serper_spend_per_day,
        lambda r, spend: assess_serper(
            r, spend,
            warn_below_credits=_setting("provider_budget.serper.warn_below_credits",
                                        DEFAULT_SERPER_WARN_BELOW_CREDITS),
            warn_below_days=_setting("provider_budget.serper.warn_below_days",
                                     DEFAULT_SERPER_WARN_BELOW_DAYS)),
        _describe_serper)


def _summary(reading: dict) -> dict:
    return {"read_at": reading.get("ts"), "status": reading.get("status"),
            "remaining": reading.get("remaining"), "limit": reading.get("limit_amount"),
            "unit": reading.get("unit"), "limit_reset": reading.get("limit_reset"),
            "usage_daily": reading.get("usage_daily"),
            "usage_monthly": reading.get("usage_monthly"),
            "error_type": reading.get("error_type")}


_SPEND_OF = {PROVIDER: spend_per_day, SERPER: serper_spend_per_day}


def _provider_view(provider: str, now: datetime) -> dict:
    from services.data.stores.log_store import budget_reading_rows
    since = (now - timedelta(days=SPEND_WINDOW_DAYS)).astimezone(timezone.utc).isoformat()
    rows = budget_reading_rows(provider, since=since) or budget_reading_rows(provider, limit=1)
    if not rows:
        return {"status": "none", "remaining": None,
                "note": "never read (job provider_budget_read)"}
    latest = rows[0]
    spend = _SPEND_OF[provider](rows)
    view = {**_summary(latest), "spend_per_day": spend,
            "runway_days": runway_days(latest.get("remaining"), spend)}
    if latest.get("status") == DARK:
        last_ok = next((r for r in rows if r.get("status") == OK), None)
        if last_ok is None:
            last_ok = next((r for r in budget_reading_rows(provider, limit=50)
                            if r.get("status") == OK), None)
        view["last_ok"] = _summary(last_ok) if last_ok else None
    elif latest.get("remaining") is None:             # OpenRouter only
        view["note"] = "the key has no limit: remaining unknown (D3: set a monthly limit)"
    return view


def budget_status(now: datetime | None = None) -> dict:
    """What GET /scheduler/status shows, per provider: the latest reading, the
    last ok one beside a dark one, spend per day and runway. `none` when the
    provider was never read. Never raises; never turns unknown into 0."""
    try:
        now = now or datetime.now(timezone.utc)
        from services.data.stores import log_store
        if log_store._get_conn() is None:     # telemetry down: not "never read"
            return {p: {"status": "unreadable", "remaining": None} for p in _SPEND_OF}
        return {p: _provider_view(p, now) for p in _SPEND_OF}
    except Exception as exc:
        logger.warning("[budget] status failed (non-fatal): %s", type(exc).__name__)
        return {p: {"status": "unreadable", "remaining": None} for p in _SPEND_OF}
