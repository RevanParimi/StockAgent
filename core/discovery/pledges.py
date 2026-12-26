"""
What share of each shortlisted stock's promoter holding is pledged, for the
discovery screen's pledge guard (core/discovery/guards.py).

Three places answer, in this order (FIX-093):

1. **NSE's pledge table** (`corporate-pledgedata`), one row per company for the
   latest quarter filed. More than one row is not used: a row names the
   company, not the symbol, so which is which cannot be told.
2. **The company's latest shareholding filing** at NSE, for a stock the table
   did not answer: the filing itself gives the promoter shares pledged as a
   share of the promoter holding. A filing already read is not fetched again.
3. **The last read kept** in data/discovery/pledges.json, for a stock neither
   answered today.

A read counts while its quarter (or the filing's own day) ended at most 200
days before the screen's session (`oldest`, from guards.py); an older one is
dropped. Of two reads the one with the later quarter counts. A stock with no
read at all is unknown: the guard keeps it and records it.

**A table with no row for the whole shortlist is a failed read.** On 24 and 26
Dec 2026 NSE answered every call with status 200 and an empty list, so a guard
that asked only the table rejected nobody and nothing said so. The failure is
one check in the screen's `degraded_checks`: `pledge_table: <what was used
instead>`, or `promoter_pledge` when no stock could be judged at all.
`table_fault` reads it back for the weekly job (`partial`, with the text in its
note) and the watchdog (`discovery_pledge_table`).

Example: IndusInd Bank's filing for 30 Sep 2026 says 50,267,535 of the
117,516,010 promoter shares are pledged, 42.78%. The table is empty on 24 Dec:
the filing rejects the stock. On 1 Jan NSE does not answer at all: the 42.78%
kept, 93 days old, rejects it again.
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from core.config import settings
from core.events.disclosures import (
    pledged_from_shareholding_xbrl, pledged_share_of_promoter, quarters_from_list,
)
from core.utils.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)

NOBODY_JUDGED = "promoter_pledge"       # guards.py GUARD_SOURCES: the gate checked no stock
TABLE_EMPTY = "pledge_table"
_PAUSE_S = 0.5                          # between two calls, as nse_disclosures.py
_MAX_FAILED_IN_A_ROW = 5                # NSE is down: stop asking for the filings


def _path() -> Path:
    return Path(settings.DISCOVERY_DATA_DIR) / "pledges.json"


# Seams: each is the only call to its outside system.
def _make_nse():
    from services.data.fetchers.nse_client import make_nse
    return make_nse()


def _close_nse(nse) -> None:
    from services.data.fetchers.nse_client import close_nse
    close_nse(nse)


def _list_filings(nse, symbol: str):
    from services.data.fetchers.nse_disclosures import shareholding_quarters
    return shareholding_quarters(nse, symbol)


def _fetch_document(nse, url):
    from services.data.fetchers.nse_disclosures import fetch_document
    return fetch_document(nse, url)


def _pause() -> None:
    time.sleep(_PAUSE_S)


def _load() -> dict[str, dict]:
    """The reads kept, by symbol; {} when there are none or the file cannot be
    read (logged). An entry without a number and a day is left out."""
    try:
        raw = json.loads(_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        logger.warning("[discovery.pledges] the kept reads cannot be read: %s", exc)
        return {}
    return {s: r for s, r in (raw.items() if isinstance(raw, dict) else ())
            if isinstance(r, dict) and isinstance(r.get("pct"), (int, float))
            and isinstance(r.get("quarter"), str)}


def _save(reads: dict[str, dict]) -> None:
    try:
        atomic_write_json(_path(), reads, sort_keys=True)
    except OSError as exc:
        logger.warning("[discovery.pledges] the reads were not kept: %s", exc)


def _from_filing(nse, symbol: str, oldest: str, kept: dict | None) -> tuple[dict | None, bool]:
    """(the read of `symbol`'s latest shareholding filing, whether NSE
    answered). The read is None when there is no filing since `oldest` or it
    does not say; the kept one when this very filing was read before."""
    rows, error = _list_filings(nse, symbol)
    _pause()
    if error:
        return None, False
    latest = next(iter(quarters_from_list(rows, symbol)), None)
    if latest is None or latest["quarter_end"] < oldest or not latest["xbrl"]:
        return None, True
    if kept and kept.get("filing") == latest["xbrl"]:
        return kept, True
    text, error = _fetch_document(nse, latest["xbrl"])
    _pause()
    if error:
        return None, False
    said = pledged_from_shareholding_xbrl(text, symbol)
    if said is None or said[1] < oldest:
        logger.warning("[discovery.pledges] %s: the filing of %s gives no usable pledged share",
                       symbol, latest["quarter_end"])
        return None, True
    return {"pct": said[0], "quarter": said[1], "source": "filing",
            "filing": latest["xbrl"]}, True


def _from_filings(symbols: list[str], oldest: str, kept: dict[str, dict]) -> dict[str, dict]:
    """The filings' reads for `symbols`. Stops after _MAX_FAILED_IN_A_ROW
    stocks in a row that NSE did not answer. Never raises: a company whose
    filing breaks the reader is left out and the others are still read."""
    out: dict[str, dict] = {}
    if not symbols:
        return out
    try:
        nse = _make_nse()
    except Exception as exc:
        logger.warning("[discovery.pledges] no NSE client, no filing asked for: %s", exc)
        return out
    failed = 0
    try:
        for symbol in symbols:
            try:
                read, answered = _from_filing(nse, symbol, oldest, kept.get(symbol))
            except Exception as exc:
                logger.warning("[discovery.pledges] %s: its filing cannot be read: %s", symbol, exc)
                read, answered = None, True
            if read:
                out[symbol] = read
            failed = 0 if answered else failed + 1
            if failed >= _MAX_FAILED_IN_A_ROW:
                logger.warning("[discovery.pledges] NSE did not answer for %d stocks in a row: "
                               "no more filings asked for", failed)
                break
    finally:
        _close_nse(nse)
    return out


def judge(table: dict[str, list[dict] | None], symbols: list[str],
          oldest: str) -> tuple[dict[str, float], str | None]:
    """({symbol: promoter shares pledged, % of the promoter holding}, the check
    of a failed table or None).

    `table` is `pledge_snapshots`' answer: each symbol's rows, None for a call
    that failed, {} when no client could be made (NSE is then not asked for
    filings either). `oldest` (YYYY-MM-DD) is the earliest quarter end used.
    A symbol not in the result is unknown."""
    if not symbols:
        return {}, None
    before = _load()
    kept = {s: r for s, r in before.items() if r["quarter"] >= oldest}
    today: dict[str, dict] = {}
    for symbol in symbols:
        rows = table.get(symbol) or []
        said = pledged_share_of_promoter(rows) if len(rows) == 1 else None
        if said and (said[1] or "") >= oldest:
            today[symbol] = {"pct": said[0], "quarter": said[1], "source": "table"}
    in_table = len(today)
    if table:
        today.update(_from_filings([s for s in symbols if s not in today], oldest, kept))
    for symbol, read in today.items():
        if read["quarter"] >= kept.get(symbol, read)["quarter"]:
            kept[symbol] = read
    if kept != before:
        _save(kept)

    judged = {s: float(kept[s]["pct"]) for s in symbols if s in kept}
    filings = len(today) - in_table
    earlier = len([s for s in judged if s not in today])
    counts = (f"{filings} judged on their latest shareholding filing, {earlier} on an earlier "
              f"read, {len(symbols) - len(judged)} not checked")
    logger.info("[discovery.pledges] %d stocks: %d in NSE's table, %s", len(symbols), in_table,
                counts)
    if any(table.get(s) for s in symbols):
        return judged, None
    if not judged:
        return {}, NOBODY_JUDGED
    return judged, (f"{TABLE_EMPTY}: NSE's pledge table gave no row for any of the "
                    f"{len(symbols)} stocks: {counts}")


def table_fault(checks: list[str] | None) -> str | None:
    """What a screen's checks say about a failed pledge table, in words; None
    when it answered or the guard is switched off."""
    if not settings.DISCOVERY_PLEDGE_GUARD:
        return None
    for check in checks or []:
        if check.startswith(f"{TABLE_EMPTY}: "):
            return check.split(": ", 1)[1]
        if check == NOBODY_JUDGED:
            return "no stock could be checked for pledged promoter shares, so all passed that rule"
    return None
