"""
scripts/fix042_replay.py — FIX-042 step 1: the aggregator's old prompt against the
per-path prompt, on stored reports, before the change is decided.

It SPENDS MONEY and runs in production only at the owner's word: 3 calls of the
reasoning model per stored report (`old`, `old2` = the old prompt again, to size
the model's own noise, and `new`). Without --yes it prints the plan (the sample
per path, the call count and the cost estimate from the last 30 days' aggregator
calls) and calls nothing.

It writes no report, score row, verdict-shadow row or data-health row. Each model
call is logged in the LLM call log like any spend, as `replay_fix042:<arm>`
(never `aggregation:...`), so the spend shows and the aggregator's own counts do
not change.

**Shipping it.** Production has the old prompt until FIX-042 deploys, so the run
goes as one program: `--emit`, run locally on the story's revision, prints the
new prompt module's source (at HEAD) and the old one's (at OLD_REV), followed by
this file. Both modules import nothing from the product. Then:

    python scripts/fix042_replay.py --emit > "$SCRATCH/fix042_program.py"
    P=$(base64 -w0 "$SCRATCH/fix042_program.py")
    railway ssh "echo $P | base64 -d | (cd /app && python -B -)"          # the plan
    railway ssh "echo $P | base64 -d | (cd /app && python -B - --yes)"    # the run

**The sample** (fixed before any call): per path, the PER_PATH most recent reports
of the last 30 days in the live score history, one per stock, whose path is known
(the report's data-health record, else the run's data_health row) and which keep
every dimension's output and weight. Those outputs and weights, and the run's
date, are the aggregator's inputs as they were; the prompt blocks are rebuilt as
`SignalAggregator.run` builds them (a test holds the two equal).

**Printed per path** (counts only: no ticker and no record text):

- n; mean |new - old| and |old2 - old| of `final_score`; mean new - old;
- crossings of the conviction floor (`discovery.min_conviction`, 0.55): old on
  one side, the other arm on the other;
- changes of the model's verdict in or out of BUY (BUY or STRONG BUY), the door
  every new position needs;
- unusable answers (the parser's 0.5 and NEUTRAL fallback), per arm;
- answers that name another path's dimension key, per arm;
- output tokens per arm (mean, max).

Then one JSON line per report (path, scores, verdicts, tokens; no ticker), so a
reviewer can recompute every count.
"""
import argparse
import json
import logging
import re
import sqlite3
import subprocess
import sys
import time
import types
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Piped to `python -` (production, from /app), `__file__` is "<stdin>" or
# unset: the repository is the working folder.
_HERE = globals().get("__file__")
_REPO = Path(_HERE).resolve().parents[1] if _HERE and Path(_HERE).is_file() else Path.cwd()
for _p in (str(_REPO), str(_REPO / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

PROMPT_PATH = "src/backend/shared/prompts/signal_aggregator.py"
OLD_REV = "e507553"     # main before FIX-042; its prompt is the one production runs
PER_PATH = 20
MAX_PER_PATH = 30
WORKERS = 3             # model calls in flight at once
ARMS = ("old", "new", "old2")
PHASE = "replay_fix042"
DAYS = 30
BUY_VERDICTS = frozenset({"BUY", "STRONG BUY"})


# ---------------------------------------------------------------------------
# Pure parts (tested)
# ---------------------------------------------------------------------------

def plain_verdict(value) -> str:
    """As `core.discovery.shelf.plain_verdict` reads a model's verdict (a test
    holds the two equal; the shelf is not imported, B-41)."""
    return " ".join(str(value or "").replace("_", " ").split()).upper()


def load_source(name: str, source: str) -> types.ModuleType:
    """A module made from source text (the prompts import nothing)."""
    module = types.ModuleType(name)
    exec(compile(source, name, "exec"), module.__dict__)
    return module


def build_program(new_src: str, old_src: str, own_src: str, revs: dict) -> str:
    """The one program `--emit` prints: both prompt sources, then this file."""
    head = "_EMBEDDED = " + repr({"new": new_src, "old": old_src, "revs": revs}) + "\n"
    return head + own_src


def other_keys(path: str, dimensions: dict) -> set:
    """Other paths' dimension keys that this path does not score, the ones
    with an underscore (single words such as `risk` or `macro` are plain
    English and are not counted)."""
    mine = set(dimensions.get(path, ()))
    return {k for p, dims in dimensions.items() if p != path for k in dims
            if "_" in k and k not in mine}


def names_other_key(answer_text: str, keys: set) -> bool:
    return any(re.search(rf"\b{re.escape(k)}\b", answer_text) for k in keys)


def unusable(raw: str) -> bool:
    """An answer the parser turns into its fallback (B-123): not a JSON
    object after the fences are stripped, or one without `final_score` or
    `verdict` (each then reads 0.5 or NEUTRAL by default)."""
    stripped = (raw or "").strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*", "", stripped)
        stripped = re.sub(r"\s*```\s*$", "", stripped).strip()
    try:
        data = json.loads(stripped)
    except ValueError:
        return True
    return not (isinstance(data, dict) and "final_score" in data and "verdict" in data)


def report_path(report: dict, sector_of_run: dict) -> str:
    health = report.get("data_health") or {}
    if health.get("sector"):
        return str(health["sector"])
    run_id = (report.get("decision_gate") or {}).get("run_id") or health.get("run_id") or ""
    return str(sector_of_run.get(run_id, ""))


def select_sample(rows, sector_of_run: dict, paths, per_path: int, since: str) -> dict:
    """{path: [(run_at, ticker, report), ...]}: newest first, one per stock,
    at most `per_path` each. `rows` are (run_at, ticker, report_json),
    newest first."""
    picked = {p: [] for p in paths}
    seen = {p: set() for p in paths}
    for run_at, ticker, raw in rows:
        if str(run_at) < since:
            break
        try:
            report = json.loads(raw or "{}")
        except ValueError:
            continue
        path = report_path(report, sector_of_run)
        if path not in picked or len(picked[path]) >= per_path or ticker in seen[path]:
            continue
        outputs = report.get("agent_outputs") or {}
        weights = report.get("weighted_agent_scores") or {}
        if not outputs or any(name not in weights for name in outputs):
            continue
        seen[path].add(ticker)
        picked[path].append((str(run_at), ticker, report))
    return picked


class StoredOutput:
    """A dimension's stored output, read as the aggregator reads one."""

    def __init__(self, data: dict) -> None:
        self._data = dict(data)
        self.overall_score = float(data.get("overall_score", 0.5))
        self.error = data.get("error") or ""
        self.summary = data.get("summary") or ""
        for field in ("ticker_vs_peers", "bull_case_if", "bear_case_if", "what_changed"):
            setattr(self, field, data.get(field) or "")

    def model_dump(self) -> dict:
        return dict(self._data)


def prompt_blocks(aggregator, outputs: dict, weights: dict) -> dict:
    """The blocks `SignalAggregator.run` puts in its prompt, built as it builds
    them (a test holds them equal)."""
    weighted_sum = weight_total = 0.0
    lines = []
    for name, out in outputs.items():
        w = weights.get(name, 0.0)
        weighted = round(out.overall_score * w, 4)
        if out.error:
            lines.append(f"  {name}: EXCLUDED (no data / parse error — not scored)")
            continue
        weighted_sum += weighted
        weight_total += w
        lines.append(f"  {name}: raw={out.overall_score:.3f}, weight={w:.2f}, weighted={weighted:.4f}")
    composite = weighted_sum / weight_total if weight_total else 0.5
    conflicts = aggregator._detect_conflicts(outputs)
    return {
        "agent_scores_block": "\n".join(lines),
        "weighted_score": max(0.0, min(1.0, composite)),
        "conflict_flags": conflicts if conflicts else "None",
        "agent_narratives": aggregator._build_narrative_block(outputs),
    }


def arm_prompts(old, new, path: str, dimensions: list, valuation_extras: bool,
                ticker: str, company_name: str, blocks: dict, report_date: str) -> dict:
    """{arm: (system, user)}: the old prompt as production sends it today and
    the per-path one, on the same blocks."""
    old_pair = (old.SYSTEM_PROMPT, old.AGGREGATION_PROMPT.format(
        ticker=ticker, company_name=company_name, report_date=report_date, **blocks))
    new_pair = new.build_prompts(
        sector=path, dimensions=dimensions, valuation_extras=valuation_extras,
        ticker=ticker, company_name=company_name, report_date=report_date, **blocks)
    return {"old": old_pair, "old2": old_pair, "new": new_pair}


def summarise(rows: list, floor: float) -> dict:
    """The counts of one path's rows. A row holds, per arm, `score`,
    `verdict`, `unusable`, `leak` and `out_tokens` (None for a failed call)."""
    def ok(r, arm):
        return r.get(arm) is not None

    def side(score):
        return score >= floor

    out = {"n": len(rows)}
    for arm in ("new", "old2"):
        pairs = [r for r in rows if ok(r, "old") and ok(r, arm)]
        deltas = [r[arm]["score"] - r["old"]["score"] for r in pairs]
        out[arm] = {
            "pairs": len(pairs),
            "mean_abs_delta": round(sum(abs(d) for d in deltas) / len(deltas), 4) if deltas else None,
            "mean_delta": round(sum(deltas) / len(deltas), 4) if deltas else None,
            "floor_crossings": sum(1 for r in pairs if side(r[arm]["score"]) != side(r["old"]["score"])),
            "buy_changes": sum(1 for r in pairs
                               if (plain_verdict(r[arm]["verdict"]) in BUY_VERDICTS)
                               != (plain_verdict(r["old"]["verdict"]) in BUY_VERDICTS)),
        }
    for arm in ARMS:
        done = [r[arm] for r in rows if ok(r, arm)]
        toks = [a["out_tokens"] for a in done]
        out.setdefault("arms", {})[arm] = {
            "answered": len(done),
            "failed": len(rows) - len(done),
            "unusable": sum(1 for a in done if a["unusable"]),
            "names_other_path_key": sum(1 for a in done if a["leak"]),
            "out_tokens_mean": round(sum(toks) / len(toks)) if toks else None,
            "out_tokens_max": max(toks) if toks else None,
        }
    return out


def percentile(values: list, q: float):
    values = sorted(values)
    if not values:
        return None
    return values[min(len(values) - 1, int(q * len(values)))]


# ---------------------------------------------------------------------------
# Production parts
# ---------------------------------------------------------------------------

def _ro(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    return conn


def read_sample(settings, paths, per_path: int, now: datetime) -> dict:
    since = (now - timedelta(days=DAYS)).strftime("%Y-%m-%d")
    tel = _ro(settings.TELEMETRY_DB_PATH)
    try:
        sector_of_run = dict(tel.execute("select run_id, sector from data_health"))
    finally:
        tel.close()
    sc = _ro(settings.SCORE_DB_PATH)
    try:
        rows = sc.execute("select run_at, ticker, report_json from score_history "
                          "where report_json is not null order by run_at desc")
        return select_sample(rows, sector_of_run, paths, per_path, since)
    finally:
        sc.close()


def recent_aggregator_tokens(settings, now: datetime) -> tuple:
    since = (now - timedelta(days=DAYS)).strftime("%Y-%m-%d")
    tel = _ro(settings.TELEMETRY_DB_PATH)
    try:
        rows = tel.execute("select input_tokens, output_tokens from llm_calls "
                           "where caller like 'aggregation:%' and success = 1 and ts >= ?",
                           (since,)).fetchall()
    finally:
        tel.close()
    return [r[0] for r in rows if r[0]], [r[1] for r in rows if r[1]]


def call_arm(aggregator_cls, log_llm_call, settings, keys: set, ticker: str,
             company_name: str, outputs: dict, weights: dict, arm: str, pair: tuple) -> dict | None:
    """One model call with production's own call and parser; None if it failed."""
    agg = aggregator_cls()
    t0 = time.time()
    try:
        raw = agg._call_llm(*pair)
    except Exception as exc:  # broad: a failed call is counted, the run goes on
        log_llm_call(run_id="fix042", ticker=ticker, phase=PHASE, agent_name=arm,
                     model=settings.LLM_MODEL_REASONING, prompt_tokens=0, completion_tokens=0,
                     duration_ms=(time.time() - t0) * 1000, cost_usd=0.0, error=type(exc).__name__)
        return None
    pt, ct = agg._last_prompt_tokens, agg._last_completion_tokens
    log_llm_call(run_id="fix042", ticker=ticker, phase=PHASE, agent_name=arm,
                 model=settings.LLM_MODEL_REASONING, prompt_tokens=pt, completion_tokens=ct,
                 duration_ms=(time.time() - t0) * 1000,
                 cost_usd=settings.llm_cost_usd(settings.LLM_MODEL_REASONING, pt, ct))
    from backend.shared.schemas.pipeline import WeightedAgentScore
    weighted = {n: WeightedAgentScore(raw=o.overall_score, weight=weights.get(n, 0.0),
                                      weighted=round(o.overall_score * weights.get(n, 0.0), 4))
                for n, o in outputs.items()}
    report = agg._parse(raw, ticker, company_name, weighted, outputs)
    text = " ".join([*map(str, report.conflicts_resolved), *map(str, report.conviction_drivers),
                     *map(str, report.top_risks), report.executive_summary or "",
                     report.investment_thesis or ""])
    return {"score": float(report.final_score), "verdict": str(report.verdict or ""),
            "unusable": unusable(raw), "leak": names_other_key(text, keys), "out_tokens": ct}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0] if __doc__ else None)
    ap.add_argument("--emit", action="store_true", help="print the program to pipe (local)")
    ap.add_argument("--yes", action="store_true", help="make the model calls (spends)")
    ap.add_argument("--per-path", type=int, default=PER_PATH)
    args = ap.parse_args(argv)

    if args.emit:
        new_src = subprocess.check_output(["git", "show", f"HEAD:{PROMPT_PATH}"], text=True, cwd=_REPO)
        old_src = subprocess.check_output(["git", "show", f"{OLD_REV}:{PROMPT_PATH}"], text=True, cwd=_REPO)
        head = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True, cwd=_REPO).strip()
        own = Path(__file__).read_text(encoding="utf-8")
        sys.stdout.write(build_program(new_src, old_src, own, {"new": head, "old": OLD_REV}))
        return 0

    # B-41: before any product import, so nothing this run logs reaches
    # app_logs (the run's counts are printed instead).
    logging.disable(logging.CRITICAL)
    per_path = max(1, min(MAX_PER_PATH, args.per_path))
    embedded = globals().get("_EMBEDDED")
    if not embedded:
        print("no embedded prompts: run the program --emit prints")
        return 2
    old = load_source("fix042_old_prompts", embedded["old"])
    new = load_source("fix042_new_prompts", embedded["new"])

    from backend.shared.config import settings
    from backend.shared.pipeline.unified_analyst import SECTOR_SPECS
    now = datetime.now(timezone.utc)
    paths = list(SECTOR_SPECS)
    dimensions = {p: list(spec.classes) for p, spec in SECTOR_SPECS.items()}
    sample = read_sample(settings, paths, per_path, now)
    n_reports = sum(len(v) for v in sample.values())
    calls = n_reports * len(ARMS)
    ins, outs = recent_aggregator_tokens(settings, now)
    rate = settings.LLM_COST_RATES.get(settings.LLM_MODEL_REASONING)
    print(f"FIX-042 replay  prompts new {embedded['revs']['new']} old {embedded['revs']['old']}  "
          f"model {settings.LLM_MODEL_REASONING}  floor {settings.DISCOVERY_MIN_CONVICTION}")
    print("sample per path:", {p: len(v) for p, v in sample.items()}, "reports", n_reports, "calls", calls)
    if ins and outs and rate:
        for label, q in (("p50", 0.5), ("p95", 0.95)):
            cost = calls * (percentile(ins, q) * rate[0] + percentile(outs, q) * rate[1]) / 1e6
            print(f"  estimate at the last {DAYS} days' {label} aggregator call "
                  f"({percentile(ins, q)} in, {percentile(outs, q)} out): ${cost:.2f}")
        cap = calls * (max(ins) * rate[0] + settings.LLM_MAX_TOKENS * rate[1]) / 1e6
        print(f"  at most (largest input, every answer at the {settings.LLM_MAX_TOKENS} cap): ${cap:.2f}")
    if not args.yes:
        print("plan only: no model call made (--yes runs it)")
        return 0

    from backend.shared.pipeline.signal_aggregator import SignalAggregator
    from scripts.spend_cap import SpendCapReached, spend_cap
    from services.data.stores.run_logger import log_llm_call
    probe = SignalAggregator.__new__(SignalAggregator)  # no client: blocks only
    jobs = []
    for path, picked in sample.items():
        spec = SECTOR_SPECS[path]
        keys = other_keys(path, dimensions)
        for run_at, ticker, report in picked:
            outputs = {n: StoredOutput(d) for n, d in report["agent_outputs"].items()}
            weights = {n: float(ws.get("weight", 0.0))
                       for n, ws in report["weighted_agent_scores"].items()}
            blocks = prompt_blocks(probe, outputs, weights)
            pairs = arm_prompts(old, new, path, dimensions[path], spec.has_valuation_extras,
                                ticker, report.get("company_name") or ticker, blocks, run_at[:10])
            row = {"path": path, "date": run_at[:10],
                   "stored": {"score": report.get("final_score"),
                              "model_verdict": report.get("model_verdict") or ""}}
            jobs.append((row, ticker, report.get("company_name") or ticker, outputs, weights, keys, pairs))

    def run_job(job, arm):
        row, ticker, company, outputs, weights, keys, pairs = job
        try:
            return call_arm(SignalAggregator, log_llm_call, settings, keys, ticker, company,
                            outputs, weights, arm, pairs[arm])
        except SpendCapReached:  # swallow-ok: not sent; `cap.stopped` is printed below
            return None
        except Exception:  # swallow-ok: the row's arm is counted as failed (None); the run goes on
            return None

    # HARNESS-4: the estimate is one call an arm; with the SDK's retries, it stops at 3x.
    with spend_cap(model_calls=calls) as cap, ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = [(job, arm, pool.submit(run_job, job, arm)) for job in jobs for arm in ARMS]
        for job, arm, fut in futures:
            job[0][arm] = fut.result()
    if cap.stopped:
        print(f"{cap.stopped}: the arms not sent count as failed below")

    floor = float(settings.DISCOVERY_MIN_CONVICTION)
    rows = [job[0] for job in jobs]
    for path in paths:
        print(path, json.dumps(summarise([r for r in rows if r["path"] == path], floor)))
    print("all", json.dumps(summarise(rows, floor)))
    for r in rows:
        print("row", json.dumps(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
