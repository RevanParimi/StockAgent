"""
Compass Phase A — BULK-tier narration of advisor verdicts (spec §5).

The engine decides; the LLM only phrases. Output is labelled research/
analysis, never "advice" (spec §2). Any failure falls back to deterministic
text from the trigger codes — narration must never block the pipeline.
"""
from __future__ import annotations

import json
import logging
import time

from core.config import settings
from backend.shared.schemas.portfolio import AdviceRecord
from core.portfolio.advisor import AdvisorSignals
from services.clients.llm_client import (
    JSON_MODE_EXTRA_BODY,
    get_llm_client,
    record_llm_call,
    salvage_truncated_json,
)

logger = logging.getLogger(__name__)

_TRIGGER_TEXT = {
    "bought_on_other_analysis": "it was bought on an analysis of another company, so no case for this stock was ever made",
    "stop_breach": "the position has breached its volatility-scaled stop",
    "thesis_break": "the original thesis is assessed as broken while the forecast points down",
    "case_broken": "the reason to own the stock broke: a material negative company event, an actionable SELL research verdict, or the price at its invalidation level",
    "shock_reforecast": "a shock re-forecast moved against the position",
    "crisis_regime_bearish": "the regime is MACRO_CRISIS with a bearish envelope",
    "trailing_stop_breach": "the position gave back its volatility budget from the peak, so profit is being booked",
    "trim_profit_confidence_decline": "profit is extended while the daily reviews have cut the forecast's confidence since it was issued",
    "trim_profit_reversion_elevated": "profit is extended while the reversion prior is elevated",
    "add_bullish_healthy": "the envelope is bullish, the regime supportive and recent accuracy healthy",
    "switch_candidate_available": "a stronger discovery-shelf idea in an underweight sector is available as a replacement",
}

_NOTE_TEXT = {
    "WAIT_FOR_LTCG": "the position crosses the 12-month LTCG boundary soon, so the trim signal is noted rather than acted on",
    "ALREADY_TRIMMED": "part of the position was already sold on this signal, which has not gone away since, so nothing more is sold on it",
    "EARNINGS_GAP_PROTECTION": "results are due within days — a profit-protection review is flagged",
    "POSITION_LARGE": "this holding is above the position cap of the whole portfolio, so the autopilot will not add to it",
    "SECTOR_CONCENTRATION_HIGH": "this sector's holdings together are above the sector cap of the whole portfolio, so the autopilot will not buy more in it",
    "DATA_GATE": "an add or switch was withheld because the price or the forecast behind it is not verified",
    "REGIME_UNAVAILABLE": "an add was withheld because the market regime of the review day is not known: an input it is read from did not answer",
    "ENVELOPE_AFTER_CLOSE": "an add was withheld because only a forecast made after the review session's close would allow it",
    "FORECAST_BASIS": "the forecast's price path was left out because the company's shares changed after it was made in a way no ratio converts",
    "ADD_NEEDS_BUY": "an add was withheld because the latest analysis does not rate the stock a buy",
    "IDENTITY": "every action is held because the price is not verified as this holding's own: the listing's identity is unresolved, or it changed (a demerger or relisting) since purchase, and the holding needs reconciling",
    "ACTIONS_UNREAD": "no rule was asked today: whether a bonus or a split went ex since the purchase could not be confirmed, so the price may be in other shares than the holding; the next review asks again",
}

_PROMPT = """You are the narration layer of a personal stock-research tool.
Write a 2-3 sentence research note (NOT financial advice — never use the word
"advice") explaining this deterministic verdict on the stock.

Verdict: {verdict} on {symbol} at close ₹{close}
Regime: {regime}
Rule triggers: {triggers}
Annotations: {notes}

Do not mention any specific investor's position, P&L, or stop level.
Respond with JSON: {{"narrative": "<2-3 sentences>"}}"""


def fallback_narrative(rec: AdviceRecord) -> str:
    if "ACTIONS_UNREAD" in rec.notes:
        return f"{rec.verdict} — {_NOTE_TEXT['ACTIONS_UNREAD']}."
    other = getattr(rec, "bought_on_other", "")
    reasons = [other if t == "bought_on_other_analysis" and other
               else _TRIGGER_TEXT.get(t, t) for t in rec.triggers]
    said = {"REGIME_UNAVAILABLE": rec.regime_unavailable,
            "ADD_NEEDS_BUY": getattr(rec, "top_up_wait", "")}
    notes = [f"an add was withheld: {said[n]}" if said.get(n) else _NOTE_TEXT.get(n, n)
             for n in rec.notes]
    parts = [f"{rec.verdict} — " + ("; ".join(reasons) if reasons else "no rule fired, thesis intact")]
    if notes:
        parts.append("Also: " + "; ".join(notes) + ".")
    return " ".join(parts)


def _user_suffix(rec: AdviceRecord) -> str:
    """The position against its stop, and the stop's market-cap bucket
    (FIX-041), e.g. " Your position: -3.2% vs a 8.0% stop (large-cap
    bucket).". A record without a bucket (a test's) leaves it out."""
    bucket = getattr(rec, "stop_bucket", "")
    named = f" ({bucket}-cap bucket)" if bucket else ""
    return f" Your position: {rec.unrealised_pnl_pct:+.1f}% vs a {rec.stop_pct:.1f}% stop{named}."


def narrate(rec: AdviceRecord, signals: AdvisorSignals) -> str:
    """The advice's narrative. FIX-033: a sale of a holding bought on another
    symbol's analysis is told in the fixed words ("EXIT — bought on
    DEEPAKNTR's analysis, not DEEPA's"), never phrased by the model, so the
    ledger row and the screen name both symbols. FIX-075: a holding left alone
    is told in fixed words too, without its loss, which may be false."""
    if "ACTIONS_UNREAD" in rec.notes:
        return fallback_narrative(rec)
    if not settings.ADVISOR_NARRATE or getattr(rec, "bought_on_other", ""):
        return fallback_narrative(rec) + _user_suffix(rec)
    from core.portfolio import narrative_cache
    try:
        key = narrative_cache.context_key(
            rec.symbol, rec.verdict, list(rec.triggers), list(rec.notes),
            signals.regime_label, narrative_cache.ist_today())
        cached = narrative_cache.get(key)
    except Exception as exc:
        logger.warning("[narrator] cache read failed (non-fatal): %s", exc)
        key, cached = None, None
    if cached:
        return cached + _user_suffix(rec)
    started = time.time()
    try:
        client = get_llm_client()
        resp = client.chat.completions.create(
            model=settings.LLM_MODEL_BULK,
            messages=[{"role": "user", "content": _PROMPT.format(
                verdict=rec.verdict, symbol=rec.symbol, close=rec.close,
                regime=signals.regime_label,
                triggers=", ".join(rec.triggers) or "none",
                # FIX-055: this code alone reads like an order to buy.
                notes=", ".join(_NOTE_TEXT[n] if n == "ADD_NEEDS_BUY" else n
                                for n in rec.notes) or "none",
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
        narrative = str(data.get("narrative", "")).strip()
        usage = getattr(resp, "usage", None)
        record_llm_call(
            "portfolio_narrator", settings.LLM_MODEL_BULK,
            getattr(usage, "prompt_tokens", 0), getattr(usage, "completion_tokens", 0),
            int((time.time() - started) * 1000), True,
        )
        if narrative and key:
            try:
                narrative_cache.put(key, narrative)
            except Exception as exc:
                logger.warning("[narrator] cache write failed (non-fatal): %s", exc)
        return (narrative or fallback_narrative(rec)) + _user_suffix(rec)
    except Exception as exc:
        logger.warning("[narrator] narration failed for %s (non-fatal): %s", rec.symbol, exc)
        try:
            record_llm_call(
                "portfolio_narrator", settings.LLM_MODEL_BULK, 0, 0,
                int((time.time() - started) * 1000), False,
            )
        except Exception as rec_exc:   # FIX-068: the story is the fallback either way
            logger.warning("[narrator] failed-call record not written for %s (non-fatal): %s",
                           rec.symbol, type(rec_exc).__name__)
        return fallback_narrative(rec) + _user_suffix(rec)
