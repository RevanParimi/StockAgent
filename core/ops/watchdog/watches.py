"""Production watches — a deployed story's evidence, counted (PR-034).

A watch counts **occasions** (a time the feature had a chance to act) and
**violations** (a time it acted wrongly) since its date. `judge` turns the two
counts into the watchdog's CheckResult:

    any violation                        -> failed
    else something could not be read     -> unknown, never a pass
    else occasions >= needed             -> satisfied (passed)
    else                                 -> pending (waiting)

A new coded watch is a function that returns a Tally (which file, what counts
as an occasion, what as a violation), registered with `@watch_check`, plus its
entry in config/milestones.yaml. A watch only a person can close uses
`manual_confirmation` instead.

Everything here only reads, and every line this module or report.py prints
holds counts, dates and stock symbols: never an account id, an email address
or a raw line from a file. An account's file is therefore named "an account's
...", never by its path.

CI's guard imports this module with only the documentation tools installed, so
the module's imports stay light and each reader imports what it needs inside.
"""
from __future__ import annotations

import json
import logging
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

from core.ops.watchdog import checks as checks_mod
from core.ops.watchdog.checks import CheckResult
from core.ops.watchdog.registry import MANUAL_CHECK, Watch

logger = logging.getLogger(__name__)

_IST = ZoneInfo("Asia/Kolkata")
_FLAT_QTY = 1e-9


class Unreadable(Exception):
    """A file a watch needs is missing or cannot be read. The message names the
    kind of file and why, never an account id or a path under an account."""


@dataclass(frozen=True)
class Tally:
    occasions: int
    violations: int
    what: str                          # the occasions: "analyses of LTIM or ZOMATO"
    wrong: str                         # the violations: "priced from another code"
    symbols: tuple[str, ...] = ()      # the violating stocks
    unreadable: tuple[str, ...] = ()   # what could not be judged


WATCH_CHECKS: dict[str, Callable[[Watch], Tally]] = {}


def watch_check(name: str):
    """Register a coded watch under `name`, for config/milestones.yaml."""
    def _wrap(fn: Callable[[Watch], Tally]) -> Callable[[Watch], Tally]:
        if name in WATCH_CHECKS:
            raise ValueError(f"watch check {name!r} already registered")
        WATCH_CHECKS[name] = fn
        return fn
    return _wrap


def judge(tally: Tally, needed: int) -> CheckResult:
    """The shape every coded watch shares (the module's header)."""
    unreadable = sorted(set(tally.unreadable))
    evidence = {"occasions": tally.occasions, "violations": tally.violations,
                "needed": needed, "what": tally.what, "wrong": tally.wrong,
                "symbols": sorted(set(tally.symbols)), "unreadable": unreadable}
    counts = f"{tally.occasions} of {needed} {tally.what}, {tally.violations} {tally.wrong}"
    if evidence["symbols"]:
        counts += f" ({', '.join(evidence['symbols'])})"
    if tally.violations:
        return CheckResult("failed", counts, evidence)
    if unreadable:
        return CheckResult("unknown", f"{counts}; could not judge: {'; '.join(unreadable)}",
                           evidence)
    if tally.occasions >= needed:
        return CheckResult("satisfied", counts, evidence)
    return CheckResult("pending", counts, evidence)


def run_watch(watch: Watch) -> CheckResult:
    """One watch's result. Never raises, and its detail names no account."""
    if watch.check == MANUAL_CHECK:
        return checks_mod.run_check(MANUAL_CHECK)
    fn = WATCH_CHECKS.get(watch.check)
    if fn is None:
        return CheckResult("unknown", f"watch check {watch.check!r} is not registered")
    try:
        return judge(fn(watch), watch.needed or 1)
    except Unreadable as exc:
        return CheckResult("unknown", str(exc))
    except Exception as exc:
        # The exception's text can hold a path under an account, so only its
        # type reaches the report; the full trace goes to the log.
        logger.warning("[watch] %s raised %s", watch.id, type(exc).__name__, exc_info=True)
        return CheckResult("unknown", f"the read raised {type(exc).__name__}")


# ---------------------------------------------------------------------------
# readers: strict, so a broken file is never counted as an empty one
# ---------------------------------------------------------------------------

def _read_text(path: Path, label: str) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise Unreadable(f"{label} is missing") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise Unreadable(f"{label} cannot be read ({type(exc).__name__})") from None


def _read_json(path: Path, label: str):
    try:
        return json.loads(_read_text(path, label))
    except ValueError:
        raise Unreadable(f"{label} is not valid JSON") from None


def _read_jsonl(path: Path, label: str) -> tuple[list[dict], int]:
    """(the object rows, the number of lines that are not one)."""
    rows, bad = [], 0
    for line in _read_text(path, label).splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            bad += 1
            continue
        if isinstance(row, dict):
            rows.append(row)
        else:
            bad += 1
    return rows, bad


def _instant(value) -> datetime | None:
    """An ISO time as an aware datetime; a naive one is UTC, as the stores write."""
    try:
        when = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def _symbol(value) -> str:
    return str(value or "").strip().upper()


def _portfolio_root() -> Path:
    from core.config import settings
    root = Path(settings.PORTFOLIO_DATA_DIR)
    if not root.is_dir():
        raise Unreadable("the portfolio folder is missing")
    return root


def _account_dirs(root: Path) -> list[Path]:
    return sorted(
        d for d in root.iterdir()
        if d.is_dir() and ((d / "portfolio.json").exists()
                           or (d / "transactions.jsonl").exists()
                           or any(d.glob("portfolio.json.corrupt-*"))))


def _positions(folder: Path) -> tuple[set[str], set[str], set[str]]:
    """(held, on the user's own watchlist, on any watchlist) for one account.
    Read straight from portfolio.json: PortfolioStore.load would quarantine a
    broken one and answer "holds nothing" (FIX-032). A watchlist item the
    autopilot wrote on its own exit is not the user's own (FIX-028)."""
    from core.portfolio.promotion import AUTOPILOT_SOURCE
    data = _read_json(folder / "portfolio.json", "an account's portfolio.json")
    try:
        held = {_symbol(h["symbol"]) for h in data.get("holdings") or []}
        watchlist = data.get("watchlist") or []
        watched = {_symbol(w["symbol"]) for w in watchlist}
        own = {_symbol(w["symbol"]) for w in watchlist
               if w.get("source") != AUTOPILOT_SOURCE}
    except (AttributeError, KeyError, TypeError):
        raise Unreadable("an account's portfolio.json has an unexpected shape") from None
    return held, own, watched


def _ledger(folder: Path) -> tuple[list[dict], int]:
    """An account's trades. No file means it has never traded."""
    path = folder / "transactions.jsonl"
    if not path.exists():
        return [], 0
    return _read_jsonl(path, "an account's transactions.jsonl")


# ---------------------------------------------------------------------------
# FIX-019 — LTIM and ZOMATO are priced from their new codes
# ---------------------------------------------------------------------------

_RENAMED = {"LTIM": "LTM.NS", "ZOMATO": "ETERNAL.NS"}
# The decision gate's own words (backend/shared/pipeline/decision_gate.py).
_PRICED_ELSEWHERE = "identity: price history came from "
_UNCHECKED = ("no structured provenance", "decision gate evaluation failed",
              "health record without contract v2 provenance")


def _priced(report_json: str, ticker: str) -> str:
    """What one stored analysis shows: "right", "wrong", "no_price" (it got no
    usable price history, so nothing was priced), "backfill" or "unjudged".
    The gate's identity is the code the registry resolves the ticker to, so it
    alone proves nothing: the price history that came from another code is a
    gate reason (SA-008's apply_identity)."""
    try:
        report = json.loads(report_json or "{}")
        if report.get("backfill"):
            return "backfill"
        gate = report.get("decision_gate") or {}
        reasons = [str(r) for r in gate.get("reasons") or []]
        resolved = _symbol((gate.get("identity") or {}).get("symbol"))
        no_price = "technicals" in (gate.get("essential_unusable") or {})
    except (ValueError, AttributeError, TypeError):
        return "unjudged"
    if any(r.startswith(_PRICED_ELSEWHERE) for r in reasons):
        return "wrong"
    if not resolved:
        return "unjudged"
    if resolved != _RENAMED[ticker]:
        return "wrong"
    if any(r.startswith(_UNCHECKED) for r in reasons):
        return "unjudged"
    return "no_price" if no_price else "right"


@watch_check("renamed_identity")
def renamed_identity(watch: Watch) -> Tally:
    """Occasion: an analysis of LTIM or ZOMATO stored since the watch began
    (score_history) that got a price history. Violation: it was priced from
    another code, or its ticker resolves to another one. Rows FIX-010
    backfilled hold no analysis and are left out (PR-033)."""
    from core.config import settings
    path = Path(settings.SCORE_DB_PATH)
    if not path.is_file():
        raise Unreadable("the score history database is missing")
    # run_at is naive UTC (ScoreStore.save).
    since = watch.since.astimezone(timezone.utc).replace(tzinfo=None).isoformat()
    try:
        with closing(sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro",
                                     uri=True)) as conn:
            rows = conn.execute(
                "SELECT ticker, report_json FROM score_history "
                "WHERE UPPER(ticker) IN ('LTIM', 'ZOMATO') AND run_at >= ?",
                (since,)).fetchall()
    except sqlite3.Error as exc:
        raise Unreadable(f"the score history database cannot be read "
                         f"({type(exc).__name__})") from None
    analyses, wrong, unjudged = 0, [], 0
    for ticker, report_json in rows:
        shows = _priced(report_json, _symbol(ticker))
        if shows == "unjudged":
            unjudged += 1
        elif shows in ("right", "wrong"):
            analyses += 1
            if shows == "wrong":
                wrong.append(_symbol(ticker))
    return Tally(analyses, len(wrong), "analyses of LTIM or ZOMATO",
                 "priced from another code", tuple(wrong),
                 (f"{unjudged} analysis record(s) do not show what they were priced from",)
                 if unjudged else ())


# ---------------------------------------------------------------------------
# FIX-028 — a stock sold out leaves the managed list
# ---------------------------------------------------------------------------

_FOLLOWS_HOLDINGS = ("held", "watchlist")    # promotion.py: manual and original stay


@watch_check("sold_out_leaves_managed")
def sold_out_leaves_managed(watch: Watch) -> Tally:
    """Occasion: an autopilot sale since the watch began that emptied a holding
    whose managed entry follows the holdings (origin held or watchlist).
    Violation: that entry is still enabled while no account holds the stock
    and none lists it on its own watchlist. With any account's file unreadable,
    who holds what is unknown, so no violation is claimed. A guest book
    (FRESH-1) is no account here: the managed list does not follow it."""
    from core.portfolio import books
    from services.api.log_buffer import read_managed_tickers
    managed = read_managed_tickers()
    if managed is None:
        raise Unreadable("the managed list is missing or unreadable")
    entries = {_symbol(e.get("sym")): e for e in managed if isinstance(e, dict)}
    held: set[str] = set()
    watched: set[str] = set()
    sales: list[str] = []
    unreadable: list[str] = []
    for folder in _account_dirs(_portfolio_root()):
        if books.is_guest(folder.name):
            continue
        try:
            holds, own, _ = _positions(folder)
            held |= holds
            watched |= own
            rows, bad = _ledger(folder)
        except Unreadable as exc:
            unreadable.append(str(exc))
            continue
        if bad:
            unreadable.append(f"{bad} line(s) of an account's ledger")
        for row in rows:
            if row.get("side") != "SELL" or row.get("source") != "autopilot":
                continue
            when = _instant(row.get("ts"))
            try:
                left = float(row.get("holding_qty_after"))
            except (TypeError, ValueError):
                left = None
            if when is None or left is None:
                unreadable.append("a sale without a time or a quantity left")
                continue
            if when >= watch.since and left <= _FLAT_QTY:
                sales.append(_symbol(row.get("symbol")))
    chances = [s for s in sales
               if (entries.get(s) or {}).get("origin") in _FOLLOWS_HOLDINGS]
    still_on = () if unreadable else tuple(sorted(
        s for s in set(chances)
        if entries[s].get("enabled", True) and s not in held and s not in watched))
    return Tally(len(chances), len(still_on), "sales that emptied a holding",
                 "left on the managed list", still_on, tuple(unreadable))


# ---------------------------------------------------------------------------
# FIX-009 — an index-change notice reaches only the stock's accounts
# ---------------------------------------------------------------------------

_INDEX_KINDS = ("index_inclusion", "index_exclusion")


def _shelf_symbols_ever() -> set[str]:
    """Every symbol the shelf's file lists, in any status."""
    from core.config import settings
    data = _read_json(Path(settings.DISCOVERY_DATA_DIR) / "shelf.json", "the shelf file")
    try:
        return {_symbol(i["symbol"]) for i in data["ideas"]}
    except (KeyError, TypeError):
        raise Unreadable("the shelf file has an unexpected shape") from None


@watch_check("index_notice_own_accounts")
def index_notice_own_accounts(watch: Watch) -> Tally:
    """Occasion: an index-change notice recorded since the watch began (the
    alert sent-log, one record per account). Violation: it went to an account
    that does not hold, watch or ever trade the stock, and the stock is no
    shelf idea (a shelf idea's change is everyone's notice). Holdings and
    watchlists are today's, so a failure is a thing to read, not a proof."""
    from core.config import settings
    rows, bad = _read_jsonl(Path(settings.DELIVERY_DATA_DIR) / "alerts_sent.jsonl",
                            "the alert sent-log")
    since = watch.since.astimezone(_IST).date().isoformat()
    notices = [r for r in rows
               if r.get("kind") in _INDEX_KINDS and str(r.get("date") or "") >= since]
    unreadable = [f"{bad} line(s) of the sent-log"] if bad else []
    wrong: list[str] = []
    violations = 0
    shelf: set[str] | None = None
    if notices:
        try:
            shelf = _shelf_symbols_ever()
        except Unreadable as exc:
            unreadable.append(str(exc))
    root = _portfolio_root() if notices else None
    for notice in notices:
        symbol = _symbol(notice.get("symbol"))
        if shelf is not None and symbol in shelf:
            continue
        folder = root / str(notice.get("user_id") or settings.PORTFOLIO_DEFAULT_USER_ID)
        try:
            held, _own, watched = _positions(folder)
            ledger, bad_ledger = _ledger(folder)
        except Unreadable as exc:
            unreadable.append(str(exc))
            continue
        if symbol in held | watched | {_symbol(t.get("symbol")) for t in ledger}:
            continue
        if bad_ledger or shelf is None:
            unreadable.append("a notice whose account or shelf record is incomplete")
            continue
        violations += 1
        wrong.append(symbol)
    # Today's holdings and watchlist: a watch removed since reads the same, so
    # the words say "today" and a failure is read before it is believed.
    return Tally(len(notices), violations, "index-change notices",
                 "to an account with no stake in it today", tuple(wrong), tuple(unreadable))


# ---------------------------------------------------------------------------
# DATA-4 — a trade made on an advice leads to its analysis
# ---------------------------------------------------------------------------

_ON_AN_ADVICE = ("EXIT", "TRIM", "SWITCH", "ADD")


def _score_rows(path: Path, symbol: str) -> list[dict]:
    """All of a stock's score-history rows, read-only, those moved to the
    archive (all but its newest 90, `ScoreStore.prune_old_records`) included:
    without them a trade of some weeks ago would seem to lead nowhere."""
    if not path.is_file():
        raise Unreadable("the score history database is missing")
    try:
        with closing(sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro",
                                     uri=True)) as conn:
            conn.row_factory = sqlite3.Row
            tables = [name for name, in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name IN "
                "('score_history', 'score_history_archive') ORDER BY name")]
            return [dict(r) for table in tables for r in conn.execute(
                f"SELECT ticker, run_at, verdict, final_score, report_json FROM {table} "
                "WHERE ticker = ? ORDER BY run_at DESC", (symbol,))]
    except sqlite3.Error as exc:
        raise Unreadable(f"the score history database cannot be read "
                         f"({type(exc).__name__})") from None


@watch_check("trade_leads_to_analysis")
def trade_leads_to_analysis(watch: Watch) -> Tally:
    """Occasion: an autopilot trade recorded since the watch began whose verdict
    is an advice's (EXIT, TRIM, SWITCH or ADD), judged by the verdict and not by
    `basis`, so a trade that lost its basis counts as wrong. Violation: walking
    back from it (core/portfolio/provenance.py) finds no analysis of its advice
    in the score history. A guest book's analyses are in either history."""
    from core.config import settings
    from core.portfolio import books, provenance
    from services.data.stores import guest_lane
    main = Path(settings.SCORE_DB_PATH)
    with guest_lane.guest_lane():
        own = Path(guest_lane.scores_path())
    occasions, wrong, unreadable = 0, [], []
    for folder in _account_dirs(_portfolio_root()):
        paths = [main, own] if books.is_guest(folder.name) else [main]
        try:
            rows, bad = _ledger(folder)
            trades = [r for r in rows
                      if r.get("source") == "autopilot" and r.get("side") in ("BUY", "SELL")
                      and r.get("verdict") in _ON_AN_ADVICE
                      and (at := _instant(r.get("ts"))) is not None and at >= watch.since]
            if bad:
                unreadable.append(f"{bad} line(s) of an account's ledger")
            if not trades:
                continue
            advice, bad = _read_jsonl(folder / "advice_ledger.jsonl",
                                      "an account's advice_ledger.jsonl")
            if bad:
                unreadable.append(f"{bad} line(s) of an account's advice ledger")
            for trade in trades:
                walk = provenance.walk_back(
                    trade, advice, lambda s: [r for p in paths for r in _score_rows(p, s)])
                occasions += 1
                if not walk["reaches_analysis"]:
                    wrong.append(_symbol(trade.get("symbol")))
        except Unreadable as exc:
            unreadable.append(str(exc))
    return Tally(occasions, len(wrong), "trades made on an advice",
                 "that lead to no analysis", tuple(wrong), tuple(unreadable))
