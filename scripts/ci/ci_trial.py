"""CI-1's trial: does GitHub find what the box's suite finds, before a push, and how fast?

    python scripts/ci/ci_trial.py start SHA          # the push gate: give GitHub the commit
    python scripts/ci/ci_trial.py box SHA EXIT LOG   # the push gate: what the box's suite said
    python scripts/ci/ci_trial.py report             # the two side by side, against the pass rule

The gate (the harness's prepush-suite.sh) runs the first two around its suite. Neither holds a
push. `start` pushes the commit to `ci-trial/<sha>`, where .github/workflows/ci.yml runs all of
it; the box's suite runs as before. The records stay in the checkout, in analysis_data/ (git
ignores it), also when the gate runs in its own clean copy. After PUSHES compared pushes `start`
stops by itself (SENT_AT_MOST: a few
more than the ten the rule needs, since GitHub can give a push no verdict).

The card's pass rule (stories/CI-1.md), set before the trial: every fault the box found GitHub
found too, in all 10, and GitHub's p90 is under 6 minutes. `report` reads GitHub's public API
(no token, 60 requests an hour) and prints what it sees; the trial's card judges it.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PUSHES = 10
SENT_AT_MOST = PUSHES + 5
PREFIX = "ci-trial/"
P90_LIMIT_MIN = 6
# guarded_suite.py's exit codes that say something about the commit: a test that hangs or eats the
# memory is a fault GitHub must find too. Any other code ran no whole suite for its own reasons.
VERDICTS = {0: "passed", 1: "FAILED", 3: "STOPPED (memory)", 4: "STOPPED (time)"}
IST = timezone(timedelta(hours=5, minutes=30))
_FAILED = re.compile(r"^(?:FAILED|ERROR) (tests/.+?)(?: - |$)", re.M)
_TOTAL = re.compile(r"^(?:\d+ failed, )?(\d+) passed\b.* in [\d.]+s", re.M)


def _check():
    spec = importlib.util.spec_from_file_location("check_github_ci", REPO / "scripts/ci/check_github_ci.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git(*arguments: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *arguments], capture_output=True, text=True,
                          check=True, timeout=60).stdout.strip()


def records_file() -> Path:
    """One file for the checkout, whichever of its worktrees the gate runs in."""
    main = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir")).parent
    return main / "analysis_data" / "ci-trial" / "records.jsonl"


def records(path: Path) -> dict[str, dict]:
    """sha -> what is known of it, in the order first seen."""
    found: dict[str, dict] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
                held = found.setdefault(row["sha"], {})
                # a fault the box found stays found, also when a second run of the commit passed
                if held.get("box_exit") and "box_exit" in row:
                    row["box_exit"] = held["box_exit"]
                    row["box_failed"] = sorted(set(held["box_failed"]) | set(row["box_failed"]))
                held.update(row)
            except (ValueError, KeyError, TypeError):
                continue                       # a line cut off by a stopped run
    return found


def compared(found: dict[str, dict]) -> int:
    return sum(1 for row in found.values() if row.get("sent") and "box_exit" in row)


def add(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as out:
        out.write(json.dumps(row) + "\n")


def start(sha: str, path: Path, run=git) -> str:
    if compared(records(path)) >= SENT_AT_MOST:
        return f"ci trial: {SENT_AT_MOST} pushes are compared; nothing sent"
    branch = PREFIX + sha[:12]
    run("push", "--quiet", "origin", f"{sha}:refs/heads/{branch}")
    add(path, {"sha": sha, "sent": True, "at": f"{datetime.now(IST):%Y-%m-%d %H:%M}"})
    return f"ci trial: {sha[:7]} is on {branch}"


def box(sha: str, exit_code: int, log: str, path: Path) -> str:
    if exit_code not in VERDICTS:
        return f"ci trial: the box gave no verdict (exit {exit_code}); not recorded"
    try:
        text = Path(log).read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    add(path, {"sha": sha, "box_exit": exit_code, "box_failed": sorted(set(_FAILED.findall(text))),
               "box_passed": sum(int(n) for n in _TOTAL.findall(text))})
    return f"ci trial: the box's verdict on {sha[:7]} is recorded"


def github(sha: str, check, slug: str, fetch) -> dict | None:
    """What GitHub's run of the commit on its trial branch said; None while there is none."""
    run = check.newest_run(slug, sha, fetch, PREFIX + sha[:12])
    if run is None or run["status"] != "completed" or run["conclusion"] not in ("success", *check.FAILED_ENDS):
        return None
    took = datetime.fromisoformat(run["updated_at"].replace("Z", "+00:00")) - datetime.fromisoformat(
        run["created_at"].replace("Z", "+00:00"))
    seen = {"green": run["conclusion"] == "success", "minutes": took.total_seconds() / 60,
            "failed": [], "counts": ""}
    for job in fetch(f"{check.API}/{slug}/actions/runs/{run['id']}/jobs?per_page=100")["jobs"]:
        python = job["name"].startswith("Python tests")
        if not python and job.get("conclusion") in ("success", "skipped"):
            continue
        notes = fetch(f"{check.API}/{slug}/check-runs/{job['id']}/annotations?per_page=50")
        for note in notes:
            title = check.printable(note.get("title") or "")
            if title == "CI counts":
                seen["counts"] = check.printable(note.get("message") or "").split("\n")[0]
            elif note.get("annotation_level") == "failure":
                seen["failed"].append(f"{job['name']}: {title}")
    return seen


def report(path: Path, check, slug: str, fetch) -> list[str]:
    lines, minutes, misses, done, red, unnamed = [], [], 0, 0, 0, 0
    for sha, row in records(path).items():
        if "box_exit" not in row or not row.get("sent"):
            continue
        said = github(sha, check, slug, fetch)
        box_word = VERDICTS[row["box_exit"]]
        if said is None:
            lines.append(f"{sha[:7]}  box {box_word}  GitHub: no verdict")
            continue
        done += 1
        minutes.append(said["minutes"])
        red += row["box_exit"] != 0
        missed = row["box_exit"] != 0 and said["green"]
        misses += missed
        lines.append(f"{sha[:7]}  box {box_word} ({row.get('box_passed', 0)} passed)  GitHub "
                     f"{'passed' if said['green'] else 'FAILED'} in {said['minutes']:.1f} min  "
                     f"{said['counts']}{'  MISS' if missed else ''}")
        if row["box_exit"] != 0 or not said["green"]:
            for name in row.get("box_failed", []):
                # GitHub red for another reason is no find: each of the box's tests is looked for
                seen = any(entry.endswith(": " + name) for entry in said["failed"])
                unnamed += not seen and row["box_exit"] != 0
                lines.append(f"    box failed: {name}{'' if seen else '  (GitHub did not name it: check by hand)'}")
            lines += [f"    GitHub failed: {name}" for name in said["failed"]]
    if not done:
        return lines + ["no push is compared yet"]
    p90 = sorted(minutes)[math.ceil(0.9 * len(minutes)) - 1]
    lines.append(f"{done} compared (the rule needs {PUSHES}); box runs not passed: {red}; "
                 f"of those GitHub passed: {misses}; box failures GitHub did not name: {unnamed}; "
                 f"GitHub p90 {p90:.1f} min (limit {P90_LIMIT_MIN})")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CI-1's trial: GitHub beside the box's suite.")
    sub = parser.add_subparsers(dest="what", required=True)
    sub.add_parser("start").add_argument("sha")
    one = sub.add_parser("box")
    one.add_argument("sha")
    one.add_argument("exit_code", type=int)
    one.add_argument("log")
    sub.add_parser("report")
    options = parser.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        path = records_file()
        if options.what == "start":
            print(start(options.sha, path))
        elif options.what == "box":
            print(box(options.sha, options.exit_code, options.log, path))
        else:
            check = _check()
            slug = check.slug_of(git("remote", "get-url", "origin"))
            print("\n".join(report(path, check, slug, check.fetch_json)))
    except Exception as exc:  # swallow-ok: printed, the exit code says so; the gate goes on either way
        print(f"ci trial: {options.what} failed: {type(exc).__name__}: {str(exc)[:200]}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
