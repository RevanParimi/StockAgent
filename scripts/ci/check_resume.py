"""A story left unfinished has a short resume file; an accepted one has none (HARNESS-17). A step
of CI's guards job.

    python scripts/ci/check_resume.py

The file is `docs/planning/PI-2026-09/evidence/<ID>-resume.md`, at most 2 KB: what is done, the
decisions, what was ruled out and the evidence against it, the files with line ranges, the failing
tests, the exact next step; after changes requested, which findings to fix and which accepted parts
to leave alone. A phase that ends with its story in progress, changes requested or review required
replaces it, never adds to it; the next phase that builds reads it first instead of the card, the
receipts and the code again. A fresh review does not use it as its source. When the story is `done`
the file is deleted (its receipt stays the record). Fails when:
  - a story in flight has no resume file, or an empty one;
  - any resume file is over 2,048 bytes;
  - a `done` story still has one, or a resume file names no story in STATE.
Only the standard library is needed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PI = "docs/planning/PI-2026-09"
LIMIT_BYTES = 2 * 1024
IN_FLIGHT = ("in_progress", "changes_requested", "review_required")
SUFFIX = "-resume.md"


def resume_path(root: Path, story_id: str) -> Path:
    return root / PI / "evidence" / f"{story_id}{SUFFIX}"


def problems(root: Path = ROOT) -> list[str]:
    """Every fault, one line each; empty when the records agree. Reads only."""
    state = json.loads((root / PI / "STATE.json").read_bytes().decode("utf-8"))
    status_of = {t.get("id"): t.get("status") for t in state["tasks"]}
    found = {p.name[: -len(SUFFIX)]: p for p in sorted((root / PI / "evidence").glob(f"*{SUFFIX}"))}
    out: list[str] = []
    for story_id, status in status_of.items():
        path = found.get(story_id)
        if status in IN_FLIGHT and path is None:
            out.append(f"{story_id} is {status} and has no resume file: write "
                       f"{PI}/evidence/{story_id}{SUFFIX} (at most {LIMIT_BYTES:,} bytes: done, "
                       "decisions, what was ruled out and the evidence against it, files with line "
                       "ranges, failing tests, the exact next step; after changes requested, which "
                       "findings to fix and which accepted parts to leave alone)")
        elif status == "todo" and path is not None:
            out.append(f"{story_id} is {status}: delete {path.relative_to(root).as_posix()} "
                       "(a story not begun keeps no resume file)")
        elif status == "done" and path is not None:
            out.append(f"{story_id} is done: delete {path.relative_to(root).as_posix()} "
                       "(its receipt stays the record)")
    for story_id, path in found.items():
        rel = path.relative_to(root).as_posix()
        if story_id not in status_of:
            out.append(f"{rel} names no story in STATE.json: delete it or fix the name")
            continue
        size = len(path.read_bytes())
        if size > LIMIT_BYTES:
            out.append(f"{rel} is {size:,} bytes, over {LIMIT_BYTES:,}: rewrite it shorter "
                       "(the long design goes to the receipt, the resume file points to it)")
        elif not path.read_bytes().lstrip(b"\xef\xbb\xbf").strip() and status_of[story_id] in IN_FLIGHT:
            out.append(f"{rel} is empty: say what is done and the exact next step")
    return out


def main(root: Path = ROOT) -> int:
    try:
        faults = problems(root)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:   # ValueError covers bad UTF-8 and JSON
        print(f"FAIL: the records cannot be read: {exc!r}"
              " (STATE.json needs a 'tasks' list of rows with an id and a status)")
        return 1
    for line in faults:
        print(f"FAIL: {line}")
    if faults:
        return 1
    print("OK: every story in flight has its resume file within 2 KB, and no accepted story keeps one.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
