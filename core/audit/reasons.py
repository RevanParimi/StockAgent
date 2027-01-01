"""LEARN-1: judge the written reasons after the result, not only the price
(owner, 29 Dec 2026: "the biggest gap is the reasons and learnings").

The grades say whether a call gained. They do not say whether it gained or
lost for the reason written at the buy. Once a night, after the grading, this
judges:

- **each stock sale** of the owner's ledger, by hand or by the autopilot: the
  pillars of the holding's investment case (core/portfolio/cases.py), or,
  with no case, the drivers of the analysis the buy rested on;
- **each BUY dive at 30 sessions** (core/audit/ideas.py `is_buy_dive`): the
  drivers of that dive's analysis.

**Code first.** The result is split into the market (the NIFTY 50's move over
the same sessions), the company's size group (its size index less the NIFTY
50, as size_yard reads it) and the stock (the rest). No model.

**Then the reasons**, one short model call. The judge is given the reasons and
the company's facts published after the buy (material events and reported
results) and is **never given the price or the result**. "held" or "failed"
without a dated fact it was given reads "cannot tell" (`check_answer`).

**Four boxes:** right_gained, right_lost, wrong_gained (luck), wrong_lost. A
row with as many reasons held as failed, or none judged, has no box.

**Rows** (`reason_judgements.jsonl` beside the user's `advice_outcomes.jsonl`)
are appended once per sale or dive and never rewritten; they hold the facts
the judge read, so a second reader can check them
(scripts/reasons_check.py). A failed call or an unread store writes
nothing, and the next night tries again.

**The report** (`mail_section`) counts each kind of reason, says "too few to
judge" under 30, and proposes at most 3 tests, never a changed rule. It is in
the monthly audit mail only with `audit.reasons_mail` on, which waits for the
second, blind reading of 20 rows to agree on 16 (the card's gate).

A record and a report: no buy, sell, size or grade reads any of it.
"""
from __future__ import annotations

import json
import logging
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from backend.shared.config.settings.loader import cfg
from core.config import settings
from core.config.prompts.shared.reason_judge import REASON_JUDGE_SYSTEM_PROMPT, REASON_KINDS
from core.intelligence.rl.nse_calendar import IST, session_close_at

logger = logging.getLogger(__name__)

CALLER = "reason_judge"
FILE = "reason_judgements.jsonl"
HELD, FAILED, CANNOT_TELL = "held", "failed", "cannot_tell"
BOXES = ("right_gained", "right_lost", "wrong_gained", "wrong_lost")
DIVE_HORIZON_TD = 30
MAX_REASONS = 5
MAX_FACTS = 12
TEXT_CHARS = 400
MIN_JUDGED = 30                  # under it a kind reads "too few to judge"
MAX_PROPOSALS = 3
SETTLE_DAYS = 5                  # a result this new waits for its index closes

# An event that reports the share price would tell the judge the result.
_PRICE_TALK = re.compile(
    r"\b(shares?|stock|scrip)\b[^.]{0,60}\b(rall|surg|soar|jump|gain|climb|rose|rise|"
    r"fell|fall|plung|tank|slump|crash|drop|declin|slid|\d+(\.\d+)?\s*(%|per ?cent))"
    r"|\b(52[- ]week (high|low)|upper circuit|lower circuit|all[- ]time high)\b", re.I)


def enabled() -> bool:
    return bool(cfg("audit.reasons_enabled", fallback=False))


def mail_enabled() -> bool:
    return bool(cfg("audit.reasons_mail", fallback=False))


# ---------------------------------------------------------------------------
# The rows
# ---------------------------------------------------------------------------

def load(folder) -> list[dict]:
    """Every judged row, the first of a key; a line that is not one is skipped."""
    path = Path(folder) / FILE
    if not path.exists():
        return []
    out: dict[str, dict] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
            out.setdefault(str(row["key"]), row)
        except (ValueError, KeyError, TypeError):
            continue
    return list(out.values())


def _append(folder, row: dict) -> None:
    path = Path(folder) / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------------------
# What is to be judged
# ---------------------------------------------------------------------------

def sales(transactions: list) -> list[dict]:
    """Each SELL of a stock, oldest first, with the day its holding was opened
    ("" when the ledger has no buy for it). The parked index fund is not a
    stock idea and is left out."""
    from core.portfolio.parking import PARK_SYMBOL
    opened: dict[str, object] = {}
    out = []
    for t in transactions:
        if t.symbol == PARK_SYMBOL:
            continue
        if t.side == "BUY":
            opened.setdefault(t.symbol, t)
        elif t.side == "SELL":
            buy = opened.get(t.symbol)
            pct = t.pnl_pct
            if pct is None and t.cost_basis and t.cost_basis > 0:
                pct = round((t.price / t.cost_basis - 1.0) * 100.0, 2)
            out.append({"key": f"sale:{t.txn_id}", "kind": "sale", "ref": t.txn_id,
                        "symbol": t.symbol, "start_on": buy.date if buy else "",
                        "end_on": t.date, "return_pct": pct,
                        "advice_id": t.advice_id,
                        "source_run_id": buy.source_run_id if buy else ""})
            if t.holding_qty_after <= 1e-9:
                opened.pop(t.symbol, None)
    return out


def buy_dives(outcomes: list, dives: list[dict], floor: float) -> list[dict]:
    """Each BUY dive graded at 30 sessions, oldest first."""
    from core.audit.ideas import is_buy_dive
    said = {d.get("ref"): d for d in dives}
    out = []
    for r in outcomes:
        if r.lane != "dive" or int(r.horizon_td) != DIVE_HORIZON_TD or not is_buy_dive(r, floor):
            continue
        dive = said.get(r.ref) or {}
        size = r.size_pct
        out.append({"key": f"dive:{r.ref}", "kind": "dive", "ref": r.ref, "symbol": r.symbol,
                    "start_on": r.issued_on, "end_on": r.graded_on,
                    "return_pct": r.return_pct, "market_pct": r.bench_pct,
                    "size_pct": None if size is None else round(size - r.bench_pct, 4),
                    "stock_pct": None if size is None else round(r.return_pct - size, 4),
                    "advice_id": "", "source_run_id": str(dive.get("source_run_id") or "")})
    return sorted(out, key=lambda s: (s["end_on"], s["ref"]))


def _sale_split(subject: dict, *, lists, fetch_closes, bench) -> dict:
    """The market, size and stock parts of a sale's result, over the sessions
    from the buy's close to the sale's close; None where a close is not had."""
    from core.audit import size_yard
    from core.audit.benchmark import BenchmarkSeries, _session_for
    out = {"market_pct": None, "size_pct": None, "stock_pct": None}
    if not subject["start_on"] or subject["return_pct"] is None:
        return out
    first = _session_for(date.fromisoformat(subject["start_on"]))
    last = _session_for(date.fromisoformat(subject["end_on"]))
    if first is None or last is None or not first < last:
        return out
    try:
        series = bench or BenchmarkSeries()
        a, b = series.close_on(first), series.close_on(last)
        out["market_pct"] = round((b / a - 1.0) * 100.0, 4)
    except Exception as exc:
        logger.warning("[reasons] %s: NIFTY closes not read: %s", subject["symbol"], exc)
        return out
    if lists is None:
        return out
    index = size_yard.SIZE_INDEX[size_yard.bucket_of(subject["symbol"], lists["lists"])]
    got = size_yard.closes({index: {first, last}}, fetch=fetch_closes)[index]
    a, b = got.get(first.isoformat()), got.get(last.isoformat())
    if a and b:
        index_pct = (b / a - 1.0) * 100.0
        out["size_pct"] = round(index_pct - out["market_pct"], 4)
        out["stock_pct"] = round(subject["return_pct"] - index_pct, 4)
    return out


# ---------------------------------------------------------------------------
# The reasons and the facts
# ---------------------------------------------------------------------------

def _drivers(records: list[dict], subject: dict) -> list[str]:
    """The drivers of the analysis named by `source_run_id`, else of the newest
    actionable one run before the buy's day ended."""
    from core.discovery.candidates import source_run_id
    from core.portfolio import cases
    run_id = subject.get("source_run_id")
    record = next((r for r in records if run_id and source_run_id(r) == run_id), None)
    if record is None:
        day = date.fromisoformat(subject["start_on"])
        end_of_day = datetime(day.year, day.month, day.day, 23, 59, 59, tzinfo=IST)
        record = cases._analysis_before(records, subject["symbol"], end_of_day)
    if record is None:
        return []
    return [str(d) for d in cases._jsonish(record.get("conviction_drivers")) if str(d).strip()]


def reasons_of(subject: dict, *, case_store, records: list[dict]) -> tuple[list[str], str]:
    """(the written reasons, where they were written: "case" | "case_after_buy"
    (a holding's case filled in later, not the reason it was bought) |
    "analysis" | "")."""
    if not subject["start_on"]:
        return [], ""
    if subject["kind"] == "sale":
        case = case_store.latest(subject["symbol"], subject["start_on"])
        if case is not None and case.pillars:
            written_in = "case" if case.written == "at_purchase" else "case_after_buy"
            return [p.claim for p in case.pillars][:MAX_REASONS], written_in
    drivers = _drivers(records, subject)[:MAX_REASONS]
    return drivers, "analysis" if drivers else ""


def facts_between(symbol: str, start_on: str, end_on: str, *, events: list,
                  rows: list[dict]) -> list[dict]:
    """The company's material events and reported results published after the
    buy day's close and by the end day's, oldest first, as {id, date, text}.
    Nothing that reports the share price."""
    from core.portfolio.cases import CHALLENGING
    from core.portfolio.exit_shadow import published_time
    from services.data.financials.store import as_known_on
    after = session_close_at(date.fromisoformat(start_on))
    end = date.fromisoformat(end_on)
    upto = datetime(end.year, end.month, end.day, 23, 59, 59, tzinfo=IST)
    found: list[tuple[datetime, str]] = []
    for e in events:
        at = published_time(e)
        if (str(getattr(e, "symbol", "")).upper() != symbol or at is None
                or not after < at <= upto or e.materiality not in CHALLENGING
                or _PRICE_TALK.search(e.what or "")):
            continue
        found.append((at, f"{e.source} {e.category} event: {e.what}"[:TEXT_CHARS]))
    known = as_known_on(rows, upto)
    quarters = known["quarters"]
    for q in quarters:
        at = datetime.fromisoformat(q["published_at"])
        if not at > after:
            continue
        year_ago = f"{int(q['end'][:4]) - 1}{q['end'][4:]}"
        before = next((p for p in quarters if p["end"][:7] == year_ago[:7]), None)
        text = f"results of the quarter ended {q['end']}: " + ", ".join(
            f"{name} {value:,.0f}" for name, value in sorted(q["figures"].items()))
        if before:
            text += f"; the same quarter a year earlier: " + ", ".join(
                f"{name} {value:,.0f}" for name, value in sorted(before["figures"].items()))
        found.append((at, text[:TEXT_CHARS * 2]))
    found.sort(key=lambda f: f[0])
    return [{"id": f"F{n}", "date": at.astimezone(IST).date().isoformat(), "text": text}
            for n, (at, text) in enumerate(found[-MAX_FACTS:], start=1)]


def _read(symbol: str) -> tuple[list[dict], list, list[dict]]:
    """The score history, the events and the reported results of `symbol`.
    Raises when one cannot be read: the subject waits for the next night."""
    from core.events.store import EventStore
    from services.data.financials.store import FinancialStore
    from services.data.stores.score_store import ScoreStore
    return (ScoreStore().get_records(symbol), EventStore().load(symbol),
            FinancialStore().load(symbol)["rows"])


# ---------------------------------------------------------------------------
# The judge
# ---------------------------------------------------------------------------

def prompt(symbol: str, written_on: str, reasons: list[str], facts: list[dict]) -> str:
    """What the judge reads. Never a price or a result."""
    return "\n".join(
        [f"Company: {symbol}", f"Reasons written on {written_on}:"]
        + [f"{n}. {r[:TEXT_CHARS]}" for n, r in enumerate(reasons, start=1)]
        + ["", "Facts published since:"]
        + [f"[{f['id']}] {f['date']}: {f['text']}" for f in facts])


def check_answer(raw: str, reasons: list[str], facts: list[dict]) -> list[dict] | None:
    """One row per reason from the model's answer; None when it cannot be read.
    A reason the answer leaves out, or judges without a fact it was given, is
    "cannot tell"."""
    text = re.sub(r"<think>.*?</think>", "", raw or "", flags=re.DOTALL)
    try:
        answers = json.loads(text[text.index("{"):text.rindex("}") + 1])["reasons"]
        by_n = {int(a["n"]): a for a in answers}
    except (ValueError, KeyError, TypeError):
        return None
    dates = {f["id"]: f["date"] for f in facts}
    out = []
    for n, claim in enumerate(reasons, start=1):
        a = by_n.get(n) or {}
        status, fact = str(a.get("status") or ""), str(a.get("fact") or "")
        if status not in (HELD, FAILED) or fact not in dates:
            status, fact = CANNOT_TELL, ""
        kind = str(a.get("kind") or "")
        out.append({"claim": claim, "kind": kind if kind in REASON_KINDS else "other",
                    "status": status, "fact": fact, "fact_date": dates.get(fact, ""),
                    "why": str(a.get("why") or "")[:TEXT_CHARS] if fact else ""})
    return out


def _unjudged(reasons: list[str]) -> list[dict]:
    return [{"claim": c, "kind": "other", "status": CANNOT_TELL, "fact": "", "fact_date": "",
             "why": ""} for c in reasons]


def verdict_of(reasons: list[dict]) -> str:
    """right | wrong | mixed | cannot_tell, over the reasons judged."""
    held = sum(r["status"] == HELD for r in reasons)
    failed = sum(r["status"] == FAILED for r in reasons)
    if not held and not failed:
        return CANNOT_TELL
    return "right" if held > failed else "wrong" if failed > held else "mixed"


def box_of(verdict: str, return_pct: float | None) -> str:
    if verdict not in ("right", "wrong") or return_pct is None:
        return ""
    return f"{verdict}_{'gained' if return_pct > 0 else 'lost'}"


def _call_model(system: str, user: str) -> str:
    """One reasoning-tier JSON call, recorded like every other."""
    from services.clients.llm_client import JSON_MODE_EXTRA_BODY, get_llm_client, record_llm_call
    model = settings.LLM_MODEL_REASONING
    t0 = time.time()
    try:
        resp = get_llm_client().chat.completions.create(
            model=model, temperature=0.0, max_tokens=2000,
            response_format={"type": "json_object"}, extra_body=JSON_MODE_EXTRA_BODY,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
    except Exception:
        record_llm_call(CALLER, model, 0, 0, int((time.time() - t0) * 1000), False)
        raise
    usage = getattr(resp, "usage", None)
    record_llm_call(CALLER, model, getattr(usage, "prompt_tokens", 0) or 0,
                    getattr(usage, "completion_tokens", 0) or 0,
                    int((time.time() - t0) * 1000), True)
    return resp.choices[0].message.content or ""


# ---------------------------------------------------------------------------
# The night's pass
# ---------------------------------------------------------------------------

def _case_opened(case_store, subject: dict) -> str:
    """For a sale the ledger holds no buy of (a hand-added holding): the buy
    day of the newest case opened by the day of the sale."""
    return max((c.opened_on for c in case_store.versions(subject["symbol"])
                if c.opened_on <= subject["end_on"]), default="")


def _settling(subject: dict, on: date) -> bool:
    return (subject.get("size_pct") is None
            and date.fromisoformat(subject["end_on"]) > on - timedelta(days=SETTLE_DAYS))


def judge_due(on: date, user_id: str | None = None, *, base_dir: str | None = None,
              discovery_dir: str | None = None, call=None, read=None, bench=None,
              fetch_closes=None, fetch_members=None) -> dict:
    """Judge every sale and BUY dive not yet judged, sales first, until
    `audit.reasons_max_per_night` are judged or as many have failed. Never
    raises for one subject."""
    summary = {"judged": 0, "waiting": 0, "failed": 0, "left": 0}
    if not enabled():
        return {**summary, "enabled": False}
    from backend.shared.pipeline import versions
    from core.audit import size_yard
    from core.audit.store import AuditOutcomeStore
    from core.discovery.dive_record import DiveRecord
    from core.portfolio.cases import CaseStore
    from core.portfolio.store import PortfolioStore

    uid = user_id or settings.PORTFOLIO_DEFAULT_USER_ID
    store = AuditOutcomeStore(user_id=uid, base_dir=base_dir)
    folder = store.path.parent
    done = {row["key"] for row in load(folder)}
    ledger = PortfolioStore(uid, base_dir=base_dir).load_transactions(limit=1_000_000)
    dives = buy_dives(store.load_all(), DiveRecord(discovery_dir).dive_rows(),
                      float(settings.DISCOVERY_MIN_CONVICTION))
    due = [s for s in sales(ledger) + dives
           if s["key"] not in done and s["end_on"] <= on.isoformat()]
    limit = int(cfg("audit.reasons_max_per_night", fallback=20))
    if not due:
        return summary

    case_store = CaseStore(uid, base_dir=base_dir)
    lists = (size_yard.members(on, fetch=fetch_members)
             if any(s["kind"] == "sale" for s in due) else None)
    for subject in due:
        # Judged and failed are capped apart: a subject that fails every night
        # takes no place from the rest, and a night with the model down stops.
        if summary["judged"] >= limit or summary["failed"] >= limit:
            break
        try:
            if subject["kind"] == "sale":
                subject["start_on"] = subject["start_on"] or _case_opened(case_store, subject)
                subject.update(_sale_split(subject, lists=lists, fetch_closes=fetch_closes,
                                           bench=bench))
            if _settling(subject, on):
                summary["waiting"] += 1
                continue
            records, events, results = (read or _read)(subject["symbol"])
            claims, written_in = reasons_of(subject, case_store=case_store, records=records)
            facts = (facts_between(subject["symbol"], subject["start_on"], subject["end_on"],
                                   events=events, rows=results) if claims else [])
            reasons = _unjudged(claims)
            if claims and facts:
                raw = (call or _call_model)(
                    REASON_JUDGE_SYSTEM_PROMPT,
                    prompt(subject["symbol"], subject["start_on"], claims, facts))
                reasons = check_answer(raw, claims, facts)
                if reasons is None:
                    logger.warning("[reasons] %s: the judge's answer was not the JSON asked for",
                                   subject["key"])
                    summary["failed"] += 1
                    continue
            verdict = verdict_of(reasons)
            gained = (None if subject["return_pct"] is None else subject["return_pct"] > 0)
            _append(folder, {**subject, "written_in": written_in, "reasons": reasons,
                             "facts": facts, "verdict": verdict, "gained": gained,
                             "box": box_of(verdict, subject["return_pct"]),
                             "versions": versions.current(),
                             "judged_at": versions.now_iso()})
            summary["judged"] += 1
        except Exception as exc:
            logger.warning("[reasons] %s not judged (non-fatal): %s", subject["key"], exc,
                           exc_info=True)
            summary["failed"] += 1
    summary["left"] = len(due) - summary["judged"] - summary["waiting"] - summary["failed"]
    return summary


# ---------------------------------------------------------------------------
# The report
# ---------------------------------------------------------------------------

def report(rows: list[dict]) -> dict:
    """Counts by kind of reason and by box, and the tests they propose."""
    kinds = {k: {HELD: 0, FAILED: 0, CANNOT_TELL: 0} for k in REASON_KINDS}
    for row in rows:
        for r in row.get("reasons") or []:
            kinds.get(r.get("kind"), kinds["other"])[r.get("status", CANNOT_TELL)] += 1
    weak = []
    for kind, c in kinds.items():
        judged = c[HELD] + c[FAILED]
        if judged >= MIN_JUDGED and c[FAILED] * 2 > judged:
            weak.append((c[FAILED] / judged, kind, c[FAILED], judged))
    proposals = [f"test (PR-026 or a shadow) whether dropping or demoting {kind} reasons would "
                 f"have helped: {failed} of {judged} judged failed"
                 for _, kind, failed, judged in sorted(weak, reverse=True)[:MAX_PROPOSALS]]
    boxes = {b: sum(row.get("box") == b for row in rows) for b in BOXES}
    return {"rows": len(rows), "sales": sum(row.get("kind") == "sale" for row in rows),
            "kinds": kinds, "boxes": boxes, "proposals": proposals}


def section(rows: list[dict]) -> str:
    """The plain-text block of the monthly audit mail."""
    r = report(rows)
    lines = ["", "=" * 62, "Reasons — did what we bought for happen?", "=" * 62,
             f"{r['rows']} judged ({r['sales']} sales, {r['rows'] - r['sales']} BUY ideas "
             "at 30 sessions)", ""]
    for kind, c in r["kinds"].items():
        judged = c[HELD] + c[FAILED]
        share = (f"{c[HELD]} of {judged} held" if judged >= MIN_JUDGED
                 else f"too few to judge ({judged} judged)")
        lines.append(f"  {kind:<11} {share}; {c[CANNOT_TELL]} cannot tell")
    b = r["boxes"]
    lines += ["", f"Right and gained {b['right_gained']} · right and lost {b['right_lost']} · "
                  f"wrong and gained (luck) {b['wrong_gained']} · wrong and lost {b['wrong_lost']}"]
    if r["proposals"]:
        lines += ["", "Proposed tests (no rule changes by itself):"]
        lines += [f"  - {p}" for p in r["proposals"]]
    return "\n".join(lines) + "\n"


def mail_section(user_id: str | None = None, *, base_dir: str | None = None) -> str:
    """"" while the report is not trusted yet (`audit.reasons_mail` off)."""
    if not mail_enabled():
        return ""
    from core.audit.store import AuditOutcomeStore
    return section(load(AuditOutcomeStore(user_id=user_id, base_dir=base_dir).path.parent))
