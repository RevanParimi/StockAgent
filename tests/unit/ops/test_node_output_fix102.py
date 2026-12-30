"""FIX-102: a browser file that fails says which case failed.

The sample is the shape Node's test runner printed on 30 Dec 2026 (71 cases in one suite, one
failed, the last 4,000 characters named none of it), shortened.
"""
from __future__ import annotations

import re
from pathlib import Path

from tests.node_output import LIMIT, failure

REPO = Path(__file__).resolve().parents[3]


def _passed(n: int) -> str:
    return (f"    # Subtest: case {n}\n    ok {n} - case {n}\n      ---\n      duration_ms: 4734.9\n"
            "      type: 'test'\n      ...\n")


def _failed(n: int, error: str) -> str:
    return (f"    # Subtest: case {n}\n    not ok {n} - case {n}\n      ---\n      duration_ms: 3201.1\n"
            "      type: 'test'\n      failureType: 'testCodeFailure'\n      error: |-\n"
            + "".join(f"        {line}\n" for line in error.split("\n")) + "      ...\n")


def _file(cases: list[str], failed: int) -> str:
    return ("TAP version 13\n# Subtest: PR-001 screens\n" + "".join(cases) + f"    1..{len(cases)}\n"
            "not ok 1 - PR-001 screens\n  ---\n  duration_ms: 449835.1\n  type: 'suite'\n"
            "  failureType: 'subtestsFailed'\n  error: '1 subtest failed'\n  ...\n"
            f"1..1\n# tests {len(cases)}\n# fail {failed}\n")


def test_a_case_that_failed_early_is_named_with_its_error():
    out = _file([_passed(1), _failed(2, "the tab shows \"Loading…\"\nnot the digest")]
                + [_passed(n) for n in range(3, 72)], 1)
    assert "not ok 2" not in out[-4000:], "the old message, the last 4,000 characters, did not hold it"
    said = failure(out)
    assert said.startswith("1 failed:\n")
    assert "not ok 2 - case 2" in said and "not the digest" in said
    assert "not ok 1 - PR-001 screens" not in said.split("\n\n")[0], "the suite around it is not a failed case"
    assert "case 3" not in said.split("\n\n")[0], "its report ends where the next case starts"
    assert said.rstrip().endswith("# fail 1")


def test_many_long_failures_are_all_named_within_the_limit():
    out = _file([_failed(n, "x" * 3000) for n in range(1, 21)], 20)
    said = failure(out)
    for n in range(1, 21):
        assert re.search(rf"^    not ok {n} - case {n}\b", said, re.MULTILINE), n
    assert len(said) < LIMIT + 1000


def test_a_failure_outside_any_case_shows_the_end_of_the_output():
    out = "x" * 9000 + "\nSyntaxError: unexpected token"
    assert failure(out).endswith("SyntaxError: unexpected token")
    assert len(failure(out)) == LIMIT


def test_every_browser_wrapper_uses_it():
    wrappers = [p for p in (REPO / "tests").rglob("test_*.py")
                if re.search(r"subprocess\.run\(\[node,", p.read_text(encoding="utf-8"))]
    assert len(wrappers) >= 4, wrappers
    for path in wrappers:
        text = path.read_text(encoding="utf-8")
        assert "failure(out)" in text and "out[-4000:]" not in text, path.name
