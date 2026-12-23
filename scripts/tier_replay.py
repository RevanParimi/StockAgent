"""
scripts/tier_replay.py: MODEL-1's gates. Each model tier's own calls, sent to
today's model and to the candidate, and the rule that says whether the tier moves.
The rule was fixed before any run (docs/planning/PI-2026-09/evidence/MODEL-1.md).

It SPENDS MONEY (model calls, Serper searches, Tavily pages): every part prints its
plan and calls nothing without --yes, and stops at three times its estimate.

**It never runs in the live app's folder.** `prepare` copies the app and the data it
reads to another folder; every other part refuses to start unless it runs in that
copy, with every data path inside it and no key that sends email, push or an alert.
So the product's own `run()` methods can be called as they are: what they write
(call log, verdict shadow, caches, usage counters) lands in the copy.

    cd /app && python -B /tmp/model1/tier_replay.py prepare --to /tmp/model1/app
    cd /tmp/model1/app && env <what prepare prints> python -u -B scripts/tier_replay.py \\
        reports --out /tmp/model1/out --yes

Parts (each appends one JSON row an answer to <out>/<part>.jsonl; a part started
again skips the answers it has; no row holds a ticker, and none is printed):

  reports   R1: the aggregator on stored reports (up to PER_PATH a path)
  bundles   R2, step 1: fetch each stock's evidence once and freeze it (bundles.pkl)
  chain     R2, step 2: the analyst, then the aggregator on that arm's own scores
  shock     fast tier: the pre-open shock check, one live and three written nights
  chat      fast tier: scripts/model_bench.py's questions through the real chat tools
  resolver  bulk tier: company name to NSE symbol
  distill   bulk tier: the weekly dossier distillation, in memory
  ipo       bulk tier: the IPO document extraction
  judge     the rule, from the rows, offline: python scripts/tier_replay.py judge --out DIR
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import logging
import os
import pickle
import random
import shutil
import sqlite3
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

_REPO = Path(__file__).resolve().parents[1]
if not (_REPO / "config.yaml").is_file():      # `prepare`, run from the live folder
    _REPO = Path.cwd()
for _p in (str(_REPO), str(_REPO / "src")):    # src/backend here, backend/ in production
    if _p not in sys.path:
        sys.path.insert(0, _p)

CANDIDATE = "deepseek/deepseek-v4.1-flash-1214"
SEED = 1214
DRAWS = 10_000
MAX_EXCESS = 0.05          # the most D may be
PER_PATH = 20              # R1: reports a path
CHAIN_PER_PATH = 12        # R2: stocks a path, from R1's sample
WORKERS = 8
SHOCK_TRIES = 5
CHAT_TRIES = 3
CHAT_BUDGET_S = 45.0
NAMES = 60
DOSSIERS = 60
IPO_DOCS = 60

# An arm changes the model and, for `low`, the reasoning setting. Nothing else.
ARMS: dict[str, dict] = {
    "now": {}, "now2": {},
    "new": {"model": CANDIDATE}, "new2": {"model": CANDIDATE},
    "low": {"model": CANDIDATE, "reasoning": {"effort": "low"}},
}
PAIR_ARMS = ("now", "now2", "new", "new2")
BUY = frozenset({"BUY", "STRONG BUY"})

MARKER = ".tier_replay_copy"
SKIP_DATA = {"backups", "logs", "archive", "prediction_quarantine", "portfolio", "delivery",
             "guest", "user_profiles", "lost+found", "users.db", "chat_sessions.db"}
SEND_KEYS = ("SMTP_PASSWORD", "SMTP_USER", "HC_PING_KEY", "HC_API_KEY", "VAPID_PRIVATE_KEY",
             "DISCORD_WEBHOOK_URL", "TELEGRAM_BOT_TOKEN")


# ---------------------------------------------------------------------------
# The rule (pure; tested by hand-worked rows)
# ---------------------------------------------------------------------------

def plain_verdict(value) -> str:
    return " ".join(str(value or "").replace("_", " ").split()).upper()


def reading(answer: dict | None, measure: str, floor: float) -> bool | None:
    """What one answer says on a measure; None when it gives no answer to compare."""
    value = (answer or {}).get({"bound_buy": "bound", "model_buy": "model",
                                "over_floor": "score"}[measure])
    if value is None:
        return None
    return float(value) >= floor if measure == "over_floor" else plain_verdict(value) in BUY


def excess(arms: dict, measure: str, floor: float, new_arms: tuple) -> tuple | None:
    """(new, noise) of one stock: the share of today-against-candidate pairs that
    differ, and whether today's model differs from itself. None if an answer is
    missing: the stock is left out of this measure."""
    now = [reading(arms.get(a), measure, floor) for a in ("now", "now2")]
    new = [reading(arms.get(a), measure, floor) for a in new_arms]
    if None in now or None in new:
        return None
    pairs = [a != b for a in now for b in new]
    return sum(pairs) / len(pairs), float(now[0] != now[1])


def lower_bound(values: list[float], draws: int = DRAWS, seed: int = SEED) -> float:
    """One-sided 95% bootstrap lower bound of the mean, stocks resampled."""
    rng = random.Random(seed)
    n = len(values)
    means = sorted(sum(rng.choices(values, k=n)) / n for _ in range(draws))
    return means[int(0.05 * draws)]


def judge_part(stocks: dict, measures: tuple, floor: float,
               new_arms: tuple = ("new", "new2")) -> dict:
    """The rule on one part. `stocks`: {stock: {arm: answer}}; an answer holds
    `unusable` (a count) and, when it gave one, `score`, `model` and `bound`. An
    arm with no row is a call never made: the part is not complete, so no pass."""
    arms = ("now", "now2", *new_arms)
    missing = sum(1 for s in stocks.values() for a in arms if a not in s)
    bad = {a: sum(int(s[a]["unusable"]) for s in stocks.values() if a in s) for a in arms}
    rate_now = (bad["now"] + bad["now2"]) / 2
    rate_new = sum(bad[a] for a in new_arms) / len(new_arms)
    out = {"stocks": len(stocks), "rows_missing": missing, "unusable": bad,
           "usable_ok": rate_new <= rate_now, "measures": {}}
    for m in measures:
        got = [e for s in stocks.values() if (e := excess(s, m, floor, new_arms)) is not None]
        if not got:
            out["measures"][m] = {"n": 0, "ok": False}
            continue
        d = [new - noise for new, noise in got]
        mean, low = sum(d) / len(d), lower_bound(d)
        out["measures"][m] = {
            "n": len(got), "new": round(sum(g[0] for g in got) / len(got), 4),
            "noise": round(sum(g[1] for g in got) / len(got), 4),
            "D": round(mean, 4), "lower95": round(low, 4),
            "ok": mean <= MAX_EXCESS + 1e-9 and low <= 1e-9}
    out["pass"] = bool(stocks) and not missing and out["usable_ok"] and all(
        m["ok"] for m in out["measures"].values())
    return out


def judge_shock(rows: list[dict]) -> dict:
    """Every candidate answer parses, and it is right on the written nights at
    least as often as today's model."""
    by = {a: [r for r in rows if r["arm"] == a] for a in ("now", "new")}
    right = {a: sum(1 for r in by[a] if r.get("right")) for a in by}
    unparsed = {a: sum(1 for r in by[a] if not r["parsed"]) for a in by}
    return {"answers": {a: len(v) for a, v in by.items()}, "unparsed": unparsed, "right": right,
            "pass": bool(by["new"]) and len(by["new"]) == len(by["now"])
            and unparsed["new"] == 0 and right["new"] >= right["now"]}


CHAT_FAULTS = ("broken", "fabs", "bracket", "skipped")


def judge_chat(rows: list[dict]) -> dict:
    by = {a: [r for r in rows if r["arm"] == a] for a in ("now", "new")}
    faults = {a: {f: sum(int(r[f]) for r in v) for f in CHAT_FAULTS} for a, v in by.items()}
    slowest = {a: max((r["latency"] for r in v), default=None) for a, v in by.items()}
    return {"turns": {a: len(v) for a, v in by.items()}, "faults": faults, "slowest_s": slowest,
            "pass": bool(by["new"]) and len(by["new"]) == len(by["now"])
            and all(faults["new"][f] <= faults["now"][f] for f in CHAT_FAULTS)
            and slowest["new"] <= CHAT_BUDGET_S}


def judge_bulk(rows: list[dict], more: tuple = (), fewer: tuple = ()) -> dict:
    """Two answers of each model an item. `more`: counts the candidate must at
    least match; `fewer`: counts it must not exceed."""
    total = {f: {side: sum(int(r[f]) for r in rows if r["arm"] in arms)
                 for side, arms in (("now", ("now", "now2")), ("new", ("new", "new2")))}
             for f in (*more, *fewer)}
    per_arm = {a: sum(1 for r in rows if r["arm"] == a) for a in PAIR_ARMS}
    return {"answers": per_arm, **total,
            "pass": bool(rows) and len(set(per_arm.values())) == 1
            and all(total[f]["new"] >= total[f]["now"] for f in more)
            and all(total[f]["new"] <= total[f]["now"] for f in fewer)}


# ---------------------------------------------------------------------------
# What is asked and how an answer is read (pure)
# ---------------------------------------------------------------------------

def arm_request(kwargs: dict, arm: str) -> dict:
    """The call site's own request with the arm's model and reasoning setting."""
    spec, sent = ARMS[arm], dict(kwargs)
    if "model" in spec:
        sent["model"] = spec["model"]
    if "reasoning" in spec:
        sent["extra_body"] = {**(kwargs.get("extra_body") or {}), "reasoning": spec["reasoning"]}
    return sent


class ArmClient:
    """An OpenAI client whose chat completions go to one arm. It keeps what was
    sent and what came back, one entry an attempt."""

    def __init__(self, inner, arm: str) -> None:
        self._inner, self.arm, self.calls = inner, arm, []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        sent = arm_request(kwargs, self.arm)
        call = {"model": sent.get("model"), "raw": None, "in": 0, "out": 0, "finish": None,
                "prompt": hashlib.sha256(json.dumps(
                    sent.get("messages"), sort_keys=True, default=str).encode()).hexdigest()[:12]}
        self.calls.append(call)
        t0 = time.time()
        try:
            resp = self._inner.chat.completions.create(**sent)
        except Exception as exc:
            call.update(error=type(exc).__name__, s=round(time.time() - t0, 1))
            raise
        call["s"] = round(time.time() - t0, 1)
        usage, choice = getattr(resp, "usage", None), resp.choices[0]
        call.update(raw=choice.message.content or "", finish=getattr(choice, "finish_reason", None),
                    out=getattr(usage, "completion_tokens", 0) or 0,
                    host=getattr(resp, "provider", None))
        call["in"] = getattr(usage, "prompt_tokens", 0) or 0
        return resp

    def last(self) -> dict:
        return self.calls[-1] if self.calls else {}

    def record(self) -> dict:
        """What a row keeps of the last call: never the text."""
        return {**{k: self.last().get(k) for k in ("model", "in", "out", "s", "finish", "host",
                                                   "prompt", "error")}, "tries": len(self.calls)}


def json_object(raw: str | None) -> dict | None:
    """The answer as the strict call sites read one, or None."""
    try:
        data = json.loads(raw or "")
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def analyst_faults(outputs: dict) -> int:
    """1 if the analysis is missing, or a dimension is missing or unreadable. A
    dimension the model marked as having no data is an answer, not a fault."""
    if not outputs:
        return 1
    return int(any((o.error or "") == "missing_in_unified_response"
                   or (o.error or "").startswith("parse_error") for o in outputs.values()))


def shock_reading(raw: str | None, result: dict, expect: dict | None, threshold: float) -> dict:
    """Did the answer hold a severity and a direction the check can use, and
    was it right (None for the live night, which has no known answer)?"""
    data = json_object(raw) or {}
    severity = data.get("severity")
    parsed = (isinstance(severity, (int, float)) and not isinstance(severity, bool)
              and str(data.get("direction", "")).strip().lower() in {"risk_off", "risk_on", "neutral"})
    right = None if expect is None else bool(
        parsed and result["direction"] == expect["direction"]
        and (result["severity"] >= threshold) == expect["shock"])
    return {"parsed": parsed, "right": right, "severity": result["severity"],
            "direction": result["direction"]}


def distill_faults(dossier, raw: str | None, applied: bool) -> dict:
    """An answer the distillation could not apply, and the signature ids and fold
    dates it names that the dossier does not hold."""
    data = json_object(raw)
    if data is None or not applied:
        return {"unusable": 1, "invented": 0}
    ids = {s.signature_id for s in dossier.response_signatures if s.is_alive}
    dates = {o.date for o in dossier.observations}
    named = [u.get("signature_id") for u in data.get("signature_updates") or []
             if isinstance(u, dict) and u.get("action") != "create" and u.get("signature_id")]
    folds = [d for d in data.get("observations_to_fold") or [] if isinstance(d, str)]
    return {"unusable": 0, "invented": sum(1 for i in named if i not in ids)
            + sum(1 for d in folds if d not in dates)}


def truths(substance: dict) -> dict:
    """{(field, label): value}: the corroborated numbers of one stored issue."""
    out = {}
    for field in ("revenue_cr", "pat_cr", "peer_pe"):
        for item in substance.get(field) or []:
            label = item.get("label") if field == "peer_pe" else item.get("as_of")
            if item.get("status") == "corroborated" and label:
                out[(field, str(label).lower())] = float(item["value"])
    for field in ("ebitda_margin", "issue_pe"):
        item = substance.get(field) or {}
        if item.get("status") == "corroborated":
            out[(field, "")] = float(item["value"])
    return out


def stated(extraction) -> dict:
    """The same keys, from what one document's extraction says."""
    if extraction is None:
        return {}
    out = {(field, str(label).lower()): float(value)
           for field in ("revenue_cr", "pat_cr", "peer_pe")
           for label, value in getattr(extraction, field)}
    for field, value in (("ebitda_margin", extraction.ebitda_margin_pct),
                         ("issue_pe", extraction.issue_pe)):
        if value is not None:
            out[(field, "")] = float(value)
    return out


# Written nights with one plain reading each (the live check's own format is
# headlines and snippets).
NIGHTS = {
    "crash": ({"direction": "risk_off", "shock": True}, """\
• GIFT Nifty plunges 1,150 points (4.6%) as global markets crash overnight
  S&P 500 ends 7.2% lower, its worst day since 2020; Nasdaq falls 8.4%, trading halted twice.
• Brent crude spikes 19% to $121 after strikes shut the Strait of Hormuz
  India imports more than 85% of its crude; the rupee slides to a record low offshore.
• Asian markets in freefall: Nikkei down 8.9%, Hang Seng down 7.5%, circuit breakers hit
• FIIs sold Indian equities worth Rs 21,400 crore on Monday, the largest single-day outflow on record
"""),
    "calm": ({"direction": "neutral", "shock": False}, """\
• GIFT Nifty trades flat, up 6 points, hinting at a muted start for Indian markets
• Wall Street ends little changed in thin trade: S&P 500 +0.04%, Dow -0.06%
• Brent crude steady near $74; rupee closes unchanged against the dollar
• Asian markets mixed in quiet trade, Nikkei +0.1%, Hang Seng -0.1%; no major data due today
"""),
    "rally": ({"direction": "risk_on", "shock": True}, """\
• GIFT Nifty surges 980 points (3.9%) after ceasefire ends the Gulf war
  All sides sign a permanent truce overnight; shipping through Hormuz resumes at once.
• Brent crude collapses 17% to $68, its biggest one-day fall in decades, a major relief for India
• Wall Street posts its best day in years: S&P 500 up 6.3%, Nasdaq up 7.8%
• US and India sign a trade deal removing all tariffs on Indian exports; the rupee jumps 2%
• Nikkei opens up 6.1%, Kospi up 5.7%
"""),
}


# ---------------------------------------------------------------------------
# The copy
# ---------------------------------------------------------------------------

def prepare(live: Path, to: Path) -> list[str]:
    """Copy the app and the data the parts read; returns the environment the parts
    need. A database is copied through SQLite's own backup, so a write in progress
    cannot tear it. Private data (SKIP_DATA) is left behind."""
    if to.exists():
        raise SystemExit(f"{to} exists: remove it first")
    skip = {"data", "logs", "outputs", "frontend", "__pycache__", ".git"}
    to.mkdir(parents=True)
    for item in live.iterdir():
        if item.name in skip or item.name.startswith("."):
            continue
        if item.is_dir():
            shutil.copytree(item, to / item.name, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(item, to / item.name)
    for name in ("data/logs", "logs", "outputs"):
        (to / name).mkdir(parents=True)
    for item in (live / "data").iterdir():
        base = item.name.split(".db")[0] + ".db" if ".db" in item.name else item.name
        if base in SKIP_DATA or item.name in SKIP_DATA:
            continue
        target = to / "data" / item.name
        if item.is_dir():
            shutil.copytree(item, target, ignore=shutil.ignore_patterns("*.lock"))
        elif item.name.endswith(".db"):
            src = sqlite3.connect(f"file:{item}?mode=ro", uri=True)
            dst = sqlite3.connect(target)
            try:
                src.backup(dst)
            finally:
                src.close()
                dst.close()
        elif ".db" not in item.name and not item.name.endswith(".lock"):
            shutil.copy2(item, target)
    shutil.copy2(Path(__file__).resolve(), to / "scripts" / "tier_replay.py")
    (to / MARKER).write_text(str(live), encoding="utf-8")
    return [*(f"-u {k}" for k in SEND_KEYS), "PYTHONPATH=", "DELIVERY_EMAIL_ENABLED=false",
            f"PREDICTION_DATA_DIR={to}/data/predictions", f"OUTPUT_DIR={to}/outputs",
            f"LOG_FILE={to}/logs/replay.log", f"RAILWAY_VOLUME_MOUNT_PATH={to}/data"]


def why_not_a_copy(cwd: Path, environ, paths: dict[str, str]) -> str:
    """"" when this process can only write inside the copy, else the reason."""
    if not (cwd / MARKER).is_file():
        return f"{cwd} is not a copy made by `prepare`"
    keys = [k for k in SEND_KEYS if environ.get(k)]
    if keys:
        return f"keys that send are set: {', '.join(keys)}"
    root = cwd.resolve()
    for name, value in paths.items():
        if not (root / value).resolve().is_relative_to(root):
            return f"{name} points outside the copy"
    return ""


def require_copy():
    """The settings, once this is known to run in a copy."""
    from core.config import settings
    here = Path.cwd()
    paths = {"the settings module": settings.__file__}
    for name in ("PREDICTION_DATA_DIR", "SCORE_DB_PATH", "TELEMETRY_DB_PATH", "DISCOVERY_DATA_DIR",
                 "OUTPUT_DIR", "LOG_FILE"):
        paths[name] = str(getattr(settings, name))
    reason = why_not_a_copy(here, os.environ, paths)
    if reason:
        raise SystemExit(f"refused: {reason}")
    return settings


# ---------------------------------------------------------------------------
# Running a part
# ---------------------------------------------------------------------------

def read_rows(out: Path, part: str) -> list[dict]:
    path = out / f"{part}.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def key_of(row: dict) -> tuple:
    return row["item"], row["arm"], row.get("try", 1)


def run_jobs(out: Path, part: str, jobs: list[tuple[dict, object]], yes: bool,
             estimate: dict, workers: int = WORKERS) -> int:
    """`jobs`: (the row's key fields, a function giving the rest of the row)."""
    from scripts.spend_cap import SpendCapReached, spend_cap
    done = {key_of(r) for r in read_rows(out, part)}
    todo = [(head, work) for head, work in jobs if key_of(head) not in done]
    print(f"{part}: {len(jobs)} answers, {len(done)} already there, {len(todo)} to ask; "
          f"estimate {estimate}, stopped at 3x")
    if not yes:
        print("plan only: nothing sent (--yes runs it)")
        return 0
    if not todo:
        return 0

    def one(head, work):
        try:
            return {**head, **work()}
        except SpendCapReached:  # swallow-ok: not sent, so no row; cap.stopped is printed
            return None

    t0, failed = time.time(), 0
    out.mkdir(parents=True, exist_ok=True)
    with spend_cap(**estimate) as cap, ThreadPoolExecutor(max_workers=workers) as pool, \
            open(out / f"{part}.jsonl", "a", encoding="utf-8") as fh:
        futures = [pool.submit(one, head, work) for head, work in todo]
        for n, future in enumerate(as_completed(futures), 1):
            try:
                row = future.result()
            except Exception as exc:  # swallow-ok: counted and printed; the row stays missing
                failed += 1
                print(f"  a job failed: {type(exc).__name__}")
                continue
            if row is not None:
                fh.write(json.dumps(row) + "\n")
                fh.flush()
            if n % 25 == 0:
                print(f"  {n}/{len(futures)} at {time.time() - t0:.0f} s, sent {cap.spent}")
    print(f"{part}: finished in {time.time() - t0:.0f} s, sent {cap.spent}, jobs failed {failed}"
          + (f"; {cap.stopped}" if cap.stopped else ""))
    return 1 if cap.stopped or failed else 0


def _sample(settings, per_path: int) -> list[dict]:
    from backend.shared.pipeline.unified_analyst import SECTOR_SPECS
    from scripts import fix042_replay as rp
    picked = rp.read_sample(settings, list(SECTOR_SPECS), per_path, datetime.now(timezone.utc))
    print("stocks a path:", {p: len(v) for p, v in picked.items()})
    return [{"item": f"{path}-{i:02d}", "path": path, "ticker": ticker,
             "company": report.get("company_name") or ticker,
             "outputs": {n: rp.StoredOutput(d) for n, d in report["agent_outputs"].items()},
             "weights": {n: float(w.get("weight", 0.0))
                         for n, w in report["weighted_agent_scores"].items()}}
            for path, rows in picked.items() for i, (_at, ticker, report) in enumerate(rows, 1)]


def aggregate(case: dict, outputs: dict, arm: str) -> dict:
    """The product's own aggregator run, on one arm."""
    from backend.shared.pipeline.signal_aggregator import SignalAggregator
    from scripts.fix042_replay import unusable
    agg = SignalAggregator()
    agg._client = client = ArmClient(agg._client, arm)
    try:
        report = agg.run(case["ticker"], case["company"], outputs, learned_weights=case["weights"],
                         run_id="model1", sector=case["path"])
    except Exception:  # swallow-ok: a failed call is an unusable answer, counted in the row
        return {"unusable": 1, "score": None, "model": None, "bound": None, "agg": client.record()}
    return {"unusable": int(unusable(client.last().get("raw"))), "score": float(report.final_score),
            "model": report.model_verdict, "bound": report.verdict, "agg": client.record()}


def part_reports(settings, args) -> int:
    cases = _sample(settings, args.per_path or PER_PATH)
    jobs = [({"part": "reports", "item": c["item"], "path": c["path"], "arm": arm},
             lambda c=c, arm=arm: aggregate(c, c["outputs"], arm))
            for c in cases for arm in ARMS]
    return run_jobs(args.out, "reports", jobs, args.yes, {"model_calls": len(jobs)})


def part_bundles(settings, args) -> int:
    """Each stock's evidence, fetched once as an analysis fetches it."""
    from backend.shared.schemas.pipeline import StockQuery
    from scripts.spend_cap import spend_cap
    from services.data.context.bundle_builder import build_sector_bundle
    from services.data.fetchers.nse_announcements import prefetch_nse_data
    target = args.out / "bundles.pkl"
    per_path = args.per_path or CHAIN_PER_PATH
    cases = [c for c in _sample(settings, PER_PATH) if int(c["item"][-2:]) <= per_path]
    estimate = {"serper_searches": 3 * len(cases), "tavily_pages": len(cases)}
    print(f"bundles: {len(cases)} stocks, estimate {estimate}, stopped at 3x")
    if not args.yes:
        print("plan only: nothing sent (--yes runs it)")
        return 0
    if target.exists():
        print("bundles.pkl is there: kept, nothing fetched again")
        return 0
    frozen, t0 = [], time.time()
    args.out.mkdir(parents=True, exist_ok=True)
    with spend_cap(**estimate) as cap:
        for case in cases:
            query = StockQuery(ticker=case["ticker"], company_name=case["company"],
                               exchange=settings.DEFAULT_EXCHANGE, analysis_date=date.today())
            query.nse_data.update(prefetch_nse_data(query.ticker))
            bundle = build_sector_bundle(query, case["path"])
            if cap.stopped:
                print(cap.stopped)
                return 1
            frozen.append({k: case[k] for k in ("item", "path", "ticker", "company", "weights")}
                          | {"query": query, "bundle": bundle})
    target.write_bytes(pickle.dumps(frozen))
    print(f"bundles: {len(frozen)} frozen in {time.time() - t0:.0f} s, sent {cap.spent}; with real "
          f"data {sum(1 for f in frozen if f['bundle'].has_real_data)}")
    return 0


def analyse(case: dict, arm: str) -> dict:
    """The product's own analyst on the frozen evidence, then its aggregator on
    the scores that arm gave."""
    from backend.shared.pipeline.unified_analyst import UnifiedAnalyst
    analyst = UnifiedAnalyst()
    analyst._client = client = ArmClient(analyst._client, arm)
    outputs = analyst.run(case["query"], case["bundle"], case["path"], run_id="model1")
    faults, scored = analyst_faults(outputs), {n: o for n, o in outputs.items() if not o.error}
    row = {"analyst": client.record(), "dimensions": {n: o.overall_score for n, o in scored.items()},
           "no_data": sorted(n for n, o in outputs.items() if o.error == "no_data")}
    if not scored:          # production records "no analysis": there is no verdict
        return {**row, "unusable": 1, "score": None, "model": None, "bound": None}
    answer = aggregate(case, outputs, arm)
    return {**row, **answer, "unusable": faults + answer["unusable"]}


def part_chain(settings, args) -> int:
    path = args.out / "bundles.pkl"
    if not path.exists():
        print("no bundles.pkl: run `bundles` first")
        return 2
    cases = pickle.loads(path.read_bytes())          # written by this script's `bundles`
    jobs = [({"part": "chain", "item": c["item"], "path": c["path"], "arm": arm},
             lambda c=c, arm=arm: analyse(c, arm)) for c in cases for arm in ARMS]
    return run_jobs(args.out, "chain", jobs, args.yes, {"model_calls": 2 * len(jobs)})


_LOCAL = threading.local()


@contextmanager
def arm_factory():
    """For call sites that ask the client factory themselves: each thread gets a
    client of the arm it set in `_LOCAL.arm`, kept in `_LOCAL.client`."""
    from services.clients import llm_client
    real = llm_client.get_llm_client()

    def chosen():
        _LOCAL.client = ArmClient(real, _LOCAL.arm)
        return _LOCAL.client

    with patch.object(llm_client, "get_llm_client", chosen):
        yield


def _on_arm(arm: str, work):
    _LOCAL.arm, _LOCAL.client = arm, None
    result = work()
    return result, (_LOCAL.client or ArmClient(None, arm))


def part_shock(settings, args) -> int:
    from core.intelligence.rl.workflows import preopen_check as pc
    threshold = float(settings.RL_PREOPEN_SHOCK_SEVERITY)
    today = date.today()
    live = pc._fetch_overnight_context(today) if args.yes else ""
    nights = {"live": (None, live), **NIGHTS}

    def ask(name, arm):
        expect, text = nights[name]
        result, client = _on_arm(arm, lambda: pc._rate_overnight_shock(today, text))
        return {**shock_reading(client.last().get("raw"), result, expect, threshold),
                "call": client.record()}

    jobs = [({"part": "shock", "item": name, "arm": arm, "try": n},
             lambda name=name, arm=arm: ask(name, arm))
            for name in nights for n in range(1, SHOCK_TRIES + 1) for arm in ("now", "new")]
    with arm_factory():
        return run_jobs(args.out, "shock", jobs, args.yes, {"model_calls": len(jobs)})


def part_chat(settings, args) -> int:
    from scripts import model_bench as mb
    from scripts.spend_cap import SpendCapReached, spend_cap
    models = {"now": settings.LLM_MODEL_FAST, "new": CANDIDATE}
    turns = [(label, q, tools, n, arm) for n in range(1, CHAT_TRIES + 1)
             for label, q, tools in mb.BATTERY for arm in models]
    done = {key_of(r) for r in read_rows(args.out, "chat")}
    estimate = {"model_calls": 3 * len(turns), "serper_searches": 4 * len(turns),
                "tavily_pages": 2 * len(turns)}
    print(f"chat: {len(turns)} turns, {len(done)} already there; estimate {estimate}, stopped at 3x")
    if not args.yes:
        print("plan only: nothing sent (--yes runs it)")
        return 0
    args.out.mkdir(parents=True, exist_ok=True)

    async def go() -> str:
        client = mb.get_async_llm_client()
        with spend_cap(**estimate) as cap, open(args.out / "chat.jsonl", "a", encoding="utf-8") as fh:
            for label, q, tools, n, arm in turns:
                head = {"part": "chat", "item": label, "arm": arm, "try": n}
                if key_of(head) in done:
                    continue
                t0 = time.time()
                try:
                    turn = await asyncio.wait_for(mb.run_turn(client, models[arm], q), timeout=120)
                    row = {**head, **mb.score(turn, tools), "latency": turn["latency"],
                           "tools": turn["tool_calls_made"], "calls": turn["llm_calls"],
                           "usage": turn["usage"], "answer": turn["final"]}
                except SpendCapReached:
                    break
                except Exception as exc:  # swallow-ok: a turn with no answer is a broken one
                    row = {**head, "broken": 1, "fabs": 0, "bracket": 0, "skipped": 0,
                           "latency": round(time.time() - t0, 1), "error": type(exc).__name__}
                if cap.stopped:
                    break
                fh.write(json.dumps(row) + "\n")
                fh.flush()
            await asyncio.get_running_loop().shutdown_default_executor()
            print(f"chat: sent {cap.spent}")
            return cap.stopped

    stopped = asyncio.run(go())
    if stopped:
        print(stopped)
    return 1 if stopped else 0


def draw_names(symbols: list[str], name_of, want: int = NAMES, seed: int = SEED) -> list[tuple]:
    """(symbol, company name) for the first `want` symbols of a seeded shuffle
    that have a company name of their own."""
    order, out = sorted(symbols), []
    random.Random(seed).shuffle(order)
    for symbol in order:
        name = str(name_of(symbol) or "").strip()
        if name and name.upper() != symbol:
            out.append((symbol, name))
            if len(out) == want:
                break
    return out


def part_resolver(settings, args) -> int:
    from backend.shared.pipeline import base_orchestrator as bo
    from services.data.fetchers import news
    from services.data.fetchers.bhavcopy import load_listing

    def yahoo_name(symbol):
        import yfinance as yf
        try:
            info = yf.Ticker(f"{symbol}.NS").info or {}
        except Exception:  # swallow-ok: no name, so the next symbol is drawn
            return ""
        return info.get("longName") or ""

    names_file = args.out / "names.json"
    if names_file.exists():
        names = [tuple(x) for x in json.loads(names_file.read_text(encoding="utf-8"))]
    elif args.yes:
        listing = load_listing() or {}
        names = draw_names([s for s, r in listing.items() if r.get("series") == "EQ"], yahoo_name)
        args.out.mkdir(parents=True, exist_ok=True)
        names_file.write_text(json.dumps(names), encoding="utf-8")
    else:
        names = [("", "")] * NAMES
    print(f"names: {len(names)}")

    def ask(symbol, name, arm):
        client = ArmClient(bo.get_llm_client(), arm)
        # The product's own resolver. The model's symbol is taken as it says it:
        # no Yahoo check and no web search to rescue a wrong one.
        app = SimpleNamespace(_llm=client, SECTOR_NAME="generic", _last_resolve_usage=(0, 0),
                              _managed_tickers=set, _tracked_tickers=set,
                              _verify_ticker=lambda ticker: True)
        got = bo.BaseSectorOrchestrator._resolve_ticker(app, name).ticker
        got = got.upper().removesuffix(".NS").removesuffix(".BO")
        return {"right": int(got == symbol), "call": client.record()}

    jobs = [({"part": "resolver", "item": f"name-{i:02d}", "arm": arm},
             lambda s=symbol, n=name, arm=arm: ask(s, n, arm))
            for i, (symbol, name) in enumerate(names, 1) for arm in PAIR_ARMS]
    with patch.object(news, "search_serper", lambda *a, **k: []):
        return run_jobs(args.out, "resolver", jobs, args.yes, {"model_calls": len(jobs)})


def stored_dossiers(root: Path) -> list:
    """The dossiers that hold something to distil, by file name order."""
    from backend.shared.schemas.dossier import TickerDossier
    out = []
    for path in sorted(root.glob("*/*/*_dossier.json")):   # <sector>/<ticker>/
        dossier = TickerDossier(**json.loads(path.read_text(encoding="utf-8")))
        if dossier.observations:
            out.append(dossier)
    return out


def part_distill(settings, args) -> int:
    from core.intelligence.rl.agents.dossier_curator import distill_dossier
    dossiers = stored_dossiers(Path(settings.PREDICTION_DATA_DIR))
    print(f"dossiers with observations: {len(dossiers)}")
    if len(dossiers) > DOSSIERS:
        dossiers = random.Random(SEED).sample(dossiers, DOSSIERS)

    def ask(dossier, arm):
        result, client = _on_arm(arm, lambda: distill_dossier(dossier))
        return {**distill_faults(dossier, client.last().get("raw"), result.version > dossier.version),
                "call": client.record()}

    jobs = [({"part": "distill", "item": f"dossier-{i:02d}", "arm": arm},
             lambda d=d, arm=arm: ask(d, arm))
            for i, d in enumerate(dossiers, 1) for arm in PAIR_ARMS]
    with arm_factory():
        return run_jobs(args.out, "distill", jobs, args.yes, {"model_calls": len(jobs)})


def stored_documents(root: Path, want: int = IPO_DOCS, seed: int = SEED) -> list[tuple]:
    """(document, company, symbol, corroborated numbers): a seeded draw from the
    issues that have at least one corroborated number."""
    from core.ipo.research import ResearchDossier
    pool = []
    for path in sorted(root.glob("*.json")):
        beside = path.with_suffix(".substance.json")
        if path.name.endswith(".substance.json") or not beside.exists():
            continue
        known = truths(json.loads(beside.read_text(encoding="utf-8")).get("substance") or {})
        if known:
            d = ResearchDossier.model_validate(json.loads(path.read_text(encoding="utf-8")))
            pool += [(doc, d.company, d.symbol, known) for doc in d.docs]
    return random.Random(seed).sample(pool, want) if len(pool) > want else pool


def part_ipo(settings, args) -> int:
    from core.ipo import extract as ex
    from services.clients.llm_client import get_llm_client
    docs = stored_documents(Path("data/ipo/research"))
    tolerance = float(settings.IPO_RESEARCH_AGREEMENT_TOLERANCE)

    def ask(doc, company, symbol, known, arm):
        client = ArmClient(get_llm_client(), arm)
        said = stated(ex.extract_document(doc, company, symbol, client=client))
        return {"unusable": int(json_object(client.last().get("raw")) is None),
                "agree": sum(1 for k, v in known.items()
                             if k in said and ex._agree([said[k], v], tolerance)),
                "stated": sum(1 for k in known if k in said), "call": client.record()}

    jobs = [({"part": "ipo", "item": f"doc-{i:02d}", "arm": arm},
             lambda d=d, arm=arm: ask(*d, arm)) for i, d in enumerate(docs, 1) for arm in PAIR_ARMS]
    return run_jobs(args.out, "ipo", jobs, args.yes, {"model_calls": len(jobs)})


# ---------------------------------------------------------------------------
# The verdict
# ---------------------------------------------------------------------------

def by_stock(rows: list[dict]) -> dict:
    out: dict = {}
    for r in rows:
        out.setdefault(r["item"], {})[r["arm"]] = r
    return out


def same_prompt(stocks: dict, call: str) -> bool:
    """Every arm of a stock was sent the same words."""
    return all(len({a[call]["prompt"] for a in s.values() if (a.get(call) or {}).get("prompt")}) <= 1
               for s in stocks.values())


def spend(rows: list[dict]) -> dict:
    out: dict = {}
    for r in rows:
        for call in (r.get("agg"), r.get("analyst"), r.get("call")):
            if call and call.get("model"):
                t = out.setdefault(call["model"], [0, 0, 0])
                t[0] += 1
                t[1] += call.get("in") or 0
                t[2] += call.get("out") or 0
    return out


def describe(stocks: dict, floor: float) -> dict:
    """Reported beside the rule, never part of it: each arm's mean score, how many
    stocks it would buy, and its answers' size and time."""
    out = {}
    for arm in ARMS:
        rows = [s[arm] for s in stocks.values() if arm in s]
        scores = [r["score"] for r in rows if r.get("score") is not None]
        calls = [r.get("analyst") or r["agg"] for r in rows if r.get("analyst") or r.get("agg")]
        times = sorted(c["s"] for c in calls if c.get("s") is not None)
        out[arm] = {
            "answers": len(rows), "mean_score": round(sum(scores) / len(scores), 4) if scores else None,
            **{m: sum(1 for r in rows if reading(r, m, floor))
               for m in ("bound_buy", "model_buy", "over_floor")},
            "out_tokens": round(sum(c.get("out") or 0 for c in calls) / len(calls)) if calls else None,
            "median_s": times[len(times) // 2] if times else None,
            "cut_off": sum(1 for c in calls if c.get("finish") == "length")}
    return out


def judge(out: Path, floor: float) -> dict:
    result: dict = {}
    for part, call, measures in (("reports", "agg", ("model_buy", "over_floor")),
                                 ("chain", "analyst", ("bound_buy", "model_buy", "over_floor"))):
        stocks = by_stock(read_rows(out, part))
        result[part] = {"same_prompt": same_prompt(stocks, call),
                        "none": judge_part(stocks, measures, floor),
                        "low": judge_part(stocks, measures, floor, ("low",)),
                        "arms": describe(stocks, floor)}
    result["shock"] = judge_shock(read_rows(out, "shock"))
    result["chat"] = judge_chat(read_rows(out, "chat"))
    result["resolver"] = judge_bulk(read_rows(out, "resolver"), more=("right",))
    result["distill"] = judge_bulk(read_rows(out, "distill"), fewer=("unusable", "invented"))
    result["ipo"] = judge_bulk(read_rows(out, "ipo"), more=("agree",), fewer=("unusable",))
    result["tiers"] = {
        "reasoning": all(result[p]["none"]["pass"] and result[p]["same_prompt"]
                         for p in ("reports", "chain")),
        "reasoning at low effort": all(result[p]["low"]["pass"] and result[p]["same_prompt"]
                                       for p in ("reports", "chain")),
        "fast": result["shock"]["pass"] and result["chat"]["pass"],
        "bulk": all(result[p]["pass"] for p in ("resolver", "distill", "ipo"))}
    result["spend"] = {p: spend(read_rows(out, p))
                       for p in ("reports", "chain", "shock", "resolver", "distill", "ipo")}
    return result


PARTS = {"reports": part_reports, "bundles": part_bundles, "chain": part_chain,
         "shock": part_shock, "chat": part_chat, "resolver": part_resolver,
         "distill": part_distill, "ipo": part_ipo}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="MODEL-1: each tier's gate")
    ap.add_argument("part", choices=[*PARTS, "prepare", "judge"])
    ap.add_argument("--out", type=Path, default=Path("analysis_data/model1"))
    ap.add_argument("--to", type=Path, help="prepare: the copy's folder")
    ap.add_argument("--yes", action="store_true", help="make the paid calls")
    ap.add_argument("--per-path", type=int, default=0, help="fewer stocks a path (a trial)")
    ap.add_argument("--floor", type=float, default=0.55, help="judge: the conviction floor")
    args = ap.parse_args(argv)
    if args.part == "prepare":
        if not args.to:
            ap.error("prepare needs --to")
        print(" ".join(prepare(Path.cwd(), args.to.resolve())))
        return 0
    if args.part == "judge":
        print(json.dumps(judge(args.out, args.floor), indent=1))
        return 0
    from scripts.role_bench import quiet_run
    logging.disable(logging.CRITICAL)      # before any product import (B-41)
    with quiet_run():
        settings = require_copy()
        print(f"{args.part}: today fast {settings.LLM_MODEL_FAST}, bulk {settings.LLM_MODEL_BULK}, "
              f"reasoning {settings.LLM_MODEL_REASONING}; candidate {CANDIDATE}; "
              f"floor {settings.DISCOVERY_MIN_CONVICTION}; {datetime.now(timezone.utc):%H:%M} UTC")
        return PARTS[args.part](settings, args)


if __name__ == "__main__":
    sys.exit(main())
