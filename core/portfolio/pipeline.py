"""
Compass Phase A — post-review portfolio pipeline (event-triggered).

Called by scheduler_api._review_task AFTER the daily reviews finish. Order is
load-bearing: corp-action sync runs FIRST so adj_avg_price is correct before
any advisor rule (spec §4.1 invariant). Every step is non-fatal per holding —
pipeline errors are telemetry, never training signal.
"""
from __future__ import annotations

import logging
import uuid
from datetime import date

from core.config import settings
from backend.shared.data.fetchers.symbol_resolver import resolve_identity
from core.intelligence.algorithms.indicators.fetcher import get_price_history
from core.intelligence.rl.nse_calendar import is_trading_day
from services.data.verdict_store import VerdictStore  # plane boundary (Atlas C2)
from backend.shared.pipeline import decision_gate as dg
from backend.shared.pipeline import versions
from core.portfolio.advisor import analysed_elsewhere, build_signals, data_gate_blocks, decide
from core.portfolio import exit_shadow, explain
from core.portfolio.corp_actions import positions_unread, sync_corp_actions
from core.portfolio.digest import build_digest, keep_day_record
from core.portfolio.entry_basis import EntryBands
from core.portfolio.identity_reconcile import holding_identity_issue, symbol_identity_issue
from core.portfolio.narrator import narrate
from core.portfolio import (
    books, deployment, guest_reads, loss_limit, parking, provenance, sizing)
from core.portfolio.plain_words import broken_phrase, case_broken_parts
from core.portfolio.pricing import PriceUnavailableError, session_close
from core.portfolio.store import PortfolioStore, active_user_ids
from services.data.fetchers.corporate_events import (
    load_events_calendar,
    refresh_events_calendar,
)
from services.data.fetchers.surveillance import float_mcap_read
from services.data.stores.log_store import calls_about

logger = logging.getLogger(__name__)


def _switch_eval_enabled() -> bool:
    from backend.shared.config.settings.loader import cfg
    return bool(cfg("advisor.switch_eval_enabled", fallback=True))


def _switch_eval_max_candidates() -> int:
    from backend.shared.config.settings.loader import cfg
    return int(cfg("advisor.switch_eval_max_candidates", fallback=5))


def capture_switch_evaluations(rec, signals, shelf_ideas, sector_weights,
                               held_symbols, candidate_closes, user_id, on,
                               blocked=None):
    """Evaluation rows for ONE holding against the shelf (design 2026-08-20).

    Runs for every holding on every review, not only when a SWITCH fires: the
    rule acts on ~4% of its calls, so grading only what it took never
    accumulates a sample.

    Pure — prices arrive via `candidate_closes`, nothing is fetched here. A
    candidate with no price is dropped rather than guessed: a fabricated entry
    price would silently corrupt every excess computed from it.

    `blocked` is the SA-003 destinations map `decide` was given (enforce mode
    only), so a row never says "taken" for a switch the gate refused.
    """
    if not _switch_eval_enabled():
        return []
    from backend.shared.schemas.portfolio import SwitchEvaluation
    from core.portfolio.advisor import evaluate_switch_candidates, switch_base
    _best, rows = evaluate_switch_candidates(
        signals, shelf_ideas, sector_weights, held_symbols,
        _switch_eval_max_candidates(), blocked=blocked)
    out = []
    for r in rows:
        close = candidate_closes.get(r["candidate"])
        if close is None:
            continue
        out.append(SwitchEvaluation(
            date=on.isoformat(), user_id=user_id,
            origin=signals.symbol, origin_close=signals.close,
            origin_sector=signals.sector, origin_confidence=signals.confidence,
            origin_score=switch_base(signals),
            origin_verdict=rec.verdict, candidate=r["candidate"],
            candidate_close=float(close),
            candidate_sector=r["candidate_sector"],
            candidate_conviction=r["candidate_conviction"],
            decision=r["decision"], reason=r["reason"],
            rationale_hash=rec.rationale_hash))
    return out


def advice_alert_fields(rec, shelf_index: dict, plain: dict | None = None) -> dict:
    """The structured parts of an escalation alert (see core/delivery/alerts).

    An EXIT/TRIM/SWITCH alert used to be one sentence, so a SWITCH arrived as
    "… (switch → NEWCO)" with nothing about why you were leaving or why there.
    Both halves already exist on the record and on the shelf; this assembles
    them. Pure — `shelf_index` is passed in, never loaded here.

    PR-007: with the stored plain words (`plain`, the sale's own or the
    holding row's) the alert uses them, the same text the screens show; its
    status is what was done, never a stop as a percentage.
    """
    from core.delivery.brief import _VERDICT_PLAIN
    from core.portfolio.advisor import explain_triggers

    if plain:
        return {
            "title": f"{_VERDICT_PLAIN.get(rec.verdict, rec.verdict)} — {rec.symbol}",
            "headline": plain["why"],
            "status": plain["did"],
            "next_step": plain["next"],
        }
    status = (f"Unrealised {rec.unrealised_pnl_pct:+.1f}% against a "
              f"{rec.stop_pct:.1f}% stop · confidence {rec.confidence:.2f}")
    next_step = ""
    if rec.switch_candidate:
        thesis = getattr(shelf_index.get(rec.switch_candidate), "thesis", "")
        next_step = (f"Replace with {rec.switch_candidate} — {thesis}" if thesis
                     else f"Replacement idea: {rec.switch_candidate}.")
    return {
        "title": f"{_VERDICT_PLAIN.get(rec.verdict, rec.verdict)} — {rec.symbol}",
        "headline": rec.narrative.strip() or explain_triggers(rec.triggers),
        "status": status,
        "next_step": next_step,
    }


def what_broke(rec, evidence) -> list[dict]:
    """FIX-097: which reasons broke the case, when that rule fired, so that the
    narration names them and no other. A failure costs only the words."""
    if evidence is None or "case_broken" not in rec.triggers:
        return []
    try:
        broken = case_broken_parts(evidence.model_dump(), rec.close)
        for part in broken:
            broken_phrase(part)             # one that cannot be worded is found here
        return broken
    except Exception as exc:
        logger.warning("[portfolio_pipeline] %s: what broke its case is not worded "
                       "(non-fatal): %s", rec.symbol, exc)
        return []


def gated_decide(signals, holding, risk_profile, *, shelf_ideas, sector_weights,
                 held_symbols, candidate_fresh, candidate_identity=None,
                 exit_rule="legacy", evidence=None):
    """
    SA-003: `decide` with the data gate, plus what the gate did. PR-009:
    `exit_rule` and `evidence` pass through to every `decide` call.

    Both decisions are computed — with the blocks and without — and the mode
    picks one: enforce keeps the gated one, record keeps the ungated one. When
    they differ, the kept record says so in `data_gate` (what was, or would
    have been, withheld, why, and from which forecast runs). A risk-reducing
    verdict (EXIT/TRIM/SWITCH sell) resting on a stale close or an unverified
    forecast is kept and annotated, never blocked.

    SA-008: a holding whose identity or price basis is not verified
    (`signals.identity_issue`) is held outright in the gated decision, and
    a destination whose identity is unresolved is blocked.

    Returns (record, blocked_candidates_passed_to_decide).
    """
    add_reasons, blocked = data_gate_blocks(signals, shelf_ideas, candidate_fresh,
                                            candidate_identity)
    identity = signals.identity_issue
    common = dict(shelf_ideas=shelf_ideas, sector_weights=sector_weights,
                  held_symbols=held_symbols, exit_rule=exit_rule, evidence=evidence)
    ungated = decide(signals, holding, risk_profile, **common)
    if not add_reasons and not blocked and not identity:
        return ungated, None
    gated = decide(signals, holding, risk_profile, add_blocks=add_reasons,
                   blocked_candidates=blocked, identity_hold=identity or None, **common)
    enforced = dg.enforcing()
    rec = gated if enforced else ungated
    info = {
        "mode": dg.gate_mode(), "enforced": False, "blocked": None,
        "reasons": [], "source_run_ids": list(signals.forecast_run_ids),
        "price_bar_date": signals.price_bar_date or None,
    }
    if identity:
        info["identity"] = identity
    if (gated.verdict, gated.switch_candidate) != (ungated.verdict, ungated.switch_candidate):
        blocked_action = ungated.verdict
        reasons = list(add_reasons)
        if identity:
            reasons = [f"identity: {identity}"]
        elif ungated.verdict == "SWITCH":
            blocked_action = f"SWITCH buy leg {ungated.switch_candidate}"
            reasons = [f"{ungated.switch_candidate}: {blocked.get(ungated.switch_candidate, '?')}"]
        info.update(enforced=enforced, blocked=blocked_action, reasons=reasons,
                    gated_verdict=gated.verdict, ungated_verdict=ungated.verdict)
        rec.data_gate = info
    elif identity:
        info.update(reasons=[f"identity: {identity}"],
                    note="no action rests on this price until the holding is reconciled")
        rec.data_gate = info
    elif rec.verdict in ("EXIT", "TRIM", "SWITCH") and add_reasons:
        info.update(reasons=add_reasons,
                    note="risk reduction is never blocked; it rests on the data named here")
        rec.data_gate = info
    return rec, (blocked if enforced else None)


def _say_what_it_rests_on(rec, holding, signals, evidence, on: date, reads) -> None:
    """DATA-4: the advice row's own id, the analyses it read, what was running
    and when. Set once `rec` is decided and just before it is written: nothing
    here can change a verdict, and a failure costs only these fields."""
    try:
        rec.advice_id, rec.made_at = uuid.uuid4().hex, versions.now_iso()
        rec.versions = versions.current(holding.sector)
        rec.source_run_ids = provenance.advice_runs(
            holding.symbol, on, signals.forecast_run_ids,
            getattr(evidence, "research_run_at", ""),
            reads.records if reads else None, reads.latest_before if reads else None)
    except Exception as exc:
        logger.warning("[portfolio_pipeline] %s: what the advice rests on is not all kept "
                       "(non-fatal): %s", holding.symbol, exc)


def run_post_review_pipeline(review_date: date, guests: bool = False) -> dict:
    """Corporate actions, advice, trades, value point, digest and alerts for
    each book, the main one first. FRESH-1: guest books are left out, and
    `guests=True` runs them alone (their own job, after the main book's), each
    stock's reviews, analyses and events read through guest_reads.py."""
    if not settings.ADVISOR_ENABLED:
        return {"status": "disabled"}
    if not is_trading_day(review_date):
        logger.info("[portfolio_pipeline] %s is not a trading day — skipping", review_date)
        return {"status": "not_trading_day"}

    users = active_user_ids()          # Atlas C3: users-table when enabled, dir-scan when not
    users = books.guests_of(users) if guests else books.without_guests(users)
    total_advice, escalations = 0, []
    # SA-036 step D: what the run left undone, which each step below catches
    # and logs. The daily review's record reads `partial` from these
    # (review_outcomes.pipeline_shortfall). Counts only: no user id.
    holdings_due = 0                   # holdings the run was due to advise
    not_advised: list[dict] = []       # one {"symbol", "why"} per holding not advised
    steps_failed = {"autopilot": 0, "value_point": 0}   # users whose step raised
    actions_unread: list[dict] = []    # FIX-075: one {"symbol", "why"} per position left alone
    # PR-009: which exit rule acts, and whether both are recorded.
    exit_mode = exit_shadow.exit_rule_mode()
    exit_rule = exit_shadow.acting_rule(exit_mode)
    # SA-049: NSE's surveillance report, read at most once a run and before
    # any user's lock; every buy that opens a position is checked against it.
    report_held: list = []

    def surveillance():
        if not report_held:
            from core.portfolio import autopilot
            report_held.append(autopilot.surveillance_report(review_date))
        return report_held[0]

    # FIX-084: each buy candidate's price line in the review session's rupees,
    # from NSE's list for the whole market, read at most once a run and before
    # any user's lock (again only for a portfolio whose idea was dived earlier).
    bands = EntryBands(review_date)

    # FIX-041: each held symbol's free-float market cap, read once a run (a
    # symbol two users hold is read once), sets its stop's bucket in the
    # advice and in the case upkeep; unread is the mid bucket, with the reason.
    mcaps: dict[str, tuple[float | None, str]] = {}

    def mcap_of(symbol: str) -> tuple[float | None, str]:
        key = symbol.strip().upper()
        if key not in mcaps:
            mcaps[key] = float_mcap_read(symbol)
        return mcaps[key]

    reads = guest_reads.GuestReads() if guests else None      # FRESH-1
    together_prices = None            # PR-027: read once, for every portfolio
    for user_id in users:
        store = PortfolioStore(user_id=user_id)
        # Step 1 — corp-action sync BEFORE any advisor rule (invariant).
        # PR-009: what NSE listed per symbol, for the invalidation level's basis.
        # FIX-075: a position whose list nobody could read is left alone today.
        corp_records: dict = {}
        synced, sync_failure = None, ""
        try:
            synced = sync_corp_actions(store, review_date)
            if isinstance(synced, dict) and isinstance(synced.get("records"), dict):
                corp_records = synced["records"]
        except Exception as exc:
            sync_failure = f"the corporate-action sync failed ({type(exc).__name__})"
            logger.warning("[portfolio_pipeline] corp-action sync failed for %s, no position "
                           "is traded: %s", user_id, exc)
        # FIX-038: the trailing stop's peak starts after any change of basis NSE lists.
        corp_by_symbol = {str(k).strip().upper(): v for k, v in corp_records.items()}
        portfolio = store.load()
        unread = positions_unread(portfolio, synced, sync_failure)
        actions_unread += [{"symbol": s, "why": why} for s, why in unread.items()]
        # SA-049: a portfolio that deploys idle cash runs with no holdings too,
        # and (FLOOR-1) so does one that parks it in the index or holds units.
        deploying = deployment.active(portfolio)
        if not portfolio.holdings and not deploying and not parking.involved(portfolio):
            continue
        holdings_due += len(portfolio.holdings)

        # Phase C context for SWITCH: the ideas this portfolio may buy + sector
        # weights. PR-004: shelf ideas whose deep dive is fresh, plus the
        # user's own watchlist BUYs (core/discovery/candidates.py).
        shelf_ideas: list = []
        not_offered_kinds: dict[str, str] = {}      # PR-019: why a shelf idea was left off
        not_offered_why: dict[str, str] = {}
        all_ideas: list = []          # PR-009: any status, for a holding's invalidation level
        try:
            from core.discovery.shelf import (
                ShelfStore, with_history_identity, with_model_verdicts)
            all_ideas = list(ShelfStore().load().ideas)
            # FIX-033: an idea shelved before it kept the symbol its analysis
            # was of is read with the one its score history shows (fails
            # open per idea: an unread history leaves it as loaded).
            # PR-047: and with the verdict its own model wrote, from the
            # verdict-shadow log (fails closed: one that cannot be told is
            # not bought).
            shelf_ideas = with_model_verdicts(
                with_history_identity([i for i in all_ideas if i.status == "active"]))
        except Exception as exc:
            logger.debug("[portfolio_pipeline] shelf unavailable (non-fatal): %s", exc)
        # FIX-033: the holdings bought on another symbol's analysis, EXITed
        # below. An unread ledger names none this run; the next one reads it.
        misfiled: dict[str, str] = {}
        try:
            misfiled = analysed_elsewhere(store.load_transactions(limit=2000))
        except Exception as exc:
            logger.warning("[portfolio_pipeline] ledger unread for %s, no holding checked "
                           "for another company's analysis (non-fatal): %s", user_id, exc)
        try:
            from core.discovery.candidates import buy_candidates
            from core.discovery.shelf import ledger_sales
            # FIX-029: this portfolio's exits decide what may be bought back.
            shelf_ideas, not_offered = buy_candidates(
                portfolio, review_date, shelf_ideas,
                sales=ledger_sales(store.load_transactions(limit=2000)),
                kinds=not_offered_kinds)
            not_offered_why = dict(not_offered)
            if not_offered:
                logger.info("[portfolio_pipeline] %s: %d buy candidate(s), %d not offered: %s",
                            user_id, len(shelf_ideas), len(not_offered),
                            dict(list(not_offered.items())[:5]))
        except Exception as exc:
            logger.warning("[portfolio_pipeline] buy candidates unavailable for %s, none "
                           "offered (non-fatal): %s", user_id, exc)
            shelf_ideas = []
        # SA-050: every holding's close first, so each weight is a share of
        # total equity at the review's marks (a holding without one at cost).
        quotes: dict[str, tuple] = {}
        for holding in portfolio.holdings:
            try:
                quotes[holding.symbol] = session_close(holding.symbol, review_date)
            except Exception as exc:
                logger.warning("[portfolio_pipeline] no close for %s/%s, not advised "
                               "(non-fatal): %s", user_id, holding.symbol, exc)
                not_advised.append({"symbol": holding.symbol,
                                    "why": f"no close {type(exc).__name__}"})
        marks = {sym: quote.close for sym, (quote, _session) in quotes.items()}
        sector_weights = dict(sizing.weights(portfolio, marks).sector_pct)

        # Switch-validation capture (design 2026-08-20). ONE price per
        # candidate per run: candidates repeat across holdings, so this must
        # stay outside the holding loop or it becomes N_holdings fetches each.
        candidate_closes: dict[str, float] = {}
        candidate_fresh: dict[str, bool] = {}      # SA-003: bar is the session
        candidate_quotes: dict[str, tuple] = {}    # SA-049: deployment prices, pre-lock
        # SA-008: shelf symbols whose identity is not resolved (registry only,
        # no network), whether or not switch evaluation fetches their prices.
        candidate_identity = {i.symbol: why for i in shelf_ideas
                              if (why := symbol_identity_issue(i.symbol, review_date))}
        switch_evals: list = []
        if _switch_eval_enabled() or deploying:
            for idea in shelf_ideas:
                try:
                    quote, session = session_close(idea.symbol, review_date)
                    candidate_quotes[idea.symbol] = (quote, session)
                    candidate_closes[idea.symbol] = quote.close
                    candidate_fresh[idea.symbol] = quote.fresh_for(session)
                except Exception as exc:
                    logger.debug("[portfolio_pipeline] no close for candidate %s "
                                 "(non-fatal): %s", idea.symbol, exc)

        # Step 2 — refresh forward events for held symbols (degraded-mode safe).
        symbols = [h.symbol for h in portfolio.holdings]
        try:
            calendar = refresh_events_calendar(symbols)
        except Exception as exc:
            logger.warning("[portfolio_pipeline] events refresh failed (using stale): %s", exc)
            calendar = load_events_calendar()

        # Step 3 — advise each holding.
        advice, closes = [], {}
        # PR-005: advisor.case_write off is the rollback: the evidence rule
        # reads the shelf idea's level again and no case version is written;
        # the stored cases stay as history.
        from core.portfolio.cases import CaseStore
        case_store = (CaseStore(user_id, str(store._dir.parent))
                      if settings.ADVISOR_CASE_WRITE else None)
        evidence_reader = (exit_shadow.EvidenceReader(
            all_ideas, corp_actions=corp_records, cases=case_store, event_store=reads,
            score_records=reads.records if reads else None, actions_unread=unread)
            if exit_mode != "legacy" else None)
        shadow_rows: list = []
        # PR-007: what the run knew of each holding before it traded, for the
        # plain words. Nothing below reads it back into a decision.
        contexts: dict[str, explain.Context] = {}
        shelf_index = {i.symbol: i for i in shelf_ideas}
        buy_legs: dict[str, bool] = {}

        def switch_lands(destination: str) -> bool:
            """FIX-016: would a SWITCH's buy of `destination` land? Asked when
            the shadow row is written, before the autopilot runs; a refused
            buy leaves the money in cash, and the row's benchmark says so. A
            fetch that fails in any way is a refused buy, as in the executor."""
            if destination not in buy_legs:
                try:
                    quote, session = session_close(destination, review_date)
                    issue = symbol_identity_issue(destination, session)
                except PriceUnavailableError:
                    quote, session, issue = None, review_date, ""
                except Exception as exc:
                    logger.warning("[portfolio_pipeline] %s: switch destination %s unread, "
                                   "its buy counted as refused: %s", user_id, destination, exc)
                    quote, session, issue = None, review_date, ""
                bands.read(shelf_ideas)
                buy_legs[destination] = exit_shadow.switch_buy_lands(
                    quote, session, shelf_index.get(destination), identity_issue=issue,
                    enforcing=dg.enforcing(),
                    surveillance_issue=sizing.surveillance_issue(destination, surveillance()),
                    regime_issue=deployment.switch_closed(review_date), bands=bands)
            return buy_legs[destination]
        for holding in portfolio.holdings:
            if holding.symbol not in quotes:
                continue
            try:
                quote, session = quotes[holding.symbol]
                close = quote.close
                closes[holding.symbol] = close
                ohlcv = None
                try:
                    ohlcv = get_price_history(holding.symbol, years=1)
                except Exception as exc:
                    logger.warning("[portfolio_pipeline] OHLCV fetch failed for %s, its stop "
                                   "is the floor and the trailing stop is off: %s",
                                   holding.symbol, exc)
                pred_store = (reads.verdicts(holding) if reads else
                              VerdictStore(holding.symbol, sector=holding.sector))
                float_cr, mcap_gap = mcap_of(holding.symbol)
                signals = build_signals(
                    holding, portfolio, review_date, pred_store, calendar, close,
                    ohlcv_df=ohlcv, marks=marks,
                    corp_record=corp_by_symbol.get(holding.symbol.strip().upper()),
                    float_mcap_cr=float_cr, mcap_gap=mcap_gap,
                )
                # SA-003: the price freshness the gate needs.
                signals.price_fresh = quote.fresh_for(session)
                signals.price_bar_date = quote.bar_date.isoformat() if quote.bar_date else ""
                # SA-008: is this close the holding's own price basis?
                signals.identity_issue = holding_identity_issue(holding, review_date)
                signals.bought_on_other = misfiled.get(holding.symbol, "")
                # FIX-075: does the stored quantity and cost belong to this close?
                signals.actions_unread = unread.get(holding.symbol.strip().upper(), "")
                # FIX-055: a top-up needs the latest analysis's BUY. If the
                # check cannot even load, the signals' default holds the
                # top-up and the holding's sale rules still run.
                try:
                    from core.discovery.candidates import top_up_wait
                    signals.top_up_wait = (
                        top_up_wait(holding.symbol, review_date, reads.latest_before)
                        if reads else top_up_wait(holding.symbol, review_date))
                except Exception as exc:
                    logger.warning("[portfolio_pipeline] top-up check failed for %s, no "
                                   "top-up (non-fatal): %s", holding.symbol, exc)
                # FIX-074: the holding's own score, which a SWITCH compares.
                signals.analysis_score, no_score = exit_shadow.holding_score(
                    holding.symbol, review_date, reads.records if reads else None)
                if no_score:
                    logger.info("[portfolio_pipeline] %s: no score of its own for a "
                                "switch: %s", holding.symbol, no_score)
                evidence = None
                if evidence_reader is not None:
                    try:
                        evidence = evidence_reader.read(holding, review_date)
                    except Exception as exc:
                        logger.warning("[portfolio_pipeline] exit evidence failed for %s "
                                       "(non-fatal): %s", holding.symbol, exc)
                decide_inputs = dict(
                    shelf_ideas=shelf_ideas, sector_weights=sector_weights,
                    held_symbols={h.symbol for h in portfolio.holdings},
                    candidate_fresh=candidate_fresh,
                    candidate_identity=candidate_identity)
                rec, gate_blocked = gated_decide(
                    signals, holding, portfolio.risk_profile,
                    exit_rule=exit_rule, evidence=evidence, **decide_inputs)
                # PR-009: the other rule's verdict, recorded and never acted on.
                if evidence_reader is not None:
                    try:
                        other_rule = "legacy" if exit_rule == "evidence" else "evidence"
                        other, _ = gated_decide(
                            signals, holding, portfolio.risk_profile,
                            exit_rule=other_rule, evidence=evidence, **decide_inputs)
                        legacy, by_evidence = ((other, rec) if exit_rule == "evidence"
                                               else (rec, other))
                        shadow_rows.append(exit_shadow.shadow_row(
                            on=review_date, user_id=user_id, mode=exit_mode, close=close,
                            legacy=legacy, evidence_rec=by_evidence, evidence=evidence,
                            buy_date=holding.buy_date, price_bar_date=signals.price_bar_date,
                            deploys_cash=deploying, switch_lands=switch_lands))
                    except Exception as exc:
                        logger.warning("[portfolio_pipeline] exit shadow failed for %s "
                                       "(non-fatal): %s", holding.symbol, exc)
                rec.user_id = user_id
                rec.date = review_date.isoformat()
                # SA-008: the advice keeps the instrument its close priced.
                rec.instrument = resolve_identity(holding.symbol, review_date).stamp()
                signals.broken = what_broke(rec, evidence)
                with calls_about(holding.symbol):          # DATA-4
                    rec.narrative = narrate(rec, signals)
                rec.close_source = quote.source   # FIX-037: "yfinance" = NSE unchecked
                _say_what_it_rests_on(rec, holding, signals, evidence, review_date, reads)
                store.append_advice(rec)
                advice.append(rec)
                try:
                    switch_evals.extend(capture_switch_evaluations(
                        rec, signals, shelf_ideas, sector_weights,
                        {h.symbol for h in portfolio.holdings},
                        candidate_closes, user_id, review_date,
                        blocked=gate_blocked))
                except Exception as exc:
                    logger.warning("[portfolio_pipeline] switch capture failed "
                                   "for %s (non-fatal): %s", holding.symbol, exc)
                try:                      # PR-007: last, so it can cost only words
                    contexts[holding.symbol] = explain.Context(
                        holding=holding.model_copy(deep=True), rec=rec, signals=signals,
                        evidence=evidence.model_dump() if evidence is not None else None,
                        actions=corp_by_symbol.get(holding.symbol.strip().upper()))
                except Exception as exc:
                    logger.warning("[portfolio_pipeline] no context for %s's plain words "
                                   "(non-fatal): %s", holding.symbol, exc)
            except Exception as exc:
                logger.warning(
                    "[portfolio_pipeline] advisor failed for %s/%s (non-fatal): %s",
                    user_id, holding.symbol, exc,
                )
                not_advised.append({"symbol": holding.symbol,
                                    "why": f"advisor {type(exc).__name__}"})
        try:
            store.append_switch_evaluations(switch_evals)
        except Exception as exc:
            logger.warning("[portfolio_pipeline] switch-eval write failed "
                           "(non-fatal): %s", exc)
        if shadow_rows:
            try:
                written = store.append_exit_shadow_once(shadow_rows)
                logger.info("[portfolio_pipeline] exit rule %s for %s: %d holding(s), "
                            "%d disagreement(s), %s new row(s)", exit_mode, user_id,
                            len(shadow_rows), sum(r.disagree for r in shadow_rows), written)
            except Exception as exc:
                logger.warning("[portfolio_pipeline] exit-shadow write failed "
                               "(non-fatal): %s", exc)
        total_advice += len(advice)
        escalations.extend(a.symbol for a in advice if a.verdict in ("TRIM", "EXIT", "SWITCH"))

        # Step 3.5 — Compass Autopilot: execute verdicts, then snapshot equity.
        txns = []
        run_report: dict = {}
        try:
            from core.portfolio import autopilot
            shelf_sectors = {i.symbol: i.sector for i in shelf_ideas
                             if getattr(i, "sector", "")}
            if deploying or parking.involved(portfolio) or any(
                    a.verdict in ("SWITCH", "ADD") for a in advice):
                surveillance()                    # SA-049: read before the lock
            if deploying or any(a.verdict == "SWITCH" for a in advice):
                bands.read(shelf_ideas)           # FIX-084: so is this
            txns = autopilot.execute_advice(
                store, portfolio, advice, closes, review_date,
                sector_lookup=shelf_sectors,
                shelf_index=shelf_index,
                candidate_quotes=candidate_quotes,
                surveillance=surveillance,
                report=run_report,
                cases={"ideas": [*all_ideas, *shelf_index.values()]},
                actions_unread=unread,
                bands=bands)
            if txns:
                portfolio = store.load()          # digest sees post-trade state
                logger.info("[portfolio_pipeline] autopilot executed %d trade(s) for %s",
                            len(txns), user_id)
        except Exception as exc:
            logger.warning("[portfolio_pipeline] autopilot failed for %s (non-fatal): %s",
                           user_id, exc)
            steps_failed["autopilot"] += 1
        # PR-005: a case whose invalidation price waits on a read that failed
        # at the buy is worked again from today's sync; then the company
        # events published since each case was written challenge the pillars
        # they contradict (a record, never a sale). Neither runs when case
        # writing is off.
        if case_store is not None:
            try:
                from core.events.store import EventStore
                from core.portfolio.cases import retry_invalidation, review_pillars
                events = reads or EventStore()
                records = {str(k).strip().upper(): v for k, v in corp_records.items()}
                current = store.load()
                for holding in current.holdings:
                    try:
                        retry_invalidation(case_store, holding,
                                           records.get(holding.symbol.strip().upper()),
                                           review_date, risk_profile=current.risk_profile,
                                           mcap=mcap_of)
                    except Exception as exc:
                        logger.warning("[portfolio_pipeline] invalidation retry failed for "
                                       "%s/%s (non-fatal): %s", user_id, holding.symbol, exc)
                    try:
                        review_pillars(case_store, holding, events.load(holding.symbol),
                                       review_date)
                    except Exception as exc:
                        logger.warning("[portfolio_pipeline] pillar review failed for %s/%s "
                                       "(non-fatal): %s", user_id, holding.symbol, exc)
            except Exception as exc:
                logger.warning("[portfolio_pipeline] case upkeep skipped for %s "
                               "(non-fatal): %s", user_id, exc)
        # SA-051 R1: a holding added while this run was under way has no close
        # in `closes`. Fetch one now, outside the lock, so the point marks it at
        # its close as results.capital_flows values it; one still without a
        # close is marked at cost and named in the point's at_cost.
        try:
            # FLOOR-1: the units parked in the index too.
            for holding in parking.positions(store.load()):
                if holding.symbol not in closes:
                    try:
                        closes[holding.symbol] = session_close(holding.symbol,
                                                               review_date)[0].close
                    except Exception as exc:
                        logger.warning("[portfolio_pipeline] no close for %s/%s, valued "
                                       "at cost (non-fatal): %s", user_id, holding.symbol, exc)
        except Exception as exc:
            logger.warning("[portfolio_pipeline] arrival closes failed for %s (non-fatal): %s",
                           user_id, exc)
        point = book = None
        try:
            from core.portfolio import autopilot
            # Under the user's lock, as every add is: the point then holds a
            # manual add whole or not at all, and its recorded_at says which.
            with store.locked():
                book = store.load()                  # FIX-088: the digest's total too
                point = autopilot.record_value_point(store, book, closes, review_date)
        except Exception as exc:
            logger.warning("[portfolio_pipeline] value point failed for %s (non-fatal): %s",
                           user_id, exc)
            steps_failed["value_point"] += 1
        # PR-028: how far the book is below its peak. The run read it before its
        # trades; a book the autopilot did not run for is read from its new point.
        loss = run_report.get("loss_limit")
        if loss is None and point:
            try:
                loss = loss_limit.at_point(store, point, closes, deployment.breadth(user_id))
            except Exception as exc:
                logger.warning("[portfolio_pipeline] the book's fall was not read for %s "
                               "(non-fatal): %s", user_id, exc)
        # FLOOR-2: the active-share rule's shadow row, after the day's trades
        # and point; it trades nothing.
        try:
            from core.portfolio import active_share
            active_share.write_day(store, store.load(), closes, review_date)
        except Exception as exc:
            logger.warning("[portfolio_pipeline] active-share shadow failed for %s "
                           "(non-fatal): %s", user_id, exc)

        # PR-027: how the holdings move together, and which buy candidates would
        # raise a group above the line. Recorded after the trades; it trades nothing.
        try:
            from core.portfolio import together
            together_prices = together_prices or together.Reader(review_date)
            together.write_day(store, store.load(), dict(closes), review_date,
                               reader=together_prices, ideas=shelf_index.values())
        except Exception as exc:
            logger.warning("[portfolio_pipeline] holdings-together record failed for %s "
                           "(non-fatal): %s", user_id, exc)

        # Step 3.6 — ledger ⇄ portfolio reconciliation (AUD-006, detect+alert).
        try:
            from core.portfolio.reconcile import reconcile
            rec_result = reconcile(store)
            if rec_result["status"] == "drift":
                logger.error("[portfolio_pipeline] reconciliation drift for %s: %s",
                             user_id, rec_result["issues"])
        except Exception as exc:
            logger.warning("[portfolio_pipeline] reconcile failed for %s (non-fatal): %s",
                           user_id, exc)

        # Step 4 — digest.
        digest = None
        try:
            digest = build_digest(user_id, review_date, advice, portfolio,
                                  closes, transactions=txns,
                                  deployment=deployment.with_not_offered(
                                      run_report.get("deployment"), not_offered_kinds,
                                      not_offered_why),
                                  parking=run_report.get("parking"), loss_limit=loss,
                                  top_ups_skipped=run_report.get("top_ups_skipped"),
                                  not_reviewed=run_report.get("not_reviewed"), book=book)
            if not txns and not run_report:      # FIX-025 L2: a same-day re-run
                keep_day_record(digest, store.load_digest(review_date.isoformat()))
            if settings.ADVISOR_PLAIN_REASONS:
                explain.plain_rows(digest, contexts, portfolio, exit_rule)
            store.save_digest(digest)
        except Exception as exc:
            logger.warning("[portfolio_pipeline] digest failed for %s: %s", user_id, exc)

        # Step 4.5 — PR-007: the plain words of the run's trades and buying,
        # drafted once, stored beside the audit text, before delivery so the
        # alerts say what the screens do. A failure costs only the words.
        drafted: dict = {}
        if settings.ADVISOR_PLAIN_REASONS:
            try:
                drafted = explain.explain_run(
                    user_id, review_date, base_dir=str(store._dir.parent), txns=txns,
                    contexts=contexts, digest=digest,
                    ledger=store.load_transactions(limit=2000),
                    ideas=[*all_ideas, *shelf_index.values()], case_store=case_store,
                    exit_rule=exit_rule)
                if digest and explain.use_trade_words(digest, drafted):
                    store.save_digest(digest)
            except Exception as exc:
                logger.warning("[portfolio_pipeline] plain reasons failed for %s "
                               "(non-fatal): %s", user_id, exc)

        # Step 5 — Phase C M4: escalation alerts + digest delivery. Non-fatal.
        try:
            from core.delivery.alerts import AlertEvent, emit_alerts
            from core.delivery.channels import deliver
            shelf_index = {i.symbol: i for i in (shelf_ideas or [])}
            # PR-007: a sale's own stored words, else the holding row's.
            plain_of = {row["symbol"]: row.get("plain")
                        for row in (digest or {}).get("holdings", [])}
            plain_of.update({r["symbol"]: r["parts"] for r in drafted.values()
                             if r.get("side") == "SELL"})
            events = [
                AlertEvent(
                    date=review_date.isoformat(),
                    kind=f"advisor_{a.verdict.lower()}",
                    symbol=a.symbol,
                    advice_ref=f"{review_date.isoformat()}|{a.symbol}|{a.rationale_hash}",
                    message=((plain_of.get(a.symbol) or {}).get("why") or a.narrative
                             or a.verdict)
                    + (f" (switch → {a.switch_candidate})" if a.switch_candidate else ""),
                    severity="critical" if a.verdict in ("EXIT", "SWITCH") else "warning",
                    **advice_alert_fields(a, shelf_index, plain_of.get(a.symbol)),
                )
                for a in advice if a.verdict in ("TRIM", "EXIT", "SWITCH")
            ]
            n_esc = len(events)
            events.extend(
                AlertEvent(
                    date=review_date.isoformat(),
                    kind="autopilot_trade",
                    symbol=t.symbol,
                    # FLOOR-1: an index trade says what it is, and never warns.
                    message=("Parked in the index: " if parking.is_parking(t) else "")
                            + f"{t.side} {int(t.qty)} {t.symbol} @ ₹{t.price:,.2f}"
                            + (f" (realized ₹{t.realized_pnl:,.2f} before costs)"
                               if t.side == "SELL" else "")
                            # SA-048: the trade's own charges, taken from cash
                            + (f"; costs ₹{t.costs.total:,.2f}" if t.costs else ""),
                    severity=("warning" if t.side == "SELL" and not parking.is_parking(t)
                              else "info"),
                )
                for t in txns
            )
            # SWITCH sold but the buy leg didn't land (a crisis or no market
            # regime, unpriceable candidate, above its entry band, a cap, or
            # dedupe) — the user gets a SELL alert and otherwise silence, which
            # reads as a position vanishing into cash with no explanation
            # (spec §4). SA-050: the SELL's note carries the executor's reason;
            # the alert repeats it. A buy leg is
            # matched to its own SELL by the advice they share, so a second
            # switch into the same stock, or an idle-cash buy of it, never
            # stands in for a skipped leg (SA-050 review R2).
            from core.portfolio.autopilot import switch_skip_reason
            for a in advice:
                if a.verdict != "SWITCH" or not a.switch_candidate.strip():
                    continue
                candidate = a.switch_candidate.strip().upper()
                sell = next((t for t in txns if t.side == "SELL" and t.symbol == a.symbol),
                            None)
                bought = sell is not None and any(
                    t.side == "BUY" and t.symbol == candidate and t.advice_ref == sell.advice_ref
                    for t in txns)
                if sell is not None and not bought:
                    why = switch_skip_reason(sell.note)
                    events.append(AlertEvent(
                        date=review_date.isoformat(),
                        kind="switch_buy_skipped",
                        symbol=candidate,
                        message=(f"SWITCH {a.symbol}→{candidate}: sold but the buy leg "
                                 f"was skipped: {why}" if why else
                                 f"SWITCH {a.symbol}→{candidate}: sold but buy leg "
                                 "skipped (unpriceable, no close dated the session, "
                                 "or budget) — proceeds remain in cash"),
                        severity="warning",
                    ))
            if events:
                emit_alerts(events, user_id=user_id,
                            title=f"Advisor escalations — {review_date}")
            deliver(
                f"EOD digest — {review_date}",
                f"{len(advice)} holdings reviewed; {n_esc} escalation(s)"
                + (f"; {len(txns)} trade(s) executed" if txns else "")
                + ". Open the app or ask the chat for 'brief' for details.",
                url="/#/inbox/digest",
                user_id=user_id,
                kind="digest",
            )
        except Exception as exc:
            logger.warning("[portfolio_pipeline] delivery failed (non-fatal): %s", exc)

    logger.log(
        logging.WARNING if (not_advised or actions_unread or any(steps_failed.values()))
        else logging.INFO,
        "[portfolio_pipeline] complete — users=%d advice=%d of %d holdings, not advised %d, "
        "corporate actions unread for %d, "
        "autopilot failed for %d user(s), value point for %d; escalations=%s",
        len(users), total_advice, holdings_due, len(not_advised), len(actions_unread),
        steps_failed["autopilot"], steps_failed["value_point"], escalations,
    )
    return {
        "status": "completed",
        "users": len(users),
        "advice": total_advice,
        "escalations": escalations,
        "holdings": holdings_due,
        "not_advised": not_advised,
        "actions_unread": actions_unread,
        "steps_failed": steps_failed,
    }
