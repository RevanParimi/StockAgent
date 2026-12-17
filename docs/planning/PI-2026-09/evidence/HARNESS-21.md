# HARNESS-21 evidence — every bench token shows in the harness log

Card: [HARNESS-21](../stories/HARNESS-21.md). Lane: **light** (the separate `autopilot` repository; no app code, no buy,
sell, size, grade, ledger or access change). Built and accepted 18 Dec 2026 by autopilot `1218-0126-p4` (Sonnet 5.5 at
high), accepted without a fresh-session review, after an Opus check. The code is in the `autopilot` repository (public:
code and invented data only).

## Built

- `agentlog.py` also reads the scratch copies' transcript folders (`-home-coder-work-r<10 hex>-StockAgent` and
  `-home-coder-replay-scratch-*-StockAgent`, both accounts) as `kind='bench'`, subagents too. Their prompts are
  `asked_by='bench'`, never the owner's, and no bench session is linked to a phase.
- A new table `bench` (session, folder, run, step), filled again at every collect from the rows in `bench-runs/`,
  `replay/` and `behaviour/`: by the row's `folder` (the three drivers write it from now on), else by account and time.
  A trial still running is unnamed until its row is written; a name once held stays.
- `autopilot.sh status` (agentlog's line) ends with `bench: N sessions in M runs, tokens, dollars`, plus the grader's
  dollars when a row holds them (the grader keeps no transcript).
- `token_report.py --cost` keeps bench out of the story, orphan-phase and manual-chat sums and shows `bench sessions $X`.
- `LOGGING.md` says all of this.

## On the real log, 18 Dec

- 64 sessions in 50 runs (one scratch folder each), 171.3M tokens, **$72.23**, none failed. All 17 Dec trials are named
  with their steps and the 7 Dec replays with their run; the six account-a bench rows equal their transcripts to the
  cent (the Opus check).
- **26 behaviour trials of 9 and 15 Dec are counted but unnamed:** their rows hold a start minute and a length, no
  folder and no end. A first build matched them by that and put some on the wrong run, so it was dropped.
- In `--cost` the story figures are unchanged, and the manual-session sum does not include bench. Before this change
  the trials were not in the log at all, so neither command showed their $72.23.
- The log was collected with the uncommitted code during the build; the `bench` table (new, derived) was emptied once
  and rebuilt.

## Decisions

- The bench table is new, so `SCHEMA` stays 1: nothing old reads it, and no table changed (`LOGGING.md` says when to
  raise it).
- The `-tmp-*` scratchpad experiments (a few hook and A/B trials of 5 and 8 Dec) are not bench runs and stay out.

## Tests

- New: 6 tests in `tests/test_agentlog.py` and 1 in `tests/test_eff50.py`, each failing without the change it covers
  (seen on the old code or the build before the fix). The eff50 test on the old code showed a bench `continue` session
  counted as a phase of the story it named ($14 against $2).
- `autopilot.sh proof` reads StockAgent's fixes only, so this proof was run by hand.
- Full harness suite on the diff committed: **916 passed, 1 failed** (`test_proof`, the later-commit case). `proof.py`
  and its test are untouched by this story; it passed 3 of 3 alone and its file 9 of 9. A later run of three files
  failed 2 of 43 once, then 43 of 43 eight times. Filed as B-301.
- Committed and pushed: harness `8eb5faf`. The runner's next collect and status use it; nothing deploys.

## Opus check (Opus, xhigh)

First read: **accept with fixes**. Taken, tests first: behaviour.py's runs were counted and never named; one damaged
results row could stop every collect; names were lost if the results files went; `run` is not one attempt (now said);
driver prompts were briefly stored as the owner's. Second read: **accept**, with one gap (a `step` that is not text
could still stop a collect; fixed, test first) and a wording nit (fixed). Those last two lines came after it and were
not sent back.
