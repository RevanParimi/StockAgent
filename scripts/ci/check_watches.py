"""Every deployed story has a production watch (PR-034). A step of CI's guards job.

    python scripts/ci/check_watches.py

Reads docs/planning/PI-2026-09/STATE.json and the `watches:` list of
config/milestones.yaml, and fails when:

1. a `done` story whose production status is not final has neither a watch nor
   a dated row in pending_production_checks. Final is verified, not_applicable,
   passed or closed. A `failed` one is final once its evidence names the
   BACKLOG entry or the card that follows it up;
2. an open row has no watch with its id, so the Sunday report would not name
   it;
3. a watch has no open row with its id (it was recorded and its entry was left
   behind), or the two name different stories;
4. a watch names a check that does not exist.

So a new watch is two edits in one commit: a row in STATE and an entry in the
registry. Only YAML and the standard library are needed.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if __package__ in (None, ""):
    sys.path[0] = str(ROOT)          # run as a script: import from the repository root

from core.ops.watchdog.registry import MANUAL_CHECK, RegistryError, load_watches  # noqa: E402
from core.ops.watchdog.watches import WATCH_CHECKS  # noqa: E402

STATE = ROOT / "docs/planning/PI-2026-09/STATE.json"
REGISTRY = ROOT / "config/milestones.yaml"
_FINAL = {"verified", "not_applicable", "passed", "closed"}
# A row in the list is open unless its status says it was settled.
_SETTLED = _FINAL | {"failed"}
_FOLLOW_UP = re.compile(r"\bB-\d+\b|\bcard\s+[A-Z]+-\d+\b")


def problems(state: dict, watches: list, known_checks: set[str]) -> list[str]:
    """One line per problem; empty when the list is complete. Pure."""
    rows = {r["id"]: r for r in state.get("pending_production_checks") or []
            if r.get("status") not in _SETTLED}
    dated_stories = {r.get("story") for r in rows.values()
                     if str(r.get("due_ist") or "").strip()}
    watched_stories = {w.story for w in watches}
    by_id = {w.id: w for w in watches}
    out: list[str] = []
    for task in state.get("tasks") or []:
        if task.get("status") != "done":
            continue
        sid = task["id"]
        verification = task.get("production_verification") or {}
        status = verification.get("status")
        if status in _FINAL:
            continue
        if status == "failed":
            if not _FOLLOW_UP.search(str(verification.get("evidence") or "")):
                out.append(f"{sid}: its watch failed, and its evidence names no BACKLOG "
                           "entry (B-nn) or follow-up card (\"card FIX-nnn\")")
            continue
        if sid not in watched_stories and sid not in dated_stories:
            out.append(f"{sid}: done with production status {status!r}, and no watch: add "
                       "a row to STATE's pending_production_checks and an entry under "
                       "watches: in config/milestones.yaml")
    for rid, row in sorted(rows.items()):
        watch = by_id.get(rid)
        if watch is None:
            out.append(f"{rid}: an open row with no entry under watches: in "
                       "config/milestones.yaml, so the Sunday report would not name it")
        elif watch.story != row.get("story"):
            out.append(f"{rid}: the watch names {watch.story}, its STATE row "
                       f"{row.get('story')}")
    for watch in sorted(watches, key=lambda w: w.id):
        if watch.id not in rows:
            out.append(f"{watch.id}: a watch with no open row in STATE; record it and "
                       "remove its entry, or add the row")
        if watch.check != MANUAL_CHECK and watch.check not in known_checks:
            out.append(f"{watch.id}: unknown check {watch.check!r} (a watch check in "
                       "core/ops/watchdog/watches.py, or manual_confirmation)")
    return out


def main() -> int:
    try:
        watches = load_watches(REGISTRY)
    except RegistryError as exc:
        print(f"watch list: {exc}", file=sys.stderr)
        return 1
    state = json.loads(STATE.read_text(encoding="utf-8"))
    found = problems(state, watches, set(WATCH_CHECKS))
    for line in found:
        print(line, file=sys.stderr)
    if found:
        return 1
    print(f"watches: {len(watches)} open, each with its STATE row; every done story has "
          "a watch or a final production status")
    return 0


if __name__ == "__main__":
    sys.exit(main())
