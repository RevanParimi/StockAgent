"""Breach rules — the Gap F fix.

ops_alerts catches jobs that produce nothing or crash. It cannot see a job that
produces FULL output that is silently wrong, which is exactly what the
2026-07-30 news-blind incident was. These rules watch for that class: the
system still running, still confident, and no longer right.

Read-only and advisory. A breach notifies a human; nothing here halts autopilot
or overrides advice.

ALERT-1: a standing breach is told when it starts, changes or ends, not every
night. What was last told is kept in data/audit_breach_state.json, one entry per
rule, and only once a message was delivered or queued: one that reached nobody,
or whose queued message later died, is sent again the next night.
"""
from __future__ import annotations

import json
import logging
import math
from datetime import date
from pathlib import Path

from backend.shared.config.settings.loader import cfg
from core.delivery.alerts import AlertEvent, emit_owner_alerts
from core.delivery.outbox import all_failed

logger = logging.getLogger(__name__)

_STATE_PATH = Path("data") / "audit_breach_state.json"

# How far a standing breach's figure must move from the one last told to be told
# again. A breach ends only once the figure is back past its limit by a fifth of
# this, so a figure hovering at the limit does not send "ended" and "started" on
# alternate nights.
_CHANGE_STEP = {
    "min_hit_rate_60d": 0.05,
    "max_bench_lag_pct": 5.0,
    "max_news_blind_rate": 0.10,
    "conviction_flat_spread": 1.0,
}


def _cfg(key: str, default):
    """Indirection so tests can patch one function instead of the loader."""
    return cfg(key, fallback=default)


def _finite(value) -> bool:
    """A figure to judge: NaN and infinity are neither a breach nor an end."""
    return value is not None and math.isfinite(value)


def readings(report: dict, news_blind_rate: float | None = None) -> dict[str, dict]:
    """Every rule that can be judged on this report: the figure, its limit and
    `good`, +1 when a higher figure is better. A rule with too little to judge
    is absent, which is neither a breach nor the end of one."""
    out: dict[str, dict] = {}
    min_n = int(report.get("min_n") or 30)
    hit60 = (report.get("hit_rate") or {}).get("60") or {}
    if hit60.get("n", 0) >= min_n and _finite(hit60.get("value")):
        out["min_hit_rate_60d"] = {
            "value": hit60["value"], "good": 1, "n": hit60["n"],
            "limit": float(_cfg("audit.min_hit_rate_60d", 0.45))}

    lag = report.get("portfolio_excess_pct")
    if _finite(lag):
        out["max_bench_lag_pct"] = {
            "value": lag, "good": 1,
            "limit": -abs(float(_cfg("audit.max_bench_lag_pct", 10.0)))}

    if _finite(news_blind_rate):
        out["max_news_blind_rate"] = {
            "value": news_blind_rate, "good": -1,
            "limit": float(_cfg("audit.max_news_blind_rate", 0.20))}

    spread = report.get("conviction_spread")
    if _finite(spread):
        out["conviction_flat_spread"] = {
            "value": spread, "good": 1,
            "limit": float(_cfg("audit.conviction_flat_spread", 1.0))}
    return out


def _figure(rule: str, value: float) -> str:
    if rule == "max_bench_lag_pct":
        return f"{value:+.1f}pp against NIFTY"
    if rule == "conviction_flat_spread":
        return f"{value:+.2f}pp"
    return f"{value:.1%}"


def evaluate_breaches(
    report: dict, *, news_blind_rate: float | None = None,
) -> list[dict]:
    """Rules over a built report. Pure apart from cfg reads; never raises."""
    breaches: list[dict] = []
    for rule, r in readings(report, news_blind_rate).items():
        value, limit = r["value"], r["limit"]
        if (value - limit) * r["good"] >= 0:
            continue
        if rule == "min_hit_rate_60d":
            severity, message = "warning", (
                f"60-trading-day hit-rate vs NIFTY is {value:.1%} "
                f"(floor {limit:.0%}) over n={r['n']} graded calls.")
        elif rule == "max_bench_lag_pct":
            severity, message = "warning", (
                f"Portfolio trails NIFTY by {abs(value):.1f}pp over the tracked "
                f"window (cap {-limit:.0f}pp).")
        elif rule == "max_news_blind_rate":
            severity, message = "warning", (
                f"News-blind rate is {value:.0%} (ceiling {limit:.0%}) — reviews are "
                "running without company news, which contaminates miss attribution.")
        else:
            severity, message = "info", (
                f"Conviction decile spread is {value:+.2f}pp (floor {limit:.2f}pp) — "
                "high-conviction shelf ideas are not outperforming low-conviction ones.")
        breaches.append({"rule": rule, "severity": severity, "message": message,
                         "value": value})
    return breaches


def _load_state() -> dict:
    try:
        state = json.loads(_STATE_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        # A standing breach is then told once more, which beats silence.
        logger.warning("[audit] breach state unreadable (non-fatal): %s", exc)
        return {}
    return {k: v for k, v in state.items() if isinstance(v, dict)} \
        if isinstance(state, dict) else {}


def _save_state(state: dict) -> None:
    from core.utils.atomic_io import atomic_write_json
    atomic_write_json(_STATE_PATH, state, indent=2)


def _owed(breaches: list[dict], now: dict[str, dict] | None,
          state: dict) -> list[tuple[str, AlertEvent, dict]]:
    """(rule, message, what to keep for it) for every breach that started,
    changed or ended."""
    today = date.today().isoformat()
    owed: list[tuple[str, AlertEvent, dict]] = []
    for b in breaches:
        rule, value = b["rule"], b.get("value")
        last = state.get(rule)
        if last is not None and "ended_on" in last:
            last = None                     # it ended: this is a new breach
        message = b["message"]
        if last is not None:
            was = last.get("value")
            step = _CHANGE_STEP.get(rule)
            moved = (value is not None and was is not None and step is not None
                     and abs(value - was) >= step)
            lost = all_failed(last.get("outbox_ids") or [])
            if not moved and not lost and b["severity"] == last.get("severity"):
                continue
            if moved:
                message += (f" It was {_figure(rule, was)} when last told; "
                            f"breached since {last.get('since')}.")
        owed.append((rule, AlertEvent(date=today, kind=f"audit_{rule}", symbol="",
                                      message=message, severity=b["severity"]),
                     {"value": value, "severity": b["severity"],
                      "since": (last or {}).get("since") or today}))

    breached = {b["rule"] for b in breaches}
    for rule, last in state.items():
        r = (now or {}).get(rule)
        if rule in breached or r is None:
            continue
        if (r["value"] - r["limit"]) * r["good"] < _CHANGE_STEP.get(rule, 0.0) / 5:
            continue
        if "ended_on" in last and not all_failed(last.get("outbox_ids") or []):
            continue                        # told, or still waiting in the outbox
        message = (f"Ended: {rule} is back inside its limit at {_figure(rule, r['value'])} "
                   f"(breached since {last.get('since')}).")
        owed.append((rule, AlertEvent(date=today, kind=f"audit_{rule}_cleared", symbol="",
                                      message=message, severity="info"),
                     {"ended_on": today, "since": last.get("since")}))
    return owed


def emit_breaches(breaches: list[dict], now: dict[str, dict] | None = None) -> dict:
    """One bundled alert batch of what started, changed or ended. `now` is
    `readings(report)`; without it no breach can end. Never raises."""
    if not bool(_cfg("audit.alerts_enabled", True)):
        if breaches:
            logger.info("[audit] %d breach(es) suppressed — audit.alerts_enabled=false",
                        len(breaches))
        return {"emitted": 0, "suppressed": len(breaches)}
    try:
        state = _load_state()
        owed = _owed(breaches, now, state)
        if not owed:
            return {"emitted": 0}
        out = emit_owner_alerts([event for _, event, _ in owed],
                                title="StockAgent verification")
        results = list((out.get("users") or {}).values())
        # emitted 0 with no error: today's sent log already holds it.
        reached = any(r.get("delivered") or r.get("queued")
                      or (r.get("emitted") == 0 and not r.get("error")) for r in results)
        if reached:
            sent = any(r.get("delivered") for r in results)
            ids = [] if sent else [i for r in results for i in (r.get("outbox_ids") or [])]
            for rule, _, keep in owed:
                # an end is remembered only while its queued message can still die
                if "ended_on" in keep and not ids:
                    state.pop(rule, None)
                else:
                    state[rule] = keep | {"outbox_ids": ids}
            _save_state(state)
        return out
    except Exception as exc:
        logger.warning("[audit] breach emit failed (non-fatal): %s", exc)
        return {"emitted": 0, "error": str(exc)}
