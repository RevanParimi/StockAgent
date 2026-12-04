"""HANDOFF.md's current section stays at most 8 KB (AGENTS.md, step 5; TOKEN-1). A step of CI's
guards job.

    python scripts/ci/check_handoff_size.py

Every phase reads that section, so its size is paid for on every model call that follows. The
current section is the file's first `#` section, with its `##` entries: everything before the next
line that opens a `#` section (the standing rules, "START HERE"). Over the limit: move the dated
entries of accepted stories to the top of HANDOFF-archive.md, then say "Now" and "Waits for you"
in fewer words without losing a fact; whatever leaves goes to the archive word for word. Only the
standard library is needed.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HANDOFF = ROOT / "docs/planning/PI-2026-09/HANDOFF.md"
LIMIT_BYTES = 8 * 1024


def current_section(text: str) -> str:
    """The first `#` section. A line inside a ``` block opens no section. Pure."""
    lines = text.splitlines(keepends=True)
    if not lines or not lines[0].startswith("# "):
        raise ValueError("HANDOFF.md does not open with its '# ' current section")
    fenced = False
    for i, line in enumerate(lines[1:], start=1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced and line.startswith("# "):
            return "".join(lines[:i])
    return text


def section_bytes(text: str) -> int:
    """The current section's size as stored: UTF-8 bytes, not characters."""
    return len(current_section(text).encode("utf-8"))


def main(path: Path = HANDOFF) -> int:
    try:
        size = section_bytes(path.read_bytes().decode("utf-8"))
    except (OSError, ValueError) as exc:
        print(f"FAIL: {exc}")
        return 1
    if size > LIMIT_BYTES:
        print(f"FAIL: HANDOFF.md's current section is {size:,} bytes, over {LIMIT_BYTES:,} "
              f"(AGENTS.md, step 5): take out {size - LIMIT_BYTES:,} bytes or more. First the "
              "dated entries of accepted stories, then wording in 'Now' and 'Waits for you', "
              "keeping every fact; what leaves goes word for word to the top of "
              "HANDOFF-archive.md.")
        return 1
    print(f"OK: HANDOFF.md's current section is {size:,} of {LIMIT_BYTES:,} bytes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
