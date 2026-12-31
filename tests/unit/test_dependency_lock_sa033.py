"""SA-033: production, CI and a developer's environment install one locked set.

Before the lock, 28 of 31 runtime requirements were lower bounds. Docker kept
its pip layer until requirements.txt (or the floating base image) changed, then
took the newest of everything at once: that is how nse 4.0 reached production
on 21 Sep 2026 and broke every IPO bid-ladder fetch."""
import importlib.util
import re
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("check_lock", ROOT / "scripts/ci/check_lock.py")
check_lock = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_lock)

FILES = (
    "requirements.txt", "requirements-test.txt", "scripts/docs/requirements.txt",
    "requirements.lock", "Dockerfile", ".github/workflows/ci.yml", "scripts/setup_dev.sh",
)


@pytest.fixture
def repo(tmp_path):
    """A copy of the files the check reads, for one deliberate break each."""
    for name in FILES:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    return tmp_path


def _edit(repo: Path, name: str, old: str, new: str) -> None:
    path = repo / name
    text = path.read_text(encoding="utf-8")
    assert old in text, f"fixture: {old!r} is not in {name}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def _set_pin(repo: Path, package: str, line: str) -> None:
    path = repo / "requirements.lock"
    text, n = re.subn(rf"(?im)^{re.escape(package)}==.*$", line,
                      path.read_text(encoding="utf-8"))
    assert n == 1, f"fixture: {package} is not pinned once"
    path.write_text(text, encoding="utf-8")


def _problems(repo: Path) -> str:
    return "\n".join(check_lock.problems(repo))


def test_the_committed_files_agree(repo):
    assert check_lock.problems(ROOT) == []
    assert check_lock.problems(repo) == []


def test_a_requirement_with_no_pin_fails(repo):
    with (repo / "requirements.txt").open("a", encoding="utf-8") as f:
        f.write("\nleft-pad>=1.0\n")
    assert "left-pad" in _problems(repo)


def test_a_pin_outside_the_declared_range_fails(repo):
    _edit(repo, "requirements.txt", "openai==2.32.0", "openai==2.33.0")
    assert "openai" in _problems(repo)


@pytest.mark.parametrize("package, version", [
    ("nse", "4.0.0"), ("nse", "4.0.1"), ("APScheduler", "4.0.0"),
    # APScheduler 4 exists only as pre-releases, which sort below "4.0.0".
    ("APScheduler", "4.0.0a6"),
])
def test_a_known_breaking_major_fails_even_when_requirements_allow_it(repo, package, version):
    """requirements.txt may lose its upper bound; the lock still refuses."""
    _edit(repo, "requirements.txt", "nse>=2.0.0,<4.0", "nse>=2.0.0")
    _set_pin(repo, package, f"{package}=={version}")
    found = _problems(repo)
    assert package.lower() in found.lower() and version in found


@pytest.mark.parametrize("line", [
    "requests>=2.34.2", "requests", "requests==2.*", "requests==2.34.2,<3",
    "requests @ https://example.invalid/requests.whl", "-r requirements.txt",
])
def test_a_lock_line_that_is_not_one_exact_version_fails(repo, line):
    _set_pin(repo, "requests", line)
    assert check_lock.problems(repo)


def test_a_package_pinned_twice_fails(repo):
    with (repo / "requirements.lock").open("a", encoding="utf-8") as f:
        f.write("\nRequests==2.31.0\n")
    assert "twice" in _problems(repo)


@pytest.mark.parametrize("name", ["requirements-test.txt", "scripts/docs/requirements.txt"])
def test_a_tool_file_that_contradicts_the_lock_fails(repo, name):
    """They are installed together with the lock: a conflict stops the setup."""
    with (repo / name).open("a", encoding="utf-8") as f:
        f.write("\nrequests==2.31.0\n")
    assert name in _problems(repo)


def test_a_missing_lock_fails(repo):
    (repo / "requirements.lock").unlink()
    assert "requirements.lock" in _problems(repo)


@pytest.mark.parametrize("name, old, new", [
    ("Dockerfile", " -c requirements.lock", ""),
    ("Dockerfile", "COPY requirements.txt requirements.lock ./", "COPY requirements.txt ./"),
    ("scripts/setup_dev.sh", " -c requirements.lock", ""),
    (".github/workflows/ci.yml", " -c requirements.lock", ""),
])
def test_an_installer_that_ignores_the_lock_fails(repo, name, old, new):
    _edit(repo, name, old, new)
    assert name in _problems(repo)


LOCKED = "RUN pip install --no-cache-dir -r requirements.txt -c requirements.lock"


@pytest.mark.parametrize("new", [
    LOCKED + " && pip install -U nse",
    LOCKED + "\nRUN pip install fastapi==0.170.0",
    LOCKED + "\nRUN python -m pip install \\\n    sentence-transformers",
    LOCKED + ".old",
])
def test_any_other_install_in_the_image_needs_the_lock_too(repo, new):
    """CI never builds the image, so only this check sees the Dockerfile."""
    _edit(repo, "Dockerfile", LOCKED, new)
    assert "Dockerfile" in _problems(repo)


@pytest.mark.parametrize("new", [
    LOCKED + "\nRUN pip install --no-cache-dir -c requirements.lock sentence-transformers",
    LOCKED + " torch",
    LOCKED + " -r extra.txt",
    LOCKED + " --requirement=extra.txt",
])
def test_the_image_installs_nothing_beyond_requirements_txt(repo, new):
    """-c fixes only the versions of packages the lock names; anything else floats."""
    _edit(repo, "Dockerfile", LOCKED, new)
    assert "beyond requirements.txt" in _problems(repo)


def test_a_locked_install_split_over_two_lines_passes(repo):
    _edit(repo, "Dockerfile", LOCKED,
          "RUN pip install --no-cache-dir -r requirements.txt \\\n    -c requirements.lock")
    assert check_lock.problems(repo) == []


def test_a_base_image_written_in_lower_case_still_needs_a_digest(repo):
    with (repo / "Dockerfile").open("a", encoding="utf-8") as f:
        f.write("\nfrom python:3.11-slim\n")
    assert "digest" in _problems(repo)


@pytest.mark.parametrize("image", ["node", "python"])   # the client's build (SA-028), the app
def test_a_base_image_that_can_move_fails(repo, image):
    """A moved python:3.11-slim tag rebuilt every layer on 27 Sep 2026."""
    path = repo / "Dockerfile"
    text, n = re.subn(rf"(?m)^(FROM {image}:[\w.-]+)@sha256:[0-9a-f]{{64}}", r"\1",
                      path.read_text(encoding="utf-8"))
    assert n == 1
    path.write_text(text, encoding="utf-8")
    assert "digest" in _problems(repo)


def test_this_environment_is_the_locked_one():
    """Every package the app needs here, direct or not, is pinned and installed
    at the pinned version. A dependency missing from the lock would float."""
    assert check_lock.environment_problems(ROOT) == [], (
        "run: bash scripts/setup_dev.sh")


def test_an_unlocked_transitive_dependency_is_found(repo):
    """starlette is in no requirements file; fastapi brings it."""
    path = repo / "requirements.lock"
    text, n = re.subn(r"(?im)^starlette==.*\n", "", path.read_text(encoding="utf-8"))
    assert n == 1
    path.write_text(text, encoding="utf-8")
    assert any("starlette" in p for p in check_lock.environment_problems(repo))


def test_an_installed_version_other_than_the_pin_is_found(repo):
    _set_pin(repo, "starlette", "starlette==0.0.1")
    assert any("starlette" in p and "0.0.1" in p
               for p in check_lock.environment_problems(repo))


def test_a_package_that_only_an_extra_brings_has_to_be_locked(repo):
    """uvloop and websockets come from uvicorn[standard], not from uvicorn."""
    path = repo / "requirements.lock"
    text, n = re.subn(r"(?im)^websockets==.*\n", "", path.read_text(encoding="utf-8"))
    assert n == 1
    path.write_text(text, encoding="utf-8")
    assert any("websockets" in p for p in check_lock.environment_problems(repo))
