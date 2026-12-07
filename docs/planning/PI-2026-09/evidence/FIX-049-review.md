# FIX-049 — fresh-session review

**Verdict: accepted.** Fresh-session review by autopilot `1205-2236-p3` (code-server, Opus 5.5 at
xhigh, 5 Dec 2026 from 22:36 IST), a session that did not implement the story. Merged to `main` as
`387fa17` (the same tree as the tested merge, `21f3ae62`). Not deployed: it goes out with the
runner's next push of `main` in a job-free window, after the full suite on that commit.

## Review input, verified

- Baseline `b8ab734`, revision `9886013` (`story/FIX-049`, one commit).
- `git diff b8ab734 9886013 | sha256sum` = `e14baa3b…2014f`, as the receipt says (9 files, +524 −26).
- `kt_manifest.py verify FIX-049-manifest.json --rev 9886013`: review-input `79b6ba97…26f6`,
  mismatches [].
- `main` had moved since the baseline by documents only (`ec6ef21`: STATE, HANDOFF, the receipt,
  the manifest). The merge is clean.

## Contract checked

Card steps 2 to 6 and its acceptance: an idea horizon whose NSE list is empty, or starts after the
entry with fewer than 20 rows, is graded only when the stock has a close on every session of the
stretch the list does not cover and none moves more than 21% from the one before. Then the rest of
`horizon_in_basis` applies from the entry. Otherwise it fails closed (`no_exit_price`, or `pending`
while a file may still come). The row carries trigger `basis:closes` and a `basis` naming the
stretch. The exit grading is unchanged (`exit_shadow.py` untouched). No written grade changes
(append only). The report gives the screen and bare lanes the dives' "no grade" count.

Code read in full: `grade_calls`, `_silent_since`, `_closes_unbroken`, `_closes_note`,
`call_coverage`, `horizon_text`, `report._ideas`. The basis rule it builds on was also read:
`horizon_in_basis`, `ActionRecord`/`action_record`, `corp_actions_fn`, `read_corp_actions`,
`panel_fn`, `_bar`.

## Independent checks

1. **Old code.** The story's 11 tests on `9886013`: 11 passed. On `b8ab734` (detached worktree):
   9 fail. The 2 that pass on both are fail-closed guards.
2. **The reviewer's own cases** (9 scratch tests, not committed; expected results worked by hand;
   run through the real `grade_idea_lanes` into a real store), all as expected:
   - an unlisted halving **on the horizon day** is refused (the walk includes that session);
   - an unlisted halving **on the entry session** is graded correctly (+10%), because the entry
     open and the horizon close are both in the new shares;
   - a late list that **starts after the horizon** grades the 10-session row up to the horizon and
     the 30-session row up to the list's start;
   - a late list with an **unread bonus row** or a **demerger** after its start still refuses the
     horizons that span it;
   - a late list whose first row is a **listed 1:1 bonus the day after entry** applies the ratio
     (0%);
   - **rows with no date** still wait (`pending`);
   - a **real 2026 NSE holiday** inside the stretch needs no panel file (the calendar skips it);
   - **R1, the limit:** an unlisted 1:2 bonus (ratio 1.5) that goes ex on a day the stock closes at
     its upper band (+20% on the adjusted base) reads 100 → 80, −20%. That is inside 21%, so the
     rule grades it at −20%, though in the entry's shares it is +20% (finding L1).
3. **Readers of the new rows.** Nothing reads idea-lane triggers by position: `ideas.py` reads
   them by membership, `shadow_shelves._grades` by prefix (`screen:`), `per_trigger_precision`
   only scored rows (idea rows have `correct=None`). `report.py:56` and `attribution.py:57` read
   other lanes. `size_yard`, the conviction table and the shelves read the returns, as intended.
4. **The production read, checked against the rule** (`analysis_data/fix049/classified.json`):
   all 361 empty-or-late pairs have a bar on every session (bars = horizon). The largest move is
   20.0% (SGMART, a band day). None is over 21%.
5. **Is an empty list complete?** Read-only, at the owner's standing word (CLAUDE.md section 9):
   `analysis_data/fix049-review/probe_heg.py` and `.out`, about 22:45 IST; tickers, dates and moves
   only. NSE's per-stock list for HEG is empty, and the market-wide list (4,867 rows, 16 Sep 2024
   to 5 Dec 2026) has no HEG row of any kind. Yet HEG's raw closes moved −80.7% on 18 Oct 2024 and
   −62.6% on 7 Sep 2026, and its series ends 21 Sep 2026 (most likely its rows now sit under
   another code **[inferred]**). So an empty list is not always "no action". The closes check
   refuses both moves. HEG's one walked pair (a screen call entered 7 Sep 2026, on the day of the
   move) is graded correctly, because the entry open and the 10-session close are both after it.
   The other 9 stocks read have no moves over 16%. Across the 51 empty lists, the market-wide list
   holds no bonus or split row.
6. **Cost, measured.** `panel_fn` keeps every day file it reads for the night, about 0.6 MiB a day
   (synthetic, 3,200 symbols). On the first night the walk reads about 105 sessions (13 Jul to
   4 Dec 2026), 60 beyond the entry and horizon days the lanes already load: about 35 MiB more,
   freed when the lanes end. At most it is the union of the night's walked stretches.

## Findings

| ID | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| L1 | Low | `idea_lanes.py` module docstring; KT "Every deep dive graded"; the receipt | The stated limit is too narrow. "Every split and every bonus of 1:2 or more moves the price past that" holds only at an unchanged price. A 1:2 bonus ex on a day the stock rises 18.5% or more passes at −20% or less (R1: graded −20%, truly +20%). And the residual risk does not rest only on "NSE's empty list being complete": HEG's empty lists hide two basis changes. Today no walked pair is affected (all 361 under 21%, none of the 211 known events slipped this way); each such row carries `basis:closes` and can be left out | [BACKLOG B-211](../BACKLOG.md) |
| L2 | Low | `docs/TEAM_TESTING_GUIDE.md` | There is no human test case for the rule or the new counts (09-K, PR-017's, predates it) | 09-O added in the review commit |
| O1 | — | the receipt's O1 to O3 | Confirmed: one walk per due horizon (cheap); a session with no close leaves every horizon across it ungraded for good (fail-closed, as step 2 chose); both coverage readers default to the same folder | recorded |
| O2 | — | `ideas.py::call_coverage` | Counts a horizon reached on its matured day, before that day's file may have come, as `dive_coverage` does | recorded |
| O3 | — | check 6 | The walk loads about 60 more day files on the first night (about 35 MiB), freed when the lanes end | recorded |

No critical, high or medium finding.

## Commands, environment and results

Code-server, `.stockai` Python, detached worktrees under the session scratchpad.

- Story tests on `9886013`: 11 passed. On `b8ab734`: 9 failed, 2 passed.
- The reviewer's 9 cases on `9886013`: 9 passed.
- On the test merge (`15cd97e`, tree `21f3ae62` = `387fa17`'s), the guards: broad-except OK (129
  grandfathered), deletions OK (44), watches OK (66), handoff size OK, `check_kt_docs.py` no
  errors, `architecture_map/model/check.py` "match the code".
- Focused, on the test merge: `tests/unit/audit`, conviction check, idea lanes (PR-017, its
  review, FIX-049), shadow shelves and their review, size yard, corporate actions, exit (FIX-016,
  FIX-018, PR-009), scorecard gate, idea supply PR-037, job outcomes: **606 passed** (56 s).
- Full suite: not re-run here. It passed through the memory guard on `9886013` (the receipt). The
  merge adds only `ec6ef21`'s documents. The runner runs it on the exact commit before its push.
- Not exercised: a production nightly run of the new rule (`FIX-049-W1`).

## Acceptance checklist

- [x] The new tests fail on the old code and pass on the new (9 of 11; the 2 others are guards).
- [x] Decision path: stopped at `review_required`; reviewed by a fresh session.
- [x] No grade already written is changed (append only; the story test checks the file prefix).
- [x] KT section 7 states the rule (L1 narrows its wording); M11 updated; guards pass; the full
  suite passed on the reviewed revision.
- [x] Card step 3: `exit_shadow.py` untouched; a test pins the exit rule's reading.

## Decision and follow-up

**Accepted**, revision `9886013`, merged as `387fa17`. `production_verification`:
`pending_deployment`. Watch **`FIX-049-W1`** (the receipt's proposal, kept): after the deploy, the
first nightly audit's `graded_on_closes` above 0 for dives. The dive lane's `no_exit_price` falls
by at least 30 against the night before, and the screen lane's by at least 250. No `basis:closes`
row has a move over 21% into its horizon close. One newly graded dive matches NSE's bhavcopy entry
open and horizon close to the paisa. A fail becomes a card. A `basis:closes` row found on a stock
whose closes show another unlisted move over 21% promotes B-211.

## Production: `FIX-049-W1` read, 7 Dec 2026 (passed)

Deployed with `fa45256` (the runner's push of 28 commits at 00:55 IST Sun 6 Dec, after the full
suite on that commit). Autopilot `1207-1920-p9`, read-only at the owner's standing word (CLAUDE.md
section 9): `analysis_data/watch-reads-1207b/fix049_w1.py`. It read the console archive's
`audit graded` lines and checked the primary book's `advice_outcomes.jsonl` against the stored
bhavcopy.

| Night (23:45 IST) | Dive: graded, on closes, `no_exit_price` | Screen: graded, on closes, `no_exit_price` |
|---|---|---|
| 5 Dec, before | 0, -, 38 | 0, -, 329 |
| 6 Dec, the first after | 38, 38, 0 | 323, 323, 6 |

- **Pass:** dive `graded_on_closes` 38; its `no_exit_price` fell by 38 (rule: at least 30), the
  screen's by 323 (at least 250).
- **All 361 `basis:closes` rows** (dive 22, 8, 5, 3 at 10, 30, 60, 90 sessions; screen 323) match
  the bhavcopy's entry open and horizon close to the paisa, not just the one the rule asks for. The
  largest close-to-close move inside any of their stretches is 20.0% (rule: none over 21%), so
  B-211's trigger is not met.
- `audit_last_run.json`: 6 Dec, 361 graded. FIX-049 is `verified`; the row went to the history
  archive and its watch was removed.
