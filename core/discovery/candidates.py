"""
The ideas one portfolio's autopilot may buy on a review day (PR-004).

The autopilot buys an idea as a SWITCH destination, or with idle cash when
deployment is on (core/portfolio/deployment.py). Either way it buys only
from this list, which has two sources:

- **Shelf ideas whose deep dive is fresh** (`shelf.dive_is_fresh`) **and
  made before the review session's close.** An idea whose latest deep dive is
  older than DISCOVERY_REDIVE_AFTER_DAYS waits for Saturday's re-dive: its
  band and conviction describe a month-old price. The run books its trades
  at the review session's 15:30 IST close, so an idea decided after that
  close waits for a review of a later session: it read news that came after
  the price (`shelf.close_before_dive`). A deep dive keeps only its day, so
  it counts as made after that day's close. Its verdict must be a BUY or
  STRONG BUY (`shelf.verdict_wait`, FIX-029): the conviction floor reads the
  model's score, the verdict a separate number. The analysis's own model
  must have written BUY or STRONG BUY too, not only the composite's band
  (PR-047); a shelf idea shelved before ideas kept that verdict is read with
  the one the verdict-shadow log shows (`shelf.with_model_verdicts`), and is
  not offered while it cannot be told.
- **The user's own watchlist BUYs** (DISCOVERY_WATCHLIST_BUYS). A stock the
  user added, or promoted from the shelf, qualifies when the newest analysis
  in the score history run before the review session's close (FIX-029) is a
  BUY or STRONG BUY, by its band and by its own model (PR-047: the report's
  `model_verdict`; an analysis made before reports kept it waits for the
  next analysis), passed the data gate as actionable, reaches the shelf's
  conviction floor, is fresh by the same rule (and within
  DISCOVERY_STALE_DAYS), and NSE lists it as a company. An analysis run after
  that close, a BUY or a SELL, counts from the next session's close. It gets
  an entry band and an invalidation level from the last close the analysis
  could have read, exactly as a deep dive sets them from the close it read,
  so SA-050's entry rule applies to it unchanged. A stock the autopilot sold
  onto the watchlist (source "autopilot") does not qualify: the exit rule has
  just sold it, and buying it back needs a new deep dive.
- **Of the stock itself** (`shelf.analysis_of_other`, FIX-033): an idea
  whose analysis is of another symbol is never offered, a shelf idea or a
  watchlist one. On 14 Nov a dive asked for DEEPA analysed Deepak Nitrite
  (DEEPAKNTR), and Tuesday's run bought DEEPA on that case.
- **After an exit** (`shelf.resale_wait`, FIX-029): a stock this portfolio
  sold since its idea was decided is not offered, and from the watchlist a
  stock the autopilot sold counts only an analysis made on or after the
  Saturday after the exit, whoever added it (the owner's Option A). A SWITCH
  leg and idle-cash deployment re-check the same rule against the ledger.

Example: on Tuesday 20 Oct, a shelf idea last dived on 12 Sep (38 days ago)
is not a candidate until Saturday's re-dive. An idea Saturday 31 Oct's run
dived is not a candidate on Monday 2 Nov, whose 16:30 run reviews Friday 30
Oct; Tuesday's run, reviewing Monday, offers it. A watchlist BUY analysed on
Mon 2 Nov at 20:00 IST is not offered for Monday's close (Tuesday's run) but
is for Tuesday's (Wednesday's run), its band 97-102% of Monday's close; one
analysed at 11:00 IST is offered for Monday's close, its band from Friday's.
A stock in the daily review is re-analysed at about 16:35 IST each day, after
the session the 16:30 job reviews has closed: that run reads the analysis of
the day before, so the stock is offered every day its analysis is a BUY.

**The sector a candidate carries** is the one it will be held under, so it
must be the key its forecasts are written under. A managed stock keeps its
managed record's sector: the daily review and the monthly forecast write its
predictions there, and `promote_symbol` keeps that record when the
autopilot buys it. So a fresh shelf idea whose stock is managed under
another sector is offered under the managed one. A shelf idea that is not
managed keeps the key its deep dive's analysis named (FIX-026); one with no
key named yet (`sector_naming.unnamed_why`) is not offered and waits for the
re-dive that names it, since neither SA-050's sector cap nor the shelf's can
be checked for it. A watchlist stock that is not managed takes the item's
own sector when it is a configured key, else the registry's ticker map's;
with neither it is not offered. Never a fixed "generic", and no Yahoo table.
Example: HEROMOTOCO added on the home page is stored with no sector, but it
is managed under "automobile", so it is bought as "automobile" and SA-050's
sector cap counts it with MARUTI and M&M.

FIX-034: a watchlist BUY's entry band and stop read the price view
(core/discovery/price_view.py) as of the last close its analysis could read:
splits and bonuses with an ex-date on or before that close are converted, a
later one is not (the band stays in the rupees of the analysis, as a deep
dive's does), and sessions before a change no ratio converts are left out.

`buy_candidates` is pure given its readers: the pipeline passes the score
history, the EOD window, the NSE listing and NSE's corporate-action list;
tests pass fakes.
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Callable

import pandas as pd

from backend.shared.pipeline import decision_gate as dg
from backend.shared.schemas.discovery import ShelfIdea
from core.config import settings
from core.discovery.deep_dive import entry_levels
from core.discovery.price_view import read_view
from core.discovery.sector_naming import configured_sectors, ticker_map_sector, unnamed_why
from core.discovery.shelf import (
    BUY_VERDICTS, Sales, analysis_of_other, close_before_decision, close_before_dive,
    dive_is_fresh, last_dived, plain_symbol, plain_verdict, verdict_wait)
from core.discovery.universe import COMPANY, instrument_kind
from core.intelligence.rl.nse_calendar import session_close_at

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))
# The autopilot's own exits land on the watchlist with this source.
_NOT_QUALIFYING_SOURCES = ("autopilot",)

# PR-019: the kinds `buy_candidates` writes into its `kinds` argument, one per
# rule that keeps a shelf idea off the day's candidate list.
REFUSAL_KINDS = ("not_an_idea", "other_company", "sold", "before_dive", "verdict",
                 "sector_unnamed", "stale")


def _ist_time(stamp) -> datetime | None:
    """A score-history `run_at` (naive UTC ISO) in IST."""
    try:
        dt = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IST)


def _ist_day(stamp) -> date | None:
    """The IST calendar day of a score-history `run_at` (naive UTC ISO)."""
    dt = _ist_time(stamp)
    return dt.date() if dt is not None else None


def _report(record: dict) -> dict:
    """The full report stored with the analysis; {} when it cannot be read."""
    try:
        report = json.loads(record.get("report_json") or "{}")
    except (TypeError, ValueError):
        return {}
    return report if isinstance(report, dict) else {}


def _gate_status(record: dict) -> str:
    """The data-gate status stored with the analysis; "" when it has none."""
    gate = _report(record).get("decision_gate")
    return str((gate or {}).get("status") or dg.UNKNOWN) if isinstance(gate, dict) else dg.UNKNOWN


def source_run_id(record: dict | None) -> str:
    """The run id of the analysis a score-history row holds (DATA-4), as its
    gate keeps it; "" when the row, its report or the id cannot be read."""
    gate = _report(record or {}).get("decision_gate")
    return str(gate.get("run_id") or "") if isinstance(gate, dict) else ""


def _model_verdict(record: dict) -> str:
    """The verdict the analysis's own model wrote (PR-047: the report's
    `model_verdict`, kept beside the composite's band); "" for a report made
    before reports kept it, or one that cannot be read."""
    return plain_verdict(_report(record).get("model_verdict"))


def _managed_sectors() -> dict[str, str]:
    from services.api.log_buffer import managed_sectors
    return managed_sectors()


def holding_sector(symbol: str, own_sector: str, managed: dict[str, str],
                   keys: dict[str, str] | None = None) -> str:
    """The sector a bought candidate is held under: the managed record's when
    the stock is managed, else its own sector when it is a configured key
    ("generic" is not one), else the registry's ticker map's; "" when none
    names a key (FIX-026: no Yahoo table, never a fixed "generic")."""
    symbol = symbol.strip().upper()
    if managed.get(symbol):
        return managed[symbol]
    keys = configured_sectors() if keys is None else keys
    own = (own_sector or "").strip().lower()
    if own in keys:
        return own
    return ticker_map_sector(symbol)


def watchlist_window_days() -> int:
    """How old a watchlist analysis may be: the re-dive age when re-dives are
    on, and never more than the shelf's stale age."""
    days = settings.DISCOVERY_STALE_DAYS
    if settings.DISCOVERY_REDIVE_AFTER_DAYS > 0:
        days = min(days, settings.DISCOVERY_REDIVE_AFTER_DAYS)
    return days


def buy_rating_wait(record: dict) -> str:
    """Why the score-history row `record` does not rate its stock a BUY, or ""
    when it does: both its band (`verdict`, FIX-029) and its own model's
    `model_verdict` (PR-047) must be a BUY or a STRONG BUY. A watchlist buy
    (`watchlist_idea`) and a top-up (`top_up_wait`) read the same test."""
    verdict = str(record.get("verdict") or "").strip().upper()
    if verdict not in BUY_VERDICTS:
        return f"latest analysis is {verdict or 'without a verdict'}"
    model = _model_verdict(record)
    if not model:
        return ("latest analysis kept no verdict of the model's own; waits for a new "
                "analysis")
    if model not in BUY_VERDICTS:
        return (f"latest analysis's own verdict is {model}, not a BUY (the composite's "
                f"band says {verdict})")
    return ""


def top_up_wait(symbol: str, on: date,
                analysis_before: Callable[[str, datetime], dict | None] | None = None) -> str:
    """FIX-055: why the review of `on` may not top up the holding `symbol`, or
    "" when it may: the newest analysis made before that session's close must
    pass `buy_rating_wait`. No such analysis, an undated one, one from after
    the close and a score history that cannot be read all hold the top-up
    (fail closed). Never raises: the holding's sale rules must still run.
    `analysis_before` is the score history's `get_latest_before`."""
    symbol = symbol.strip().upper()
    try:
        if analysis_before is None:
            from services.data.stores.score_store import ScoreStore
            analysis_before = ScoreStore().get_latest_before
        record = analysis_before(symbol, session_close_at(on))
        if not record:
            return f"no analysis in the score history before the close of {on}"
        analysed_at = _ist_time(record.get("run_at"))
        if analysed_at is None:
            return "latest analysis is undated"
        late = close_before_decision(on, analysed_at, True, "analysis")
        if late:
            return late
        return buy_rating_wait(record)
    except Exception as exc:
        logger.warning("[candidates] %s: latest analysis unread, no top-up (non-fatal): %s",
                       symbol, exc)
        return "latest analysis could not be read"


def watchlist_idea(item, on: date, analysis_before: Callable[[str, datetime], dict | None],
                   window: pd.DataFrame | None, listing: dict | None,
                   managed: dict[str, str] | None = None, actions=None,
                   ) -> tuple[ShelfIdea | None, str]:
    """(the candidate built from one watchlist item, "") or (None, why not).
    `analysis_before(symbol, at)` answers the newest analysis run strictly
    before `at`; it is asked for the one before the review session's 15:30
    close (FIX-029), and a record it returns from after that close is still
    refused. A later analysis counts from the next session's close, a BUY
    and a SELL alike. `managed` maps managed symbols to their sectors
    (default: the managed file, read once every other check has passed).
    `actions` is NSE's corporate-action list for the price view (FIX-034;
    None: no split or bonus is converted, and the view says so in its log)."""
    symbol = item.symbol.strip().upper()
    if item.source in _NOT_QUALIFYING_SOURCES:
        return None, "sold onto the watchlist by the autopilot"
    close_at = session_close_at(on)
    record = analysis_before(symbol, close_at)
    if not record:
        return None, f"no analysis in the score history before the close of {on}"
    # PR-047: the analysis's own model must say BUY too, not only the band.
    not_rated = buy_rating_wait(record)
    if not_rated:
        return None, not_rated
    verdict = str(record.get("verdict") or "").strip().upper()
    model = _model_verdict(record)
    analysed_at = _ist_time(record.get("run_at"))
    if analysed_at is None:
        return None, "latest analysis is undated"
    analysed = analysed_at.date()
    age, limit = (on - analysed).days, watchlist_window_days()
    if age > limit:
        return None, f"latest analysis of {analysed} is {age} days old (limit {limit})"
    late = close_before_decision(on, analysed_at, True, "analysis")
    if late:
        return None, f"{late}; waits for a review of a later session"
    gate = _gate_status(record)
    if not dg.is_actionable(gate):
        return None, f"latest analysis data gate {gate or 'missing'}"
    try:
        conviction = float(record.get("final_score"))
    except (TypeError, ValueError):
        return None, "latest analysis has no score"
    if conviction < settings.DISCOVERY_MIN_CONVICTION:
        return None, (f"conviction {conviction:.2f} below "
                      f"{settings.DISCOVERY_MIN_CONVICTION:.2f}")
    kind = instrument_kind(symbol, listing)
    if kind != COMPANY:
        return None, f"NSE listing says {kind}, not a company"
    # The band comes from the last close the analysis could have read: its
    # own day's once that day's session has closed, else the day before's.
    known = (analysed if session_close_at(analysed) <= analysed_at
             else analysed - timedelta(days=1))
    sym_win = (window[(window["symbol"] == symbol)
                      & (pd.to_datetime(window["date"]).dt.date <= known)]
               if window is not None and not window.empty else pd.DataFrame())
    if not sym_win.empty:
        view = read_view(sym_win, actions, as_of=known.isoformat())
        for mark in view.marks.get(symbol, ()):
            logger.info("[candidates] watchlist %s prices: %s", symbol, mark.why)
        if view.checks:
            logger.info("[candidates] watchlist %s: %s", symbol, "; ".join(view.checks))
        sym_win = view.current
    no_close = f"no close before the analysis of {analysed_at:%Y-%m-%d %H:%M} IST"
    if sym_win.empty:
        return None, no_close
    close = float(sym_win.sort_values("date")["close"].iloc[-1])
    if close <= 0:
        return None, no_close
    entry_low, entry_high, invalidation = entry_levels(close, sym_win)
    day = analysed.isoformat()
    if managed is None:
        managed = _managed_sectors()
    sector = holding_sector(symbol, item.sector, managed)
    if not sector:
        return None, ("sector unnamed: not managed, its watchlist entry names no configured "
                      "key and the ticker map has none")
    return ShelfIdea(
        symbol=symbol, sector=sector, added=day,
        conviction=conviction, verdict=verdict, model_verdict=model,
        thesis=str(record.get("investment_thesis") or "")[:800],
        entry_low=entry_low, entry_high=entry_high, invalidation_level=invalidation,
        close_at_add=close, source_screen_date=day, data_gate=gate, dived=day,
        source="watchlist", analysed_at=analysed_at.isoformat(),
        analysed_symbol=plain_symbol(record.get("ticker", symbol)),
        source_run_id=source_run_id(record),
    ), ""


def buy_candidates(portfolio, on: date, shelf_ideas: list, *,
                   analysis_before: Callable[[str, datetime], dict | None] | None = None,
                   window: pd.DataFrame | None = None,
                   listing: dict | None = None,
                   managed: dict[str, str] | None = None,
                   sales: Sales | None = None, actions=None,
                   kinds: dict[str, str] | None = None) -> tuple[list, dict[str, str]]:
    """(the ideas this portfolio may buy on `on`, {excluded symbol: why}).

    `on` is the review session, whose close the trades are booked at: an
    idea is offered only when it was decided before that close
    (`shelf.close_before_dive`): a watchlist analysis by its own time, a
    deep dive, which keeps only its day, on a day before the session (FIX-024).
    Shelf ideas keep their order; watchlist
    candidates follow. A symbol already held, or active on the shelf, is not
    offered from the watchlist (the shelf idea, fresh or not, is the record of
    it). Each carries the
    sector it will be held under: a shelf idea whose stock is managed under
    another sector is offered as a copy under that one; one that is not
    managed is offered only once its key is named (FIX-026); a watchlist
    stock takes `holding_sector`.

    FIX-033: an idea whose analysis is of another symbol is not offered
    (`shelf.analysis_of_other`), held or not.

    FLOOR-1: nor is the index fund idle cash is parked in
    (core/portfolio/parking.py PARK_SYMBOL), from the shelf or the watchlist.

    FIX-029, the list every buy door reads: a shelf idea whose verdict is
    not a BUY is not offered (`shelf.verdict_wait`), nor is a stock not held
    now whose exit came since its idea was decided, or, from the watchlist,
    one the autopilot sold before the Saturday after its exit
    (`shelf.resale_wait` over `sales`, this portfolio's exits; the pipeline
    passes its ledger's, and none are known when omitted). A SWITCH then
    takes its next-best idea. A held stock is left to each door's own
    "already held" check.
    Readers default to the score history (`get_latest_before`), the EOD
    store and the cached NSE listing, each read only when a watchlist item
    needs it, and the managed file (`managed`), read when there is a fresh
    shelf idea or a watchlist item to check.

    PR-019: with `kinds`, each excluded shelf idea's symbol also gets the kind
    of rule that refused it (`REFUSAL_KINDS`), written where the reason is, so
    nothing reads the sentence back to learn it. Watchlist items get none (they
    have no deep dive to grade), nor does a stock already held: if it is sold
    in the same run it was never a refused idea."""
    from core.portfolio.parking import NOT_AN_IDEA, PARK_SYMBOL
    out: list = []
    excluded: dict[str, str] = {}
    kinds = {} if kinds is None else kinds
    keys: dict[str, str] | None = None
    sales = sales or Sales()
    held = {h.symbol.strip().upper() for h in portfolio.holdings}
    active = [i for i in shelf_ideas if getattr(i, "status", "active") == "active"]
    for idea in active:
        if idea.symbol.strip().upper() == PARK_SYMBOL:      # FLOOR-1: never a stock idea
            excluded[idea.symbol] = NOT_AN_IDEA
            kinds[idea.symbol] = "not_an_idea"
            continue
        late = close_before_dive(on, idea)
        is_held = idea.symbol.strip().upper() in held

        def kind(what: str, _symbol=idea.symbol, _held=is_held) -> None:
            if not _held:       # PR-019: a stock in the book is not a refusal, sold today or not
                kinds[_symbol] = what

        sold = "" if is_held else sales.wait(idea)
        not_a_buy = "" if is_held else verdict_wait(idea)
        wrong = analysis_of_other(idea)
        if wrong:
            excluded[idea.symbol] = wrong
            kind("other_company")
        elif sold:
            excluded[idea.symbol] = sold
            kind("sold")
        elif late:
            excluded[idea.symbol] = f"{late}; waits for a review of a later session"
            kind("before_dive")
        elif not_a_buy:
            excluded[idea.symbol] = not_a_buy
            kind("verdict")
        elif dive_is_fresh(idea, on):
            if managed is None:
                managed = _managed_sectors()
            sector = managed.get(idea.symbol.strip().upper())
            if not sector:
                # FIX-026: the key its deep dive's analysis named; an idea
                # with none waits for the re-dive that names one.
                keys = configured_sectors() if keys is None else keys
                why = unnamed_why(idea, keys)
                if why:
                    excluded[idea.symbol] = (f"sector unnamed: {why}; waits for a re-dive "
                                             "to name it")
                    kind("sector_unnamed")
                    continue
                sector = idea.sector
            out.append(idea if sector == idea.sector
                       else idea.model_copy(update={"sector": sector}))
        else:
            excluded[idea.symbol] = (
                f"deep dive of {last_dived(idea)} is older than "
                f"{settings.DISCOVERY_REDIVE_AFTER_DAYS} days; waits for its re-dive")
            kind("stale")
    if not settings.DISCOVERY_WATCHLIST_BUYS:
        return out, excluded

    taken = {i.symbol for i in active} | {h.symbol for h in portfolio.holdings}
    items = [w for w in portfolio.watchlist if w.symbol.strip().upper() not in taken]
    if any(w.symbol.strip().upper() == PARK_SYMBOL for w in items):      # FLOOR-1
        excluded[PARK_SYMBOL] = NOT_AN_IDEA
        items = [w for w in items if w.symbol.strip().upper() != PARK_SYMBOL]
    # The readers below cost a score-history query and a 90-session EOD read;
    # skip them when only the autopilot's own exits are left, which never qualify.
    if all(w.source in _NOT_QUALIFYING_SOURCES for w in items):
        for w in items:
            excluded[w.symbol.strip().upper()] = "sold onto the watchlist by the autopilot"
        return out, excluded
    if analysis_before is None:
        from services.data.stores.score_store import ScoreStore
        analysis_before = ScoreStore().get_latest_before
    if window is None:
        from services.data.stores.eod_store import EodStore
        window = EodStore().load_window(end=on, sessions=90)
    if listing is None:
        from services.data.fetchers.bhavcopy import load_listing
        listing = load_listing()
    if actions is None:
        from services.data.fetchers.corporate_action_list import load_action_list
        actions = load_action_list()
    if managed is None:
        managed = _managed_sectors()
    for item in items:
        try:
            idea, why = watchlist_idea(item, on, analysis_before, window, listing, managed,
                                       actions=actions)
        except Exception as exc:
            logger.warning("[candidates] watchlist %s not read (non-fatal): %s",
                           item.symbol, exc)
            idea, why = None, f"could not be read: {exc}"
        if idea is not None:
            why = analysis_of_other(idea) or sales.wait(idea)
        if idea is None or why:
            excluded[item.symbol.strip().upper()] = why
        else:
            out.append(idea)
    return out, excluded
