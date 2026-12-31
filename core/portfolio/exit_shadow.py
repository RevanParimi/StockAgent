"""
PR-009: the evidence exit rule's inputs, its shadow record and its switch gate.

The legacy exit rule sells on `thesis_break`. A daily price-path miss sends
the thesis reviewer one short LLM call with no new data; a "not intact" answer
with a falling remaining path sells. The evidence rule sells on `case_broken`
instead (core/portfolio/advisor.py): a high-materiality negative rule-typed
disclosure, or such an NSE filing whose own words name a thing to sell on
(core/events/sale_kinds.py), in the last 5 sessions (one published after the
buy is kept until the rule may act), the latest actionable research verdict a
SELL (run after the buy, at most 22 sessions old), or the close at the
invalidation level, and only after `advisor.min_hold_sessions`. A news article
and any other filing are watch items, never a sale. The stops and every other
rule are the same code under both.

`advisor.exit_rule` picks the mode:

- `legacy`: the legacy rule decides; nothing is recorded here.
- `shadow` (the default): the legacy rule decides. Both verdicts are recorded
  in data/portfolio/<user>/exit_shadow.jsonl, one row per holding per review
  day, written once however often the pipeline re-runs.
- `evidence`: case_broken decides, and the legacy verdict is still recorded.

**Example.** Bought at ₹500 for its order book. Day 4: the market falls 2%,
the stock 4%, the review says "not intact" and the path ends at ₹478, so the
legacy rule EXITs at ₹480. The evidence rule finds no negative event, no SELL
verdict, ₹480 above the ₹455 invalidation level, and 4 sessions held: HOLD.
The row records both, and it is a disagreement.

**Decisions.** A holding (symbol and buy date) is one decision: its first
review day on which the two rules disagree. From that day the two rules no
longer hold the same position (one sold it), so its later disagreeing rows
stay in the file and are not counted again. A stock bought again later is a
new holding.

**Grading.** A decision is graded 10 and 30 sessions after the review day,
from the close both rules saw, against where the sale put the money. That
benchmark is fixed in the row on the decision day (`decision_benchmark`):
`cash` for a plain EXIT, whose proceeds wait in cash, graded on the stock's
own return; `nifty` for a SWITCH (the proceeds bought another stock) or once
the portfolio deploys its cash, graded on the excess over the Nifty from the
close's own session. With the auditor's rules (core/audit/rules.py) the
evidence rule was right when it sold and the stock then fell short of the
benchmark, or when it kept and the stock did not. Its result is that gap,
+gap when it kept the stock and -gap when it sold. **Example:** the stock
falls 3% and the Nifty 5%. After a plain EXIT, selling saved 3%: the evidence
rule that sold was right (result +3.0). After a SWITCH the money went into
the market, which lost 5%, so keeping was 2 points better: wrong (-2.0). A
SWITCH whose buy leg the executor would refuse (no close, NSE's surveillance
report, the idea's entry band) leaves the money in cash, so its row says
cash, unless the portfolio deploys its cash. The weekly scorecard
grades the rows with its own price functions (the auditor's Nifty series); a
horizon that has not ended is pending, never scored.

The stock's return is in one price basis: the horizon close is put into the
basis of the decision's close with every bonus or split that went ex between
them, from the list NSE gives at grading (`horizon_in_basis`). **Example:**
sold at ₹190, a 1:1 bonus three sessions later, ₹95 at the horizon: ₹190 in
the old shares, a return of 0, not -50%. A demerger, a scheme, a
consolidation, a capital reduction or a rights issue NSE lists between the
two closes, or a new basis the instrument registry records, has no ratio to
apply. When that basis cannot be established the decision has no result
that week. A cause no later read can change sets the decision aside from
the gate, named and within a cap; any other never helps the evidence rule
(`gate_look`).

**The switch gate** is fixed here, before any result. It recommends the
switch; the owner makes it (`advisor.exit_rule: evidence`). Rollback: shadow.
A pass means "not worse" in count and money, not "better" (`gate_look`). The
line names the rule acting at the latest recorded review (`latest_acting`) and
words the gate for it: with the evidence rule acting, a pass supports keeping
it and a fail in count or money is a reason to consider the rollback.

Information is what was known at the review session's 15:30 close (FIX-031,
the clock of `shelf.close_before_decision`): an event published at or after
that close, or another symbol's, never counts, and neither does a research
run at or after it (the daily review's own evening run counts from the next
close), on or before the buy day (the buyer could have seen it), or more than
22 sessions before it, nor a deep dive dated that day. Example: results filed
at 18:10 on Monday are case evidence from Tuesday's close; filed at 14:10,
from Monday's. An event published after the buy is not lost to the wait
(FIX-082): the auditor resigns on session 2, and the review of session 10,
the first at which `case_broken` may act, still reads it. The invalidation
level is set in the rupees of its deep dive; it is compared in the review
day's price basis, after every bonus and split since the dive, or not at all
(`level_in_basis`).
"""
from __future__ import annotations

import logging
import math
import statistics
from collections import Counter
from datetime import date, datetime, timedelta
from typing import Callable, Iterable

from backend.shared.data.fetchers.symbol_resolver import identity_break
from backend.shared.pipeline import decision_gate as dg
from backend.shared.schemas.portfolio import ExitShadowRow
from core.audit.rules import excess, is_correct, pct_change
from core.config import settings
from core.discovery.shelf import close_before_dive
from core.events import sale_kinds
from core.events.disclosures import beside_other_promoters
from core.intelligence.rl.nse_calendar import (IST, session_close_at, trading_dates,
                                               trading_days_after, trading_days_ago)
from core.portfolio.advisor import CASE_EVENT_SOURCES, ExitEvidence, case_broken_reasons
from core.portfolio.cases import challenged_pillars
from core.portfolio.entry_basis import EntryBands
from core.portfolio.results import sessions_held, week_of
from core.portfolio.sizing import entry_check

logger = logging.getLogger(__name__)

MODES = ("legacy", "shadow", "evidence")
CASE_EVENT_SESSIONS = 5            # a negative event counts for this many sessions; longer after
                                   # a buy, while case_broken waits (`recent_negative_events`)
RESEARCH_VERDICT_SESSIONS = 22     # a research verdict counts until it is this many sessions old
SELLS = ("EXIT", "SWITCH")         # the verdicts that sell the whole position
SHARE_COUNT_KINDS = ("bonus", "split")   # the corporate actions that change the price basis
# Applied by the operator's identity reconciliation: a new price basis with no ratio (SA-008).
BASIS_KINDS = ("demerger", "relisting")
# A bonus or split this many days before a filing may not be in Yahoo's share count yet.
SHARE_COUNT_LAG_DAYS = 30
BENCHMARKS = ("cash", "nifty")     # where a decision's sale put the money
# A close in its own bar's raw basis: NSE's, whether Yahoo's is within 1% of it
# ("agree") or not (daily_review._fetch_session_close, FIX-080).
RAW_CLOSE_SOURCES = ("nse", "agree")

# -- The switch gate (fixed 24 Oct 2026, before any shadow row existed) --------
GRADE_HORIZONS_TD = (10, 30)
GATE_HORIZON_TD = 30               # a disagreement counts once 30 sessions have passed
GATE_MIN_MATURED = 15              # matured disagreements at 30 sessions
GATE_MIN_SPAN_DAYS = 56            # their review days span at least 8 weeks
GATE_MIN_RIGHT_PCT = 50.0          # the evidence rule right on at least this share, at 10 AND 30
GATE_MIN_MEAN_RESULT_PCT = 0.0     # and its mean result at least this, at 10 AND 30
GATE_MAX_STOCK_PCT = 30.0          # no stock more than this share of them
GATE_LOOKS = 2                     # the pass holds at this many consecutive weekly looks
BETTER_RIGHT_PCT = 70.0            # a pass is labelled "better" at this share with a positive mean
# A decision whose result can never be known is set aside, named (fixed 29 Oct 2026, before any
# shadow row existed); past either cap a pass becomes "cannot judge".
GATE_MAX_SET_ASIDE = 2             # decisions set aside
GATE_MAX_SET_ASIDE_PCT = 10.0      # of the decisions past 30 sessions

PASS, FAIL, NOT_ENOUGH, CANNOT_JUDGE = "pass", "fail", "not_enough", "cannot_judge"
PACE_WEEKS = 4                     # PR-013: the decision pace is read over this many weeks
# Why a grade has no result: a cause no later read can change, or one it may (`horizon_in_basis`).
LASTING, TEMPORARY = "lasting", "temporary"
_RESULT_UNITS = 10_000             # results are kept to 4 decimals; summed exactly in these units


def exit_rule_mode() -> str:
    """`advisor.exit_rule`, read per run. An unknown value reads as shadow:
    the same decisions as legacy, and the comparison keeps recording."""
    from backend.shared.config.settings.loader import cfg
    value = str(cfg("advisor.exit_rule", fallback="shadow") or "").strip().lower()
    if value in MODES:
        return value
    logger.warning("[exit_shadow] advisor.exit_rule %r is not one of %s; using shadow",
                   value, MODES)
    return "shadow"


def acting_rule(mode: str) -> str:
    """The rule whose verdict the autopilot executes in `mode`."""
    return "evidence" if mode == "evidence" else "legacy"


def sells(verdict: str) -> bool:
    return str(verdict or "").strip().upper() in SELLS


# -- Evidence, pure given its inputs ------------------------------------------------

def published_time(event) -> datetime | None:
    """When `event` was published, by the decision clock (FIX-031): its IST
    time; a date-only `published_at` counts as made at that day's 15:30
    close, as a deep dive's day does (`shelf.decision_time`). None when it has
    none or it cannot be read."""
    stamp = str(getattr(event, "published_at", "") or "")
    if not stamp:
        return None
    try:
        if len(stamp) == 10:
            return session_close_at(date.fromisoformat(stamp))
        at = datetime.fromisoformat(stamp)
    except ValueError:
        return None
    return at.replace(tzinfo=IST) if at.tzinfo is None else at.astimezone(IST)


def recent_negative_events(events: Iterable, symbol: str, on: date,
                           sessions: int = CASE_EVENT_SESSIONS,
                           bought: date | None = None) -> list:
    """High-materiality negative events about `symbol` that count for the
    decision at `on`'s 15:30 close: published before that close, and at or
    after the close `sessions` sessions earlier, so each counts for
    `sessions` closes, from the first close after it (FIX-031). An event
    with no publication time, one published at or after the close, or
    another symbol's never counts. Oldest first. Example: results filed at
    18:10 on Monday first count at Tuesday's close; filed at 14:10, at
    Monday's.

    FIX-082: `case_broken` waits `advisor.min_hold_sessions` after the buy, so
    an event published at or after the close of the day the holding was `bought`
    also counts through that wait, and then for `sessions` closes from the first
    at which the rule may act. Example: bought on Monday 5 October, the auditor
    resigns on the 7th (session 2). It counts from that close to session 14,
    and the review of session 10 sells; with 5 closes alone it was gone after
    session 6. `sessions` closes and not one, so that a missed review of
    session 10 does not lose it. Without `bought`, `sessions` closes only.

    FIX-091: a promoter's sale is read beside the promoters' purchases of the
    same days that were published before the close (`beside_other_promoters`)."""
    since = session_close_at(trading_days_ago(on, sessions))
    if bought is not None and on <= trading_days_after(
            bought, settings.ADVISOR_MIN_HOLD_SESSIONS + sessions - 1):
        since = min(since, session_close_at(bought))
    closed = session_close_at(on)
    out = []
    for e in beside_other_promoters(events, closed):
        at = published_time(e)
        if e.symbol != symbol or at is None or not (since <= at < closed):
            continue
        if e.direction == "negative" and e.materiality == "high":
            out.append(e)
    return sorted(out, key=lambda e: e.published_at or "")


def _buy_day(holding) -> date | None:
    try:
        return date.fromisoformat(holding.buy_date[:10])
    except (TypeError, ValueError):
        return None


def latest_actionable_verdict(records: Iterable[dict], symbol: str, on: date, bought: date,
                              sessions: int = RESEARCH_VERDICT_SESSIONS) -> dict | None:
    """The newest score-history record for `symbol` whose decision gate is
    actionable or degraded, run (IST) on a later day than the buy `bought`
    and at most `sessions` sessions before `on`: on or after the session
    `sessions` back, and before `on`'s 15:30 close (FIX-031). None when
    there is none.

    Never counted: an abstained run (in enforce, INSUFFICIENT DATA); a run
    on or before the buy day, which the buyer could have seen before buying;
    a run older than the window; a run at or after the close, such as the
    one the daily review writes that evening (it counts from the next
    session's close). Every held stock is managed, and the
    1st-of-month forecast re-analyses every managed stock, so a holding has a
    fresh verdict each month. Example: bought on 5 Oct over a 2 Oct SELL; that
    SELL never sells it. A SELL of 8 Oct sells it (after the minimum holding
    period) until it is 22 sessions old, unless a newer actionable run says
    otherwise."""
    from core.discovery.candidates import _gate_status, _ist_time
    since = trading_days_ago(on, sessions)
    closed = session_close_at(on)
    best = None
    for r in records:
        if str(r.get("ticker") or "").strip().upper() != symbol:
            continue
        at = _ist_time(r.get("run_at"))
        day = at.date() if at is not None else None
        if (day is None or day <= bought or day < since or at >= closed
                or not dg.is_actionable(_gate_status(r))):
            continue
        if best is None or str(r.get("run_at")) > str(best.get("run_at")):
            best = r
    return best


def holding_score(symbol: str, on: date,
                  score_records: Callable[[str], list[dict]] | None = None,
                  ) -> tuple[float | None, str]:
    """FIX-074: (the held stock `symbol`'s own analysis score at the review of
    `on`, "") or (None, why there is none): what a SWITCH sets an idea's
    conviction against. Both are an analysis's `final_score`.

    It is read from `latest_actionable_verdict`, as the sell rule reads its
    verdict: the newest analysis with a usable gate, before the session's 15:30
    close and at most RESEARCH_VERDICT_SESSIONS old. One from before the buy
    counts too: it sells nothing here. Never raises: a history that cannot be
    read costs a SWITCH its buy, never the holding its sale. `score_records` is
    the score history's `get_records`, or a guest book's readers'."""
    symbol = symbol.strip().upper()
    try:
        if score_records is None:
            from services.data.stores.score_store import ScoreStore
            score_records = ScoreStore().get_records
        record = latest_actionable_verdict(score_records(symbol), symbol, on, date.min)
        if record is None:
            return None, (f"no usable analysis in the {RESEARCH_VERDICT_SESSIONS} sessions "
                          f"before the close of {on}")
        score = float(record.get("final_score"))
        if not math.isfinite(score):
            return None, "the latest usable analysis has no score"
        return score, ""
    except Exception as exc:
        logger.warning("[exit_shadow] %s: analysis score unread, no switch destination "
                       "(non-fatal): %s", symbol, exc)
        return None, "the analysis score could not be read"


def invalidation_for(ideas: Iterable, symbol: str, on: date) -> tuple[float, str, date | None]:
    """(level, source, dive day) from `symbol`'s shelf idea whose latest deep
    dive is the newest decided before `on`'s 15:30 close
    (`shelf.decision_time`: a dive keeps only its day and counts as made at
    that day's close, FIX-031), whatever its status (an idea the autopilot
    bought is promoted). The level is in the rupees of that dive's close.
    (0.0, "", None) when there is none or it set no level."""
    from core.discovery.shelf import decision_time, last_dived
    closed = session_close_at(on)
    best, best_day = None, None
    for idea in ideas:
        if str(getattr(idea, "symbol", "")).strip().upper() != symbol:
            continue
        dived = last_dived(idea)
        decided = decision_time(idea)
        if dived is None or decided is None or decided[0] >= closed:
            continue
        if best_day is None or dived > best_day:
            best, best_day = idea, dived
    level = float(getattr(best, "invalidation_level", 0.0) or 0.0) if best is not None else 0.0
    if level <= 0:
        return 0.0, "", None
    return level, f"shelf idea dived {best_day.isoformat()}, {best.status}", best_day


def level_in_basis(level: float, dived: date, holding, on: date,
                   record=None) -> tuple[float, str, str]:
    """`level`, set in the rupees of a deep dive on `dived`, in the price
    basis of the close on `on`: divided by the ratio of every bonus or split
    that went ex after the dive and on or before `on`. Returns (level, note,
    gap). The note names each ratio applied. When the basis cannot be
    established the level is 0.0 and the gap says why: the invalidation test
    then does not run, because the price cannot be compared with the level.

    The ratios come from two records, each for its own days:
      - after the buy: the holding's applied actions, the record its cost
        basis and the stops rely on (the sync runs before any advisor rule);
      - from the dive day to the buy day: what NSE listed for the symbol this
        review day (`record`, a corp_actions.ActionRecord). The holding has no
        record before its buy, so this list must reach back to the dive day.
    Unknown: a bonus or split that went ex on the dive day itself (the dive's
    close may be on either side of it), or a split or bonus row NSE lists
    from the dive day on that could not be parsed.

    PR-005 (RR-L1): also unknown when, from the dive day to `on`, NSE lists a
    row that changes the price basis by an amount it does not give (a
    demerger, a scheme, a consolidation, a capital reduction, a rights issue:
    `ActionRecord.basis_changes`), the holding's record holds a demerger or
    relisting the operator applied after the buy, or the instrument registry
    puts the two days on different bases (`registry_break`). Such a change
    lowers the price but not the level. Example: dived at ₹500 with the level
    ₹455; a demerger takes the price to ₹470; a 3.2% fall to ₹455 would fire
    `case_broken`, with the stop far away. The level is not used.

    Example: dived at about ₹500 with the level ₹455; bought; a 1:1 bonus
    goes ex. The sync halves the cost basis, and the level is ₹227.50."""
    try:
        bought = date.fromisoformat(str(holding.buy_date)[:10])
    except (TypeError, ValueError):
        return 0.0, "", "the buy date is unreadable"
    dive, buy, last = dived.isoformat(), bought.isoformat(), on.isoformat()
    applied = [a for a in holding.applied_actions
               if a.kind in SHARE_COUNT_KINDS and a.ratio > 0 and buy < a.ex_date <= last]
    listed = [a for a in (record.actions if record is not None else ())
              if a.kind in SHARE_COUNT_KINDS and a.ratio > 0 and a.ex_date <= last]
    unread = sorted(d for d in (record.unparsed if record is not None else ())
                    if dive <= d <= last)
    if unread:
        return 0.0, "", (f"NSE lists a split or bonus on {unread[0]} that could not be "
                         "read, so its price basis is unknown")
    changes = sorted((ex, kind) for ex, kind in (record.basis_changes if record is not None
                                                 else ()) if dive <= ex <= last)
    changes += sorted((a.ex_date, a.kind) for a in holding.applied_actions
                      if a.kind in BASIS_KINDS and buy < a.ex_date <= last)
    if changes:
        ex, kind = changes[0]
        return 0.0, "", (f"a {kind} went ex on {ex}, from the dive day on, and gives no "
                         "ratio, so the price basis is unknown")
    broken = registry_break(holding.symbol, dived, on)
    if broken:
        return 0.0, "", broken
    on_dive_day = [a for a in applied + listed if a.ex_date == dive]
    if on_dive_day:
        return 0.0, "", (f"a {on_dive_day[0].kind} went ex on the dive day, {dive}, so the "
                         "dive's close may be on either side of it")
    used: dict[str, object] = {}
    if dived <= bought:
        reach = record.covers_from if record is not None else ""
        if not reach or reach > dive:
            since = f"starts {reach}" if reach else "is empty or was not read"
            return 0.0, "", (f"a bonus or split between the dive ({dive}) and the buy "
                             f"({buy}) cannot be ruled out: NSE's list read today {since}")
        for a in listed:
            if dive < a.ex_date <= buy:
                used.setdefault(a.key, a)
    for a in applied:
        if a.ex_date > dive:
            used.setdefault(a.key, a)
    if not used:
        return level, "", ""
    steps = sorted(used.values(), key=lambda a: a.ex_date)
    factor = 1.0
    for a in steps:
        factor *= a.ratio
    note = (f"{level:.2f} at the dive, adjusted for "
            + ", ".join(f"the {a.kind} ex {a.ex_date} (÷{a.ratio:g})" for a in steps))
    return level / factor, note, ""


def known_when_bought(events: Iterable, symbol: str, bought: date | None) -> list:
    """What was filed about `symbol` before the close of the day it was
    `bought`, whatever its label: the purchase was made knowing it."""
    if bought is None:
        return []
    closed = session_close_at(bought)
    return [e for e in events if e.symbol == symbol and e.source in CASE_EVENT_SOURCES
            and (at := published_time(e)) is not None and at < closed]


def what_sells(negative: Iterable, outstanding: float | None = None,
               unknown: str = "", known: Iterable = ()) -> tuple[list, list, list[str]]:
    """The high negative events `negative`, oldest first, as (those that break
    the case, those only watched, the gaps). A disclosure typed by rule breaks
    it. An announcement does when its own words name a thing to sell on
    (`sale_kinds.may_sell`, FIX-092). News never does.

    FIX-097: one event told twice is one reason, and its later filing is
    watched (`sale_kinds.same_event`); two people who left, or two sales, are
    two. An event already `known` when the holding was bought
    (`known_when_bought`) is not new when it is filed again. Example: the
    auditor's resignation is filed on Friday, the stock is bought on Monday and
    the same resignation is filed again on Wednesday: watched.

    `outstanding`: the company's share count, for the size of a share
    sale; None with why it is `unknown`. Example: 30 Nov 2026, a promoter's
    gift of 0.20% of the company, is watched."""
    selling, watched, gaps = [], [], []
    known = {e.id: e for e in known}
    for e in negative:
        if e.source not in CASE_EVENT_SOURCES:
            watched.append(e)
            continue
        sells_on = True
        if e.source in sale_kinds.MODEL_TYPED_SOURCES:
            kind, gap = sale_kinds.may_sell(e, outstanding, unknown)
            if gap:
                gaps.append(gap)
            sells_on = bool(kind)
        # A filing from before the purchase is itself no second telling of what was known.
        earlier = selling if e.id in known else [*known.values(), *selling]
        retold = sells_on and any(sale_kinds.same_event(e, told, outstanding) for told in earlier)
        (selling if sells_on and not retold else watched).append(e)
    return selling, watched, gaps


def share_count_changed(holding, record, since: date, on: date) -> str:
    """The ex-date of a bonus or split of the stock from `since` to `on`, or
    "": a count of shares in a filing and Yahoo's count may then be on either
    side of it. Example: 3% sold, then a 1:1 bonus: over the doubled count the
    sale would read as 1.5%."""
    listed = list(record.actions) if record is not None else []
    days = [a.ex_date for a in [*listed, *holding.applied_actions] if a.kind in SHARE_COUNT_KINDS]
    days += record.unparsed if record is not None else ()
    return max((d for d in days if since.isoformat() <= d <= on.isoformat()), default="")


def exit_evidence(holding, on: date, *, events: Iterable = (), records: Iterable[dict] = (),
                  ideas: Iterable = (), actions=None, gaps: Iterable[str] = (),
                  case=None, actions_unread: str = "", outstanding: float | None = None,
                  outstanding_unknown: str = "") -> ExitEvidence:
    """The evidence for one holding on review day `on`. Pure: the caller
    reads the stores (`EvidenceReader`) and names any it could not read.
    `actions` is the symbol's corp_actions.ActionRecord from this review
    day's sync, for the invalidation level's price basis.

    PR-005: `case` is the holding's investment case as it stood at `on`'s
    close. When there is one, the invalidation price is the case's own, set
    in the buy day's rupees and inside its window at purchase, adjusted only
    by the holding's own bonuses and splits since (`cases.level_after_buy`);
    the shelf idea's level is then not read, so a level the case refused is
    never used. Its challenged pillars are recorded, never a sale.

    FIX-075: `actions_unread` (why this review day's sync could not settle the
    stock's corporate actions) leaves either level unused, with that gap.

    FIX-092: `outstanding` is the company's share count, None with why it is
    `outstanding_unknown`: the size of a share sale an announcement gives as a
    count (`what_sells`)."""
    symbol = holding.symbol.strip().upper()
    bought = _buy_day(holding)
    held = sessions_held(bought, on) if bought else None
    events = list(events)
    selling, watch, unsized = what_sells(
        recent_negative_events(events, symbol, on, bought=bought), outstanding,
        outstanding_unknown, known_when_bought(events, symbol, bought))
    gaps = [*gaps, *unsized]
    # An unreadable buy date: no verdict can be shown to postdate the buy.
    verdict = latest_actionable_verdict(records, symbol, on, bought) if bought else None
    if case is not None:
        from core.portfolio.cases import level_after_buy
        at_dive = float(case.invalidation.price_at_dive or 0.0)
        level, note, gap = level_after_buy(case, holding, on, actions)
        source = (f"investment case of {case.opened_on}, v{case.version}, "
                  f"{case.invalidation.price:.2f} in the buy day's rupees"
                  if case.invalidation.price else "")
        if gap:
            gaps.append(f"invalidation price not used: {gap}")
        elif note:
            source = f"{source}; {note}"
    else:
        at_dive, source, dived = invalidation_for(ideas, symbol, on)
        level = at_dive
        if at_dive > 0:
            level, note, gap = level_in_basis(at_dive, dived, holding, on, actions)
            if gap:
                gaps.append(f"invalidation level {at_dive:.2f} not used: {gap}")
            elif note:
                source = f"{source}; {note}"
    if actions_unread and level > 0:
        level = 0.0
        gaps.append(f"invalidation level not used: {actions_unread}")
    def brief(e) -> dict:
        return {"id": e.id, "published_at": e.published_at, "category": e.category,
                "what": e.what, "source": e.source}
    return ExitEvidence(
        sessions_held=held,
        negative_events=[brief(e) for e in selling],
        watch_events=[brief(e) for e in watch],
        research_verdict=str((verdict or {}).get("verdict") or "").strip().upper(),
        research_run_at=str((verdict or {}).get("run_at") or ""),
        invalidation_level=level,
        invalidation_level_at_dive=at_dive,
        invalidation_source=source if level > 0 else "",
        gaps=gaps,
        case_version=case.version if case is not None else 0,
        challenged_pillars=challenged_pillars(case),
    )


class EvidenceReader:
    """Reads one run's evidence sources: the event store and the score
    history per holding, the shelf once, and the corp-action sync's records
    (`corp_actions`: symbol -> ActionRecord, what this review day's sync
    fetched) with `actions_unread` (symbol -> why it settled nothing, FIX-075).
    Yahoo is asked for a company's share count only when an announcement that
    counts gives a sale as a number of shares (FIX-092).
    A source that fails is named in the evidence's gaps, never read as "no
    evidence" silently."""

    def __init__(self, ideas: Iterable = (), event_store=None,
                 score_records: Callable[[str], list[dict]] | None = None,
                 corp_actions: dict | None = None, cases=None,
                 actions_unread: dict[str, str] | None = None) -> None:
        self._ideas = list(ideas)
        self._events = event_store
        self._records = score_records
        self._corp_actions = {str(k).strip().upper(): v for k, v in (corp_actions or {}).items()}
        self._cases = cases                # PR-005: a cases.CaseStore of the portfolio's user
        self._actions_unread = actions_unread or {}

    def _event_store(self):
        if self._events is None:
            from core.events.store import EventStore
            self._events = EventStore()
        return self._events

    def _score_records(self, symbol: str) -> list[dict]:
        if self._records is None:
            from services.data.stores.score_store import ScoreStore
            self._records = ScoreStore().get_records
        return self._records(symbol)

    def _share_count(self, holding, on: date, events: list) -> tuple[float | None, str]:
        """(the company's shares outstanding, "") when a filing's size needs
        it, else (None, why it is not known)."""
        symbol = holding.symbol.strip().upper()
        sales = [e for e in recent_negative_events(events, symbol, on, bought=_buy_day(holding))
                 if sale_kinds.needs_share_count(e)]
        if not sales:
            return None, ""
        since = published_time(sales[0]).date() - timedelta(days=SHARE_COUNT_LAG_DAYS)
        changed = share_count_changed(holding, self._corp_actions.get(symbol), since, on)
        if changed:
            return None, f"a bonus or split went ex on {changed}, so the share count may be old"
        from services.data.fetchers.surveillance import shares_outstanding_read
        return shares_outstanding_read(symbol)

    def read(self, holding, on: date) -> ExitEvidence:
        symbol = holding.symbol.strip().upper()
        gaps: list[str] = []
        events: list = []
        records: list[dict] = []
        try:
            events = self._event_store().load(symbol)
        except Exception as exc:
            gaps.append(f"company events unread: {exc}")
        try:
            records = self._score_records(symbol)
        except Exception as exc:
            gaps.append(f"research verdicts unread: {exc}")
        outstanding, unknown = None, ""
        try:
            outstanding, unknown = self._share_count(holding, on, events)
        except Exception as exc:
            unknown = f"the share count could not be read: {exc}"
        case = None
        if self._cases is not None:
            try:
                case = self._cases.latest(symbol, str(holding.buy_date)[:10],
                                          before=session_close_at(on))
            except Exception as exc:
                gaps.append(f"investment case unread: {exc}")
        return exit_evidence(holding, on, events=events, records=records,
                             ideas=self._ideas, actions=self._corp_actions.get(symbol),
                             gaps=gaps, case=case,
                             actions_unread=self._actions_unread.get(symbol, ""),
                             outstanding=outstanding, outstanding_unknown=unknown)


def decision_benchmark(legacy_verdict: str, evidence_verdict: str, *,
                       deploys_cash: bool = False, switch_lands: bool = True) -> str:
    """Where the money of a disagreement's sale went, fixed on the decision
    day: "nifty" when the selling rule's verdict is a SWITCH whose buy leg
    lands (the proceeds bought another stock) or the portfolio deploys its
    cash into new ideas, else "cash" (a plain EXIT's proceeds, or a SWITCH's
    whose buy the executor refuses, wait in cash). "" when the two rules
    agree: there is no decision to grade.

    `deploys_cash` is true from the day idle-cash deployment is on for the
    portfolio (core/portfolio/deployment.py `active`): a plain EXIT's
    proceeds are then reinvested, so its decisions record "nifty". A stored
    row keeps the benchmark it was written with."""
    if sells(legacy_verdict) == sells(evidence_verdict):
        return ""
    selling = legacy_verdict if sells(legacy_verdict) else evidence_verdict
    if deploys_cash or (str(selling).strip().upper() == "SWITCH" and switch_lands):
        return "nifty"
    return "cash"


def switch_buy_lands(quote, session: date, idea, *, identity_issue: str = "",
                     enforcing: bool = False, surveillance_issue: str = "",
                     regime_issue: str = "",
                     bands: EntryBands | None = None) -> bool:
    """Whether a SWITCH's buy leg passes the checks the executor makes before
    sizing it (core/portfolio/autopilot.py `_execute_buys`), at the
    destination's close `quote` (a pricing.SessionClose for `session`; None
    when it has none): a market regime that lets it buy (`regime_issue` empty,
    deployment.switch_closed); a close; a close struck after the idea's latest deep
    dive or analysis (shelf.close_before_dive, either gate mode); under the
    data gate's enforce, the session's own bar and a resolved identity
    (`identity_issue` empty); NSE's surveillance report clearing the stock
    (`surveillance_issue` empty, sizing.surveillance_issue); and a price
    inside its shelf idea's entry band (sizing.entry_check) in the rupees of
    that close, by the run's `bands` (FIX-084, entry_basis.EntryBands: the
    executor's own; without it NSE's list is read here). False means the
    proceeds stay in cash.

    Not checked here: the executor's own re-fetch of the close, a buy of under
    one share after sizing, a buy already in the ledger."""
    if regime_issue:
        return False
    close = getattr(quote, "close", None)
    if close is None or close <= 0:
        return False
    if close_before_dive(quote.bar_date, idea):
        return False
    if enforcing and (not quote.fresh_for(session) or identity_issue):
        return False
    if surveillance_issue:
        return False
    bands = bands or EntryBands(session)
    return entry_check(float(close), bands(idea))[0]


def shadow_row(*, on: date, user_id: str, mode: str, close: float, legacy, evidence_rec,
               evidence: ExitEvidence | None, buy_date: str,
               price_bar_date: str = "", deploys_cash: bool = False,
               switch_lands: Callable[[str], bool] | None = None) -> ExitShadowRow:
    """The row comparing the two rules' records for one holding. `buy_date`
    names the holding; `price_bar_date` is the session `close` came from;
    `deploys_cash` and `switch_lands` feed the decision's benchmark
    (`decision_benchmark`). `switch_lands(symbol)` says whether a SWITCH's
    buy of `symbol` would land (`switch_buy_lands`); it is asked only for
    the selling rule's SWITCH. Without it, a SWITCH's buy counts as landing."""
    ev = evidence or ExitEvidence(gaps=["no evidence assembled"])
    disagree = sells(legacy.verdict) != sells(evidence_rec.verdict)
    lands = True
    selling = legacy if sells(legacy.verdict) else evidence_rec
    if disagree and switch_lands is not None and str(selling.verdict).upper() == "SWITCH":
        destination = str(selling.switch_candidate or "").strip().upper()
        lands = bool(destination) and switch_lands(destination)
    return ExitShadowRow(
        date=on.isoformat(), user_id=user_id, symbol=legacy.symbol, buy_date=str(buy_date),
        mode=mode, close=float(close), price_bar_date=str(price_bar_date or ""),
        legacy_verdict=legacy.verdict, legacy_triggers=list(legacy.triggers),
        evidence_verdict=evidence_rec.verdict, evidence_triggers=list(evidence_rec.triggers),
        disagree=disagree,
        benchmark=decision_benchmark(legacy.verdict, evidence_rec.verdict,
                                     deploys_cash=deploys_cash, switch_lands=lands),
        case_broken_reasons=case_broken_reasons(ev, float(close)),
        sessions_held=ev.sessions_held,
        evidence={
            "event_ids": [e.get("id") for e in ev.negative_events],
            "watch_event_ids": [e.get("id") for e in ev.watch_events],
            "research_verdict": ev.research_verdict,
            "research_run_at": ev.research_run_at,
            "invalidation_level": ev.invalidation_level,
            "invalidation_level_at_dive": ev.invalidation_level_at_dive,
            "invalidation_source": ev.invalidation_source,
            "gaps": list(ev.gaps),
        },
    )


# -- Grading and the gate, pure -------------------------------------------------------

def _day(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def first_disagreements(rows: Iterable[dict]) -> tuple[list[dict], int]:
    """The decisions among `rows`: each holding's (symbol and buy date) first
    disagreeing row, oldest first. That day one rule sold the holding and the
    other kept it, so from then on they no longer hold the same position, and
    the holding's later disagreeing rows are not new decisions, whichever
    rule they favour. Returns (decisions, the later rows left out)."""
    dated = sorted((r for r in rows if r.get("disagree") and _day(r.get("date"))),
                   key=lambda r: _day(r.get("date")))
    seen: set[tuple[str, str]] = set()
    decisions, later = [], 0
    for row in dated:
        holding = (str(row.get("symbol") or ""), str(row.get("buy_date") or ""))
        if holding in seen:
            later += 1
            continue
        seen.add(holding)
        decisions.append(row)
    return decisions, later


def horizon_in_basis(quote, record, start: date,
                     decided: date) -> tuple[float | None, str, str, str]:
    """The horizon close `quote` (a pricing.SessionClose) in the price basis
    of the decision's close: the raw close of its bar `start`, taken on the
    review day `decided`. A bonus or split cuts the raw price by its ratio
    and leaves the company's value alone, so the horizon close is multiplied
    by the ratio of every one that went ex after `start` and on or before the
    quote's bar (an ex day's close is already in the new shares). Returns
    (close, note, gap, kind); the note names each ratio applied.

    The ratios come from `record`, what NSE lists for the symbol read at
    grading (corp_actions.ActionRecord; None when it could not be read): a
    stock the acting rule sold has no holding, so no applied actions. When
    the basis cannot be established the close is None, the gap says why, and
    the kind says whether a later read could change it (TEMPORARY) or not
    (LASTING). Checked in this order, the first cause found decides:
      - temporary: the quote is undated or its bar is before `start`; the
        list was not read, or holds rows but none dated;
      - lasting: the list is empty (NSE lists nothing for the symbol) or
        starts after `start` (a bonus or split between could be missing);
      - lasting: a bonus or split went ex after `start` and on or before
        `decided`: the stored close was fetched on the review day and may be
        in either basis;
      - a split or bonus row from after `start` was not read as a ratio (it
        could not be parsed, names other securities or words the record does
        not know), lasting when it is ex on or before the quote's bar,
        temporary after it when the quote is Yahoo's alone (NSE's close did
        not answer): Yahoo's series is adjusted for every action up to the
        day it is read, and NSE's raw close would be graded;
      - NSE lists a change no ratio converts (a demerger, a scheme, a
        consolidation, a capital reduction, a rights issue, or a row of no
        known kind: the record's `basis_changes`) ex after `start`: lasting
        on or before the quote's bar or `decided`, temporary after them when
        the quote is Yahoo's alone;
      - temporary: the quote is Yahoo's alone with a bonus or split ex after
        its bar;
      - lasting: two rows give one day two ratios.

    Example: decided at ₹190 on 23 Oct; a 1:1 bonus (ratio 2) goes ex on
    28 Oct; the horizon's raw close is ₹95, which is ₹190 in the old shares.
    Had 40% of the company been demerged instead, ₹114 is not a fall of 40%,
    and no ratio in NSE's row says what the part that left is worth: no
    re-read changes that, so it is lasting."""
    bar = getattr(quote, "bar_date", None)
    since = start.isoformat()
    if bar is None:
        return None, "", "the horizon close is undated", TEMPORARY
    if bar < start:
        return None, "", (f"the horizon close is from {bar.isoformat()}, before the "
                          f"decision's close ({since})"), TEMPORARY
    if record is None:
        return None, "", ("NSE's list of its corporate actions could not be read, so one "
                          f"since {since} cannot be ruled out"), TEMPORARY
    if not record.covers_from:
        if record.rows:
            return None, "", ("NSE's list of its corporate actions holds no dated row, so "
                              f"one since {since} cannot be ruled out"), TEMPORARY
        return None, "", ("NSE's list of its corporate actions is empty, so one since "
                          f"{since} cannot be ruled out"), LASTING
    if record.covers_from > since:
        return None, "", (f"NSE's list of its corporate actions starts {record.covers_from}, "
                          f"after the decision's close ({since})"), LASTING
    after, review, last = since, decided.isoformat(), bar.isoformat()
    raw = str(getattr(quote, "source", "") or "") in RAW_CLOSE_SOURCES
    actions = [a for a in record.actions if a.kind in SHARE_COUNT_KINDS and a.ratio > 0]
    ex_days = sorted({a.ex_date for a in actions} | set(record.unparsed))
    stored = [d for d in ex_days if after < d <= review]
    if stored:
        return None, "", (f"a bonus or split went ex on {stored[0]}, after the close's bar "
                          f"({after}) and by the review day ({review}), so the stored close "
                          "may be on either side of it"), LASTING
    unread = [d for d in record.unparsed if after < d and (d <= last or not raw)]
    if unread:
        first = min(unread)
        return (None, "", f"NSE lists a split or bonus on {first} that could not be read",
                LASTING if first <= last else TEMPORARY)
    changed = sorted((d, kind) for d, kind in record.basis_changes
                     if after < d and (d <= last or d <= review or not raw))
    if changed:
        ex, kind = changed[0]
        return None, "", (f"NSE lists a {kind} ex {ex}, after the decision's close ({after}), "
                          "and no ratio puts the horizon close in the decision's price basis "
                          "across it"), LASTING if ex <= max(last, review) else TEMPORARY
    if not raw:
        later = [d for d in ex_days if d > last]
        if later:
            return None, "", (f"the horizon close is Yahoo's alone (NSE's did not answer), "
                              f"and Yahoo adjusts it for the bonus or split ex {later[0]}"
                              ), TEMPORARY
    used: dict[tuple[str, str], float] = {}
    for a in sorted(actions, key=lambda a: a.ex_date):
        if not after < a.ex_date <= last:
            continue
        ratio = used.setdefault((a.ex_date, a.kind), a.ratio)
        if abs(ratio - a.ratio) > 1e-9:
            return None, "", (f"NSE lists two {a.kind} ratios ex {a.ex_date} "
                              f"({ratio:g} and {a.ratio:g})"), LASTING
    factor = 1.0
    for ratio in used.values():
        factor *= ratio
    note = ", ".join(f"×{ratio:g} for the {kind} ex {ex}" for (ex, kind), ratio in used.items())
    return float(quote.close) * factor, note, "", ""


def grade_disagreements(rows: Iterable[dict], *, as_of: date,
                        stock_quote_on: Callable[[str, date], object] | None,
                        bench_close_on: Callable[[date], float],
                        corp_actions: Callable[[str], object] | None,
                        horizons: Iterable[int] = GRADE_HORIZONS_TD) -> list[dict]:
    """One grade per decision (`first_disagreements`) and horizon, for rows
    decided on or before `as_of`. Status "pending" while the horizon ends
    after `as_of` (no price is read); "ungraded" when the row names no
    benchmark (`decision_benchmark`), a close the benchmark needs is missing,
    or the horizon close's price basis cannot be established
    (`horizon_in_basis`, or `registry_break`; `no_basis` says why). An
    ungraded grade's `no_result` is LASTING when no later read can change
    its cause (`horizon_in_basis`'s kind, or a registry basis change), else
    TEMPORARY. Else "graded" with:

    - `return_pct`: the stock's own return, in one price basis
      (`horizon_in_basis`; `basis` names the ratios applied);
      `excess_pct`: over the Nifty (None when the Nifty is missing and the
      benchmark is cash);
    - `gap_pct`: against the row's benchmark (`return_pct` for cash,
      `excess_pct` for the Nifty), and `right`, whether the evidence rule was;
    - `result_pct`: the evidence rule's result, +gap when it kept the stock
      and -gap when it sold. `nifty_result_pct` is the same against the Nifty.

    Prices: the row's own close; the stock's close on the horizon's day, with
    its bar and source (`stock_quote_on(symbol, day)`, a pricing.SessionClose);
    the Nifty on the close's own session (`price_bar_date`, else the review
    day) and the horizon's day; nothing after the horizon's day.
    `corp_actions(symbol)` is the symbol's corp_actions.ActionRecord, read at
    grading. The benchmark is read from the row, never from today's
    configuration."""
    out: list[dict] = []
    decisions, _later = first_disagreements(
        r for r in rows if (_day(r.get("date")) or date.max) <= as_of)
    for row in decisions:
        decided = _day(row.get("date"))
        start = _day(row.get("price_bar_date"))
        if start is None or start > decided:
            start = decided
        symbol = str(row.get("symbol") or "")
        benchmark = str(row.get("benchmark") or "")
        evidence_sold = sells(row.get("evidence_verdict"))
        sign = -1 if evidence_sold else 1
        for horizon in horizons:
            matured = trading_days_after(decided, horizon)
            grade = {"date": decided.isoformat(), "symbol": symbol,
                     "buy_date": str(row.get("buy_date") or ""), "horizon_td": horizon,
                     "priced": start.isoformat(), "matures": matured.isoformat(),
                     "evidence_sold": evidence_sold, "benchmark": benchmark,
                     "status": "pending", "return_pct": None, "excess_pct": None,
                     "gap_pct": None, "result_pct": None, "nifty_result_pct": None,
                     "right": None, "basis": "", "no_basis": "", "no_result": ""}
            if matured > as_of:
                out.append(grade)
                continue
            try:
                if benchmark not in BENCHMARKS:
                    raise ValueError(f"the row names no benchmark ({benchmark!r})")
                if stock_quote_on is None:
                    raise ValueError("no stock price source")
                quote = stock_quote_on(symbol, matured)
                if getattr(quote, "close", None) is None:
                    raise ValueError("no close")
                horizon_close, grade["basis"], grade["no_basis"], kind = horizon_in_basis(
                    quote, _actions(corp_actions, symbol), start, decided)
                broken = "" if horizon_close is None else registry_break(symbol, start, matured)
                if broken:
                    horizon_close, grade["basis"], grade["no_basis"], kind = (
                        None, "", broken, LASTING)
                if horizon_close is None:
                    logger.info("[exit_shadow] %s %s @%dtd: no result (%s): %s", symbol, decided,
                                horizon, kind, grade["no_basis"])
                    grade.update(status="ungraded", no_result=kind)
                    out.append(grade)
                    continue
                ret = pct_change(float(row["close"]), horizon_close)
                try:
                    over = excess(ret, pct_change(float(bench_close_on(start)),
                                                  float(bench_close_on(matured))))
                except Exception:
                    if benchmark == "nifty":
                        raise
                    over = None
            except Exception as exc:
                logger.debug("[exit_shadow] %s %s @%dtd ungraded: %s", symbol, decided,
                             horizon, exc)
                grade.update(status="ungraded", no_result=TEMPORARY)
                out.append(grade)
                continue
            gap = ret if benchmark == "cash" else over
            grade.update(status="graded", return_pct=ret, excess_pct=over, gap_pct=gap,
                         result_pct=sign * gap,
                         nifty_result_pct=None if over is None else sign * over,
                         right=is_correct("EXIT" if evidence_sold else "HOLD", gap))
            out.append(grade)
    return out


def registry_break(symbol: str, start: date, until: date) -> str:
    """Why the instrument registry (config/instruments.yaml) puts closes of
    `symbol` from `start` and from `until` on two price bases ("" when it
    does not): a demerger or relisting it records between them
    (symbol_resolver.identity_break), which NSE's list may not show. Grading
    asks up to the horizon's day, the day its close is resolved for."""
    broken = identity_break(symbol, start, until)
    return f"the instrument registry says the {broken}" if broken else ""


def _actions(corp_actions: Callable[[str], object] | None, symbol: str):
    """The symbol's ActionRecord, or None when it could not be read (the
    basis is then unknown, never assumed)."""
    if corp_actions is None:
        return None
    try:
        return corp_actions(symbol)
    except Exception as exc:
        logger.warning("[exit_shadow] corporate actions unread for %s: %s", symbol, exc)
        return None


def _units(pct: float) -> int:
    return round(pct * _RESULT_UNITS)


def _mean(values: list[float]) -> float | None:
    return sum(_units(v) for v in values) / len(values) / _RESULT_UNITS if values else None


def tally(grades: Iterable[dict], horizon: int) -> dict:
    """Counts at one horizon: graded, right, ungraded and pending, with the
    graded decisions' mean result against their own benchmarks and, beside
    it, against the Nifty (over those the Nifty priced). `no_basis` counts
    the ungraded whose price basis is unknown (the rest had no price), and
    `no_basis_symbols` names their stocks."""
    rows = [g for g in grades if g["horizon_td"] == horizon]
    graded = [g for g in rows if g["status"] == "graded"]
    no_basis = [g for g in rows if g["status"] == "ungraded" and g.get("no_basis")]
    return {"horizon_td": horizon, "graded": len(graded),
            "right": sum(1 for g in graded if g["right"]),
            "ungraded": sum(1 for g in rows if g["status"] == "ungraded"),
            "no_basis": len(no_basis),
            "no_basis_symbols": sorted({g["symbol"] for g in no_basis}),
            "pending": sum(1 for g in rows if g["status"] == "pending"),
            "vs_cash": sum(1 for g in graded if g.get("benchmark") == "cash"),
            "vs_nifty": sum(1 for g in graded if g.get("benchmark") == "nifty"),
            "mean_result_pct": _mean([g["result_pct"] for g in graded]),
            "mean_nifty_result_pct": _mean([g["nifty_result_pct"] for g in graded
                                            if g.get("nifty_result_pct") is not None])}


def gate_look(grades: Iterable[dict]) -> dict:
    """This week's look at the switch gate. The decisions (one per holding)
    whose 30 sessions have ended are `matured`. One with a LASTING gap at 10
    sessions, at 30 or at both (`grade_disagreements`: its result can never
    be known) is set aside at both horizons and named in `set_aside` with
    its reason; the gate judges the rest. Any other missing grade never
    helps the evidence rule: it counts as not right, and it fails the money
    check at its horizon, because its result is unknown and no stand-in value
    could be guaranteed not to flatter the rule.

    - not_enough: fewer than GATE_MIN_MATURED judged, or their review days
      span less than GATE_MIN_SPAN_DAYS;
    - fail: at 10 or at 30 sessions, the evidence rule right on less than
      GATE_MIN_RIGHT_PCT, or its mean result (`grade_disagreements`) below
      GATE_MIN_MEAN_RESULT_PCT or unknown; or one stock more than
      GATE_MAX_STOCK_PCT of them. `worse` is true when such a fail shows
      the evidence rule behind in count or money: right on less than
      GATE_MIN_RIGHT_PCT even counting every unknown result as right, or a
      mean below the floor at a horizon whose results are all known. A fail
      only for a missing result or one stock's share leaves it false;
    - cannot_judge: none of these, but more than GATE_MAX_SET_ASIDE set
      aside, or more than GATE_MAX_SET_ASIDE_PCT of `matured`. Only a pass
      becomes it, and it is never a pass (`recommends`);
    - pass: none of these. A pass means "not worse": at least as often right
      as the price-path rule, and no money lost against it. Half right is
      what a rule with no skill reaches about half the time, so a pass is
      not evidence that the rule is better. `better` is true when a pass is
      also right on at least BETTER_RIGHT_PCT at both horizons with a
      positive mean (11 of 15, unlikely by chance); it is a label only.

    Example: right on 8 of 15. The 8 saved 2% each, the 7 wrong ones cost
    10% each: (8 x 2 - 7 x 10) / 15 = -3.6% a decision. It fails. Add a
    16th, a sale of a stock that demerged three sessions later: it is set
    aside (1 of 16), and the 15 still fail."""
    by_key: dict[tuple[str, str], dict[int, dict]] = {}
    for g in grades:
        by_key.setdefault((g["date"], g["symbol"]), {})[g["horizon_td"]] = g
    matured = sorted(k for k, hs in by_key.items()
                     if GATE_HORIZON_TD in hs and hs[GATE_HORIZON_TD]["status"] != "pending")
    aside = [k for k in matured
             if any(by_key[k].get(h, {}).get("no_result") == LASTING for h in GRADE_HORIZONS_TD)]
    population = [k for k in matured if k not in aside]
    n = len(population)
    right = {h: sum(1 for k in population if by_key[k].get(h, {}).get("right") is True)
             for h in GRADE_HORIZONS_TD}
    # Money, exactly: the sum of the results in 1/10,000 of a point, and the
    # decisions with no result at that horizon.
    total, unknown = {}, {}
    for h in GRADE_HORIZONS_TD:
        got = [by_key[k].get(h) or {} for k in population]
        known = [g["result_pct"] for g in got
                 if g.get("status") == "graded" and g.get("result_pct") is not None]
        total[h] = sum(_units(v) for v in known)
        unknown[h] = n - len(known)
    days = [date.fromisoformat(d) for d, _ in population]
    span = (max(days) - min(days)).days if days else 0
    top_symbol, top_count = (Counter(s for _, s in population).most_common(1) or [("", 0)])[0]
    look = {"matured": len(matured), "judged": n,
            "set_aside": [{"date": d, "symbol": s, "reason": _lasting_reason(by_key[(d, s)])}
                          for d, s in aside],
            "right": {str(h): right[h] for h in GRADE_HORIZONS_TD},
            "mean_result_pct": {str(h): (None if unknown[h] or not n
                                         else total[h] / n / _RESULT_UNITS)
                                for h in GRADE_HORIZONS_TD},
            "unknown_result": {str(h): unknown[h] for h in GRADE_HORIZONS_TD},
            "span_days": span, "top_stock": top_symbol, "top_stock_count": top_count,
            "better": False, "worse": False, "reasons": []}
    if n < GATE_MIN_MATURED or span < GATE_MIN_SPAN_DAYS:
        if n < GATE_MIN_MATURED:
            look["reasons"].append(f"{n} of the {GATE_MIN_MATURED} decisions it needs "
                                   f"have reached {GATE_HORIZON_TD} sessions"
                                   + (f", not counting {len(aside)} set aside" if aside else ""))
        if span < GATE_MIN_SPAN_DAYS:
            look["reasons"].append(f"they span {span} days of the {GATE_MIN_SPAN_DAYS} "
                                   "(8 weeks) it needs")
        look["status"] = NOT_ENOUGH
        return look
    floor = _units(GATE_MIN_MEAN_RESULT_PCT) * n
    for h in GRADE_HORIZONS_TD:
        # Whole-number comparison: 8 of 16 is exactly 50%, which passes.
        if right[h] * 100 < GATE_MIN_RIGHT_PCT * n:
            look["reasons"].append(f"right on {right[h]} of {n} at {h} sessions "
                                   f"(needs {GATE_MIN_RIGHT_PCT:.0f}%)")
    for h in GRADE_HORIZONS_TD:
        if unknown[h]:
            look["reasons"].append(f"{_n(unknown[h], 'decision')} with no result at {h} "
                                   "sessions, so the money check cannot pass")
        elif total[h] < floor:
            look["reasons"].append(f"its mean result at {h} sessions is "
                                   f"{total[h] / n / _RESULT_UNITS:+.2f}% "
                                   f"(needs at least {GATE_MIN_MEAN_RESULT_PCT:+.2f}%)")
    if top_count * 100 > GATE_MAX_STOCK_PCT * n:
        look["reasons"].append(f"{top_symbol} is {top_count} of the {n} "
                               f"(more than {GATE_MAX_STOCK_PCT:.0f}%)")
    if look["reasons"]:
        look["worse"] = any(
            (right[h] + unknown[h]) * 100 < GATE_MIN_RIGHT_PCT * n
            or (not unknown[h] and total[h] < floor) for h in GRADE_HORIZONS_TD)
        look["status"] = FAIL
        return look
    # The cap, in whole numbers: 2 of 20 is exactly 10%, which it allows.
    if len(aside) > GATE_MAX_SET_ASIDE:
        look["reasons"].append(f"{len(aside)} of the {len(matured)} decisions are set aside "
                               f"(at most {GATE_MAX_SET_ASIDE} may be)")
    elif len(aside) * 100 > GATE_MAX_SET_ASIDE_PCT * len(matured):
        look["reasons"].append(f"{len(aside)} of the {len(matured)} decisions are set aside "
                               f"(more than {GATE_MAX_SET_ASIDE_PCT:.0f}%)")
    look["status"] = CANNOT_JUDGE if look["reasons"] else PASS
    look["better"] = look["status"] == PASS and all(
        right[h] * 100 >= BETTER_RIGHT_PCT * n and total[h] > 0 for h in GRADE_HORIZONS_TD)
    return look


def _lasting_reason(by_horizon: dict[int, dict]) -> str:
    """The reason of a set-aside decision's first lasting grade, by horizon."""
    return next(by_horizon[h].get("no_basis") or "" for h in GRADE_HORIZONS_TD
                if by_horizon.get(h, {}).get("no_result") == LASTING)


def recommends(look: dict, previous_look: dict | None) -> bool:
    """The switch is recommended when this week's look and the week before's
    both pass (GATE_LOOKS = 2). A week with no stored look breaks the run."""
    return (look.get("status") == PASS and isinstance(previous_look, dict)
            and previous_look.get("status") == PASS)


def latest_acting(rows: Iterable[dict]) -> dict | None:
    """The rule whose verdict was acted on at the latest review recorded in
    `rows`, and that review's day: {"rule": "evidence" | "legacy", "date"}.
    Each row's `mode` says it. A review under `legacy` writes no row, so this
    names the last recorded review and says nothing about today's setting. Of
    the latest day's rows, the one written last counts. None when no row
    names its mode and day."""
    dated = [(day, r["mode"]) for r in rows
             if (day := _day(r.get("date"))) and r.get("mode") in MODES]
    if not dated:
        return None
    day, mode = sorted(dated, key=lambda pair: pair[0])[-1]
    return {"rule": acting_rule(mode), "date": day.isoformat()}


def scorecard_block(rows: Iterable[dict], *, as_of: date,
                    stock_quote_on: Callable[[str, date], object] | None,
                    bench_close_on: Callable[[date], float],
                    corp_actions: Callable[[str], object] | None,
                    previous_look: dict | None = None) -> dict:
    """The weekly scorecard's exit-rule block, from rows decided by `as_of`:
    `rows` holding-days reviewed, `decisions` (one per holding),
    `repeat_days`, the later disagreeing days of the same holdings, and
    `acting`, the rule acting at the latest of those reviews
    (`latest_acting`). The prices and corporate actions are
    `grade_disagreements`'s."""
    rows = [r for r in rows if (_day(r.get("date")) or date.max) <= as_of]
    decisions, later = first_disagreements(rows)
    grades = grade_disagreements(rows, as_of=as_of, stock_quote_on=stock_quote_on,
                                 bench_close_on=bench_close_on, corp_actions=corp_actions)
    look = gate_look(grades)
    return {"rows": len(rows), "decisions": len(decisions), "repeat_days": later,
            "acting": latest_acting(rows),
            "tally": [tally(grades, h) for h in GRADE_HORIZONS_TD],
            "gate": look, "recommend": recommends(look, previous_look)}


# -- PR-013: what waiting cost, and the decision pace (reports; they change nothing) ---

def kept_decisions(rows: Iterable[dict]) -> list[dict]:
    """The decisions (`first_disagreements`) in which the evidence rule kept
    the stock and the price-path rule sold it."""
    decisions, _later = first_disagreements(rows)
    return [r for r in decisions
            if sells(r.get("legacy_verdict")) and not sells(r.get("evidence_verdict"))]


def _series_gap(record, symbol: str, start: date, until: date) -> str:
    """Why closes of `symbol` from `start` to `until` may not be in one price
    basis ("" when nothing says so): NSE's list of its corporate actions
    could not be read, is empty, holds no dated row or starts after `start`,
    or lists a bonus, a split, a row not read as a ratio or a change no ratio
    converts ex after `start` and on or before `until`; or the instrument
    registry records a demerger or relisting between them."""
    since, last = start.isoformat(), until.isoformat()
    if record is None:
        return "NSE's list of its corporate actions could not be read"
    if not record.covers_from:
        return ("NSE's list of its corporate actions holds no dated row" if record.rows
                else "NSE's list of its corporate actions is empty")
    if record.covers_from > since:
        return f"NSE's list of its corporate actions starts {record.covers_from}, after {since}"
    ex = sorted([(a.ex_date, a.kind) for a in record.actions if a.kind in SHARE_COUNT_KINDS]
                + [(d, "bonus or split") for d in record.unparsed]
                + list(record.basis_changes))
    inside = [(d, kind) for d, kind in ex if since < d <= last]
    if inside:
        return f"NSE lists a {inside[0][1]} ex {inside[0][0]}"
    return registry_break(symbol, start, until)


def waiting_cost(rows: Iterable[dict], *, as_of: date,
                 stock_series: Callable[[str, date], object] | None,
                 corp_actions: Callable[[str], object] | None,
                 horizons: Iterable[int] = GRADE_HORIZONS_TD) -> dict:
    """What waiting cost (PR-013): for each decision decided by `as_of` in
    which the evidence rule kept the stock the price-path rule sold
    (`kept_decisions`), the lowest close in the sessions after the review day
    up to and including the horizon's day, against the close the decision
    was made at (`price_bar_date`'s, else the review day's), as a fall: 0
    when it never closed below it. A horizon that ends after `as_of` is
    pending; no close after the horizon's day is read.

    `stock_series(symbol, since)` gives the stock's daily closes from `since`
    as (day, close) pairs, all from one series, so the decision's close and
    the later closes are in one price basis (a dividend counts as received).
    A decision has no result at a horizon when that series lacks the
    decision's close or any session's close in the window, or when a bonus,
    a split or another change of price basis could fall inside it
    (`_series_gap`): a missing close could hide the lowest one."""
    rows = [r for r in rows if (_day(r.get("date")) or date.max) <= as_of]
    kept = kept_decisions(rows)

    def priced(row: dict) -> date:
        decided, start = _day(row.get("date")), _day(row.get("price_bar_date"))
        return decided if start is None or start > decided else start
    since: dict[str, date] = {}               # each symbol's series is read once, from its first
    for row in kept:
        symbol = str(row.get("symbol") or "")
        since[symbol] = min(since.get(symbol, date.max), priced(row))
    series: dict[str, object] = {}
    per_h = {h: {"horizon_td": h, "kept": len(kept), "graded": 0, "pending": 0,
                 "no_result": 0, "never_below": 0, "median_fall_pct": None,
                 "worst_fall_pct": None, "worst_symbol": "", "no_result_symbols": [],
                 "falls": []}
             for h in horizons}
    for row in kept:
        decided, start = _day(row.get("date")), priced(row)
        symbol = str(row.get("symbol") or "")
        for h, out in per_h.items():
            matured = trading_days_after(decided, h)
            if matured > as_of:
                out["pending"] += 1
                continue
            fall, why = None, ""
            try:
                gap = _series_gap(_actions(corp_actions, symbol), symbol, start, matured)
                if gap:
                    raise ValueError(gap)
                if stock_series is None:
                    raise ValueError("no price series")
                if symbol not in series:
                    series[symbol] = {d: float(c) for d, c in stock_series(symbol, since[symbol])
                                      if c is not None and float(c) > 0}
                closes = series[symbol]
                if start not in closes:
                    raise ValueError(f"no close on {start.isoformat()}")
                window = trading_dates(decided + timedelta(days=1), matured)
                missing = [d for d in window if d not in closes]
                if missing:
                    raise ValueError(f"no close on {missing[0].isoformat()}"
                                     + (f" and {len(missing) - 1} more sessions"
                                        if len(missing) > 1 else ""))
                lowest = min(closes[d] for d in window)
                fall = min(0.0, round(pct_change(closes[start], lowest), 4))
            except Exception as exc:
                why = str(exc)
            if fall is None:
                logger.info("[exit_shadow] waiting cost %s %s @%dtd: no result (%s)",
                            symbol, decided, h, why)
                out["no_result"] += 1
                out["no_result_symbols"].append(symbol)
                continue
            out["graded"] += 1
            out["never_below"] += fall == 0.0
            out["falls"].append({"symbol": symbol, "date": decided.isoformat(),
                                 "fall_pct": fall})
    for out in per_h.values():
        falls = [f["fall_pct"] for f in out["falls"]]
        if falls:
            worst = min(out["falls"], key=lambda f: (f["fall_pct"], f["date"], f["symbol"]))
            out.update(median_fall_pct=statistics.median(falls),
                       worst_fall_pct=worst["fall_pct"], worst_symbol=worst["symbol"])
        out["no_result_symbols"] = sorted(set(out["no_result_symbols"]))
    return {"kept": len(kept), "horizons": list(per_h.values())}


def gate_pace(rows: Iterable[dict], *, week_monday: date, as_of: date) -> dict:
    """The decision pace and the earliest week the switch gate could pass at
    it (PR-013): arithmetic, not a forecast. The pace is the decisions
    (`first_disagreements`) whose review day is in the PACE_WEEKS weeks
    ending `as_of`, a week. Later decisions are taken to come evenly at that
    pace after `as_of`, the m-th ceil(7m / pace) days on.

    With the gate's constants: a look judges the decisions whose
    GATE_HORIZON_TD sessions have ended, and needs GATE_MIN_MATURED of them
    whose review days span GATE_MIN_SPAN_DAYS. Decisions mature in the order
    they were made, so the first look that can pass is the week of the 30th
    session after the k-th decision, for the smallest k >= GATE_MIN_MATURED
    whose review day is GATE_MIN_SPAN_DAYS after the first's; a
    recommendation needs GATE_LOOKS passing looks in a row, so it can come
    GATE_LOOKS - 1 weeks later. Example: 6 decisions, the first on 1 Dec, at
    one a week: the 15th comes 9 weeks after `as_of`, and its 30th session
    sets the week. A pass is not assumed; this is the earliest it can be."""
    rows = [r for r in rows if (_day(r.get("date")) or date.max) <= as_of]
    decisions, _later = first_disagreements(rows)
    days = sorted(_day(r.get("date")) for r in decisions)
    since = week_monday - timedelta(weeks=PACE_WEEKS - 1)
    recent = sum(1 for d in days if since <= d <= as_of)
    pace = recent / PACE_WEEKS
    out = {"weeks": PACE_WEEKS, "from": since.isoformat(), "recent": recent,
           "per_week": pace, "decisions": len(days),
           "first": days[0].isoformat() if days else None,
           "first_pass_week": None, "recommend_week": None, "already": False}

    def nth(k: int) -> date | None:            # the k-th decision, 1-based
        if k <= len(days):
            return days[k - 1]
        if pace <= 0:
            return None
        return as_of + timedelta(days=math.ceil(7 * (k - len(days)) / pace))

    k = GATE_MIN_MATURED
    first = nth(1)
    while first is not None:
        kth = nth(k)
        if kth is None:
            break
        if (kth - first).days >= GATE_MIN_SPAN_DAYS:
            look = week_of(trading_days_after(kth, GATE_HORIZON_TD))
            out.update(first_pass_week=look.monday.isoformat(),
                       recommend_week=(look.monday + timedelta(weeks=GATE_LOOKS - 1)).isoformat(),
                       already=look.monday <= week_monday)
            break
        k += 1
    return out


def _n(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


def scorecard_text(block: dict) -> str:
    """The block in plain words, for the scorecard line. It first names the
    rule acting at the latest recorded review. Each horizon names the count
    right and the mean result against where the money went (cash or the
    Nifty, per decision), with the mean against the Nifty beside it. The gate
    is worded for the acting rule: with the evidence rule acting, a pass
    supports keeping it, and a fail says whether it shows that rule doing
    worse (`gate_look`'s `worse`), or that it cannot yet say while a result
    is unknown; otherwise a pass recommends the switch."""
    bits = []
    for t in block["tally"]:
        if t["graded"]:
            bit = (f"at {t['horizon_td']} sessions it was right on {t['right']} of "
                   f"{t['graded']}, averaging {t['mean_result_pct']:+.2f}% a decision")
            if t.get("vs_cash"):
                bit += (f" against where the money went ({t['vs_cash']} against cash, "
                        f"{t.get('vs_nifty', 0)} against the Nifty")
                if t.get("mean_nifty_result_pct") is not None:
                    bit += f"; {t['mean_nifty_result_pct']:+.2f}% against the Nifty alone"
                bit += ")"
            else:
                bit += " against the Nifty"
            bits.append(bit)
        else:
            bits.append(f"at {t['horizon_td']} sessions none graded yet")
    acting = block.get("acting")
    evidence_acts = bool(acting) and acting["rule"] == "evidence"
    text = ""
    if acting:
        reviewed = _day(acting["date"])
        now, beside = (("evidence", "price-path") if evidence_acts
                       else ("price-path", "evidence"))
        text = (f"Acting at the latest recorded review ({reviewed.day} {reviewed:%b}): the "
                f"{now} rule; the {beside} rule's verdict is recorded beside it. ")
    text += (f"The price-path rule and the evidence rule disagreed on "
             f"{_n(block['decisions'], 'decision')} in {block['rows']} holding-days reviewed")
    if block.get("repeat_days"):
        text += (f" (a holding counts once, on the first day the rules differed; "
                 f"{_n(block['repeat_days'], 'later day')} of the same disagreements "
                 f"{'is' if block['repeat_days'] == 1 else 'are'} not counted)")
    text += "; " + "; ".join(bits) + "."
    pending = [f"{t['pending']} short of {t['horizon_td']} sessions"
               for t in block["tally"] if t["pending"]]
    missing = []
    for t in block["tally"]:
        no_price = t["ungraded"] - t.get("no_basis", 0)
        if no_price:
            missing.append(f"{no_price} with no price at {t['horizon_td']} sessions")
        if t.get("no_basis"):
            missing.append(f"{t['no_basis']} with no result at {t['horizon_td']} sessions, "
                           "as a corporate action could not be ruled out or allowed for "
                           f"({', '.join(t.get('no_basis_symbols') or [])})")
    if pending or missing:
        joined = "; ".join(pending + missing)
        text += " " + joined[0].upper() + joined[1:] + "."
    look = block["gate"]
    verdict = ("not worse than the price-path rule in count and money"
               + (f"; better: right on at least {BETTER_RIGHT_PCT:.0f}% with a positive mean"
                  if look.get("better") else ""))
    if block.get("recommend"):
        text += f" Switch gate: passed two weeks running ({verdict}), " + (
            "which supports keeping the evidence rule. The owner decides." if evidence_acts
            else "so the evidence rule may replace the price-path rule. The owner decides.")
    elif look["status"] == PASS:
        text += f" Switch gate: passed this week ({verdict}); " + (
            "a second passing week running would support keeping the evidence rule."
            if evidence_acts else "it must pass again next week.")
    elif look["status"] == FAIL:
        text += " Switch gate: fails (" + "; ".join(look["reasons"]) + ")."
        if evidence_acts:
            if look.get("worse"):
                text += (" That is a reason to consider the rollback to the price-path rule. "
                         "The owner decides.")
            elif any((look.get("unknown_result") or {}).values()):
                text += (" Some results are still unknown, so this does not yet show whether "
                         "the evidence rule is doing worse than the price-path rule.")
            else:
                text += (" That does not show the evidence rule doing worse than the "
                         "price-path rule.")
    elif look["status"] == CANNOT_JUDGE:
        text += " Switch gate: cannot judge (" + "; ".join(look["reasons"]) + ")."
    else:
        text += " Switch gate: not yet (" + "; ".join(look["reasons"]) + ")."
    aside = look.get("set_aside") or []
    if aside:
        text += (" Set aside, as " + ("its result" if len(aside) == 1 else "their results")
                 + " can never be known: "
                 + "; ".join(f"{a['symbol']}, decided {a['date']}: {a['reason']}" for a in aside)
                 + ".")
    return text


def previous_week_look(scorecards: Iterable[dict], week_monday: date) -> dict | None:
    """The gate look stored with the week before the one starting `week_monday`."""
    prev = (week_monday - timedelta(days=7)).isoformat()
    for row in scorecards:
        if row.get("week_start") == prev:
            return ((row.get("exit_rule") or {}).get("gate")
                    if isinstance(row.get("exit_rule"), dict) else None)
    return None
