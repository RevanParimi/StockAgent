# SA-033 — receipt

Lane: **light** (operations: which package versions are installed; nothing about what is bought, sold, sized or graded, or who
sees an account). Accepted without a fresh-session review. Base revision `b721e7f2`; code diff `a7f0fd6f305908fd` (SHA-256, the nine code and requirement files, `git diff b721e7f2`);
autopilot `1211-1545-p5`, Sonnet 5.5,
11 Dec 2026, with an Opus 5.5 check of the code before the commit.

## Built

- **`requirements.lock`**: one exact version for every runtime package, direct or not (70, plus `colorama` for Windows only),
  read from the running production container on 11 Dec (`pip freeze --all` over `railway ssh`, read-only, at the owner's
  standing word, CLAUDE.md section 9; Python 3.11.18). `pip`, `setuptools` and `wheel` come with the base image.
- The **Dockerfile**, **CI** and **`scripts/setup_dev.sh`** install `requirements.txt` with the lock as a constraints file
  (`-c requirements.lock`). The base image is pinned to `sha256:70328419…8a34`, the digest in the build log of the deploy then
  running (`ce1092f3`).
- **`scripts/ci/check_lock.py`** (a CI guard) fails when a requirement has no pin or one outside its range, a lock line is not
  `name==version`, `nse` 4 or APScheduler 4 (pre-releases too) is pinned, a test or docs requirement contradicts the lock, an
  installer leaves the lock out, a `pip install` in the Dockerfile lacks it or installs anything but `requirements.txt`, or the
  base image has no digest.
- `tests/unit/test_dependency_lock_sa033.py` (36 tests) breaks a copy of the files one way at a time, and checks that the
  environment running the suite is the locked one: every package reached from `requirements.txt` is pinned and installed at its
  pin. A transitive package missing from the lock would float, so this is what keeps the lock whole.
- `scripts/docs/requirements.txt`: PyYAML 6.0.3 → 6.0.4, production's version (the two could not be installed together). It
  is the one version this story changes, and it is a documentation tool's.
- `run_kt_checks.py` lost `--dependency-path` (routed input, DOC-001 R3: it put an old folder with `nse` 4.0.1 first).
- TECHNICAL_DESIGN (sections 3, 12, 13), CODEBASE, `tests/TEST_DOCUMENTATION.md`, `scripts/docs/README.md`; the map and its
  pages rebuilt.

## Evidence

- **Two clean Linux 3.11.18 environments from the lock are identical** (69 packages), and equal production's set except
  `packaging`, which production gets from the base image's `wheel`. The Opus check also dry-ran the Dockerfile's command with
  production's pip 24.0: the same 69.
- **Against 23 Sep:** that build's full installed set is not on this device, so only what the records name was compared: `nse`
  3.2.1 then and now; `sentence-transformers` 6.1 and `langgraph` 1.2.12 are gone (no longer requirements); Python 3.11 in
  both. Every version in the lock is the one running today, whatever it was in September.
- **Local was not production.** Before: this box's environment differed in 39 packages (FastAPI, pydantic, numpy among them).
  `setup_dev.sh` brought it to the lock; the old list is in `analysis_data/sa033/box_freeze_before.txt`. Three leftover
  packages that nothing imports (`opentelemetry-sdk`, `opentelemetry-semantic-conventions`, `langgraph-sdk`) now disagree
  with `pip check` there.
- **Python 3.11 (production, CI) and 3.13 (the box, the Windows laptop)** take the same lock. The Opus check walked the
  dependency tree for Linux 3.11, Linux 3.13 and Windows 3.13: nothing missing, and every pin has a wheel but `http_ece`
  (source only, pure Python, B-265).
- **Not done here:** no image was built (no Docker on the box). The first deploy builds it: `SA-033-W1`.

## Opus check (fresh subagent, xhigh)

Nothing critical or high. Fixed: another `pip install` line in the Dockerfile passed the guard (tests first: six failed, then
passed); a lower-case `from` skipped the digest rule; three documents still gave the install without the lock; a test for a
package only an extra brings. Its second look at those fixes found one more: `-c` fixes only what the lock names, so
`pip install -c requirements.lock <new package>` would still float. The image may now install `requirements.txt` only
(tests first: four failed, then passed; not shown to the reviewer again). Filed: B-265. Left, unlikely edits: the check does
not read the JSON form `RUN ["pip", ...]` or an option's value written before `install`; a `-r` line inside a requirements
file ends it in a traceback rather than a message (it still fails).

## Tests

- Full suite in the environment created from the lock (Linux 3.11.18), through the memory guard, 11 Dec 16:20 IST: pass,
   10,030 main and 62 browser tests; 5 skipped, 1 expected failure. It ran before the fixes for the Opus check.
- Full suite on the finished tree (the box, Python 3.13.5 brought to the lock), 11 Dec ending about 16:54 IST: pass, 10,041
  main and 62 browser tests; 5 skipped, 1 expected failure. After it only this paragraph changed.
- `check_lock`, broad-except, deletions, watches, handoff-size, KT-docs and architecture-map guards: pass.

## Rollout and rollback

Goes with the next push; the changed Dockerfile rebuilds the package layer. Rollback: revert the commit, and the image
installs `requirements.txt` alone again. To upgrade a package, follow the lock's header.

## Production watch (SA-033-W1)

After the deploy that carries SA-033, read-only: (a) its build log shows the pinned digest and
`pip install --no-cache-dir -r requirements.txt -c requirements.lock`; (b) the container's `pip freeze --all`, without `pip`,
`setuptools` and `wheel`, equals the lock's lines without the Windows one. Fail: a FIX card.

## Production: SA-033-W1 passed (2026-12-25 06:17 IST)

Read by autopilot 1225-0611-p9 (read-only, CLAUDE.md section 9), at the owner's standing word.

Build log of the live deploy: FROM python:3.11-slim at the digest the Dockerfile names, pip install -r requirements.txt -c requirements.lock; pip freeze (70 packages) equals the lock file.
