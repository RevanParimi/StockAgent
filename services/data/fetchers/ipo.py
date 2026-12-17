"""
Compass Phase C — NSE IPO / new-listing feed (spec §6.2).

Wraps the nse pkg's listCurrentIPO / listUpcomingIPO / listPastIPO. Field
names vary across NSE report vintages, so every field is resolved through
candidate-key tuples (same defensive pattern as bulk_block.py). Subscription
breakdown (QIB / retail ×) is OPTIONAL — records without it carry None and
downstream scoring renormalizes (dark-signal pattern, spec §8).

Degraded mode: on any fetch failure the previous cache is kept and flagged
degraded — no feed is a single point of failure.
"""
from __future__ import annotations

import json
import logging
import pathlib
import re
import tempfile
from datetime import date as _date
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from services.data.fetchers.ipo_bids import fetch_bid_ladder
from services.data.stores.source_health import record_source_result

logger = logging.getLogger(__name__)

_DEFAULT_CACHE = "data/market_cache/ipo.json"
_NSE_DATE_FMTS = ("%d-%b-%Y", "%d-%m-%Y", "%Y-%m-%d")
_PAST_WINDOW_DAYS = 120          # fetch a little beyond the 90d tracker window

_SYMBOL_KEYS = ("symbol", "sym", "SYMBOL")
_COMPANY_KEYS = ("companyName", "company", "issuerCompany", "COMPANY_NAME")
# listPastIPO has no `series` key at all — it carries `securityType`
# (verified live 2026-08-12). Without this the SME guard below never fires
# on the past feed, and 287 SME rows leak into a mainboard-only universe.
_SERIES_KEYS = ("series", "SERIES", "securityType")
_LISTING_DATE_KEYS = ("listingDate", "listing_date", "dateOfListing", "listingDt")
# The current/upcoming feeds carry the BIDDING window, not a listing date
# (verified live 2026-08-11, spec section 11.1). listPastIPO does carry
# listingDate, which is why _LISTING_DATE_KEYS stays.
_ISSUE_START_KEYS = ("issueStartDate", "issue_start_date", "biddingStartDate")
_ISSUE_END_KEYS = ("issueEndDate", "issue_end_date", "biddingEndDate")
_ISSUE_PRICE_KEYS = ("issuePrice", "issue_price", "finalIssuePrice", "priceBand", "issuePriceBand")
_QIB_KEYS = ("qibSubscriptionTimes", "qibTimes", "qib")
_RETAIL_KEYS = ("retailSubscriptionTimes", "riiTimes", "retail")
# `noOfTime` is what /api/ipo-current-issue actually ships (verified live
# 2026-08-11, spec section 11.1) and MUST stay first: _first() takes the
# earliest key present. The other three are unobserved legacy guesses, kept
# only because NSE field names drift across report vintages.
_TOTAL_SUB_KEYS = ("noOfTime", "noOfTimesSubscribed", "totalSubscriptionTimes",
                   "subscriptionTimes")
_SME_SERIES = {"SM", "ST", "SME"}
# Bonds and other non-equity instruments share the IPO feed. An equity-IPO
# study must not treat an NCD as a listing.
_NON_EQUITY_TYPES = {"DEBT", "N0", "N1", "IV", "RR"}


def _make_nse_client():
    """Isolated factory so tests can monkeypatch it."""
    from nse import NSE
    return NSE(download_folder=pathlib.Path(tempfile.mkdtemp()))


def _first(item: dict, keys: tuple[str, ...]) -> str:
    for k in keys:
        v = item.get(k)
        if v is not None and str(v).strip():
            return str(v).strip()
    return ""


def _parse_date(raw: str) -> str:
    for fmt in _NSE_DATE_FMTS:
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    return ""


def _parse_price(raw: str) -> float | None:
    """'315' -> 315.0; '300 to 315' / '₹300-315' -> 315.0 (upper band)."""
    nums = re.findall(r"\d+(?:\.\d+)?", raw.replace(",", ""))
    return float(nums[-1]) if nums else None


def _parse_x(raw: str) -> float | None:
    nums = re.findall(r"\d+(?:\.\d+)?", raw.replace(",", ""))
    return float(nums[0]) if nums else None


def _normalise(rows: list, status: str) -> list[dict]:
    from core.config import settings
    out: list[dict] = []
    for item in rows or []:
        if not isinstance(item, dict):
            continue
        symbol = _first(item, _SYMBOL_KEYS).upper()
        if not symbol:
            continue
        series = _first(item, _SERIES_KEYS).upper()
        if series in _SME_SERIES and not settings.DISCOVERY_INCLUDE_SME:
            continue                                     # spec §6.2: SME excluded
        if series in _NON_EQUITY_TYPES:
            continue
        total_x = _parse_x(_first(item, _TOTAL_SUB_KEYS))
        # `noOfTime` is the NSE-only figure, and NSE serves a literal 0.00 for
        # some rows. A bare 0.0 with no category breakdown means "unknown",
        # not "nobody bid" — the dark-signal rule, same as parse_bid_ladder.
        if total_x == 0.0:
            total_x = None
        out.append({
            "symbol": symbol,
            "company": _first(item, _COMPANY_KEYS),
            "series": series,
            "listing_date": _parse_date(_first(item, _LISTING_DATE_KEYS)),
            "issue_start": _parse_date(_first(item, _ISSUE_START_KEYS)),
            "issue_end": _parse_date(_first(item, _ISSUE_END_KEYS)),
            "issue_price": _parse_price(_first(item, _ISSUE_PRICE_KEYS)),
            "qib_x": _parse_x(_first(item, _QIB_KEYS)),
            "retail_x": _parse_x(_first(item, _RETAIL_KEYS)),
            "total_x": total_x,
            # noOfTime is the NSE-only figure (the ladder's all-exchange
            # `combined` total, when available, overwrites both this value
            # and the flag in _enrich_open_issues below) — it under-reports
            # vs the all-exchange figure the market actually quotes, so a
            # consumer showing this number unqualified would show a WRONG
            # number, not an honestly absent one.
            "total_x_nse_only": total_x is not None,
            "status": status,
        })
    return out


def load_ipo_cache(cache_path: str | None = None) -> dict:
    path = pathlib.Path(cache_path or _DEFAULT_CACHE)
    if not path.exists():
        return {"fetched_at": "", "degraded": True,
                "current": [], "upcoming": [], "past": []}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.error("[ipo] cache unreadable %s: %s", path, exc)
        return {"fetched_at": "", "degraded": True,
                "current": [], "upcoming": [], "past": []}


_LADDER_FIELDS = ("bid_ladder", "cutoff_share", "qib_x", "retail_x", "total_x",
                  "issue_size_cr", "ladder_read_at")


def _carry_forward(rec: dict, previous: dict | None, *,
                   ladder_fetched: bool = False) -> None:
    """Restore ladder-derived fields from the previous cache, in place.

    Every pass rebuilds rows from _normalise, which knows only what the LIST
    feed carries — and the list feed has no ladder. Without this, a closed
    issue's final ladder is destroyed by the next refresh, and that row is the
    completed demand picture the capture ledger exists to keep.

    Only fills fields the new row lacks: a fresh fetch always wins.

    `ladder_fetched=True` means THIS pass already asked NSE for a ladder and
    got one back — so a None `cutoff_share` here is this fetch's own honest
    reading (no demandGraph this time), not a gap to backfill. Restoring
    yesterday's cutoff_share onto today's fresh combined/qib/retail would fuse
    two different moments into one snapshot that never existed at any point in
    time, and _capture_signals then writes that composite into the append-only
    ledger as if it were a real reading (spec: dark-signal discipline). A
    closed issue or a failed fetch never sets this flag, so carry-forward keeps
    restoring cutoff_share there exactly as before.
    """
    if not previous:
        return
    prior = previous.get(rec.get("symbol", ""))
    if not isinstance(prior, dict):
        return
    for field in _LADDER_FIELDS:
        if field == "cutoff_share" and ladder_fetched:
            continue
        if rec.get(field) is None and prior.get(field) is not None:
            rec[field] = prior[field]
            if field == "total_x":
                # The qualifier must travel WITH the value it qualifies.
                # _normalise recomputes this as `total_x is not None`, so it is
                # always a bool and the `is None` guard above can never carry it.
                # A carried NSE-only total whose flag stayed False renders as if
                # it were the all-exchange figure — a wrong number, not a partial
                # one (spec §11.4).
                rec["total_x_nse_only"] = bool(prior.get("total_x_nse_only", False))


def _ist_now() -> datetime:
    """Seam for tests."""
    return datetime.now(ZoneInfo("Asia/Kolkata"))


def _enrich_open_issues(rows: list[dict], on: _date,
                        previous: dict | None = None) -> dict:
    """Attach the bid ladder to issues whose window is OPEN, in place.

    Only open issues get a live fetch: an upcoming one has no bids yet and a
    closed one will never change, so either would spend an NSE call to learn
    nothing. Closed issues instead inherit their last known ladder via
    _carry_forward. Bounded by IPO_MAX_LADDER_FETCHES because this runs inside
    a scheduler job.

    Returns the ladders asked for and read (SA-036: the job's partial
    outcome when an open issue's ladder could not be read), and `read`, the
    symbols whose ladder THIS pass read: the only ones _capture_signals may
    store (FIX-063).
    """
    from core.config import settings
    from core.ipo.calendar import issue_state

    counts: dict = {"enabled": True, "attempted": 0, "fetched": 0, "read": []}
    if not getattr(settings, "IPO_BID_LADDER_ENABLED", True):
        for rec in rows:
            _carry_forward(rec, previous)
        return {**counts, "enabled": False}

    budget = int(getattr(settings, "IPO_MAX_LADDER_FETCHES", 10))
    now = _ist_now()
    # B-300: an issue's book opens at 10:00 IST on its first day; asked before,
    # NSE answers with no total, which counts as a failed source.
    not_yet = now.date().isoformat() if now.date() == on and now.hour < 10 else None
    for rec in rows:
        if (issue_state(rec, on) != "open" or budget <= 0
                or (not_yet and rec.get("issue_start") == not_yet)):
            _carry_forward(rec, previous)
            continue
        counts["attempted"] += 1
        ladder = fetch_bid_ladder(rec["symbol"], rec.get("issue_price"))
        if ladder is None:
            # Budget is spent only on a SUCCESSFUL fetch: a run of dead-endpoint
            # failures must not exhaust the cap with zero enrichment (§9b).
            _carry_forward(rec, previous)
            continue
        counts["fetched"] += 1
        counts["read"].append(rec["symbol"])
        budget -= 1
        combined = ladder.get("combined") or {}
        rec["bid_ladder"] = ladder
        # SA-034: when it was read. The capture ledger writes no row for an
        # unchanged ladder, so a row's age alone cannot say the read stopped.
        rec["ladder_read_at"] = datetime.now(timezone.utc).isoformat()
        rec["cutoff_share"] = ladder.get("cutoff_share")
        # IPO-0b: the issue's scale, for the brief's size-tiered demand lean.
        # Only set when read — an absent size must stay None so the lean falls
        # back to its scale-free band rather than guessing a tier.
        if ladder.get("issue_size_cr") is not None:
            rec["issue_size_cr"] = ladder["issue_size_cr"]
        for field, key in (("qib_x", "qib"), ("retail_x", "retail")):
            if combined.get(key) is not None:
                rec[field] = combined[key]
        if combined.get("total") is not None:
            rec["total_x"] = combined["total"]
            rec["total_x_nse_only"] = False
        _carry_forward(rec, previous, ladder_fetched=True)
    return counts


def _capture_signals(rows: list[dict], on: _date, store=None,
                     read: list[str] | None = None) -> int:
    """Append one capture-ledger snapshot per issue that has a ladder.

    Spends NO additional API calls: it persists what _enrich_open_issues
    already fetched and previously discarded. An issue with no ladder is
    skipped rather than written as all-None — a row in the ledger asserts a
    reading was taken, and "we looked and there were no bids yet" is not the
    same claim as "we never looked".

    `read` names the symbols whose ladder this pass read; None means every
    row. A row can also hold a COPY of an older ladder (_carry_forward, for a
    closed issue or a failed read). Stamped now, that copy would claim the
    early book was still the book after the close, and the post-close verdict
    would take it for the final one (FIX-063).

    Never raises: a dead ledger must not break the cache write the morning
    brief depends on.
    """
    from core.config import settings
    from core.ipo.calendar import issue_state

    if not getattr(settings, "IPO_SIGNALS_ENABLED", True):
        return 0

    written = 0
    try:
        if store is None:
            from core.ipo.signals import IpoSignalStore
            store = IpoSignalStore()
        from core.ipo.signals import IpoSignalSnapshot
        stamp = datetime.now(timezone.utc).isoformat()
        for rec in rows:
            ladder = rec.get("bid_ladder")
            if not isinstance(ladder, dict):
                continue
            if read is not None and rec.get("symbol") not in read:
                continue
            snap = IpoSignalSnapshot(
                symbol=rec.get("symbol", ""),
                captured_at=stamp,
                state=issue_state(rec, on),
                issue_start=rec.get("issue_start", "") or "",
                issue_end=rec.get("issue_end", "") or "",
                combined=ladder.get("combined") or {},
                nse_only=ladder.get("nse_only") or {},
                cutoff_share=rec.get("cutoff_share"),
            )
            if store.append(snap):
                written += 1
    except Exception as exc:
        logger.warning("[ipo] signal capture failed (non-fatal): %s", exc)
        return written
    return written


def refresh_ipo_cache(cache_path: str | None = None,
                      on: _date | None = None,
                      signals_dir: str | None = None) -> dict:
    """Fetch current + upcoming + past-120d IPO lists, then enrich OPEN issues
    with their category-wise bid ladder. Never raises.

    `signals_dir` overrides where the P2 capture ledger (IpoSignalStore) is
    rooted, symmetric with `cache_path` for the JSON cache. None (the
    production default) keeps the real `data/ipo/` ledger untouched by this
    parameter — pass a tmp_path in tests so `refresh_ipo_cache` never has a
    codepath left free to write a fabricated row next to the P1 historical
    spine.
    """
    path = pathlib.Path(cache_path or _DEFAULT_CACHE)
    previous = load_ipo_cache(cache_path=str(path))
    on = on or _date.today()

    degraded = False
    current: list[dict] = []
    upcoming: list[dict] = []
    past: list[dict] = []
    ladders = {"enabled": True, "attempted": 0, "fetched": 0}
    try:
        nse = _make_nse_client()
        try:
            todate = datetime.now()
            fromdate = todate - timedelta(days=_PAST_WINDOW_DAYS)
            past = _normalise(nse.listPastIPO(fromdate, todate), "past")
            current = _normalise(nse.listCurrentIPO(), "current")
            upcoming = _normalise(nse.listUpcomingIPO(), "upcoming")
            record_source_result("nse.calendar", True)
        finally:
            from services.data.fetchers.nse_client import close_nse
            close_nse(nse)  # exit() + rmtree(download_folder) — AUD-017
    except Exception as exc:
        record_source_result("nse.calendar", False, exc)
        logger.warning("[ipo] fetch failed — keeping stale cache: %s", exc)
        degraded = True
        current = list(previous.get("current", []))
        upcoming = list(previous.get("upcoming", []))
        past = list(previous.get("past", []))

    if not degraded:
        prior_rows: dict[str, dict] = {}
        for bucket in ("current", "upcoming", "past"):
            for row in previous.get(bucket, []) or []:
                if isinstance(row, dict) and row.get("symbol"):
                    prior_rows.setdefault(row["symbol"], row)
        ladders = _enrich_open_issues(current + upcoming, on, previous=prior_rows)

        signal_store = None
        skip_capture = False
        try:
            from core.ipo.signals import IpoSignalStore
            signal_store = IpoSignalStore(base_dir=signals_dir)
        except Exception as exc:
            if signals_dir is not None:
                # An explicit override that fails to construct must NEVER
                # fall through to _capture_signals's own store=None branch —
                # that branch default-constructs the REAL data/ipo/ ledger,
                # which is exactly the fabricated-row-beside-the-P1-spine
                # failure mode this override exists to prevent. Skip capture
                # entirely instead of writing to a path nobody asked for.
                logger.warning(
                    "[ipo] signal store init failed for override %r — "
                    "skipping capture rather than falling back to the "
                    "default path (non-fatal): %s", signals_dir, exc)
                skip_capture = True
            else:
                # signals_dir=None IS the production default: letting
                # _capture_signals retry its own store=None construction is
                # correct here, not a fallback to somewhere unintended.
                logger.warning("[ipo] signal store init failed (non-fatal): %s", exc)

        if not skip_capture:
            captured = _capture_signals(current + upcoming, on, store=signal_store,
                                        read=ladders["read"])
            if captured:
                logger.info("[ipo] captured %d signal snapshot(s)", captured)

        try:
            from core.config import settings as _s
            from core.ipo.signals import IpoSignalStore
            IpoSignalStore(base_dir=signals_dir).prune(
                older_than_days=int(getattr(_s, "IPO_SIGNAL_RETENTION_DAYS", 400)))
        except Exception as exc:
            logger.warning("[ipo] signal prune failed (non-fatal): %s", exc)

    result = {
        # When NSE's lists were last READ. A failed pass keeps the old lists
        # and their time (empty if there never was a good one): stamped now,
        # a dead feed looked fresh to the watchdog for ever (FIX-064).
        "fetched_at": (previous.get("fetched_at") or "" if degraded
                       else datetime.now(timezone.utc).isoformat()),
        "degraded": degraded,
        "current": current, "upcoming": upcoming, "past": past,
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
    except OSError as exc:
        logger.error("[ipo] cache write failed %s: %s", path, exc)
    # SA-036: the ladders asked for and read, for the job's outcome; the cache
    # file keeps its shape.
    return {**result, "ladders": ladders}
