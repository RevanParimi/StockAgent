"""
Compass Phase C — Weekly Review (spec §7): Sun 18:00 IST. Opens with the
week's results scorecard (core/portfolio/results.py: closed trades, sold too
early, exit reasons, you vs the Nifty, breadth, holding period, red flags),
then allocation vs risk profile, laggards, switch calls and shelf candidates.
Deterministic assembly; ONE BULK-tier headline call (fallback text on failure).
"""
from __future__ import annotations

import json
import logging
import time
from datetime import date, datetime, timedelta, timezone
from typing import Callable

from core.config import settings
from core.delivery.channels import deliver
from core.intelligence.rl.workflows.daily_review import SessionClose
from core.portfolio import corp_actions, sizing
from core.portfolio.advisor import explain_triggers
from core.portfolio.results import render_scorecard_text, weekly_scorecard
from core.portfolio.store import PortfolioStore, active_user_ids

logger = logging.getLogger(__name__)

_SWITCH_WINDOW_DAYS = 28               # switch calls listed from the last 4 weeks
_LAGGARD_COUNT = 3
_SWITCH_CANDIDATE_COUNT = 3

_PROMPT = """You are the narration layer of a personal stock-research tool.
Write a 2-4 sentence weekly portfolio review headline (research tone; NEVER
the word "advice"). Use only figures given below.

Allocation: {allocation}
Concentration flags: {concentration}
Laggards: {laggards}
Results scorecard: {results}

Respond with JSON: {{"headline": "<2-4 sentences>"}}"""


def _latest_closes(symbols: list[str], on: date) -> dict[str, SessionClose]:
    """Last close per symbol, with its day, from the EOD parquet cache, its equity row's
    (FIX-034: a debenture or same-day-settlement row can share the ticker).
    A last close is the file's own, so no ratio converts it. {} on failure."""
    try:
        from core.discovery.price_view import one_row_a_day
        from services.data.stores.eod_store import EodStore
        window, _other = one_row_a_day(EodStore().load_window(end=on, sessions=10))
        out: dict[str, SessionClose] = {}
        for sym in symbols:
            sw = window[window["symbol"] == sym].sort_values("date")
            if len(sw):
                last = sw.iloc[-1]
                out[sym] = SessionClose(float(last["close"]),
                                        date.fromisoformat(str(last["date"])[:10]), "bhavcopy")
        return out
    except Exception as exc:
        logger.warning("[weekly] closes read failed (non-fatal): %s", exc)
        return {}


def _plain_sale_words(user_id: str, store) -> dict[str, str]:
    """PR-007: {advice ref: the sale's stored plain `why`}, this user's own."""
    if not settings.ADVISOR_PLAIN_REASONS:
        return {}
    try:
        from core.portfolio.explain import ExplanationStore
        rows = ExplanationStore(user_id, str(store._dir.parent)).load()
        return {r["advice_ref"]: r["parts"]["why"] for r in rows.values()
                if r.get("side") == "SELL" and r.get("advice_ref")}
    except Exception as exc:
        logger.warning("[weekly] plain sale words unread (non-fatal): %s", exc)
        return {}


def _active_shelf_ideas() -> list:
    try:
        from core.discovery.shelf import ShelfStore
        return [i for i in ShelfStore().load().ideas if i.status == "active"]
    except Exception as exc:
        logger.warning("[weekly] shelf read failed (non-fatal): %s", exc)
        return []


def _shelf_by_symbol() -> dict:
    """Every shelf idea by symbol, whatever its status.

    Deliberately wider than `_active_shelf_ideas`: a switch called last Tuesday
    may point at an idea that has since been promoted or dropped, and the
    reader still deserves to see the thesis the call was made on.
    """
    try:
        from core.discovery.shelf import ShelfStore
        return {i.symbol: i for i in ShelfStore().load().ideas}
    except Exception as exc:
        logger.warning("[weekly] shelf index read failed (non-fatal): %s", exc)
        return {}


def _candidate_detail(idea) -> dict:
    """The case for buying the destination. {} when the idea is gone."""
    if idea is None:
        return {}
    return {
        "sector": getattr(idea, "sector", ""),
        "conviction": getattr(idea, "conviction", 0.0),
        "thesis": getattr(idea, "thesis", ""),
        "entry_low": getattr(idea, "entry_low", 0.0),
        "entry_high": getattr(idea, "entry_high", 0.0),
        "invalidation_level": getattr(idea, "invalidation_level", 0.0),
    }


def _weekly_ipos(on: date) -> list[dict]:
    """IPO watch rows for the digest. Wider than the daily brief's cap: the
    weekly is where a reader plans the coming week's windows."""
    from core.delivery.brief import _ipo_watch
    return _ipo_watch(max_items=settings.DELIVERY_WEEKLY_MAX_IPOS, on=on)


def _safe_weekly_ipos(on: date) -> list[dict]:
    try:
        return _weekly_ipos(on)
    except Exception as exc:
        logger.warning("[weekly] ipo read failed (non-fatal): %s", exc)
        return []


def _scorecard_summary(review: dict) -> str:
    """The scorecard's own sentences: red flags, unchecked flags, then the
    closed-trade and sold-too-early lines. Never re-derived figures."""
    row = review.get("scorecard") or {}
    picked = [l["text"] for l in row.get("lines") or []
              if l["kind"] in ("red_flag", "unchecked")
              or l.get("label") in ("Closed trades", "Sold too early")]
    return " ".join(picked) or "not available this week"


def _narrate_weekly(review: dict) -> str:
    fallback = _fallback_headline(review)
    started = time.time()
    try:
        from services.clients.llm_client import (
            JSON_MODE_EXTRA_BODY, get_llm_client, record_llm_call,
            salvage_truncated_json,
        )
        resp = get_llm_client().chat.completions.create(
            model=settings.LLM_MODEL_BULK,
            messages=[{"role": "user", "content": _PROMPT.format(
                allocation="; ".join(
                    [f"{a['sector']} {a['weight_pct']:.0f}%" for a in review["allocation"]]
                    + ([f"parked in the index {review['parked_pct']:.0f}%"]
                       if review.get("parked_pct") is not None else [])
                    + ([f"cash {review['cash_pct']:.0f}%"]
                       if review.get("cash_pct") is not None else [])) or "empty",
                concentration=", ".join(review["concentration_flags"]) or "none",
                laggards="; ".join(f"{l['symbol']} {l['pnl_pct']:+.1f}%"
                                   for l in review["laggards"]) or "none",
                results=_scorecard_summary(review),
            )}],
            temperature=settings.LLM_TEMPERATURE,
            max_tokens=300,
            response_format={"type": "json_object"},
            extra_body=JSON_MODE_EXTRA_BODY,
        )
        raw = resp.choices[0].message.content or ""
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            data = salvage_truncated_json(raw)
        if not isinstance(data, dict):
            data = {}
        usage = getattr(resp, "usage", None)
        record_llm_call("weekly_review", settings.LLM_MODEL_BULK,
                        getattr(usage, "prompt_tokens", 0),
                        getattr(usage, "completion_tokens", 0),
                        int((time.time() - started) * 1000), True)
        return str(data.get("headline", "")).strip() or fallback
    except Exception as exc:
        logger.warning("[weekly] narration failed (non-fatal): %s", exc)
        try:
            from services.clients.llm_client import record_llm_call
            record_llm_call(
                "weekly_review", settings.LLM_MODEL_BULK, 0, 0,
                int((time.time() - started) * 1000), False,
            )
        except Exception:
            pass
        return fallback


def _fallback_headline(review: dict) -> str:
    row = review.get("scorecard") or {}
    fired = [f for f in row.get("red_flags") or [] if f.get("status") == "fired"]
    parts = []
    if fired:
        parts.append(f"{len(fired)} red flag{'s' if len(fired) != 1 else ''} this week: "
                     + "; ".join(f["sentence"].split(":")[0] for f in fired) + ".")
    if review["concentration_flags"]:
        parts.append(f"Over the {sizing.sector_cap_pct():g}% sector cap of the whole "
                     "portfolio: " + ", ".join(review["concentration_flags"]) + ".")
    return " ".join(parts) or "Weekly review generated."


def _safe_scorecard(user_id: str, on: date, store: PortfolioStore,
                    close_on: Callable[[date], float] | None) -> dict | None:
    """The week's results row; None (said so in the text) if it cannot be built."""
    try:
        return weekly_scorecard(user_id, on, store=store, close_on=close_on)
    except Exception as exc:
        logger.warning("[weekly] scorecard failed for %s (non-fatal): %s", user_id, exc)
        return None


def _benchmark_close_fn() -> Callable[[date], float]:
    """One memoised Nifty series per weekly run, shared by every user."""
    from core.audit.benchmark import BenchmarkSeries
    return BenchmarkSeries().close_on


def build_weekly_review(
    user_id: str, on: date, store: PortfolioStore | None = None,
    close_on: Callable[[date], float] | None = None,
) -> dict:
    store = store or PortfolioStore(user_id=user_id)
    scorecard = _safe_scorecard(user_id, on, store, close_on)
    portfolio = store.load()
    symbols = [h.symbol for h in portfolio.holdings]
    if portfolio.parked is not None:                 # FLOOR-1: the parked units too
        symbols.append(portfolio.parked.symbol)
    bars = _latest_closes(symbols, on)
    closes = {symbol: bar.close for symbol, bar in bars.items()}
    # FIX-079: a Friday's ex-date is booked on Monday evening; until then the shares
    # are counted as each close counts them. Nothing is written.
    portfolio, _due = corp_actions.counted_at(
        portfolio, {symbol: bar.bar_date for symbol, bar in bars.items()})

    # SA-050: allocation by sector as shares of total equity (holdings at
    # market, cost fallback when no close, plus cash), flagged over the same
    # sector cap the autopilot sizes against. The flags and the switch-
    # candidate test read exact shares; the stored figures are rounded once,
    # to the one decimal the screens show.
    w = sizing.weights(portfolio, closes)
    by_weight = sorted(w.sector_pct.items(), key=lambda kv: -kv[1])
    allocation = [{"sector": s, "weight_pct": round(pct, 1)} for s, pct in by_weight]
    cash_pct = round(w.cash_pct, 1) if w.cash_pct is not None and w.equity > 0 else None
    parked_pct = round(w.parked_pct, 1) if w.parked_pct > 0 else None     # FLOOR-1
    concentration_flags = [s for s, pct in by_weight if pct > sizing.sector_cap_pct()]

    # laggards: bottom holdings by unrealised P&L (needs a close)
    perf = [
        {"symbol": h.symbol, "sector": h.sector,
         "pnl_pct": round(h.unrealised_pnl_pct(closes[h.symbol]), 2)}
        for h in portfolio.holdings if h.symbol in closes
    ]
    laggards = sorted(perf, key=lambda r: r["pnl_pct"])[:_LAGGARD_COUNT]

    # switch candidates: active shelf ideas in UNDERWEIGHT sectors, carrying the
    # case for each. A symbol already held is excluded — offering it as a
    # "switch idea" is a top-up dressed as a rotation.
    held = {h.symbol for h in portfolio.holdings}
    sector_weights = dict(w.sector_pct)
    max_weight = max(sector_weights.values(), default=0.0)
    switch_candidates = sorted(
        ({"symbol": i.symbol, **_candidate_detail(i)}
         for i in _active_shelf_ideas()
         if i.symbol not in held
         and i.conviction >= settings.DISCOVERY_MIN_CONVICTION
         and sector_weights.get(i.sector, 0.0) < max_weight),
        key=lambda c: -c["conviction"],
    )[:_SWITCH_CANDIDATE_COUNT]

    # Switch calls of the last 4 weeks. Whether calls and sales were right is
    # the scorecard's job: it reads the auditor's matured grades. The old
    # 28-day scoreboard priced only current holdings, so it dropped every
    # stock the portfolio had sold, and is gone.
    switch_suggestions: list[dict] = []
    shelf_index = _shelf_by_symbol()
    plain_sales = _plain_sale_words(user_id, store)
    window_start = (on - timedelta(days=_SWITCH_WINDOW_DAYS)).isoformat()
    for rec in store.load_advice(limit=500):
        if rec.date < window_start or rec.date > on.isoformat():
            continue
        # SWITCH is an EXIT with a replacement suggestion — surface the
        # advisor's actual pick, not just an anonymous tally (spec §5.2), and
        # both halves of the case: why you are leaving, and why there.
        if rec.verdict == "SWITCH" and rec.switch_candidate:
            switch_suggestions.append({
                "symbol": rec.symbol,
                "switch_candidate": rec.switch_candidate,
                "date": rec.date,
                # The advisor already narrated this call; re-deriving prose
                # from the codes when a written reason exists would show the
                # reader two voices for one decision. PR-007: the sale's own
                # plain words, when it was made, are what the screens show.
                "reason": (plain_sales.get(f"{rec.date}|{rec.symbol}|{rec.rationale_hash}")
                           or rec.narrative.strip() or explain_triggers(rec.triggers)),
                "triggers": list(rec.triggers),
                "pnl_pct": rec.unrealised_pnl_pct,
                "stop_pct": rec.stop_pct,
                "confidence": rec.confidence,
                "candidate": _candidate_detail(shelf_index.get(rec.switch_candidate)),
            })

    review = {
        "date": on.isoformat(),
        "user_id": user_id,
        "kind": "weekly_review",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scorecard": scorecard,
        "allocation": allocation,
        "cash_pct": cash_pct,
        **({"parked_pct": parked_pct} if parked_pct is not None else {}),
        "concentration_flags": concentration_flags,
        "risk_profile": portfolio.risk_profile,
        "laggards": laggards,
        "switch_candidates": switch_candidates,
        "switch_suggestions": switch_suggestions,
        "paper_shelf": [
            {"symbol": i.symbol, "conviction": i.conviction,
             "last_paper_review": getattr(i, "last_paper_review", "")}
            for i in _active_shelf_ideas()
        ],
        "ipo_watch": _safe_weekly_ipos(on),
    }
    review["headline"] = _narrate_weekly(review)
    return review


def render_weekly_text(review: dict) -> str:
    lines = [f"Weekly review — {review['date']}"]
    # The results lead. A review stored before the scorecard existed carries
    # no key at all and renders as it always did; a key holding None means
    # this week's build failed, and the text says so.
    if "scorecard" in review:
        lines += render_scorecard_text(review.get("scorecard")) + ["-" * 24]
    lines.append(review.get("headline", ""))
    for a in review.get("allocation", []):
        flag = "  ⚠ over-concentrated" if a["sector"] in review["concentration_flags"] else ""
        lines.append(f"{a['sector']}: {a['weight_pct']:.1f}%{flag}")
    if review.get("parked_pct") is not None:                         # FLOOR-1
        lines.append(f"parked in the index (a NIFTY 50 fund): {review['parked_pct']:.1f}%")
    if review.get("cash_pct") is not None:
        lines.append(f"cash: {review['cash_pct']:.1f}%")
    for l in review.get("laggards", []):
        lines.append(f"Laggard: {l['symbol']} {l['pnl_pct']:+.1f}%")
    # Calls the advisor actually made come first, and each says why. The shelf
    # list below is a different claim — research candidates tied to no holding
    # — so it is never interleaved with them.
    for s in review.get("switch_suggestions", []):
        lines.append(f"SWITCH: {s['symbol']} → {s['switch_candidate']}")
        if s.get("reason"):
            lines.append(f"  Why leave {s['symbol']}: {s['reason']}")
        thesis = (s.get("candidate") or {}).get("thesis")
        if thesis:
            lines.append(f"  Why {s['switch_candidate']}: {thesis}")
    for c in review.get("switch_candidates", []):
        lines.append(f"Shelf idea ({c['sector']}): {c['symbol']} "
                     f"conviction {c['conviction']:.2f}")
        if c.get("thesis"):
            lines.append(f"  {c['thesis']}")
    ipos = review.get("ipo_watch", []) or []
    if ipos:
        from core.delivery.brief import _ipo_demand, _ipo_lean, _ipo_window
        # render_weekly_text is called directly from the HTTP route in
        # services/api/routes/delivery_api.py with no per-user wrapper (only
        # run_weekly_review wraps this per user) — a malformed stored date
        # must degrade, not 500. Same guard as both brief renderers.
        try:
            on = date.fromisoformat(review["date"])
        except (TypeError, ValueError):
            on = date.today()
        lines.append("IPO watch (research view, not advice):")
        for w in ipos:
            lean, _reason = _ipo_lean(w)
            window = _ipo_window(w, on)
            demand = _ipo_demand(w) if lean not in ("data pending", "not open yet") else ""
            bits = [b for b in (window, f"Lean: {lean}", demand) if b]
            lines.append(f"  • {w['symbol']} {w.get('company', '')} — " + " · ".join(bits))
    return "\n".join(x for x in lines if x != "").strip()


def run_weekly_review(on: date | None = None) -> dict:
    """Scheduler Job 14 / POST /delivery/run-weekly entry point. Never raises."""
    on = on or date.today()
    users = active_user_ids() or [settings.PORTFOLIO_DEFAULT_USER_ID]
    close_on = _benchmark_close_fn()
    built = queued = 0
    for user_id in users:
        try:
            store = PortfolioStore(user_id=user_id)
            review = build_weekly_review(user_id, on, store=store, close_on=close_on)
            store.save_weekly(review)
            sent = deliver(f"Weekly review — {on}", render_weekly_text(review),
                           url="/#/inbox/weekly", user_id=user_id, kind="weekly")
            queued += bool(sent and sent.get("queued"))
            built += 1
        except Exception as exc:
            logger.warning("[weekly] build failed for %s (non-fatal): %s", user_id, exc)
    return {"status": "completed", "users": built, "users_due": len(users),
            "date": on.isoformat(), **({"queued": queued} if queued else {})}
