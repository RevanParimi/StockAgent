"""HARNESS-17: a short resume file per unfinished story (check_resume.py, the phase brief's line)."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = _load("check_resume_t", "scripts/ci/check_resume.py")
brief = _load("phase_brief_h17", "scripts/docs/phase_brief.py")


def make_root(tmp_path, statuses, resumes=None):
    """A repository with a STATE of the given {id: status} and resume files {id: text}."""
    pi = tmp_path / check.PI
    (pi / "evidence").mkdir(parents=True)
    tasks = [{"id": i, "status": s, "scope": "planned", "depends_on": []} for i, s in statuses.items()]
    (pi / "STATE.json").write_text(json.dumps({"tasks": tasks}), encoding="utf-8")
    for story_id, text in (resumes or {}).items():
        (pi / "evidence" / f"{story_id}-resume.md").write_bytes(text.encode("utf-8"))
    return tmp_path


def test_a_story_in_flight_without_a_resume_file_fails_for_each_in_flight_status(tmp_path):
    for status in ("in_progress", "changes_requested", "review_required"):
        root = make_root(tmp_path / status, {"X-1": status})
        faults = check.problems(root)
        assert len(faults) == 1 and "X-1" in faults[0] and "no resume file" in faults[0]
        assert check.main(root) == 1


def test_a_story_in_flight_with_a_short_resume_file_passes(tmp_path):
    root = make_root(tmp_path, {"X-1": "in_progress", "X-2": "todo", "X-3": "blocked"},
                     {"X-1": "done: a\nnext: b\n"})
    assert check.problems(root) == [] and check.main(root) == 0


def test_stories_not_in_flight_need_no_resume_file(tmp_path):
    root = make_root(tmp_path, {"A": "todo", "B": "blocked", "C": "done", "D": "paused"})
    assert check.problems(root) == []


def test_the_limit_is_2048_bytes_counted_as_bytes_not_characters(tmp_path):
    ok = make_root(tmp_path / "ok", {"X-1": "in_progress"}, {"X-1": "a" * 2048})
    assert check.problems(ok) == []
    over = make_root(tmp_path / "over", {"X-1": "in_progress"}, {"X-1": "a" * 2049})
    assert any("2,049 bytes" in f for f in check.problems(over))
    wide = make_root(tmp_path / "wide", {"X-1": "in_progress"}, {"X-1": "₹" * 700})   # 700 characters, 2,100 bytes
    assert any("2,100 bytes" in f for f in check.problems(wide))


def test_an_empty_resume_file_of_a_story_in_flight_fails(tmp_path):
    root = make_root(tmp_path, {"X-1": "in_progress"}, {"X-1": "  \n"})
    assert any("empty" in f for f in check.problems(root))


def test_a_done_story_must_not_keep_its_resume_file(tmp_path):
    root = make_root(tmp_path, {"X-1": "done"}, {"X-1": "next: nothing\n"})
    faults = check.problems(root)
    assert len(faults) == 1 and "is done: delete" in faults[0]


def test_a_resume_file_over_the_limit_fails_for_any_status_and_an_orphan_fails(tmp_path):
    root = make_root(tmp_path, {"X-1": "blocked"}, {"X-1": "a" * 3000, "GHOST": "x"})
    faults = check.problems(root)
    assert any("X-1" in f and "over 2,048" in f for f in faults)
    assert any("GHOST" in f and "names no story" in f for f in faults)


def test_unreadable_records_fail_loudly(tmp_path, capsys):
    assert check.main(tmp_path) == 1
    assert "cannot be read" in capsys.readouterr().out


def test_the_repositorys_own_records_pass_apart_from_the_story_being_built_right_now():
    """AGENTS.md step 5 sets the story in progress before editing, so while it is built, its file
    may not exist yet. CI's own step checks the committed state strictly, with no such exemption."""
    active = json.loads((ROOT / check.PI / "STATE.json").read_text(encoding="utf-8")).get("active_task")
    faults = [f for f in check.problems(ROOT)
              if not (active and f.startswith(f"{active} is") and "no resume file" in f)]
    assert faults == []


def test_the_strict_check_has_no_exemption_for_the_active_task(tmp_path):
    root = make_root(tmp_path, {"X-1": "in_progress"})
    state = json.loads((root / check.PI / "STATE.json").read_text(encoding="utf-8"))
    state["active_task"] = "X-1"
    (root / check.PI / "STATE.json").write_text(json.dumps(state), encoding="utf-8")
    assert check.main(root) == 1


def test_a_todo_story_that_keeps_a_resume_file_fails(tmp_path):
    root = make_root(tmp_path, {"X-1": "todo"}, {"X-1": "next: b\n"})
    assert any("is todo: delete" in f for f in check.problems(root))


def test_a_file_of_only_a_byte_order_mark_is_empty(tmp_path):
    root = make_root(tmp_path, {"X-1": "in_progress"}, {"X-1": "\ufeff\n"})
    assert any("empty" in f for f in check.problems(root))


def test_an_odd_state_shape_fails_with_a_message_not_a_traceback(tmp_path, capsys):
    root = make_root(tmp_path, {"X-1": "todo"})
    (root / check.PI / "STATE.json").write_text('{"tasks": {"a": 1}}', encoding="utf-8")
    assert check.main(root) == 1 and "cannot be read" in capsys.readouterr().out


def test_a_state_without_tasks_says_what_it_needs(tmp_path, capsys):
    root = make_root(tmp_path, {"X-1": "todo"})
    (root / check.PI / "STATE.json").write_text("{}", encoding="utf-8")
    assert check.main(root) == 1 and "'tasks' list" in capsys.readouterr().out


def test_ci_runs_the_check():
    assert "scripts/ci/check_resume.py" in (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")


# --- the phase brief names the file ---------------------------------------------------------------

def test_the_brief_names_an_existing_resume_file_and_says_a_review_does_not_use_it(tmp_path):
    root = make_root(tmp_path, {"X-1": "in_progress"}, {"X-1": "done: a\n"})
    line = brief.resume_part(root, {"id": "X-1", "status": "in_progress"})
    assert "evidence/X-1-resume.md" in line and "reads it first" in line
    assert "fresh review reads the diff and code itself" in line


def test_the_brief_flags_an_oversized_file_and_a_file_kept_by_a_done_story(tmp_path):
    root = make_root(tmp_path, {"X-1": "in_progress", "X-2": "done"}, {"X-1": "a" * 3000, "X-2": "x"})
    assert "OVER the 2,048-byte limit" in brief.resume_part(root, {"id": "X-1", "status": "in_progress"})
    assert "delete it" in brief.resume_part(root, {"id": "X-2", "status": "done"})


def test_the_brief_says_a_story_in_flight_has_no_resume_file_and_stays_silent_for_others(tmp_path):
    root = make_root(tmp_path, {"X-1": "in_progress", "X-2": "todo"})
    assert "MISSING" in brief.resume_part(root, {"id": "X-1", "status": "in_progress"})
    assert brief.resume_part(root, {"id": "X-2", "status": "todo"}) == ""


def test_the_built_brief_carries_the_line_for_the_selected_story_and_stays_under_6_kb(tmp_path):
    root = make_root(tmp_path, {"X-1": "in_progress"}, {"X-1": "done: a\n"})
    (root / "config").mkdir()
    (root / "config/milestones.yaml").write_text("watches: []\n", encoding="utf-8")
    (root / check.PI / "HANDOFF.md").write_text("# H\n\n## Now\n\n- x\n", encoding="utf-8")
    from datetime import datetime
    _, text = brief.build(root, root / "no-autopilot.sh", datetime.now(brief.IST))
    assert "resume file: docs/planning/PI-2026-09/evidence/X-1-resume.md" in text
    assert len(text.encode("utf-8")) <= brief.LIMIT_BYTES


def test_agents_md_holds_the_whole_resume_rule():
    """HARNESS-35 left one copy of it: here. The autopilot's protocol only points to it."""
    text = " ".join((ROOT / "AGENTS.md").read_text(encoding="utf-8").split())
    for words in ("reads it first", "opens the files it names", "against the file's own commit",
                  "A fresh review never uses it as its source", "at most 2 KB",
                  "in the commit that records the story's status", "replacing the file and never adding to it",
                  "the exact next step", "the same commit deletes the file", "check_resume.py",
                  "read the uncommitted diff before adding to it", "self-reviews the whole story diff",
                  "leaves the builder's file alone", "only when it ends with changes requested"):
        assert words in text, words


def test_the_resume_file_keeps_what_was_ruled_out_and_what_to_leave_alone(tmp_path):
    """HARNESS-41: the rule and the check's message ask for the same things; the size stays 2 KB."""
    rule = " ".join((ROOT / "AGENTS.md").read_text(encoding="utf-8").split())
    for words in ("what was ruled out and the evidence against it",
                  "after changes requested, also which findings to fix and which accepted parts to leave alone",
                  "the next review still reads the whole diff"):
        assert words in rule, words
    message = check.problems(make_root(tmp_path, {"X-1": "changes_requested"}))[0]
    for words in ("what was ruled out and the evidence against it",
                  "after changes requested, which findings to fix and which accepted parts to leave alone"):
        assert words in message, words
    assert check.LIMIT_BYTES == 2048
