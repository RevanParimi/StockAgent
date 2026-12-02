# MOD-5 — receipt: the deep dive into M5, the portfolio

Lane: **light** (documents and planning records only: `docs/modules/`, the backlog, the module
README's status row; no code, setting, job or data changed; no buy, sell, size, grade, ledger
arithmetic or account write). **Accepted without a fresh-session review.** Card:
[MOD-5](../stories/MOD-5.md). Profit-path step: none directly (an owner request of 29 Nov 2026);
what it found sits on **sell**, **invest** and **keep the books**.

## Phase (2 Dec 2026)

Autopilot `1202-0747-p2`, code-server, from 07:47 IST; **Sonnet 5.5 built, an Opus subagent
checked the claims** (the card). Base **`a43f77f`**; `origin/main` was `040f217`, an ancestor of
the base, so nothing to rebase (8 commits unpushed). The box check read "nothing new" at the
start and before the suite. It is outside the push window (08:30 IST), so **push pending (next
window 00:10)**.

## What was done

- [docs/modules/M5-portfolio.md](../../../modules/M5-portfolio.md), by the folder's template: all
  nine sections, each fact marked measured, read from code, reproduced or inferred. README's
  status row links it.
- **BACKLOG B-152 to B-156**, five entries (below). No new card: none reaches a trade today.
- `docs/modules/DELETIONS.md`: **no change.** Every M5 delete, trim, rename and write-over found is
  already listed there (the Opus check added three to the deep dive's table: the membership-index
  row, the `.unreadable` rename and the owner's managed-list delete, all already in DELETIONS.md).
- HANDOFF.md's current section (the email outage under "Waits for you", MOD-5 done, next) and
  STATE.json (MOD-5 done, next MOD-6).

## What it found

| Entry | Finding | Evidence |
|---|---|---|
| **B-152** | A weekday NSE holiday makes the next day's run review the same session again; the session's advice rows and switch evaluations are written twice (20 and 98 rows on 5 dates); a second digest probably goes out | production counts, `rationale_hash` equal on 20 of 20, reproduced with the NSE calendar |
| **B-153** | The auditor reads the newest 5,000 switch rows; at 140 rows a day the 60-session grade of rows issued from about mid-October cannot be read (due from about 7 January) | reproduced, simulated |
| **B-154** | A percent-of-face-value dividend is skipped (rupee form credited); the warning names no stock and fires from five callers; nothing missed yet | live NSE read of the 30 held stocks (454 rows), reproduced |
| **B-155** | Six readers use only the newest 2,000 ledger rows; the ledger has 88 | code, counts |
| **B-156** | **No email delivered since 26 Nov 11:52 UTC** (31 dead, `SMTPServerDisconnected`); push works; nothing notifies the owner | outbox counts; routed to MOD-9; **needs the owner** |

Also measured and recorded in the deep dive: every one of the 564 advice rows carries a 12.0% stop
(FIX-038 is live only from tonight's run); the ledger replay finds 0 gaps; `reconcile` clean on all
22 runs; the 91 percent-dividend lines are the only WARNING from `core.portfolio.*` in 30 Oct to 2
Dec.

## Production reads (at the owner's standing word, CLAUDE.md section 9)

`railway ssh` from StockAgent against deploy `b8643fd5` (commit `040f217`), about 07:50 to 08:20 IST.
Ten probes, the seven section 8 commands, and counts from Railway's saved logs of 30 Oct to 30 Nov and
the console archive already on the box. Scripts and output: `analysis_data/mod5-reads-1202/`
(`m5_probe1.py` to `m5_probe10.py`, `m5_checks.sh`, `out/`).

- They printed counts, sizes, dates, status words, non-secret setting values and the names (not the
  values) of mail variables. **No ticker, price, money figure, user id, address or record text was
  printed.**
- Each read files or opened SQLite `mode=ro`, imported no product module (B-41; probe 4 imported the
  third-party `nse` package only, for 30 public NSE reads, 1.2 s apart) and ran under `python -B`.
  Nothing was written, deleted, sent to anyone or spent. Probe 3 read a cache whose feed differs from
  the live one; probe 4 replaced it.
- **Corrected by later reads:** the first log counter took Railway's `error` (every stderr line) for
  the Python level; section 8's command 6 first printed nothing (`[pid N]` precedes the logger name).
  AUD-046's "no percent rows" is false today.

## The Opus check (subagent): accept after fixes

It had no production access and edited nothing under the project; its brief carried the box's
100-thread limit. It found no made-up number: every [M] figure it could check matched the saved
outputs, every setting matched the code and every date, and all but about ten citations resolved.
Each finding was checked against the code or a saved output before acting.

| # | Finding | Done |
|---|---|---|
| 1 | **B-152's fix was wrong:** keyed on (date, symbol) it would keep one of the five pairs of a switch row | confirmed (`outcomes.py:369`); fix now (date, symbol) for advice and (date, origin, candidate) for switch rows |
| 2 | **B-154's 91 warnings are not one old row each run:** 59 are the 23:xx audit, the pipeline warns twice per row, five callers parse; skipping rows before the purchase would not stop them; shortfall ÷ 100 | confirmed by hour from the saved logs; deep dive and B-154 rewritten |
| 3 | **The managed-list cap does not stop a sale** (the pipeline advises every holding with a close; stops read the price) | confirmed (`pipeline.py:360-423`, `advisor.py:837-857`); section 6 corrected |
| 4 | "Every step is non-fatal; only counts reach the record" is wrong: symbols and reasons reach it, six steps sit outside any `try`, and digest, delivery, reconcile and case upkeep failures change nothing | confirmed; "Read this first" item 3 and section 7 rewritten, three rows added |
| 5 | B-153: rows from about mid-October lose their 60-session grade, not "late November" | simulation from the 66 dates and the last eight counts; worded as an estimate |
| 6 | An NSE read failure raises nothing; the signal is a services-logger line | confirmed; row added |
| 7 | Job status words are `ok`, `partial`, `failed`, `skipped_by_gate` | confirmed (`job_outcomes.py:46-50`) |
| 8 | Section 4 omitted the membership-index delete, the `.unreadable` rename, M1's SQL deletes in `retention.py`; "managed list only grows" is false (the owner's delete) | added; all already in DELETIONS.md |
| 9 | Section 8: command 4 is a simpler form of reconcile, ignores parked units; command 7 reads the oldest notes; commands 1 and 2 did not match the timestamp; `archive/portfolio.dropped.jsonl` missing from the "after tonight" check | fixed, the two seds tested on one line each |
| 10 to 18 | Manual add, CSV and seeding save the portfolio first; identity line is after the save; lock-file list; PARK/UNPARK are verdicts; six citations; narration cost of a re-run; dead-letter WARNING and 30/180 days; 61 older dead rows; B-155's other readers; `corporate_events.json` | all fixed |
| 19 | The 17:01 to 17:29 finish times are not in `out/` | the local Railway logs give 17:01 to 17:28; worded so |

The fixes were **not** sent back to Opus. One point it could not check: the deploy time.

## Not verified

What tonight's first run on the new stops, parking and active-share code does; whether a SWITCH
ever sat among the repeated advice rows; what a holiday re-run's digest text says (the rows
exist, the text was not read); what changed on 26 Nov for the mail; why 42 push rows for briefs and
weekly reviews are dead ("no push subscriptions registered", probably the second account); why 61
older dead email rows have no error text; why 15 stocks had no forecast row on 27 Nov (M4,
inferred). No test was written: nothing here runs.

## Tests and guards

`.stockai/bin/python scripts/ci/guarded_suite.py`, 08:27 to 08:49 IST, on the staged tree
`526def24` (this receipt's results were filled in afterwards): **PASS.** Main step 9,149 passed, 5
skipped, 1 xfailed (454 s); browser step 62 passed (828 s). Peak anon 1,996 MB (limit 2,400); 939 MB
at the start of the last step, 1,033 MB just after; no process left behind. Box check "nothing
new" before and after.

Guards on the staged tree: broad-except OK (132 grandfathered), deletions OK (44 listed), watches OK
(53 open), architecture map matches the code, KT docs check no errors, `archive_done_tasks.py` ran
(MOD-5's entry archived). HANDOFF's current section is 8,171 bytes (limit 8 KB); `next_phase` 465
characters (limit 600).

## Manifest

| File | Lines +/- |
|---|---|
| `docs/modules/M5-portfolio.md` | 424 / 0 |
| `docs/modules/README.md` | 1 / 1 |
| `docs/planning/PI-2026-09/BACKLOG.md` | 5 / 0 |
| `docs/planning/PI-2026-09/HANDOFF.md` | 42 / 42 |
| `docs/planning/PI-2026-09/STATE-tasks-archive.json` | 7 / 0 |
| `docs/planning/PI-2026-09/STATE.json` | 12 / 10 |

**Base revision** `a43f77f`. **Diff digest** (sha256 of `git diff --cached --binary a43f77f`
without this receipt): `f3801c5d994502523c7aeb81666606638a67f456fa3a8023c6e70c83382c3034`.

## Production

Not applicable: documents only. The commit deploys with the next window's push (3 Dec 00:10 IST
at the earliest), with the other waiting commits.
