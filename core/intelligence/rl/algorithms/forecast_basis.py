"""FIX-078: a stored forecast, read in the share basis of the session it is compared with.

A forecast's prices are in rupees a share of the day it was drawn. A bonus or a split changes
how many shares the same company is, not what it is worth, so from the ex-date the rest of the
path is divided by its ratio. Example: drawn from ₹1,000 to end at ₹980; a 1:1 bonus goes ex;
the close is ₹500. The path now ends at ₹490, 2% under the close. Read as stored it says "up
96%": the exits that need a falling path cannot fire, and a flat path tops up.

`rows_on` converts at the moment of reading and nothing stored is rewritten, so a decision for a
session before the ex-date still reads the rupees it was made in. The advisor hands it the list
its corporate-action sync just read; the daily review reads its own (`listed_actions`).

What no ratio converts (a demerger, a rights issue, a row that cannot be read) gives no price at
all, only the reason: the rule of `exit_shadow.horizon_in_basis`, FIX-016.
"""
from __future__ import annotations

import logging
from datetime import date, datetime

from core.intelligence.rl.nse_calendar import (
    IST, next_trading_day, session_close_at, trading_days_ago)

logger = logging.getLogger(__name__)

_RATIO_KINDS = ("bonus", "split")
_NO_RATIO_KINDS = ("demerger", "relisting")     # applied by the operator's reconciliation


def _changes(record, applied) -> list[tuple[str, str, float | None]]:
    """(ex-date, what, ratio) of every change of share basis, oldest first; the ratio is None
    when there is none to use. `record` is what NSE lists (corp_actions.ActionRecord), `applied`
    what the holding's sync has applied, for a day NSE gave no list."""
    ratios: dict[tuple[str, str], set[float]] = {}
    for a in getattr(record, "actions", ()):
        if a.kind in _RATIO_KINDS and a.ratio > 0:
            ratios.setdefault((a.ex_date, a.kind), set()).add(a.ratio)
    listed = set(ratios)
    for a in applied:
        if a.kind in _RATIO_KINDS and a.ratio > 0 and (a.ex_date, a.kind) not in listed:
            ratios.setdefault((a.ex_date, a.kind), set()).add(a.ratio)
    out: list[tuple[str, str, float | None]] = [
        (ex, f"{kind} (×{min(r):g})", min(r)) if len(r) == 1
        else (ex, f"{kind} with two ratios ({min(r):g} and {max(r):g})", None)
        for (ex, kind), r in ratios.items()]
    out += [(ex, "split or bonus that could not be read", None)
            for ex in getattr(record, "unparsed", ())]
    out += [(ex, kind, None) for ex, kind in getattr(record, "basis_changes", ())]
    out += [(a.ex_date, a.kind, None) for a in applied if a.kind in _NO_RATIO_KINDS]
    return sorted(out, key=lambda c: c[:2])


def _runs(env) -> list[tuple[str, datetime | None, date, date]]:
    """The runs that drew `env`'s rows, oldest first: (rows after this date are its, and only of
    sessions still open at this time; the session its close is from; the day it ran).

    The month's run records its day, not the close it took: the session before that day, or that
    day's own after 15:30. A re-forecast takes the reviewed session's close when it runs on a later
    day, else as the month's run does. One stored before FIX-027 has no time: it ran on the session
    or the next one."""
    issued = date.fromisoformat(str(env.generated_at)[:10])
    runs: list[tuple[str, datetime | None, date, date]] = [
        ("", None, trading_days_ago(issued, 1), issued)]
    for event in env.reforecast_history:
        of = date.fromisoformat(event.date[:10])
        if not event.at:
            runs.append((of.isoformat(), None, trading_days_ago(of, 1), next_trading_day(of)))
            continue
        at = datetime.fromisoformat(event.at)
        at = at.astimezone(IST) if at.tzinfo else at.replace(tzinfo=IST)
        drawn_from = of if at.date() > of else trading_days_ago(of, 1)
        runs.append((of.isoformat(), at, drawn_from, at.date()))
    return runs


def _drew(run, day: str) -> bool:
    after, at, _from, _ran = run
    return day > after and (at is None or session_close_at(date.fromisoformat(day)) > at)


def _factor(run, on: date, changes) -> tuple[float, str]:
    """(what the run's prices are divided by to be in `on`'s shares, "") or (0.0, why not)."""
    _after, _at, drawn_from, ran = run
    factor = 1.0
    for ex, what, ratio in changes:
        day = date.fromisoformat(ex)
        if min(on, drawn_from) < day <= ran:
            # NSE's close is in the shares of its own day, Yahoo's in those of the day it is read;
            # and a path drawn after `on` may be in shares `on` did not have yet.
            return 0.0, (f"a {what} went ex on {ex}; the forecast was drawn on {ran} from the close "
                         f"of {drawn_from}, so it may not be in the shares of {on}")
        if day <= drawn_from or day > on:
            continue                                    # in that close already, or still to come
        if ratio is None:
            return 0.0, (f"the forecast was made on {ran}, before a {what} on {ex}, and no ratio "
                         "converts it")
        factor *= ratio
    return factor, ""


def rows_on(env, on: date, record=None, applied=()):
    """(`env` with its prices in the shares of session `on`, {row date: why} of the rows left out
    because no ratio puts them there). `env` itself when no change of basis is listed; otherwise
    a copy, for reading only: never save it.

    `record`: what NSE lists for the stock (corp_actions.ActionRecord). `applied`: the holding's
    applied actions. An empty list reads as "no change", as the holding's own sync reads it."""
    changes = _changes(record, applied)
    if not changes:
        return env, {}
    try:
        runs = _runs(env)
    except ValueError as exc:
        why = f"the day the forecast was made cannot be read ({exc})"
        return env.model_copy(update={"daily_forecasts": []}), {
            f.date: why for f in env.daily_forecasts}
    factors = [_factor(run, on, changes) for run in runs]
    rows, gaps, used = [], {}, set()
    for row in env.daily_forecasts:
        drawn = max(i for i, run in enumerate(runs) if _drew(run, row.date))
        factor, why = factors[drawn]
        if why:
            gaps[row.date] = why
            continue
        used.add(factor)
        rows.append(row if factor == 1.0 else row.model_copy(update={
            k: round(v / factor, 4) for k in ("predicted_close", "price_lower", "price_upper")
            if (v := getattr(row, k)) is not None}))
    if used - {1.0}:
        logger.info("[forecast_basis] %s: the forecast is read in the shares of %s, divided by %s",
                    env.ticker, on, ", ".join(f"{f:g}" for f in sorted(used - {1.0})))
    return env.model_copy(update={"daily_forecasts": rows}), gaps


def _reaches(listed, on: date) -> bool:
    """Does the stored list answer for the two months up to `on`, longer than any forecast runs? The
    19:00 job stores an empty answer like any other, so one that names no stock in them does not."""
    from services.data.fetchers.corporate_action_list import _lists_rows_to, _two_months_to
    return (bool(listed.covers_from) and listed.covers_from <= _two_months_to(on).isoformat()
            and min(listed.fetched_on, listed.covers_to) >= on.isoformat()
            and _lists_rows_to(on, listed.rows))


def listed_actions(ticker: str, on: date):
    """What NSE lists for `ticker` up to session `on` (corp_actions.ActionRecord), or None when it
    could not be read. The list of the whole market the 19:00 job stores, one local read, when it
    was read on `on` or later (the 16:30 review grades the session before); else NSE is asked for
    this stock. Either is asked for the code NSE lists it under (TVSMOTORS: TVSMOTOR).

    A stock with no row in the stored list had no change only if that list would hold one: a company
    on NSE's main board (FIX-076's rule). A fund or a small company (SME) is never in it, so NSE is
    asked for the stock itself: its own list has a fund's splits."""
    from backend.shared.data.fetchers.symbol_resolver import nse_symbol
    from core.audit.price_basis import _always_listed
    from core.portfolio.corp_actions import action_record
    from services.data.fetchers import bhavcopy, corporate_action_list, corporate_events
    code = nse_symbol(ticker, on).strip().upper()
    listed = corporate_action_list.load_action_list()
    if listed is not None and _reaches(listed, on):
        rows = [r for r in listed.rows if str(r.get("symbol") or "").strip().upper() == code]
        if rows or _always_listed(code, bhavcopy.load_listing()):
            return action_record(rows, ticker)
    try:
        return action_record(corporate_events.read_corp_actions(code), ticker)
    except Exception as exc:
        logger.warning("[forecast_basis] %s: NSE's corporate actions up to %s could not be read: "
                       "%s", ticker, on, exc)
        return None
