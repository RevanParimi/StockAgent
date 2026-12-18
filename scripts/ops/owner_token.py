"""Mint the one-time owner code (FIX-066): the only way to make the owner account.

    python scripts/ops/owner_token.py

Run it from the app's folder (/app in the container, through `railway ssh`),
where data/users.db lives. It prints a code that starts with "own_". Typed in
the sign-up screen's invite field, it makes the account the owner, with the
default account id (PORTFOLIO_DEFAULT_USER_ID, the id that holds the main
book). It works once, for 60 minutes, and only while users.db has no owner:
the first sign-up on an empty users.db is no longer the owner.

Only the code's hash is stored. The code is printed here alone, never logged.

Exit code: 0 printed, 2 refused (an owner account exists; nothing written).
"""
from __future__ import annotations

import sys
from pathlib import Path

# Repo root + src/ on sys.path (mirrors pyproject pythonpath = [".", "src"])
_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from services.data.stores import user_store  # noqa: E402


def main() -> int:
    try:
        code = user_store.create_owner_token()
    except ValueError:
        print("Refused: an owner account exists. Nothing was written.", file=sys.stderr)
        return 2
    minutes = int(user_store.OWNER_TOKEN_TTL_S // 60)
    print(f"Owner code (once, for {minutes} minutes): {code}")
    print("Sign up with it in the invite code field.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
