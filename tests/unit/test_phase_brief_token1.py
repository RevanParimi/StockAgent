"""TOKEN-1: the phase brief (step B) and HANDOFF.md's 8 KB limit (step E)."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from core.ops.watchdog.registry import MANUAL_CHECK, Watch

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


brief = _load("phase_brief", "scripts/docs/phase_brief.py")
size_check = _load("check_handoff_size_t", "scripts/ci/check_handoff_size.py")

HANDOFF = """# Current handoff - 2026-12-03

## Now

- **Next: X-3.** The first line of Now.
- It runs ₹ arrows ─► and a second line.

## Waits for you

- a question that the brief does not print

## 3 Dec: an entry

- text

# START HERE — standing rules

- a standing rule
"""


def task(tid, status="todo", scope="planned", deps=(), **extra):
    return {"id": tid, "status": status, "scope": scope, "depends_on": list(deps), **extra}


def ids(tasks):
    return [t["id"] for t in tasks]


def watch(wid, due, deadline, needs="read", manual=True):
    return Watch(id=wid, story=wid, title="t", check=MANUAL_CHECK if manual else "coded",
                 since=datetime(2026, 11, 1, tzinfo=timezone.utc), deadline=deadline,
                 needs=needs if manual else "", due=due)


# --- the queue and the story's row ---------------------------------------------------------------

TASKS = [
    task("D-1", "done"),
    task("B-1", "blocked"),
    task("S-1", scope="stretch"),
    task("W-1", deps=["B-1"]),            # waits for an unfinished story
    task("R-1", deps=["D-1"]),
    task("R-2"),
    task("U-1", deps=["NOPE"]),           # a dependency that does not exist is not done
]


def test_ready_stories_are_the_planned_todo_ones_with_done_dependencies_in_state_order():
    in_flight, ready = brief.queue(TASKS)
    assert in_flight == [] and ids(ready) == ["R-1", "R-2"]


def test_a_story_in_flight_comes_before_the_hint_and_the_active_one_before_the_others():
    tasks = TASKS + [task("V-1", "review_required"), task("P-1", "in_progress")]
    state = {"tasks": tasks, "next_task": "R-2", "active_task": "P-1"}
    assert ids(brief.queue(tasks)[0]) == ["V-1", "P-1"]
    assert brief.selected(state)["id"] == "P-1"
    assert brief.selected({**state, "active_task": "R-2"})["id"] == "V-1"
    assert brief.selected({**state, "tasks": tasks + [task("C-1", "changes_requested")],
                           "active_task": "C-1"})["id"] == "C-1"


def test_without_one_in_flight_the_row_is_the_hint_and_a_differing_first_ready_is_said():
    state = {"tasks": TASKS, "next_task": "R-2", "active_task": "R-2"}
    assert brief.selected(state)["id"] == "R-2"
    assert "note: next_task is R-2, the first ready story is R-1" in brief.queue_part(state)
    assert "note:" not in brief.queue_part({**state, "next_task": "R-1"})
    assert brief.selected({"tasks": TASKS, "next_task": "GONE"})["id"] == "R-1"
    assert brief.selected(state, "S-1")["id"] == "S-1"
    assert brief.selected(state, "GONE") is None


def test_the_rows_dependencies_carry_their_status_and_a_blocked_reason_is_shown():
    state = {"tasks": [task("D-1", "done"), task("W-2", "blocked", deps=["D-1", "NOPE"],
                                                 blocked_reason="waits for a word")]}
    part = brief.story_part(state, state["tasks"][1])
    assert "depends_on: D-1 (done), NOPE (unknown)" in part
    assert "blocked_reason: waits for a word" in part and "full row" not in part


def test_a_cut_or_unshown_field_of_the_row_is_named():
    row = task("W-3", blocked_reason="why " * 400, owner_decisions="the owner said", empty_field=None)
    part = brief.story_part({"tasks": [row]}, row)
    assert "full row in STATE.json; cut here: blocked_reason; not shown: owner_decisions" in part
    assert "empty_field" not in part and "the owner said" not in part


# --- watches --------------------------------------------------------------------------------------

def test_watches_show_the_late_ones_and_the_due_manual_ones_by_deadline():
    today = date(2026, 12, 3)
    watches = [
        watch("LATE-W1", date(2026, 11, 1), date(2026, 12, 2)),
        watch("COUNT-LATE", None, date(2026, 11, 30), manual=False),
        watch("COUNT-OK", None, date(2026, 12, 30), manual=False),   # counts by itself
        watch("TODAY-W1", date(2026, 12, 3), date(2026, 12, 3)),     # due and last day today
        watch("TOMORROW-W1", date(2026, 12, 4), date(2026, 12, 10)),
        watch("EYES-W1", date(2026, 11, 20), date(2027, 1, 15), needs="eyes"),
        watch("NODUE-W1", None, date(2026, 12, 30)),
    ]
    part = brief.watch_part(watches, today)
    assert "past deadline 2, due for a read 1, due for the owner's eyes 1" in part
    assert "PAST DEADLINE (extend or close): 30 Nov: COUNT-LATE; 2 Dec: LATE-W1" in part
    assert "reads with a deadline within 7 days: 3 Dec: TODAY-W1" in part
    assert "owner's eyes: 15 Jan 2027: EYES-W1" in part
    for absent in ("COUNT-OK", "TOMORROW-W1", "NODUE-W1", "more reads"):
        assert absent not in part
    quiet = brief.watch_part([], today)
    assert "PAST DEADLINE (extend or close): none" in quiet and "past deadline 0" in quiet


def test_a_read_is_named_within_seven_days_of_its_deadline_and_counted_beyond():
    today = date(2026, 12, 3)
    part = brief.watch_part([watch("NEAR-W1", date(2026, 12, 1), date(2026, 12, 10)),
                             watch("FAR-W1", date(2026, 12, 1), date(2026, 12, 11))], today)
    assert "10 Dec: NEAR-W1" in part and "FAR-W1" not in part
    assert "1 more reads due, deadlines later" in part and "due for a read 2" in part


def test_many_watches_hide_neither_the_late_ones_nor_the_owners_eyes():
    """The registry as it can stand in mid-December: dozens past their deadline, dozens due."""
    today = date(2026, 12, 16)
    late = [watch(f"LATE-{i:02d}-W1", date(2026, 11, 20), date(2026, 12, 4 + i % 11))
            for i in range(32)]
    eyes = [watch(f"EYES-{i}-W1", date(2026, 11, 20), date(2027, 1, 15), needs="eyes")
            for i in range(5)]
    reads = [watch(f"READ-{i:02d}-W1", date(2026, 12, 1), date(2026, 12, 17 + i % 14))
             for i in range(28)]
    part = brief.watch_part(late + eyes + reads, today)
    assert "past deadline 32, due for a read 28, due for the owner's eyes 5" in part
    for w in late + eyes:
        assert w.id in part, w.id
    assert len(part.encode("utf-8")) <= brief.WATCH_BYTES


# --- HANDOFF.md -----------------------------------------------------------------------------------

def test_now_is_the_text_under_its_heading_only():
    now = brief.now_section(HANDOFF)
    assert now.startswith("- **Next: X-3.**") and now.endswith("a second line.")
    assert "question" not in now and "standing rule" not in now
    assert brief.now_section("# H\n\n## Other\n- x\n") is None


def test_the_current_section_ends_at_the_next_first_level_heading():
    section = size_check.current_section(HANDOFF)
    assert section.endswith("- text\n\n") and "START HERE" not in section
    fenced = "# A\n```\n# not a heading\n```\nmore\n# B\n"
    assert size_check.current_section(fenced) == "# A\n```\n# not a heading\n```\nmore\n"
    assert size_check.current_section("# only\nx\n") == "# only\nx\n"
    with pytest.raises(ValueError):
        size_check.current_section("no heading\n")


def test_the_size_limit_counts_utf8_bytes_and_8192_passes_8193_fails(tmp_path, capsys):
    head = "# H\n"                                              # 4 bytes
    path = tmp_path / "HANDOFF.md"
    fill = "₹" * 2729 + "a"                                     # 2729*3 + 1 = 8188 bytes
    path.write_bytes((head + fill + "# not at a line start").encode("utf-8"))
    assert size_check.section_bytes(path.read_text(encoding="utf-8")) > size_check.LIMIT_BYTES
    path.write_bytes((head + fill + "\n# next\nignored " * 1).encode("utf-8"))
    assert size_check.section_bytes(path.read_text(encoding="utf-8")) == 8193
    assert size_check.main(path) == 1
    said = capsys.readouterr().out
    assert "over 8,192" in said and "take out 1 bytes or more" in said
    path.write_bytes((head + fill[:-1] + "\n# next\n").encode("utf-8"))
    assert size_check.section_bytes(path.read_text(encoding="utf-8")) == 8192
    assert size_check.main(path) == 0
    assert size_check.main(tmp_path / "missing.md") == 1


def test_the_repositorys_own_handoff_is_within_its_8_kb():
    assert size_check.LIMIT_BYTES == 8192
    assert size_check.main() == 0


def test_ci_runs_the_size_check():
    lines = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8").splitlines()
    assert "run: python scripts/ci/check_handoff_size.py" in [line.strip() for line in lines]


# --- clipping and the whole brief -----------------------------------------------------------------

def test_clipping_never_splits_a_character_and_stays_within_the_bytes():
    out = brief.clip("₹" * 100, 20)
    assert len(out.encode("utf-8")) <= 20 and out.endswith(" …") and "�" not in out
    assert brief.clip("short", 20) == "short"
    lines = brief.clip_lines("aaaa\nbbbb\ncccc\ndddd", 14, "…more")
    assert lines == "aaaa\n…more" and len(lines.encode("utf-8")) <= 14
    one = brief.clip_lines("x" * 100, 30, "…more")
    assert one.endswith("…more") and len(one.encode("utf-8")) <= 30


def _repo(tmp_path: Path, state: dict, handoff: str = HANDOFF) -> Path:
    root = tmp_path / "box/StockAgent"
    (root / "docs/planning/PI-2026-09").mkdir(parents=True)
    (root / "config").mkdir()
    (root / "docs/planning/PI-2026-09/STATE.json").write_text(json.dumps(state), encoding="utf-8")
    (root / "docs/planning/PI-2026-09/HANDOFF.md").write_bytes(handoff.encode("utf-8"))
    (root / "config/milestones.yaml").write_text(
        "watches:\n  - id: A-W1\n    story: A\n    title: t\n    check: manual_confirmation\n"
        "    needs: read\n    since: 2020-01-01\n    due: 2020-01-02\n    deadline: 2020-01-03\n"
        "    action: look\n", encoding="utf-8")
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for cmd in (["init", "-q", "-b", "main"], ["add", "."], ["commit", "-qm", "base"],
                ["update-ref", "refs/remotes/origin/main", "HEAD"]):
        subprocess.run(["git", "-C", str(root), *cmd], check=True, env=env, capture_output=True)
    return root


def _state(**extra) -> dict:
    return {"updated_at": "2026-12-03", "active_task": "X-3", "next_task": "X-3",
            "next_phase": "go", "tasks": [task("X-3", title="The story", story="stories/X-3.md"),
                                          task("Z-9", "done", secret_field="NEVER-PRINTED")],
            "history": [{"event": "OLD-HISTORY"}], **extra}


def test_the_brief_holds_its_parts_and_never_the_whole_state(tmp_path):
    root = _repo(tmp_path, _state())
    code, out = brief.build(root, tmp_path / "box/autopilot/autopilot.sh",
                            datetime(2026, 12, 3, 18, 0, tzinfo=timezone.utc))
    assert code == 0, out
    assert out.startswith("PHASE BRIEF · Thu 03 Dec 2026 23:30 IST")
    assert "not on this device" in out
    assert "next_phase: go" in out and "== story X-3" in out and "title: The story" in out
    assert "PAST DEADLINE (extend or close): 3 Jan 2020: A-W1" in out
    assert "(current section" in out and "The first line of Now." in out
    assert "HANDOFF's current section names it: NO" in out
    assert ("push window: closed, data_backup_nightly started at 23:30 and may still run; opens Fri 04 Dec 00:10 IST"
            in out.split("== git\n", 1)[1].split("\n== ", 1)[0])     # in the git part (HARNESS-1)
    assert "NEVER-PRINTED" not in out and "OLD-HISTORY" not in out and "standing rule" not in out


def test_the_brief_stays_under_6_kb_however_long_the_records_are(tmp_path):
    long = "₹ long words " * 2000
    tasks = [task(f"T-{i}", title=long, blocked_reason=long, origin=long, sequencing_note=long,
                  review_lane=long) for i in range(30)]
    handoff = "# H\n\n## Now\n\n" + "".join(f"- line {i} ₹ {'x' * 60}\n" for i in range(400))
    root = _repo(tmp_path, _state(next_task="T-0", next_phase=long, tasks=tasks), handoff)
    code, out = brief.build(root, tmp_path / "nowhere", datetime.now(timezone.utc))
    assert code == 0
    assert len(out.encode("utf-8")) <= 6 * 1024, len(out.encode("utf-8"))
    assert "== story T-0" in out and "== watches" in out
    assert "- line 0 ₹" in out and "cut at the brief's 6 KB" in out     # what is cut is said


@pytest.mark.skipif(sys.platform == "win32", reason="the autopilot is the code-server's (a shell script)")
def test_the_box_checks_exit_code_is_the_briefs(tmp_path):
    root = _repo(tmp_path, _state())
    autopilot = tmp_path / "box/autopilot/autopilot.sh"
    autopilot.parent.mkdir()
    autopilot.write_text("#!/bin/sh\n[ \"$1\" = check ] || exit 9\necho 'box: BOOT unseen'\nexit 10\n")
    autopilot.chmod(0o755)
    done = subprocess.run([sys.executable, str(ROOT / "scripts/docs/phase_brief.py"),
                           "--root", str(root)], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 10, done.stdout + done.stderr
    assert "== box check (exit 10, HELD" in done.stdout and "box: BOOT unseen" in done.stdout


def test_the_brief_shows_the_other_sessions_where_the_autopilot_lists_them(tmp_path):
    """HARNESS-33: the list is sessions.py beside autopilot.sh; a phase must see it, however long."""
    root = _repo(tmp_path, _state())
    autopilot = tmp_path / "autopilot" / "autopilot.sh"
    autopilot.parent.mkdir()
    now = datetime(2026, 12, 3, 10, 0, tzinfo=brief.IST)
    assert "other Claude sessions" not in brief.build(root, autopilot, now)[1]
    (autopilot.parent / "sessions.py").write_text(
        "import sys\n"
        "print('== other Claude sessions from ' + sys.argv[sys.argv.index('--workspace') + 1])\n"
        "print('working · Lane 2 · task SA-031')\n"
        "for n in range(200): print('idle · another one', n)\n", encoding="utf-8")
    text = brief.build(root, autopilot, now)[1]
    assert f"== other Claude sessions from {tmp_path}" in text
    assert "working · Lane 2 · task SA-031" in text
    assert "… more: python3 -I ../autopilot/sessions.py --brief" in text and "another one 199" not in text
    assert len(text.encode("utf-8")) < 6 * 1024


def test_a_list_of_sessions_that_fails_is_said(tmp_path):
    root = _repo(tmp_path, _state())
    autopilot = tmp_path / "autopilot" / "autopilot.sh"
    autopilot.parent.mkdir()
    (autopilot.parent / "sessions.py").write_text("raise SystemExit(3)\n", encoding="utf-8")
    text = brief.build(root, autopilot, datetime(2026, 12, 3, 10, 0, tzinfo=brief.IST))[1]
    assert "other Claude sessions: UNREADABLE (exit 3)" in text


def test_an_autopilot_phase_that_cannot_find_the_box_check_is_held(tmp_path):
    root = _repo(tmp_path, _state())
    now = datetime.now(timezone.utc)
    code, out = brief.build(root, tmp_path / "nowhere/autopilot.sh", now, in_autopilot=True)
    assert code == 11 and "HELD" in out and "== story X-3" in out
    env = {**os.environ, "AUTOPILOT_RUN_ID": "1204-0000-p1"}
    done = subprocess.run([sys.executable, str(ROOT / "scripts/docs/phase_brief.py"),
                           "--root", str(root)], capture_output=True, text=True, encoding="utf-8",
                          env=env)
    assert done.returncode == 11, done.stdout + done.stderr


def test_a_record_that_cannot_be_read_is_loud_and_exits_2(tmp_path):
    root = _repo(tmp_path, _state())
    now = datetime.now(timezone.utc)
    (root / "docs/planning/PI-2026-09/STATE.json").write_text("{ broken", encoding="utf-8")
    code, out = brief.build(root, tmp_path / "nowhere", now)
    assert code == 2 and "STATE.json: UNREADABLE" in out and "== watches" in out
    (root / "config/milestones.yaml").write_text("watches: [ {}", encoding="utf-8")
    shutil.rmtree(root / "docs/planning/PI-2026-09")
    code, out = brief.build(root, tmp_path / "nowhere", now)
    assert code == 2 and "watches: UNREADABLE" in out and "HANDOFF.md: UNREADABLE" in out


def test_an_unknown_story_is_said_and_exits_2(tmp_path):
    root = _repo(tmp_path, _state())
    code, out = brief.build(root, tmp_path / "nowhere", datetime.now(timezone.utc), "GONE-1")
    assert code == 2 and "no task of that id" in out


# --- HARNESS-30: a true dependency, the owner's order, and a run nobody watches -------------------

AT = datetime(2026, 12, 23, 8, 0, tzinfo=brief.IST)


def paper(status="in_progress", **extra):
    return task("PAPER-A", status, **extra)


def test_a_story_that_only_comes_after_waits_while_the_one_in_front_can_run():
    after = task("H-1", comes_after=["PAPER-A"])
    other = task("R-1")
    for front in (paper(), paper("todo")):
        ready = brief.queue([front, after, other], AT)[1]
        assert "H-1" not in ids(ready) and "R-1" in ids(ready), front["status"]
    for front in (paper("blocked"), paper("todo", deps=["NOPE"]), paper("done")):
        assert ids(brief.queue([front, after, other], AT)[1]) == ["H-1", "R-1"], front


def test_a_true_dependency_holds_however_the_one_in_front_stands():
    assert brief.queue([paper("blocked"), task("H-1", deps=["PAPER-A"])], AT)[1] == []


def test_an_order_that_holds_every_story_holds_none():
    tasks = [task("A-1", comes_after=["B-1"]), task("B-1", comes_after=["A-1"])]
    assert ids(brief.queue(tasks, AT)[1]) == ["A-1", "B-1"]


def test_a_story_waiting_on_a_run_is_not_in_flight_until_the_file_or_the_time(tmp_path):
    done = tmp_path / "run.report"
    waits = paper(waits_for_run={"done_file": str(done), "look_at": "2026-12-23 09:30"})
    after, other = task("H-1", comes_after=["PAPER-A"]), task("R-1")
    state = {"tasks": [waits, after, other], "next_task": "PAPER-A", "active_task": "PAPER-A"}
    in_flight, ready = brief.queue(state["tasks"], AT)
    assert in_flight == [] and ids(ready) == ["H-1", "R-1"]      # the order behind it goes ahead
    assert brief.selected(state, now=AT)["id"] == "H-1"
    said = brief.queue_part(state, AT)
    assert "waiting on a background run" in said and "PAPER-A" in said and "09:30" in said

    late = datetime(2026, 12, 23, 9, 30, tzinfo=brief.IST)
    assert ids(brief.queue(state["tasks"], late)[0]) == ["PAPER-A"]  # a run that died is looked at
    done.write_text("x")
    in_flight, ready = brief.queue(state["tasks"], AT)
    assert ids(in_flight) == ["PAPER-A"] and ids(ready) == ["R-1"]
    assert brief.selected(state, now=AT)["id"] == "PAPER-A"


def test_a_todo_story_waiting_on_a_run_is_not_ready_and_holds_nothing():
    waits = paper("todo", waits_for_run={"done_file": "/nowhere/x", "look_at": "2026-12-23 09:30"})
    tasks = [waits, task("H-1", comes_after=["PAPER-A"])]
    assert ids(brief.queue(tasks, AT)[1]) == ["H-1"]
    assert brief.selected({"tasks": tasks, "next_task": "PAPER-A"}, now=AT)["id"] == "H-1"


def test_a_held_story_named_by_the_hint_is_not_selected():
    state = {"tasks": [paper("todo"), task("H-1", comes_after=["PAPER-A"])], "next_task": "H-1"}
    assert brief.selected(state, now=AT)["id"] == "PAPER-A"


def test_a_run_that_has_ended_is_taken_up_before_the_active_story(tmp_path):
    done = tmp_path / "run.report"
    done.write_text("x")
    ran = paper(waits_for_run={"done_file": str(done), "look_at": "2026-12-23 09:30"})
    tasks = [task("P-1", "in_progress"), ran]
    assert brief.selected({"tasks": tasks, "active_task": "P-1"}, now=AT)["id"] == "PAPER-A"


def test_a_wait_that_cannot_be_read_is_no_wait():
    for bad in ("soon", {"look_at": "2026-12-23 09:30"}, {"done_file": "/nowhere", "look_at": "later"}, {},
                {"done_file": "~no_such_user_here/x", "look_at": "2026-12-23 09:30"}):
        assert ids(brief.queue([paper(waits_for_run=bad)], AT)[0]) == ["PAPER-A"], bad


def test_the_brief_says_which_story_the_order_holds():
    said = brief.queue_part({"tasks": [paper(), task("H-1", comes_after=["PAPER-A"])]}, AT)
    assert "H-1 (after PAPER-A)" in said
    row = brief.story_part({"tasks": [paper()]}, task("H-1", comes_after=["PAPER-A"]))
    assert "comes_after: PAPER-A" in row
