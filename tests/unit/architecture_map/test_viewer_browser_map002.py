"""ATLAS-2: the committed Atlas (docs/architecture-map/atlas.html) in a real browser.

The checks are in tests/frontend/atlas.test.mjs (the built page, opened from disk with the
network off), atlas_logic.test.mjs (addresses, search, what a chapter holds, colours, and that
the page was built from the committed source and shows the model) and atlas_flow.test.mjs (how a
logic tree becomes a flowchart). This runs them in the full suite; CI's browser job runs them
through `npm run test:frontend`. ATLAS-9 removed the 3D map this file first tested (MAP-002);
the file keeps its name because the guard's list and tools outside this repository use it.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from tests.node_output import failure

REPO = Path(__file__).resolve().parents[3]


def run_node(arguments: list[str]) -> None:
    """Needs node, `npm ci` at the repository root, and Playwright's Chromium. Each test
    below writes its command out in full: the memory guard's own test finds the browser
    files by those words."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not on PATH")
    if not (REPO / "node_modules" / "playwright").exists():
        pytest.skip("node_modules missing: run `npm ci`")
    proc = subprocess.run([node, *arguments], cwd=REPO,
                          # the memory guard allows a browser test 960 s
                          capture_output=True, text=True, encoding="utf-8", timeout=900)
    out = proc.stdout + proc.stderr
    if "Executable doesn't exist" in out:
        pytest.skip("Chromium missing: run `npx playwright install chromium`")
    assert proc.returncode == 0, failure(out)


def test_atlas_browser_suite():
    run_node(["--test", "tests/frontend/atlas.test.mjs",
              "tests/frontend/atlas_logic.test.mjs",
              "tests/frontend/atlas_flow.test.mjs"])
