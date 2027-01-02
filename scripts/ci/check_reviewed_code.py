"""An accepted review counts only for the code it read (HARNESS-42). A step of CI's guards job and of the
autopilot's push gate; the phase brief prints what it finds.

    python scripts/ci/check_reviewed_code.py

A decision-path story is merged with `git merge --no-ff` and its STATE row records both commits, each
field holding one hash and nothing else: `reviewed_revision` (the last commit the fresh review read,
its own added tests and any merge of main included) and `merged_revision` (that merge). The check
repeats the merge of the reviewed commit into the main it went into and compares the result with the
merge as it was made. A code file that differs was changed after the review (a later commit on the
branch, a repair or a conflict settled while merging): it needs a new review.

  - A new review that reads the merge itself records that commit in both fields.
  - Stories that went in through one merge are compared once, at the reviewed commit that holds the
    others.
  - A story with no merge in this repository records `"merged_revision": "none: <why>"`.
  - A squash counts when it is exactly the reviewed change: nothing differs, and the lines it adds and
    removes are the branch's (FIX-099, FIX-104). A rebase of several commits does not: a repair in an
    earlier one would sit unseen in the last one's parent.

Not code: docs/, any .md, config/milestones.yaml (the watches), and in the service worker its VERSION
line and comments (a version number). Light stories are not compared, nor a row whose lane field begins
with "light".

It fails too when a done story on the decision path, or with no lane recorded, says nothing about its
merge. Those accepted before 2 Jan 2027 are listed in reviewed_code_baseline.txt. Only the stories' last
recorded pair is compared.

Not seen: a repair made on main after the reviewed commit itself was fast-forwarded there and recorded
in both fields; and, in stories merged together, a repair made after a lower story's review and inside
the top story's reviewed commit.

It only reports until BLOCKS_FROM, then fails. Watch HARNESS-42-W1 reads it before that date: a false
alarm is put right here and the date moved two weeks on. Only git and the standard library are needed.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PI = "docs/planning/PI-2026-09"
BASELINE = "scripts/ci/reviewed_code_baseline.txt"
BLOCKS_FROM = date(2027, 1, 16)
SERVICE_WORKER = "src/frontend/prototypes/sw.js"
_IST = timezone(timedelta(hours=5, minutes=30))
_HASH = re.compile(r"[0-9a-f]{7,40}")
# In the service worker: a comment, the version, and the markers a conflict between those two leaves.
_NOT_THE_CODE = re.compile(r"^\s*(//|$)|^const VERSION = 'v\d+';\s*$|^(<{7}|>{7}) |^={7}$")


class CannotCompare(Exception):
    """git could not answer, or a record names no commit."""


def _git(root: Path, *args: str, ok: tuple[int, ...] = (0,)) -> tuple[int, str]:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, errors="replace")
    if done.returncode not in ok:
        raise CannotCompare(f"git {args[0]}: {done.stderr.strip()[:200]}")
    return done.returncode, done.stdout


def commit_of(root: Path, value: object) -> str:
    """The full hash of the commit a record's field holds."""
    found = _HASH.fullmatch(str(value or "").strip())
    if not found:
        raise CannotCompare(f"{str(value)[:60]!r} is not one commit hash and nothing else (reviewed_revision "
                            "is the last commit the review read)")
    return _git(root, "rev-parse", "--verify", f"{found.group()}^{{commit}}")[1].strip()


def _is_ancestor(root: Path, commit: str, of: str) -> bool:
    return _git(root, "merge-base", "--is-ancestor", commit, of, ok=(0, 1))[0] == 0


def is_code(path: str) -> bool:
    return not (path.startswith("docs/") or path.endswith(".md") or path == "config/milestones.yaml")


def _without_version(root: Path, rev: str, path: str) -> list[str]:
    text = _git(root, "show", f"{rev}:{path}")[1]
    return [line for line in text.splitlines() if not _NOT_THE_CODE.match(line)]


def unreviewed(root: Path, reviewed: str, merged: str) -> list[str]:
    """The code files of `merged` that are not what merging `reviewed` into its first parent gives."""
    # Exit 1 is a conflict: the tree then holds the markers, so a settled file differs from it.
    tree = _git(root, "merge-tree", "--write-tree", f"{merged}^1", reviewed, ok=(0, 1))[1].split("\n")[0]
    names = _git(root, "diff", "--name-only", "--no-renames", "-z", tree, merged)[1].split("\0")
    changed = [name for name in names if name and is_code(name)]
    if SERVICE_WORKER in changed:
        try:
            if _without_version(root, tree, SERVICE_WORKER) == _without_version(root, merged, SERVICE_WORKER):
                changed.remove(SERVICE_WORKER)
        except CannotCompare:
            pass                                   # added or deleted: a change, and it stays named
    return changed


def _edits(root: Path, base: str, rev: str) -> dict[str, list[str]]:
    """Per code file, what `base..rev` does to it: the lines it adds and removes, and a file that is new,
    gone, binary or re-moded. Context and line numbers are left out, so it reads the same over a main
    that moved."""
    names = _git(root, "diff", "--name-only", "--no-renames", "-z", base, rev)[1].split("\0")
    out: dict[str, list[str]] = {}
    for name in (one for one in names if one and is_code(one)):
        text = _git(root, "diff", "--no-renames", "--no-ext-diff", "--no-textconv", "--no-color",
                    "--full-index", "-U0", base, rev, "--", f":(literal){name}")[1]
        head, _, body = text.partition("\n@@")
        kept = [line for line in head.splitlines()
                if line.startswith(("new file", "deleted file", "old mode", "new mode"))
                or (line.startswith("index ") and "\nBinary files " in text)]
        lines = [line for line in body.splitlines() if line.startswith(("+", "-"))]
        if name == SERVICE_WORKER:
            lines = [line for line in lines if not _NOT_THE_CODE.match(line[1:])]
        if kept or lines:
            out[name] = kept + lines
    return out


def _squash_of(root: Path, merged: str, parent: str, reviewed: str) -> bool:
    """Whether the one-parent commit `merged` does exactly what the branch up to `reviewed` did."""
    base = _git(root, "merge-base", parent, reviewed)[1].strip()
    # A reviewed commit already on main has no branch left to be a squash of.
    return base != reviewed and _edits(root, parent, merged) == _edits(root, base, reviewed)


def _lanes(task: dict) -> list[str]:
    return [str(task.get(key) or "").strip().lower() for key in ("lane", "review_lane")]


def _baseline(root: Path) -> set[str]:
    try:
        text = (root / BASELINE).read_text(encoding="utf-8")
    except FileNotFoundError:
        return set()
    return {line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")}


def _merge_fault(root: Path, merged: str, reviewed: list[str]) -> str | None:
    """What is wrong with one merge and the reviewed commits of the stories recorded on it."""
    if not _is_ancestor(root, merged, "HEAD"):
        return f"merged_revision {merged[:8]} is not in this history: record the merge that is on main"
    tip = next((one for one in reviewed if all(_is_ancestor(root, other, one) for other in reviewed)), None)
    if tip is None:
        return (f"the stories of merge {merged[:8]} were reviewed on separate commits, none holding the "
                "others: merge and record each by itself")
    if tip == merged:                               # the review read the commit that is on main
        mainline = "main" if _git(root, "rev-parse", "-q", "--verify", "main", ok=(0, 1))[0] == 0 else "HEAD"
        if merged in _git(root, "rev-list", "--first-parent", mainline)[1].split():
            return None
        return (f"merged_revision {merged[:8]} is the branch commit that was reviewed, not what put it on "
                "main: record the `git merge --no-ff`")
    parents = _git(root, "rev-list", "--parents", "-n", "1", merged)[1].split()[1:]
    if not parents:
        return f"merged_revision {merged[:8]} has no parent: it is not a merge"
    changed = unreviewed(root, tip, merged)
    if changed:
        more = f" and {len(changed) - 6} more" if len(changed) > 6 else ""
        return (f"code changed after the accepted review {tip[:8]}, in the merge {merged[:8]}: "
                f"{', '.join(changed[:6])}{more}. It needs a new review; one that reads {merged[:8]} itself "
                "records it in both fields")
    if len(parents) == 1 and _squash_of(root, merged, parents[0], tip):
        return None
    if len(parents) < 2 or not _is_ancestor(root, tip, parents[1]):
        return (f"merged_revision {merged[:8]} is not a `git merge --no-ff` of the reviewed commit "
                f"{tip[:8]}: record that merge")
    return None


def problems(root: Path = ROOT) -> list[str]:
    """One line per fault, beginning with its story ids; empty when every record agrees with the history.
    Changes nothing a person sees (merge-tree writes objects only)."""
    return compare(root)[0]


def compare(root: Path) -> tuple[list[str], int]:
    """The faults, and how many recorded merges were looked at."""
    state = json.loads((root / PI / "STATE.json").read_bytes().decode("utf-8"))
    baseline = None
    merges: dict[str, list[tuple[str, str]]] = {}
    out: list[str] = []
    for task in state["tasks"]:
        lanes = _lanes(task)
        if task.get("status") != "done" or any(lane.startswith("light") for lane in lanes):
            continue
        story = task["id"]
        recorded = str(task.get("merged_revision") or "").strip()
        if not recorded:
            if any(lanes) and not any("decision" in lane for lane in lanes):
                continue
            baseline = _baseline(root) if baseline is None else baseline
            if story in baseline:
                continue
            if any(lanes):
                out.append(f"{story} is done on the decision path and records no merged_revision: merge with "
                           "`git merge --no-ff` and record reviewed_revision and that merge, or "
                           '"none: <why>" when there is no merge here')
            else:
                out.append(f"{story} is done and records no lane: set review_lane (in doubt it is the "
                           "decision path)")
            continue
        if recorded.startswith("none:") and recorded[5:].strip():
            continue
        try:
            merged = commit_of(root, recorded)
            reviewed = commit_of(root, task.get("reviewed_revision"))
            merges.setdefault(merged, []).append((story, reviewed))
        except CannotCompare as exc:
            out.append(f"{story}: cannot compare: {exc}")
    for merged, pairs in merges.items():
        try:
            fault = _merge_fault(root, merged, [reviewed for _, reviewed in pairs])
        except CannotCompare as exc:
            fault = f"cannot compare: {exc}"
        if fault:
            out.append(f"{', '.join(story for story, _ in pairs)}: {fault}")
    return out, len(merges)


def today_ist() -> date:
    return datetime.now(_IST).date()


def main(root: Path = ROOT, today: date | None = None) -> int:
    blocking = (today or today_ist()) >= BLOCKS_FROM
    word = "FAIL" if blocking else "REPORT"
    compared = 0
    try:
        faults, compared = compare(root)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        faults = [f"the records cannot be read: {exc!r}"]
    for line in faults:
        print(f"{word}: {line}")
    if not faults:
        print(f"OK: {compared} merge(s) compared, each holding the code its review accepted.")
        return 0
    if blocking:
        return 1
    print(f"Reporting only until {BLOCKS_FROM}; from then this holds the push.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
