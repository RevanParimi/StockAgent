# SHADOW-1 fresh-session review — two shadow shelves graded beside the live one

**Verdict: accepted** at `c088ea4`, merged to `main` as `df86e92`. No critical, high or medium
finding. Two low findings: L1 (tests: the story's tests build the auditor's rows by hand, and a
swap of the grade lookup's order passes them all) is fixed by the review's own cases, committed on
`main`; L2 (a weekday run that reads the screen a weekend run already read is recorded and never
compared), latent, goes to BACKLOG **B-151**. One nit fixed in the records commit (N1), one wording
nit to B-151 (N2). Production checks `SHADOW-1-W1` (from Mon 7 Dec, not 3 Jan: O3) and
`SHADOW-1-R1` added.

Card [SHADOW-1](../stories/SHADOW-1.md); implementation receipt
[SHADOW-1-implementation.md](SHADOW-1-implementation.md). Lane: decision path (the card's: it
defines alternative selections and their grading). Profit-path step: measure, for invest. Nothing
is bought from the shadow shelves; switching needs the owner's word.

## Context

- **A fresh session** (not the implementing one): autopilot `1202-0547-p6`, code-server, Opus 5.5
  at xhigh, Wed 2 Dec 2026 from about 05:47 IST. It read the card, the receipt, REVIEW.md, the
  diff, ATTR-1's R6 and R7, and the code the change reads and feeds: the discovery run, the shelf's
  `apply_deep_dives`, `recently_dived` and `record_dives`, the deep dive's result, the dive record,
  the idea lanes' `screen_calls`, `dive_calls` and `grade_calls`, the audit store's size join,
  YARD-1's `members` and `bucket_of`, FLOOR-2's `size_excess`, the weekly scorecard's builder and
  the scheduler's use of the run's result. It did not see the implementing chat.
- **Revision:** `story/SHADOW-1` = `c088ea4` on base `589b248`. `git diff 589b248 c088ea4 |
  sha256sum` = `7a7c66dc…5d64249`, as recorded. `kt_manifest.py verify … SHADOW-1-manifest.json
  --rev c088ea4`: mismatches [], `review_input_sha256` `a3cb5813…8275c3d`, as recorded.
- **The merge** `df86e92` differs from `c088ea4` only under `docs/planning/` (the implementing
  phase's records commits): `git diff --stat c088ea4 df86e92 -- . ':!docs/planning'` is empty.
- Box check "nothing new" at the start; the daily health line for 1 Dec was already written.
  `origin/main` = `040f217`, CI green (run 46762605977), as HANDOFF records.

## The contract checked

The receipt's rule, item by item against the code:

- **When** (`record_run`, called in `run_discovery_cycle` after `apply_deep_dives` and
  `rotate_stale`, before the alerts): one row a run day, the first wins; none when the shelf
  update raised (`shelf_ok`); a raise inside it is caught and costs only the row. N is
  `shelf_summary["added"]`, the new ideas alone (re-dives go through `apply_redives`). Matches D7
  and D13.
- **The dive's answer** (`latest_dives`, `dive_answer`): each stock's latest row of `dives.jsonl`
  on or before the run day and within the re-dive age, a tie on one day keeping the first row (as
  `dive_rows` grades the first); the run's own dives override it (`dive_date` is the run day,
  `deep_dive.py`). Refused: conviction under `discovery.min_conviction` (the shelf's own `<`, so
  0.55 passes), verdict INSUFFICIENT DATA, gate `abstain`, or no finite conviction. Matches R7
  and D4, D5. A dive about another company (FIX-033) or an analysis that failed (CLEAN-005)
  leaves no row, so that stock reads as not dived and is never refused: R7's "the dive may only
  say no", as the receipt says.
- **The two walks** (`form`): the cut in screen rank order, companies only by
  `instrument_kind`; the veto shelf the first N not refused; the size-balanced shelf the same walk
  with at most N // 3 micro companies (YARD-1's buckets, anything outside the three lists is
  micro); a refused micro company does not use the cap. The walk stops when both are full.
- **The grades** (`screen_figures`): the screen lane's 30-session row keyed by the trigger
  `screen:<screen date>` and the symbol, else the dive lane's `dive:<run day>|<symbol>`; used
  only when its `entry_on` is the session after the run day. `screen_calls` writes the trigger and
  dates a screen from the earliest run that read it, and `grade_calls` sets `entry_on =
  next_trading_day(issued)`, so on a run that is the screen's first both lanes enter on the same
  open the row expects. Checked end to end with the real auditor (RV1) and on production's rows
  (below).
- **The read** (`read`, `verdict`): a screen with picks is read once
  `trading_days_after(run day, 40)` is on or before the read day; each screen weighs the same;
  the lead over the live shelf is the difference of the two means, over the NIFTY 50 the shadow's
  mean excess; mean and median rounded to two places, "ahead" above 0.00 at two places, 60% as
  `ahead × 5 ≥ n × 3`, at least 8 screens, against both. Matches the card's rule.
- **The scorecard** (`build_row`, `weekly_scorecard`): only a week whose Sunday is the 1st to the
  7th, only the default user's store (the idea grades are kept there), rows dated after the week
  ignored. The line is shown when the block exists.
- **Nothing live changes:** the module's writes are `shadow_shelves.jsonl` and, through YARD-1's
  `members`, a refresh of its weekly size-list cache when a week old (the same lists the nightly
  grading reads). The shelf, the buy doors, the auditor and the advisor never read the shadow
  file; the scorecard is its only reader (`grep` of the tree). The live run with it on and off is
  the same (the story's test).

## Independent adversarial examples [local reproduction]

`tests/unit/test_shadow_shelves_shadow1_review.py`, written for this review, the NSE calendar
pinned to weekdays; every figure worked by hand in the docstrings:

- **RV1, the real auditor's rows reach the read.** A Saturday run on Friday's screen (cut A to
  F); dives A 0.50, B 0.70, C abstained at 0.90, an IPO at 0.80; the shelf added B and the IPO.
  `record_run` writes veto [B, D] (A under the floor, C abstained, D never dived) and
  size-balanced [D, E] (N = 2, no micro company: B is micro). Then `grade_idea_lanes` itself, on
  a made-up panel (entry 100 at Monday's open, the 30th close per stock, the Nifty flat), writes
  the screen and dive lanes; the read of the stored rows gives the live shelf 0.00 (B +4, the IPO
  −4 from the dive lane), the veto shelf +12.00 (B +4, D +20) and the size-balanced +10.50 (D +20,
  E +1), one screen, the rule not met; a session earlier the screen is still maturing.
- **RV2, a weekday run on the weekend's screen.** The same Saturday, then a manual run on Monday
  before Monday's prices: it reads Friday's screen again, which the auditor dates from Saturday
  (entry Monday), while the Monday row's picks enter on Tuesday. The Monday row is recorded and
  counted as ready, its three picks are left out as ungraded, and only Saturday's screen is
  compared (+12.00). Confirms L2 and that the drop is whole, not a bias.
- **Planted bugs**, each against the story's 44 tests and the review's 2: the entry check removed
  (story caught, review caught); **the dive lane read before the screen lane (story missed,
  review caught: L1)**; no grace sessions (both); the dive record ignored for the run's own dives
  (both); the screen keyed by the run day instead of the screen's date (both).

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| L1 | Low (tests) | `tests/unit/test_shadow_shelves_shadow1.py` (`_grade`) | The story's tests build the auditor's rows by hand in its format, so they cannot see the format move, and a swap of the lookup's order (the dive lane first) passes all 44. The order matters in L2's case: dive first would grade the live shelf's picks dived that day and drop the shadow's, a biased screen. The code is right. | Fixed: RV1 and RV2 committed on `main` as `7b21a0a` (`tests/unit/test_shadow_shelves_shadow1_review.py`) |
| L2 | Low, latent | `core/discovery/shadow_shelves.py` `screen_figures`; `core/audit/idea_lanes.py` `screen_calls` | A run on a weekday that reads a screen an earlier run already read (a manual run before the day's prices) writes its own row, which is counted as ready and never compared: the screen lane dates that screen's candidates from the earliest run, so every pick of the later row fails the entry check. The receipt's "it counts as a screen" holds for recording, not for the comparison. No wrong figure (the row drops whole); production: 0 of 6 screens were read by two runs, every run a Saturday. | BACKLOG **B-151** (a) |
| N1 | Nit | `docs/TECHNICAL_DESIGN.md` section 8, the shadow shelves' example | "If B and C are micro and D is small, the size-balanced shelf is D and E" needs E not micro too. | Fixed in the records commit |
| N2 | Nit | `shadow_shelves.line_text` | "N picks ungraded" counts a stock once for each shelf holding it; "only after 8 screens ahead of both … in 60% of them" packs the three conditions into one phrase. | BACKLOG **B-151** (b), with (a)'s fix |

Observed and not findings:

- **O1, the size-balanced shelf's construction (a product choice the card left to the
  receipt).** The card offered "the live process with micro companies capped at a fixed share of
  the cut" or ranking within size buckets; the receipt (D1 to D3) caps the picks of the veto walk
  instead. Its reasons hold: re-running the live process on a capped cut needs dives the run
  never made (model calls; the card: nothing live changes), and a cap on the cut leaves the top
  ranks unchanged at the shelf's sizes. For the owner at the deciding read: if the size-balanced
  shelf meets the rule, taking it means taking the veto walk and the cap together; its lead over
  the veto shelf, recorded beside it, is the size effect alone.
- **O2, production's N is larger than the receipt assumed** (read below): 5, 7, 8, 8, 25 and 9
  ideas added on the six runs since 24 Oct, not 1 to 3, so a screen's mean is over 5 to 9 stocks
  (more power than the receipt's power note says); 9 or 10 of each run's top 10 ranks had a dive
  answer within 30 days, so the veto shelf reads real answers, not "not dived".
- **O3, the first watch is a month earlier than proposed.** Sun 6 Dec is a month's first Sunday,
  so the first row (Sat 5 Dec, if deployed by then) is read by the 6 Dec scorecard; the receipt
  dated `SHADOW-1-W1` from 3 Jan 2027. Set from Mon 7 Dec.
- A run that crashes after the shelf saved and before the row, then runs again the same day,
  records N = 0 (the shelf already holds the additions): that screen is recorded and never
  compared, the safe side.

## Commands and results

```
# a detached worktree at c088ea4
pytest -q tests/unit/test_shadow_shelves_shadow1.py                -> 44 passed (5.0 s)
pytest -q tests/unit/test_shadow_shelves_shadow1_review.py         -> 2 passed (1.0 s)
scratchpad mutate_review.py (5 planted bugs)                       -> story 4 of 5, review 5 of 5
check_broad_except OK (132 grandfathered); check_deletions OK (44); check_watches OK (51 open);
architecture map check.py: matches; check_kt_docs errors []
# main after the merge df86e92, with the review's file
pytest -q <61 files: every test of core.discovery, the results/scorecard, idea lanes,
          size yard and active share, and both SHADOW-1 files>      -> 3,462 passed (118.8 s)
```

Guards on `main` with the records commit: see the history line. Not exercised here: the full
suite (the implementer's on `c088ea4`: PASS; the merge changes no code; the runner runs it on the
exact commit before the push); a live NSE read of the size lists (YARD-1's, reviewed); two
discovery runs at once (one scheduled job; two rows on a day keep the first).

## Production [read-only, at the owner's standing word, CLAUDE.md section 9]

`analysis_data/shadow1-review/join_probe.py` through `railway ssh`, logging off, no product
import, counts and dates only (no return, price or conviction printed; the rule was fixed in the
receipt before any of it). Wed 2 Dec about 05:57 IST:

- `dives.jsonl` holds 6 run rows (24 Oct to 28 Nov, every one a Saturday) and 182 dives; no screen
  was read by two runs; `shadow_shelves.jsonl` does not exist yet (not deployed).
- For the four runs graded at 10 sessions so far, the screen lane's rows carry
  `screen:<screen date>`, are dated from the run day, and enter on the Monday after it, the same
  session as the dive lane's rows of the run: the join the read makes holds on production's data.
- Additions a run: 5, 7, 8, 8, 25, 9 (O2); all in the cut but one on 7 Nov and one on 14 Nov
  (ideas from outside it, graded from the dive lane). Of each run's top 10 ranks, 9 or 10 had a
  dive within 30 days.

## Acceptance

| Card acceptance | Verdict |
|---|---|
| Tests on made-up markets | Met: the story's 44 and the review's 2 (the real auditor) |
| The shadow rows written weekly | Met: one row a run day after the shelf took its dives; the story's two Saturdays through the real discovery run |
| The dive as a veto (R7) | Met: top N by screen rank unless under the floor or abstained; companies only |
| Size-balanced (R6), the receipt's choice | Met, with O1 recorded for the owner |
| Graded with PR-017's lanes and YARD-1's yardsticks | Met: the auditor's 30-session rows, one entry session, the size-matched figure beside |
| The rule (8 screens; mean and median above +1; 60%; both) | Met: constants in the code, boundaries tested |
| A monthly read in the scorecard | Met: the first Sunday's, the default user's only |
| The first read dated in STATE's production checks | Met: `SHADOW-1-W1` and `SHADOW-1-R1`, with registry entries |
| Nothing live changes | Met: code tracing and the story's on/off test |

## Production checks

- **`SHADOW-1-W1`**, read-only, from the Monday after the first Saturday discovery run that follows
  the deploy carrying `df86e92` (Mon 7 Dec if deployed by Fri 4 Dec); deadline Fri 18 Dec: the
  receipt's check (one row a run, none twice a day; N equal to the run's `added` events; every pick
  a company of that run's screen; the veto shelf never holds a stock that run's or the 30 days'
  dive put under 0.55 or abstained; the size-balanced shelf at most N // 3 micro), and the 6 Dec
  scorecard of the default user carries the line "Shadow shelves" with 1 screen recorded and still
  maturing. A fail becomes a FIX card.
- **`SHADOW-1-R1`**, the first deciding read: the scorecard of the first month's first Sunday
  with 8 screens read, **Sun 4 Apr 2027 at the earliest** (the 8th Saturday from 5 Dec, 23 Jan
  2027, is read from 19 Mar 2027 by the product's calendar), a week later for each Saturday that
  adds nothing. If a shadow shelf meets the rule, ask the owner whether to switch (a new card);
  if not, say where each stands and read again monthly.

## Decision

**Accepted** at `c088ea4`; merged into `main` as `df86e92`, with the review's cases in their own
commit after it (`7b21a0a`). SHADOW-1 is `done`; production verification `pending_deployment` (the runner's
next push in a job-free window, the full suite first). Follow-ups: B-151; `SHADOW-1-W1`,
`SHADOW-1-R1`.

## Production read, 25 Dec 2026 (B-307; read-only, CLAUDE.md section 9)

`SHADOW-1-W1` **passed**, about 10:00 to 10:30 IST, autopilot 1225-0952-p15. Three rows (5, 12, 19 Dec), one a run; n equals that run's `added` events (5, 6, 1); every pick is in that run's screen; every veto pick with a dive row is at or over 0.55 and none abstained; size-balanced micro picks 1, 2, 0 against a cap of 1, 2, 0; the 6 Dec scorecard carries 'Shadow shelves'; no two run rows of `dives.jsonl` share a screen date (B-151).
