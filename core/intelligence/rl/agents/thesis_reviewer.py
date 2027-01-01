"""
core/intelligence/rl/agents/thesis_reviewer.py
===============================================
Conditional thesis review after a significant prediction miss.

WHEN IT FIRES (checked in daily_review.py):
  |price_error_pct| > ATR-relative threshold (max(1.5%, 1.5 * atr_pct))
  OR (direction_correct=False AND miss_type in {direction_flip, model_bias})

WHY IT EXISTS:
  After a large miss the system mechanically re-weights and re-forecasts the
  remaining 30 days.  But if the underlying thesis was wrong (e.g. the stock
  was assumed to benefit from stable crude, and crude just spiked 8%), then
  every remaining forecast carries forward a broken assumption.  Re-weighting
  produces a BUY with lower confidence — still BUY, still wrong direction.

  ThesisReviewer asks: which of the original key_assumptions are now
  invalidated?  Is the 30-day thesis still intact, or does the remaining
  forecast need a confidence haircut across the board?

ATR-RELATIVE THRESHOLD:
  A flat 2% threshold was too blunt.  For HDFCBANK (ATR ~0.8%), 2% is a
  2.5-sigma event.  For ADANIGREEN (ATR ~3.5%), 2% is sub-1-sigma noise.
  Threshold = max(settings.RL_ATR_THRESHOLD_FLOOR, settings.RL_ATR_THRESHOLD_MULTIPLIER * atr_pct)
  This ensures volatile stocks need proportionally larger misses to trigger.

WHAT IT DOES NOT DO:
  - It does NOT change the verdict direction (that is the FeedbackAgent's job
    via the regular daily review cycle).
  - It does NOT re-run agents or fetch new data.
  - It only examines the original assumptions against what actually happened.

LLM COST:
  ~250 input tokens, ~80 output tokens.  Fires at most once per ticker per
  significant-miss day — typically 1-3 times per month across all tickers.

AN ANSWER THAT CANNOT BE READ (FIX-099):
  Cut at the cap, empty, not JSON, without a verdict, or a failed call: review()
  returns None, no review. It is never "intact": no confidence cut, no
  thesis_break re-forecast, and nothing on the feedback entry.

CALIBRATION TELEMETRY:
  Each review appends a jsonl record to data/predictions/<sector>/<ticker>/
  thesis_calls.jsonl capturing the multiplier, thesis_intact flag, and the
  price error that triggered the review.  Used for future accuracy analysis.
  A review that could not be read is a record with both as null.
"""

from __future__ import annotations

import json
import logging
import re
import time

from openai import APIError, APITimeoutError, RateLimitError

from core.config import settings
from services.clients.llm_client import JSON_MODE_EXTRA_BODY
from core.schemas.feedback import FeedbackAgentOutput, ThesisReview

logger = logging.getLogger(__name__)

# Backward-compat alias — external code that imports THESIS_REVIEW_THRESHOLD still works.
# Effective threshold is ATR-relative: max(RL_ATR_THRESHOLD_FLOOR, RL_ATR_THRESHOLD_MULTIPLIER * atr_pct)
THESIS_REVIEW_THRESHOLD: float = settings.RL_ATR_THRESHOLD_FLOOR

# Miss types that warrant thesis review even below the price error threshold.
THESIS_REVIEW_MISS_TYPES: frozenset[str] = frozenset({"direction_flip", "model_bias"})

# Room for the answer, in tokens. FIX-099: at 300, 2 to 6 of about 20 answers a
# day were cut and lost. The answer repeats the assumptions it was sent (at most
# three) and adds one or two sentences. Only the tokens written are paid for.
_ANSWER_MAX_TOKENS = 1500

_SYSTEM_PROMPT = """\
You are a quantitative analyst reviewing whether a stock prediction thesis is still valid \
after a significant miss.

You will receive:
- The original key assumptions made when the 30-day forecast was generated
- What actually happened today (the miss analysis)
- Current market context

Your job is to identify which assumptions are NOW invalidated by today's outcome, \
and whether the 30-day forward thesis is still broadly intact.

Return ONLY valid JSON matching this schema:
{
  "assumptions_invalidated": ["<assumption text>", ...],
  "assumptions_still_valid": ["<assumption text>", ...],
  "thesis_intact": true | false,
  "revised_narrative": "<1-2 sentence forward outlook given what just happened>",
  "horizon_confidence_multiplier": <float 0.3 to 1.0>
}

horizon_confidence_multiplier guidance:
  1.00 — thesis intact; minor revision only
  0.85 — one assumption broken but recovery still plausible
  0.70 — core assumption invalidated; high uncertainty for 30-day horizon
  0.50 — thesis is fundamentally wrong; deep uncertainty

Do NOT speculate about future price direction. Only assess assumption validity.
Do NOT output analyst ratings, broker targets, or EPS estimates.
"""


def _format_prompt(
    ticker: str,
    sector: str,
    key_assumptions: list[str],
    fb_output: FeedbackAgentOutput,
    market_context: str,
) -> str:
    assumptions_str = "\n".join(f"  - {a}" for a in key_assumptions) or "  (none recorded)"
    missed_str = "\n".join(f"  - {f}" for f in fb_output.missed_factors) or "  (none)"
    over_str = "\n".join(f"  - {f}" for f in fb_output.over_weighted_factors) or "  (none)"
    return (
        f"TICKER: {ticker} | SECTOR: {sector}\n\n"
        f"ORIGINAL KEY ASSUMPTIONS (when 30-day forecast was generated):\n{assumptions_str}\n\n"
        f"TODAY'S MISS ANALYSIS:\n"
        f"  miss_type: {fb_output.miss_type}\n"
        f"  primary_miss_agent: {fb_output.primary_miss_agent}\n"
        f"  missed_factors (not captured):\n{missed_str}\n"
        f"  over_weighted_factors:\n{over_str}\n\n"
        f"MARKET CONTEXT TODAY (first 400 chars):\n{market_context[:400]}\n\n"
        f"Assess: which original assumptions are invalidated? Is the 30-day thesis intact?"
    )


def _strip_fences(raw: str) -> str:
    """The answer without the markdown code fences some models add despite
    the json_object format."""
    stripped = raw.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*", "", stripped)
        stripped = re.sub(r"\s*```\s*$", "", stripped).strip()
    return stripped


class _Unreadable(ValueError):
    """The answer holds no review. Its message says why, without the model's
    words: each different text would be a new issue in the operations backlog."""


def _read_answer(raw: str | None) -> ThesisReview:
    """The review an answer holds; raises _Unreadable when it holds none."""
    if not isinstance(raw, str) or not raw.strip():
        raise _Unreadable("the answer is empty")
    try:
        data = json.loads(_strip_fences(raw))
    except json.JSONDecodeError as exc:
        raise _Unreadable(f"the answer is not JSON ({exc.msg} at character {exc.pos})") from None
    if not isinstance(data, dict):
        raise _Unreadable("the answer is not a JSON object")
    if data.get("thesis_intact") is None and data.get("horizon_confidence_multiplier") is None:
        raise _Unreadable("the answer gives no verdict")
    try:
        multiplier = float(data.get("horizon_confidence_multiplier", 1.0))
        multiplier = max(0.3, min(1.0, multiplier))
        return ThesisReview(
            assumptions_invalidated=data.get("assumptions_invalidated", [])[:5],
            assumptions_still_valid=data.get("assumptions_still_valid", [])[:5],
            thesis_intact=bool(data.get("thesis_intact", True)),
            revised_narrative=str(data.get("revised_narrative", ""))[:300],
            horizon_confidence_multiplier=round(multiplier, 3),
        )
    except (TypeError, ValueError, KeyError) as exc:
        raise _Unreadable(f"a field has the wrong type ({type(exc).__name__})") from None


def _why_unreadable(raw: str | None) -> str | None:
    """Why `_parse` finds no review in this answer, or None when it finds one
    (SA-035 step B: the answer's class, invalid_output)."""
    try:
        _read_answer(raw)
    except _Unreadable as exc:
        return str(exc)
    return None


class ThesisReviewer:
    """
    Single-call LLM reviewer for post-miss thesis validity.
    Stateless — one instance is fine to reuse across tickers.
    """

    def __init__(self) -> None:
        # AUD-097: single factory — provider/timeout config lives in one place.
        from services.clients.llm_client import get_llm_client
        self._client = get_llm_client()

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def should_review(
        self,
        price_error_pct: float,
        direction_correct: bool,
        miss_type: str,
        ticker: str = "",
        atr_pct: float | None = None,
    ) -> bool:
        """True when a thesis review is warranted for this day's outcome.
        `atr_pct` is the stock's ATR % when the caller has it (the daily
        review, FIX-038); otherwise it is read here."""
        # Structural miss always triggers regardless of size
        if not direction_correct and miss_type in THESIS_REVIEW_MISS_TYPES:
            return True
        # ATR-relative size trigger: volatile stocks need larger misses to trigger
        if atr_pct is None:
            try:
                atr_pct = self._compute_atr_pct(ticker) if ticker else 0.0
            except Exception:
                atr_pct = 0.0
        threshold = max(settings.RL_ATR_THRESHOLD_FLOOR, settings.RL_ATR_THRESHOLD_MULTIPLIER * atr_pct)
        return abs(price_error_pct) > threshold

    def _compute_atr_pct(self, ticker: str = "") -> float:
        """14-day ATR as % of price. Returns 0.0 on failure (caller uses floor).
        FIX-038: from the one price-history fetcher; its old module
        (core.data.fetchers.price) was removed on 17 May, and the import
        failed silently, so every review's trigger was the 1.5% floor."""
        try:
            from core.intelligence.algorithms.indicators.fetcher import get_price_history
            from core.intelligence.rl.algorithms.price_interpolator import compute_atr_pct
            ohlcv = get_price_history(ticker, years=1)
            return compute_atr_pct(ohlcv)
        except Exception as exc:
            logger.warning("[thesis_reviewer] %s: ATR unread, the review trigger is the "
                           "floor: %s", ticker, exc)
            return 0.0

    def review(
        self,
        ticker: str,
        sector: str,
        key_assumptions: list[str],
        fb_output: FeedbackAgentOutput,
        market_context: str,
        price_error_pct: float = 0.0,
        base_dir: str | None = None,
    ) -> ThesisReview | None:
        """
        Run the thesis review LLM call.

        `base_dir` is the review's store root for the thesis_calls.jsonl
        telemetry line; None keeps the live data/predictions. B-132 (FIX-052):
        a paper review passes the paper root.

        Returns a ThesisReview on success.
        On any LLM/parse failure, returns None: no review (FIX-099). Never
        raises, so the daily review is never blocked.
        """
        result: ThesisReview | None = None
        try:
            user_prompt = _format_prompt(ticker, sector, key_assumptions, fb_output, market_context)
            result = self._parse(self._call_llm(user_prompt), key_assumptions)
        except Exception as exc:
            logger.warning(
                "[ThesisReviewer] Failed for %s (%s): recorded as no review: %s",
                ticker, sector, exc,
            )
        self._log_review(result, ticker, sector, price_error_pct, base_dir)
        return result

    @staticmethod
    def _log_review(result: ThesisReview | None, ticker: str, sector: str,
                    price_error_pct: float, base_dir: str | None) -> None:
        """Calibration telemetry: one line a review, nulls when it was not read."""
        try:
            from datetime import date
            from pathlib import Path
            folder = Path(base_dir or "data/predictions") / sector / ticker
            folder.mkdir(parents=True, exist_ok=True)
            entry = json.dumps({
                "date": str(date.today()),
                "ticker": ticker,
                "multiplier": result.horizon_confidence_multiplier if result else None,
                "thesis_intact": result.thesis_intact if result else None,
                "price_error_at_trigger": round(abs(price_error_pct), 2),
            })
            with open(folder / "thesis_calls.jsonl", "a", encoding="utf-8") as fh:
                fh.write(entry + "\n")
        except Exception as exc:
            logger.debug("[ThesisReviewer] telemetry line not written: %s", exc)

    # ------------------------------------------------------------------
    # LLM call
    # ------------------------------------------------------------------

    def _call_llm(self, user_prompt: str) -> str:
        from services.data.stores.log_store import because, retry_of
        delay = settings.RETRY_DELAY_SECONDS
        last_err: Exception | None = None

        for attempt in range(1, settings.MAX_RETRIES + 1):
            try:
                from services.clients.llm_client import record_llm_call
                from services.clients.llm_failures import INVALID_OUTPUT, note_invalid_output
                t0 = time.time()
                try:
                    with because(retry_of(last_err)):
                        resp = self._client.chat.completions.create(
                            model=settings.LLM_MODEL_REASONING,
                            temperature=0.1,        # low temp — we want deterministic validity assessment
                            max_tokens=_ANSWER_MAX_TOKENS,
                            messages=[
                                {"role": "system", "content": _SYSTEM_PROMPT},
                                {"role": "user",   "content": user_prompt},
                            ],
                            response_format={"type": "json_object"},
                            extra_body=JSON_MODE_EXTRA_BODY,
                        )
                except Exception:
                    record_llm_call("thesis_reviewer", settings.LLM_MODEL_REASONING, 0, 0,
                                    int((time.time() - t0) * 1000), False)
                    raise
                usage = getattr(resp, "usage", None)
                tokens_in = getattr(usage, "prompt_tokens", 0) or 0
                tokens_out = getattr(usage, "completion_tokens", 0) or 0
                try:
                    content = resp.choices[0].message.content or ""
                except (TypeError, IndexError, AttributeError):
                    # An answer with no choices (OpenRouter's error in a 200
                    # body): a failed call, of the class the observer saw.
                    record_llm_call("thesis_reviewer", settings.LLM_MODEL_REASONING,
                                    tokens_in, tokens_out, int((time.time() - t0) * 1000),
                                    False)
                    raise
                # SA-035 step B: an answer _parse cannot read (in September a
                # JSON cut off mid-string) is a failed call of class
                # invalid_output, not a success skipped in silence.
                unreadable = _why_unreadable(content)
                if unreadable:
                    finish = getattr(resp.choices[0], "finish_reason", None)
                    note_invalid_output("thesis_reviewer", settings.LLM_MODEL_REASONING,
                                        f"{unreadable} (finish_reason={finish})")
                record_llm_call("thesis_reviewer", settings.LLM_MODEL_REASONING,
                                tokens_in, tokens_out,
                                int((time.time() - t0) * 1000), not unreadable,
                                error_class=INVALID_OUTPUT if unreadable else None)
                return content
            except RateLimitError as e:
                logger.warning("[ThesisReviewer] Rate limit (attempt %d)", attempt)
                last_err = e
                time.sleep(delay); delay *= 2
            except APITimeoutError as e:
                logger.warning("[ThesisReviewer] Timeout (attempt %d)", attempt)
                last_err = e
                time.sleep(delay)
            except APIError as e:
                logger.error("[ThesisReviewer] API error: %s", e)
                last_err = e; break

        raise RuntimeError(f"[ThesisReviewer] LLM failed after retries: {last_err}")

    # ------------------------------------------------------------------
    # Parse
    # ------------------------------------------------------------------

    def _parse(self, raw: str, original_assumptions: list[str]) -> ThesisReview | None:
        try:
            return _read_answer(raw)
        except _Unreadable as exc:
            logger.warning("[ThesisReviewer] Answer not read, recorded as no review: %s; "
                           "%d characters", exc, len(raw or ""))
            return None
