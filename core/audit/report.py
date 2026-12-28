"""Report assembly — metrics into one verdict word and one shared payload.

The verdict vocabulary deliberately mirrors the Learning Evidence report's, so
two auditors never use the same word for different things.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from backend.shared.config.settings.loader import cfg
from core.audit.metrics import (
    Rate, calibration_spread, coin_flip_p, conviction_calibration, hit_rate,
    mean_excess, per_trigger_precision,
)
from backend.shared.schemas.audit import IDEA_LANES
from core.audit.idea_lanes import bare_calls, idea_horizons, screen_calls
from core.audit.ideas import (
    call_coverage, challenge_table, challenge_text, conviction_table, dive_coverage,
    horizon_text, idea_block, second_search_table, second_search_text, table_text)

logger = logging.getLogger(__name__)

VERDICTS = ("INSUFFICIENT_DATA", "BELOW_COIN_FLIP", "UNPROVEN", "BEATS_BENCHMARK")

# Two-sided significance level for the coin-flip call — matches
# learning_evidence.SIGNIFICANCE_LEVEL so the two reports agree.
SIGNIFICANCE_LEVEL = 0.10

_HORIZONS = (10, 30, 60)


def _rate_dict(r: Rate) -> dict:
    return {"n": r.n, "value": r.value, "lo": r.lo, "hi": r.hi}


def _cfg_int(key: str, default: int) -> int:
    """Indirection so tests patch one function, not the loader."""
    try:
        return int(cfg(key, fallback=default))
    except Exception as exc:   # FIX-068: the default stands, as before
        logger.warning("[audit] config %s unreadable, using the default (%s)",
                       key, type(exc).__name__)
        return default


def _switch_block(rows: list, horizon: int, min_n: int,
                  decision: str | None = None) -> dict:
    """One switch block. `decision` filters to taken-only when given.

    Every claim here rests on the STRIDED subsample: daily capture of one pair
    yields many rows and almost no extra information, so raw `n` is reported
    for transparency and never used as the basis of a verdict.
    """
    from core.audit.metrics import mean_edge, stride_subsample

    lane = [r for r in rows if r.lane == "switch"
            and (decision is None
                 or (r.triggers and r.triggers[0] == decision))]
    strided = stride_subsample(lane, horizon)
    rate = hit_rate(strided, horizon=horizon)
    p = coin_flip_p(strided, horizon=horizon)
    edge = mean_edge(strided, horizon=horizon)
    return {
        "n": len([r for r in lane if r.horizon_td == horizon]),
        "n_effective": rate.n,
        "horizon_td": horizon,
        "hit_rate": _rate_dict(rate),
        "mean_edge_pct": edge,
        "coin_flip_p": p,
        # Switch-lane rows ONLY: per_trigger_precision filters on
        # `correct is not None` and nothing else, so passing the whole store
        # would blend advisor trigger codes with switch reason codes.
        "per_reason": {t: _rate_dict(r) for t, r
                       in per_trigger_precision(strided, horizon=horizon).items()},
        "verdict": classify(rate, p, edge, min_n),
        # The rule, not the advice delivered — see the design's section 7.
        "measures": ("the decision rule over every pair it evaluated, "
                     "not the advice the user was shown"),
    }


def classify(
    rate: Rate, p_value: float | None, mean_excess_pct: float | None, min_n: int,
) -> str:
    """The single word. Conservative by construction: anything unclear is
    UNPROVEN, and anything thin is INSUFFICIENT_DATA."""
    if rate.n < min_n or rate.value is None or p_value is None:
        return "INSUFFICIENT_DATA"
    if p_value <= SIGNIFICANCE_LEVEL and rate.value < 0.5:
        return "BELOW_COIN_FLIP"
    if p_value <= SIGNIFICANCE_LEVEL and rate.value > 0.5 \
            and (mean_excess_pct or 0.0) > 0.0:
        return "BEATS_BENCHMARK"
    return "UNPROVEN"


def _ideas(everything: list) -> dict:
    """The idea lanes' block, with how many recorded dives reached each
    horizon and are not graded (PR-017), and the same for the screen's
    candidates and the bare model's answers (`lane_coverage`, FIX-049). A
    record that cannot be read leaves its coverage out, never the block."""
    from datetime import date
    rows = [r for r in everything if r.lane in IDEA_LANES]
    block = idea_block(rows, idea_horizons())
    block["conviction"] = conviction_table(rows)      # PR-018: the scorecard's groups
    block["second_search"] = second_search_table(rows, idea_horizons())      # PR-044
    try:                                               # PR-024: the challenge, shadow only
        from core.discovery.challenge import load as load_challenges
        block["challenge"] = challenge_table(rows, load_challenges(), idea_horizons())
    except Exception as exc:
        logger.warning("[audit] challenges unread (non-fatal): %s", exc)
    try:
        from core.discovery.dive_record import DiveRecord
        block["coverage"] = dive_coverage(DiveRecord().dive_rows(), rows, idea_horizons(),
                                          today=date.today())
    except Exception as exc:
        logger.warning("[audit] dive coverage unread (non-fatal): %s", exc)
    try:
        from pathlib import Path
        from core.config import settings
        from core.discovery import bare_judge
        from core.discovery.dive_record import DiveRecord
        folder = Path(settings.DISCOVERY_DATA_DIR)
        record = DiveRecord(str(folder))
        calls = {"screen": screen_calls(folder / "screens", record),
                 "bare": bare_calls(bare_judge.load(str(folder)), record)}
        block["lane_coverage"] = {
            lane: call_coverage(found, rows, idea_horizons(), lane=lane, today=date.today())
            for lane, found in calls.items()}
    except Exception as exc:
        logger.warning("[audit] screen and bare coverage unread (non-fatal): %s", exc)
    return block


def _size(everything: list) -> dict | None:
    """YARD-1's block at the report's horizons; None (and said so) when it
    cannot be built: the report never fails on it."""
    from core.audit.size_yard import size_record
    try:
        return size_record(everything, sorted(set(_HORIZONS) | set(idea_horizons())))
    except Exception as exc:
        logger.warning("[audit] size-matched block unbuilt (non-fatal): %s", exc)
        return None


def build_report(user_id: str | None = None, *, store=None, min_n: int | None = None) -> dict:
    """The payload every surface shares: nightly alerts, monthly email, API."""
    from core.audit.store import AuditOutcomeStore

    store = store or AuditOutcomeStore(user_id=user_id)
    # IPO rows are graded into the same store and belong to NO block here. This
    # report is about the advice the user acts on; the P3 IPO model is dark
    # until IPO-5b passes its measured gate, and rendering a hit-rate for it
    # would be exactly the surface that gate withholds. The exclusion is
    # structural rather than incidental: today the ipo horizons
    # (1/5/21/63/126/252) miss this report's (10/30/60) and the blend is empty
    # by luck, but audit.ipo_horizons_td is a config edit away from 60 and that
    # edit must not be able to fold a dark model into the advice hit-rate.
    #
    # PR-017: the idea lanes (dive, screen, bare) are research, not advice,
    # and have a block of their own ("ideas"); left in here, their excess
    # returns would move mean_excess_pct and the headline verdict.
    everything = store.load_all()
    rows = [r for r in everything if r.lane != "ipo" and r.lane not in IDEA_LANES]
    floor = int(min_n if min_n is not None else cfg("audit.min_n", fallback=30))

    from core.audit.attribution import attribution_distribution
    from core.audit.evidence import news_availability_index

    switch_horizon = _cfg_int("audit.switch_horizon_td", 10)
    switch_min_n = _cfg_int("audit.switch_min_n", 30)
    headline_horizon = 60
    headline = hit_rate(rows, horizon=headline_horizon)
    p = coin_flip_p(rows, horizon=headline_horizon)
    excess_60 = mean_excess(rows, horizon=headline_horizon)
    buckets = conviction_calibration(
        rows, horizon=_cfg_int("audit.conviction_horizon_td", 10))

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "user_id": store.user_id,
        "total_rows": len(rows),
        "min_n": floor,
        "headline_horizon_td": headline_horizon,
        "verdict": classify(headline, p, excess_60, floor),
        "coin_flip_p": p,
        "hit_rate": {str(h): _rate_dict(hit_rate(rows, horizon=h)) for h in _HORIZONS},
        "mean_excess_pct": {str(h): mean_excess(rows, horizon=h) for h in _HORIZONS},
        # Was hardcoded to 60td while conviction_calibration used 30td, so on
        # real data both blocks rendered empty. Configurable, defaulting to the
        # shortest horizon (first to accumulate rows); a FIXED default is
        # chosen over auto-detecting "the horizon with rows" so the metric
        # stays comparable with itself over time.
        "per_trigger": {t: _rate_dict(r) for t, r in per_trigger_precision(
            rows, horizon=_cfg_int("audit.per_trigger_horizon_td", 10)).items()},
        "conviction_calibration": buckets,
        "conviction_spread": calibration_spread(buckets),
        # Switch validation (design 2026-08-20). Two blocks on purpose:
        # switch_rule covers every pair the advisor EVALUATED, most of which
        # were never shown to the user; switch_taken is the much smaller set
        # that actually became advice. Conflating them would let a future
        # reader take a rule-level hit-rate as "the switches I was given".
        "switch_rule": _switch_block(rows, switch_horizon, switch_min_n),
        "switch_taken": _switch_block(rows, switch_horizon, switch_min_n,
                                      decision="taken"),
        "attribution": attribution_distribution(
            [r for r in rows if r.lane == "switch"],
            news_index=news_availability_index()),
        # PR-017: every deep dive, the screen's other candidates and the bare
        # model, at each idea horizon (core/audit/ideas.py).
        "ideas": _ideas(everything),
        # YARD-1: the ideas and holdings against companies their size, beside
        # the NIFTY 50 over the same rows (core/audit/size_yard.py).
        "size": _size(everything),
    }


def render_section(report: dict) -> str:
    """Plain-text block for the monthly email: under the Learning Evidence
    report, or alone while the learning diagnostics are off (CLEAN-003)."""
    lines = [
        "",
        "=" * 62,
        "Advice outcomes — verification layer",
        "=" * 62,
        f"Verdict: {report['verdict']}   "
        f"(n={report['total_rows']} rows, floor={report['min_n']})",
        "",
        "Hit-rate vs NIFTY 50, by horizon:",
    ]
    for horizon in ("10", "30", "60"):
        r = report["hit_rate"].get(horizon, {})
        if not r.get("n"):
            lines.append(f"  {horizon:>3}td   no matured rows yet")
            continue
        lines.append(
            f"  {horizon:>3}td   {r['value']:.1%}  "
            f"[{r['lo']:.1%}–{r['hi']:.1%}]   n={r['n']}"
        )
    lines.append("")
    if report["per_trigger"]:
        lines.append("Per-trigger precision (60td):")
        for trigger, r in report["per_trigger"].items():
            lines.append(f"  {trigger:<24} {r['value']:.1%}  n={r['n']}")
        lines.append("")
    spread = report.get("conviction_spread")
    if spread is None:
        lines.append("Conviction calibration (shelf ideas, conviction as read when graded): "
                     "not enough populated buckets yet.")
    else:
        lines.append(
            f"Conviction calibration (shelf ideas, conviction as read when graded): "
            f"top-minus-bottom decile spread "
            f"{spread:+.2f}pp (flat ⇒ conviction carries no information)."
        )
    lines.append("")
    sw = report.get("switch_rule") or {}
    if sw:
        lines.append(
            f"Switch RULE ({sw.get('horizon_td')}td): {sw.get('verdict')} — "
            f"{sw.get('n_effective')} independent pair(s) "
            f"from {sw.get('n')} raw rows.")
        # Said here, every time, because it is the one thing about this block
        # a later reader will otherwise get wrong.
        lines.append("  Measures the decision rule over every pair it evaluated,")
        lines.append("  NOT the advice you were shown — see switch_taken for that.")
        lines.append("")
    ideas = report.get("ideas") or {}
    if ideas.get("horizons"):
        lines.append("Every deep dive, the screen's other candidates and a bare model "
                     "(paper research, excess over the Nifty in points):")
        for horizon in ideas["horizons"]:
            lines.append("  " + horizon_text(ideas, int(horizon)))
        if ideas.get("conviction"):
            lines.append("  Conviction check. " + table_text(ideas["conviction"]))
        if ideas.get("second_search"):
            lines.append("  " + second_search_text(ideas["second_search"]))
        if ideas.get("challenge"):
            lines.append("  " + challenge_text(ideas["challenge"]))
        lines.append("")
    size = report.get("size") or {}
    if size.get("horizons"):
        from core.audit.size_yard import horizon_text as size_text
        lines.append("Against companies their size (skill; the NIFTY 50 stays the bar), "
                     "ideas and holdings:")
        for horizon in size["horizons"]:
            lines.append("  " + size_text(size, int(horizon)))
        lines.append("")
    return "\n".join(lines)
