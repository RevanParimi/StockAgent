"""
Compass Phase A — daily corp-action sync (spec §4.1 corp-action invariant).

Adjusts adj_avg_price / adj_qty / dividends_received BEFORE any advisor rule
runs. Without this, a 1:1 bonus looks like a −50% crash and fires a false
EXIT. Raw qty/avg_buy_price are NEVER mutated. Idempotent via applied-action
keys stored on the holding.

PR-009: the sync also returns what NSE listed for each held symbol
(`ActionRecord`), so the evidence exit rule can carry a shelf idea's
invalidation level, set in the rupees of its deep dive, into the review
day's price basis. FIX-016: the exit rule's grading reads the same record for
a sold stock, with the rows no ratio converts (`basis_changes`).

FIX-017: the sync applies only the ratios that record reads in full, so the
sync and the grading read every row alike, and asks NSE under its own code.

FIX-075: a read that failed is not "no actions". NSE's list for the whole
market answers in its place, for a stock it names; a position no list answers
for is named in the result's `unread`, and the pipeline leaves it alone for the
day.

FIX-077: an action reaches only the shares bought before its ex-date, also
when the holding was bought on several days (`Holding.lots`).

FIX-079: the sync books an action a session after its ex-date's close is on
the screen. Until then `counted_at` gives a copy of the book with each
position's shares as its close counts them; only a sale (`book_actions`, under
the user's lock) or the sync writes it. FIX-094: when NSE's list for the whole
market does not answer, a sale asks for its one stock (`rows_to_sell`).

FIX-080: `basis_changed` says whether a close read later than its own day may
have been restated since, for a close only Yahoo has.

FIX-087: a dividend whose row NSE rewords is credited once: a holding gets as
many dividends of one amount and ex-date as NSE lists rows for.
"""
from __future__ import annotations

import logging
import math
import re
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date, datetime, timezone

from backend.shared.schemas.portfolio import (AppliedCorpAction, Holding, Portfolio,
                                              TransactionRecord)
from core.portfolio.store import PortfolioStore
from services.data.fetchers.corporate_action_list import (actions_between, known_actions,
                                                           known_rows_of)
from services.data.fetchers.corporate_events import read_corp_actions

logger = logging.getLogger(__name__)

_BONUS_RE = re.compile(r"bonus[^0-9]*?(\d+)\s*:\s*(\d+)", re.I)
# FIX-017: a face-value split's two values, read after the word that names the split and with
# no other number between: "Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/-
# Per Share", and NSE's older short wordings "Fv Splt Frm Rs 10 To Re 1" (JSWSTEEL 2017) and
# "Face Value Split Rs.10/- To Re.1/- Per Share" (SBIN 2014).
_NAMES_SPLIT_RE = re.compile(r"split|splt|sub-?\s*division", re.I)
_SPLIT_RE = re.compile(
    r"(?:split|splt|sub-?\s*division)[^0-9]{0,40}?r[se]\.?\s*(\d+(?:\.\d+)?)"
    r"[^0-9]{0,40}?\bto\s+r[se]\.?\s*(\d+(?:\.\d+)?)", re.I
)
_DIV_RE = re.compile(r"dividend[^0-9]*(\d+(?:\.\d+)?)", re.I)
# FIX-016: rows that change the price basis by an amount the row does not give. A demerger
# or a scheme moves part of the company's value elsewhere; a consolidation, a capital
# reduction or a rights issue changes the price by a ratio this parser does not read.
# First match names the kind. A buy back, a dividend or a meeting leaves the basis alone.
_BASIS_CHANGE_KINDS = (
    ("demerger", re.compile(r"de[\s-]?merger|spin[\s-]?off|hive[\s-]?off", re.I)),
    ("scheme of arrangement", re.compile(r"\bsch(?:eme)?\b|amalgamation|\bmerger", re.I)),
    ("consolidation", re.compile(r"consolidat", re.I)),
    ("capital reduction",
     re.compile(r"capital\s+reduction|reduction\s+(?:of|in)\s+(?:share\s+)?capital"
                r"|return\s+of\s+capital", re.I)),
    ("rights issue", re.compile(r"\brights?\b|\brhs\b", re.I)),
)
# FIX-016 rework 3: the record fails closed. NSE words one action many ways ("Fv Splt Frm Rs 10
# To Re 1", "Bonus Preference Shares 21:1"), so a row is judged by every word in it. It is a
# ratio only when each word is one of an equity bonus or a face-value split, or of a part that
# leaves the price basis alone; neutral only when each word is one of such a part. Any other
# row is not read, and grading gives no result across it. The words are those of NSE's lists
# for the configured symbols, read in October 2026.
_NEUTRAL_WORDS = frozenset({
    # dividends, in NSE's spellings
    "dividend", "div", "divided", "interim", "final", "fin", "special", "spl", "int", "second",
    # meetings and votes
    "annual", "general", "meeting", "agm", "egm", "extra", "ordinary", "e", "voting",
    # buy backs, interest and redemption
    "buy", "back", "buyback", "interest", "payment", "redemption",
    # amounts, dates, NSE's notes on a revised row, and joining words
    "rs", "re", "per", "share", "shares", "sh", "equity", "and", "of", "plus", "including",
    "record", "date", "dates", "book", "closure", "purpose", "revised",
    "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec",
})
# A registrar change, removed before the words are read ("change" and "transfer" alone are not
# neutral words).
_NEUTRAL_PHRASE_RE = re.compile(r"change\s+in\s+registrar(?:\s+and\s+transfer\s+agent)?", re.I)
_RATIO_WORDS = {
    "bonus": frozenset({"bonus", "issue", "eq"}),
    "split": frozenset({"face", "value", "split", "sub", "division", "from", "to",
                        "fv", "splt", "frm"}),
}
# Words that name a change in the share count (a bonus or a face-value change), read or not.
_SHARE_COUNT_RE = re.compile(r"bonus|split|splt|sub-?\s*div|\bfv\b|face\s*value", re.I)
_WORD_RE = re.compile(r"[a-z]+")

_NSE_DATE_FMTS = ("%d-%b-%Y", "%d-%m-%Y", "%Y-%m-%d")


def _parse_date(raw: str) -> str | None:
    raw = (raw or "").strip()
    for fmt in _NSE_DATE_FMTS:
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _row_desc(row: dict) -> str:
    for key in ("subject", "desc", "purpose"):
        v = row.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def _row_ex_date(row: dict) -> str | None:
    for key in ("exDate", "ex_date", "date", "exdate"):
        v = row.get(key)
        if isinstance(v, str) and v.strip():
            return _parse_date(v.strip())
    return None


def basis_change_kind(desc: str) -> str:
    """The kind of price-basis change a row names that no ratio in it
    converts ("" when it names none): demerger, scheme of arrangement,
    consolidation, capital reduction or rights issue."""
    return next((kind for kind, pattern in _BASIS_CHANGE_KINDS if pattern.search(desc)), "")


def _words(text: str) -> set[str]:
    return set(_WORD_RE.findall(_NEUTRAL_PHRASE_RE.sub(" ", text).lower()))


def _share_count_parts(desc: str) -> list[tuple[str, float, str]] | None:
    """(kind, ratio, the words that state it) of the bonus and the split a
    row names, the bonus first. None when it names one whose ratio it does
    not state in a form read here: a bonus with no "new:held" ratio, a split
    with no two face values, or a ratio that adds no shares (a "split" from
    Rs 1 to Rs 10 is a consolidation)."""
    parts: list[tuple[str, float, str]] = []
    if "bonus" in desc.lower():
        m = _BONUS_RE.search(desc)
        if not m:
            return None
        new, held = float(m.group(1)), float(m.group(2))
        if not (new > 0 and held > 0):
            return None
        parts.append(("bonus", (new + held) / held, m.group(0)))
    if _NAMES_SPLIT_RE.search(desc):
        m = _SPLIT_RE.search(desc)
        if not m:
            return None
        old_fv, new_fv = float(m.group(1)), float(m.group(2))
        if not (new_fv > 0 and old_fv > new_fv):
            return None
        parts.append(("split", old_fv / new_fv, m.group(0)))
    return parts


def _read_ratios(desc: str, action: AppliedCorpAction | None,
                 beside_change: bool) -> tuple[AppliedCorpAction, ...]:
    """The ratios a row states for equity shares, read in full: one for an
    equity bonus or a face-value split, two for a row naming both (FIX-017:
    "Bonus 1:1/Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs
    2/- Per Share", BAJFINANCE 2016, is ×2 and ×5, a tenth of the price). The
    first keeps the row's key (`parse_action`'s, so a row applied before is
    known by it), the second adds "|split". Every word must be of an equity
    bonus or a face-value split or of a neutral part; beside a change no ratio
    converts, only the words that state the ratios are read: that change
    already leaves the row's day without a result. Else (): "Bonus Preference
    Shares 21:1" is not 22 equity shares for one."""
    if action is None or action.kind not in ("bonus", "split"):
        return ()
    parts = _share_count_parts(desc)
    if not parts:
        return ()
    text = " ".join(said for _kind, _ratio, said in parts) if beside_change else desc
    if not _words(text) <= _NEUTRAL_WORDS.union(*(_RATIO_WORDS[k] for k, _r, _s in parts)):
        return ()
    return tuple(action.model_copy(update={"kind": kind, "ratio": ratio,
                                           "key": action.key if i == 0
                                           else f"{action.key}|{kind}"})
                 for i, (kind, ratio, _said) in enumerate(parts))


def parse_action(row: dict) -> AppliedCorpAction | None:
    """Parse one raw NSE actions() row into an AppliedCorpAction: its bonus,
    else its split, else its dividend. Returns None for unrecognised or
    non-financial rows (AGM/EGM/rights…). The first amount found, not yet a
    reading: `action_record` decides which bonus and split rows are ratios of
    equity shares (FIX-017: the holding sync applies only those)."""
    desc = _row_desc(row)
    ex_date = _row_ex_date(row)
    if not desc or not ex_date:
        return None

    low = desc.lower()
    symbol = str(row.get("symbol", "")).upper()
    key = f"{symbol}|{ex_date}|{desc[:40]}"
    today_iso = date.today().isoformat()

    m = _BONUS_RE.search(low)
    if m:
        new, base = float(m.group(1)), float(m.group(2))
        if base > 0:
            return AppliedCorpAction(
                key=key, ex_date=ex_date, kind="bonus", desc=desc,
                ratio=(new + base) / base, applied_on=today_iso,
            )
    if _NAMES_SPLIT_RE.search(low):
        m = _SPLIT_RE.search(low)
        if m:
            old_fv, new_fv = float(m.group(1)), float(m.group(2))
            if new_fv > 0:
                return AppliedCorpAction(
                    key=key, ex_date=ex_date, kind="split", desc=desc,
                    ratio=old_fv / new_fv, applied_on=today_iso,
                )
    if "dividend" in low:
        m = _DIV_RE.search(low)
        if m:
            after = low[m.end(1):].lstrip()
            if after.startswith("%"):
                # AUD-046: percent-of-face-value quote ("Dividend 150%") —
                # booking it as ₹/share would inflate P&L and could suppress a
                # legitimate EXIT. Needs the face value to convert; skip.
                logger.warning(
                    "[corp_actions] percent-of-face-value dividend skipped "
                    "(needs face value, AUD-046): %s", desc[:80],
                )
                return None
            return AppliedCorpAction(
                key=key, ex_date=ex_date, kind="dividend", desc=desc,
                dividend_per_share=float(m.group(1)), applied_on=today_iso,
            )
    if _SHARE_COUNT_RE.search(desc):
        logger.warning(
            "[corp_actions] unparseable split/bonus row (manual review needed): %s", desc[:80]
        )
    return None


@dataclass(frozen=True)
class ActionRecord:
    """What NSE listed for one symbol in one sync (PR-009).

    `actions`: its bonus and split rows, parsed and read in full
    (`_read_ratios`; a row naming a bonus and a split gives both, FIX-017).
    The holding sync applies these and no other share-count change.
    `covers_from`: the earliest ex-date of any row it
    returned, whatever the kind, so every bonus or split with a later ex-date
    is in `actions` or `unparsed`; "" when it returned no dated row (NSE's
    answer, or a failed fetch: `fetch_corp_actions` returns [] for both). For
    a record read from the whole market's list (FIX-075), the first ex-date
    that list was asked for.
    `rows` (FIX-018): how many rows it returned, dated or not, so 0 with an
    answer read by `read_corp_actions` means NSE lists nothing for the symbol.
    `unparsed`: ex-dates of rows naming a bonus or a face-value change that
    are not read as a ratio: one that could not be parsed, a bonus of other
    securities ("Bonus Preference Shares 21:1"), or one in words the record
    does not know ("Agm/Div-Rs.2/Fv Rs10tors5").
    `basis_changes` (FIX-016): (ex-date, kind) of rows that change the price
    basis by an amount they do not give (`basis_change_kind`), whatever else
    the row also says, and of any other row with a word that is not of a
    neutral part, as a corporate action of no known kind (rework 3)."""
    actions: tuple[AppliedCorpAction, ...] = ()
    covers_from: str = ""
    unparsed: tuple[str, ...] = ()
    basis_changes: tuple[tuple[str, str], ...] = ()
    rows: int = 0


def action_record(rows: list[dict], symbol: str) -> ActionRecord:
    """The ActionRecord of one symbol's raw NSE actions() rows. A row
    without an ex-date is not read."""
    actions, unparsed, changes, days = [], [], [], []
    for row in rows:
        ex = _row_ex_date(row)
        if ex is None:
            continue
        days.append(ex)
        desc = _row_desc(row)
        kind = basis_change_kind(desc)
        ratios = _read_ratios(desc, parse_action(dict(row, symbol=symbol)), bool(kind))
        words = _words(desc)
        if ratios:
            actions.extend(ratios)
        elif _SHARE_COUNT_RE.search(desc):
            unparsed.append(ex)
        elif not kind and not (words and words <= _NEUTRAL_WORDS):
            kind = f"corporate action of no known kind ({desc[:60]!r})"
        if kind:
            changes.append((ex, kind))
    return ActionRecord(actions=tuple(actions), covers_from=min(days) if days else "",
                        unparsed=tuple(sorted(unparsed)),
                        basis_changes=tuple(sorted(set(changes))), rows=len(rows))


def apply_actions_to_holding(
    holding: Holding, actions: list[AppliedCorpAction | None], today: date, *,
    quiet: bool = False,
) -> tuple[int, list[tuple[AppliedCorpAction, float]]]:
    """Apply every unapplied action with buy_date < ex_date <= today, or with an
    ex-date after the day an older lot merged into the holding was bought, to
    the shares bought before it (FIX-077).
    Mutates the holding in place. Returns (number applied, dividend events)
    where each dividend event is (action, cash credit) — the caller books the
    credit to cash and the transactions ledger (AUD-045). `quiet`: nothing is
    booked, a copy is worked out for a screen (FIX-079), so nothing is logged."""
    say = logger.debug if quiet else logger.info
    applied_keys = {a.key for a in holding.applied_actions}
    # FIX-017: one bonus and one split per ex-date, whichever row states it. A row NSE rewords
    # ("Bonus 1:10 (Revised)") has a new key and is the same bonus.
    applied_steps = {(a.ex_date, a.kind) for a in holding.applied_actions
                     if a.kind in ("bonus", "split")}
    valid = sorted((a for a in actions if a is not None), key=lambda a: a.ex_date)
    # FIX-087: NSE rewords a dividend's row too ("... (Purpose Revised)"), and lists a renamed
    # stock's old rows under its new ticker. So a dividend is known by its ex-date and amount,
    # and credited as often as NSE has rows of that amount for that day: a final and a special of
    # Rs 5 are two rows and two dividends, one row under new words is the one already credited.
    listed = Counter((a.ex_date, a.dividend_per_share)
                     for a in {a.key: a for a in valid}.values() if a.kind == "dividend")
    credited = Counter((a.ex_date, a.dividend_per_share)
                       for a in holding.applied_actions if a.kind == "dividend")
    count = 0
    div_events: list[tuple[AppliedCorpAction, float]] = []
    for action in valid:
        if action.key in applied_keys:
            continue
        ex = date.fromisoformat(action.ex_date)
        shares = holding.shares_before(action.ex_date)
        if ex > today or (ex <= date.fromisoformat(holding.buy_date) and shares <= 0):
            continue
        if action.kind in ("bonus", "split") and (action.ex_date, action.kind) in applied_steps:
            say("[corp_actions] %s: the %s ex %s is already applied under another row; "
                "not applied twice (%s)", holding.symbol, action.kind, action.ex_date,
                action.desc[:60])
            continue
        if action.kind == "dividend":
            paid = (action.ex_date, action.dividend_per_share)
            if credited[paid] >= listed[paid]:
                say("[corp_actions] %s: the dividend of Rs %g ex %s is already credited under "
                    "another row; not credited twice (%s)", holding.symbol,
                    action.dividend_per_share, action.ex_date, action.desc[:60])
                continue
            credited[paid] += 1
        if action.kind in ("bonus", "split") and action.ratio > 0:
            applied_steps.add((action.ex_date, action.kind))
            holding.multiply(action.ratio, action.ex_date)
        elif action.kind == "dividend":
            # Paid on the shares as they were counted that day: before a bonus
            # that went ex later and is already applied.
            since = math.prod(a.ratio for a in holding.applied_actions
                              if a.kind in ("bonus", "split") and a.ratio > 0
                              and a.ex_date > action.ex_date)
            credit = shares / since * action.dividend_per_share
            holding.dividends_received += credit
            div_events.append((action, round(credit, 2)))
        holding.applied_actions.append(action.model_copy(
            update={"applied_at": datetime.now(timezone.utc).isoformat()}))
        applied_keys.add(action.key)
        count += 1
        say(
            "[corp_actions] %s: applied %s (%s) ex=%s ratio=%.3f dps=%.2f",
            holding.symbol, action.kind, action.desc[:60], action.ex_date,
            action.ratio, action.dividend_per_share,
        )
    return count, div_events


def sync_reading(holding: Holding, rows: list[dict], record: ActionRecord,
                 today: date) -> tuple[list[AppliedCorpAction], list[str]]:
    """FIX-017: what the sync may apply to `holding` from NSE's `rows`, and a
    named line for each share-count row after its buy, by `today`, that
    leaves its quantity and average price unchanged.

    Applied: the bonus and split ratios `record` reads in full (the exit
    rule's grading reads the same), one per ex-date and kind, and each row
    `parse_action` reads as a dividend in rupees. Never applied: a row the
    record cannot read (a bonus of preference shares, debentures or NCRPS, a
    split with no face values), and a day with two ratios of one kind.
    Named, never reversed: a bonus or split the holding applied under an
    earlier reading that NSE's list, reaching back to it, no longer gives."""
    buy, last = holding.first_bought, today.isoformat()
    by_step: dict[tuple[str, str], list[AppliedCorpAction]] = {}
    for a in record.actions:
        by_step.setdefault((a.ex_date, a.kind), []).append(a)
    steps, gaps = [], []
    for (ex, kind), found in sorted(by_step.items()):
        ratios = sorted({a.ratio for a in found})
        if len(ratios) == 1:
            steps.append(found[0])
        elif buy < ex <= last:
            gaps.append(f"NSE lists two {kind} ratios ex {ex} ({ratios[0]:g} and "
                        f"{ratios[-1]:g}); neither is applied")
    for ex in record.unparsed:
        if buy < ex <= last:
            said = " / ".join(sorted({_row_desc(r)[:60] for r in rows if _row_ex_date(r) == ex
                                      and _SHARE_COUNT_RE.search(_row_desc(r))}))
            gaps.append(f"NSE lists a split or bonus on {ex} that could not be read "
                        f"({said!r}); the quantity and average price are unchanged")
    if record.covers_from:
        for a in holding.applied_actions:
            if (a.kind in ("bonus", "split") and record.covers_from <= a.ex_date <= last
                    and (a.ex_date, a.kind) not in by_step):
                gaps.append(f"the {a.kind} ex {a.ex_date} (×{a.ratio:g}) was applied under an "
                            "earlier reading, and NSE's row no longer reads as one; the "
                            "quantity and average price keep it until corrected by hand")
    dividends = [a for a in (parse_action(dict(r, symbol=holding.symbol)) for r in rows)
                 if a is not None and a.kind == "dividend"]
    return steps + dividends, gaps


def book_actions(portfolio: Portfolio, holding: Holding, actions: list[AppliedCorpAction],
                 today: date, *, quiet: bool = False) -> tuple[int, list[TransactionRecord]]:
    """Apply `actions` to `holding` of `portfolio` and credit its dividends to
    the cash (AUD-045; none when no cash is kept). Returns (number applied, the
    DIV rows): the caller holds the user's lock, appends the rows its ledger
    does not have yet and saves. The sync and a hand sale (FIX-079) both book
    through here."""
    from core.portfolio.autopilot import make_txn_id   # lazy: avoids import cycle

    count, div_events = apply_actions_to_holding(holding, actions, today, quiet=quiet)
    rows: list[TransactionRecord] = []
    for action, credit in div_events:
        if portfolio.cash_deployable is None or credit <= 0:
            continue
        cash_before = portfolio.cash_deployable
        portfolio.cash_deployable = round(cash_before + credit, 2)
        rows.append(TransactionRecord(
            txn_id=make_txn_id(portfolio.user_id, action.ex_date,
                               holding.symbol, "DIV", action.key),
            date=action.ex_date,
            ts=datetime.now(timezone.utc).isoformat(),
            user_id=portfolio.user_id, symbol=holding.symbol,
            side="DIV", qty=0.0, price=action.dividend_per_share,
            value=round(credit, 2), cash_before=round(cash_before, 2),
            cash_after=portfolio.cash_deployable,
            holding_qty_after=holding.adj_qty, realized_pnl=0.0,
            source="autopilot", note=f"dividend: {action.desc[:40]}",
            basis="corporate_action"))
    return count, rows


def _bought_on(holding: Holding) -> date | None:
    """The day the first of its shares were bought, whichever purchase brought
    them (FIX-077). None for a buy date that is no date: a file import takes any
    text. The sync names such a holding every day; no action can be placed
    against it."""
    try:
        return date.fromisoformat(holding.first_bought)
    except ValueError:
        return None


def _rows_by_code(rows) -> dict[str, list[dict]]:
    by_code: dict[str, list[dict]] = {}
    for row in rows:
        by_code.setdefault(str(row.get("symbol") or "").strip().upper(), []).append(row)
    return by_code


def known_rows(held: list[Holding], on: date,
               ask: bool = True) -> tuple[dict[str, list[dict]], dict[str, str]]:
    """FIX-079: ({NSE code: its rows} from their buys to `on`, {symbol: why} of
    each of `held` that no list answers for).

    A company on NSE's main board with no row in the whole market's list had no
    action (FIX-076's rule). A fund or a small company (SME) is never in that
    list, so NSE is asked for the stock itself: its own list has a fund's splits."""
    return _rows_since({h.symbol: day for h in held if (day := _bought_on(h)) is not None},
                       on, ask)


def _empty_own_list(code: str) -> str:
    """Why an empty list of the stock's own is no answer."""
    return (f"NSE's own list for {code} is empty, as it is for a small company that had "
            "a bonus")


def rows_to_sell(holding: Holding, on: date) -> tuple[dict[str, list[dict]], str]:
    """FIX-094: ({NSE code: its rows}, "") for a sale of `holding` by hand at a
    close of `on`, or ({}, why) when no list answers.

    `known_rows`, and when it was the whole market's list that did not answer,
    NSE's own list for this stock, which the evening sync asks for first. An
    empty one is no answer: NSE gives one for a small company (SME) that had a
    bonus (B-380), and the sale would lose half the money for good. Nor is one
    that begins after the first purchase (`known_rows_of`). A screen does not
    come here: it would ask NSE once for every holding.

    Example: 100 shares, a 1:1 bonus went ex today, the market's list is out of
    reach and the stock's own holds the bonus: 200 shares are sold."""
    from backend.shared.data.fetchers.symbol_resolver import nse_symbol
    by_code, unread = known_rows([holding], on)
    why = unread.get(holding.symbol, "")
    if not why:
        return by_code, ""
    if by_code:                  # the market's list answered: it was the stock's own that did not
        return {}, why
    code = nse_symbol(holding.symbol, on)
    rows, own_why = known_rows_of(code, on, _bought_on(holding))
    if rows:
        return {code: rows}, ""
    return {}, f"{why}; {own_why or _empty_own_list(code)}"


def _rows_since(since: dict[str, date], on: date,
                ask: bool = True) -> tuple[dict[str, list[dict]], dict[str, str]]:
    """`known_rows` for any stocks: {symbol: the day after which its actions
    count}. No rows at all beside an unread stock: the whole market's list did
    not answer (one that answers has some)."""
    from backend.shared.data.fetchers.symbol_resolver import nse_symbol
    from core.audit.price_basis import _always_listed
    from services.data.fetchers.bhavcopy import load_listing
    if not since:
        return {}, {}
    listed, why = known_actions(min(since.values()), on, ask)
    if listed is None:
        return {}, dict.fromkeys(since, why)
    by_code = _rows_by_code(listed.rows)
    unnamed = {s: code for s in since if (code := nse_symbol(s, on)) not in by_code}
    listing = (load_listing() or {}) if unnamed else {}
    unread: dict[str, str] = {}
    for symbol, code in unnamed.items():
        if _always_listed(code, listing):
            continue
        rows, why = known_rows_of(code, on, since[symbol], ask)
        if rows is None:
            unread[symbol] = why
        else:
            by_code[code] = rows
    return by_code, unread


def basis_changed(symbol: str, after: date, on: date) -> tuple[str, str]:
    """FIX-080: (what NSE lists for `symbol` with an ex-date after `after` and
    by `on` that changes what one share is, "") or ("", why no list answers).
    ("", "") when it lists none. A bonus, a split, a rights issue, a demerger
    or a row that cannot be read counts; a dividend or a meeting does not.

    Which list answers for a stock is `known_rows`' rule. An empty list of the
    stock's own is no answer: NSE gives one for a small company (SME) that had
    a bonus too (B-380)."""
    from backend.shared.data.fetchers.symbol_resolver import nse_symbol
    if after >= on:
        return "", ""
    by_code, unread = _rows_since({symbol: after}, on)
    if symbol in unread:
        return "", unread[symbol]
    code = nse_symbol(symbol, on)
    listed = by_code.get(code)
    if listed is not None and not listed:
        return "", _empty_own_list(code)
    rows = [r for r in listed or [] if after.isoformat() < (_row_ex_date(r) or "") <= on.isoformat()]
    record = action_record(rows, symbol)
    changes = sorted([(a.ex_date, a.kind) for a in record.actions]
                     + [(ex, "split or bonus that could not be read") for ex in record.unparsed]
                     + list(record.basis_changes))
    return ", ".join(f"{kind} ex {ex}" for ex, kind in changes), ""


def pending_actions(holding: Holding, by_code: dict[str, list[dict]],
                    on: date) -> list[AppliedCorpAction]:
    """FIX-079: what the sync of day `on` would apply to `holding`, read as it
    reads the rows. Those from before the buy are left out first, so that a
    screen does not repeat the parser's warnings about them at every open."""
    from backend.shared.data.fetchers.symbol_resolver import nse_symbol
    bought = _bought_on(holding)
    if bought is None:
        return []
    rows = [r for r in by_code.get(nse_symbol(holding.symbol, on), [])
            if bought.isoformat() < (_row_ex_date(r) or "") <= on.isoformat()]
    if not rows:
        return []
    return sync_reading(holding, rows, action_record(rows, holding.symbol), on)[0]


def counted_at(portfolio: Portfolio, days: dict[str, date],
               ask: bool = True) -> tuple[Portfolio, list[TransactionRecord]]:
    """FIX-079: shares and price belong together. A copy of `portfolio` in
    which each position of `days` ({symbol: the day of the close it is valued
    at}) has the shares, the average and the dividends of that day, though the
    sync has not booked them yet, and the DIV rows it will write. A close from
    before an ex-date keeps the old count. A position no list answers for is as
    it is stored. Writes nothing; never raises. `ask` False (FIX-101, a screen):
    only the lists on hand are read, and NSE is not asked."""
    from core.portfolio.parking import positions
    try:
        held = [h for h in positions(portfolio) if h.symbol in days]
        if not held:
            return portfolio, []
        by_code, unread = known_rows(held, max(days[h.symbol] for h in held), ask)
        if unread:
            (logger.warning if ask else logger.debug)("[corp_actions] shares are shown as stored for %s: %s",
                           ", ".join(sorted(unread)), "; ".join(sorted(set(unread.values()))))
        book, rows = portfolio.model_copy(deep=True), []
        for holding in positions(book):
            on = days.get(holding.symbol)
            if on is not None:
                rows += book_actions(book, holding, pending_actions(holding, by_code, on), on,
                                     quiet=True)[1]
        return book, rows
    except Exception as exc:
        logger.warning("[corp_actions] shares are shown as stored: %s", exc)
        return portfolio, []


def _market_rows(first: date, on: date) -> tuple[dict[str, list[dict]] | None, str, str]:
    """({NSE code: its rows}, the first ex-date covered, "") from NSE's list
    for the whole market, or (None, "", why) when no list answers. A code that
    is not in it is unread, not "no action": the list holds no fund and no
    small-company (SME) stock (`_rows_of`)."""
    listed, why = actions_between(first, on)
    if listed is None:
        return None, "", why
    return _rows_by_code(listed.rows), listed.covers_from, ""


def _rows_of(code: str, market: dict[str, list[dict]], covers_from: str) -> list[dict]:
    """The rows of NSE's `code` in the whole market's list. Raises when it has
    none, of any kind: NIFTYBEES's splits are in NSE's list of funds, so its
    absence here says nothing about its shares."""
    rows = market.get(code)
    if not rows:
        raise LookupError(f"the whole market's list, read from {covers_from}, does not name it "
                          "(it holds no fund and no small-company stock)")
    return rows


def positions_unread(portfolio, synced, failure: str = "") -> dict[str, str]:
    """FIX-075: {SYMBOL: why} for each position of `portfolio` whose
    corporate actions the day's sync did not settle, so its close cannot be
    set against its cost: the ones the sync names, one added while it ran,
    and every one when the sync itself broke (`failure`)."""
    from core.portfolio.parking import positions
    held = [h.symbol.strip().upper() for h in positions(portfolio)]
    if failure:
        return {symbol: failure for symbol in held}
    if not isinstance(synced, dict) or "unread" not in synced:
        return {}
    named = {str(s).strip().upper(): why for s, why in synced["unread"].items()}
    read = {str(s).strip().upper() for s in synced.get("records") or {}}
    return {symbol: named.get(symbol) or "it was added while the corporate actions were read"
            for symbol in held if symbol in named or symbol not in read}


def sync_corp_actions(store: PortfolioStore, today: date, fetch=read_corp_actions) -> dict:
    """Daily sync for every holding of one user. Non-fatal per symbol —
    pipeline errors are telemetry, never training signal.

    Two phases (AUD-001): network fetches run OUTSIDE the store lock (seconds
    per symbol), then apply + dividend cash credit + save run in one short
    critical section against a FRESH load. Dividends credit cash_deployable
    and append a DIV ledger row when cash accounting is on (AUD-045).

    FIX-017: NSE is asked for the code the close is read under
    (`symbol_resolver.nse_symbol`: the registry alias CANARABANK is listed as
    CANBK), and only `sync_reading`'s actions are applied, so the sync and the
    exit rule's grading read every row alike.

    FIX-075: `fetch` raises when NSE did not answer. Those symbols are then
    looked up in NSE's list for the whole market, read once for all of them
    (`corporate_action_list.actions_between`); its rows are applied the same
    way. It answers only for a stock it names, by a row of any kind: one it
    does not name may be a fund or a small-company stock, which NSE lists
    elsewhere, and is unread.

    The result's `records` maps each symbol whose rows were read to its
    ActionRecord (PR-009); `gaps` maps a symbol to the named lines of
    `sync_reading`, each also logged as a data-health warning; `unread` maps
    a symbol to why its stored quantity and cost may not be the close's: no
    list answered for it, or what was read could not be saved."""
    from backend.shared.data.fetchers.symbol_resolver import nse_symbol
    from core.portfolio.parking import positions   # FLOOR-1: the parked units too

    # Phase 1 — network, lock-free, keyed by symbol from a snapshot.
    snapshot = store.load()
    actions_by_symbol: dict[str, list] = {}
    records: dict[str, ActionRecord] = {}
    gaps: dict[str, list[str]] = {}
    unread: dict[str, str] = {}

    def read(holding: Holding, rows: list[dict], covers_from: str = "") -> None:
        record = action_record(rows, holding.symbol)
        if covers_from:
            record = replace(record, covers_from=covers_from)
        actions, lines = sync_reading(holding, rows, record, today)
        records[holding.symbol] = record
        actions_by_symbol[holding.symbol] = actions
        for line in lines:
            logger.warning("[corp_actions] data health: %s: %s", holding.symbol, line)
        if lines:
            gaps[holding.symbol] = lines

    failed: list[tuple[Holding, date, str, str]] = []    # holding, buy day, NSE's code, why
    for holding in positions(snapshot):
        try:
            bought = date.fromisoformat(holding.first_bought)    # FIX-077: any lot's
            code = nse_symbol(holding.symbol, today)
        except Exception as exc:
            unread[holding.symbol] = f"its buy date or its NSE code cannot be read ({exc})"
            logger.warning("[corp_actions] %s is left alone today: %s", holding.symbol,
                           unread[holding.symbol])
            continue
        try:
            read(holding, fetch(code))
        except Exception as exc:
            logger.warning("[corp_actions] NSE's list for %s could not be read, the whole "
                           "market's is asked: %s", holding.symbol, exc)
            failed.append((holding, bought, code, type(exc).__name__))
    if failed:
        market, covers_from, why_not = _market_rows(min(b for _h, b, _c, _w in failed), today)
        for holding, _bought, code, why in failed:
            said = f"NSE's list of its corporate actions could not be read ({why})"
            try:
                if market is None:
                    raise LookupError(why_not)
                read(holding, _rows_of(code, market, covers_from), covers_from)
            except Exception as exc:
                unread[holding.symbol] = f"{said}; {exc}"
                logger.warning("[corp_actions] %s is left alone today: %s", holding.symbol,
                               unread[holding.symbol])
    out = {"applied": 0, "symbols": [], "records": records, "gaps": gaps, "unread": unread}
    if not any(actions_by_symbol.values()):
        return out

    # Phase 2 — locked apply + credit + save on fresh state.
    with store.locked():
        portfolio = store.load()
        total, touched, div_txns = 0, [], []
        for holding in positions(portfolio):
            actions = actions_by_symbol.get(holding.symbol)
            if not actions:
                continue
            n, rows = book_actions(portfolio, holding, actions, today)
            div_txns += rows
            if n:
                total += n
                touched.append(holding.symbol)
        if total:
            existing = {t.txn_id for t in store.load_transactions(limit=2000)}
            for t in div_txns:
                if t.txn_id not in existing:
                    store.append_transaction(t)
            try:
                store.save(portfolio)
            except Exception as exc:
                logger.error(
                    "[corp_actions] portfolio save failed after %d applied actions (non-fatal): %s",
                    total, exc,
                )
                for symbol in touched:
                    unread[symbol] = "its corporate actions were read but could not be saved"
                return {**out, "save_failed": True}
        return {**out, "applied": total, "symbols": touched}
