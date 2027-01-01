"""LEARN-1: the second, blind reading of judged reasons (scripts/reasons_check.py).
The card's gate: 20 rows read again without the first reading, 16 agreeing."""
from __future__ import annotations

import json

import pytest

from scripts import reasons_check


def _row(n, status="failed", return_pct=-12.34):
    fact = {"id": "F1", "date": "2026-09-15", "text": f"order {n} was cancelled"}
    judged = status != "cannot_tell"
    return {"key": f"sale:t{n}", "symbol": f"CO{n}", "start_on": "2026-09-01",
            "return_pct": return_pct, "gained": False, "box": "wrong_lost",
            "verdict": {"held": "right", "failed": "wrong"}.get(status, status),
            "facts": [fact],
            "reasons": [{"claim": "The order book will grow", "kind": "order_book",
                         "status": status, "fact": "F1" if judged else "",
                         "why": "FIRST READING" if judged else ""}]}


def _answer(status, fact="F1"):
    return {"reasons": [{"n": 1, "status": status, "fact": fact}]}


def _gate(rows, second):
    out = reasons_check.score(rows, second)
    return out["rows"], out["agreed"], out["passed"]


def test_the_sheet_shows_the_reasons_and_facts_and_not_the_first_reading():
    text = reasons_check.sheet([_row(1)])
    assert "sale:t1" in text and "The order book will grow" in text
    assert "order 1 was cancelled" in text
    for hidden in ("FIRST READING", "wrong_lost", "-12.34", "12.34"):
        assert hidden not in text


def test_the_sheet_takes_the_first_20_rows_with_a_judged_reason():
    rows = [_row(0, "cannot_tell")] + [_row(n) for n in range(1, 26)]
    keys = [r["key"] for r in reasons_check.sample(rows)]
    assert keys == [f"sale:t{n}" for n in range(1, 21)]
    assert "sale:t21" not in reasons_check.sheet(rows)


def test_16_of_20_agreeing_passes_and_15_does_not():
    rows = [_row(n) for n in range(1, 21)]
    second = {r["key"]: _answer("failed") for r in rows}
    for n in range(1, 5):
        second[f"sale:t{n}"] = _answer("held")
    assert _gate(rows, second) == (20, 16, True)
    second["sale:t5"] = _answer("held")
    assert _gate(rows, second) == (20, 15, False)


def test_a_row_the_second_reading_leaves_out_or_cannot_cite_does_not_agree():
    rows = [_row(n) for n in range(1, 4)]
    second = {"sale:t1": _answer("failed"), "sale:t2": _answer("failed", fact="F9")}
    assert reasons_check.score(rows, second)["agreed"] == 1


def test_fewer_than_20_rows_never_pass():
    rows = [_row(n) for n in range(1, 20)]
    second = {r["key"]: _answer("failed") for r in rows}
    assert _gate(rows, second) == (19, 19, False)


def test_the_same_verdict_from_opposite_readings_does_not_agree():
    row = _row(1)
    row["reasons"] = [{**row["reasons"][0], "status": "held", "kind": "results"},
                      {**row["reasons"][0], "claim": "Margins will hold", "status": "failed"}]
    row["verdict"] = "mixed"
    swapped = {"reasons": [{"n": 1, "status": "failed", "fact": "F1", "kind": "results"},
                           {"n": 2, "status": "held", "fact": "F1", "kind": "policy"}]}
    out = reasons_check.score([row], {row["key"]: swapped})
    assert out["agreed"] == 0 and (out["same_kind"], out["reasons"]) == (1, 2)


def test_after_a_fix_only_rows_judged_since_are_read_again():
    old = [{**_row(n), "judged_at": "2026-09-30T18:00:00+00:00"} for n in range(1, 4)]
    new = [{**_row(n), "judged_at": "2026-10-05T18:00:00+00:00"} for n in range(4, 6)]
    keys = [r["key"] for r in reasons_check.sample(old + new, after="2026-10-01")]
    assert keys == ["sale:t4", "sale:t5"]


def test_the_command_writes_the_sheet_and_scores_the_answers(tmp_path, capsys):
    rows = [{**_row(n), "judged_at": "2026-10-05T18:00:00+00:00"} for n in range(1, 21)]
    (tmp_path / "reason_judgements.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows))
    assert reasons_check.main(["sheet", "--folder", str(tmp_path)]) == 0
    assert "Row key: sale:t20" in capsys.readouterr().out
    answers = tmp_path / "answers.json"
    answers.write_text(json.dumps({r["key"]: _answer("failed") for r in rows}))
    assert reasons_check.main(["score", str(answers), "--folder", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["agreed"] == 20
    assert reasons_check.main(["score", str(answers), "--folder", str(tmp_path),
                               "--after", "2026-11-01"]) == 1
    with pytest.raises(SystemExit):        # not a date: never a quiet, wrong cut
        reasons_check.main(["sheet", "--folder", str(tmp_path), "--after", "2026-9-30"])
