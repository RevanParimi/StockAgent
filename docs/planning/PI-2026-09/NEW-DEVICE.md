# Working from another device

Read on another device than the code-server (the laptop too), a fresh clone or a cloud session. The standing rules that hold everywhere are in
[HANDOFF.md](HANDOFF.md), "START HERE".

(The owner, 7 and 17 Nov: a `continue` may start on another laptop or in a cloud
session.) Pull `main` first. Git carries the code, the docs, STATE, HANDOFF, every card and every receipt, so
`continue` works from a fresh clone. A fresh clone lacks only what follows:

- **Setup is automatic.** AGENTS.md's first step has you run `bash scripts/setup_dev.sh --check` here, and `bash scripts/setup_dev.sh`
  when something is missing. It creates `.venv` with the oldest Python from 3.11 up (the laptop keeps `.stockai`), installs
  the three requirement files, runs `npm ci` and installs Playwright's Chromium. On a new copy that took 5 min 26 s on
  17 Nov; a second run installs nothing. The suite needs no `.env` and no network (`tests/hermetic.py`, SA-005), and
  `.env` is never committed. Node.js itself and, to read production, `railway link` with a Railway login are not
  installed by the script.
- **`analysis_data/` (ignored), only on the device that wrote it:** raw diagnostics, probes and reviewer cases. Open cards name files in it:
  PR-035's `pr035/invest_probe.py`, PR-033's `pr033/watch_probe.py`, and reviewer cases named by PR-005, PR-007, PR-012,
  FIX-014, FIX-020, FIX-022, SA-031, SA-033, SA-041 and BACKLOG B-6. Where one is missing, write it again from the card's
  description and examples.
- **The assistant's notes on the laptop** (its memory folder, which no clone carries). What they hold that the
  repository's rules do not, besides HANDOFF's standing rules:
  - Push with `git -c credential.username=RevanParimi push origin main`.
  - The full suite takes about 26 minutes on the laptop. On 17 Nov a push of documents and the docs
    check went without it, at the owner's "now", and its record says so.
  - **Other sessions** (eight on the laptop on 17 Nov) may share a checkout: see HANDOFF's rule.
  - **The unattended `continue` loop** (`scripts/devbox/auto_continue.sh`, a briefings file, waits at usage limits) is
    a draft on the branch `claude/serene-pascal-hm7lek`, not merged. It is the owner's tooling awaiting review: do not
    delete it.

## The code-server

Added 17 Nov: the owner's standing instructions there, kept outside the
repository, let its sessions (since 28 Nov) run pending read-only production checks within their
card's times, and commit once a phase's checks pass. Its unattended loop runs one `continue`
phase per fresh session, and its runner pushes waiting `main` commits in a job-free window (HANDOFF's
rule on pushing), once the full suite passes on that commit (the owner, 30 Nov 17:45; phases do not
push, and a manual session pushes its own only in a window or at the owner's word). On another device,
fetch before writing STATE or HANDOFF: `main` may have moved. Its own Railway SSH key,
`railway-devbox`, is registered (the owner's word, 18 Nov), so `railway ssh` probes run from
the StockAgent folder there, at the owner's word in the same conversation.
