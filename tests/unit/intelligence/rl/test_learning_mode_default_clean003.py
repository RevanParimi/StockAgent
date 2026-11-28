"""CLEAN-003 step A: observe is the repository's learning mode, not only production's.

Production has run rl.learning_mode=observe since 26 Sep 2026 through the
Railway variable RL_LEARNING_MODE, while config.yaml said adapt: losing the
variable would have put learned weights back into how a buy is scored, with
no one deciding it. Invariants, each against something the code did not
compute:

- config.yaml, read as plain YAML, says observe.
- With nothing set (the suite's settings come from config.yaml alone), the
  mode is observe as a recognised value, and every consumer acts as observe:
  decisions aggregate with the sector's default table (hand-copied in
  test_learning_mode_sa039) and lessons move no score.
- A config.yaml without the key is observe too; the variable still decides
  when it is set (the control that shows the probe reads the setting).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from tests.unit.intelligence.rl.test_learning_mode_sa039 import (
    _SCORES,
    GENERIC_DEFAULTS,
    GENERIC_LEARNED,
    _composite,
    _seed_weights,
    _tagged_ledger,
    _wm,
)

REPO = Path(__file__).resolve().parents[4]
CONFIG = REPO / "config.yaml"
LINE = "  learning_mode: observe\n"


def test_the_file_says_observe():
    shipped = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    assert shipped["rl"]["learning_mode"] == "observe"


def test_nothing_set_means_observe_as_a_recognised_value():
    from core.config import settings
    from core.intelligence.rl.learning_mode import learning_mode_state

    assert "RL_LEARNING_MODE" not in os.environ          # the suite's boundary removed it
    assert settings.RL_LEARNING_MODE == "observe"
    assert learning_mode_state() == ("observe", "rl.learning_mode=observe")


def test_nothing_set_decisions_use_the_sector_default_table(tmp_path, monkeypatch):
    """The /analyse path with a learned table on disk (technical trained to 0.0):
    the composite is the defaults' 0.5 + 0.5 * 0.12 = 0.56, not the learned 0.50."""
    from core.config import settings
    from backend.sectors.generic.pipeline.orchestrator import GenericSectorOrchestrator
    from core.intelligence.rl.learning_mode import decision_weights

    wm = _wm("X", "pharma", GENERIC_LEARNED, GENERIC_DEFAULTS)
    assert decision_weights(wm, "pharma") == GENERIC_DEFAULTS

    monkeypatch.setattr(settings, "PREDICTION_DATA_DIR", str(tmp_path))
    _seed_weights(tmp_path, "GENCO", "generic", GENERIC_LEARNED, GENERIC_DEFAULTS)
    orch = object.__new__(GenericSectorOrchestrator)
    orch._aggregator_weights = None
    orch._aggregator_weights_ticker = None
    orch._resolve_weights_for("GENCO")
    assert orch._aggregator_weights == GENERIC_DEFAULTS
    assert _composite(monkeypatch, orch._aggregator_weights, _SCORES) == pytest.approx(
        0.56, abs=1e-9)


def test_nothing_set_lessons_move_no_score():
    from core.intelligence.rl.algorithms.lesson_emphasis import apply_lesson_emphasis
    from core.intelligence.rl.workflows.generate_forecast import (
        _apply_ledger_micro_adjustments)

    scores = {"risk_macro": 0.5, "sales_demand": 0.5}
    assert apply_lesson_emphasis(scores, _tagged_ledger(), ["monsoon"]) == scores
    assert _apply_ledger_micro_adjustments(scores, _tagged_ledger()) == scores


def test_the_same_lessons_do_move_scores_in_adapt(adapt_mode):
    """Control: the fixture above is one that acts when the mode allows it."""
    from core.intelligence.rl.algorithms.lesson_emphasis import apply_lesson_emphasis

    scores = {"risk_macro": 0.5, "sales_demand": 0.5}
    assert apply_lesson_emphasis(scores, _tagged_ledger(), ["monsoon"])["risk_macro"] > 0.5


def test_settings_without_the_attribute_mean_observe(monkeypatch):
    from core.config import settings
    from core.intelligence.rl.learning_mode import learning_mode

    monkeypatch.delattr(settings, "RL_LEARNING_MODE")
    assert learning_mode() == "observe"


def _child_mode(tmp_path, config_text: str, variable: str | None) -> list:
    """Import the settings in a fresh process on `config_text`, with only the
    named variable set, and return [settings value, effective mode, reason]."""
    cfg = tmp_path / "config.yaml"
    cfg.write_text(config_text, encoding="utf-8")
    keep = {k: v for k, v in os.environ.items()
            if k.upper() in {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP", "COMSPEC",
                             "PATHEXT", "LOCALAPPDATA", "APPDATA", "HOME", "USERPROFILE"}}
    env = {**keep, "PYTHONPATH": os.pathsep.join([str(REPO), str(REPO / "src")]),
           "PYTHONUTF8": "1", "PYTHON_DOTENV_DISABLED": "1", "CONFIG_FILE": str(cfg)}
    if variable is not None:
        env["RL_LEARNING_MODE"] = variable
    probe = ("import json; from core.config import settings as s; "
             "from core.intelligence.rl.learning_mode import learning_mode_state as m; "
             "print(json.dumps([s.RL_LEARNING_MODE, *m()]))")
    done = subprocess.run([sys.executable, "-c", probe], cwd=tmp_path, env=env,
                          capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout.strip().splitlines()[-1])


@pytest.mark.parametrize("variable, expected", [
    (None, ["observe", "observe", "rl.learning_mode=observe"]),
    ("adapt", ["adapt", "adapt", "rl.learning_mode=adapt"]),
])
def test_a_file_without_the_key(tmp_path, variable, expected):
    text = CONFIG.read_text(encoding="utf-8")
    assert text.count(LINE) == 1
    without = text.replace(LINE, "")
    assert "learning_mode" not in (yaml.safe_load(without).get("rl") or {})
    assert _child_mode(tmp_path, without, variable) == expected
