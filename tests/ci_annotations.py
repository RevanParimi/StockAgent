"""FIX-051: in GitHub Actions, the Python suite names what failed as annotations.

A CI job's log needs repository admin to read through the API. Annotations do not,
on a public repository, so `scripts/ci/check_github_ci.py` can say which test made
a run red. Until 5 Dec 2026 the Python job's only annotation was "Process completed
with exit code 1" (run 47404832535), which names nothing.

`lines()` gives, only when GITHUB_ACTIONS is "true", one error annotation for each:

- failed test, and each setup or teardown that errored, at its test's file and line;
- file that could not be collected;
- network call or checkout write that the hermetic boundary saw outside any test:
  `tests/hermetic.py` fails the session for those although every test passed.

GitHub keeps ten error annotations a step, so when there are more, nine are named
one by one and the tenth gives the count of each kind. Outside GitHub Actions it
gives nothing. `tests/hermetic.py` writes them at the end of the run.
"""
from __future__ import annotations

import os
import re
from collections.abc import Iterable, Mapping

GITHUB_KEEPS = 10          # error annotations a step
MESSAGE_LINES = 8
MESSAGE_LIMIT = 1500       # characters, as the browser job's reporter

_COLOUR = re.compile(r"\x1b\[[0-9;]*m")
COUNTS_TITLE = "CI counts"
COUNTED = ("passed", "failed", "error", "skipped", "xfailed", "xpassed")


def in_github_actions(environ: Mapping[str, str] | None = None) -> bool:
    return (os.environ if environ is None else environ).get("GITHUB_ACTIONS") == "true"


def _message(text: str) -> str:
    """GitHub's escaping for a workflow command's message."""
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _property(text: str) -> str:
    """GitHub's escaping for a workflow command's property (file, title)."""
    return _message(text).replace(":", "%3A").replace(",", "%2C")


def annotation(title: str, message: str, path: str | None = None,
               line: int | None = None) -> str:
    where = ""
    if path:
        where = f"file={_property(path)},"
        if line:
            where += f"line={int(line)},"
    return f"::error {where}title={_property(title)}::{_message(message)}"


def _failure_text(report) -> str:
    crash = getattr(report.longrepr, "reprcrash", None)
    text = crash.message if crash is not None else str(report.longrepr)
    text = _COLOUR.sub("", text).strip()
    return "\n".join(text.splitlines()[:MESSAGE_LINES])[:MESSAGE_LIMIT]


def _where(report) -> tuple[str, int | None]:
    location = getattr(report, "location", None)
    if location:
        path, line0 = location[0], location[1]
        return path.replace(os.sep, "/"), (line0 + 1 if line0 is not None else None)
    return report.nodeid.split("::")[0], None


def _from_report(report) -> tuple[str, str, str, int | None]:
    when = getattr(report, "when", "collect")
    if when == "call":
        title = f"failed: {report.nodeid}"
    elif when == "collect":
        title = f"cannot collect: {report.nodeid or 'the session'}"
    else:
        title = f"error in {when}: {report.nodeid}"
    path, line = _where(report)
    return title, _failure_text(report), path, line


def lines(stats: Mapping[str, list], attempts: Iterable[tuple] = (),
          violations: Iterable[tuple] = (),
          environ: Mapping[str, str] | None = None) -> list[str]:
    """The annotations to write at the end of a run (none outside GitHub Actions).

    `stats` is pytest's terminal reporter's; `attempts` and `violations` are the
    hermetic boundary's records left at the session's end, those outside any test.
    """
    if not in_github_actions(environ):
        return []
    failed = list(stats.get("failed", []))
    errors = list(stats.get("error", []))
    found = [_from_report(report) for report in failed + errors]
    outside = [("hermetic boundary: outside any test",
                f"{test}: outbound network to {target}, from {frame}", None, None)
               for test, target, frame in attempts]
    outside += [("hermetic boundary: outside any test",
                 f"{test}: {operation} on the checkout's {path}, from {frame}", None, None)
                for test, operation, path, frame in violations]
    found += outside
    if len(found) > GITHUB_KEEPS:
        count = (f"{len(failed)} failed, {len(errors)} errors, {len(outside)} outside any test;"
                 f" the first {GITHUB_KEEPS - 1} are named, the rest are in the job's log")
        found = found[:GITHUB_KEEPS - 1] + [(f"{len(found)} failures in all", count, None, None)]
    return [annotation(title, message, path, line) for title, message, path, line in found]


def counts(stats: Mapping[str, list], environ: Mapping[str, str] | None = None) -> list[str]:
    """CI-1: one notice with the run's counts and why tests were skipped (none outside GitHub
    Actions). With the tests in several processes this is how GitHub's run is set beside the box's:
    the same tests must have run, none dropped."""
    if not in_github_actions(environ):
        return []
    text = " ".join(f"{kind}={len(stats.get(kind, []))}" for kind in COUNTED)
    reasons: dict[str, int] = {}
    for report in stats.get("skipped", []):
        longrepr = getattr(report, "longrepr", None)
        reason = longrepr[2] if isinstance(longrepr, tuple) else str(longrepr)
        reasons[reason] = reasons.get(reason, 0) + 1
    most = sorted(reasons.items(), key=lambda item: (-item[1], item[0]))[:MESSAGE_LINES]
    text += "".join(f"\n{number} x {reason[:200]}" for reason, number in most)
    return [f"::notice title={COUNTS_TITLE}::{_message(text)}"]
