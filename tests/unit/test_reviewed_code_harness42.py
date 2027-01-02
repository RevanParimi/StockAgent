"""HARNESS-42: an accepted review counts only for the code it read (check_reviewed_code.py).

Each test makes a small repository: a story branch, a reviewed commit on it, and its merge into main.
The three past shapes the card names are among them: code repaired while merging (FIX-097, must be
named) and stories merged unchanged over a main that had moved (FIX-099, FIX-104, must pass).
"""

import importlib.util
import json
import os
import subprocess
from datetime import date, datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = _load("check_reviewed_code_t", "scripts/ci/check_reviewed_code.py")

SW = "src/frontend/prototypes/sw.js"
SW_BASE = "// the worker\n// v1: first\nconst VERSION = 'v1';\nself.onfetch = () => 1;\n"
BEFORE = date(2027, 1, 15)


class Repo:
    def __init__(self, root: Path):
        self.root = root
        self.env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
        root.mkdir(parents=True, exist_ok=True)
        self.git("init", "-q", "-b", "main")
        self.commit("base", {"app.py": "a = 1\nb = 2\nc = 3\n", "other.py": "x = 1\n",
                             "docs/notes.md": "one\n", SW: SW_BASE,
                             "config/milestones.yaml": "watches: []\n"})

    def git(self, *args, ok=(0,)) -> str:
        done = subprocess.run(["git", "-C", str(self.root), *args], env=self.env,
                              capture_output=True, text=True)
        assert done.returncode in ok, (args, done.stdout, done.stderr)
        return done.stdout.strip()

    def write(self, files: dict) -> None:
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))

    def commit(self, message: str, files: dict) -> str:
        self.write(files)
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def branch(self, files: dict) -> str:
        """The story branch and its reviewed commit; the checkout is back on main."""
        self.git("switch", "-qc", "story/X-1")
        reviewed = self.commit("X-1: the change", files)
        self.git("switch", "-q", "main")
        return reviewed

    def merge(self, repair: dict | None = None, squash: bool = False) -> str:
        """Merge the branch; `repair` is written before the merge commit (a conflict or a late fix)."""
        self.git("merge", "--squash" if squash else "--no-ff", *([] if squash else ["--no-commit"]),
                 "story/X-1", ok=(0, 1))
        return self.commit("X-1: merged", repair or {})


@pytest.fixture
def repo(tmp_path):
    return Repo(tmp_path / "r")


def _records(repo, rows, baseline=""):
    pi = repo.root / check.PI
    pi.mkdir(parents=True, exist_ok=True)
    (pi / "STATE.json").write_text(json.dumps({"tasks": rows}), encoding="utf-8")
    (repo.root / "scripts/ci").mkdir(parents=True, exist_ok=True)
    (repo.root / check.BASELINE).write_text(baseline, encoding="utf-8")


def _row(story="X-1", reviewed=None, merged=None, lane="decision path: sizing", status="done"):
    row = {"id": story, "status": status, "review_lane": lane}
    if reviewed:
        row["reviewed_revision"] = reviewed
    if merged:
        row["merged_revision"] = merged
    return row


# --- the code compared ----------------------------------------------------------------------------

def test_a_story_merged_unchanged_passes_although_main_moved(repo):
    reviewed = repo.branch({"app.py": "a = 10\nb = 2\nc = 3\n", "docs/notes.md": "branch\n"})
    repo.commit("Y-2: another story", {"other.py": "x = 2\n", "docs/notes.md": "main\n"})
    merged = repo.merge({"docs/notes.md": "main and branch\n", "config/milestones.yaml": "watches: [w]\n"})
    assert check.unreviewed(repo.root, reviewed, merged) == []


def test_code_repaired_while_merging_is_named(repo):
    reviewed = repo.branch({"app.py": "a = 10\nb = 2\nc = 3\n"})
    merged = repo.merge({"app.py": "a = 10\nb = 2\nc = 30\n", "tests/test_x.py": "def test_x():\n    pass\n"})
    assert check.unreviewed(repo.root, reviewed, merged) == ["app.py", "tests/test_x.py"]


def test_a_commit_on_the_branch_after_the_review_is_named(repo):
    reviewed = repo.branch({"app.py": "a = 10\nb = 2\nc = 3\n"})
    repo.git("switch", "-q", "story/X-1")
    repo.commit("X-1: one more fix", {"app.py": "a = 11\nb = 2\nc = 3\n"})
    repo.git("switch", "-q", "main")
    assert check.unreviewed(repo.root, reviewed, repo.merge()) == ["app.py"]


def test_a_conflict_resolved_in_code_is_named(repo):
    reviewed = repo.branch({"app.py": "a = 10\nb = 2\nc = 3\n"})
    repo.commit("Y-2: the same line", {"app.py": "a = 20\nb = 2\nc = 3\n"})
    merged = repo.merge({"app.py": "a = 30\nb = 2\nc = 3\n"})
    assert check.unreviewed(repo.root, reviewed, merged) == ["app.py"]


def test_a_squashed_merge_is_compared_the_same_way(repo):
    reviewed = repo.branch({"app.py": "a = 10\nb = 2\nc = 3\n"})
    clean = repo.merge(squash=True)
    assert check.unreviewed(repo.root, reviewed, clean) == []
    changed = repo.commit("X-1: after", {"app.py": "a = 11\nb = 2\nc = 3\n"})
    assert check.unreviewed(repo.root, clean, changed) == ["app.py"]  # a commit made after the reviewed one


def test_a_version_number_in_the_service_worker_is_not_code(repo):
    reviewed = repo.branch({SW: SW_BASE.replace("const VERSION = 'v1';", "// v2: branch\nconst VERSION = 'v2';")})
    repo.commit("Y-2: its own v2", {SW: SW_BASE.replace("const VERSION = 'v1';", "// v2: main\nconst VERSION = 'v2';")})
    merged = repo.merge({SW: SW_BASE.replace(
        "const VERSION = 'v1';", "// v2: main\n// v3: branch\nconst VERSION = 'v3';")})
    assert check.unreviewed(repo.root, reviewed, merged) == []


def test_a_real_change_to_the_service_worker_is_named(repo):
    reviewed = repo.branch({SW: SW_BASE.replace("'v1'", "'v2'")})
    merged = repo.merge({SW: SW_BASE.replace("'v1'", "'v2'").replace("=> 1", "=> 2")})
    assert check.unreviewed(repo.root, reviewed, merged) == [SW]


# --- the records ----------------------------------------------------------------------------------

def test_a_squash_of_exactly_the_reviewed_change_passes_although_main_moved(repo):
    # FIX-099 and FIX-104 reached main as one commit each, not as `--no-ff` merges.
    reviewed = repo.branch({"app.py": "a = 10\nb = 2\nc = 3\n", "new.py": "y = 1\n",
                            SW: SW_BASE.replace("const VERSION = 'v1';", "// v2: branch\nconst VERSION = 'v2';")})
    repo.commit("Y-2: beside it", {"other.py": "x = 2\n",
                                   SW: SW_BASE.replace("const VERSION = 'v1';", "// v2: main\nconst VERSION = 'v2';")})
    merged = repo.merge({SW: SW_BASE.replace(
        "const VERSION = 'v1';", "// v2: main\n// v3: branch\nconst VERSION = 'v3';")}, squash=True)
    _records(repo, [_row(reviewed=reviewed, merged=merged)])
    assert check.problems(repo.root) == []


def test_a_squash_with_a_repair_in_it_is_named(repo):
    reviewed = repo.branch({"app.py": "a = 10\nb = 2\nc = 3\n"})
    merged = repo.merge({"other.py": "x = 9\n"}, squash=True)
    _records(repo, [_row(reviewed=reviewed, merged=merged)])
    assert "other.py" in check.problems(repo.root)[0]


def test_a_rebase_of_several_commits_is_not_a_squash_although_nothing_differs_at_its_end(repo):
    # A repair in an earlier one of the rebased commits sits in the last one's parent, where no comparison sees it.
    repo.git("switch", "-qc", "story/X-1")
    repo.commit("X-1: one", {"app.py": "a = 10\nb = 2\nc = 3\n"})
    reviewed = repo.commit("X-1: two", {"new.py": "y = 1\n"})
    repo.git("switch", "-q", "main")
    repo.commit("X-1: one, rebased and repaired", {"app.py": "a = 10\nb = 2\nc = 3\nd = 4\n"})
    last = repo.commit("X-1: two, rebased", {"new.py": "y = 1\n"})
    _records(repo, [_row(reviewed=reviewed, merged=last)])
    assert "git merge --no-ff" in check.problems(repo.root)[0]


def test_a_later_commit_with_no_code_is_not_the_merge_of_a_reviewed_commit_already_on_main(repo):
    reviewed = repo.commit("X-1: on main", {"app.py": "a = 10\nb = 2\nc = 3\n"})
    repo.commit("X-1: repaired", {"app.py": "a = 11\nb = 2\nc = 3\n"})
    later = repo.commit("X-1: records", {"docs/notes.md": "two\n"})
    _records(repo, [_row(reviewed=reviewed, merged=later)])
    assert check.problems(repo.root)


def test_a_commit_reviewed_on_main_passes_where_there_is_no_local_main(repo):
    reviewed = repo.commit("X-1: on main", {"app.py": "a = 10\nb = 2\nc = 3\n"})
    repo.git("switch", "-q", "--detach")
    repo.git("branch", "-qD", "main")
    _records(repo, [_row(reviewed=reviewed, merged=reviewed)])
    assert check.problems(repo.root) == []


def test_a_clean_result_says_how_many_merges_it_compared(repo, capsys):
    reviewed = repo.branch({"app.py": "a = 10\nb = 2\nc = 3\n"})
    _records(repo, [_row(reviewed=reviewed, merged=repo.merge())])
    assert check.main(repo.root, BEFORE) == 0
    assert "OK: 1 merge(s) compared" in capsys.readouterr().out


def test_a_story_with_both_commits_and_an_unchanged_merge_has_no_fault(repo):
    reviewed = repo.branch({"app.py": "a = 10\nb = 2\nc = 3\n"})
    merged = repo.merge()
    _records(repo, [_row(reviewed=f" {reviewed[:8]} ", merged=merged[:8])])
    assert check.problems(repo.root) == []


def test_the_fault_names_the_story_and_the_file(repo):
    reviewed = repo.branch({"app.py": "a = 10\nb = 2\nc = 3\n"})
    merged = repo.merge({"app.py": "a = 11\nb = 2\nc = 3\n"})
    _records(repo, [_row(reviewed=reviewed, merged=merged)])
    (fault,) = check.problems(repo.root)
    assert fault.startswith("X-1:") and "app.py" in fault and "new review" in fault


def test_a_decision_story_without_its_merged_commit_is_a_fault_unless_it_was_accepted_before(repo):
    rows = [_row("OLD-1", reviewed="abcdef1"), _row("NEW-1"), _row("PR-9", lane="the report is light; the rule is on the decision path"),
            _row("DOC-1", lane="light: documents; no decision path code"), _row("WIP-1", status="review_required")]
    _records(repo, rows, baseline="# accepted before\nOLD-1\n")
    assert [line.split(" ")[0] for line in check.problems(repo.root)] == ["NEW-1", "PR-9"]


def test_the_branch_commit_recorded_as_the_merge_is_refused(repo):
    reviewed = repo.branch({"app.py": "a = 10\nb = 2\nc = 3\n"})
    repo.merge({"app.py": "a = 11\nb = 2\nc = 3\n"})        # the repair that such a record would hide
    _records(repo, [_row(reviewed=reviewed, merged=reviewed)])
    (fault,) = check.problems(repo.root)
    assert "--no-ff" in fault


def test_a_commit_that_is_unknown_or_not_on_this_history_is_a_fault(repo):
    reviewed = repo.branch({"app.py": "a = 10\nb = 2\nc = 3\n"})
    merged = repo.merge()
    _records(repo, [_row(reviewed=reviewed, merged="1234567")])
    assert "cannot compare" in check.problems(repo.root)[0]
    repo.git("reset", "-q", "--hard", "HEAD^1")
    _records(repo, [_row(reviewed=reviewed, merged=merged)])
    assert "not in this history" in check.problems(repo.root)[0]


def test_the_new_review_the_fault_asks_for_clears_it(repo):
    reviewed = repo.branch({"app.py": "a = 10\nb = 2\nc = 3\n"})
    merged = repo.merge({"app.py": "a = 11\nb = 2\nc = 3\n"})
    _records(repo, [_row(reviewed=reviewed, merged=merged)])
    assert check.problems(repo.root)
    repo.commit("X-1: records", {"docs/notes.md": "reviewed again\n"})
    _records(repo, [_row(reviewed=merged, merged=merged)])          # the new review read the merge itself
    assert check.problems(repo.root) == []


def test_a_commit_reviewed_on_main_itself_needs_no_merge(repo):
    on_main = repo.commit("X-1: on main", {"app.py": "a = 10\nb = 2\nc = 3\n"})
    _records(repo, [_row(reviewed=on_main, merged=on_main)])
    assert check.problems(repo.root) == []


def _stack(repo):
    """Two stories on one line of commits, merged into main once."""
    first = repo.branch({"app.py": "a = 10\nb = 2\nc = 3\n"})
    repo.git("switch", "-q", "story/X-1")
    second = repo.commit("Y-2: on top", {"app.py": "a = 10\nb = 2\nc = 30\n"})
    repo.git("switch", "-q", "main")
    repo.commit("Z-3: main moved", {"other.py": "x = 2\n"})
    return first, second


def test_stories_merged_together_are_compared_once_at_the_one_that_holds_the_rest(repo):
    first, second = _stack(repo)
    merged = repo.merge()
    _records(repo, [_row("X-1", first, merged), _row("Y-2", second, merged)])
    assert check.problems(repo.root) == []


def test_a_repair_in_a_merge_of_two_stories_names_both(repo):
    first, second = _stack(repo)
    merged = repo.merge({"other.py": "x = 3\n"})
    _records(repo, [_row("X-1", first, merged), _row("Y-2", second, merged)])
    (fault,) = check.problems(repo.root)
    assert fault.startswith("X-1, Y-2:") and "other.py" in fault and "app.py" not in fault


def test_two_reviewed_commits_neither_holding_the_other_cannot_share_a_record(repo):
    reviewed = repo.branch({"app.py": "a = 10\nb = 2\nc = 3\n"})
    other = repo.commit("Y-2: elsewhere", {"other.py": "x = 2\n"})
    merged = repo.merge()
    _records(repo, [_row("X-1", reviewed, merged), _row("Y-2", other, merged)])
    (fault,) = check.problems(repo.root)
    assert "separate commits" in fault


def test_a_merge_of_another_branch_is_not_the_reviewed_storys_merge(repo):
    reviewed = repo.branch({"docs/notes.md": "branch\n"})
    repo.git("switch", "-qc", "story/other")
    repo.commit("Y-2", {"docs/notes.md": "two\n"})
    repo.git("switch", "-q", "main")
    repo.git("merge", "-q", "--no-ff", "-m", "Y-2: merged", "story/other")
    _records(repo, [_row(reviewed=reviewed, merged=repo.git("rev-parse", "HEAD"))])
    (fault,) = check.problems(repo.root)
    assert "--no-ff" in fault


def test_a_field_with_more_than_one_hash_is_refused_not_guessed(repo):
    reviewed = repo.branch({"app.py": "a = 10\nb = 2\nc = 3\n"})
    merged = repo.merge()
    _records(repo, [_row(reviewed=f"{reviewed[:8]} (step 1), {merged[:8]} (step 2)", merged=merged)])
    (fault,) = check.problems(repo.root)
    assert "one commit hash and nothing else" in fault


def test_a_story_with_no_merge_here_says_why_and_passes(repo):
    _records(repo, [_row(merged="none: the code is in the autopilot's repository")])
    assert check.problems(repo.root) == []
    _records(repo, [_row(merged="none:")])
    assert check.problems(repo.root)


def test_a_light_story_is_not_compared(repo):
    _records(repo, [_row(reviewed="base 0088df03, diff 1234", merged="1234567", lane="light: documents")])
    assert check.problems(repo.root) == []


def test_a_done_story_with_no_lane_is_asked_for_one_unless_it_was_done_before(repo):
    _records(repo, [_row("SA-1", lane=""), _row("SA-2", lane="")], baseline="SA-1\n")
    (fault,) = check.problems(repo.root)
    assert fault.startswith("SA-2 ") and "records no lane" in fault


# --- two weeks of reports, then a block -----------------------------------------------------------

def test_it_reports_for_two_weeks_and_then_fails(repo, capsys):
    _records(repo, [_row("NEW-1")])
    assert check.main(repo.root, today=BEFORE) == 0
    out = capsys.readouterr().out
    assert "REPORT: NEW-1" in out and "until 2027-01-16" in out
    assert check.main(repo.root, today=date(2027, 1, 16)) == 1
    assert "FAIL: NEW-1" in capsys.readouterr().out


def test_unreadable_records_do_not_hold_a_push_while_it_only_reports(repo, capsys):
    assert check.main(repo.root, today=BEFORE) == 0
    assert "cannot be read" in capsys.readouterr().out
    assert check.main(repo.root, today=date(2027, 2, 1)) == 1


def test_the_phase_brief_says_what_it_found_and_nothing_when_all_is_well(repo):
    brief = _load("phase_brief_h42", "scripts/docs/phase_brief.py")
    _records(repo, [_row("NEW-1")])
    said = brief.review_part(repo.root, BEFORE)
    assert "NEW-1" in said and "reports until 2027-01-16" in said
    assert "holds the push" in brief.review_part(repo.root, date(2027, 1, 16))
    (repo.root / "config/milestones.yaml").write_text("watches: []\n", encoding="utf-8")
    (repo.root / check.PI / "HANDOFF.md").write_text("# H\n\n## Now\n\n- x\n", encoding="utf-8")
    _, text = brief.build(repo.root, repo.root / "no-autopilot.sh", datetime(2027, 1, 2, 9, tzinfo=brief.IST))
    assert "NEW-1 is done on the decision path" in text
    _records(repo, [])
    assert brief.review_part(repo.root, BEFORE) == ""


def test_the_brief_names_every_story_even_when_the_lines_are_cut(repo):
    brief = _load("phase_brief_h42_cut", "scripts/docs/phase_brief.py")
    _records(repo, [_row(f"NEW-{n}") for n in range(1, 7)])
    said = brief.review_part(repo.root, BEFORE)
    assert all(f"NEW-{n}" in said.split("\n")[0] for n in range(1, 7))
    assert len(said.encode("utf-8")) <= 450


def test_the_baseline_names_only_stories_in_state_that_record_no_merge():
    state = json.loads((ROOT / check.PI / "STATE.json").read_bytes().decode("utf-8"))
    rows = {task["id"]: task for task in state["tasks"]}
    listed = check._baseline(ROOT)
    assert listed and listed <= set(rows)
    assert not [story for story in listed if rows[story].get("merged_revision")]


def test_ci_and_agents_md_name_the_rule():
    assert "run: python scripts/ci/check_reviewed_code.py" in (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    rules = " ".join((ROOT / "AGENTS.md").read_text(encoding="utf-8").split())
    for words in ("git merge --no-ff", "`reviewed_revision`", "`merged_revision`", "check_reviewed_code.py"):
        assert words in rules, words
