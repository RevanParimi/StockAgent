"""LEARN-1: the second, blind reading of the judged reasons (the card's gate).

The nightly judge (core/audit/reasons.py) is trusted only if a second reading
of 20 of its rows, made without seeing its answers, gives every reason the
same held, failed or cannot tell on 16 or more. Until then `audit.reasons_mail` stays off.

  sheet   the first 20 rows with a held or failed reason: the judge's own
          instructions, then each row's reasons and facts. No status, no
          price, no result. Give the reader this text and nothing else.
  score   compares the reader's answers, a JSON object
          {"<row key>": {"reasons": [...]}}, with the rows. The same code
          rules apply to both readings (a status without a given fact is
          "cannot tell"); a row left out does not agree.

A judge that failed the gate and was changed is read again on the rows judged
since: `--after YYYY-MM-DD` on both commands (rows are never rewritten).

Reads only. `--folder` is the directory holding reason_judgements.jsonl
(default: the owner's portfolio folder).

Usage (repository root):
    python -B scripts/reasons_check.py sheet [--folder DIR] > sheet.txt
    python -B scripts/reasons_check.py score answers.json [--folder DIR]
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True     # no __pycache__ in /app either

import argparse  # noqa: E402
import json  # noqa: E402
from datetime import date  # noqa: E402
from pathlib import Path  # noqa: E402

_REPO = Path(__file__).resolve().parents[1]
for _p in (str(_REPO), str(_REPO / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from core.audit import reasons  # noqa: E402
from core.config.prompts.shared.reason_judge import REASON_JUDGE_SYSTEM_PROMPT  # noqa: E402

ROWS = 20
AGREE = 16


def sample(rows: list[dict], after: str = "") -> list[dict]:
    """The first 20 rows with a held or failed reason, in the order judged;
    `after` (YYYY-MM-DD) leaves out rows judged before it."""
    return [r for r in rows if r.get("verdict") != reasons.CANNOT_TELL
            and str(r.get("judged_at", ""))[:10] >= after][:ROWS]


def _claims(row: dict) -> list[str]:
    return [r["claim"] for r in row["reasons"]]


def sheet(rows: list[dict], after: str = "") -> str:
    parts = [REASON_JUDGE_SYSTEM_PROMPT, "",
             "Several rows follow. Answer with one JSON object that gives each row's key "
             "an object of the shape above."]
    for row in sample(rows, after):
        parts += ["", f"=== Row key: {row['key']}",
                  reasons.prompt(row["symbol"], row.get("written_on") or row["start_on"],
                                 _claims(row), row["facts"])]
    return "\n".join(parts) + "\n"


def score(rows: list[dict], second: dict, after: str = "") -> dict:
    """A row agrees when every one of its reasons gets the same status: the same
    verdict from opposite readings is no agreement. The kind is counted beside."""
    picked, agreed, total, same_kind = sample(rows, after), 0, 0, 0
    for row in picked:
        answer = second.get(row["key"])
        again = (reasons.check_answer(json.dumps(answer), _claims(row), row["facts"])
                 if answer else None)
        total += len(row["reasons"])
        if again is None:
            continue
        agreed += [r["status"] for r in again] == [r["status"] for r in row["reasons"]]
        same_kind += sum(a["kind"] == b["kind"] for a, b in zip(again, row["reasons"]))
    return {"rows": len(picked), "agreed": agreed,
            "passed": len(picked) == ROWS and agreed >= AGREE,
            "reasons": total, "same_kind": same_kind}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("what", choices=("sheet", "score"))
    parser.add_argument("answers", nargs="?", help="score: the reader's JSON file")
    parser.add_argument("--folder", help="the directory holding reason_judgements.jsonl")
    parser.add_argument("--after", type=date.fromisoformat,
                        help="only rows judged on or after YYYY-MM-DD: after a change to the judge")
    args = parser.parse_args(argv)
    folder = args.folder
    if not folder:
        from core.audit.store import AuditOutcomeStore
        folder = AuditOutcomeStore().path.parent
    rows = reasons.load(folder)
    after = args.after.isoformat() if args.after else ""
    if args.what == "sheet":
        print(sheet(rows, after))
        return 0
    if not args.answers:
        parser.error("score needs the reader's JSON file")
    result = score(rows, json.loads(Path(args.answers).read_text(encoding="utf-8")), after)
    print(json.dumps(result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
