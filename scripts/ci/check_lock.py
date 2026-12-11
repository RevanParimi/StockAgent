"""Fail when requirements.lock and what installs from it disagree (SA-033).

requirements.txt says what the app needs; requirements.lock says which version
of every package it gets. The image, CI and scripts/setup_dev.sh install the
first with the second as a constraints file.

    python scripts/ci/check_lock.py

`problems` reads files only, so CI's guard job can run it with nothing
installed. `environment_problems` also reads the installed packages and runs in
the test suite: a constraints file leaves a package it does not name free to
float, so every dependency, direct or not, has to be in it.
"""
from __future__ import annotations

import re
import sys
from importlib import metadata
from pathlib import Path

try:
    from packaging.requirements import InvalidRequirement, Requirement
    from packaging.utils import canonicalize_name
    from packaging.version import InvalidVersion, Version
except ImportError:  # a bare interpreter has packaging only inside pip
    from pip._vendor.packaging.requirements import InvalidRequirement, Requirement
    from pip._vendor.packaging.utils import canonicalize_name
    from pip._vendor.packaging.version import InvalidVersion, Version

ROOT = Path(__file__).resolve().parents[2]
LOCK = "requirements.lock"
RUNTIME = "requirements.txt"
# Installed in the same pip call as the lock, so they must not contradict it.
TOOLS = ("requirements-test.txt", "scripts/docs/requirements.txt")
# package -> the first major version that breaks the app
BREAKING = {
    "nse": (4, "4.0 removed NSE._req, which the IPO bid ladder calls"),
    "apscheduler": (4, "4.0 removes BackgroundScheduler, so every job would stop"),
}
# every file that installs the runtime set must hand pip the lock
INSTALLERS = ("Dockerfile", ".github/workflows/ci.yml", "scripts/setup_dev.sh")
_LOCKED = re.compile(rf"(?:^|\s)(?:-c|--constraint)[ =]{re.escape(LOCK)}(?=\s|$)")
_PIP_INSTALL = re.compile(r"\bpip[0-9.]*\s+(?:-\S+\s+)*install\b")


def _lines(path: Path):
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = re.split(r"(?:^|\s)#", raw, maxsplit=1)[0].strip()
        if line:
            yield line


def _commands(path: Path):
    """The file's lines, with a line that ends in a backslash joined to the next."""
    held = ""
    for line in _lines(path):
        if line.endswith("\\"):
            held += line[:-1].rstrip() + " "
            continue
        yield held + line
        held = ""
    if held:
        yield held.rstrip()


def _beyond_requirements(arguments: str) -> list[str]:
    """What a 'pip install' names besides -r requirements.txt: packages, other
    requirement files, and the value of any option written apart from it."""
    extra, words = [], iter(arguments.split())
    for word in words:
        if word in ("-c", "--constraint"):
            next(words, None)
        elif word in ("-r", "--requirement"):
            value = next(words, "")
            if value != RUNTIME:
                extra.append(value)
        elif word.startswith(("-r", "--requirement=")):
            value = word.split("=", 1)[1] if "=" in word else word[2:]
            if value != RUNTIME:
                extra.append(value)
        elif not word.startswith("-"):
            extra.append(word)
    return extra


def _requirements(path: Path) -> list[Requirement]:
    return [Requirement(line) for line in _lines(path)]


def read_lock(path: Path) -> tuple[list[tuple[str, Version, object]], list[str]]:
    """(name, version, marker) for each pin, and the lines that are not pins."""
    pins, bad, seen = [], [], set()
    for line in _lines(path):
        try:
            req = Requirement(line)
            specs = list(req.specifier)
            if req.url or req.extras or len(specs) != 1 or specs[0].operator != "==":
                raise InvalidRequirement(line)
            version = Version(specs[0].version)  # refuses a wildcard
        except (InvalidRequirement, InvalidVersion):
            bad.append(f"{LOCK}: '{line}' is not 'name==version'")
            continue
        name = canonicalize_name(req.name)
        if name in seen:
            bad.append(f"{LOCK}: {name} is pinned twice")
        seen.add(name)
        pins.append((name, version, req.marker))
    return pins, bad


def problems(root: Path = ROOT) -> list[str]:
    """Every disagreement the files alone show; empty when there is none."""
    if not (root / LOCK).is_file():
        return [f"{LOCK} is missing"]
    pins, found = read_lock(root / LOCK)
    versions = {name: version for name, version, _ in pins}

    for filename in (RUNTIME, *TOOLS):
        for req in _requirements(root / filename):
            name = canonicalize_name(req.name)
            if name not in versions:
                if filename == RUNTIME:
                    found.append(f"{filename}: {name} has no pin in {LOCK}")
            elif not req.specifier.contains(versions[name], prereleases=True):
                found.append(f"{filename} asks for {name}{req.specifier}, "
                             f"{LOCK} pins {versions[name]}")

    for name, version, _ in pins:
        if name in BREAKING and version.major >= BREAKING[name][0]:
            found.append(f"{LOCK}: {name} {version} is refused: {BREAKING[name][1]}")

    for filename in INSTALLERS:
        commands = [line for line in _commands(root / filename)
                    if f"-r {RUNTIME}" in line]
        if not commands:
            found.append(f"{filename}: no line installs {RUNTIME}")
        for line in commands:
            if not _LOCKED.search(line):
                found.append(f"{filename}: installs {RUNTIME} without '-c {LOCK}'")

    # CI never builds the image, so here every pip install needs the lock, not
    # only the one that names requirements.txt. The lock fixes only the versions
    # of what it names, so the image installs nothing but requirements.txt.
    dockerfile = list(_commands(root / "Dockerfile"))
    for line in dockerfile:
        for command in re.split(r"&&|\|\||;|\|", line):
            install = _PIP_INSTALL.search(command)
            if not install:
                continue
            if not _LOCKED.search(command):
                found.append(f"Dockerfile: '{command.strip()}' installs without '-c {LOCK}'")
            extra = _beyond_requirements(command[install.end():])
            if extra:
                found.append(f"Dockerfile: '{command.strip()}' installs {', '.join(extra)} "
                             f"beyond {RUNTIME}; add it there and to {LOCK}")
    words = [line.split() for line in dockerfile]
    if not any(w[0].upper() == "COPY" and LOCK in w for w in words):
        found.append(f"Dockerfile: does not COPY {LOCK}")
    for line in dockerfile:
        if line.split()[0].upper() == "FROM" and not re.search(r"@sha256:[0-9a-f]{64}\b", line):
            found.append("Dockerfile: the base image is not pinned by digest")
    return found


def environment_problems(root: Path = ROOT) -> list[str]:
    """Walk what requirements.txt installed here: each package must be pinned,
    and installed at its pin."""
    pins, _ = read_lock(root / LOCK)
    wanted = {name: version for name, version, marker in pins
              if marker is None or marker.evaluate()}
    base_image = {"pip", "setuptools", "wheel"}
    found, done = [], set()
    todo = [(canonicalize_name(r.name), frozenset(r.extras))
            for r in _requirements(root / RUNTIME)
            if r.marker is None or r.marker.evaluate()]
    while todo:
        name, extras = todo.pop()
        if (name, extras) in done or name in base_image:
            continue
        done.add((name, extras))
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            found.append(f"{name} is needed and not installed")
            continue
        if name not in wanted:
            found.append(f"{name} {dist.version} is installed and not in {LOCK}")
        elif Version(dist.version) != wanted[name]:
            found.append(f"{name} {dist.version} is installed, {LOCK} pins {wanted[name]}")
        for text in dist.requires or []:
            req = Requirement(text)
            if req.marker is None or any(
                    req.marker.evaluate({"extra": extra}) for extra in (extras or {""})):
                todo.append((canonicalize_name(req.name), frozenset(req.extras)))
    return sorted(set(found))


def main() -> int:
    found = problems()
    for problem in found:
        print(problem)
    if found:
        print(f"FAIL: {len(found)} problem(s). The lock's header says how to change a version.")
        return 1
    print(f"OK: {LOCK} agrees with {RUNTIME} and the installers.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
