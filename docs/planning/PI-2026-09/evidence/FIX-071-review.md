# FIX-071 — fresh-session review

Story: [FIX-071](../stories/FIX-071.md) · implementation receipt: [FIX-071.md](FIX-071.md) · lane: decision path (what the
weekly screen ranks). **Fresh session:** autopilot `1222-2153-p1`, Opus 5.6 at xhigh, 22 to 23 Dec 2026; it did not build the story
(built by `1222-2118-p6` and `1222-2132-p7`). **Verdict: accepted.** Merged to `main` as `cd566d56`.

## What was reviewed

- `story/FIX-071` at `a2e409c1`, one commit on `e8996a4a`. `git diff e8996a4a..a2e409c1 | sha256sum` = `407f6282e1b6e75a…`, as
  the receipt says; no drift. The merge changes nothing outside `docs/planning` against it. This review changed no code.
- Read: the whole code, test, config and living-docs diff; `bulk_block.py`, `screen.py`, `signals.py`, `ipo_tracker.py`, the weekly
  cycle and job, `nse_client.py`, the job record, `discovery_signals_lit`; every caller of the deal cache (two, both pass the run day).

## The contract checked

The deal signal counts only deals of the 29 days that end on the run day. It is dark when either kind shows whole fewer than
22 of them: a cache more than a week old. An unread report is asked for once more after 300 s by a new client, never a third time;
an answer that was read, cut or not, is not asked again. A refresh that failed twice makes the job `partial`, also in the first week.

## Independent checks

1. **40,000 random caches against an oracle that counts sets of days** (whole, cut at either end, one kind unread; run days from
   12 before to 39 after the window's end): the same verdict, deals and net buying each time, and the cache is never changed. When
   the run day ends the window, the verdict is the old code's; no cache dark before is read now.
2. **Production's real kept cache** (read-only, public NSE data, at the owner's standing word, CLAUDE.md section 9): deals of 7 Nov to
   5 Dec, 2,651 of them, 122 net buyers, all ranked as current on 12 and 19 Dec **[M]**. With the new rule: 12 Dec reads 2,195 deals (33 of the
   122 net buyers leave, 3 others appear); 19 Dec is dark (15 of 29 days). If NSE fails again on 26 Dec it is dark (8 of 29).
3. **A Saturday when every NSE list fails**, through the real cycle, job, screen and notice: `partial`, and the notice names each
   dark signal with its reason. The job's own note is where finding 1 shows.
4. **18 wrong implementations**, one at a time (the 22-day edge both ways, each end of the window, the filter, the kind's own days, the
   second try, the wait, the closing of the client, the silent run, each caller passing the wrong day): all 18 are caught.

**The builder's open point** (a cache exactly 7 days old is read): right as built. The card and B-204 say "more than a week"; 22 of 29 days
is FIX-039's accepted three-quarters rule, so no new number enters; and the older deals no longer count.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| 1 | low | `job_outcomes.py`, `_NOTE_LIMIT` (older than this story) | The stored job note is cut at 300 characters. This change puts one more error before the list of dark signals, so when the action list, deals and insider list all fail, the note ends inside the first dark signal and `insider_buying` is not in it (its error, "insider trades failed", is). The notice and the screen's record hold everything. No buy, size or grade changes | B-326; `FIX-070-W1`'s rule, which asked for the name in the note, now also takes the error |

No critical, high or medium finding.

## Commands and results

- **Guarded full suite, both steps, on the merge `cd566d56`:** PASS, exit 0 (22 Dec 23:21 to 23 Dec 00:07 IST, once the paper reviews
  freed the lock). Main step: 10,918 passed, 5 skipped, 1 xfailed in 15 min 50 s, peak anon 1,122 MB. Browser step, its first run on this
  change: 62 passed in 30 min 27 s, peak anon 1,567 MB. No process left behind.
- Focused: 16 files (deals, discovery, insider, IPO tracker, the watchdog's after-job hook), 204 passed.
- `autopilot.sh proof main..story/FIX-071`: "proven FIX-071: fails without the fix, passes with it (52 passed)"; 0 not proven.
- Guards on the merge, all pass: broad except, KT documents, map, watches, deletions, HANDOFF size, resume, lock file.
- Living docs (TECHNICAL_DESIGN, M2, M6, M8, M9, CODEBASE, the Atlas's M2 and M6 answers, guide 06-AA, B-310) describe the reviewed behaviour.
- Not exercised: a real second try against NSE (only production can show it).

## Production verification (`FIX-071-W1`, after the push and deploy)

Read-only: the first Saturday 12:30 run after the deploy (26 Dec, or 2 Jan). Read `tries`, `window` and `refresh_error` in
`data/market_cache/bulk_block.json`, the newest screen's `dark_signals` and `degraded_checks`, and the job's status and note. Pass: the window ends on
the run day, with no `refresh_error`; or the refresh failed twice, the job is `partial` with "bulk/block deals failed" in its note, and `bulk_block`
is dark and told once (the kept deals of 5 Dec are too old for any Saturday from 19 Dec). Anything else: a FIX card.
`production_verification`: pending deployment.

## Production

**`FIX-071-W1` passed.** Read 26 Dec 2026 18:00 IST (autopilot 1226-1749-p13), live commit 1a59b52a, the run of 26 Dec 12:30, status ok, no note: the deals were read at 12:30:07 at the first try, window 28 Nov to 26 Dec (the run day), no refresh error, and the screen has no bulk_block check.
