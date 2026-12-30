"""What a failed run of Node's own test runner says: the cases that failed, by name.

The Python tests that run a browser file (`node --test ...`) used to show the last 4,000
characters of its output. A file reports its cases in order, so a case that failed early was
cut off: on 30 Dec 2026 a full suite failed on 1 of 71 cases and nothing said which.
"""
from __future__ import annotations

import re

LIMIT = 6000          # characters, the end of the output included
TAIL = 800            # the runner's own counts

_FAILED = re.compile(r"^( *)not ok \d+ - .*$", re.MULTILINE)


def failure(out: str) -> str:
    """Each failed case with its error, then the end of the output. A suite that failed only
    because a case in it did is left out. Output with no such line comes back as its end."""
    blocks = []
    for found in _FAILED.finditer(out):
        indent = found.group(1)
        # the case's report runs from "---" to "..." at two spaces more than its own line
        end = re.compile(rf"^{indent}  \.\.\.$", re.MULTILINE).search(out, found.end())
        block = out[found.start():end.end() if end else found.end()]
        if "failureType: 'subtestsFailed'" not in block:
            blocks.append(block)
    if not blocks:
        return out[-LIMIT:]
    each = (LIMIT - TAIL) // len(blocks)
    named = "\n".join(b if len(b) <= each else b[:max(each, len(b.splitlines()[0]))] + " [cut]" for b in blocks)
    return f"{len(blocks)} failed:\n{named}\n\n{out[-TAIL:]}"
