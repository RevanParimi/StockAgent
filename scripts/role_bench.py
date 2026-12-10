"""
PR-012: choose each user-facing model role's model from a bench on our own data.

Extends scripts/reasoning_bench.py's way (fixed inputs, deterministic scores, no model
judge) to the three roles a reader sees. Each role runs the product's own prompt and is
scored by the product's own checks, so a model is measured by what production would
show or act on:

  explain  one sentence about the company for a purchase, and one warning sign
           (PR-007: core/portfolio/explain.py; check_company_sentence)
  events   one company's items read into events (PR-006: the classifier prompt,
           parsed and checked by core/events/classify.classify_items)
  brief    the morning brief's summary and overnight notes (PR-008:
           core/delivery/brief.py; _check_narration)

Measures per model and role: valid JSON (the answer as returned parses as one JSON
object), shown (production's own parse and checks accept it), grounding violations (a
figure, in digits or in words, that no input has; disqualifying), banned-word rate,
facts cited per answer (distinct input figures used), length, latency, and cost at
OpenRouter's prices read on the bench date. For events, against the labelled set: the
items a model calls "high negative" that the set does not, the set's "high negative"
items it misses, routine items it calls "high negative", and label agreement.

The decision rule, fixed by the card before any run, per role: a model qualifies with
zero grounding violations (and, for events, zero routine items called "high negative",
and no more false "high negative" labels than today's model: each one can sell a
holding); of those, the cheapest per answered call whose quality is within 10% of the
best qualifying model's wins. Quality: explain, the owner's blind score (1 to 5, "would
I agree with this?") on 10 inputs; events, agreement with the labelled set; brief, the
share of answers shown. When no model qualifies, or the best quality is the bottom of
its scale, the role keeps its current model. (Stage 1's fresh review, R1 to R5.)

Never part of the hermetic suite: `run` spends money, so it runs at the owner's word
and makes no further call once its spend reaches --max-usd (one call may cross it);
--estimate-usd sets that cap at three times the estimate instead (HARNESS-4).
It runs where the key is, in production, and writes nothing there but its --out
folder (BACKLOG B-41's guard, `quiet_run`). `sheet` and `decide` take --inputs when
the run's inputs file is elsewhere (a run copied back): it must be the same inputs.

  python scripts/role_bench.py run --inputs analysis_data/pr012/inputs.json --max-usd 3
  python scripts/role_bench.py sheet --run analysis_data/pr012/run-<date>
  python scripts/role_bench.py decide --run analysis_data/pr012/run-<date> \
      --labels analysis_data/pr012/labels.json --scores analysis_data/pr012/scores.json

Inputs (scripts/role_bench_collect.py writes them, read-only, in production):
  {"version": 1, "collected_at": "...",
   "explain": [{"id", "symbol", "why_lines": [...], "risk_lines": [...]}],
   "events":  [{"id", "symbol", "company", "items": [<SourceItem fields>]}],
   "brief":   [{"id", "facts", "has_items"}]}
Labels, written before any model output is seen:
  {"version": 1, "labelled_by": "...", "labelled_at": "...",
   "items": {"<source_id>": {"about_company": true, "direction": "negative",
                             "materiality": "high", "routine": false}}}
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import random
import re
import sys
import time
import warnings
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
for _p in (str(REPO), str(REPO / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

ROLES = ("explain", "events", "brief")
# The candidates (card PR-012): the three tiers and DeepSeek V4 Pro. GLM-5.3 is
# left out: its reasoning cannot be switched off (config.yaml llm:, 22 Oct 2026), and
# every call site runs with reasoning off.
CANDIDATES = (
    "deepseek/deepseek-v4-flash",          # the bulk tier
    "xiaomi/mimo-v2.6-pro",                # the reasoning tier
    "deepseek/deepseek-v4.1-flash-1017",   # the fast tier
    "deepseek/deepseek-v4-pro",
)
BLIND_INPUTS = 10              # explanations the owner scores, per model
BLIND_SCALE = (1, 5)
UNSHOWN_SCORE = 1              # an answer production would not show scores the lowest
QUALITY_MARGIN = 0.10          # within 10% of the best
MIN_LABELLED = 40              # the labelled set (card, 24 Oct 2026)
MIN_ROUTINE = 10
HIGH_NEGATIVE = ("negative", "high")
PRICES_URL = "https://openrouter.ai/api/v1/models"

# The product's own call settings for each role (explain.py, classify.py, brief.py).
# one_try: explain and brief call with max_retries=0 (explain._call_model,
# brief._call_narrator); the event classifier keeps the client's retries
# (classify._call_llm), so a transient error is retried there as in production.
CALL = {
    "explain": {"temperature": 0.2, "max_tokens": 400, "timeout": 45, "one_try": True},
    "events": {"temperature": 0.1, "max_tokens": 1800, "timeout": 120, "one_try": False},
    "brief": {"temperature": None, "max_tokens": 400, "timeout": 45,   # None: llm.temperature
              "one_try": True},
}
# The bottom of each role's quality scale: a best quality there tells no model apart
# (every answer unshown, or every blind score "no"), so the role keeps today's model.
QUALITY_FLOOR = {"explain": float(UNSHOWN_SCORE), "events": 0.0, "brief": 0.0}


# -- Pure scoring ------------------------------------------------------------------------

def digest(value) -> str:
    """sha256 of the canonical JSON of `value`: one input set, one digest."""
    text = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def strict_json(raw) -> bool:
    """The answer as returned is one JSON object: no fences, no prose, no repair."""
    try:
        return isinstance(json.loads((raw or "").strip()), dict)
    except (TypeError, ValueError):
        return False


def grounding_violations(text: str, source: str) -> list[str]:
    """The figures of `text`, in digits or in words, that `source` does not have."""
    from core.portfolio.cases import ungrounded
    from core.portfolio.plain_words import ungrounded_words
    if not isinstance(text, str) or not text.strip():
        return []
    return ungrounded(text, source) + ungrounded_words(text, source)


def facts_cited(text: str, source: str) -> int:
    """How many distinct figures of `source` `text` uses (value and unit)."""
    from core.portfolio.cases import figures
    if not isinstance(text, str):
        return 0
    have = {(v, u) for v, u, _ in figures(source)}
    return len({(v, u) for v, u, _ in figures(text) if (v, u) in have})


def _texts_measures(texts: list[str], source: str, *, advice: bool = False) -> dict:
    from core.portfolio.plain_words import banned_in
    out = {"texts": 0, "grounding": 0, "banned": 0, "facts": 0, "chars": 0, "ungrounded": []}
    for text in texts:
        if not isinstance(text, str) or not text.strip():
            continue
        text = " ".join(text.split())
        missing = grounding_violations(text, source)
        out["texts"] += 1
        out["grounding"] += len(missing)
        out["ungrounded"] += missing
        out["banned"] += bool(banned_in(text) or (advice and re.search(r"(?i)\badvi[cs]e\b", text)))
        out["facts"] += facts_cited(text, source)
        out["chars"] += len(text)
    return out


def explain_prompt(case: dict) -> tuple[str, str]:
    """(system, user) exactly as production drafts a purchase's company sentence."""
    from types import SimpleNamespace

    from core.portfolio.explain import SYSTEM_TRADE, CompanyFacts, trade_prompt
    facts = CompanyFacts(list(case["why_lines"]), list(case.get("risk_lines") or []))
    return SYSTEM_TRADE, trade_prompt(SimpleNamespace(symbol=case["symbol"]), facts,
                                      needs_risk=True)


def score_explain(raw: str, case: dict) -> dict:
    """One purchase's answer, by production's parse (`_answer`) and checks
    (`check_company_sentence`): shown only when every asked sentence passes."""
    from core.portfolio.explain import _answer
    from core.portfolio.plain_words import check_company_sentence
    why, risk = list(case["why_lines"]), list(case.get("risk_lines") or [])
    source = "\n".join(why + risk)
    keys = ["reason"] + (["risk"] if risk else [])
    row = {"json_ok": strict_json(raw), "parsed": False, "shown": False, "problems": [],
           "answer": {}}
    try:
        data = _answer(raw)
        row["parsed"] = True
    except (ValueError, TypeError):
        data = {}
    texts = [data.get(k) for k in keys]
    row["answer"] = {k: " ".join(str(data[k]).split()) for k in keys
                     if isinstance(data.get(k), str)}
    row["problems"] = [p for p in (check_company_sentence(data.get(k), source, k) for k in keys) if p]
    row["shown"] = row["parsed"] and not row["problems"]
    row.update(_texts_measures(texts, source))
    return row


def event_violations(what: str, source: str) -> list[str]:
    """The numbers a stored event's sentence has that its item does not: a figure
    of any length compared by value (the item's unit may be left out, as the
    classifier allows), and a number written as a word. The classifier itself
    checks only figures of two or more digits."""
    from core.portfolio.cases import figures
    from core.portfolio.plain_words import ungrounded_words
    have = {v for v, _, _ in figures(source)}
    return [shown for v, _, shown in figures(what) if v not in have] + ungrounded_words(what, source)


def events_prompt(case: dict) -> tuple[str, str]:
    from core.config.prompts.shared.company_events import (
        COMPANY_EVENTS_SYSTEM_PROMPT, COMPANY_EVENTS_USER_TEMPLATE)
    from core.events.classify import _item_lines
    return COMPANY_EVENTS_SYSTEM_PROMPT, COMPANY_EVENTS_USER_TEMPLATE.format(
        company=case.get("company") or case["symbol"], symbol=case["symbol"],
        items=_item_lines(source_items(case)))


def source_items(case: dict) -> list:
    from core.events.sources import SourceItem
    return [SourceItem(**item) for item in case["items"]]


def label_counts(predicted: dict, unrelated: set, labels: dict, ids: list[str]) -> dict:
    """The labelled set's measures for one event set. `predicted` is
    {source_id: (direction, materiality)} of the events production would store,
    `unrelated` the ids judged not about the company; an item the model dropped
    or broke has no label. Only `ids` that `labels` holds are counted."""
    out = {"labelled": 0, "agree": 0, "false_high_negative": 0, "missed_high_negative": 0,
           "routine_high_negative": 0, "false_ids": [], "missed_ids": [], "routine_ids": []}
    for sid in ids:
        label = labels.get(sid)
        if not label:
            continue
        out["labelled"] += 1
        about = label.get("about_company", True) is not False
        want = (str(label.get("direction", "")).lower(), str(label.get("materiality", "")).lower())
        got = predicted.get(sid)
        label_hn = about and want == HIGH_NEGATIVE
        model_hn = got == HIGH_NEGATIVE
        if not about:
            out["agree"] += sid in unrelated
        else:
            out["agree"] += got == want
        if model_hn and not label_hn:
            out["false_high_negative"] += 1
            out["false_ids"].append(sid)
        if label_hn and not model_hn:
            out["missed_high_negative"] += 1
            out["missed_ids"].append(sid)
        if model_hn and label.get("routine"):
            out["routine_high_negative"] += 1
            out["routine_ids"].append(sid)
    return out


def score_events(raw: str, case: dict, labels: dict | None = None) -> dict:
    """One event set's answer, replayed through production's classifier: what it
    would store, drop as ungrounded (an item it does not have, or a figure its
    item does not have) or reject as invalid."""
    from core.events.classify import _entries, classify_items
    items = source_items(case)
    result = classify_items(case["symbol"], case.get("company") or case["symbol"], items,
                            fetched_at="bench", call=lambda _system, _user: raw)
    by_id = {i.source_id: i for i in items}
    whats = [e.what for e in result.events]
    sources = [f"{by_id[e.id].title} {by_id[e.id].text} {by_id[e.id].published_raw}"
               for e in result.events]
    row = {"json_ok": strict_json(raw), "parsed": _entries(raw) is not None,
           "shown": not result.failed and result.ungrounded == 0 and result.invalid == 0,
           "stored": len(result.events), "unrelated": len(result.unrelated),
           "invalid": result.invalid, "duplicate": result.duplicate,
           "items": len(items), "answer": {e.id: [e.direction, e.materiality, e.category]
                                           for e in result.events}}
    m = {"texts": 0, "grounding": 0, "banned": 0, "facts": 0, "chars": 0, "ungrounded": []}
    for what, source in zip(whats, sources):
        one = _texts_measures([what], source)
        for k in ("texts", "banned", "facts", "chars"):
            m[k] += one[k]
        missing = event_violations(what, source)
        m["grounding"] += len(missing)
        m["ungrounded"] += missing
    # classify_items drops an entry citing an item it was not given, or a figure of two
    # or more digits its item does not have, before it is stored: each is one violation.
    m["grounding"] += result.ungrounded
    row.update(m)
    predicted = {e.id: (e.direction, e.materiality) for e in result.events}
    row.update(label_counts(predicted, result.unrelated, labels or {}, list(by_id)))
    return row


def brief_prompt(case: dict) -> tuple[str, str]:
    from core.delivery.brief import _LEAD_RULE, _PROMPT
    return "", _PROMPT.format(lead_rule=_LEAD_RULE if case.get("has_items") else "",
                              facts=case["facts"])


def score_brief(raw: str, case: dict) -> dict:
    """One brief's answer by production's parse (JSON, else the truncation
    repair) and `_check_narration` on the summary and each note."""
    from core.delivery.brief import _check_narration
    from services.clients.llm_client import salvage_truncated_json
    facts = case["facts"]
    row = {"json_ok": strict_json(raw), "parsed": False, "shown": False, "problems": [],
           "answer": {}}
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        data = salvage_truncated_json(raw or "")
    if not isinstance(data, dict):
        data = {}
    # As production reads it (brief._narrate_brief): the summary as text, each note apart.
    headline = " ".join(str(data.get("headline", "")).split())
    notes = data.get("overnight_notes") if isinstance(data.get("overnight_notes"), list) else []
    notes = [" ".join(str(n).split()) for n in notes]
    row["parsed"] = "headline" in data
    problem = _check_narration(headline, facts)
    row["problems"] = ([problem] if problem else []) + [
        p for p in (_check_narration(n, facts, max_sentences=1, where="a note") for n in notes) if p]
    row["shown"] = not problem
    row["answer"] = {"headline": headline, "notes": notes}
    row.update(_texts_measures([headline] + notes, facts, advice=True))
    return row


PROMPTS = {"explain": explain_prompt, "events": events_prompt, "brief": brief_prompt}


def score(role: str, raw: str, case: dict, labels: dict | None = None) -> dict:
    if role == "explain":
        return score_explain(raw, case)
    if role == "events":
        return score_events(raw, case, labels)
    return score_brief(raw, case)


def prices_from_listing(listing: dict, models) -> dict[str, tuple[float, float]]:
    """{model: (USD per million input tokens, per million output)} from
    OpenRouter's /api/v1/models answer; a model it does not list is left out."""
    out = {}
    for row in (listing or {}).get("data") or []:
        mid = row.get("id")
        if mid in models:
            p = row.get("pricing") or {}
            try:
                out[mid] = (round(float(p["prompt"]) * 1e6, 6), round(float(p["completion"]) * 1e6, 6))
            except (KeyError, TypeError, ValueError):
                continue
    return out


def cost(prices: dict, model: str, tokens_in: int, tokens_out: int) -> float:
    pin, pout = prices[model]
    return tokens_in / 1e6 * pin + tokens_out / 1e6 * pout


def summarize(rows: list[dict]) -> dict:
    """{role: {model: measures}} over every call row (a failed call counts as
    an answer that is neither valid nor shown)."""
    out: dict = {}
    for r in rows:
        s = out.setdefault(r["role"], {}).setdefault(r["model"], {
            "calls": 0, "errors": 0, "json_ok": 0, "shown": 0, "texts": 0, "grounding": 0,
            "banned": 0, "facts": 0, "chars": 0, "latency_s": 0.0, "cost_usd": 0.0,
            "labelled": 0, "agree": 0, "false_high_negative": 0, "missed_high_negative": 0,
            "routine_high_negative": 0})
        s["calls"] += 1
        s["latency_s"] += r.get("latency_s") or 0.0
        s["cost_usd"] += r.get("cost_usd") or 0.0
        if r.get("error"):
            s["errors"] += 1
            if r["role"] == "events":     # its items still count as unanswered labels
                s["labelled"] += r.get("labelled", 0)
                s["missed_high_negative"] += r.get("missed_high_negative", 0)
            continue
        for key in ("json_ok", "shown", "texts", "grounding", "banned", "facts", "chars",
                    "labelled", "agree", "false_high_negative", "missed_high_negative",
                    "routine_high_negative"):
            s[key] += int(r.get(key) or 0)
    for role in out.values():
        for s in role.values():
            n = s["calls"]
            s["json_rate"] = s["json_ok"] / n if n else 0.0
            s["shown_rate"] = s["shown"] / n if n else 0.0
            s["banned_rate"] = s["banned"] / s["texts"] if s["texts"] else 0.0
            s["facts_per_answer"] = s["facts"] / (n - s["errors"]) if n > s["errors"] else 0.0
            s["chars_per_answer"] = s["chars"] / (n - s["errors"]) if n > s["errors"] else 0.0
            s["latency_mean_s"] = s["latency_s"] / n if n else 0.0
            s["cost_per_call_usd"] = s["cost_usd"] / n if n else 0.0
            # A failed call is not free: it bought no answer. The rule compares the cost
            # of an answer, so a model is not made cheaper by its failures.
            s["answered"] = n - s["errors"]
            s["cost_per_answer_usd"] = s["cost_usd"] / s["answered"] if s["answered"] else None
            s["agreement"] = s["agree"] / s["labelled"] if s["labelled"] else 0.0
    return out


def quality(role: str, measures: dict, blind: dict | None) -> float | None:
    """A role's quality for one model: the owner's mean blind score for
    explain, label agreement for events, the shown share for brief."""
    if role == "explain":
        return (blind or {}).get("mean")
    if role == "events":
        return measures["agreement"] if measures["labelled"] else None
    return measures["shown_rate"]


def decide(summary: dict, blind: dict | None = None, current: dict | None = None) -> dict:
    """Per role, the card's rule: the gates, then the cheapest model per answered
    call whose quality is within QUALITY_MARGIN of the best gated model's.
    `blind` is {model: {"mean": ...}}; `current` names each role's model today.

    Events also gate a model with more false "high negative" labels than today's
    model (each can sell a holding through the evidence exit rule): agreement
    alone cannot tell that error from a low/medium slip. When today's model was
    not benched there is nothing to compare, so no events model qualifies. A best
    quality at the bottom of the role's scale tells no model apart: today's
    model stays."""
    out = {}
    for role, models in summary.items():
        keep = (current or {}).get(role)
        today = models.get(keep) if keep else None
        rows = []
        for model, m in models.items():
            q = quality(role, m, (blind or {}).get(model))
            gates = []
            if m["grounding"]:
                gates.append(f"{m['grounding']} grounding violation(s)")
            if role == "events":
                if m["routine_high_negative"]:
                    gates.append(f"{m['routine_high_negative']} routine item(s) called high negative")
                if today is None:
                    gates.append("today's model was not benched: its false high negatives are unknown")
                elif m["false_high_negative"] > today["false_high_negative"]:
                    gates.append(f"{m['false_high_negative']} false high negative(s), more than "
                                 f"today's model's {today['false_high_negative']}")
            if q is None:
                gates.append("no quality score")
            rows.append({"model": model, "quality": q, "cost": m["cost_per_answer_usd"],
                         "gates": gates})
        gated = [r for r in rows if not r["gates"]]
        best = max((r["quality"] for r in gated), default=None)
        bar = best * (1 - QUALITY_MARGIN) if best is not None else None
        telling = best is not None and best > QUALITY_FLOOR[role] + 1e-12
        for r in rows:
            r["within_margin"] = bool(telling and not r["gates"] and r["quality"] >= bar - 1e-12)
        winners = sorted((r for r in rows if r["within_margin"]),
                         key=lambda r: (float("inf") if r["cost"] is None else r["cost"], r["model"]))
        if winners:
            reason = "cheapest per answer within 10% of the best qualifying model"
        elif best is None:
            reason = "no model qualifies: the current model stays"
        else:
            reason = (f"the best quality is the bottom of its scale ({QUALITY_FLOOR[role]:g}): "
                      "no model is told apart, the current model stays")
        out[role] = {"best_quality": best, "bar": bar, "models": rows,
                     "choice": winners[0]["model"] if winners else keep, "reason": reason}
    return out


def blind_sheet(rows: list[dict], cases: list[dict], *, seed: int, n: int = BLIND_INPUTS) -> tuple[str, dict]:
    """(sheet in Markdown, key). The first `n` explain inputs every model
    answered; per input each model's shown answer under a letter, in an order
    the seed fixes. An answer production would not show is not on the sheet:
    it scores UNSHOWN_SCORE (the key says so)."""
    rng = random.Random(seed)
    by_case: dict[str, dict[str, dict]] = {}
    for r in rows:
        if r["role"] == "explain":
            by_case.setdefault(r["case"], {})[r["model"]] = r
    models = sorted({r["model"] for r in rows if r["role"] == "explain"})
    chosen = [c for c in cases if set(by_case.get(c["id"], {})) >= set(models)][:n]
    lines = ["# PR-012 blind sheet: would you agree with this?", "",
             f"Score each answer {BLIND_SCALE[0]} (no) to {BLIND_SCALE[1]} (fully). The model "
             "names are hidden; the facts are what the model was given.", ""]
    key: dict = {"seed": seed, "unshown_score": UNSHOWN_SCORE, "cases": {}}
    for case in chosen:
        order = list(models)
        rng.shuffle(order)
        lines += [f"## {case['id']} · {case['symbol']}", "", "Facts:"]
        lines += [f"- {ln}" for ln in case["why_lines"] + list(case.get("risk_lines") or [])]
        lines.append("")
        letters = {}
        unshown = []
        for model in order:
            r = by_case[case["id"]][model]
            if r.get("error") or not r.get("shown"):
                unshown.append(model)
                continue
            letter = chr(ord("A") + len(letters))
            letters[letter] = model
            ans = r.get("answer") or {}
            lines.append(f"**{letter}.** {ans.get('reason', '')}"
                         + (f" Warning sign: {ans['risk']}" if ans.get("risk") else "")
                         + f"  Score: __")
        lines.append("")
        key["cases"][case["id"]] = {"letters": letters, "unshown": unshown}
    return "\n".join(lines) + "\n", key


def blind_means(scores: dict, key: dict) -> dict:
    """{model: {"mean", "n"}} from the owner's {case: {letter: score}} and the
    sheet's key; an unshown answer scores the key's unshown score. A score
    outside the scale is an error, not a silent clamp."""
    lo, hi = BLIND_SCALE
    per: dict[str, list[float]] = {}
    for case_id, entry in key["cases"].items():
        given = scores.get(case_id) or {}
        for letter, model in entry["letters"].items():
            if letter not in given:
                raise ValueError(f"{case_id}: no score for {letter}")
            value = float(given[letter])
            if not lo <= value <= hi:
                raise ValueError(f"{case_id} {letter}: {value} is outside {lo} to {hi}")
            per.setdefault(model, []).append(value)
        for model in entry["unshown"]:
            per.setdefault(model, []).append(float(key["unshown_score"]))
    return {m: {"mean": sum(v) / len(v), "n": len(v)} for m, v in per.items()}


def check_labels(labels: dict, inputs: dict) -> list[str]:
    """What keeps the labelled set from meeting the card: at least 40 items of
    the event sets, at least 10 of them routine, each with a known label."""
    from backend.shared.schemas.events import DIRECTIONS, MATERIALITIES
    ids = {i["source_id"] for case in inputs.get("events") or [] for i in case["items"]}
    items = (labels or {}).get("items") or {}
    problems = [f"{sid}: not an item of the event sets" for sid in items if sid not in ids]
    for sid, lab in items.items():
        if lab.get("about_company", True) is not False and (
                lab.get("direction") not in DIRECTIONS or lab.get("materiality") not in MATERIALITIES):
            problems.append(f"{sid}: direction or materiality is not one of the classifier's")
    known = [sid for sid in items if sid in ids]
    if len(known) < MIN_LABELLED:
        problems.append(f"{len(known)} labelled items; the card asks for at least {MIN_LABELLED}")
    routine = sum(1 for sid in known if items[sid].get("routine"))
    if routine < MIN_ROUTINE:
        problems.append(f"{routine} routine items; the card asks for at least {MIN_ROUTINE}")
    return problems


def current_models() -> dict:
    """Each role's model today: what its call site sends (`explain._call_model`,
    `classify._call_llm`, `brief._call_narrator`)."""
    from core.config import settings
    return {"explain": settings.ADVISOR_NARRATE_MODEL, "brief": settings.ADVISOR_NARRATE_MODEL,
            "events": settings.EVENTS_MODEL}


# -- The run (spends money; never in the suite) ---------------------------------------------

def read_prices(models) -> tuple[dict, str]:
    import urllib.request
    with urllib.request.urlopen(PRICES_URL, timeout=30) as resp:     # public, no key
        listing = json.loads(resp.read().decode("utf-8"))
    return prices_from_listing(listing, set(models)), datetime.now(timezone.utc).isoformat(
        timespec="seconds")


def _call(client, model: str, role: str, system: str, user: str) -> tuple[str, int, int, float]:
    from core.config import settings
    from services.clients.llm_client import JSON_MODE_EXTRA_BODY
    c = CALL[role]
    messages = ([{"role": "system", "content": system}] if system else []) + [
        {"role": "user", "content": user}]
    t0 = time.time()
    resp = client.chat.completions.create(
        model=model, messages=messages, max_tokens=c["max_tokens"], timeout=c["timeout"],
        temperature=settings.LLM_TEMPERATURE if c["temperature"] is None else c["temperature"],
        response_format={"type": "json_object"}, extra_body=JSON_MODE_EXTRA_BODY)
    usage = getattr(resp, "usage", None)
    return (resp.choices[0].message.content or "", getattr(usage, "prompt_tokens", 0) or 0,
            getattr(usage, "completion_tokens", 0) or 0, round(time.time() - t0, 2))


def role_clients(client) -> dict:
    """Each role's client with production's retries (CALL's one_try): explain
    and brief make one try; events keep the client's own retries, so a
    transient error does not cost a model a whole event set that production
    would have retried."""
    one_try = client.with_options(max_retries=0) if hasattr(client, "with_options") else client
    return {role: one_try if CALL[role]["one_try"] else client for role in ROLES}


@contextmanager
def quiet_run():
    """B-41 for `run`, which runs in production: nothing written but --out, and
    no one alerted. Logging is off at CRITICAL and Python warnings are ignored
    before any product module is imported, since importing one attaches the
    handlers that store WARNING+ rows in telemetry.db and copy warnings into the
    console archive. The client's observer (SA-035 step B) still classifies each
    outcome, but production's failure streak (data/ops_alerts_state.json) is
    neither fed nor reset, and neither the streak alert nor the credits alert
    reaches the owner: a candidate failing on the bench is the bench's record,
    in its rows. The calls themselves are production's, unchanged. All put back
    on exit."""
    previous = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            from core.delivery import ops_alerts
            saved = ops_alerts.record_llm_result, ops_alerts.alert_llm_credits
            ops_alerts.record_llm_result = lambda success: None
            ops_alerts.alert_llm_credits = lambda failure, now=None: False
            try:
                yield
            finally:
                ops_alerts.record_llm_result, ops_alerts.alert_llm_credits = saved
    finally:
        logging.disable(previous)


def run(inputs_path: Path, models: list[str], out_dir: Path, max_usd: float) -> int:
    with quiet_run():
        return _run(inputs_path, models, out_dir, max_usd)


def _run(inputs_path: Path, models: list[str], out_dir: Path, max_usd: float) -> int:
    from services.clients.llm_client import get_llm_client
    from services.clients.llm_failures import sanitize
    inputs = json.loads(inputs_path.read_text(encoding="utf-8"))
    prices, as_of = read_prices(models)
    missing = [m for m in models if m not in prices]
    if missing:
        print(f"no OpenRouter price for {missing}: not run", file=sys.stderr)
        return 2
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = {"started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "inputs_digest": digest(inputs), "inputs_path": str(inputs_path),
            "prices": prices, "prices_as_of": as_of, "models": models, "max_usd": max_usd,
            "call_settings": CALL}
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    clients = role_clients(get_llm_client())
    spent, stopped = 0.0, ""
    with open(out_dir / "rows.jsonl", "a", encoding="utf-8", newline="\n") as fh:
        for role in ROLES:
            for case in inputs.get(role) or []:
                system, user = PROMPTS[role](case)
                # Every model answers this input before the next one: same input, same hour.
                for model in models:
                    if spent >= max_usd:
                        stopped = f"stopped at ${spent:.4f}, the cap"
                        break
                    row = {"role": role, "case": case["id"], "model": model}
                    try:
                        raw, tin, tout, lat = _call(clients[role], model, role, system, user)
                        row.update(raw=raw, tokens_in=tin, tokens_out=tout, latency_s=lat,
                                   cost_usd=cost(prices, model, tin, tout))
                    except Exception as exc:
                        row.update(error=sanitize(exc), cost_usd=0.0, latency_s=0.0)
                    spent += row["cost_usd"]
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                    fh.flush()
                    print(f"{role:7} {case['id']:5} {model.split('/')[-1]:24} "
                          f"{'ERR' if row.get('error') else 'ok '} ${spent:.4f}")
                if stopped:
                    break
            if stopped:
                break
    meta.update(finished_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                spent_usd=round(spent, 6), stopped=stopped)
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(stopped or f"done: ${spent:.4f}")
    return 1 if stopped else 0


def _scored_rows(run_dir: Path, inputs: dict, labels: dict) -> list[dict]:
    cases = {(role, c["id"]): c for role in ROLES for c in inputs.get(role) or []}
    out = []
    for line in (run_dir / "rows.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        case = cases[(r["role"], r["case"])]
        if r.get("error"):
            if r["role"] == "events":   # unanswered: every labelled item is unlabelled by it
                r.update(label_counts({}, set(), labels, [i["source_id"] for i in case["items"]]))
        else:
            r.update(score(r["role"], r["raw"], case, labels))
        out.append(r)
    return out


def report(run_dir: Path, inputs: dict, labels: dict, scores: dict | None,
           key: dict | None, current: dict) -> str:
    """The sanitized report: measures only, no model text and no input text."""
    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    if meta["inputs_digest"] != digest(inputs):
        raise SystemExit("the inputs differ from the ones the run used")
    rows = _scored_rows(run_dir, inputs, labels)
    summary = summarize(rows)
    blind = blind_means(scores, key) if scores and key else None
    decision = decide(summary, blind, current)
    lines = [f"Run {meta['started_at']} to {meta.get('finished_at', '?')}; spent "
             f"${meta.get('spent_usd', 0):.4f}; prices as of {meta['prices_as_of']}; inputs "
             f"{meta['inputs_digest'][:16]}; labels {digest(labels)[:16]}.", ""]
    for role in ROLES:
        if role not in summary:
            continue
        lines += [f"## {role}", "",
                  "| model | calls | errors | valid JSON | shown | grounding | banned | facts/ans "
                  "| chars/ans | latency s | $/call | $/answer | quality | gates |",
                  "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in decision[role]["models"]:
            m = summary[role][r["model"]]
            q = "-" if r["quality"] is None else f"{r['quality']:.3f}"
            per_answer = "-" if m["cost_per_answer_usd"] is None else f"{m['cost_per_answer_usd']:.6f}"
            lines.append(f"| {r['model']} | {m['calls']} | {m['errors']} | {m['json_rate']:.0%} | "
                         f"{m['shown_rate']:.0%} | {m['grounding']} | {m['banned_rate']:.0%} | "
                         f"{m['facts_per_answer']:.2f} | {m['chars_per_answer']:.0f} | "
                         f"{m['latency_mean_s']:.1f} | {m['cost_per_call_usd']:.6f} | {per_answer} | "
                         f"{q} | {'; '.join(r['gates']) or '-'} |")
        if role == "events":
            lines += ["", "| model | labelled | agree | false high neg | missed high neg | "
                      "routine high neg |", "|---|---|---|---|---|---|"]
            for model, m in summary[role].items():
                lines.append(f"| {model} | {m['labelled']} | {m['agree']} | "
                             f"{m['false_high_negative']} | {m['missed_high_negative']} | "
                             f"{m['routine_high_negative']} |")
        d = decision[role]
        lines += ["", f"Choice: **{d['choice']}** ({d['reason']}; best {d['best_quality']}, "
                  f"bar {d['bar']}).", ""]
    return "\n".join(lines)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="PR-012 role bench")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="call the models (spends money)")
    r.add_argument("--inputs", type=Path, required=True)
    r.add_argument("--models", nargs="+", default=list(CANDIDATES))
    r.add_argument("--out", type=Path)
    spend = r.add_mutually_exclusive_group(required=True)
    spend.add_argument("--max-usd", type=float, help="the cap itself")
    spend.add_argument("--estimate-usd", type=float,
                       help="what the run should cost; it stops at 3x (HARNESS-4)")
    s = sub.add_parser("sheet", help="write the blind sheet and its key")
    s.add_argument("--run", type=Path, required=True)
    s.add_argument("--inputs", type=Path, help="the run's inputs, if not at its inputs_path")
    s.add_argument("--seed", type=int, default=12)
    d = sub.add_parser("decide", help="the sanitized report and the rule's outcome")
    d.add_argument("--run", type=Path, required=True)
    d.add_argument("--inputs", type=Path, help="the run's inputs, if not at its inputs_path")
    d.add_argument("--labels", type=Path, required=True)
    d.add_argument("--scores", type=Path)
    a = p.parse_args(argv)
    if a.cmd == "run":
        out = a.out or REPO / "analysis_data" / "pr012" / f"run-{datetime.now():%Y-%m-%d-%H%M}"
        from scripts.spend_cap import FACTOR
        max_usd = a.max_usd if a.max_usd is not None else FACTOR * a.estimate_usd
        return run(a.inputs, a.models, out, max_usd)
    meta = json.loads((a.run / "meta.json").read_text(encoding="utf-8"))
    inputs = json.loads((a.inputs or Path(meta["inputs_path"])).read_text(encoding="utf-8"))
    if digest(inputs) != meta["inputs_digest"]:
        print("the inputs differ from the ones the run used: not read", file=sys.stderr)
        return 2
    if a.cmd == "sheet":
        rows = _scored_rows(a.run, inputs, {})
        sheet, key = blind_sheet(rows, inputs.get("explain") or [], seed=a.seed)
        (a.run / "blind-sheet.md").write_text(sheet, encoding="utf-8")
        (a.run / "blind-key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
        print(f"wrote {a.run / 'blind-sheet.md'} (the key is beside it: do not open it before scoring)")
        return 0
    labels_doc = json.loads(a.labels.read_text(encoding="utf-8"))
    problems = check_labels(labels_doc, inputs)
    if problems:
        print("the labelled set does not meet the card:\n  " + "\n  ".join(problems[:20]))
        return 2
    scores = json.loads(a.scores.read_text(encoding="utf-8")) if a.scores else None
    key = json.loads((a.run / "blind-key.json").read_text(encoding="utf-8")) if a.scores else None
    print(report(a.run, inputs, labels_doc["items"], scores, key, current_models()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
