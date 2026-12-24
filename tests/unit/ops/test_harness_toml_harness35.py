"""HARNESS-35: a finished story holds no autopilot push ([push] hold_story in harness.toml).

The hold was for OPS-002, long done; a STATE that could not be read would still have held every push."""

import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_no_finished_story_holds_the_push():
    held = tomllib.loads((ROOT / "harness.toml").read_text(encoding="utf-8"))["push"]["hold_story"]
    if held:
        tasks = json.loads((ROOT / "docs/planning/PI-2026-09/STATE.json").read_text(encoding="utf-8"))["tasks"]
        assert any(t["id"] == held and t["status"] != "done" for t in tasks), f"{held} holds pushes but is not open"
