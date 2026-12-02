# MOD-9 — receipt: the deep dive into M9, Delivery

Lane: **light** (documents and planning records only: `docs/modules/`, the backlog, the module README's
status row; no code, setting, job or data changed; no buy, sell, size, grade, ledger arithmetic or account
write). **Accepted without a fresh-session review.** Card: [MOD-9](../stories/MOD-9.md). Profit-path step:
none directly (an owner request of 29 Nov 2026); what it found sits on **measure** (a delivery record that
says "delivered" for a queued message) and on the owner's own channel (email dead since 26 Nov).

## Phase (2 Dec 2026)

Autopilot `1202-1903-p3`, code-server, from about 19:03 IST; **Sonnet 5.5 built, an Opus subagent checked the
claims** (the card). Base **`a4704a6`**; `origin/main` was `040f217`, an ancestor of the base, so nothing to
rebase (15 commits unpushed before this one). The box check read "nothing new" at the start and before the
commit. It is outside the push window (19:34 IST), so **push pending (next window 00:10 IST, 3 Dec)**.

## What was done

- [docs/modules/M9-delivery.md](../../../modules/M9-delivery.md), by the folder's template: all nine sections,
  each fact marked measured, read from code, reproduced or inferred. README's status row links it.
- **BACKLOG B-172 to B-177** and B-156 lengthened (below). No card: every finding is latent, a message or a choice.
- `docs/modules/DELETIONS.md`: one sentence in the "Push subscriptions" row (an account's deletion does not
  remove its entry from the file the sender reads). Nothing else of M9's was missing from LOG-2's list; the
  Opus check added two things the doc now says itself (an account's deletion also removes its briefs and
  reviews, already covered by DELETIONS' account row; a retry's `last_error` overwrite is a field, not a delete).
- HANDOFF.md's current section and STATE.json (MOD-9 done, `next_task` MOD-10, `next_phase`).

## What it found

| Entry | Finding | Evidence |
|---|---|---|
| **B-156** (added to) | Email has died since 26 Nov 18:16 UTC (37 rows, 7 on each weekday, both accounts). The drop is **before the send** and, by the connection test, **at the AUTH command**: the send phase starts only after `login()` returns, a drop inside it reads "unknown outcome"; Gmail offers LOGIN, PLAIN and XOAUTH2 and closes the connection when the login starts. A wrong app password would read "login rejected", so a new one may not cure it | `channels.py:348-350, :358-361, :396-408`; probes 4 and 5 |
| **B-172** | Nothing tells the owner in words that a channel is dead, a brief did not run or the queue is stuck; the 08:50 row is `ok` when every email dies; a brief that does not run leaves no row | code, `app_logs`, the sent-log |
| **B-173** | "Delivered" means queued: `delivered = bool(queued)`; the sent-log, the job counts and the dedupe record a dead row as sent (0 of 441 records `delivered: false` while 49 alert emails are dead); the AUD-085 retry has never fired; 3 tries end in about 6 minutes | `channels.py:633-636`, `alerts.py:354, :366`; repro R1 |
| **B-174** | An account with no push subscription gets one dead push row per brief and review (43 of 141 dead letters, all account B), each a WARNING in the error backlog | `outbox.py:134-139`, the outbox |
| **B-175** | Account deletion leaves its push endpoint in `push_subscriptions.json` and its id in the alert audience; the push file is written without a lock | `atlas_store.py:419-523`, `channels.py:60-113`; repro R2, R3 |
| **B-176** | The weekly headline is the one model text sent unchecked (4 of 29 headlines said "advice", 26 Jul to 23 Aug) | `weekly.py:176`, the stored reviews |
| **B-177** | The index watch has no size check (only an empty list is refused); NIFTY SMALLCAP 250 holds 251 symbols in the cache | `index_watch.py:106-131`, the cache |

Also recorded in the deep dive: 415 outbox rows (274 accepted from 1 Nov, 141 dead from 29 Aug); a 441-line
sent-log (rotation about 1.8 years off at November's rate); 99 + 35 briefs and 21 + 8 reviews on the volume;
the brief's model text passed its check 6 of 6 times; the push file holds one subscription (A's).

## Production reads (at the owner's standing word, CLAUDE.md section 9)

`railway ssh` from StockAgent against deploy `b8643fd5` (commit `040f217`), 2 Dec 2026 about 19:06 to 19:13
IST: nine probes and the checks (`m9_probe1.py` to `m9_probe9.py`, `m9_checks.sh`); scripts and outputs in
`analysis_data/mod9-reads-1202/` (git-ignored, on the build box).

- They printed counts, sizes, dates, status words, setting or variable **names** and the values of five
  non-secret flags (email enabled, push enabled, transport, mail port, Atlas). No address, user id, push
  endpoint, company name or price was printed. **Product text did appear in small pieces** (the Opus check
  found it): probe 7 printed a few digit-masked words around "advice" in four stored weekly headlines and
  the error-backlog notice's logger names; the doc's header said "no message text", now corrected. The
  masks cover quoted strings, addresses, uuids, digits and capitalised tokens of two letters or more. The
  mail host was classified (is it Gmail's) and never printed. The password's **length** was printed, not
  the password; the doc no longer states it.
- Each probe read files or opened SQLite `mode=ro`, imported no product module (B-41) and ran under
  `python -B` with logging off. Nothing was written, deleted, sent or spent: no model call, no search.
- **One thing beyond a file read:** probe 5 opened connections from production to the mail host and read the
  greeting, started TLS and said EHLO, **with no login and no message**, to place B-156's drop: **3
  connections in 2 runs**, not one (the first run, from a script I did not keep, had no EHLO after TLS and
  so showed no login mechanisms; the second run is `m9_probe5.py`). I judged that a read (it sends no
  credential, no message, changes no state); the owner may disagree, and it is not part of the standing
  checks in section 8 unless they say so. My first draft of the second script stopped at my own mistake (a
  missing host name for `starttls`).
- **A local run touched a repo file:** my first run of `m9_repro.py` (from the repo root, 19:13 IST) made
  `delete_user_completely` open the repo's own git-ignored `data/chat_sessions.db` and run a DELETE for a
  made-up id (`u_1`); the file's modification time moved, no real account matches that id. The Opus check
  found it. The script now points the chat, telemetry and portfolio paths into its temp folder and was run
  again from a scratch folder: the output is identical.

## The Opus check (fresh subagent, general-purpose, model opus, effort xhigh; no production access; the 100-thread rule was in its brief)

Verdict: **accept after fixes**; 15 findings, all fixed or recorded in this commit; the fixes were not sent
back to it. It confirmed the sums of sections 1.2 and 1.3, the sent-log, brief and review figures, the 79
cleared texts and the 25 Feb 2027 date, section 8's checks 1 to 9, the three tries in about 6 minutes
(18:16:39, 18:17:40, 18:22:40), the B-173 mechanism (a duplicate key returns None and so counts as not
delivered), the B-175 mechanism, about 45 cites, and the repro; it found probes 1 to 4 and 6 to 9 read-only.

| # | Finding | What I did |
|---|---|---|
| 1 | Accepted counts cover only 1 Nov to 2 Dec: older delivered rows were deleted at 30 days before the archive existed | labels in 1.2, 1.3, point 2 and a new line in section 3's "Lost" list |
| 2 | "At or just after the login" is wrong: `phase = "send"` is set right after `login()`; the narrowing is the AUTH command; a bad password would read "login rejected"; 41 "unknown outcome" lines exist (28 Sep to 16 Nov, the backup email) | point 1, the table, B-156, HANDOFF: "at the AUTH command", with the two caveats and the 41 lines |
| 3 | The connection test was 3 connections in 2 runs, one of them from a script I did not save; "a missing host name" was only the second script's mistake | point 1, header, check 10, this receipt |
| 4 | Header [C]: the `scheduler.py` offset runs to the end of the file; its diff is FIX-047 only; `core/discovery/__init__.py` also differs (SHADOW-1) | rewritten; its cite 296-310 is 275-289 in production (I computed 21 lines, the check said 17: from the diff hunks) |
| 5 | B can receive account notices (lock-ins from its own brief, index changes on its own stocks); it has had none because they predate its first brief (lock-ins July, index 4 Oct, B's first brief 11 Oct) | point 2 |
| 6 | B-173's retry is "dead code" yet section 7 and B-175 describe it firing | "has never fired" |
| 7 | The `atlas.db` push table is written by `scripts/atlas_etl.py:132-160` | 1.3 and section 2 |
| 8 | Section 4 omissions: deletion removes the portfolio folder (briefs, reviews, archive); the "Kept where" column read backwards; a retry overwrites `last_error` | section 4 row and "Never pruned" line; section 3. The check's cite `:466-475` was wrong; it is `:489-495` |
| 9 | Rotation estimate: 3,559 lines left, November 5.5 a day, so about 1.8 years, not 3 | both places; the monthly counts (45, 50, 74, 90, 165) are in probe 9 |
| 10 | Section 6: `APP_PUBLIC_URL` was read (unset); `VAPID_CLAIM_EMAIL` has a default (`base.py:1212`); `DELIVERY_EMAIL_TO` is also the recipient of a direct send that names none (`channels.py:436`) | fixed; the password length dropped |
| 11 | Imprecise: "7 a day" is 7 a weekday (3 and 5 at the weekend); a 10-minute outage kills only rows whose tries fall in it; B-172(b) "once rows are queued"; "none has deleted" is not measurable | fixed in the doc, B-156, B-172, B-175, HANDOFF; marked [I] |
| 12 | Stale cites: `scheduler.py:940-985` is `:940-976`; `:558` is a comment (the registration is `:571-583`); section 7's brief cites miss `_ipo_watch` and the lock-in scan's WARNING | fixed |
| 13 | Privacy, low: probe 7 holds message-text fragments; the doc gave the password length | header corrected; length dropped; see above |
| 14 | The repro was not hermetic (opens `data/chat_sessions.db` and `data/telemetry.db` relative to the cwd) | script fixed and rerun; disclosed above |
| 15 | `m9_checks.sh` check 6 printed "last 7 days" but computes the month to date | label fixed; the doc does not use that number |

Not verified by it: the production commit, deploy and live time; the time of the mail test (no timestamp was
printed; the doc says "about 19:08 IST, my clock"); that the 78 cleared texts predate 30 Nov (inferred from
the archive's single row); that no member has deleted their account; Gmail's behaviour at the failure times.

## Tests and guards

No test was written: nothing here runs; the findings are BACKLOG entries.
`analysis_data/mod9-reads-1202/m9_repro.py` reproduces R1 to R3 locally (hermetic, a temp folder; no network;
output identical after the fix to its paths).

`.stockai/bin/python scripts/ci/guarded_suite.py`, about 19:35 to 20:02 IST, on the staged tree (the receipt's
results were filled in afterwards): **PASS.** Main step 9,155 passed, 5 skipped, 1 xfailed (504 s); browser
step 62 passed (1,002 s). Peak anon 1,263 MB in the main step and 1,790 MB in the browser step (limit 2,400);
no process left behind. Box check "nothing new" at the start, before the suite and before the commit.

Guards on the staged tree: broad-except OK (132 grandfathered), deletions OK (44 listed), watches OK (54
open, each with its STATE row), KT docs OK (no broken link), the architecture map matches the code. Code
changed: none (`git diff --cached --stat` lists documents and planning records only). Where the Opus check
and my own reading differed (its cite `:466-475` for the account's folder removal, its 17-line offset for
`core/discovery/__init__.py`) I checked the code and used what it showed.

## Manifest

| File | Lines +/- |
|---|---|
| `docs/modules/M9-delivery.md` | 248 / 0 |
| `docs/modules/DELETIONS.md` | 1 / 1 |
| `docs/modules/README.md` | 1 / 1 |
| `docs/planning/PI-2026-09/BACKLOG.md` | 7 / 1 (B-172 to B-177; B-156 lengthened) |
| `docs/planning/PI-2026-09/HANDOFF.md` | 14 / 12 |
| `docs/planning/PI-2026-09/STATE-tasks-archive.json` | 7 / 0 |
| `docs/planning/PI-2026-09/STATE.json` | 10 / 11 |
| `docs/planning/PI-2026-09/evidence/MOD-9.md` | this receipt |

**Base revision** `a4704a6`. **Diff digest** (sha256 of `git diff --cached --binary a4704a6` without this
receipt): `a4f324fe83002b68dc774f2ae0948e20f5feca5cda1da5ee3302cb4ef9c0244c`.

Scratch outside the repository (git-ignored): `analysis_data/mod9-reads-1202/` (9 probes, the checks, the
repro, their outputs). **Nothing pushed**: push pending (next window 00:10 IST, 3 Dec).

## Production

Not applicable: documents only. The commit deploys with the next window's push (3 Dec 00:10 IST at the
earliest), with the other waiting commits.
