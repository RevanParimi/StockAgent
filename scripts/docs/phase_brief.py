"""Where the project stands, for the start of a phase, in one call under 6 KB (TOKEN-1, step B;
owner, 3 Dec 2026).

    .stockai/bin/python scripts/docs/phase_brief.py [--story ID]

In order: the box check (on the code-server, beside the repository), git with the push window
(scripts/ci/push_window.py, HARNESS-1), the other Claude sessions at work on the box (the autopilot's
sessions.py, HARNESS-33), STATE.json's top fields,
the stories in flight and ready (AGENTS.md step 2), one story's row (the hint `next_task`, or the
story in flight, or --story), the watches due or overdue today, and HANDOFF.md's "Now". STATE.json
is never printed whole. Anything cut for size is marked, with where to read it.

It reads only (the box check writes down a new box event once, as it does by itself). Exit code:
the box check's when that is not 0 (the autopilot is held; 11 also when an autopilot phase cannot
find the check), else 2 when a record cannot be read, else 0.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))      # run as a script: import from the repository root

from core.ops.watchdog.registry import RegistryError, load_watches  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "check_handoff_size", ROOT / "scripts/ci/check_handoff_size.py")
handoff_size = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(handoff_size)
_spec = importlib.util.spec_from_file_location("check_resume", ROOT / "scripts/ci/check_resume.py")
resume_check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(resume_check)
_spec = importlib.util.spec_from_file_location("check_reviewed_code", ROOT / "scripts/ci/check_reviewed_code.py")
reviewed_check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reviewed_check)
_spec = importlib.util.spec_from_file_location("push_window", ROOT / "scripts/ci/push_window.py")
push_window = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(push_window)

PI = "docs/planning/PI-2026-09"
IST = ZoneInfo("Asia/Kolkata")
LIMIT_BYTES = 6 * 1024
SOON_DAYS = 7                  # a due read is named when its deadline is this near; others counted
UNREADABLE = 11                # box_events.py's own code for a check that cannot be made
IN_FLIGHT = ("in_progress", "changes_requested", "review_required")
# Each part's own ceiling, so one long field cannot push the others out. "Now" gets what is left.
BOX_BYTES, GIT_BYTES, STATE_BYTES, QUEUE_BYTES, STORY_BYTES, WATCH_BYTES = 500, 450, 750, 650, 1400, 1100
SESSIONS_BYTES = 900
FIELD_BYTES = {"title": 160, "blocked_reason": 420, "sequencing_note": 260, "review_lane": 150,
               "origin": 240}
ROW_FIELDS = ("title", "blocked_reason", "sequencing_note", "review_lane", "origin", "story",
              "branch", "implementation_receipt", "review_receipt", "reviewed_revision")


def clip(text: str, limit: int, more: str = " …") -> str:
    """`text` in at most `limit` UTF-8 bytes, never splitting a character. Pure."""
    data = text.encode("utf-8")
    if len(data) <= limit:
        return text
    room = max(limit - len(more.encode("utf-8")), 0)
    return data[:room].decode("utf-8", "ignore").rstrip() + more


def clip_lines(text: str, limit: int, note: str) -> str:
    """Whole lines of `text` in at most `limit` bytes; `note` says where the rest is. Pure."""
    if len(text.encode("utf-8")) <= limit:
        return text
    kept: list[str] = []
    used = len(note.encode("utf-8"))
    for line in text.split("\n"):
        used += len(line.encode("utf-8")) + 1
        if used > limit:
            break
        kept.append(line)
    if not kept:                                   # one line longer than the whole room
        kept = [clip(text.split("\n", 1)[0], max(limit - len(note.encode("utf-8")) - 1, 0))]
    return "\n".join([*kept, note])


# --- STATE.json ---------------------------------------------------------------------------------

def waits_until(task: dict, now: datetime) -> str | None:
    """HARNESS-30: the time (IST) until which a story waits on a background run nobody watches, else
    None. `waits_for_run` is {"done_file": a file the run writes when it ends, "look_at": "YYYY-MM-DD
    HH:MM", when to look even without it, so a run that died is found}. One that cannot be read is no
    wait."""
    wait = task.get("waits_for_run")
    try:
        done_file, look_at = Path(wait["done_file"]).expanduser(), wait["look_at"]
        late = datetime.strptime(look_at, "%Y-%m-%d %H:%M").replace(tzinfo=IST)
        return None if now >= late or done_file.exists() else look_at
    except (KeyError, TypeError, ValueError, OSError, RuntimeError):   # RuntimeError: "~nobody/x"
        return None


def queue(tasks: list[dict], now: datetime | None = None) -> tuple[list[dict], list[dict]]:
    """The stories to resume, and the planned `todo` stories that can start, both in STATE's order
    (AGENTS.md step 2). `depends_on` is what a story needs done. `comes_after` is only the owner's
    order: it holds a story while one of those could run now, and lets it go ahead when none can. A
    story waiting on a background run is in neither list. A `todo` story's blocked_reason may still
    time it."""
    now = now or datetime.now(IST)
    done = {t.get("id") for t in tasks if t.get("status") == "done"}
    in_flight = [t for t in tasks if t.get("status") in IN_FLIGHT and not waits_until(t, now)]
    ready = [t for t in tasks
             if t.get("status") == "todo" and t.get("scope") == "planned"
             and all(d in done for d in t.get("depends_on") or []) and not waits_until(t, now)]
    live = {t.get("id") for t in in_flight + ready}
    free = [t for t in ready if not live.intersection(t.get("comes_after") or [])]
    # an order that would leave nothing at all to do (two stories after each other) holds none
    return in_flight, free or ([] if in_flight else ready)


def selected(state: dict, story_id: str | None = None, now: datetime | None = None) -> dict | None:
    """The row to print: --story, else the first story in flight (the active one first), else the
    hint next_task, else the first ready one. None when --story names no task."""
    tasks = state.get("tasks") or []
    by_id = {t.get("id"): t for t in tasks}
    if story_id:
        return by_id.get(story_id)
    now = now or datetime.now(IST)
    in_flight, ready = queue(tasks, now)
    if in_flight:
        ran = [t for t in in_flight if isinstance(t.get("waits_for_run"), dict)]
        if ran:                            # its run ended, or it is time to look: that comes first
            return ran[0]
        active = by_id.get(state.get("active_task"))
        return active if active in in_flight else in_flight[0]
    hint = by_id.get(state.get("next_task"))
    if hint and (hint not in ready) and (waits_until(hint, now) or hint.get("comes_after")):
        hint = None                        # not its turn: a run nobody watches, or the owner's order
    return hint or (ready[0] if ready else None)


def state_part(state: dict) -> str:
    return clip("\n".join([
        f"== STATE.json (updated {state.get('updated_at')})",
        f"active_task {state.get('active_task')} · next_task {state.get('next_task')}",
        f"next_phase: {state.get('next_phase')}",
    ]), STATE_BYTES, " … (STATE.json next_phase)")


def queue_part(state: dict, now: datetime | None = None) -> str:
    tasks = state.get("tasks") or []
    now = now or datetime.now(IST)
    in_flight, ready = queue(tasks, now)
    waiting = [f"{t.get('id')} (look at {waits_until(t, now)} IST, or when {t['waits_for_run']['done_file']} is there)"
               for t in tasks if t.get("status") != "done" and waits_until(t, now)]
    live = {t.get("id") for t in in_flight + ready}
    held = [f"{t.get('id')} (after {', '.join(sorted(live.intersection(t['comes_after'])))})"
            for t in tasks if t.get("status") == "todo" and t not in ready
            and live.intersection(t.get("comes_after") or [])]

    def one(t: dict) -> str:
        lane = str(t.get("lane") or t.get("review_lane") or "no lane").split(":")[0]
        held = f"; blocked_reason: {clip(str(t['blocked_reason']), 90)}" if t.get("blocked_reason") else ""
        return f"- {t.get('id')} [{t.get('status')}, {lane}]{held}"

    lines = ["== stories (AGENTS.md step 2)"]
    lines.append("in flight, resume first:" if in_flight else "in flight: none")
    lines += [one(t) for t in in_flight]
    if waiting:
        lines.append("waiting on a background run, do not watch it: " + "; ".join(waiting))
    if held:
        lines.append("held by the owner's order (comes_after): " + "; ".join(held))
    lines.append(f"ready, in STATE order ({len(ready)}):" if ready else "ready: none")
    lines += [one(t) for t in ready[:4]]
    hint = state.get("next_task")
    if not in_flight and ready and hint != ready[0].get("id"):
        lines.append(f"note: next_task is {hint}, the first ready story is {ready[0].get('id')}")
    return clip_lines("\n".join(lines), QUEUE_BYTES, "… more: STATE.json tasks")


def story_part(state: dict, task: dict) -> str:
    status_of = {t.get("id"): t.get("status") for t in state.get("tasks") or []}
    deps = ", ".join(f"{d} ({status_of.get(d, 'unknown')})" for d in task.get("depends_on") or [])
    lines = [f"== story {task.get('id')} (its STATE row; read the card)",
             f"status {task.get('status')} · scope {task.get('scope')} · lane {task.get('lane')}"
             f" · depends_on: {deps or 'nothing'}"
             + (f" · comes_after: {', '.join(task['comes_after'])}" if task.get("comes_after") else "")]
    fields, cut = [], []
    for name in ROW_FIELDS:
        value = task.get(name)
        if value:
            limit = FIELD_BYTES.get(name, 120)
            if len(str(value).encode("utf-8")) > limit:
                cut.append(name)
            fields.append(f"{name}: {clip(str(value), limit)}")
    verification = task.get("production_verification") or {}
    fields.append(f"production_verification: {verification.get('status')}")
    shown = {*ROW_FIELDS, "id", "status", "scope", "lane", "depends_on", "comes_after", "production_verification"}
    other = sorted(k for k, v in task.items() if k not in shown and v)
    if cut or other:                      # said above the fields, so a cut never takes it away
        said = [f"cut here: {', '.join(cut)}"] if cut else []
        said += [f"not shown: {', '.join(other)}"] if other else []
        lines.append(clip(f"full row in STATE.json; {'; '.join(said)}", 220))
    return clip_lines("\n".join(lines + fields), STORY_BYTES, "… cut: the story's row in STATE.json")


def resume_part(root: Path, task: dict) -> str:
    """One line naming the story's resume file (HARNESS-17), or saying a story in flight has none.
    Empty when there is none and none is due. Pure apart from the file's size."""
    story_id = str(task.get("id"))
    path = resume_check.resume_path(root, story_id)
    try:
        size = path.stat().st_size
    except OSError:
        if task.get("status") in IN_FLIGHT:
            return (f"resume file: MISSING for {story_id} (in flight): write "
                    f"{path.relative_to(root).as_posix()}, check_resume.py fails without it")
        return ""
    rel = path.relative_to(root).as_posix()
    if task.get("status") == "done":
        return f"resume file: {rel} still exists for a done story: delete it (check_resume.py fails)"
    over = f" OVER the {resume_check.LIMIT_BYTES:,}-byte limit, rewrite it shorter;" if size > resume_check.LIMIT_BYTES else ""
    return (f"resume file: {rel} ({size:,} bytes);{over} a building phase reads it "
            "first and opens the files it names; a fresh review reads the diff and code itself")


def review_part(root: Path, today: date) -> str:
    """What check_reviewed_code.py finds (HARNESS-42): the one place a session sees it while it only
    reports. Empty when it finds nothing."""
    try:
        faults = reviewed_check.problems(root)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        faults = [f"cannot be checked: {exc!r}"]
    if not faults:
        return ""
    blocks = reviewed_check.BLOCKS_FROM
    mode = "it holds the push" if today >= blocks else f"reports until {blocks}"
    # The stories are named in the first line, so a cut of the long lines never hides which they are.
    named = ", ".join(line.split(":")[0].split(" is ")[0] for line in faults)
    head = clip(f"== reviewed code ({mode}): {len(faults)}: {named}", 200)
    return clip_lines("\n".join([head, "python scripts/ci/check_reviewed_code.py says more", *faults]), 450,
                      "… run the check for the rest")


# --- watches --------------------------------------------------------------------------------------

def watch_part(watches: list, today: date) -> str:
    """Watches a session or the owner has to look at: every one past its deadline, every manual one
    due for the owner's eyes, and the due reads whose deadline is within SOON_DAYS (later ones are
    counted). A counting watch reports by itself until it is late. The counts come first, so a cut
    never reads as "none". Pure."""
    def day(d: date) -> str:
        return f"{d.day} {d:%b}" + (f" {d.year}" if d.year != today.year else "")

    def by_deadline(chosen: list) -> str:
        grouped: dict[date, list[str]] = {}
        for w in sorted(chosen, key=lambda w: (w.deadline, w.id)):
            grouped.setdefault(w.deadline, []).append(w.id)
        return "; ".join(f"{day(d)}: {' '.join(ids)}" for d, ids in grouped.items())

    late = [w for w in watches if w.deadline < today]
    due = [w for w in watches
           if w.manual and w.due is not None and w.due <= today and w.deadline >= today]
    eyes = [w for w in due if w.needs == "eyes"]
    reads = [w for w in due if w.needs == "read"]
    soon = [w for w in reads if (w.deadline - today).days <= SOON_DAYS]
    lines = [f"== watches: {len(watches)} open; past deadline {len(late)}, due for a read "
             f"{len(reads)}, due for the owner's eyes {len(eyes)}",
             "PAST DEADLINE (extend or close): " + (by_deadline(late) if late else "none")]
    if soon:
        lines.append(f"reads with a deadline within {SOON_DAYS} days: {by_deadline(soon)}")
    if len(reads) > len(soon):
        lines.append(f"{len(reads) - len(soon)} more reads due, deadlines later")
    if eyes:
        lines.append(f"owner's eyes: {by_deadline(eyes)}")
    lines.append("commands and pass rules: STATE pending_production_checks")
    return clip_lines("\n".join(lines), WATCH_BYTES, "… cut: watches: in config/milestones.yaml")


# --- HANDOFF.md -----------------------------------------------------------------------------------

def now_section(handoff: str) -> str | None:
    """The text under "## Now", up to the next heading. Pure."""
    lines = handoff.split("\n")
    if "## Now" not in lines:
        return None
    start = lines.index("## Now") + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith(("## ", "# "))), len(lines))
    return "\n".join(lines[start:end]).strip("\n")


# --- the box and git ------------------------------------------------------------------------------

def run(cmd: list[str], limit_s: float = 60) -> tuple[int, str]:
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=limit_s)
    except subprocess.TimeoutExpired:
        return 124, f"no answer in {limit_s:g} s"
    except OSError as exc:
        return 127, str(exc)
    return done.returncode, (done.stdout + done.stderr).rstrip("\n")


def box_part(autopilot: Path, in_autopilot: bool = False) -> tuple[int, str]:
    if not autopilot.exists():
        if in_autopilot:        # an autopilot phase has the check: not finding it is not "clear"
            return UNREADABLE, (f"== box check (exit {UNREADABLE}, HELD): no autopilot.sh at "
                                f"{autopilot}; run the check yourself, see the protocol")
        return 0, "== box check: not on this device (no autopilot folder beside the repository)"
    code, out = run([str(autopilot), "check"])
    word = "clear" if code == 0 else "HELD: an autopilot phase changes nothing, see its protocol"
    return code, clip_lines(f"== box check (exit {code}, {word})\n{out}", BOX_BYTES,
                            "… more: autopilot.sh check")


def sessions_part(autopilot: Path) -> str | None:
    """The other Claude sessions at work on the box, so this phase takes none of their work
    (HARNESS-33); None where the autopilot's folder has no such list."""
    script = autopilot.parent / "sessions.py"
    if not script.exists():
        return None
    code, out = run([sys.executable, "-I", str(script), "--brief",
                     "--workspace", str(autopilot.parent.parent)], 20)
    if code != 0:
        return clip(f"== other Claude sessions: UNREADABLE (exit {code}), see autopilot.sh status: {out}", 300)
    return clip_lines(out, SESSIONS_BYTES, "… more: python3 -I ../autopilot/sessions.py --brief")


def git_part(root: Path, handoff: str | None, now: datetime) -> str:
    git = ["git", "-C", str(root)]
    code, status = run([*git, "status", "--short", "--branch"])
    if code != 0:
        return clip(f"== git: unreadable: {status}", GIT_BYTES)
    lines = status.split("\n")
    shown = lines[:7] + ([f"… {len(lines) - 7} more changed files"] if len(lines) > 7 else [])
    head = run([*git, "rev-parse", "--short=7", "HEAD"])[1]
    code, origin = run([*git, "rev-parse", "--short=7", "origin/main"])
    if code != 0:
        origin_line = f"HEAD {head} · origin/main: unknown"
    else:
        named = "unknown"
        if handoff is not None and handoff.startswith("# "):
            named = "yes" if origin in handoff_size.current_section(handoff) else \
                "NO (read CI: scripts/ci/check_github_ci.py)"
        origin_line = (f"HEAD {head} · origin/main {origin} (as last fetched); "
                       f"HANDOFF's current section names it: {named}")
    window = push_window.describe(now)[1]      # the owner's push rule, as a check (HARNESS-1)
    return clip_lines("\n".join(["== git", origin_line, window, *shown]), GIT_BYTES,
                      "… more: git status")


# --- the brief ------------------------------------------------------------------------------------

def _read(path: Path) -> str:
    return path.read_bytes().decode("utf-8")


def build(root: Path, autopilot: Path, now: datetime, story_id: str | None = None,
          in_autopilot: bool = False) -> tuple[int, str]:
    """(exit code, the brief)."""
    box_code, box = box_part(autopilot, in_autopilot)
    unreadable = False
    try:
        handoff = _read(root / PI / "HANDOFF.md")
    except (OSError, UnicodeDecodeError) as exc:
        handoff, unreadable, handoff_error = None, True, str(exc)
    parts = [f"PHASE BRIEF · {now.astimezone(IST):%a %d %b %Y %H:%M} IST", box,
             git_part(root, handoff, now)]
    others = sessions_part(autopilot)
    if others:
        parts.append(others)
    try:
        state = json.loads(_read(root / PI / "STATE.json"))
        parts += [state_part(state), queue_part(state, now)]
        task = selected(state, story_id, now)
        if task is not None:
            parts.append(story_part(state, task))
            resume = resume_part(root, task)
            if resume:
                parts.append(resume)
        elif story_id:
            parts.append(f"== story {story_id}: no task of that id in STATE.json")
            unreadable = True
        else:
            parts.append("== story: none in flight or ready")
        reviewed = review_part(root, now.astimezone(IST).date())
        if reviewed:
            parts.append(reviewed)
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        parts.append(f"== STATE.json: UNREADABLE: {clip(str(exc), 200)}")
        unreadable = True
    try:
        parts.append(watch_part(load_watches(root / "config/milestones.yaml"),
                                now.astimezone(IST).date()))
    except (RegistryError, OSError) as exc:
        parts.append(f"== watches: UNREADABLE: {clip(str(exc), 200)}")
        unreadable = True

    if handoff is None:
        tail = f"== HANDOFF.md: UNREADABLE: {clip(handoff_error, 200)}"
        unreadable = True
    else:
        text = now_section(handoff)
        size = ""
        if handoff.startswith("# "):
            size = (f" (current section {handoff_size.section_bytes(handoff):,} of "
                    f"{handoff_size.LIMIT_BYTES:,} bytes)")
        if text is None:
            tail = f"== HANDOFF.md has no '## Now' section{size}: read it"
            unreadable = True
        else:
            title = f"== HANDOFF.md 'Now'{size}"
            used = len("\n".join([*parts, title]).encode("utf-8")) + 2
            tail = title + "\n" + clip_lines(
                text, max(LIMIT_BYTES - used, 200), "… cut at the brief's 6 KB: read HANDOFF.md 'Now'")
    brief = clip("\n".join([*parts, tail]), LIMIT_BYTES - 1, "\n… cut at 6 KB")
    return (box_code or (2 if unreadable else 0)), brief


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--story", help="print this story's row instead of the selected one")
    ap.add_argument("--root", type=Path, default=ROOT, help="the repository (tests)")
    ap.add_argument("--autopilot", type=Path, help="autopilot.sh (default: beside the repository)")
    args = ap.parse_args(argv)
    autopilot = args.autopilot or args.root.resolve().parent / "autopilot/autopilot.sh"
    code, brief = build(args.root, autopilot, datetime.now(IST), args.story,
                        in_autopilot=bool(os.environ.get("AUTOPILOT_RUN_ID")))
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # a Windows console is not UTF-8
    print(brief)
    return code


if __name__ == "__main__":
    sys.exit(main())
