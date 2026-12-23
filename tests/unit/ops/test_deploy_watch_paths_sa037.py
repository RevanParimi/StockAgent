"""
SA-037: which changed files make Railway deploy.

The list is a setting of the Railway service, so no code of ours reads it. The
status runbook keeps its text, to be pasted there; this file holds that text to
the Dockerfile. A copied path that is missing from it would mean a push whose
code never goes live, and nothing would say so.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
RUNBOOK = ROOT / "docs" / "modules" / "M12-status-runbook.md"
# Not copied, and yet they change the image.
BUILD_FILES = {"Dockerfile", ".dockerignore"}


def _watch_paths() -> list[str]:
    block = re.search(r"```watch-paths\n(.*?)```", RUNBOOK.read_text(encoding="utf-8"), re.S)
    assert block, "the status runbook has no ```watch-paths block"
    return block.group(1).split()


def _copied() -> list[str]:
    """Every source of the Dockerfile's COPY and ADD lines."""
    lines = (ROOT / "Dockerfile").read_text(encoding="utf-8").replace("\\\n", " ").splitlines()
    copies = [line.split()[1:] for line in lines if line.split()[:1] in (["COPY"], ["ADD"])]
    return [source.rstrip("/") for words in copies
            for source in [w for w in words if not w.startswith("--")][:-1]]


def _deploys(paths: list[str], patterns: list[str], where: Path) -> set[str]:
    """Those of `paths` that a pattern matches. Railway's patterns are written
    as in a .gitignore, so git itself judges them, in an empty repository."""
    subprocess.run(["git", "init", "-q", str(where)], check=True, capture_output=True)
    (where / ".git" / "info" / "exclude").write_text("\n".join(patterns) + "\n", encoding="utf-8")
    out = subprocess.run(["git", "-c", "core.excludesFile=", "check-ignore", "--no-index", "-z", "--stdin"],
                         cwd=where, input="\0".join(paths), capture_output=True, text=True)
    assert out.returncode in (0, 1), out.stderr
    return {p for p in out.stdout.split("\0") if p}


@pytest.fixture(scope="module")
def files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True, text=True)
    return [p for p in out.stdout.split("\0") if p]


def test_a_change_to_anything_in_the_image_deploys_and_nothing_else_does(files, tmp_path):
    copied = _copied()
    assert {"core", "services", "config.yaml", "requirements.lock"} <= set(copied)
    in_image = {f for f in files if f in BUILD_FILES
                or any(f == c or f.startswith(c + "/") for c in copied)}
    deploys = _deploys(files, _watch_paths(), tmp_path)
    assert in_image - deploys == set(), "these reach the image, and a push of them would not deploy"
    assert deploys - in_image == set(), "these never reach the image, and a push of them would deploy"


def test_a_new_file_deploys_by_its_folder_and_a_document_never(tmp_path):
    new = ["core/new/deep/part.py", "services/new.py", "src/backend/new/x.yaml", "config/new.yaml",
           "scripts/ops/new.py", "src/frontend/prototypes/ui/new.jsx"]
    not_ours = ["docs/new.md", "docs/core/x.md", "docs/config.yaml", "tests/core/test_x.py", "README.md",
                "tools/services/x.py", "src/frontend/other/x.js", ".github/workflows/ci.yml"]
    assert _deploys(new + not_ours, _watch_paths(), tmp_path) == set(new)
