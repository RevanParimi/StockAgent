"""Guard against a new delete in the product's code (LOG-2).

The owner's rule (29 Nov 2026): nothing deletes logs or data. Every delete that
is left is listed in ``deletions_allowlist.txt`` (next to this script) with
what it removes and why that is allowed. A new one fails this check until it
either keeps what it removes or is listed with its reason. Where each stands,
and what the guard cannot see, is in ``docs/modules/DELETIONS.md``.

What counts as a delete (in core/, services/, src/ and scripts/):

* removing a file or folder: ``unlink``, ``rmtree``, ``rmdir``,
  ``removedirs`` (called or passed on), ``os.remove``, and any of these
  imported by name;
* truncating a file: a ``.truncate(...)`` call;
* SQL that removes rows, tables or columns: ``DELETE FROM``, ``DROP TABLE``,
  ``DROP COLUMN``, ``TRUNCATE TABLE``, and ``INSERT OR REPLACE`` /
  ``REPLACE INTO``, which SQLite carries out as a delete and an insert. The
  kind names the table (``sql-delete:chat_turns``; ``?`` when the name is
  filled in at run time), so one delete cannot be swapped for another.

It cannot see an overwrite (a file opened with mode "w", ``os.replace`` over a
record, a list cut to its last N entries before it is written back, an
``UPDATE`` or ``ON CONFLICT ... DO UPDATE``), a setting changed to keep less,
SQL assembled from pieces, ``from shutil import *``, a shell command or a
third-party call that deletes. DELETIONS.md lists what was found by reading.

One entry per line: ``path | function | kind | count | class | reason``. The
function is the innermost enclosing one with its class (``Store.prune``), or
``<module>``. Keys carry no line number, so moving code does not trip the check.
The class ``pending`` (still deleted, to be archived by LOG-2 step B) is open
only to the places named in ``PENDING``: a new delete cannot take it.

Usage (repository root)::

    python scripts/ci/check_deletions.py            # check; exit 1 on drift
    python scripts/ci/check_deletions.py --list     # every delete found, with its line
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ALLOWLIST = Path(__file__).with_name("deletions_allowlist.txt")
_WALK_DIRS = ("core", "services", "src", "scripts")

# Why a delete may stay. "pending" is not a reason to delete: it marks a record
# that is still deleted today and that a named later step turns into an archive.
CLASSES = {
    "temp": "a temporary or half-written file this code made",
    "cache": "a cache or working file that can be built again",
    "copy": "a copy of something that is kept elsewhere",
    "login": "an expired or revoked login token",
    "privacy": "an erasure or opt-out the person asked for",
    "kept": "the record is copied to an archive first; the reason says where",
    "pending": "a record still deleted; the reason names the step that archives it",
}

# The records still deleted when the guard was written (30 Nov 2026). LOG-2 step
# B removes a place from here and from the list as it archives it. Do not add.
PENDING = frozenset({
    ("core/portfolio/retention.py", "_prune_outbox", "sql-delete:outbox"),
    ("core/portfolio/retention.py", "_prune_ticker_verdicts", "sql-delete:ticker_verdicts"),
    ("services/api/routes/ui_data.py", "_cleanup_ticker_rl_data", "rmtree"),
    ("services/background/macro_news_cache.py", "MacroNewsCache._cleanup_old_files", "unlink"),
    ("services/data/stores/chat_session_store.py", "append_turns", "sql-delete:chat_turns"),
    ("services/data/stores/chat_session_store.py", "sweep_expired", "sql-delete:chat_turns"),
    ("services/data/stores/score_store.py", "ScoreStore.prune_old_records",
     "sql-delete:score_history"),
})

_ATTRIBUTE_KINDS = {"unlink": "unlink", "rmtree": "rmtree", "rmdir": "rmdir",
                    "removedirs": "rmdir"}
_FROM_IMPORTS = {("os", "remove"): "remove", ("os", "unlink"): "unlink",
                 ("os", "rmdir"): "rmdir", ("os", "removedirs"): "rmdir",
                 ("shutil", "rmtree"): "rmtree"}
# Each pattern's one group is the table (or column) it removes from; "?" stands
# for a name filled in at run time.
_NAME = r"[\s\"'`\[]*([A-Za-z_][A-Za-z0-9_.]*|\?)?"
_SQL = (("sql-delete", re.compile(r"\b(?:DELETE\s+FROM|TRUNCATE\s+TABLE)\b" + _NAME, re.IGNORECASE)),
        ("sql-drop", re.compile(r"\bDROP\s+(?:TABLE|COLUMN)\b(?:\s+IF\s+EXISTS\b)?" + _NAME,
                                re.IGNORECASE)),
        ("sql-replace", re.compile(r"(?:\bINSERT\s+OR\s+REPLACE(?:\s+INTO)?\b|"
                                   r"(?<!\bOR )\bREPLACE\s+INTO\b)" + _NAME, re.IGNORECASE)))


class _Finder(ast.NodeVisitor):
    def __init__(self, tree: ast.Module) -> None:
        self.found: list[tuple[str, str, int]] = []       # (function, kind, line)
        self._scope: list[str] = []
        self._os_names: set[str] = set()
        self._imported: dict[str, str] = {}               # local name -> kind
        for node in ast.walk(tree):                       # imports anywhere in the file
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == "os" or (alias.name.startswith("os.") and not alias.asname):
                        self._os_names.add(alias.asname or "os")  # "import os.path" binds os
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    kind = _FROM_IMPORTS.get((node.module or "", alias.name))
                    if kind:
                        self._imported[alias.asname or alias.name] = kind

    def _add(self, kind: str, line: int) -> None:
        self.found.append((".".join(self._scope) or "<module>", kind, line))

    def _sql(self, text: str, line: int) -> None:
        for kind, pattern in _SQL:
            for table in pattern.findall(text):
                self._add(f"{kind}:{(table or '?').lower()}", line)

    def _scoped(self, node) -> None:
        self._scope.append(node.name)
        self.generic_visit(node)
        self._scope.pop()

    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = _scoped

    def visit_Expr(self, node: ast.Expr) -> None:
        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            return                                        # a docstring or a bare note
        self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, str):
            self._sql(node.value, node.lineno)

    def visit_JoinedStr(self, node: ast.JoinedStr) -> None:
        # An f-string is read as one text, so "DELETE FROM {table}" is seen.
        self._sql("".join(part.value if isinstance(part, ast.Constant) else " ? "
                          for part in node.values), node.lineno)
        for part in node.values:
            if isinstance(part, ast.FormattedValue):
                self.visit(part.value)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        kind = _ATTRIBUTE_KINDS.get(node.attr)
        if kind is None and node.attr == "remove" and isinstance(node.value, ast.Name) \
                and node.value.id in self._os_names:
            kind = "remove"                               # a list's .remove() is not one
        if kind:
            self._add(kind, node.lineno)
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Load) and node.id in self._imported:
            self._add(self._imported[node.id], node.lineno)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Attribute) and node.func.attr == "truncate":
            self._add("truncate", node.lineno)
        self.generic_visit(node)


def find_in_source(source: str, filename: str = "<source>") -> list[tuple[str, str, int]]:
    """Every delete in one file's source: (function, kind, line)."""
    tree = ast.parse(source, filename)
    finder = _Finder(tree)
    finder.visit(tree)
    return finder.found


def scan(root: Path = ROOT) -> dict[tuple[str, str, str], list[int]]:
    """(path, function, kind) -> the lines that hold such a delete."""
    found: dict[tuple[str, str, str], list[int]] = {}
    for top in _WALK_DIRS:
        for path in sorted((root / top).rglob("*.py")):
            if "node_modules" in path.parts:
                continue
            rel = path.relative_to(root).as_posix()
            for function, kind, line in find_in_source(path.read_text(encoding="utf-8-sig"), rel):
                found.setdefault((rel, function, kind), []).append(line)
    return {key: sorted(lines) for key, lines in found.items()}


def read_allowlist(path: Path = ALLOWLIST) -> tuple[dict[tuple[str, str, str], int], list[str]]:
    """((path, function, kind) -> how many are allowed, problems in the file)."""
    allowed: dict[tuple[str, str, str], int] = {}
    problems: list[str] = []
    if not path.exists():
        return allowed, [f"the allow-list {path.name} is missing"]
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|", 5)]
        where = f"{path.name}:{number}"
        if len(parts) != 6:
            problems.append(f"{where}: needs 'path | function | kind | count | class | reason'")
            continue
        file, function, kind, count, cls, reason = parts
        if cls not in CLASSES:
            problems.append(f"{where}: unknown class {cls!r} (use {', '.join(CLASSES)})")
        if len(reason.split()) < 4:
            problems.append(f"{where}: give the reason: what is removed and why it may be")
        if not count.isdigit() or int(count) < 1:
            problems.append(f"{where}: the count must be a number of 1 or more")
            continue
        key = (file, function, kind)
        if cls == "pending" and key not in PENDING:
            problems.append(f"{where}: 'pending' is only for the records still deleted on "
                            "30 Nov 2026; keep what this removes, or give its real reason")
        if key in allowed:
            problems.append(f"{where}: a second entry for {' | '.join(key)}; use its count")
        allowed[key] = int(count)
    return allowed, problems


def check(root: Path = ROOT, allowlist: Path = ALLOWLIST) -> list[str]:
    """Every problem: a delete the list does not allow, an entry with nothing
    behind it, or a line of the list that cannot be read. [] is a pass."""
    found = scan(root)
    allowed, problems = read_allowlist(allowlist)
    counts = Counter({key: len(lines) for key, lines in found.items()})
    for key in sorted(counts):
        extra = counts[key] - allowed.get(key, 0)
        if extra > 0:
            path, function, kind = key
            lines = ", ".join(str(n) for n in found[key])
            problems.append(f"NEW delete: {path} {function} [{kind}] at line(s) {lines}: "
                            f"{counts[key]} found, {allowed.get(key, 0)} allowed")
    for key in sorted(allowed):
        if allowed[key] > counts.get(key, 0):
            problems.append(f"STALE entry: {' | '.join(key)} allows {allowed[key]}, "
                            f"{counts.get(key, 0)} found. Lower its count or remove it.")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--list", action="store_true", help="print every delete found")
    args = parser.parse_args(argv)
    if args.list:
        for (path, function, kind), lines in sorted(scan().items()):
            print(f"{path} | {function} | {kind} | {len(lines)} | lines "
                  f"{', '.join(str(n) for n in lines)}")
        return 0
    problems = check()
    for line in problems:
        print(line)
    if problems:
        print(f"\n{len(problems)} problem(s). Nothing deletes logs or data (LOG-2): keep what "
              "the code removes, or add it to scripts/ci/deletions_allowlist.txt with its reason "
              "and to docs/modules/DELETIONS.md.")
        return 1
    allowed, _ = read_allowlist()
    print(f"deletions guard: OK ({sum(allowed.values())} listed deletes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
