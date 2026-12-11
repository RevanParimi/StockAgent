"""Watchdog engine — the escalation ladder, as a pure function.

evaluate() performs no I/O and reads no clock: `now` and `prior_state` are
parameters. That is what makes the whole ladder table-testable without prod,
without a scheduler, and without waiting for a real Saturday.

Ladder (spec section 7):

    satisfied, previously not     -> resolved, once, then silent forever
    unknown                       -> warning, once per day
    past deadline, not satisfied  -> critical, every 7 days, indefinitely
    window open (or no window)    -> warning, once per day (or once every
                                     `result.repeat_days` days, when the check
                                     asks for a slower reminder; with
                                     `speak_when_new`, a fault not yet seen
                                     since the last `satisfied`, or a subject
                                     of it not yet told, is told at once)
    within lead of next window    -> info, once per approach
    otherwise                     -> silent

A lapsed deadline never goes quiet. That is the specific failure this exists
to prevent.

evaluate_after_job() is the run between two mornings, after one job (SA-034):
it tells only what is not yet told and leaves everything else to evaluate().
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Literal

from core.ops.watchdog.checks import CheckResult
from core.ops.watchdog.registry import Milestone, Watch

Level = Literal["info", "warning", "critical", "resolved"]

_LAPSED_REPEAT_DAYS = 7


@dataclass(frozen=True)
class Notification:
    milestone_id: str
    level: Level
    title: str
    body: str
    # Presentation (2026-08-20): the same content as `body`, in parts, so the
    # Inbox can render a card instead of reflowing prose. `body` remains the
    # plain-text form push and email send.
    headline: str = ""
    status: str = ""
    next_step: str = ""
    docs: str = ""

    @property
    def severity(self) -> str:
        """AlertEvent.severity only accepts info|warning|critical."""
        return "info" if self.level == "resolved" else self.level


def _next_window_start(entry: Milestone, today: date) -> date | None:
    """First day on/after `today` on which the window is open."""
    if entry.window is None or not entry.window.weekdays:
        return today
    for offset in range(0, 14):
        cand = today + timedelta(days=offset)
        if cand.weekday() in entry.window.weekdays:
            return cand
    return None


def _repeat_due(last_notified: str | None, today: date, repeat_days: int,
                notified_today: bool) -> bool:
    """Daily (repeat_days <= 1): not yet notified today, exactly as before.
    Slower: at least `repeat_days` days since the last notice for this entry,
    whatever that notice said — so a switch to a daily-worthy state still
    warns on its first day."""
    if repeat_days <= 1:
        return not notified_today
    if last_notified is None:
        return True
    return (today - date.fromisoformat(last_notified)).days >= repeat_days


def _compose(entry: Milestone, result: CheckResult, level: Level,
             headline: str) -> Notification:
    """Build one notification in both forms: parts for the Inbox card, and the
    plain-text `body` push and email send.

    `next_step` is dropped on `resolved`. The remediation text describes a
    problem that no longer exists, and reading it on a closing notice is
    actively misleading — on 2026-08-19 a satisfied IPO-ledger alert still
    warned that perishable window data "is being lost".
    """
    next_step = "" if level == "resolved" else entry.action.strip()
    # The title is printed ONCE, here. The headline deliberately does not
    # restate it (the card renders them as separate lines).
    lines = [f"[watchdog] {entry.title}", "", headline, "",
             f"Status: {result.detail}"]
    if next_step:
        lines += ["", "Next step:", next_step]
    if entry.docs:
        lines += ["", f"Docs: {entry.docs}"]
    return Notification(entry.id, level, entry.title, "\n".join(lines),
                        headline=headline, status=result.detail,
                        next_step=next_step, docs=entry.docs)


def evaluate_watches(watches: list[Watch], results: dict[str, CheckResult],
                     now: datetime, prior_state: dict) -> tuple[list[Notification], dict]:
    """The daily run's part for production watches (PR-034): it speaks only for
    a violation, the first morning it is seen, again as soon as there are more
    of them or another stock, and every 7 days while the entry stays.
    Everything else waits for the Sunday report (report.py). Pure.
    Returns (notifications, the watches' new state)."""
    today = now.date()
    prior = (prior_state or {}).get("watches", {})
    records: dict[str, dict] = {}
    notes: list[Notification] = []
    for w in watches:
        result = results.get(w.id)
        before = prior.get(w.id, {})
        last = before.get("last_notified_date")
        told = int(before.get("told_violations") or 0)
        told_symbols = list(before.get("told_symbols") or [])
        failed = result is not None and result.state == "failed"
        count = int(result.evidence.get("violations") or 0) if failed else 0
        symbols = list(result.evidence.get("symbols") or []) if failed else []
        if failed and (
                last is None or count > told or set(symbols) - set(told_symbols) or
                (today - date.fromisoformat(last)).days >= _LAPSED_REPEAT_DAYS):
            entry = Milestone(
                id=w.id, kind="watch", title=f"Production watch {w.id}: {w.title}",
                check=w.check, docs=w.docs,
                action=("Open a fix card or a BACKLOG entry for it (AGENTS.md), record it "
                        "in STATE, and remove the entry from config/milestones.yaml in "
                        "the same commit."))
            notes.append(_compose(entry, result, "critical",
                                  "VIOLATION — a deployed story acted wrongly."))
            last = today.isoformat()
            told, told_symbols = count, symbols
        records[w.id] = {"last_notified_date": last, "told_violations": told,
                         "told_symbols": told_symbols,
                         "last_state": result.state if result else "unknown"}
    return notes, records


def evaluate(entries: list[Milestone],
             results: dict[str, CheckResult],
             now: datetime,
             prior_state: dict) -> tuple[list[Notification], dict]:
    """Return (notifications to send, new state). Pure."""
    today = now.date()
    prior_entries = (prior_state or {}).get("entries", {})
    new_entries: dict[str, dict] = {}
    notes: list[Notification] = []

    for entry in entries:
        result = results.get(entry.id) or CheckResult(
            "unknown", f"no result produced for {entry.id}")
        prior = prior_entries.get(entry.id, {})
        last_level = prior.get("last_level")
        last_state = prior.get("last_state")
        last_notified = prior.get("last_notified_date")
        # The last state a check could actually answer: one `unknown` day
        # must not make a fault that follows `satisfied` look old (FIX-057).
        known_before = prior.get("last_known_state") or (
            last_state if last_state != "unknown" else None)
        record = {"last_level": last_level,
                  "last_notified_date": last_notified,
                  "last_state": result.state,
                  "last_known_state": (known_before if result.state == "unknown"
                                       else result.state)}
        # SA-034: what has already been told and is still at fault. One that
        # recovered drops out, so its return is new; an unknown day keeps all.
        told = list(prior.get("told_subjects") or [])
        new_subject = bool(set(result.subjects) - set(told))
        if result.state != "unknown":
            told_still = [s for s in told if s in result.subjects]
        else:
            told_still = told
        if told_still:
            record["told_subjects"] = told_still

        def fire(level: Level, headline: str, _rec=record, _result=result) -> None:
            notes.append(_compose(entry, _result, level, headline))
            _rec["last_level"] = level
            _rec["last_notified_date"] = today.isoformat()
            if _result.subjects:
                _rec["told_subjects"] = list(_result.subjects)

        notified_today = last_notified == today.isoformat()

        if result.state == "satisfied":
            # A quiet result closes a fault without a word, but a "could not
            # answer" day still gets its closing notice.
            silent = result.quiet and last_state in ("pending", "blocked")
            if last_state is not None and last_state != "satisfied" and not silent:
                fire("resolved", "Now satisfied — closing.")
            new_entries[entry.id] = record
            continue

        if result.state == "unknown":
            if not notified_today:
                fire("warning",
                     "The check could not answer. Treating as UNRESOLVED "
                     "rather than passing it.")
            new_entries[entry.id] = record
            continue

        # pending / blocked from here on.
        lapsed = entry.deadline is not None and today > entry.deadline
        if lapsed:
            due = (last_notified is None or
                   (today - date.fromisoformat(last_notified)).days
                   >= _LAPSED_REPEAT_DAYS)
            if due:
                fire("critical",
                     f"LAPSED — deadline {entry.deadline} passed and it is "
                     "still not done.")
            new_entries[entry.id] = record
            continue

        # What counts as "actionable today":
        #   recurring window  -> the window's own weekdays
        #   deadline only     -> the last `lead_days` before the deadline.
        #                        Treating this as always-open makes the entry
        #                        warn EVERY DAY until its deadline.
        #   neither           -> a standing invariant; broken means actionable.
        if entry.window is not None:
            window_open = entry.window.is_open(today)
        elif entry.deadline is not None:
            window_open = (entry.deadline - today).days <= entry.lead_days
        else:
            window_open = True

        if window_open:
            if entry.schedule == "monthly":
                same_month = (last_notified is not None and
                              last_notified[:7] == today.isoformat()[:7])
                if not same_month:
                    fire("warning", "Needs attention.")
            elif (_repeat_due(last_notified, today, result.repeat_days, notified_today)
                  or (result.speak_when_new
                      and (known_before in (None, "satisfied") or new_subject)
                      and not notified_today)):
                if result.state == "blocked":
                    fire("warning",
                         "BLOCKED — a precondition failed, so investigate "
                         "before acting.")
                else:
                    fire("warning", "Due now.")
            new_entries[entry.id] = record
            continue

        # The lead-in "comes due on <date>" notice only makes sense for a
        # recurring window. For a deadline-only entry the lead period IS the
        # actionable window, already handled above.
        if entry.window is None:
            new_entries[entry.id] = record
            continue

        nxt = _next_window_start(entry, today)
        if nxt is not None and (nxt - today).days <= entry.lead_days:
            already = (last_level == "info" and last_notified is not None and
                       date.fromisoformat(last_notified) >= today
                       - timedelta(days=entry.lead_days))
            if not already:
                fire("info",
                     f"Comes due on {nxt.isoformat()} "
                     f"({(nxt - today).days} day(s) away).")
        new_entries[entry.id] = record

    return notes, {"last_run_ts": now.timestamp(), "entries": new_entries}


def evaluate_after_job(entries: list[Milestone], results: dict[str, CheckResult],
                       now: datetime, prior_state: dict,
                       after: str = "a job") -> tuple[list[Notification], dict]:
    """The notices of an evaluation right after a job (SA-034): a fault that
    follows a satisfied run, or a subject of it not yet told. Pure.

    It records what it told and changes nothing else. Recovery, `unknown`, the
    repeats and the deadlines are the morning run's, so a subject this run no
    longer sees stays told and is not new again the next morning. For
    invariants only: it reads no window and no deadline."""
    today = now.date().isoformat()
    records = dict((prior_state or {}).get("entries", {}))
    notes: list[Notification] = []
    for entry in entries:
        result = results.get(entry.id)
        if result is None or result.state not in ("pending", "blocked"):
            continue
        prior = records.get(entry.id, {})
        known_before = prior.get("last_known_state") or (
            prior.get("last_state") if prior.get("last_state") != "unknown" else None)
        told = list(prior.get("told_subjects") or [])
        new = [s for s in result.subjects if s not in told]
        if known_before not in (None, "satisfied") and not new:
            continue
        blocked = "BLOCKED: a precondition failed. " if result.state == "blocked" else ""
        notes.append(_compose(entry, result, "warning",
                              f"{blocked}Seen right after the {after} run."))
        record = {**prior, "last_level": "warning", "last_notified_date": today,
                  "last_state": result.state, "last_known_state": result.state}
        if told or new:
            record["told_subjects"] = told + new
        records[entry.id] = record
    return notes, {**(prior_state or {}), "entries": records}
