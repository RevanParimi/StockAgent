"""
Compass Phase B — Discovery Engine (spec §6): weekly funnel orchestration.

run_discovery_cycle() is the single entry point used by BOTH the Saturday
scheduler job and POST /discovery/run. Every stage is individually
non-fatal: a dark data feed degrades the screen, it never kills the cycle.

PR-004: the week's analyst budget (DISCOVERY_DEEP_DIVE_COUNT calls) goes
first to re-dives of shelf ideas the autopilot sold since their latest dive,
that are unverified or that are older than DISCOVERY_REDIVE_AFTER_DAYS,
leaving the IPO slots free, then to IPO candidates, then to the screen's ranks.

PR-037: re-dives also leave DISCOVERY_NEW_DIVE_FLOOR calls for the screen's
new companies (`budget_split`; `run_deep_dives` counts the room in calls). A
re-dive past the room is offered after the screen's ranks, so it takes only
the calls the new companies leave (`hygiene.redive_late`); one that gets none
is reported in `hygiene.redive_deferred` and comes up again, oldest first, the
following week. Example: budget 45, 2 IPO candidates, floor 15: at most 28
re-dives go first; with 35 due, 7 wait behind the screen.

PR-017: every dive is appended as issued to `dives.jsonl` (dive_record.py)
before the memo and the shelf change, with one run row naming the screen it
read; then the bare judge asks a plain model about the new ones
(bare_judge.py, `bare_judge` in the summary). The auditor grades both.

PR-025: last, after the paper reviews, some analyses are asked a second time on
the same evidence (second_run.py, `second_run` in the summary) to see whether
two runs agree. The second answer is recorded and never used.

PR-024: before that, each dive the shelf would take is argued against by a
second call on the evidence it read (challenge.py, `challenge` in the summary).
What its conviction would become is recorded and never used.

SHADOW-1: once the shelf has taken the run's dives, two shadow shelves are
recorded beside its additions (shadow_shelves.py, `shadow_shelves` in the
summary): the cut's top ranks with the dive as a veto, and the same with micro
companies capped. Nothing is bought from them; a failure costs only the row.
"""
from __future__ import annotations

import logging
from datetime import date

# Re-exported collaborators — tests and callers patch these names HERE.
from backend.shared.schemas.discovery import DiscoveryCandidate
from core.discovery.bare_judge import judge as judge_bare
from core.discovery.challenge import challenge_buys
from core.discovery.second_run import measure as measure_second_runs
from core.discovery.deep_dive import run_deep_dives
from core.discovery.dive_record import DiveRecord
from core.discovery.guards import GUARD_SOURCES
from core.discovery.paper_lane import run_paper_reviews
from core.discovery.screen import load_latest_screen, run_screen
from core.discovery.shadow_shelves import record_run as record_shadow_shelves
from core.discovery.sector_naming import summarise as summarise_sectors
from core.discovery.shelf import ShelfStore, autopilot_sales, no_longer_held, sold_since_dive
from services.data.fetchers.bhavcopy import load_listing, refresh_listing, sync_recent
from services.data.fetchers.bulk_block import refresh_bulk_block
from services.data.fetchers.corporate_action_list import refresh_action_list
from services.data.fetchers.surveillance import market_classification
from core.discovery.insider import refresh_insider_trades
from core.config import settings
from core.discovery.ipo_tracker import build_ipo_candidates, upcoming_lockin_alerts
from services.data.fetchers.ipo import refresh_ipo_cache

logger = logging.getLogger(__name__)

__all__ = [
    "run_discovery_cycle", "run_deep_dives", "run_paper_reviews", "DiveRecord", "judge_bare",
    "run_screen", "load_latest_screen", "record_shadow_shelves", "ShelfStore", "autopilot_sales",
    "no_longer_held",
    "sync_recent", "refresh_bulk_block", "refresh_listing", "load_listing", "refresh_action_list",
    "market_classification", "refresh_insider_trades",
    "refresh_ipo_cache", "build_ipo_candidates", "upcoming_lockin_alerts",
    "settings",
]


def budget_split(ipo_slots: int) -> dict:
    """How the week's analyst calls are shared (PR-037): `calls` in all,
    `ipo` taken by this week's IPO candidates, `new_floor` kept for the
    screen's new companies, and `redive_room`, the calls re-dives may take
    ahead of them: calls less the IPO candidates less the floor, never below 0. The
    floor is a minimum: when fewer re-dives are due, the new companies take
    the rest. Example: 45 calls, 2 IPO candidates, floor 15 -> room 28."""
    calls = max(0, int(settings.DISCOVERY_DEEP_DIVE_COUNT))
    floor = max(0, int(getattr(settings, "DISCOVERY_NEW_DIVE_FLOOR", 0)))
    return {"calls": calls, "ipo": ipo_slots, "new_floor": floor,
            "redive_room": max(0, calls - ipo_slots - floor)}


def run_discovery_cycle(on: date | None = None) -> dict:
    """sync EOD -> corporate-action list -> refresh bulk/block -> instrument listing -> ipo tracker ->
    shelf hygiene (drop non-companies, name sectors, pick re-dives) -> screen
    -> deep-dives -> shelf -> weekly paper reviews. Returns a stage-by-stage
    summary; never raises."""
    on = on or date.today()
    errors: list[str] = []

    try:
        sync = sync_recent(days_back=7)
    except Exception as exc:
        logger.warning("[discovery] sync failed (non-fatal): %s", exc)
        errors.append(f"sync failed: {exc}")
        sync = {}

    # FIX-034: NSE's corporate-action list, which the screen's price view reads.
    actions: dict = {}
    try:
        actions = refresh_action_list()
        if actions.get("error"):
            errors.append(f"corporate-action list: {actions['error']}"[:200])
    except Exception as exc:
        logger.warning("[discovery] corporate-action list failed (non-fatal): %s", exc)
        errors.append(f"corporate-action list failed: {exc}")

    # FIX-071: a refresh that failed twice keeps the last deals, which the
    # screen may still rank on for a week: the run says so.
    try:
        bulk_deals = refresh_bulk_block(weeks=4)
        if bulk_deals.get("refresh_error"):
            errors.append(f"bulk/block deals failed: {bulk_deals['refresh_error']}"[:200])
    except Exception as exc:
        logger.warning("[discovery] bulk/block refresh failed (non-fatal): %s", exc)
        errors.append(f"bulk_block failed: {exc}")

    # PR-011: every company's insider-trade filings for insider_buying. The
    # screen leaves the signal out, and says why, unless all were read.
    insider: dict = {}
    try:
        insider = refresh_insider_trades(on)
        if insider.get("error"):
            errors.append(f"insider trades failed: {insider['error']}"[:200])
    except Exception as exc:
        logger.warning("[discovery] insider trades refresh failed (non-fatal): %s", exc)
        errors.append(f"insider trades failed: {exc}")

    # PR-004: what NSE lists each symbol as. Without any listing no symbol can
    # be verified as a company, and the deep dives refuse to run blind.
    try:
        listing_info = refresh_listing(end=on)
    except Exception as exc:
        logger.warning("[discovery] listing refresh failed (non-fatal): %s", exc)
        listing_info = {"as_of": None, "fresh": False, "securities": 0}
    listing = load_listing()
    if listing is None:
        errors.append("instrument listing unavailable: no symbol can be verified as a "
                      "company, so no deep dive runs this week")

    ipo_cands: list = []
    if getattr(settings, "DISCOVERY_IPO_ENABLED", False):
        try:
            refresh_ipo_cache()
            ipo_cands = build_ipo_candidates(on=on)[
                : settings.DISCOVERY_IPO_MAX_DEEP_DIVES]
        except Exception as exc:
            logger.warning("[discovery] ipo stage failed (non-fatal): %s", exc)
            errors.append(f"ipo failed: {exc}")
            ipo_cands = []

    # PR-004: shelf hygiene before any new idea. Re-dives come first in the
    # budget but never take the IPO slots, nor (PR-037) the new companies' floor.
    shelf_store = ShelfStore()
    split = budget_split(len(ipo_cands))
    hygiene: dict = {"not_companies": {}, "classified": [], "redive": [], "sold_candidates": []}
    redive_cands: list[DiscoveryCandidate] = []
    # FIX-025: a sold stock's idea goes first. An unread ledger costs that
    # priority, never the week's other re-dives.
    sold: dict = {}
    try:
        sold = autopilot_sales()
    except Exception as exc:
        logger.warning("[discovery] autopilot sales unread (non-fatal): %s", exc)
        errors.append(f"autopilot sales unread: {exc}")
    sold_out: set[str] = set()
    try:
        sold_out = no_longer_held(sold)
    except Exception as exc:
        logger.warning("[discovery] holdings unread (non-fatal): %s", exc)
        errors.append(f"holdings unread, so no sold stock is dived as a new idea: {exc}")
    # FIX-033: an idea shelved before it kept its analysis's symbol is
    # verified from the score history; one of another company is dropped.
    # A failure here costs only the check, never the week's re-dives.
    try:
        hygiene["analyses"] = shelf_store.verify_analyses()
    except Exception as exc:
        logger.warning("[discovery] shelf analyses not verified (non-fatal): %s", exc)
        errors.append(f"shelf analyses not verified: {exc}")
    # PR-047: an idea shelved before it kept its model's own verdict reads it
    # from the verdict-shadow log; one the model did not rate a BUY is dropped,
    # one that cannot be told is re-dived first. A failure costs only the check.
    try:
        hygiene["model_verdicts"] = shelf_store.verify_model_verdicts()
    except Exception as exc:
        logger.warning("[discovery] shelf model verdicts not verified (non-fatal): %s", exc)
        errors.append(f"shelf model verdicts not verified: {exc}")
    try:
        hygiene["not_companies"] = shelf_store.drop_non_companies(listing)
        hygiene["classified"] = shelf_store.backfill_classification(market_classification)
        due = shelf_store.redive_due(on, sold)
        hygiene["redive_sold"] = [i.symbol for i in due if sold_since_dive(i, sold.get(i.symbol))]
        redive_cands = [DiscoveryCandidate(
            symbol=i.symbol, close=0.0, composite=0.0,
            flags=["redive", "sold"] if i.symbol in hygiene["redive_sold"] else ["redive"])
            for i in due]
        hygiene["redive"] = [c.symbol for c in redive_cands]
        hygiene["redive_deferred"] = []
    except Exception as exc:
        logger.warning("[discovery] shelf hygiene failed (non-fatal): %s", exc)
        errors.append(f"shelf hygiene failed: {exc}")
    try:
        recent = shelf_store.recently_dived(on)
    except Exception as exc:
        logger.warning("[discovery] dive memo unreadable (non-fatal): %s", exc)
        recent = set()

    screen = run_screen(on=on)          # never raises by contract

    # A candidate dived within the month and not on the shelf already has its
    # answer (below the floor, abstained, or outranked in its sector).
    new_cands = list(ipo_cands) + list(screen.candidates)
    if recent:
        hygiene["recently_dived"] = sorted({c.symbol for c in new_cands} & recent)
        new_cands = [c for c in new_cands if c.symbol not in recent]
    # FIX-025: a stock the autopilot bought stays managed after its sale, which
    # would keep it from a dive for good. Once no portfolio holds it, it takes
    # its rank in the screen like any other stock.
    if sold_out:
        hygiene["sold_candidates"] = sorted({c.symbol for c in new_cands} & sold_out)
        new_cands = [c.model_copy(update={"flags": [*c.flags, "sold"]}) if c.symbol in sold_out
                     else c for c in new_cands]
    # PR-037: re-dives past the room wait behind the screen's ranks.
    calls: dict = {}
    evidence: dict = {}
    replays: dict = {}
    briefs: dict = {}
    try:
        dives = run_deep_dives(redive_cands + new_cands, on=on,
                               redive_room=split["redive_room"], tally=calls,
                               evidence=evidence, replays=replays, briefs=briefs)
    except Exception as exc:
        logger.warning("[discovery] deep dives failed (non-fatal): %s", exc)
        errors.append(f"deep_dives failed: {exc}")
        dives = []
    late, deferred = list(calls.get("late") or []), list(calls.get("deferred") or [])
    # FIX-033: dives whose report was of another company, not shelved.
    hygiene["other_company"] = dict(calls.get("other_company") or {})
    hygiene["redive"] = [s for s in hygiene["redive"] if s not in {*late, *deferred}]
    hygiene["redive_late"], hygiene["redive_deferred"] = late, deferred
    split = {**split, "made": calls.get("calls"), "redive_calls": calls.get("redive_calls")}
    # PR-017: every dive as issued, before the memo and the shelf change; the
    # first write seeds the record from them (core/discovery/dive_record.py).
    redive_symbols = {c.symbol for c in redive_cands}
    try:
        DiveRecord().append_run(dives, on=on, screen_date=screen.screen_date,
                                redives=redive_symbols)
    except Exception as exc:
        logger.warning("[discovery] dive record not written (non-fatal): %s", exc)
        errors.append(f"dive record failed: {exc}")
    # PR-044: what each dive of the `read` half read, before the bundles go.
    DiveRecord().append_reads(dives, evidence)
    try:
        bare = judge_bare(dives, evidence, on=on, redives=redive_symbols)
    except Exception as exc:
        logger.warning("[discovery] bare judge failed (non-fatal): %s", exc)
        bare = {"error": str(exc)}
    evidence.clear()
    try:
        shelf_store.record_dives(dives, on=on)
    except Exception as exc:
        logger.warning("[discovery] dive memo not written (non-fatal): %s", exc)
    # FIX-026: how each dive's sector key was named, every stock named.
    try:
        sectors = summarise_sectors(dives)
    except Exception as exc:
        logger.warning("[discovery] sector summary failed (non-fatal): %s", exc)
        errors.append(f"sector summary failed: {exc}")
        sectors = {}
    # PR-032: how many general-path dives had an industry lens, the default
    # or no label, and which industries lack one (the next lens to write).
    try:
        from services.data.context.lenses import coverage as lens_coverage
        lenses = lens_coverage(dives)
    except Exception as exc:
        logger.warning("[discovery] lens coverage failed (non-fatal): %s", exc)
        lenses = {}

    redived: dict = {"refreshed": [], "dropped": {}, "capped": []}
    shelf_ok = True
    try:
        new_dives = dives
        if redive_symbols:
            redived = shelf_store.apply_redives(
                [d for d in dives if d.symbol in redive_symbols], on=on)
            new_dives = [d for d in dives if d.symbol not in redive_symbols]
        shelf_summary = shelf_store.apply_deep_dives(new_dives, on=on)
        rotated = shelf_store.rotate_stale(on=on)
    except Exception as exc:
        logger.warning("[discovery] shelf update failed (non-fatal): %s", exc)
        errors.append(f"shelf failed: {exc}")
        shelf_summary, rotated = {"added": [], "displaced": [], "skipped": []}, []
        shelf_ok = False

    # SHADOW-1: the two shadow shelves beside the run's additions; nothing is
    # bought from them. Not when the shelf failed: its additions are unknown.
    shadow: dict = {"skipped": "the shelf update failed"}
    if shelf_ok:
        try:
            shadow = record_shadow_shelves(on=on, screen=screen, dives=dives,
                                           added=shelf_summary.get("added") or [],
                                           listing=listing)
        except Exception as exc:
            logger.warning("[discovery] shadow shelves not recorded (non-fatal): %s", exc)
            shadow = {"error": str(exc)}

    try:
        if shelf_summary.get("added"):
            from core.delivery.alerts import AlertEvent, emit_alerts_broadcast
            conviction = {d.symbol: d.conviction for d in dives}
            emit_alerts_broadcast(
                # "new discovery idea" read as a recommendation; a shelf add is
                # a research candidate that is paper-traded until you promote it.
                [AlertEvent(date=on.isoformat(), kind="shelf_add", symbol=sym,
                            message=f"added to the research shelf — tracking "
                                    f"only, not a buy (conviction "
                                    f"{conviction.get(sym, 0.0):.2f})", severity="info")
                 for sym in shelf_summary["added"]],
                title=f"Discovery shelf — {on}",
            )
    except Exception as exc:
        logger.warning("[discovery] shelf alert emit failed (non-fatal): %s", exc)

    try:
        paper = run_paper_reviews(on=on)
    except Exception as exc:
        logger.warning("[discovery] paper reviews failed (non-fatal): %s", exc)
        errors.append(f"paper failed: {exc}")
        paper = {"reviewed": [], "failed": [], "skipped": []}

    # PR-024: the challenge of each dive the shelf would take. The dives are
    # already recorded, shelved and paper-reviewed, so nothing here moves them.
    try:
        challenged = challenge_buys(dives, briefs, on=on)
    except Exception as exc:
        logger.warning("[discovery] challenge failed (non-fatal): %s", exc)
        challenged = {"error": str(exc)}
    briefs.clear()

    # PR-025: some analyses asked again, after everything the run does with the
    # first answers, so an error here costs only the measurement. A restart
    # during it would still lose this run's result line and job record, as one
    # during the paper reviews would; push_window keeps the time closed.
    try:
        second = measure_second_runs(dives, replays, on=on)
    except Exception as exc:
        logger.warning("[discovery] second runs failed (non-fatal): %s", exc)
        second = {"error": str(exc)}
    replays.clear()

    result = {
        "date": on.isoformat(),
        "sync": sync,
        "universe_size": screen.universe_size,
        "candidates": len(screen.candidates),
        "ipo_candidates": len(ipo_cands),
        "dark_signals": screen.dark_signals,
        # Checks dark for the whole run (a guard source that answered for no
        # symbol, no listing, the insider filings), not one symbol's
        # (`float_mcap:ACME`).
        "dark_checks": [c for c in screen.degraded_checks
                        if ":" not in c or c.split(":", 1)[0] not in (*GUARD_SOURCES,
                                                                       "price_basis")],
        # FIX-034: companies whose prices the view marked (`price_basis:<SYMBOL>`).
        "price_marks": len([c for c in screen.degraded_checks if c.startswith("price_basis:")]),
        "corporate_actions": {k: actions.get(k) for k in ("fresh", "rows", "from", "to")},
        "insider_trades": {k: insider.get(k) for k in (
            "list_tries", "listed", "read_now", "unread", "failed", "failures", "failure_examples",
            "complete")},
        "listing": listing_info,
        "hygiene": hygiene,
        "budget": split,
        "deep_dives": len(dives),
        "bare_judge": bare,
        "challenge": challenged,
        "second_run": second,
        "sectors": sectors,
        "lenses": lenses,
        "redived": redived,
        "shelf": shelf_summary,
        "shadow_shelves": shadow,
        "rotated_stale": rotated,
        "paper": paper,
        "errors": errors,
    }
    logger.info("[discovery] weekly cycle complete: %s", result)
    return result
