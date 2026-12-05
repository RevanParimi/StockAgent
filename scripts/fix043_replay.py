"""FIX-043 step 4: replay stored reports with the no-data dimensions left out.

No model call, no write. Reads `data/scores.db` (score_history) and
`data/telemetry.db` (data_health, for each run's path) read-only, recomputes
each report's composite from its stored dimension scores and weights twice
(as scored, and with the flagged dimensions left out), and counts the bands
and gate readings that change, in both directions, by path.

What counts as flagged (before FIX-043 the model wrote a sentence, not a
field):
  - "exact": a key_risks item that is the prompts' phrase
    "no real-time data for this dimension";
  - "broad": any key_risks item that contains "no real-time data" (the
    phrase in other words too), as a sensitivity row.
On the generic path a flagged dimension is left out. On the four sector paths
the phrase could mean one sub-score, so a flagged dimension is left out only
when every sub-score is 0.5 (the prompts' score for a sub-score without
data); a part-flagged one keeps its score, as FIX-043's parser does.

The gate: a report whose stored gate was not already abstaining reads
INSUFFICIENT DATA after, when fewer than half of its expected dimensions
remain scored (`decision_gate.min_dimensions_fraction`).

Self-contained on purpose: it imports no product module, so it can be piped
to production as a read-only probe (BACKLOG B-41). Prints counts and scores
only, never a ticker or a model's text.

    python scripts/fix043_replay.py [--days 30] [--scores data/scores.db]
                                    [--telemetry data/telemetry.db]
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import sqlite3

PHRASE = "no real-time data for this dimension"
BROAD = "no real-time data"
# settings.SCORE_THRESHOLDS' lower edges, highest first (a test checks they
# match the product's verdict_from_composite).
BANDS = (("STRONG BUY", 0.75), ("BUY", 0.55), ("NEUTRAL", 0.40), ("SELL", 0.20))
GATE_FLOOR = 0.5  # config.yaml decision_gate.min_dimensions_fraction (a test checks)
ABSTAIN = "INSUFFICIENT DATA"
SECTOR_PATHS = ("automobile", "banking_bfsi", "it_sector", "renewable_energy")


def band(composite: float) -> str:
    c = max(0.0, min(1.0, float(composite)))
    for name, lo in BANDS:
        if c >= lo:
            return name
    return "STRONG SELL"


def _risk_texts(output: dict) -> list[str]:
    return [str(x).strip().lower().rstrip(".") for x in (output.get("key_risks") or [])]


def is_flagged(output: dict, wording: str) -> bool:
    risks = _risk_texts(output)
    if wording == "exact":
        return PHRASE in risks
    return any(BROAD in r for r in risks)


def left_out(output: dict, path: str, wording: str) -> bool:
    """Would FIX-043 leave this stored dimension out?"""
    if output.get("error") or not is_flagged(output, wording):
        return False
    if path == "generic":
        return True
    subs = [v for v in (output.get("sub_scores") or {}).values()
            if isinstance(v, (int, float)) and not isinstance(v, bool)]
    return bool(subs) and all(v == 0.5 for v in subs)


def composite(outputs: dict, weights: dict, skip: set[str]) -> float | None:
    total = wsum = 0.0
    for name, out in outputs.items():
        if out.get("error") or name in skip:
            continue
        w = float((weights.get(name) or {}).get("weight") or 0.0)
        total += float(out.get("overall_score")) * w
        wsum += w
    return total / wsum if wsum else None


def replay_report(rep: dict, path: str, wording: str) -> dict | None:
    """One stored report before and after. None when it has no dimensions."""
    outputs = rep.get("agent_outputs") or {}
    weights = rep.get("weighted_agent_scores") or {}
    if not outputs:
        return None
    gate = rep.get("decision_gate") or {}
    expected = int(gate.get("dimensions_expected") or len(outputs))
    errored = {n for n, o in outputs.items() if o.get("error")}
    skip = {n for n, o in outputs.items() if left_out(o, path, wording)}
    before = composite(outputs, weights, set())
    after = composite(outputs, weights, skip)
    band_before = band(before) if before is not None else ABSTAIN
    already_abstained = str(gate.get("status") or "") == "abstain"
    scored_after = expected - len(errored) - len(skip)
    falls_under_half = (not already_abstained and expected > 0
                        and scored_after / expected < GATE_FLOOR)
    if falls_under_half or after is None:
        band_after = ABSTAIN
    else:
        band_after = band(after)
    return {
        "before": before, "after": after, "band_before": band_before,
        "band_after": band_after, "left_out": sorted(skip),
        "falls_under_half": falls_under_half, "expected": expected,
        "scored_after": scored_after, "already_abstained": already_abstained,
        "stored_verdict": str(rep.get("verdict") or ""),
        "model_verdict": str(rep.get("model_verdict") or "not kept"),
    }


def summarise(rows: list[tuple[str, dict]]) -> dict:
    """rows: (path, replay_report result). Counts by path."""
    out: dict = {}
    for path, r in rows:
        p = out.setdefault(path, {"reports": 0, "with a left-out dimension": 0,
                                  "dimensions left out": 0, "changes": collections.Counter(),
                                  "falls under half": 0})
        p["reports"] += 1
        if r["left_out"]:
            p["with a left-out dimension"] += 1
            p["dimensions left out"] += len(r["left_out"])
        if r["falls_under_half"]:
            p["falls under half"] += 1
        if r["band_before"] != r["band_after"]:
            p["changes"][f"{r['band_before']} -> {r['band_after']}"] += 1
    return out


def worked_example(rows: list[tuple[str, dict]], outputs_by_idx: dict, path: str) -> dict | None:
    """The report on `path` whose composite moved most, for the owner."""
    best = None
    for i, (p, r) in enumerate(rows):
        if p != path or not r["left_out"] or r["after"] is None:
            continue
        move = abs(r["before"] - r["after"])
        if best is None or move > best[0]:
            best = (move, i)
    if best is None:
        return None
    i = best[1]
    r = rows[i][1]
    outs, weights = outputs_by_idx[i]
    dims = [(n, round(float(o.get("overall_score")), 3),
             round(float((weights.get(n) or {}).get("weight") or 0.0), 3),
             "left out" if n in r["left_out"] else "errored" if o.get("error") else "kept")
            for n, o in outs.items()]
    return {"before": round(r["before"], 3), "after": round(r["after"], 3),
            "band_before": r["band_before"], "band_after": r["band_after"],
            "scored_after": f"{r['scored_after']}/{r['expected']}",
            "model_verdict": r["model_verdict"], "dimensions": dims}


def _ro(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--scores", default="data/scores.db")
    ap.add_argument("--telemetry", default="data/telemetry.db")
    args = ap.parse_args(argv)

    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=args.days)).strftime("%Y-%m-%d")
    tel = _ro(args.telemetry)
    path_of = {r["run_id"]: r["sector"] for r in tel.execute("select run_id, sector from data_health")}
    reports = []
    for r in _ro(args.scores).execute(
            "select report_json from score_history where run_at >= ?", (since,)):
        rep = json.loads(r["report_json"] or "{}")
        run_id = (rep.get("decision_gate") or {}).get("run_id") or ""
        reports.append((path_of.get(run_id, "unknown"), rep))

    print(f"FIX-043 replay: score_history since {since} ({args.days} days), {len(reports)} rows")
    for wording in ("exact", "broad"):
        rows, outputs_by_idx = [], {}
        for path, rep in reports:
            res = replay_report(rep, path, wording)
            if res is None:
                continue
            outputs_by_idx[len(rows)] = (rep.get("agent_outputs") or {},
                                         rep.get("weighted_agent_scores") or {})
            rows.append((path, res))
        print(f"\n== wording: {wording} ("
              + (f"key_risks item == {PHRASE!r}" if wording == "exact"
                 else f"key_risks item contains {BROAD!r}") + ")")
        summary = summarise(rows)
        totals = collections.Counter()
        for path in sorted(summary):
            s = summary[path]
            print(f"  {path}: reports {s['reports']}, with a left-out dimension "
                  f"{s['with a left-out dimension']}, dimensions left out "
                  f"{s['dimensions left out']}, fall under half {s['falls under half']}")
            for change, n in sorted(s["changes"].items(), key=lambda kv: -kv[1]):
                print(f"      {change}: {n}")
                totals[change] += n
        print("  all paths, band or gate changes:", dict(sorted(totals.items(), key=lambda kv: -kv[1])))
        if wording == "exact":
            for path in ("generic",) + SECTOR_PATHS:
                ex = worked_example(rows, outputs_by_idx, path)
                if ex:
                    print(f"  worked example ({path}, largest move):", json.dumps(ex))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
