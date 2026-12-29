# PR-024: fresh review (notes, **no verdict yet**)

Autopilot 1229-1621-p5 (Opus 5.6), 29 Dec 2026, a session that did not build it. It read the code and stopped at its context
budget **before any test ran**. The next reviewer (a session that did not implement) reads the whole diff and runs the checks
itself; these are leads, not results.

**Revision:** `story/PR-024` at `ae91d96f`: main (`4efab1ee`: FIX-100, ATLAS-9) merged in this session, both watches kept in
`milestones.yaml`, the map and the Atlas made again (`check.py` passes). Digest of `git diff main story/PR-024 -- core config.yaml
scripts tests | sha256sum`: `e217ea0906e1c4389703bbb5b54d8015d8d6832eaa2921198b4811ab6d7507ac`. The suite of 28 Dec passed on
`470051cf`, **not on this commit**.

## Read, by code inspection only

- `challenge.py`, `deep_dive.py`, `__init__.py`, `ideas.py`, `report.py`, `push_window.py`, the story's tests and documents, and what
  they read: the bundle's text, the filings, bulk-deal, ratio and fundamentals writers, the first pass's prompt and fields.
- No fault found that moves a buy, a size or the shelf: the challenge runs after the dives are recorded, shelved and paper-reviewed,
  gets text copied at the dive, and only its own file and the audit report hold the lowered conviction.
- The evidence is the call the first pass makes too (`bundle.to_prompt_text()`, `unified_analyst.py`), so nothing later is in it.
- The rule reads the grades written by the day of each look, at most two looks, as the docstring says.

## Leads, none tested

1. **A price in the news counts as a hard fact.** `reported["company_news"]` is the whole section, so "shares fell 8% this week" counts,
   while the module's text says prices do not. Likely low (shadow; each quote is stored), but it pushes the share challenged up. Try it.
2. **The scores in `conflicts_resolved`** ("fundamentals(0.72) vs risk(0.41)", written by code) are read as the first pass's figures, and
   `_same` compares at the fewer decimals: a figure of 0 or 1 is then always `used`. It can only make an objection count less often.
3. **NSE's announcement times** ("14-Nov-2026 18:31:02"): the date is left out, 18, 31 and 02 are read as numbers. Try a quote with one.
4. `shelf_would_take` asks for an actionable gate always, the shelf only under `enforce`. Equal while production enforces (not read here).

## Still to do

1. `touch paper/experiment/planting.pause` before any test, remove it after.
2. On `story/PR-024`: the story's file, the push-window file and the discovery and idea files; examples of the reviewer's own; planted
   faults; `autopilot.sh proof main..story/PR-024`; then the full suite on the branch's last commit (main's code moved since `470051cf`).
3. The verdict. On acceptance: merge `--no-ff`; `/home/coder/project/CLAUDE.md` section 3's Saturday 14:50 becomes 15:00; the watches'
   rows are on the branch.
