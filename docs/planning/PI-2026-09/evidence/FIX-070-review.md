# FIX-070 — fresh-session review

Story: [FIX-070](../stories/FIX-070.md) · implementation receipt: [FIX-070.md](FIX-070.md) · lane: decision path (what the
weekly screen ranks). **Fresh session:** autopilot `1222-0811-p9`, Opus 5.6 at xhigh, 22 Dec 2026; it did not build the story
(built by `1222-0702-p7` and `1222-0712-p8`). **Verdict: accepted.** Merged to `main` as `16a4f066`.

## What was reviewed

- `story/FIX-070` at `bab12bbd`, one commit on `31cc15a5`. `git diff 31cc15a5 bab12bbd | sha256sum` = `7b61d99f9ccf281f…`.
- Then `a0406202`, this review's own commit: two tests, no product code (findings 1 and 2). The merge changes nothing
  outside `docs/planning` against it.
- Read: the whole code, test, config and living-docs diff; `insider.py`, `screen.py`, the weekly cycle and job,
  `nse_disclosures.py`, `nse_client.py`, the watchdog's `engine.py`, `runner.py` and `after_job.py`; who reads `partial`.

## The contract checked

An insider list that is not read, or names no filing, is asked for once more after 300 s by a new client, never a third
time. After two failures the signal is left out and named, as before. A screen that ranked without a signal makes the job
`partial` (never over `failed`) and is told once, right after the job, however old the last notice is.

## Independent adversarial traces (17 cases of my own, all pass; `analysis_data/fix070-review/`, ignored)

1. **Ten kinds of non-answer** (empty body, HTML, `{"message"}`, `data: null`, `[]`, rows without a symbol, a timeout):
   each is asked once more and a good second list wins. The real `close_nse` ends both clients and removes both folders.
2. **The real weekly cycle, job, record, screen and notice** (the builder's end-to-end test fakes the cycle): NSE dead
   twice gives one wait of 300 s, `list_tries` 2, `partial`, one notice with NSE's error. B-160's own case, a listed filing
   that is refused, with no insider error in `errors`: `partial`, "1 of 2 filings unread (1 refused)", one notice.
3. **After the deploy, with production's screens:** the first 06:30 tells the 18 Dec screen once and the next three
   mornings say nothing; a dark Saturday on 26 Dec is told that day. If the deploy came that Saturday morning, both are
   told and their sent-log keys differ, so neither is dropped.
4. **Reruns on one store day:** a second dark run is silent, another dark signal is told, a full screen closes it once.
5. **The hand sums** of the ranking test were worked again: AAA .90/.95 = .9474, DDD .3125/.95 = .3289.

The builder's three open points: the dedupe holds (3 and 4). Any dark signal marking the job `partial` is right: its
weight moves to the others and changes the picks, and the four newest screens had no other dark signal, so it adds no
standing noise. The 5-minute wait holds no lock, in a job that already runs for hours; a manual `POST /discovery/run` waits
in the background and is told by the next 06:30 run.

## Tests

- 20 wrong implementations, one at a time: the 31 tests caught 18. Two survived (findings 1 and 2); each now fails on
  exactly one of the two new tests. All 20 are caught.
- On the old product code 28 of the 33 fail, 2 cannot set up, 3 pass: those hold what must not change.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| 1 | low (test gap) | `checks.py`, `discovery_signals_lit`: `speak_when_new` | Nothing failed without it. It is what tells a second dark screen at the next 06:30 when a restart lost the run after the job. The code is right | test added |
| 2 | low (test gap) | same, the `dark_since` loop | Nothing failed when the run was counted across a full screen. Production has that history (dark 20 and 27 Nov, full 1 and 4 Dec, dark from 11 Dec). The code is right | test added |

No critical, high or medium finding.

## Commands and results

- Guarded full suite on `bab12bbd`: **PASS**, 10,886 passed, 5 skipped, 1 xfailed; browser 62 passed. It settles the full
  PASS the builder owed; the map browser test that failed for them passed (B-83).
- After the two tests: the test file with its four neighbours (FIX-036, PR-011, SA-034, SA-036), 336 passed. The full suite was
  **not** run again on the merge; the runner runs it on `main`'s tip before the push.
- `autopilot.sh proof` on `origin/main..HEAD` after the merge: "proven FIX-070: fails without the fix (70 passed, 1 error), passes
  with it (187 passed)"; 0 not proven. Guards on `main`: watches, HANDOFF size, resume, broad-except, map, docs check: OK.
- Living docs (TECHNICAL_DESIGN 8 and 10, M6, CODEBASE, the Atlas's M6 answers, guide 06-Z) describe the reviewed behaviour.

## Production verification (`FIX-070-W1`, after the push and deploy)

Read-only: the first Saturday 12:30 run after the deploy (26 Dec, or 2 Jan). Pass: `insider_buying` is not in the
newest screen's `dark_signals` and nothing is told; or it is dark, the job is `partial`, its note names it and exactly one
notice names it that day. Also: the first 06:30 run after the deploy told the 18 Dec screen once. Anything else: a FIX card.
`production_verification`: pending deployment.

## Production

**`FIX-070-W1` passed.** Read 26 Dec 2026 18:00 IST (autopilot 1226-1749-p13), live commit 1a59b52a, the run of 26 Dec 12:30, status ok, no note: the screen of 24 Dec has no dark signal; list_tries 1, 738 filings listed, 569 read, 0 unread, 0 failed; no notice. The dark screen of 18 Dec was told once, by push and email, at the first 06:30 after the deploy (23 Dec).

In the same screen the promoter-pledge check was dark for the first time: NSE's table is empty for every company. Card [FIX-093](../stories/FIX-093.md).
