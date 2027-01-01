"""
Compass Phase A — BULK-tier narration of advisor verdicts (spec §5).

The engine decides; the LLM only phrases. Output is labelled research/
analysis, never "advice" (spec §2). Any failure falls back to deterministic
text from the trigger codes — narration must never block the pipeline.

FIX-097: the model is given words, never a code: each trigger, note, verdict
and market mood, and for a broken case which of its reasons broke. Given only
`case_broken`, it told a sale on a director's resignation as "a structural
breakdown in its price action" (MOTILALOFS, 16 Dec 2026).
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
    # Which reason broke is added from the evidence (`_reasons`); without it, no more is said.
    "case_broken": "the reason to own the stock broke",
    "shock_reforecast": "a shock re-forecast moved against the position",
    "crisis_regime_bearish": "the whole market is in a severe downturn and the forecast for the stock points down",
    "trailing_stop_breach": "the position gave back its volatility budget from the peak, so profit is being booked",
    "trim_profit_confidence_decline": "profit is extended while the daily reviews have cut the forecast's confidence since it was issued",
    "trim_profit_reversion_elevated": "profit is extended while the reversion prior is elevated",
    "add_bullish_healthy": "the forecast points up, the market's condition allows buying and recent forecasts were mostly right",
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

# What each verdict says to do, for the model.
_VERDICT_TEXT = {
    "EXIT": "sell all of it", "TRIM": "sell part of it", "ADD": "buy more of it",
    "HOLD": "keep it as it is", "SWITCH": "sell all of it and move the money into another stock",
}
# A crisis rule that fired on the mood of an earlier day: the day's own was not read (FIX-024).
_CRISIS_KEPT = ("the market was in a severe downturn when its condition was last known, and the forecast for "
                "the stock points down")
# Notes under which a rule was met and held back, or no rule was asked.
_HELD_BACK = {"IDENTITY", "REGIME_UNAVAILABLE", "ADD_NEEDS_BUY", "ENVELOPE_AFTER_CLOSE", "DATA_GATE"}
# A code that has no words yet: said as unknown, never shown.
_RULE_UNNAMED = "one of the tool's rules was met"
_NOTE_UNNAMED = "a remark with no wording is kept with it"

_PROMPT = """You are the narration layer of a personal stock-research tool.
Write a 2-3 sentence research note (NOT financial advice — never use the word
"advice") explaining this deterministic verdict on the stock.

Stock: {symbol}, at close ₹{close}
Verdict: {verdict}
Market: {market}
Reasons: {reasons}
Remarks: {notes}

The reasons above are the only ones. Do not add, guess or suggest another cause,
such as a price move or results, that they do not name.
Do not mention any specific investor's position, P&L, or stop level.
Respond with JSON: {{"narrative": "<2-3 sentences>"}}"""


def _reasons(rec: AdviceRecord, broken: list[dict] | None = None) -> list[str]:
    """Each rule that fired, in words. `broken`: what broke the case, from the
    day's evidence (`plain_words.case_broken_parts`)."""
    from core.portfolio.plain_words import broken_phrase
    other = getattr(rec, "bought_on_other", "")
    out = []
    for code in rec.triggers:
        text = _TRIGGER_TEXT.get(code, _RULE_UNNAMED)
        if code == "bought_on_other_analysis" and other:
            text = other
        elif code == "crisis_regime_bearish" and rec.regime_unavailable:
            text = _CRISIS_KEPT
        elif code == "case_broken" and broken:
            text += ": " + "; and ".join(broken_phrase(p) for p in broken)
        out.append(text)
    return out


def _no_reason(rec: AdviceRecord, otherwise: str) -> str:
    """What is said when no rule acted: `otherwise`, unless one was met and
    held back or none was asked; the remarks say which."""
    return "no rule acted today" if _HELD_BACK & set(rec.notes) else otherwise


def _notes(rec: AdviceRecord) -> list[str]:
    """Each note in words, with the day's own reason where the record keeps
    one: for the fixed text. The model gets the note's own words (FIX-055)."""
    said = {"REGIME_UNAVAILABLE": rec.regime_unavailable,
            "ADD_NEEDS_BUY": getattr(rec, "top_up_wait", "")}
    return [f"an add was withheld: {said[n]}" if said.get(n)
            else _NOTE_TEXT.get(n, _NOTE_UNNAMED) for n in rec.notes]


def _market(signals: AdvisorSignals) -> str:
    """The market's mood in the brief's words. On a day it was not read, the
    label is an earlier day's (FIX-024), so none is told."""
    if getattr(signals, "regime_unavailable", ""):
        return "not known for this day"
    from core.delivery.brief import regime_word
    return regime_word(signals.regime_label)


def fallback_narrative(rec: AdviceRecord, broken: list[dict] | None = None) -> str:
    if "ACTIONS_UNREAD" in rec.notes:
        return f"{rec.verdict} — {_NOTE_TEXT['ACTIONS_UNREAD']}."
    reasons, notes = _reasons(rec, broken), _notes(rec)
    parts = [f"{rec.verdict} — " + ("; ".join(reasons) if reasons
                                   else _no_reason(rec, "no rule fired, thesis intact"))]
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
    """The advice's narrative; `signals.broken` says what broke the case.
    FIX-033: a sale of a holding bought on another symbol's analysis is told in the fixed words ("EXIT — bought on
    DEEPAKNTR's analysis, not DEEPA's"), never phrased by the model, so the
    ledger row and the screen name both symbols. FIX-075: a holding left alone
    is told in fixed words too, without its loss, which may be false."""
    if "ACTIONS_UNREAD" in rec.notes:
        return fallback_narrative(rec)
    broken = getattr(signals, "broken", None)
    if not settings.ADVISOR_NARRATE or getattr(rec, "bought_on_other", ""):
        return fallback_narrative(rec, broken) + _user_suffix(rec)
    from core.portfolio import narrative_cache
    reasons = "; ".join(_reasons(rec, broken))
    try:
        key = narrative_cache.context_key(
            rec.symbol, rec.verdict, list(rec.triggers), list(rec.notes),
            _market(signals), narrative_cache.ist_today(), told=reasons)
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
                verdict=_VERDICT_TEXT.get(rec.verdict, "no action named"), symbol=rec.symbol,
                close=rec.close, market=_market(signals),
                reasons=reasons or f"none: {_no_reason(rec, 'no selling or buying rule was met')}",
                notes="; ".join(_NOTE_TEXT.get(n, _NOTE_UNNAMED) for n in rec.notes) or "none",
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
        return (narrative or fallback_narrative(rec, broken)) + _user_suffix(rec)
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
        return fallback_narrative(rec, broken) + _user_suffix(rec)
