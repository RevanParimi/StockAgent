# FIX-063 — fresh review: **accepted**

- **Context:** fresh session, autopilot `1210-1908-p7`, Opus 5.5 at xhigh, 10 Dec 2026. It built none of the story
  (built by `1210-1819-p5` and `1210-1830-p6`).
- **Reviewed:** baseline `3570ce6f`, revision `9430a22c` (`story/FIX-063`), 22 files. The diff digest (`37c7a8b5…4763b`) and the
  [manifest](FIX-063-manifest.json) (`fd7709b2…`) match, no mismatch.
- **Accepted as merged:** `cf3464a9` on `main` = `9430a22c` plus one test of this review (`721f373e`). No product code was changed
  by the review.

## What was checked

The contract: every closed issue gets one post-close verdict row, the evening after its close, whichever of NSE's lists it is on;
the row rests on a final book or is not written; a rebuilt row is never taken for forward evidence. Read whole: the code diff, both
new modules, the two ledgers, the verdict, the bid reader, the refresh, the audit's IPO lane, the brief's and the watchdog's reads.

1. **A replay of every evening, written for this review** (not the builder's script). Production's copied ledgers were fed to the new
   sweep evening by evening, 24 Sep to 10 Dec, in the worst case: each closed issue off `current` the next day, undated on `past`.
   **39 of 39 issues got exactly one row, each on the first evening after the close**, none twice, none under a wrong close date, no
   search spent. The lean equals NSE's own final book in all 24 issues where that book was saved. NSE was asked only for MATANGI,
   SWARA and MONOMARK, the three whose close-day reading is missing, and for the `NSE` issue (below).
2. **36 mutations of the rules**, one at a time (the 17:00 moment, its time zone, NSE's stamp, the ledger's refusal, 14 days, the
   extension, the cap's order, `listed`, the dry run, the tally's date and cohorts, ...). The tests catch 35. One survived, below.
3. **Consumers.** The audit lane takes the newest row of the last close date, so a new row changes no grade already given. The brief
   shows a change "since last update" only while an issue is open, so an appended final book cannot appear there. The watchdog
   checks open issues only. No buy, sell, size or weight reads either ledger.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| 1 | low, test gap | `core/ipo/deep_dive.py::row_from_ledgers` | The code takes the close day from the ledger's **newest** window. With `min` for `max` no test failed: an extension that only the ledger saw was untested. With that mistake the issue would be judged closed on its old day | Fixed: `test_an_extension_only_the_ledger_saw_moves_the_close_day` (`721f373e`); it fails with the mutation, passes without |
| 2 | low | `core/audit/outcomes.py::grade_ipo_lane` | A row rebuilt after the listing but before that night's 23:45 grading is graded like a forward one (`correct` filled), and a book read again after the listing gives the grade an `issued_on` later than the listing. The lean depends only on the final book, so nothing leaks. No such row exists: tonight's 23:45 run grades ENCUBE before the rebuild, the other four are not listed yet | B-259 (a). The gate is judged on the tally, which keeps the two apart |
| 3 | low, older than this story | `core/delivery/brief.py::_ipo_watch` | When the close day's 17:45 refresh fails, the brief shows "bidding closed" beside the early book until the issue leaves the list (MATANGI and MONOMARK: the 2 Dec figures). The ledger now gets the final book; the cache row does not | B-259 (b), with B-167's card |

**The builder's leads.** A withdrawn issue that would read `partial` for 14 evenings: checked on the only two unlisted ones, `NSE`
(its last ledger reading is two days before its close) and MOMSBELIEF. NSE serves a stamped final book for both (21 Sep 19:00 and
3 Sep 19:00), so neither would; the case stays possible and is harmless (a fail ping, no row). Dark substance after a lost dossier:
the lean does not use it. The other two are finding 2.

## Commands and results

Python 3.13.5, this box, no network except the three read-only book requests to NSE named above and for GUJVICTORY.

- IPO tests on `9430a22c` in a detached worktree: 585 passed. After the new test: `test_ipo_post_close_fix063.py` 38 passed.
- **Full suite on the merge `cf3464a9`, through the memory guard: PASS.** Main step 9,930 passed, 5 skipped, 1 xfailed (548 s, peak anon 1,354 MB); browser step 62 passed (1,219 s, peak 1,856 MB)
- `autopilot.sh proof 0ab33132..HEAD`: `proven FIX-063: fails without the fix (1 error), passes with it (129 passed)`, 0 of 1 not proven. The error is the import of the new script, so the evidence for the sweep itself is the receipt's Phase 3 and the mutations above
- Guards: architecture map, handoff size, KT documents, milestones: pass

**Not exercised:** production itself. The rebuild has never run there; its first run is a dry run.

## Verdict

| Acceptance | Result |
|---|---|
| The test that fails without the fix passes with it | met (27 of 33 failed on the old code, receipt Phase 3; the mutations above) |
| The rebuild lists every row it wrote | met in code and on the copy (18 rows); the production list comes with `FIX-063-W1` |
| The next issue that closes gets its row the evening after | met in the replay; production: `FIX-063-W1` |
| Verdicts stay dark; the gate judged by 31 Mar 2027 | unchanged, met |

**Accepted.** Status `done`; production verification `pending_deployment`. **Run the rebuild as soon as the deploy is live, best
before 08:00 IST on Fri 11 Dec:** INTEGRIS, TMCINDIA, TRAVELPLUS (likely listing that morning, three trading days after their
close) and GUJVICTORY then get their rows before the outcome is known.
