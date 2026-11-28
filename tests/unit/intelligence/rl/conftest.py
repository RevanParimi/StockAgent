"""Shared fixtures for the learning tests."""
from __future__ import annotations

import pytest


@pytest.fixture
def adapt_mode(monkeypatch):
    """Run one test in rl.learning_mode=adapt.

    config.yaml says observe (CLEAN-003), where lessons and learned weights
    move nothing. A test of what they do in adapt mode asks for adapt here;
    observe's no-op is tested in test_learning_mode_sa039.py and
    test_learning_mode_default_clean003.py.
    """
    from core.config import settings
    from core.intelligence.rl import learning_mode as lm

    lm._warned.clear()
    monkeypatch.setattr(settings, "RL_LEARNING_MODE", "adapt")
