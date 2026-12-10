# FIX-014 — fresh review: **accepted**

- **Context:** fresh session, autopilot `1210-2359-p1`, Opus 5.5 at xhigh, 11 Dec 2026. It built none of the story
  (built by `1210-2047-p10`).
- **Reviewed:** baseline `1f480e85`, revision `bb4f5936` (`story/FIX-014`), 9 files, one product file. The diff digest
  (`197f8fad…dff29d5`) and the [manifest](FIX-014-manifest.json) (`4ae605ed…`) match.
- **Accepted as merged:** `963a64af` on `main` = `bb4f5936` plus this review's documents commit `99d10084`. No product code and no
  test was changed by the review.

## What was checked

The contract: above 75%, the promoter group's market net counts only when it is positive; directors count as before; at or below
75%, and with no figure from NSE, everything counts as before.

1. **A second calculation, written from the card** (whole paise, per group, without `symbol_net`). Over production's copied filings
   of 5 Dec it agrees with the code and with the stored figure for **220 of 220** companies, and again with every company put at
   78%, 75.0001%, 75.0% and no figure. 20,000 random mixes (missing values, off-market trades, employees, shuffled order): no
   difference.
2. **16 deliberate faults, one at a time:** the cap at or above 75, the cap ignored, no floor, the floor on directors, the floor
   on both groups together, directors left out, the old rule, the share read only for a net sale, a share that was not read passed
   over, the window's two ends, a revision's twins, ... The tests catch **16 of 16**.
3. **Followed to the decision.** The net is written anew by each Saturday run, so no old figure survives the deploy. Its only
   reader is the screen's `insider_buying` signal, which is **ranked** against all companies, weight 0.10 (finding 2).
4. **Production, read-only** (the owner's standing word, CLAUDE.md section 9): the stored screens of 27 Nov, 1 and 4 Dec.

**The card's two questions.**

- *Never more confident than the event above 75%?* Yes for the promoter group. With a director in the **same filing** the two still
  differ (the builder's lead 1), and I agree with keeping it: in two filings the events would say what discovery says, since the
  event nets one filing at a time and discovery nets people. Of 629 filings, 4 hold a trade of each, none above 75%.
- *At or below 75% exactly as before?* Yes: the same function over the same trades; point 1 confirms it.

The builder's leads 3 (a sale without a value) and 4 (the net is over 28 days) are as the card asks and the same below the cap.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| 1 | low, document | TECHNICAL_DESIGN, section 8, limits | The list of limits still said that above 75% a purchase and a sale "score as the purchase alone", against the new rule text above it | Fixed in `99d10084`; the Atlas page was rebuilt and does not change |
| 2 | low today, older than this story (PR-011) | `core/discovery/screen.py:101` | **The screen ranks the net, so a few rupees count almost like crores.** No filing ranks 0.49; any net purchase at least 0.96; any net sale at most 0.02. That is about ±0.05 of the composite, as much as lay between the 1st and the 20th candidate on 4 Dec | [B-261](../BACKLOG.md); `FIX-014-W1` now also looks for it |

**What finding 2 means for this story** (5 Dec's figures, 2,160 companies, all at 78%):

| Promoter group | Rank before | Rank now |
|---|---|---|
| DALBHARAT's wash, ₹17.0 crore each way, net 0 | 0.997 | 0.488 (neutral) |
| Bought ₹20 lakh, sold ₹30 lakh | 0.969 | 0.488 (neutral) |
| PATINTLOG's wash, net +₹71,214 | 0.973 | 0.962 |

The card asks for PATINTLOG's net, +₹71,214, and gets it, so the story is met; but that net still ranks near the top. The same
holds below 75%: ESTER's promoters bought and sold ₹4.08 crore each, net −₹57, and ranked below every company with no
filing (0.013). I call it low because 2 of 220 companies were in this position, neither was among the 60 candidates of 4 Dec, and
the screen picks what is analysed, not what is bought. Whether ESTER would have been a candidate without it was not measured.

## Commands and results

Python 3.13.5, this box; no network except the read-only production read named above.

- Story file on `bb4f5936` in a detached worktree: 125 passed. With the discovery and scheduler files: 211 passed.
- **Full suite on the merge `963a64af`, through the memory guard:** PASS. Main step 9,958 passed, 5 skipped, 1 xfailed (563 s, peak anon 1,556 MB); browser step 62 passed (1,288 s, peak 2,060 MB)
- `autopilot.sh proof 1f480e85..HEAD`: `proven FIX-014: fails without the fix (1 failed, 98 passed), passes with it (125 passed)`, 0 of 1 not proven.
- Guards on the merge: watches, handoff size, broad except, architecture map, KT documents: pass.

**Not exercised:** a live company above 75% with both a purchase and a sale; none exists in production's data yet.

## Verdict

| Acceptance | Result |
|---|---|
| Hand-worked tests: the four cases, 75.0% and no figure | met |
| The two tests PR-011's re-review found missing | met; both faults are caught |
| KT section 8 states the rule; guide 06-I checks one such company | met, after finding 1's correction |
| Story file, changed files, full suite, `check_kt_docs` | met. The PDF is not rebuilt (AGENTS.md) |

**Accepted.** Status `done`; production verification `pending_deployment` (`FIX-014-W1`, from Sun 13 Dec). No line in
`config/decision_changes.yaml`: the rule changes no figure in production until a company above 75% has both sides.
