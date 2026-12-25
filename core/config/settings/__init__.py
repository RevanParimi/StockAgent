# ── MIGRATION SHIM ────────────────────────────────────────────────────────────
# Real module: src/backend/shared/config/settings/
# Keeps `from core.config import settings` working.
from backend.shared.config.settings.base import *   # noqa: F401, F403
from backend.shared.config.settings import base     # noqa: F401
