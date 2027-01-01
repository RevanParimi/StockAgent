"""
Compass Phase B — Discovery Shelf (spec §6.3).

Top deep-dive ideas live here with a paper envelope each (paper_lane.py).
Cap DISCOVERY_SHELF_SIZE active ideas: a stronger idea displaces the weakest
active one. An idea whose latest deep dive is more than DISCOVERY_STALE_DAYS
old rotates out. One-command promote-to-watchlist hands an idea to the Phase A
portfolio machinery (source="discovery", weekly cadence).

PR-004, enough diverse, checked ideas to fill 12 holdings:
- At most DISCOVERY_MAX_IDEAS_PER_SECTOR active ideas share a sector key
  (0 = no cap), the key SA-050's sector cap counts too (FIX-026). A newcomer
  to a full sector replaces that sector's weakest idea only when its
  conviction is higher; the drop event says so. An idea with no key named
  yet, or "generic", is not capped: lumping stocks of unknown or unrelated
  sectors together is not a sector.
- An idea is re-dived once its latest deep dive is older than
  DISCOVERY_REDIVE_AFTER_DAYS, sooner when it was shelved before the data gate
  existed or no analysis has named its sector key, and first of all when the
  autopilot sold its stock since its latest dive (FIX-025). A re-dive
  refreshes the idea in place, or drops it with the reason when its analysis
  is not actionable, its conviction falls below the floor or its verdict is
  no longer a BUY (FIX-029). It names the
  key of an idea that has none (or "generic", or one FIX-011's Yahoo-label
  table set), and never changes a decided one (FIX-026, FIX-030). The
  rotation clock counts from the latest dive, so an idea that keeps passing
  its monthly re-dive stays; one that fails is dropped, and one that cannot
  be re-dived ages out. An idea still unnamed after
  DISCOVERY_MAX_UNNAMED_REDIVES re-dives in a row is dropped with the reason
  (FIX-030), so it does not take a weekly re-dive for good.
- Only a dive the analysis rates BUY or STRONG BUY is shelved (FIX-029);
  the conviction floor reads the model's score, the verdict a separate number.
  The analysis's own model must say BUY too, not only the composite's band
  (PR-047, `verdict_wait`). An idea shelved before an idea kept the model's
  verdict reads it from the verdict-shadow log (`with_model_verdicts`): the
  weekly run drops one the model did not rate a BUY and re-dives first one
  that cannot be told.
- An idea NSE lists as something other than a company is dropped.
- When a stock may be bought back after its exit is one rule
  (`resale_wait`), read by the candidate list and every buy door.
- A dive memo (dives.json) keeps each dive's date and result for
  DISCOVERY_REDIVE_AFTER_DAYS, an abstained one included in either gate
  mode, so a candidate left off the shelf is not dived again every week
  while momentum keeps it in the screen.

Every mutation appends a JSONL event (shelf_events.jsonl) — the add/drop
feed that M4 proactive delivery consumes in Phase C.
"""
from __future__ import annotations

import json
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from core.config import settings
from core.intelligence.rl.nse_calendar import IST, session_close_at
from backend.shared.pipeline import decision_gate as dg
from backend.shared.schemas.discovery import DeepDiveResult, Shelf, ShelfIdea
from backend.shared.schemas.portfolio import WatchlistItem
from core.discovery.sector_naming import configured_sectors, key_decided, unnamed_why
from core.portfolio.promotion import promote_symbol
from core.portfolio.store import PortfolioStore

logger = logging.getLogger(__name__)


def _shelf_keyed(old, new) -> tuple:
    """The shelf with its ideas by symbol (LOG-2 step C2), so a re-dive keeps
    the idea's replaced fields rather than the whole idea."""
    from services.data.stores import record_archive

    def by_symbol(data):
        if not isinstance(data, dict):
            return data
        return {**data, "ideas": record_archive.keyed(data.get("ideas") or [], "symbol")}
    return by_symbol(old), by_symbol(new)


def cap_key(idea, keys: dict[str, str] | None = None) -> str:
    """The sector max_ideas_per_sector counts: the idea's sector key, the one
    SA-050's sector cap counts (FIX-026). "" = never capped: no key named
    yet (a key FIX-011's Yahoo-label table set included, FIX-030), or
    "generic". Example: two drug makers shelved as "pharma" share a cap
    whatever Yahoo calls them."""
    keys = configured_sectors() if keys is None else keys
    return str(idea.sector).strip().lower() if key_decided(idea, keys) else ""


def last_dived(idea) -> date | None:
    """Date of the idea's latest deep dive: `dived`, else the dive that
    shelved it (source_screen_date), else the day it was shelved."""
    for value in (getattr(idea, "dived", ""), getattr(idea, "source_screen_date", ""),
                  getattr(idea, "added", "")):
        try:
            return date.fromisoformat(str(value)[:10])
        except ValueError:
            continue
    return None


def sale_day(txn) -> date | None:
    """The IST day a ledger sale was decided, None when undatable. The 16:30
    run dates its sale by the session it reviews, so its stamp can be the later
    day: a sale booked at Friday's close by Monday's run is Monday's, after a
    deep dive dated Saturday, which could not have known of it. A sale the user
    entered keeps its own date: an import stamps it long after the fact."""
    days = []
    try:
        days.append(date.fromisoformat(str(txn.date)[:10]))
    except ValueError:
        pass
    if txn.source == "autopilot":
        try:
            decided = datetime.fromisoformat(str(txn.ts).replace("Z", "+00:00"))
        except ValueError:
            decided = None
        if decided is not None and decided.tzinfo is not None:
            days.append(decided.astimezone(IST).date())
    return max(days, default=None)


def sold_since_dive(idea, sale: date | None) -> bool:
    """Whether a sale on `sale` came on or after the idea's latest deep dive
    (a watchlist idea: its analysis's IST day). The one rule behind two
    things: the stock is not bought back (`resale_wait`), and its idea is
    re-dived first (`ShelfStore.redive_due`). An undatable dive counts as
    before the sale."""
    if sale is None:
        return False
    dived = last_dived(idea)
    return dived is None or sale >= dived


def saturday_after(day: date) -> date:
    """The first Saturday strictly after `day`: the next weekly discovery
    run. Tue 3 Nov 2026 -> Sat 7 Nov; Sat 7 Nov -> Sat 14 Nov."""
    return day + timedelta(days=(5 - day.weekday()) % 7 or 7)


@dataclass(frozen=True)
class Sales:
    """One portfolio's exits, each stock's latest on the day it was decided
    (`sale_day`): `last` by anyone, `by_autopilot` by the autopilot alone. An
    exit is a SELL that left no shares; a TRIM that leaves shares is none:
    the stock is still held, and a held stock is never a new position."""
    last: dict[str, date] = field(default_factory=dict)
    by_autopilot: dict[str, date] = field(default_factory=dict)

    def wait(self, idea) -> str:
        """`resale_wait` for `idea` against these exits."""
        symbol = str(idea.symbol).strip().upper()
        return resale_wait(idea, self.last.get(symbol), self.by_autopilot.get(symbol))


def ledger_sales(transactions) -> Sales:
    """The exits in one ledger (`Sales`). Read in ledger order; the latest
    day wins."""
    last: dict[str, date] = {}
    auto: dict[str, date] = {}
    for txn in transactions:
        if txn.side != "SELL" or txn.holding_qty_after > 1e-9:
            continue
        day = sale_day(txn)
        if day is None:
            continue
        symbol = str(txn.symbol).strip().upper()
        last[symbol] = max(day, last.get(symbol, day))
        if txn.source == "autopilot":
            auto[symbol] = max(day, auto.get(symbol, day))
    return Sales(last=last, by_autopilot=auto)


BUY_VERDICTS = ("BUY", "STRONG BUY")


def plain_verdict(value) -> str:
    """The verdict a model wrote, as the buy doors compare it: upper case,
    single spaces, an underscore read as a space; "" for none. "strong_buy"
    -> "STRONG BUY". The composite's band is read as FIX-029 read it
    (`band_verdict`), so requiring the model's BUY cannot widen it."""
    return " ".join(str(value or "").replace("_", " ").split()).upper()


def band_verdict(idea) -> str:
    """The verdict an idea keeps (with hard-bind, the composite's band), read
    as FIX-029 read it: stripped and upper case."""
    return str(getattr(idea, "verdict", "") or "").strip().upper()


def verdict_wait(idea) -> str:
    """Why the analysis behind `idea` does not rate it a BUY, or "" when it
    does. Two verdicts are read, and each must be a BUY or a STRONG BUY:

    - `verdict`, the composite's band (FIX-029; the owner's D1: "the ideas
      the analysis rates BUY"). The shelf's conviction floor reads the
      model's `final_score`; the verdict is bound to the composite, a
      separate number, so both are read.
    - `model_verdict`, the verdict the analysis's own model wrote before the
      band replaced it (PR-047, the owner's option A, 21 Nov 2026). The band
      re-weighs the same analysts with fixed weights; it may not overrule the
      conclusion the analysis reached. Requiring both can only refuse a buy,
      never add one.

    A missing verdict refuses too. A shelf idea then waits for its re-dive,
    which `redive_due` puts first (one shelved before PR-047 is read from the
    verdict-shadow log first, `with_model_verdicts`); a watchlist idea waits
    for a new analysis. Example: TVSMOTOR's dive of 14 Nov, band BUY, model
    NEUTRAL: "its deep dive's own verdict is NEUTRAL, not a BUY (the
    composite's band says BUY)"."""
    watch = getattr(idea, "source", "") == "watchlist"
    what = "analysis" if watch else "deep dive"
    verdict = band_verdict(idea)
    if not verdict:
        return f"its {what} stored no verdict; waits for its re-dive"
    if verdict not in BUY_VERDICTS:
        return f"its {what} rates it {verdict}, not a BUY"
    model = plain_verdict(getattr(idea, "model_verdict", ""))
    if model in BUY_VERDICTS:
        return ""
    if not model:
        later = "a new analysis" if watch else "its re-dive"
        return f"its {what} kept no verdict of the model's own; waits for {later}"
    return (f"its {what}'s own verdict is {model}, not a BUY (the composite's band "
            f"says {verdict})")


def plain_symbol(value) -> str:
    """An NSE symbol as the shelf and the ledger write it: upper case, with no
    exchange prefix ("NSE:") or Yahoo suffix (".NS", ".BO"); "" for none."""
    text = str(value or "").strip().upper()
    if ":" in text:
        text = text.split(":", 1)[1].strip()
    for suffix in (".NS", ".BO"):
        if text.endswith(suffix):
            text = text[: -len(suffix)]
    return text


def other_company(symbol, analysed) -> str:
    """Why an analysis of `analysed` cannot stand for `symbol`, or "" when it
    can (FIX-033): the same symbol, or `analysed` unknown ("": an idea
    shelved before FIX-033 that no check has verified yet, or a ledger row
    written before it). Example: ("DEEPA", "DEEPAKNTR") -> "the analysis is
    of DEEPAKNTR, not DEEPA"."""
    symbol, analysed = plain_symbol(symbol), plain_symbol(analysed)
    if not analysed or analysed == symbol:
        return ""
    return f"the analysis is of {analysed}, not {symbol}"


def analysis_of_other(idea) -> str:
    """`other_company` for an idea (or a dive): its `analysed_symbol` against
    its own symbol. One rule for the shelf and every buy door (the candidate
    list, a SWITCH leg, idle-cash deployment), read beside `verdict_wait`:
    an idea about another company is never bought, whatever its verdict."""
    return other_company(getattr(idea, "symbol", ""), getattr(idea, "analysed_symbol", ""))


def _thesis_day_bounds(day: date) -> tuple[str, str]:
    """The naive-UTC `run_at` bounds the score history is read between for a
    deep dive dated `day`: from that IST day's start to the end of the next
    (a run that crosses midnight still matches)."""
    start = datetime(day.year, day.month, day.day, tzinfo=IST).astimezone(timezone.utc)
    end = start + timedelta(days=2) - timedelta(microseconds=1)
    return start.replace(tzinfo=None).isoformat(), end.replace(tzinfo=None).isoformat()


def score_rows_on(day: date) -> list[dict]:
    """{"ticker", "thesis"} (its first 800 characters) for each analysis in
    the score history run on IST `day` or the day after (a seam: tests answer
    it). Read server-side only; no viewer sees it."""
    from services.data.stores import score_store
    return score_store.theses_between(*_thesis_day_bounds(day))


def history_identity(idea, rows: list[dict]) -> str:
    """The symbol the deep dive behind a shelf idea analysed, read from the
    score history, or "" when it cannot be told (FIX-033, for ideas shelved
    before the idea kept it). The dive stores the first 800 characters of its
    report's thesis; the score history keeps every completed analysis's full
    thesis under the symbol the report is of. Exactly one symbol among `rows`
    (that dive's day's analyses, `score_rows_on`) whose thesis's first 800
    characters are the idea's is the answer; none, or more than one, is "". Example: DEEPA's idea of 14 Nov
    has Deepak Nitrite's thesis, and the row with that thesis is DEEPAKNTR's."""
    thesis = str(getattr(idea, "thesis", "") or "")
    if not thesis.strip():
        return ""
    found = {plain_symbol(r.get("ticker")) for r in rows
             if str(r.get("thesis") or "")[:800] == thesis and r.get("ticker")}
    return found.pop() if len(found) == 1 else ""


def with_history_identity(ideas: list, rows_on: Callable[[date], list[dict]] | None = None
                          ) -> list:
    """`ideas` with each discovery idea that keeps no `analysed_symbol` given
    the one its score history shows (`history_identity`), as copies; the
    stored shelf is not written. Each dive day is read once. An idea that
    cannot be told keeps "" and is bought as before. The daily review reads
    the shelf through this, so an idea misfiled before FIX-033 is refused
    from the first review after the deploy (`analysis_of_other`)."""
    rows_on = rows_on or score_rows_on
    days: dict[date, list[dict]] = {}
    out = []
    for idea in ideas:
        day = last_dived(idea)
        if (getattr(idea, "analysed_symbol", "") or getattr(idea, "source", "") == "watchlist"
                or day is None or not str(getattr(idea, "thesis", "") or "").strip()):
            out.append(idea)
            continue
        if day not in days:
            try:
                days[day] = rows_on(day)
            except Exception as exc:
                # Fail open, as before FIX-033: an unread history leaves the
                # idea unverified, never costs the day's other candidates.
                logger.warning("[shelf] score history of %s unread, ideas dived then "
                               "stay unverified: %s", day, exc)
                days[day] = []
        found = history_identity(idea, days[day])
        out.append(idea.model_copy(update={"analysed_symbol": found}) if found else idea)
    return out


def shadow_rows(path: str | Path | None = None) -> Callable[[date], list[dict]]:
    """A reader of the verdict-shadow log (`verdict_shadow.log_verdict_shadow`:
    one row per analysis with its symbol, the model's score and verdict and
    the composite's band). Asked for an IST day, it answers the rows written
    on that day or the next (a run that crosses midnight still matches). The
    file is read once, at the first question; a line that is not a JSON
    object is skipped (an append in progress), a file that cannot be read
    raises, and a missing file answers none."""
    if path is None:
        from backend.shared.pipeline.verdict_shadow import _SHADOW_LOG
        path = _SHADOW_LOG
    by_day: dict[date, list[dict]] | None = None

    def rows_on(day: date) -> list[dict]:
        nonlocal by_day
        if by_day is None:
            by_day = defaultdict(list)
            source = Path(path)
            lines = (source.read_text(encoding="utf-8").splitlines()
                     if source.exists() else [])
            for line in lines:
                try:
                    row = json.loads(line)
                    at = datetime.fromisoformat(str(row["ts"]).replace("Z", "+00:00"))
                except (ValueError, TypeError, KeyError):
                    continue
                if not isinstance(row, dict):
                    continue
                if at.tzinfo is None:
                    at = at.replace(tzinfo=timezone.utc)
                by_day[at.astimezone(IST).date()].append(row)
        return by_day.get(day, []) + by_day.get(day + timedelta(days=1), [])
    return rows_on


def model_verdict_from_shadow(idea, rows: list[dict]) -> str:
    """The verdict the model of a shelf idea's deep dive wrote, read from the
    verdict-shadow log, or "" when it cannot be told (PR-047, for an idea
    shelved before ideas kept it). `rows` are the dive day's
    (`shadow_rows`). A row is the dive's when it is of the idea's symbol, its
    model score is the idea's conviction to the four decimals the log keeps,
    and its band verdict is the idea's (where the idea has one). Every such
    row must give the same model verdict: none, or two that differ, is "".
    Example: an idea dived on 14 Nov at 0.62, band BUY, and that day's row of
    the stock at 0.62, band BUY, model NEUTRAL: "NEUTRAL"."""
    symbol = plain_symbol(getattr(idea, "symbol", ""))
    band = band_verdict(idea)
    try:
        score = round(float(getattr(idea, "conviction", "")), 4)
    except (TypeError, ValueError):
        return ""
    found: set[str] = set()
    for row in rows:
        if not isinstance(row, dict) or plain_symbol(row.get("ticker")) != symbol:
            continue
        try:
            if round(float(row.get("llm_final_score")), 4) != score:
                continue
        except (TypeError, ValueError):
            continue
        if band and plain_verdict(row.get("threshold_verdict")) != band:
            continue
        found.add(plain_verdict(row.get("llm_verdict")))
    return found.pop() if len(found) == 1 else ""


def with_model_verdicts(ideas: list, rows_on: Callable[[date], list[dict]] | None = None
                        ) -> list:
    """`ideas` with each discovery idea that keeps no `model_verdict` given
    the one the verdict-shadow log shows (`model_verdict_from_shadow`), as
    copies; the stored shelf is not written. Each dive day is read once. An
    idea that cannot be told keeps "" and is not bought (`verdict_wait`)
    until the weekly check or its re-dive supplies one: it fails closed, an
    unread log included. The daily review reads the shelf through this, so an
    idea the model did not rate a BUY is refused from the first review after
    the deploy, and one it did is still bought."""
    reader = rows_on or shadow_rows()
    days: dict[date, list[dict]] = {}
    out = []
    for idea in ideas:
        day = last_dived(idea)
        if (getattr(idea, "model_verdict", "") or getattr(idea, "source", "") == "watchlist"
                or day is None):
            out.append(idea)
            continue
        if day not in days:
            try:
                days[day] = reader(day)
            except Exception as exc:
                logger.warning("[shelf] verdict-shadow log of %s unread, ideas dived then "
                               "are not bought until it is read: %s", day, exc)
                days[day] = []
        found = model_verdict_from_shadow(idea, days[day])
        out.append(idea.model_copy(update={"model_verdict": found}) if found else idea)
    return out


def resale_wait(idea, sale: date | None, autopilot_exit: date | None) -> str:
    """Why `idea`'s stock may not be bought back yet after its exit, or ""
    when it may (FIX-029). One rule for the candidate list and every buy door
    (a SWITCH leg, idle-cash deployment):

    - **sold since the idea was decided:** an exit (by anyone, a hand sale
      included) on or after the idea's deep dive, or a watchlist idea's
      analysis day, waits for a new one. The sale already overruled it.
    - **a watchlist stock the autopilot sold** (the owner's Option A, 6 Nov):
      only an analysis made on or after the Saturday after the exit counts,
      however new, as a shelf idea waits for Saturday's dive.

    Example: the autopilot sells W on Tue 3 Nov. A daily-review analysis of
    Wed 4 Nov does not count; one of Mon 9 Nov does. A shelf idea dived Sat
    31 Oct is offered again after Sat 7 Nov's re-dive."""
    dived = last_dived(idea)
    when = dived.isoformat() if dived else "unknown date"
    watch = getattr(idea, "source", "") == "watchlist"
    if watch and autopilot_exit is not None:
        bound = saturday_after(autopilot_exit)
        if dived is None or dived < bound:
            return (f"sold by the autopilot on {autopilot_exit.isoformat()}; from the "
                    f"watchlist only an analysis made on or after Saturday "
                    f"{bound.isoformat()} counts (this one is of {when})")
    if sold_since_dive(idea, sale):
        what = "analysis" if watch else "deep dive"
        return f"sold on {sale.isoformat()}, after its {what} of {when}; waits for a new {what}"
    return ""


def autopilot_sales() -> dict[str, date]:
    """Each stock's latest exit by the autopilot, across the portfolios the
    scheduler runs. A sale the user made by hand is left out: it says nothing
    about the idea's case. So is a TRIM that leaves shares: the stock is still
    held, and no re-dive could bring it back. And so is a guest book's sale
    (FRESH-1): it would put its idea first in the dives the main book buys from."""
    from core.portfolio import books
    from core.portfolio.store import active_user_ids
    out: dict[str, date] = {}
    for user_id in books.without_guests(active_user_ids()):
        exits = ledger_sales(PortfolioStore(user_id=user_id).load_transactions(limit=2000))
        for symbol, day in exits.by_autopilot.items():
            out[symbol] = max(day, out.get(symbol, day))
    return out


def no_longer_held(symbols) -> set[str]:
    """Those of `symbols` that no portfolio the scheduler runs holds now; a
    guest book's holding does not count (FRESH-1). No symbols reads no
    portfolio."""
    symbols = set(symbols)
    if not symbols:
        return set()
    from core.portfolio import books
    from core.portfolio.store import active_user_ids
    held = {h.symbol for user_id in books.without_guests(active_user_ids())
            for h in PortfolioStore(user_id=user_id).load().holdings}
    return symbols - held


def _age(iso, on: date) -> int:
    """Days from an ISO date to `on`; a very large age when undatable."""
    try:
        return (on - date.fromisoformat(str(iso)[:10])).days
    except ValueError:
        return 10 ** 6


def _dive_age(idea, on: date) -> int:
    """Days since the idea's latest deep dive; very large when undatable."""
    dived = last_dived(idea)
    return (on - dived).days if dived else 10 ** 6


def dive_is_fresh(idea, on: date) -> bool:
    """True when the idea may be bought on `on` as far as its age goes: its
    latest deep dive is at most DISCOVERY_REDIVE_AFTER_DAYS old (always true
    when re-dives are off). An undatable dive is not fresh."""
    days = settings.DISCOVERY_REDIVE_AFTER_DAYS
    if days <= 0:
        return True
    dived = last_dived(idea)
    return dived is not None and (on - dived).days <= days


def decision_time(idea) -> tuple[datetime, bool] | None:
    """(when the idea's band, conviction and case were decided, whether that
    time is known to the minute), or None when undatable (FIX-024). A
    watchlist analysis keeps its own time (`analysed_at`). A deep dive keeps
    only its day, so it counts as made at that day's close: after the close
    of a trading day, before the next session's."""
    stamp = str(getattr(idea, "analysed_at", "") or "")
    if stamp:
        try:
            at = datetime.fromisoformat(stamp)
        except ValueError:
            at = None
        if at is not None and at.tzinfo is not None:
            return at.astimezone(IST), True
    dived = last_dived(idea)
    return (session_close_at(dived), False) if dived else None


def close_before_decision(bar: date | None, at: datetime, timed: bool, what: str) -> str:
    """Why a close from bar `bar` cannot price a buy decided at `at` (the
    `what` of an idea: "deep dive" or "analysis"), or "" when it can: the
    close must be struck after the decision, or the buy would be booked at a
    price from before the news the decision read. An undated bar cannot be
    shown to be after it. Examples: an analysis of Mon 2 Nov 20:00 IST is not
    bought at Monday's 15:30 close, but is at Tuesday's; one of 11:00 IST is
    bought at Monday's close; a deep dive dated Fri 30 Oct is bought at
    Monday's close, never Friday's."""
    when = f"{at:%Y-%m-%d %H:%M} IST" if timed else at.date().isoformat()
    if bar is None:
        return f"close from an undated bar; cannot be placed after the {what} of {when}"
    if bar < at.date():
        return f"close of {bar} is before the {what} of {when}"
    if session_close_at(bar) > at:
        return ""
    if timed:
        return f"{what} of {when} is after the close of {bar}"
    return f"{what} of {when} has no time, so it counts as made after that day's close"


def close_before_dive(bar: date | None, idea) -> str:
    """Why a close from bar `bar` cannot price a buy that opens a position in
    `idea`, or "" when it can (FIX-023, FIX-024): `close_before_decision` at
    the idea's `decision_time`. Applies in either data-gate mode. Example: the
    review session is Mon 2 Nov, its bar is missing, and the close comes from
    Fri 30 Oct, while the idea was dived on Sat 31 Oct: "close of 2026-10-30
    is before the deep dive of 2026-10-31"."""
    decided = decision_time(idea) if idea is not None else None
    if decided is None:
        return ""
    what = "analysis" if getattr(idea, "source", "") == "watchlist" else "deep dive"
    return close_before_decision(bar, decided[0], decided[1], what)


class ShelfStore:
    def __init__(self, path: str | None = None) -> None:
        base = Path(settings.DISCOVERY_DATA_DIR)
        base.mkdir(parents=True, exist_ok=True)
        self._path = Path(path) if path else base / "shelf.json"
        self._events_path = base / "shelf_events.jsonl"
        self._dives_path = base / "dives.json"

    # -- persistence -----------------------------------------------------

    def load(self) -> Shelf:
        if not self._path.exists():
            return Shelf()
        try:
            return Shelf(**json.loads(self._path.read_text(encoding="utf-8")))
        except Exception as exc:
            logger.error("[shelf] unreadable %s: %s — starting empty", self._path, exc)
            return Shelf()

    def save(self, shelf: Shelf) -> None:
        """Write the shelf. LOG-2 step C2: what the file held that the new
        shelf drops or changes (an idea as it was before a re-dive, one that
        left) is kept first in data/archive/<same path>/shelf.dropped.jsonl,
        ideas compared by symbol; a shelf file that cannot be read is moved
        there instead of written over. When that fails this raises and the
        file stays as it was. The events log keeps its one line per change."""
        from services.data.stores import record_archive
        shelf.updated_at = datetime.now(timezone.utc).isoformat()
        data = json.loads(shelf.model_dump_json())
        record_archive.keep_previous(self._path, data, what="shelf",
                                     ignore=("updated_at",), project=_shelf_keyed)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(shelf.model_dump_json(indent=2), encoding="utf-8")
        tmp.replace(self._path)

    def _event(self, event: str, symbol: str, detail: str = "") -> None:
        try:
            line = json.dumps({
                "ts": datetime.now(timezone.utc).isoformat(),
                "event": event, "symbol": symbol, "detail": detail,
            })
            with open(self._events_path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError as exc:
            logger.warning("[shelf] event write failed: %s", exc)

    # -- mutations ---------------------------------------------------------

    def apply_deep_dives(self, dives: list[DeepDiveResult], on: date) -> dict:
        """Add qualifying dives (conviction >= floor), strongest first. A dive
        whose sector key is full replaces that sector's weakest idea if it
        is stronger, else is skipped (`capped`); otherwise, when the shelf is
        full, it displaces the weakest active idea if it is stronger. Under
        the enforced data gate a dive that is not actionable is skipped
        (`gated`, SA-003); in record mode, which withholds nothing, it is
        kept. A dive with no sector key named is shelved too (FIX-026): its
        paper lane runs and its re-dive asks again, but nothing buys it. A
        dive whose analysis does not rate the stock a BUY (`verdict_wait`) is
        skipped (`not_buy`, FIX-029) in either gate mode, and so is one whose
        analysis is of another company (`other_company`, FIX-033). PR-047: a
        dive the composite's band rates BUY and its own model does not is a
        `not_buy` too, also listed as `not_buy_model`."""
        shelf = self.load()
        added: list[str] = []
        displaced: list[str] = []
        skipped: list[str] = []
        capped: list[str] = []
        gated: list[str] = []
        not_buy: list[str] = []
        not_buy_model: list[str] = []
        misfiled: list[str] = []
        cap = settings.DISCOVERY_MAX_IDEAS_PER_SECTOR
        enforced = dg.enforcing()
        keys = configured_sectors()

        for dive in sorted(dives, key=lambda d: d.conviction, reverse=True):
            if enforced and not dg.is_actionable(dive.data_gate):
                skipped.append(dive.symbol)
                gated.append(dive.symbol)
                logger.info("[shelf] %s not added: data gate %s (enforced)",
                            dive.symbol, dive.data_gate or "missing")
                continue
            wrong = analysis_of_other(dive)
            if wrong:
                # FIX-033: never an idea about another company.
                skipped.append(dive.symbol)
                misfiled.append(dive.symbol)
                logger.warning("[shelf] %s not added: %s", dive.symbol, wrong)
                continue
            if dive.conviction < settings.DISCOVERY_MIN_CONVICTION:
                skipped.append(dive.symbol)
                continue
            not_a_buy = verdict_wait(dive)
            if not_a_buy:
                # FIX-029: the shelf holds the ideas the analysis rates BUY;
                # one it does not would hold a slot nothing may buy from.
                skipped.append(dive.symbol)
                not_buy.append(dive.symbol)
                if band_verdict(dive) in BUY_VERDICTS:
                    not_buy_model.append(dive.symbol)      # PR-047
                logger.info("[shelf] %s not added: %s", dive.symbol, not_a_buy)
                continue
            if any(i.symbol == dive.symbol and i.status == "active"
                   for i in shelf.ideas):
                skipped.append(dive.symbol)
                continue
            active = [i for i in shelf.ideas if i.status == "active"]
            key = cap_key(dive, keys)
            peers = [i for i in active if key and cap_key(i, keys) == key] if cap > 0 else []
            if cap > 0 and len(peers) >= cap:
                weakest = min(peers, key=lambda i: i.conviction)
                if weakest.conviction >= dive.conviction:
                    skipped.append(dive.symbol)
                    capped.append(dive.symbol)
                    logger.info("[shelf] %s not added: %d ideas already in %s, weakest %s "
                                "%.2f >= %.2f", dive.symbol, len(peers), key,
                                weakest.symbol, weakest.conviction, dive.conviction)
                    continue
                weakest.status = "dropped"
                displaced.append(weakest.symbol)
                self._event("dropped", weakest.symbol,
                            f"sector cap: {len(peers)} ideas in {key}; "
                            f"replaced by {dive.symbol} "
                            f"({dive.conviction:.2f} > {weakest.conviction:.2f})")
            elif len(active) >= settings.DISCOVERY_SHELF_SIZE:
                weakest = min(active, key=lambda i: i.conviction)
                if weakest.conviction >= dive.conviction:
                    skipped.append(dive.symbol)
                    continue
                weakest.status = "dropped"
                displaced.append(weakest.symbol)
                self._event("dropped", weakest.symbol,
                            f"displaced by {dive.symbol} "
                            f"({dive.conviction:.2f} > {weakest.conviction:.2f})")
            shelf.ideas.append(ShelfIdea(
                symbol=dive.symbol, sector=dive.sector, graph=dive.graph,
                added=on.isoformat(), conviction=dive.conviction,
                verdict=dive.verdict, model_verdict=dive.model_verdict, thesis=dive.thesis,
                entry_low=dive.entry_low, entry_high=dive.entry_high,
                invalidation_level=dive.invalidation_level,
                close_at_add=dive.close, source_screen_date=dive.dive_date,
                data_gate=dive.data_gate, dived=dive.dive_date,
                market_sector=dive.market_sector, industry=dive.industry,
                sector_reading=dive.sector_reading,
                analysed_symbol=plain_symbol(dive.analysed_symbol),
                source_run_id=dive.source_run_id,
            ))
            added.append(dive.symbol)
            self._event("added", dive.symbol, f"conviction={dive.conviction:.2f}")

        displaced += self._enforce_sector_cap(shelf)
        self.save(shelf)
        summary = {"added": added, "displaced": displaced, "skipped": skipped}
        if capped:
            summary["capped"] = capped
        if gated:
            summary["gated"] = gated
        if not_buy:
            summary["not_buy"] = not_buy
        if not_buy_model:
            summary["not_buy_model"] = not_buy_model
        if misfiled:
            summary["other_company"] = misfiled
        return summary

    def _enforce_sector_cap(self, shelf: Shelf) -> list[str]:
        """Drop the weakest active ideas of any sector key holding more than
        the cap. Adds never overfill a sector; this catches a re-dive that
        names an idea's key for the first time."""
        cap = settings.DISCOVERY_MAX_IDEAS_PER_SECTOR
        if cap <= 0:
            return []
        keys = configured_sectors()
        groups: dict[str, list[ShelfIdea]] = defaultdict(list)
        for idea in shelf.ideas:
            key = cap_key(idea, keys) if idea.status == "active" else ""
            if key:
                groups[key].append(idea)
        dropped: list[str] = []
        for key, ideas in groups.items():
            ideas.sort(key=lambda i: i.conviction, reverse=True)
            for idea in ideas[cap:]:
                idea.status = "dropped"
                dropped.append(idea.symbol)
                self._event("dropped", idea.symbol,
                            f"sector cap: {len(ideas)} ideas in {key}, "
                            f"weakest beyond {cap} ({idea.conviction:.2f})")
        return dropped

    def apply_redives(self, dives: list[DeepDiveResult], on: date) -> dict:
        """Refresh each re-dived active idea in place, or drop it with the
        reason: the analysis is of another company (FIX-033), it is not
        actionable (abstain, or no gate), its conviction is below the floor,
        or (FIX-029) its verdict is no longer a BUY: the owner's D4, "if it is still a BUY, it can be bought again ...
        if not, the idea leaves the shelf". `added` and `close_at_add` stay, so
        the auditor's shelf grades keep their start; the new `dived` date
        restarts the rotation clock.

        FIX-026: the re-dive's sector reading replaces the idea's. Its key
        changes only when the idea has no decided key yet (unnamed, "generic",
        or, FIX-030, a key FIX-011's Yahoo-label table set: `key_decided`): a
        decided key is decided once, so a different answer is recorded, never
        applied. The paper lane then writes under the new key. Example: an
        idea filed as "generic" in October, re-dived with the answer
        "pharma", becomes a "pharma" idea; one named "pharma" stays "pharma"
        whatever a later answer says.

        FIX-030: a re-dive that leaves the idea with no key counts one more
        in a row (`unnamed_redives`; one that names it resets the count to
        0). The `discovery.max_unnamed_redives`-th (2) drops it with the
        reason, so an idea no analysis names costs three analyses, not one a
        week. Example: shelved 14 Nov with no answer, no answer on 21 Nov
        (1) and 28 Nov (2): dropped on 28 Nov with "re-dive 2026-11-28: no
        sector key after 2 re-dives in a row (the analysis gave no sector
        answer)". The dive memo keeps it from a new dive for 30 days."""
        shelf = self.load()
        by_symbol = {d.symbol: d for d in dives}
        refreshed: list[str] = []
        dropped: dict[str, str] = {}
        floor = settings.DISCOVERY_MIN_CONVICTION
        keys = configured_sectors()
        for idea in shelf.ideas:
            dive = by_symbol.get(idea.symbol)
            if idea.status != "active" or dive is None:
                continue
            if analysis_of_other(dive):
                reason = f"re-dive {dive.dive_date}: {analysis_of_other(dive)}"
            elif not dg.is_actionable(dive.data_gate):
                reason = f"re-dive {dive.dive_date}: data gate {dive.data_gate or 'missing'}"
            elif dive.conviction < floor:
                reason = (f"re-dive {dive.dive_date}: conviction {dive.conviction:.2f} "
                          f"below {floor:.2f}")
            elif verdict_wait(dive):
                reason = f"re-dive {dive.dive_date}: {verdict_wait(dive)}"
            else:
                reason = ""
            if reason:
                idea.status = "dropped"
                dropped[idea.symbol] = reason
                self._event("dropped", idea.symbol, reason)
                continue
            before = idea.conviction
            idea.conviction = dive.conviction
            idea.verdict, idea.thesis = dive.verdict, dive.thesis
            idea.model_verdict = dive.model_verdict          # PR-047
            idea.entry_low, idea.entry_high = dive.entry_low, dive.entry_high
            idea.invalidation_level = dive.invalidation_level
            idea.data_gate, idea.dived = dive.data_gate, dive.dive_date
            # DATA-4: also when the dive kept none: the run before it must not
            # stand beside this dive's verdict.
            idea.source_run_id = dive.source_run_id
            if dive.analysed_symbol:
                idea.analysed_symbol = plain_symbol(dive.analysed_symbol)
            if dive.market_sector:
                idea.market_sector, idea.industry = dive.market_sector, dive.industry
            named = ""
            if dive.sector_reading is not None:
                if dive.sector != idea.sector and not key_decided(idea, keys):
                    named = f", sector {idea.sector} -> {dive.sector}"
                    idea.sector, idea.graph = dive.sector, dive.graph
                idea.sector_reading = dive.sector_reading
            unnamed = unnamed_why(idea, keys)
            idea.unnamed_redives = idea.unnamed_redives + 1 if unnamed else 0
            limit = settings.DISCOVERY_MAX_UNNAMED_REDIVES
            if unnamed and 0 < limit <= idea.unnamed_redives:
                reason = (f"re-dive {dive.dive_date}: no sector key after "
                          f"{idea.unnamed_redives} re-dives in a row ({unnamed})")
                idea.status = "dropped"
                dropped[idea.symbol] = reason
                self._event("dropped", idea.symbol, reason)
                continue
            refreshed.append(idea.symbol)
            self._event("redived", idea.symbol,
                        f"conviction {before:.2f} -> {dive.conviction:.2f}, "
                        f"gate {dive.data_gate}, band {dive.entry_low:g}-{dive.entry_high:g}"
                        f"{named}")
        capped = self._enforce_sector_cap(shelf)
        if refreshed or dropped or capped:
            self.save(shelf)
        return {"refreshed": refreshed, "dropped": dropped, "capped": capped}

    def verify_analyses(self, rows_on: Callable[[date], list[dict]] | None = None) -> dict:
        """FIX-033, for the ideas shelved before each kept the symbol its
        analysis was of: read it from the score history
        (`with_history_identity`). An idea of its own stock keeps the symbol;
        one of another company is dropped with the reason, and its dive memo
        entry goes too, so a later screen may dive the stock as itself; one
        that cannot be told stays unverified and is stamped at its next
        re-dive. The weekly run calls it before the re-dives. Example: DEEPA's
        idea of 14 Nov, whose thesis is DEEPAKNTR's row, is dropped with "its
        deep dive of 2026-11-14 analysed DEEPAKNTR, not DEEPA"."""
        shelf = self.load()
        verified: list[str] = []
        unverified: list[str] = []
        dropped: dict[str, str] = {}
        pending = [i for i in shelf.ideas if i.status == "active" and not i.analysed_symbol]
        if not pending:
            return {"verified": verified, "dropped": dropped, "unverified": unverified}
        for idea, read in zip(pending, with_history_identity(pending, rows_on)):
            found = read.analysed_symbol
            if not found:
                unverified.append(idea.symbol)
                continue
            wrong = other_company(idea.symbol, found)
            if not wrong:
                idea.analysed_symbol = found
                verified.append(idea.symbol)
                continue
            idea.status = "dropped"
            idea.analysed_symbol = found
            reason = f"its deep dive of {last_dived(idea)} analysed {found}, not {idea.symbol}"
            dropped[idea.symbol] = reason
            self._event("dropped", idea.symbol, reason)
            logger.warning("[shelf] %s dropped: %s", idea.symbol, reason)
        if verified or dropped:
            self.save(shelf)
        if dropped:
            self._forget_dives(set(dropped))
        return {"verified": verified, "dropped": dropped, "unverified": unverified}

    def verify_model_verdicts(self, rows_on: Callable[[date], list[dict]] | None = None
                              ) -> dict:
        """PR-047, for the ideas shelved before each kept the verdict its
        analysis's own model wrote: read it from the verdict-shadow log
        (`with_model_verdicts`). An idea the model rated a BUY keeps the
        verdict; one it did not is dropped with the reason, as a new dive the
        model does not rate a BUY takes no slot (it would hold one nothing may
        buy from); one that cannot be told stays and is re-dived first
        (`redive_due`). The dive memo is kept: the dive was of the stock, and
        its answer stands for the month. The weekly run calls it before the
        re-dives. Example: an idea dived 14 Nov at 0.62, band BUY, whose model
        wrote NEUTRAL, is dropped with "its deep dive's own verdict is NEUTRAL,
        not a BUY (the composite's band says BUY); deep dive of 2026-11-14,
        read from the verdict-shadow log"."""
        shelf = self.load()
        verified: list[str] = []
        unverified: list[str] = []
        dropped: dict[str, str] = {}
        pending = [i for i in shelf.ideas if i.status == "active" and not i.model_verdict]
        if not pending:
            return {"verified": verified, "dropped": dropped, "unverified": unverified}
        for idea, read in zip(pending, with_model_verdicts(pending, rows_on)):
            if not read.model_verdict:
                unverified.append(idea.symbol)
                continue
            idea.model_verdict = read.model_verdict
            if plain_verdict(idea.model_verdict) in BUY_VERDICTS:
                verified.append(idea.symbol)
                continue
            idea.status = "dropped"
            reason = (f"its deep dive's own verdict is {plain_verdict(idea.model_verdict)}, "
                      f"not a BUY (the composite's band says "
                      f"{band_verdict(idea) or 'nothing'}); deep dive of "
                      f"{last_dived(idea)}, read from the verdict-shadow log")
            dropped[idea.symbol] = reason
            self._event("dropped", idea.symbol, reason)
            logger.info("[shelf] %s dropped: %s", idea.symbol, reason)
        if verified or dropped:
            self.save(shelf)
        return {"verified": verified, "dropped": dropped, "unverified": unverified}

    def redive_due(self, on: date, sold: dict[str, date] | None = None) -> list[ShelfIdea]:
        """Active ideas to re-dive, most urgent first, each group oldest dive
        first: those whose stock was sold on or after their latest dive
        (`sold` maps a symbol to its latest autopilot sale), since a re-dive is
        all that can bring them back; those not yet verified: shelved before
        the data gate existed (no gate status), with no sector key named
        (FIX-026), with no verdict stored (FIX-029) or with no model verdict
        the weekly check could read (PR-047, `verify_model_verdicts`), which
        nothing buys until a re-dive supplies it; then those
        whose latest dive is older than DISCOVERY_REDIVE_AFTER_DAYS. An idea
        that rotates out this run (its latest dive more than
        DISCOVERY_STALE_DAYS old) is left to rotate. [] when re-dives are off
        (0). Example: analysed 24 Oct and sold 27 Oct, an idea is due on Sat
        31 Oct, not Sat 28 Nov."""
        days = settings.DISCOVERY_REDIVE_AFTER_DAYS
        if days <= 0:
            return []
        sold = sold or {}
        keys = configured_sectors()
        active = [i for i in self.load().ideas if i.status == "active"
                  and _dive_age(i, on) <= settings.DISCOVERY_STALE_DAYS]
        oldest = lambda i: last_dived(i) or date.min       # noqa: E731
        was_sold = [i for i in active if sold_since_dive(i, sold.get(i.symbol))]
        rest = [i for i in active if not sold_since_dive(i, sold.get(i.symbol))]
        unverified = {i.symbol for i in rest if not i.data_gate or unnamed_why(i, keys)
                      or not str(i.verdict or "").strip()
                      or not str(i.model_verdict or "").strip()}
        pre_gate = sorted((i for i in rest if i.symbol in unverified), key=oldest)
        stale = sorted((i for i in rest if i.symbol not in unverified
                        and not dive_is_fresh(i, on)), key=oldest)
        return sorted(was_sold, key=oldest) + pre_gate + stale

    # -- the dive memo --------------------------------------------------------

    def _load_dives(self) -> dict:
        if not self._dives_path.exists():
            return {}
        try:
            memo = json.loads(self._dives_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            logger.warning("[shelf] dive memo unreadable %s: %s", self._dives_path, exc)
            return {}
        return memo if isinstance(memo, dict) else {}

    def record_dives(self, dives: list[DeepDiveResult], on: date) -> None:
        """Remember the date and result of each dive. Entries older than
        DISCOVERY_REDIVE_AFTER_DAYS are pruned; nothing is kept when re-dives
        are off."""
        days = settings.DISCOVERY_REDIVE_AFTER_DAYS
        if days <= 0:
            return
        memo = {sym: rec for sym, rec in self._load_dives().items()
                if isinstance(rec, dict) and _age(rec.get("date"), on) <= days}
        for d in dives:
            memo[d.symbol] = {"date": d.dive_date, "conviction": round(d.conviction, 4),
                              "verdict": d.verdict, "data_gate": d.data_gate}
        try:
            tmp = self._dives_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(memo, indent=1, sort_keys=True), encoding="utf-8")
            tmp.replace(self._dives_path)
        except OSError as exc:
            logger.warning("[shelf] dive memo write failed: %s", exc)

    def _forget_dives(self, symbols: set[str]) -> None:
        """Remove `symbols` from the dive memo (FIX-033: a dive that analysed
        another company is no answer about the stock asked for)."""
        memo = self._load_dives()
        if not symbols & set(memo):
            return
        memo = {sym: rec for sym, rec in memo.items() if sym not in symbols}
        try:
            tmp = self._dives_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(memo, indent=1, sort_keys=True), encoding="utf-8")
            tmp.replace(self._dives_path)
        except OSError as exc:
            logger.warning("[shelf] dive memo write failed: %s", exc)

    def recently_dived(self, on: date) -> set[str]:
        """Symbols dived within DISCOVERY_REDIVE_AFTER_DAYS. A screen or IPO
        candidate among them that is not on the shelf fell below the floor,
        abstained or lost to stronger ideas; diving it again within the
        month would spend the week's budget on a known answer. Empty when
        re-dives are off."""
        days = settings.DISCOVERY_REDIVE_AFTER_DAYS
        if days <= 0:
            return set()
        return {sym for sym, rec in self._load_dives().items()
                if isinstance(rec, dict) and _age(rec.get("date"), on) <= days}

    def drop_non_companies(self, listing: dict | None) -> dict[str, str]:
        """Drop each active idea that NSE lists as a fund's units, a REIT or
        an InvIT, or any non-company security, with the reason. An idea the
        listing does not know is kept: it is never re-dived (the deep dive
        refuses unverified symbols), so it ages out."""
        from core.discovery.universe import COMPANY, UNKNOWN, instrument_kind
        if not listing:
            return {}
        shelf = self.load()
        dropped: dict[str, str] = {}
        for idea in shelf.ideas:
            if idea.status != "active":
                continue
            kind = instrument_kind(idea.symbol, listing)
            if kind in (COMPANY, UNKNOWN):
                continue
            row = listing.get(idea.symbol, {})
            reason = (f"not a company: NSE lists it as {kind} "
                      f"(series {row.get('series', '?')}, ISIN {row.get('isin', '?')})")
            idea.status = "dropped"
            dropped[idea.symbol] = reason
            self._event("dropped", idea.symbol, reason)
        if dropped:
            self.save(shelf)
        return dropped

    def backfill_classification(self, classify: Callable[[str], dict]) -> list[str]:
        """Name the market sector of active ideas that have none (shelved
        before PR-004, or when Yahoo had no answer), with classify(symbol) ->
        {"sector", "industry"}; then enforce the sector cap. Returns the
        symbols classified."""
        shelf = self.load()
        named: list[str] = []
        for idea in shelf.ideas:
            if idea.status != "active" or cap_key(idea):
                continue
            try:
                found = classify(idea.symbol) or {}
            except Exception as exc:
                logger.warning("[shelf] classification failed for %s: %s", idea.symbol, exc)
                continue
            if found.get("sector"):
                idea.market_sector = str(found["sector"])
                idea.industry = str(found.get("industry") or "")
                named.append(idea.symbol)
        capped = self._enforce_sector_cap(shelf)
        if named or capped:
            self.save(shelf)
        return named

    def rotate_stale(self, on: date) -> list[str]:
        """Drop active ideas whose latest deep dive is more than
        DISCOVERY_STALE_DAYS old (spec: stale ideas >60d without trigger
        rotate out). Without re-dives the latest dive is the one that shelved
        the idea, so this is its age on the shelf. An undatable idea rotates."""
        shelf = self.load()
        rotated: list[str] = []
        for idea in shelf.ideas:
            if idea.status != "active":
                continue
            age = _dive_age(idea, on)
            if age > settings.DISCOVERY_STALE_DAYS:
                idea.status = "dropped"
                rotated.append(idea.symbol)
                self._event("dropped", idea.symbol, f"stale after {age}d")
        if rotated:
            self.save(shelf)
        return rotated

    def promote(self, symbol: str, user_id: str | None = None) -> dict:
        """One-command promote-to-watchlist (spec §6.3): watchlist item with
        source='discovery' + managed-universe promotion (weekly cadence).
        An idea with no sector key named is refused (`sector_unnamed`,
        FIX-026): the managed record would keep "generic" for good. A guest
        book's promotion fills its own watchlist only (FRESH-1): the idea stays
        on the shelf the main book buys from."""
        from core.portfolio import books
        symbol = symbol.strip().upper()
        shelf = self.load()
        idea = next((i for i in shelf.ideas
                     if i.symbol == symbol and i.status == "active"), None)
        if idea is None:
            return {"status": "not_on_shelf", "symbol": symbol}
        why = unnamed_why(idea, configured_sectors())
        if why:
            return {"status": "sector_unnamed", "symbol": symbol,
                    "detail": f"{symbol} has no sector key yet ({why}); its next deep dive "
                              "names one"}

        item = WatchlistItem(
            symbol=symbol, sector=idea.sector, added=date.today().isoformat(),
            reason=f"discovery shelf (conviction {idea.conviction:.2f})",
            source="discovery",
        )
        PortfolioStore(user_id=user_id).add_watchlist(item)
        if books.is_guest(user_id):
            return {"status": "promoted", "symbol": symbol,
                    "promotion": {**books.NOT_MANAGED, "symbol": symbol}}
        promotion = promote_symbol(symbol, idea.sector, origin="watchlist")

        idea.status = "promoted"
        self.save(shelf)
        self._event("promoted", symbol, f"user_id={user_id or 'default'}")
        return {"status": "promoted", "symbol": symbol, "promotion": promotion}

    def drop(self, symbol: str, reason: str = "manual") -> bool:
        symbol = symbol.strip().upper()
        shelf = self.load()
        idea = next((i for i in shelf.ideas
                     if i.symbol == symbol and i.status == "active"), None)
        if idea is None:
            return False
        idea.status = "dropped"
        self.save(shelf)
        self._event("dropped", symbol, reason)
        return True
