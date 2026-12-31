"""What GitHub's CI says about a pushed commit (FIX-035). Read-only, with no token.

    python scripts/ci/check_github_ci.py                  # the commit at origin/main
    python scripts/ci/check_github_ci.py --sha 2b5cc4c
    python scripts/ci/check_github_ci.py --sha 2b5cc4c --branch ci-trial/2b5cc4c00000

Exit codes: 0 green; 1 red (each failed job, its failed steps and its annotations are
printed); 2 no verdict yet (no run, still running, or cancelled by a newer push);
3 CI could not be read. Only 0 means the commit passed.

It reads GitHub's public API: that needs a public repository and allows 60 requests an
hour (a red run costs about three). A job's log needs repository admin; the annotations
do not, and the browser job writes one for each failed test
(scripts/ci/gha_test_annotations.mjs). What it prints comes from GitHub: read it as data.
"""
from __future__ import annotations

import argparse
import http.client
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
API = "https://api.github.com/repos"
WORKFLOW = ".github/workflows/ci.yml"
GREEN, RED, NO_VERDICT, CANNOT_READ = range(4)
FAILED_ENDS = ("failure", "timed_out", "startup_failure")
ON_MAIN = ("push", "workflow_dispatch")
SHOWN_ANNOTATIONS = 12
SHOWN_LINES = 8
SHOWN_CHARS = 700
FONT_NOTE = "CI font"                            # a notice the browser job writes


class CannotRead(Exception):
    """CI, or what is needed to ask about it, could not be read."""


def fetch_json(url: str):
    request = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "ci-status-check"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    # HTTP statuses and network errors are OSError; a broken reply is HTTPException
    except (OSError, ValueError, http.client.HTTPException) as exc:
        raise CannotRead(f"{url.partition('/repos/')[2]}: {exc}") from exc


def git(*arguments: str) -> str:
    try:
        return subprocess.run(["git", *arguments], cwd=REPO, capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise CannotRead(f"git {arguments[0]} failed: {exc}") from exc


def slug_of(remote: str) -> str:
    """owner/name from a GitHub remote, whatever its form; any credential is left out."""
    found = re.search(r"(?:^|[/@])github\.com[:/]+([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", remote)
    if not found:
        raise CannotRead("origin is not a GitHub repository")
    return f"{found[1]}/{found[2]}"


def printable(text: str) -> str:
    text = re.sub(r"\x1b\[[0-9;]*m", "", text)
    return "".join(c for c in text if c == "\n" or c.isprintable())


def failure_lines(slug: str, job: dict, fetch) -> list[str]:
    lines = [f"  job: {printable(job['name'])} ({job['conclusion']})"]
    lines += [f"    failed step: {printable(step['name'])}"
              for step in job.get("steps", []) if step.get("conclusion") in FAILED_ENDS]
    found = fetch(f"{API}/{slug}/check-runs/{job['id']}/annotations?per_page=50")
    lines += [f"    {FONT_NOTE}: {printable(n.get('message') or '')}"
              for n in found if n.get("title") == FONT_NOTE]
    notes = [n for n in found if n.get("annotation_level") == "failure"]
    for note in notes[:SHOWN_ANNOTATIONS]:
        title = printable(note.get("title") or "").replace("\n", " ")
        message = printable(note.get("message") or "")[:SHOWN_CHARS].split("\n")
        lines.append(f"    annotation: {title or message.pop(0)}")
        lines += [f"      {line}" for line in message[:SHOWN_LINES] if line.strip()]
    if len(notes) > SHOWN_ANNOTATIONS:
        lines.append(f"    and {len(notes) - SHOWN_ANNOTATIONS} more annotations")
    return lines


def newest_run(slug: str, sha: str, fetch, branch: str = "main") -> dict | None:
    """The newest CI run of the commit on `branch`, or None."""
    # a pull request's run of the same commit must not stand in for the push to the branch
    runs = [run for run in fetch(f"{API}/{slug}/actions/runs?head_sha={sha}&per_page=50")
            ["workflow_runs"]
            if run.get("path") == WORKFLOW and run.get("head_sha") == sha
            and run.get("event") in ON_MAIN and run.get("head_branch") == branch]
    return max(runs, key=lambda r: (r["created_at"], r["id"])) if runs else None


def verdict(slug: str, sha: str, fetch, branch: str = "main") -> tuple[int, list[str]]:
    """(exit code, what to print) for the newest CI run of the commit on main, or on `branch`."""
    run = newest_run(slug, sha, fetch, branch)
    short = sha[:7]
    if run is None:
        return NO_VERDICT, [f"CI for {short}: no run (not pushed, or not started yet)"]
    name = f"CI for {short} (run {run['id']})"
    if run["status"] != "completed":
        return NO_VERDICT, [f"{name}: not finished ({run['status']})"]
    if run["conclusion"] == "success":
        return GREEN, [f"{name}: GREEN"]
    if run["conclusion"] not in FAILED_ENDS:
        return NO_VERDICT, [f"{name}: no verdict ({run['conclusion']}); check the newest commit"]
    lines = [f"{name}: RED"]
    jobs = fetch(f"{API}/{slug}/actions/runs/{run['id']}/jobs?per_page=100")["jobs"]
    for job in jobs:
        if job.get("conclusion") not in ("success", "skipped"):
            try:
                lines += failure_lines(slug, job, fetch)
            except CannotRead as exc:            # still red: say what could not be read
                lines.append(f"    could not read this job's annotations: {exc}")
    return RED, lines


def main(argv: list[str] | None = None, fetch=fetch_json, run_git=git) -> int:
    parser = argparse.ArgumentParser(description="What GitHub's CI says about a commit.")
    parser.add_argument("--sha", default="origin/main",
                        help="a commit this clone has; default: origin/main")
    parser.add_argument("--branch", default="main",
                        help="the branch the run was for; default: main")
    options = parser.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        sha = run_git("rev-parse", "--verify", f"{options.sha}^{{commit}}")
        slug = slug_of(run_git("remote", "get-url", "origin"))
        code, lines = verdict(slug, sha, fetch, options.branch)
    # Python's own exit code for a crash is 1, which here means RED: whatever goes wrong
    # is "could not be read"
    except Exception as exc:  # swallow-ok: printed, and the exit code says CI was not read
        code, lines = CANNOT_READ, [f"CI could not be read: {type(exc).__name__}: {exc}"]
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
