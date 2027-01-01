"""
Compass Phase A — Position Advisor v1 (spec §5).

Pure-Python decision engine over signals the RL foundation already computes.
The LLM only narrates (narrator.py) — it never decides.

Verdict precedence (explicit, non-negotiable): EXIT > TRIM > ADD > HOLD.
Tax-deferral may soften a TRIM into WAIT_FOR_LTCG; it must NEVER suppress or
delay an EXIT — capital protection outranks tax optimisation, always.

SA-003 data gate: ADD and a SWITCH's buy leg add risk, so they need a close
dated the review session and a forecast issued on actionable data. `decide`
takes the blocks explicitly (`add_blocks`, `blocked_candidates`); the
pipeline decides whether to pass them (enforce) or only record them (record).
EXIT and TRIM are never blocked: missing data must not trap a position.

PR-009 exit rule: `decide(exit_rule="legacy")` sells on `thesis_break` (a
price-path miss judged "not intact" with a falling path); `exit_rule="evidence"`
sells on `case_broken` instead (`case_broken_reasons`: a material negative
NSE filing or rule-typed disclosure, a recent actionable SELL run after the
buy, or the invalidation price), and only after ADVISOR_MIN_HOLD_SESSIONS.
Every other rule, the stops included, is the same code under both. The
pipeline picks the acting rule (core/portfolio/exit_shadow.py).

FIX-033: a holding bought on an analysis of another symbol
(`AdvisorSignals.bought_on_other`, from `analysed_elsewhere` over the ledger)
is EXITed at the next review under either rule, whatever the stop or the
forecast says (trigger bought_on_other_analysis). On 17 Nov the autopilot
bought DEEPA on Deepak Nitrite's analysis.

FIX-073: a TRIM's triggers are states, not events (a verdict streak keeps the
reversion prior up for weeks), so a position is trimmed once: while
`Holding.trimmed_on` is set a TRIM becomes HOLD with the note ALREADY_TRIMMED,
until a review finds the rule has no reason to fire (`AdviceRecord.trim_rule`
"clear"; the autopilot then unsets it). "Confidence fell" compares the forecast
rows still ahead with the same rows as issued (`issued_confidence`).
"""
from __future__ import annotations

import hashlib
import logging
from datetime import date, datetime, timedelta

from pydantic import BaseModel, Field

from core.config import settings
from core.intelligence.rl.algorithms.forecast_basis import rows_on
from backend.shared.pipeline import decision_gate as dg
from backend.shared.schemas.portfolio import AdviceRecord, Holding, Portfolio
from core.portfolio import sizing
from services.data.verdict_store import VerdictStore  # plane boundary (Atlas C2)
from services.data.fetchers.corporate_events import next_results_event

logger = logging.getLogger(__name__)

_BUCKET_TIGHTEN = {"small": "mid", "mid": "large", "large": "large"}


class AdvisorSignals(BaseModel):
    """Deterministic inputs for one holding on one review date (spec §5.1)."""
    symbol: str
    sector: str
    close: float
    atr_stop_pct: float                    # volatility-scaled stop, already clamped
    # FIX-041: the bucket the stop is clamped to (large, mid or small, after a
    # conservative profile's notch) and why: the free-float market cap read
    # for the review, or why none was ("" = not given, as in a test).
    stop_bucket: str = ""
    stop_bucket_basis: str = ""
    unrealised_pnl_pct: float              # vs adj_avg_price, dividend-inclusive
    holding_age_days: int
    regime_label: str = "NORMAL"
    # FIX-024: why regime_label is not established for its review day, as the
    # deployment record says it ("market regime unavailable for 2026-10-30:
    # India VIX did not answer"); "" when it is. Holds ADD in either gate mode.
    regime_unavailable: str = ""
    thesis_intact: bool | None = None      # latest ThesisReview written before the close (FIX-031), None = none
    # FIX-015: the trigger KEY (ReforecastEvent.trigger: "external_shock",
    # "preopen_shock", "thesis_break", "regime_flip", "manual") of the latest
    # re-forecast as the envelope stood at the close, when that re-forecast is
    # recent (`recent_reforecast_trigger`); "" otherwise. Never the event's
    # `reason`, which is a sentence for people.
    reforecast_reason: str = ""
    envelope_direction: str = "FLAT"       # UP | DOWN | FLAT remaining-forecast drift
    # FIX-078: why the path's prices cannot be put into the review day's shares
    # (a demerger since, a split that cannot be read); "" = they are. The
    # direction is then FLAT: nothing is bought or sold on the path.
    forecast_basis_gap: str = ""
    # FIX-027: set when a re-forecast was made after the review session's close.
    # `envelope_direction` then reads the envelope as it stood at that close (the
    # archive made before the first such re-forecast), and the later path's drift
    # is kept here only so an ADD it alone would allow is named, never taken.
    envelope_after_close: str = ""
    envelope_late_direction: str = ""
    # FIX-073: mean confidence of the remaining rows at the close, less the same
    # rows' as issued: -0.06 = the daily reviews cut them by 0.06 on average.
    confidence_trend: float = 0.0
    reversion_prior: float = 0.0
    direction_accuracy_7d: float | None = None
    # SA-050: shares of total equity (holdings at market plus cash), the
    # denominator every cap uses (core/portfolio/sizing.py)
    position_weight_pct: float = 0.0
    sector_weight_pct: float = 0.0
    earnings_in_days: int | None = None    # trading-day distance to next results event
    confidence: float = 0.5                # mean remaining envelope confidence
    # FIX-074: the holding's own analysis score, the figure an idea's conviction
    # is, from its latest usable analysis before the close
    # (exit_shadow.holding_score). None = none read. `confidence` is not it: a
    # forecast is issued less sure of later days and the daily reviews cut it.
    analysis_score: float | None = None
    peak_close_since_entry: float | None = None   # max close since buy_date (trailing stop)
    # SA-003: is `close` the review session's own bar? (the pipeline sets these
    # from pricing.session_close; a carried-forward close is not fresh)
    price_fresh: bool = True
    price_bar_date: str = ""
    # SA-003: gate of the forecast rows the envelope signals came from —
    # abstain if any came from an abstained analysis, UNKNOWN ("") if any was
    # issued before the gate existed, NO_FORECAST when no row was read.
    forecast_gate: str = "none"
    forecast_run_ids: list[str] = Field(default_factory=list)
    # SA-008: why `close` cannot be judged against this holding's cost basis
    # ("" = it can): the symbol's identity is unresolved, or its price basis
    # changed (a demerger, a relisting) since the basis the cost was booked on.
    identity_issue: str = ""
    # FIX-033: "bought on DEEPAKNTR's analysis, not DEEPA's" when a BUY of the
    # open position names another symbol's analysis (`analysed_elsewhere`);
    # "" otherwise. Fires the bought_on_other_analysis EXIT.
    bought_on_other: str = ""
    # FIX-075: why it is not known whether a bonus or a split went ex since the
    # buy (`corp_actions.positions_unread`), so neither the loss nor the number
    # of shares can be trusted; "" when it is known. Holds every verdict.
    actions_unread: str = ""
    # FIX-055: why the newest analysis before the close does not rate this
    # holding a BUY by its band and by its own model (candidates.top_up_wait);
    # "" when it does. An ADD needs "". The default holds: signals nobody
    # read an analysis for top nothing up.
    top_up_wait: str = "no analysis was read for this holding"
    # FIX-073: the earlier review day whose TRIM already sold part of this
    # holding for a reason that has not gone away since; "" otherwise.
    trimmed_on: str = ""
    # FIX-097: what broke the case (plain_words.case_broken_parts), set after the
    # decision when `case_broken` fired. For the narration alone: no rule reads it.
    broken: list[dict] = Field(default_factory=list)


class ExitEvidence(BaseModel):
    """What the evidence exit rule reads for one holding on one review day
    (PR-009). `core/portfolio/exit_shadow.exit_evidence` assembles it and keeps
    only what was published for this symbol on or before the review day."""
    sessions_held: int | None = None       # exchange sessions after the buy, up to the review day
    # High-materiality negative company events published in the last
    # CASE_EVENT_SESSIONS sessions, or since the buy while the holding is new
    # (FIX-082, exit_shadow.recent_negative_events), from a source in
    # CASE_EVENT_SOURCES; an announcement only when its own words name a thing
    # to sell on, and once for each (FIX-092, exit_shadow.what_sells):
    # {"id", "published_at", "category", "what", "source"}.
    negative_events: list[dict] = Field(default_factory=list)
    # Every other one (news, any other announcement): watched, never a sale.
    watch_events: list[dict] = Field(default_factory=list)
    # The latest actionable analysis run on a later IST day than the buy and
    # within RESEARCH_VERDICT_SESSIONS sessions up to the review day.
    research_verdict: str = ""
    research_run_at: str = ""              # its run time, naive UTC as the score history keeps it
    # In the review day's price basis, the close's; 0.0 = none known, or a
    # level whose basis could not be established (the gap names why).
    invalidation_level: float = 0.0
    invalidation_level_at_dive: float = 0.0   # the shelf idea's level, in its deep dive's rupees
    invalidation_source: str = ""          # which shelf idea, and any bonus or split applied to it
    gaps: list[str] = Field(default_factory=list)   # a source that could not be read
    # PR-005: the holding's investment case version read (0 = none), and its
    # challenged pillars ({"claim", "by", "sources"}): recorded, never a sale.
    case_version: int = 0
    challenged_pillars: list[dict] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Stops (spec §5.2 — volatility-scaled, never a flat %)
# ---------------------------------------------------------------------------

def atr_pct(ohlcv_df, period: int) -> float:
    """ATR(period) as % of last close. 0.0 on failure (callers fall back to
    the bucket floor via compute_stop_pct's clamp)."""
    try:
        import pandas as pd
        if ohlcv_df is None or len(ohlcv_df) == 0:
            return 0.0
        # FIX-038: complete sessions only. Yahoo sends the newest session as a
        # row without prices for hours (all 12 held symbols read at 06:33 IST
        # on 1 Dec), and a last close of NaN made every ATR 0.
        ohlcv_df = ohlcv_df.dropna(subset=["High", "Low", "Close"])
        if len(ohlcv_df) < period + 1:
            logger.warning("[advisor] ATR(%d) needs %d complete sessions, the history has %d; "
                           "the stop is the bucket's floor", period, period + 1, len(ohlcv_df))
            return 0.0
        high, low, close = ohlcv_df["High"], ohlcv_df["Low"], ohlcv_df["Close"]
        prev_close = close.shift(1)
        tr = pd.concat(
            [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
        ).max(axis=1)
        atr = tr.rolling(period).mean().iloc[-1]
        last = float(close.iloc[-1])
        return round(float(atr) / last * 100, 4) if last > 0 else 0.0
    except Exception as exc:
        # FIX-038: a WARNING, so it reaches app_logs (at DEBUG every stop was
        # the floor for five months and nothing said so).
        logger.warning("[advisor] ATR computation failed, the stop is the bucket's floor: %s",
                       exc)
        return 0.0


# A corporate action after which the closes before its ex-date are in another
# price basis (the holding's own applied kinds; NSE's list is read as well).
_BASIS_KINDS = ("bonus", "split", "demerger", "relisting")


def trail_window_start(holding: Holding, record=None,
                       review_date: date | None = None) -> date:
    """FIX-038: the first session the trailing stop's peak is read from.

    The buy day, or the ex-date of the latest bonus, split or other change of
    price basis after it, on or before `review_date`: in the holding's
    applied actions, or on NSE's list `record` (an `ActionRecord`: its
    ratios, the share-count rows it could not read, and the changes no ratio
    converts). Yahoo restates a split some days late, and the holding's cost
    is in the new rupees from the ex-date, so a peak from before it could be
    in the old rupees and fire the stop at once. Example: bought at ₹100, a
    peak of ₹140, a 1:1 bonus ex 10 Nov; Yahoo has not yet halved the old
    closes, the cost reads ₹50 and the close ₹68: read from 10 Nov, the peak
    is a new-rupee close and the stop does not fire. The peak before the
    ex-date is given up: the stop re-arms on the new closes."""
    buy = date.fromisoformat(str(holding.buy_date)[:10])
    last = (review_date or date.today()).isoformat()
    days = [a.ex_date for a in holding.applied_actions if a.kind in _BASIS_KINDS]
    if record is not None:
        days += [a.ex_date for a in getattr(record, "actions", ())
                 if a.kind in ("bonus", "split")]
        days += list(getattr(record, "unparsed", ()))
        days += [ex for ex, _ in getattr(record, "basis_changes", ())]
    after = [d for d in (str(x)[:10] for x in days) if buy.isoformat() < d <= last]
    return date.fromisoformat(max(after)) if after else buy


def peak_close_since(ohlcv_df, buy_date: date) -> float | None:
    """Highest close on/after buy_date from the already-fetched OHLCV frame.
    None (rule inactive) when the frame is missing or has no in-window rows —
    conservative, like every other non-fatal signal read. The pipeline passes
    `trail_window_start`, not the buy day itself (FIX-038)."""
    try:
        if ohlcv_df is None or len(ohlcv_df) == 0:
            return None
        closes = [float(c) for d, c in zip(ohlcv_df.index, ohlcv_df["Close"])
                  if d.date() >= buy_date and c == c]
        return round(max(closes), 4) if closes else None
    except Exception as exc:
        logger.warning("[advisor] peak close unread, the trailing stop is off for the day: %s",
                       exc)
        return None


def resolve_cap_bucket(float_mcap_cr: float | None) -> str:
    """large/mid/small from the free-float market cap in ₹ crore
    (`advisor.large_cap_floor_cr`, `advisor.mid_cap_floor_cr`); unknown
    (None, zero, negative or not a number) -> mid. FIX-041: in crore, as the
    thresholds and `float_mcap_read` are (it took rupees before, and no
    caller passed any)."""
    if float_mcap_cr is None or not float_mcap_cr > 0:
        return "mid"
    if float_mcap_cr >= settings.ADVISOR_LARGE_CAP_FLOOR_CR:
        return "large"
    if float_mcap_cr >= settings.ADVISOR_MID_CAP_FLOOR_CR:
        return "mid"
    return "small"


def stop_bucket(cap_bucket: str, risk_profile: str) -> str:
    """The bucket whose floor and cap clamp the stop: `cap_bucket` (an
    unknown name reads mid), one notch tighter for a conservative profile."""
    bucket = cap_bucket if cap_bucket in settings.ADVISOR_STOP_BUCKETS else "mid"
    return _BUCKET_TIGHTEN[bucket] if risk_profile == "conservative" else bucket


def compute_stop_pct(atr_pct_value: float, cap_bucket: str, risk_profile: str) -> float:
    """clamp(stop_atr_mult × ATR%, bucket floor, bucket cap); conservative
    profiles tighten one bucket notch (`stop_bucket`)."""
    floor, cap = settings.ADVISOR_STOP_BUCKETS[stop_bucket(cap_bucket, risk_profile)]
    raw = settings.ADVISOR_STOP_ATR_MULT * atr_pct_value
    return round(min(max(raw, floor), cap), 2)


def stop_bucket_basis(symbol: str, float_mcap_cr: float | None, gap: str,
                      risk_profile: str) -> tuple[str, str]:
    """FIX-041: (the bucket the stop is clamped to, why), for the advice
    record. A market cap that could not be read is the mid bucket, with the
    reason (`gap`) and a WARNING. Examples: ₹2,00,000 crore -> ("large",
    "free-float ₹200,000 crore: large (8-12%)"); unread -> ("mid", "market cap
    unread (Yahoo gave no free-float share count): mid (12-18%)")."""
    cap = resolve_cap_bucket(float_mcap_cr)
    used = stop_bucket(cap, risk_profile)
    floor, top = settings.ADVISOR_STOP_BUCKETS[used]
    if float_mcap_cr is None or not float_mcap_cr > 0:
        why = gap or "not read"
        logger.warning("[advisor] %s: free-float market cap unread (%s); its stop uses the "
                       "%s bucket", symbol, why, used)
        basis = f"market cap unread ({why})"
    else:
        basis = f"free-float ₹{float_mcap_cr:,.0f} crore"
    tighter = f", one notch tighter than {cap} for a conservative profile" if used != cap else ""
    return used, f"{basis}: {used} ({floor:g}-{top:g}%){tighter}"


# ---------------------------------------------------------------------------
# Signal assembly from existing RL artifacts
# ---------------------------------------------------------------------------

class LateReforecast(BaseModel):
    """FIX-027: what the advisor found when a re-forecast was made after the
    review session's close: `why` for the record, and the envelope as it is
    now (`current`), whose path the decision may not act on."""
    model_config = {"arbitrary_types_allowed": True}
    why: str
    current: object


def reforecasts_after_close(env, review_date: date) -> list:
    """The envelope's re-forecasts made at or after session `review_date`'s
    close (15:30 IST, the close itself included, as `close_before_decision`
    has it), in order. One with no time (stored before FIX-027) counts as made
    before it; one whose time cannot be read counts as after, as it cannot be
    shown to be before."""
    from core.intelligence.rl.nse_calendar import IST, session_close_at
    closed = session_close_at(review_date)
    late = []
    for ev in env.reforecast_history:
        if not getattr(ev, "at", ""):
            continue
        try:
            at = datetime.fromisoformat(ev.at)
            if at.tzinfo is None:
                at = at.replace(tzinfo=IST)
        except ValueError:
            late.append(ev)
            continue
        if at >= closed:
            late.append(ev)
    return late


def envelope_at_close(env, review_date: date, store: VerdictStore):
    """(envelope, late): the envelope a decision at `review_date`'s close may
    read. With no re-forecast after that close: the envelope itself and None.
    With one: the archive made before the first such re-forecast (the
    envelope as it stood), with a `LateReforecast` naming it; when that
    archive cannot be read the envelope is None, so no path is read at all
    (direction FLAT: an ADD does not fire, and a sale needs its other triggers).
    Example: Monday's close; Tuesday 16:45 the review of Monday re-forecast
    from a rise. Monday's decision reads the path archived at 16:45, not the
    new one. An envelope re-forecast last week is read as it is."""
    late = reforecasts_after_close(env, review_date)
    if not late:
        return env, None
    first = late[0]
    when = first.at or first.date
    # FIX-015 (FIX-027's review, L1): the trigger key and the time, not the
    # event's reason sentence.
    what = f"{first.trigger} " if first.trigger else ""
    why = (f"the {what}re-forecast of {when} is after the close of "
           f"{review_date.isoformat()}")
    archived = store.load_archived_envelope(first.archived_file) if first.archived_file else None
    if archived is None:
        why += " and the envelope before it is not available"
    return archived, LateReforecast(why=why, current=env)


# FIX-015: the re-forecast triggers that count for the EXIT trigger
# `shock_reforecast`: a market or company event the forecast could not have
# known (the daily review's miss classified external_shock, the pre-open
# check's overnight shock). `thesis_break` is not one: it is the price-path
# rule's own path, and counting it would bring the thesis-review exit back
# into the evidence rule (PR-009). `regime_flip` has its own exit
# (crisis_regime_bearish) and `manual` is an operator's.
SHOCK_TRIGGERS = frozenset({"external_shock", "preopen_shock"})
# A re-forecast counts at the first this-many session closes after it was made.
SHOCK_REFORECAST_CLOSES = 2


def recent_reforecast_trigger(env, review_date: date) -> str:
    """FIX-015: the trigger key of `env`'s latest re-forecast when it was made
    at or after the close of the session SHOCK_REFORECAST_CLOSES sessions
    before `review_date`; "" otherwise. `env` is the envelope as it stood at
    `review_date`'s close (`envelope_at_close`), so a re-forecast made at or
    after that close is not in it: together, a re-forecast counts at the first
    two closes after it was made, whatever day the decision runs.

    The time is the re-forecast's own (`ReforecastEvent.at`), not its `date`:
    the daily review that ran on Tuesday evening dates its re-forecast Monday
    (the session it reviewed), and the first close after it is Wednesday's, so
    a window on the date would never reach it. An event with no time (stored
    before FIX-027) or one that cannot be read is not shown to be recent.

    Example: the review of Monday re-forecasts on an external shock at Tuesday
    16:45. Monday's and Tuesday's decisions do not read it (after their
    closes); Wednesday's and Thursday's read "external_shock"; Friday's reads
    "". A pre-open shock at Tuesday 08:45 counts at Tuesday's and Wednesday's."""
    from core.intelligence.rl.nse_calendar import session_close_at, trading_days_ago
    if env is None or not env.reforecast_history:
        return ""
    latest = env.reforecast_history[-1]
    at = _ist_at(latest.at) if getattr(latest, "at", "") else None
    if at is None:
        return ""
    since = session_close_at(trading_days_ago(review_date, SHOCK_REFORECAST_CLOSES))
    return (latest.trigger or "") if at >= since else ""


def _ist_at(stamp) -> datetime | None:
    """An ISO time in IST (a naive one is IST); None when it cannot be read."""
    from core.intelligence.rl.nse_calendar import IST
    try:
        at = datetime.fromisoformat(str(stamp))
    except ValueError:
        return None
    return at.replace(tzinfo=IST) if at.tzinfo is None else at


def written_before(entry, closed: datetime) -> bool:
    """FIX-031: whether feedback `entry` was written before `closed`, a
    session's 15:30 IST close. The review of a session runs after its close
    (it grades it), so an entry dated on or after the close's own day counts
    as after it, stamped or not. An entry dated earlier with no `written_at`
    (written before the field existed) counts as before, as a re-forecast
    without a time does; a time that cannot be read counts as after.
    Example: the entry for Monday, written Tuesday 16:30, is read by the
    decision at Wednesday's close, not Monday's or Tuesday's."""
    if str(entry.date)[:10] >= closed.date().isoformat():
        return False
    stamp = getattr(entry, "written_at", "") or ""
    if not stamp:
        return True
    at = _ist_at(stamp)
    return at is not None and at < closed


def confidence_at(row, closed: datetime) -> float:
    """FIX-031: forecast `row`'s confidence as it stood at `closed`: every
    daily-review revision made at or after it is undone, newest first (one
    whose time cannot be read counts as after). A row with no recorded
    revision reads as stored. Example: 0.70 issued, 0.66 from Monday 16:30's
    review, 0.50 from Tuesday 16:30's: 0.66 at Tuesday's close, 0.70 at
    Monday's."""
    value = row.confidence
    for rev in reversed(getattr(row, "confidence_revisions", None) or []):
        at = _ist_at(rev.at)
        if at is not None and at < closed:
            break
        value = rev.before
    return value


def issued_confidence(row) -> float:
    """FIX-073: forecast `row`'s confidence as its forecast issued it: before
    the first recorded daily-review revision, else as stored. Every forecast is
    issued less sure of later days than of earlier ones, so a fall is read
    row by row against this, never from one day to a later one."""
    revisions = getattr(row, "confidence_revisions", None) or []
    return revisions[0].before if revisions else row.confidence


def _drift_direction(env, review_date: date, close: float, record=None,
                     applied=()) -> tuple[str, str]:
    """(UP | DOWN | FLAT, ""): the drift of `env`'s last remaining row from
    `close`; ("", "") when no row remains. FIX-078: the row is first put into
    the shares of the review day, with the bonuses and splits NSE lists
    (`record`) and the holding applied (`applied`): a path ending at ₹980 is
    ₹490 after a 1:1 bonus. ("", why) when no ratio does it. Called inside
    build_signals' envelope read, whose handler covers it."""
    remaining = [f for f in env.daily_forecasts if f.date >= review_date.isoformat()]
    if not remaining or not close:
        return "", ""
    last = remaining[-1].date
    priced, gaps = rows_on(env, review_date, record, applied)
    if last in gaps:
        return "", gaps[last]
    drift_pct = (priced.get_forecast(last).predicted_close - close) / close * 100
    band = settings.ADVISOR_ENVELOPE_FLAT_BAND_PCT
    return ("UP" if drift_pct > band else "DOWN" if drift_pct < -band else "FLAT"), ""

def build_signals(
    holding: Holding,
    portfolio: Portfolio,
    review_date: date,
    store: VerdictStore,
    calendar: dict,
    close: float,
    ohlcv_df=None,
    float_mcap_cr: float | None = None,
    marks: dict[str, float] | None = None,
    corp_record=None,
    mcap_gap: str = "",
) -> AdvisorSignals:
    """Assemble the advisor's inputs from PredictionStore artifacts + the
    events calendar. Every sub-read is non-fatal — missing artifacts leave
    conservative defaults in place.

    `marks` are the review's closes for every holding; the weights are shares
    of total equity at those marks (a holding without one at its cost).
    `corp_record` is NSE's list for the holding from the day's sync (FIX-038:
    the trailing stop's peak is read from after any change of price basis;
    FIX-078: the forecast's path is read in the review day's shares).
    `float_mcap_cr` is the holding's free-float market cap in ₹ crore, read
    once a review (FIX-041); None is the mid bucket, `mcap_gap` saying why."""
    bucket, basis = stop_bucket_basis(holding.symbol, float_mcap_cr, mcap_gap,
                                      portfolio.risk_profile)
    sig = AdvisorSignals(
        symbol=holding.symbol,
        sector=holding.sector,
        close=close,
        atr_stop_pct=compute_stop_pct(
            atr_pct(ohlcv_df, settings.ADVISOR_ATR_PERIOD),
            resolve_cap_bucket(float_mcap_cr),
            portfolio.risk_profile,
        ),
        stop_bucket=bucket,
        stop_bucket_basis=basis,
        unrealised_pnl_pct=holding.unrealised_pnl_pct(close),
        holding_age_days=holding.age_days(review_date),
        # A re-run of the TRIM's own day, or of an earlier one, says what that
        # day said.
        trimmed_on=(holding.trimmed_on
                    if holding.trimmed_on < review_date.isoformat() else ""),
    )
    sig.peak_close_since_entry = peak_close_since(
        ohlcv_df, trail_window_start(holding, corp_record, review_date))
    # SA-050: position and sector weight against total equity
    try:
        # unrounded, so the notes compare exactly what the caps compare
        w = sizing.weights(portfolio, {**(marks or {}), holding.symbol: close})
        sig.position_weight_pct = w.position_pct.get(holding.symbol, 0.0)
        sig.sector_weight_pct = w.sector_pct.get(holding.sector, 0.0)
    except Exception as exc:
        # FIX-068: the weights stay at their defaults, as before; the caps read them
        logger.warning("[advisor] position and sector weights unread for %s (%s); "
                       "left at their defaults", holding.symbol, type(exc).__name__)
    # Everything below is read as it stood at the review session's close
    # (FIX-027 the path, FIX-031 the confidences and the thesis).
    from core.intelligence.rl.nse_calendar import session_close_at
    closed = session_close_at(review_date)
    # Envelope state
    try:
        env = store.load_envelope(store.cycle_id_for(review_date))
        if env:
            env, late = envelope_at_close(env, review_date, store)
            if late is not None:
                sig.envelope_after_close = late.why
                sig.envelope_late_direction = _drift_direction(
                    late.current, review_date, close, corp_record,
                    holding.applied_actions)[0]
        if env and env.daily_forecasts:
            remaining = [f for f in env.daily_forecasts if f.date >= review_date.isoformat()]
            if remaining:
                direction, sig.forecast_basis_gap = _drift_direction(
                    env, review_date, close, corp_record, holding.applied_actions)
                sig.envelope_direction = direction or "FLAT"
                if sig.forecast_basis_gap:
                    logger.warning("[advisor] %s: the forecast's direction is not read: %s",
                                   holding.symbol, sig.forecast_basis_gap)
                confs = [confidence_at(f, closed) for f in remaining]
                sig.confidence_trend = round(
                    sum(c - issued_confidence(f) for c, f in zip(confs, remaining))
                    / len(confs), 4)
                sig.confidence = round(sum(confs) / len(confs), 4)
                sig.forecast_gate = forecast_rows_gate([f.data_gate for f in remaining])
                sig.forecast_run_ids = sorted({f.source_run_id for f in remaining
                                               if f.source_run_id})
            sig.reversion_prior = env.conviction_streak.reversion_prior
            sig.reforecast_reason = recent_reforecast_trigger(env, review_date)   # FIX-015
    except Exception as exc:
        logger.warning("[advisor] envelope read failed for %s (non-fatal): %s",
                       holding.symbol, exc)
    # Feedback log: regime, thesis, direction accuracy
    try:
        log = store.load_feedback_log(store.cycle_id_for(review_date))
        entries = log.entries if log else []
        if entries:
            sig.regime_label = entries[-1].regime_label
            if entries[-1].regime_unavailable:
                sig.regime_unavailable = (f"market regime unavailable for {entries[-1].date}: "
                                          f"{entries[-1].regime_unavailable}")
            last7 = entries[-7:]
            sig.direction_accuracy_7d = round(
                sum(1 for e in last7 if e.direction_correct) / len(last7), 4
            )
            # FIX-031: the latest thesis review written before the close; the
            # review of this session ran after it, on news up to its run.
            for e in reversed(entries):
                if e.thesis_review is not None and written_before(e, closed):
                    sig.thesis_intact = e.thesis_review.thesis_intact
                    break
        # FIX-025, FIX-029: with no entry of its own for the day (none at all,
        # or only an older day's), the market-wide record is the day's label:
        # it replaces the older one, so ADD and the crisis exit read what
        # another ticker's review recorded today. A day with no recorded label
        # keeps the older one and holds ADD with the reason.
        day = review_date.isoformat()
        if not entries or entries[-1].date != day:
            from core.intelligence.regime.state import label_recorded_for, unrecorded_reason
            recorded = label_recorded_for(day)
            if recorded is None:
                sig.regime_unavailable = unrecorded_reason(day)
            else:
                sig.regime_label, sig.regime_unavailable = recorded, ""
    except Exception as exc:
        logger.warning("[advisor] feedback read failed for %s (non-fatal): %s",
                       holding.symbol, exc)
    # Earnings distance (trading days)
    try:
        ev = next_results_event(holding.symbol, review_date, calendar)
        if ev is not None:
            from core.intelligence.rl.nse_calendar import is_trading_day
            d, n = review_date, 0
            target = date.fromisoformat(ev.date)
            while d < target:
                d += timedelta(days=1)
                if is_trading_day(d):
                    n += 1
            sig.earnings_in_days = n
    except Exception as exc:
        logger.warning("[advisor] earnings-distance failed for %s (non-fatal): %s",
                       holding.symbol, exc)
    return sig


def analysed_elsewhere(transactions) -> dict[str, str]:
    """{held symbol: why} for each position a BUY of which, since the
    position last went flat, names an analysis of another symbol
    (`TransactionRecord.analysed_symbol`, FIX-033), read in ledger order. A
    sale that leaves no shares closes the position and clears it; a BUY that
    names no analysis (a top-up, a hand trade, a row from before FIX-033)
    changes nothing. Example: BUY DEEPA with analysed_symbol "DEEPAKNTR" ->
    {"DEEPA": "bought on DEEPAKNTR's analysis, not DEEPA's"}."""
    from core.discovery.shelf import plain_symbol
    out: dict[str, str] = {}
    for txn in transactions:
        symbol = plain_symbol(getattr(txn, "symbol", ""))
        if txn.side == "SELL" and (txn.holding_qty_after or 0.0) <= 1e-9:
            out.pop(symbol, None)
        elif txn.side == "BUY":
            analysed = plain_symbol(getattr(txn, "analysed_symbol", ""))
            if analysed and analysed != symbol:
                out[symbol] = f"bought on {analysed}'s analysis, not {symbol}'s"
    return out


# ---------------------------------------------------------------------------
# SA-003 data gate inputs
# ---------------------------------------------------------------------------

NO_FORECAST = "none"      # AdvisorSignals.forecast_gate when no forecast row was read


def forecast_rows_gate(statuses: list[str]) -> str:
    """One gate for a set of forecast rows: the worst of them. abstain beats
    UNKNOWN beats degraded beats actionable; no rows is NO_FORECAST."""
    present = set(statuses)
    if not present:
        return NO_FORECAST
    if dg.ABSTAIN in present:
        return dg.ABSTAIN
    if any(not dg.is_actionable(s) for s in present):
        return dg.UNKNOWN
    return dg.DEGRADED if dg.DEGRADED in present else dg.ACTIONABLE


def data_gate_blocks(
    signals: AdvisorSignals,
    shelf_ideas: list | None = None,
    candidate_fresh: dict[str, bool] | None = None,
    candidate_identity: dict[str, str] | None = None,
) -> tuple[list[str], dict[str, str]]:
    """
    What the data gate would stop for one holding. Pure.

    Returns (add_reasons, blocked_candidates):
      add_reasons         why an ADD may not fire ([] = it may)
      blocked_candidates  shelf symbol -> why it may not be a SWITCH destination

    A candidate whose price was never fetched here is not blocked at advice
    time; the autopilot checks its session price again before buying.
    SA-008: `candidate_identity` maps a shelf symbol to why its identity is
    not resolved; such a symbol is never a destination.
    """
    add_reasons: list[str] = []
    if not signals.price_fresh:
        add_reasons.append(
            f"no close dated the review session: {signals.close:.2f} is from bar "
            f"{signals.price_bar_date or 'undated'}")
    if signals.forecast_gate == NO_FORECAST:
        add_reasons.append("no forecast rows for the review session")
    elif not dg.is_actionable(signals.forecast_gate):
        add_reasons.append(dg.row_gate_reason(
            signals.forecast_gate, ",".join(signals.forecast_run_ids)))
    blocked: dict[str, str] = {}
    for idea in shelf_ideas or []:
        status = getattr(idea, "data_gate", dg.UNKNOWN)
        if not dg.is_actionable(status):
            blocked[idea.symbol] = (f"shelf idea data gate {status or 'unknown'} "
                                    "(deep dive not verified as actionable)")
        elif (candidate_identity or {}).get(idea.symbol):
            blocked[idea.symbol] = f"identity: {candidate_identity[idea.symbol]}"
        elif (candidate_fresh or {}).get(idea.symbol) is False:
            blocked[idea.symbol] = "no close dated the review session"
    return add_reasons, blocked


# ---------------------------------------------------------------------------
# Verdict engine
# ---------------------------------------------------------------------------

# Plain English for the machine trigger codes below. Lives here, next to the
# rules that emit them, so the brief, the weekly and the alert all say the same
# thing about the same code instead of each inventing wording.
TRIGGER_PLAIN = {
    "stop_breach": "the stop was breached",
    "trailing_stop_breach": "the trailing stop was breached",
    "thesis_break": "the thesis broke",
    "bought_on_other_analysis": "it was bought on another company's analysis",
    "case_broken": "the reason to own it broke",
    "shock_reforecast": "a shock forced a reforecast",
    "crisis_regime_bearish": "a crisis regime turned the forecast down",
    "trim_profit_confidence_decline":
        "confidence fell while the position was in profit",
    "trim_profit_reversion_elevated":
        "reversion risk rose while the position was in profit",
    "add_bullish_healthy":
        "the forecast points up and recent calls have been accurate",
    "switch_candidate_available": "a stronger shelf idea was available",
}


def explain_triggers(triggers) -> str:
    """One plain sentence for a list of trigger codes; "" for none.

    An unknown code survives as its own de-underscored self rather than being
    dropped — a rule that fires without a translation must still reach the
    reader, or the page says less than the system knows.
    """
    parts = [TRIGGER_PLAIN.get(t, str(t).replace("_", " ")) for t in triggers or [] if t]
    if not parts:
        return ""
    joined = "; ".join(parts)
    return joined[0].upper() + joined[1:] + "."


def switch_base(signals: AdvisorSignals) -> float | None:
    """FIX-074: the figure an idea's conviction must beat by
    ADVISOR_SWITCH_CONVICTION_GAP: the holding's own analysis score, or None
    when it has a forecast but no usable analysis was read (then no idea can be
    called stronger). With no forecast read it is still `signals.confidence`,
    its 0.5 default: PR-048's choice 4, the owner's, changes that."""
    if signals.forecast_gate == NO_FORECAST:
        return signals.confidence
    return signals.analysis_score


def evaluate_switch_candidates(signals: AdvisorSignals, shelf_ideas,
                               sector_weights: dict,
                               held_symbols: set[str] | None = None,
                               max_candidates: int = 5,
                               blocked: dict[str, str] | None = None):
    """Return (winner_or_None, evaluation_rows): the SWITCH destination, plus a
    record of how each candidate was judged.

    SWITCH (spec §5.2): EXIT already fired AND an active shelf idea beats the
    holding's own analysis score by >= ADVISOR_SWITCH_CONVICTION_GAP,
    in a sector strictly UNDERWEIGHT vs the exiting holding's sector. With no
    sector-weight context every idea fails the underweight check (conservative).

    FIX-074: both sides of the gap are analysis scores (`switch_base`). Against
    the forecast's confidence an idea of the same score won: both 0.72, a new
    forecast reads about 0.55. A holding whose score is not known has no
    destination (reason "holding_score_unknown"): its sale goes to cash.

    A symbol already in the portfolio is never a destination: buying more of
    what you hold is a top-up, not a rotation, and the underweight-sector test
    that justified the call was computed on a sector you already own. The
    reviewed symbol excludes itself without the caller having to say so.

    The rows are the point. The advisor acts on ~4% of its calls, so grading
    only the pairs it took never accumulates a sample; every pair it CONSIDERED
    and declined is evidence about the same rule. Each row names the branch
    that declined it, so per-reason precision can be measured later.

    Pure: no I/O, no clock. Candidates are the top `max_candidates` ACTIVE
    ideas by conviction — a dropped or promoted idea was never a candidate and
    yields no row at all.

    SA-003: a symbol in `blocked` that passes every other test is declined
    with reason "data_gate" — checked last, so that reason means "would have
    qualified but for the data gate".
    """
    own_weight = sector_weights.get(signals.sector, 0.0)
    own_score = switch_base(signals)
    excluded = set(held_symbols or ()) | {signals.symbol}
    active = sorted((i for i in (shelf_ideas or [])
                     if getattr(i, "status", "active") == "active"),
                    key=lambda i: -i.conviction)[:max_candidates]

    rows: list[dict] = []
    qualified: list = []
    for idea in active:
        reason = ""
        if idea.symbol in excluded:
            reason = "already_held"
        elif sector_weights.get(idea.sector, 0.0) >= own_weight:
            reason = "sector_not_underweight"
        elif own_score is None:
            reason = "holding_score_unknown"
        # rounded: 0.70 - 0.55 is 0.1499999999999999, and a gap of 0.15 is enough
        elif round(idea.conviction - own_score, 6) < settings.ADVISOR_SWITCH_CONVICTION_GAP:
            reason = "conviction_gap_too_small"
        elif idea.symbol in (blocked or {}):
            reason = "data_gate"
        else:
            qualified.append(idea)
        rows.append({"candidate": idea.symbol,
                     "candidate_sector": getattr(idea, "sector", ""),
                     "candidate_conviction": getattr(idea, "conviction", 0.0),
                     "decision": "rejected", "reason": reason})

    # max() keeps the FIRST maximum, matching the original running comparison
    # (`best is None or idea.conviction > best.conviction`), so tie-breaking is
    # unchanged.
    best = max(qualified, key=lambda i: i.conviction, default=None)
    for row in rows:
        if not row["reason"]:
            if best is not None and row["candidate"] == best.symbol:
                row["decision"] = "taken"
            else:
                row["reason"] = "not_best"
    return best, rows


EXIT_RULES = ("legacy", "evidence")
SELL_RESEARCH_VERDICTS = ("SELL", "STRONG SELL")
# The event sources that can break the case on their own: an NSE filing, or a
# disclosure typed by fixed rules (core/events/disclosures.py). A news article
# never can: it is a secondary report of what may have happened. An NSE
# announcement's direction and materiality are the event classifier's reading
# too (`events.model`, core/events/classify.py), as a news article's are. So
# the label alone never sells (FIX-092): the filing's own words must name a
# thing to sell on, such as the auditor or the chief executive leaving
# (core/events/sale_kinds.py; `exit_shadow.what_sells` puts every other one
# with the watched). PR-012's bench measures the label.
CASE_EVENT_SOURCES = ("nse_announcement", "nse_board_meeting",
                      "nse_insider", "nse_sast", "nse_pledge", "nse_shareholding")


def case_broken_reasons(evidence: ExitEvidence | None, close: float) -> list[str]:
    """Why the reason to own a holding broke, in plain words; [] when it did not.

    Any one is enough:
      1. a high-materiality negative company event published in the last
         CASE_EVENT_SESSIONS sessions, or since the buy and held back by the
         minimum holding period (already filtered into the evidence, an
         announcement by its own words too: exit_shadow.what_sells)
         from a source in CASE_EVENT_SOURCES. An event from any other source
         never counts here, whichever list it arrives in: a news article is a
         watch item. Any such event counts, whether or not it contradicts a
         pillar of the holding's investment case (PR-005): a challenged pillar
         is recorded in the evidence, and narrowing this rule to it waits for
         PR-013's losses by exit reason;
      2. the latest actionable research verdict is SELL or STRONG SELL (only a
         run after the buy and recent enough is in the evidence);
      3. the close is at or below the invalidation level: the entry rule
         (core/portfolio/sizing.py) refuses a buy there for the same reason.
         With an investment case, its own price in the buy day's basis, used
         only inside its window (core/portfolio/cases.py); without one, the
         shelf idea's level as PR-009 reads it.

    Pure. The minimum holding period is applied by `decide`, not here, so the
    shadow record can show a reason that broke while the rule still waited."""
    if evidence is None:
        return []
    reasons = []
    for event in evidence.negative_events:
        if event.get("source") not in CASE_EVENT_SOURCES:
            continue
        day = str(event.get("published_at") or "")[:10]
        reasons.append(f"negative {event.get('category', '')} event of {day}: "
                       f"{event.get('what', '')}".strip())
    verdict = evidence.research_verdict.strip().upper()
    if verdict in SELL_RESEARCH_VERDICTS:
        # The run's IST day, the day the freshness rule compares with the buy
        # (`research_run_at` is naive UTC: 00:01 IST on 9 Oct is 8 Oct there).
        from core.discovery.candidates import _ist_day
        run_day = _ist_day(evidence.research_run_at)
        reasons.append(f"research verdict {verdict} "
                       f"({run_day.isoformat() if run_day else 'run time unknown'})")
    level = evidence.invalidation_level
    if level > 0 and close <= level:
        reasons.append(f"close {close:.2f} at or below the invalidation level {level:.2f}"
                       + (f" ({evidence.invalidation_source})"
                          if evidence.invalidation_source else ""))
    return reasons


def case_broken_fires(evidence: ExitEvidence | None, close: float) -> bool:
    """`case_broken` fires: a reason broke and the holding has been held at
    least ADVISOR_MIN_HOLD_SESSIONS. An unknown holding period waits."""
    return (evidence is not None and evidence.sessions_held is not None
            and evidence.sessions_held >= settings.ADVISOR_MIN_HOLD_SESSIONS
            and bool(case_broken_reasons(evidence, close)))


def _left_alone(signals: AdvisorSignals, note: str) -> AdviceRecord:
    """A HOLD that no rule was asked about: the close cannot be set against
    this holding's cost."""
    return AdviceRecord(
        date=date.today().isoformat(), user_id="", symbol=signals.symbol,
        verdict="HOLD", close=signals.close,
        unrealised_pnl_pct=round(signals.unrealised_pnl_pct, 2),
        stop_pct=signals.atr_stop_pct, triggers=[], notes=[note],
        confidence=signals.confidence, switch_candidate="",
        rationale_hash=hashlib.sha256(note.encode()).hexdigest()[:16],
        stop_bucket=signals.stop_bucket, stop_bucket_basis=signals.stop_bucket_basis,
        actions_unread=signals.actions_unread,
    )


def decide(
    signals: AdvisorSignals,
    holding: Holding,
    risk_profile: str,
    shelf_ideas: list | None = None,
    sector_weights: dict[str, float] | None = None,
    held_symbols: set[str] | None = None,
    *,
    add_blocks: list[str] | None = None,
    blocked_candidates: dict[str, str] | None = None,
    identity_hold: str | None = None,
    exit_rule: str = "legacy",
    evidence: ExitEvidence | None = None,
) -> AdviceRecord:
    """The verdict for one holding. `exit_rule` "legacy" sells on
    `thesis_break`; "evidence" sells on `case_broken` (from `evidence`) in its
    place. Nothing else differs between them. `add_blocks` (reasons ADD may not fire) and
    `blocked_candidates` (SWITCH destinations the data gate refuses) are SA-003
    inputs; when either stops an action it would otherwise take, the note
    DATA_GATE is added. Neither can block EXIT or TRIM.

    FIX-024: on a day whose regime the live inputs did not establish
    (`signals.regime_unavailable`), an ADD the kept label would allow is held
    with the note REGIME_UNAVAILABLE, in either gate mode: the label is the
    last one established, not the day's. The crisis exit still reads the
    kept label, since a sale is never blocked by a missing input.

    SA-008: `identity_hold` (why the close is not this holding's price basis)
    holds every verdict, EXIT and TRIM included, with the note IDENTITY. It is
    the corp-action invariant again: a demerged parent's price is the
    continuing entity's alone, so the unreconciled cost basis shows a loss
    that never happened, and a stop fired on it would sell on a false signal.
    An operator reconciles the holding (core/portfolio/identity_reconcile.py).

    FIX-073: with `signals.trimmed_on` a TRIM is held (note ALREADY_TRIMMED),
    and no ADD fires in its place. `trim_rule` on the record says what the rule
    found, so the executor can tell "no reason to trim" from "not judged".

    FIX-075: `signals.actions_unread` holds every verdict as `identity_hold`
    does, in either gate mode, with the note ACTIONS_UNREAD: a bonus nobody
    read makes the price look like a crash, and the stored quantity is the old
    one, so any sale could credit half the shares and any top-up be multiplied
    later. The next review asks again."""
    if exit_rule not in EXIT_RULES:
        raise ValueError(f"unknown exit rule {exit_rule!r}; expected one of {EXIT_RULES}")
    if identity_hold:
        return _left_alone(signals, "IDENTITY")
    if signals.actions_unread:
        return _left_alone(signals, "ACTIONS_UNREAD")
    triggers: list[str] = []
    notes: list[str] = []
    data_gated = False

    # -- EXIT (spec §5.2, highest precedence) ------------------------------
    # FIX-033: bought on another company's analysis: no case for this stock
    # was ever made, so it is sold under either rule, whatever else says.
    if signals.bought_on_other:
        triggers.append("bought_on_other_analysis")
    if signals.unrealised_pnl_pct <= -signals.atr_stop_pct:
        triggers.append("stop_breach")
    if exit_rule == "evidence":
        if case_broken_fires(evidence, signals.close):
            triggers.append("case_broken")
    elif signals.thesis_intact is False and signals.envelope_direction == "DOWN":
        triggers.append("thesis_break")
    # FIX-015: a recent market or company shock re-forecast (never thesis_break)
    # with a falling path; the same code under both exit rules.
    if signals.reforecast_reason in SHOCK_TRIGGERS and signals.envelope_direction == "DOWN":
        triggers.append("shock_reforecast")
    if signals.regime_label == "MACRO_CRISIS" and signals.envelope_direction == "DOWN":
        triggers.append("crisis_regime_bearish")
    peak = signals.peak_close_since_entry
    if (peak is not None and peak > 0 and holding.adj_avg_price > 0):
        peak_pnl_pct = (peak / holding.adj_avg_price - 1) * 100
        drawdown_from_peak_pct = (peak - signals.close) / peak * 100
        if (peak_pnl_pct >= settings.ADVISOR_TRAIL_ARM_PCT
                and drawdown_from_peak_pct >= signals.atr_stop_pct):
            triggers.append("trailing_stop_breach")

    exit_fired = bool(triggers)

    # -- TRIM ---------------------------------------------------------------
    trim_fired = False
    trim_rule = ""
    in_profit = signals.unrealised_pnl_pct >= settings.ADVISOR_TRIM_PROFIT_PCT
    if not exit_fired and in_profit:
        if signals.confidence_trend <= -settings.ADVISOR_CONFIDENCE_DECLINE_THRESHOLD:
            triggers.append("trim_profit_confidence_decline")
            trim_fired = True
        elif signals.reversion_prior >= settings.ADVISOR_REVERSION_PRIOR_ELEVATED:
            triggers.append("trim_profit_reversion_elevated")
            trim_fired = True
    if trim_fired:
        trim_rule = "fired"
    elif not exit_fired and (not in_profit or signals.forecast_gate != NO_FORECAST):
        trim_rule = "clear"      # FIX-073: a profit with no forecast read is not judged

    # -- ADD ----------------------------------------------------------------
    add_fired = False
    if not exit_fired and not trim_fired:
        if (
            signals.envelope_direction == "UP"
            and signals.regime_label not in ("MACRO_CRISIS", "RISK_OFF")
            and signals.position_weight_pct < settings.ADVISOR_MAX_POSITION_PCT
            and (signals.direction_accuracy_7d or 0.0) >= settings.ADVISOR_ADD_MIN_DIRECTION_ACCURACY
        ):
            if signals.regime_unavailable:
                notes.append("REGIME_UNAVAILABLE")   # FIX-024: no new risk on a kept label
            if add_blocks:
                data_gated = True          # SA-003: no new risk on unverified data
            if signals.top_up_wait:
                notes.append("ADD_NEEDS_BUY")  # FIX-055: no top-up without a BUY
            if not signals.regime_unavailable and not add_blocks and not signals.top_up_wait:
                triggers.append("add_bullish_healthy")
                add_fired = True
        elif (signals.envelope_late_direction == "UP" and signals.envelope_after_close
                and signals.regime_label not in ("MACRO_CRISIS", "RISK_OFF")
                and signals.position_weight_pct < settings.ADVISOR_MAX_POSITION_PCT
                and (signals.direction_accuracy_7d or 0.0)
                >= settings.ADVISOR_ADD_MIN_DIRECTION_ACCURACY):
            # FIX-027: an ADD only the path made after the session's close
            # would allow is not taken; the note says so.
            notes.append("ENVELOPE_AFTER_CLOSE")

    # -- Precedence: EXIT > TRIM > ADD > HOLD -------------------------------
    if exit_fired:
        verdict = "EXIT"
    elif trim_fired:
        verdict = "TRIM"
    elif add_fired:
        verdict = "ADD"
    else:
        verdict = "HOLD"

    # -- SWITCH: EXIT + stronger shelf idea in an underweight sector (§5.2) --
    switch_candidate = ""
    if verdict == "EXIT" and shelf_ideas:
        cand, switch_rows = evaluate_switch_candidates(
            signals, shelf_ideas, sector_weights or {}, held_symbols,
            blocked=blocked_candidates)
        if cand is not None:
            verdict = "SWITCH"
            triggers.append("switch_candidate_available")
            switch_candidate = cand.symbol
        elif any(r["reason"] == "data_gate" for r in switch_rows):
            data_gated = True              # SA-003: plain EXIT, no buy leg

    # -- FIX-073: one TRIM until its reason has been away at a review --------
    if verdict == "TRIM" and signals.trimmed_on:
        verdict = "HOLD"
        notes.append("ALREADY_TRIMMED")

    # -- LTCG softening: TRIM only, NEVER EXIT (spec §5.2) ------------------
    if verdict == "TRIM" and signals.thesis_intact is not False:
        months = signals.holding_age_days / 30.44
        if settings.ADVISOR_LTCG_WAIT_MIN_MONTHS <= months < 12:
            verdict = "HOLD"
            notes.append("WAIT_FOR_LTCG")

    # -- Annotations ---------------------------------------------------------
    if (
        signals.unrealised_pnl_pct > 0
        and signals.earnings_in_days is not None
        and signals.earnings_in_days <= settings.ADVISOR_EARNINGS_GAP_DAYS
    ):
        notes.append("EARNINGS_GAP_PROTECTION")
    # SA-050: both against total equity; "over" the cap, as the caps allow
    # a weight up to and including it
    if signals.position_weight_pct > settings.ADVISOR_MAX_POSITION_PCT:
        notes.append("POSITION_LARGE")
    if signals.sector_weight_pct > settings.ADVISOR_MAX_SECTOR_PCT:
        notes.append("SECTOR_CONCENTRATION_HIGH")
    if data_gated:
        notes.append("DATA_GATE")
    if signals.forecast_basis_gap:
        notes.append("FORECAST_BASIS")         # FIX-078: the path had no say today

    rationale = "|".join(sorted(triggers) + sorted(notes)) or "default_hold"
    return AdviceRecord(
        date=date.today().isoformat(),
        user_id="",                      # pipeline fills the user id
        symbol=signals.symbol,
        verdict=verdict,
        close=signals.close,
        unrealised_pnl_pct=round(signals.unrealised_pnl_pct, 2),
        stop_pct=signals.atr_stop_pct,
        stop_bucket=signals.stop_bucket,
        stop_bucket_basis=signals.stop_bucket_basis,
        triggers=triggers,
        notes=notes,
        confidence=signals.confidence,
        switch_candidate=switch_candidate,
        rationale_hash=hashlib.sha256(rationale.encode()).hexdigest()[:16],
        regime_unavailable=signals.regime_unavailable,
        top_up_wait=signals.top_up_wait if "ADD_NEEDS_BUY" in notes else "",
        envelope_after_close=signals.envelope_after_close if "ENVELOPE_AFTER_CLOSE" in notes else "",
        bought_on_other=(signals.bought_on_other
                         if "bought_on_other_analysis" in triggers else ""),
        forecast_basis_gap=signals.forecast_basis_gap,
        trim_rule=trim_rule,
        trimmed_on=signals.trimmed_on if "ALREADY_TRIMMED" in notes else "",
    )
