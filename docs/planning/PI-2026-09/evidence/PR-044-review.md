# PR-044 — fresh-session review

Story: [PR-044](../stories/PR-044.md) · implementation receipt: [PR-044](PR-044.md) · lane: decision path (the excerpts are read by the
analysis whose conviction decides a buy). **Fresh session:** autopilot `1223-1233-p8`, Opus 5.6, 23 Dec 2026; it built none of the story
(built by `1223-0955-p1` to `1223-1141-p7`). **Verdict: accepted.** Merged to `main` as `4d387976`.

## What was reviewed

- `story/PR-044` at `f0e99100`, three commits on `d014d04e`. `git diff d014d04e..f0e99100 | sha256sum` = `7d7b41bbec346858…`. No product code
  or test was changed by this review. Outside `docs/planning` the merge is identical to the branch.
- Read: the whole product diff, the 815-line test file, the changes to the living documents; and around them the search shadow, the
  bundle builder, the orchestrator's run, the analyst's model call, the dive loop, the weekly run, the grade writer and every reader of a
  grade's `triggers` or of the bundle. The generated map files were checked by their guard, not read.

## The contract checked

A `read` dive sees only strong dates from 30 days before its day to that day, inside the caps. Every other run (control dive, daily review, chat,
forecast, switch off) sends the bytes it sent before. The record holds what was read. The rule is read once, on the first day all four groups hold 30.

## Independent checks

1. **`main` beside the branch, byte for byte:** the bundle's prompt text and the bare judge's evidence of a run that reads nothing, three paths by
   three section sizes (up to past the 18,000 cap): identical hashes in all 9 cases.
2. **The rule against the reviewer's own version,** written from KT section 7's words alone (it walks the days one by one): 300 random sets of up to
   720 grades, with repeats, failed searches, abstentions and grades written either side of midnight IST. No difference in answer, day or
   points (66 helps, 99 no benefit, 135 too few).
3. **21 wrong implementations,** one at a time, in scratch copies: every one was caught, each by a test of the thing broken; an unbroken control passed.
   (A first run was thrown away: its temporary folder sat inside the checkout, which the test sandbox refuses, so everything failed.)
4. **A damaged excerpt through the real OpenAI client** on a stand-in transport: finding 1.
5. **Traced by hand:** a dive's day and symbol to its half, its mark, its row, its grade's `search:` trigger and the report line. The new triggers
   reach no advice figure: those tables take only rows with a right-or-wrong verdict, and the report leaves the idea lanes out.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| 1 | low, latent | `second_search._one_line`; `dive_record.append_reads` | An excerpt or title holding half of an emoji (a service that cuts text by UTF-16 units can send one, `\ud83d`) goes into the prompt as it is. The model client then refuses to send it (`UnicodeEncodeError`, three tries), so **that dive is lost**, where the contract says a bad search leaves today's prompt. Its read row and those after it in the run are not written either. Seen in none of production's 975 Exa answers (such a row could not have been written, and no row failed). Serper's snippets have the same gap today | **B-334**, with its trigger; `PR-044-W1` looks for it |
| 2 | known limit | `ideas.second_search_table` | The rule counts dives, not stocks, and 30 a group shows only a large difference. Written in KT and the receipt before any dive read | None: B-54 is the same question for PR-018 |

No critical, high or medium finding.

## Commands and results

- Focused: the story's file, the search shadow's and the guest lane's, 140 passed; 27 files on the bundle, the analyst and the bare judge, 864 passed; 20
  files on dives, grades and the weekly run, 839 passed. In all 1,843, on `f0e99100`.
- Guards on `f0e99100`, all pass: broad except, KT documents, map, watches, HANDOFF size.
- **The full suite was not run again by this review.** The builder's run on `f0e99100` passed (11,090, browser 62); since then only planning
  records changed. The runner runs it on the exact commit before the push.
- Not exercised: the real Exa from this code. `PR-044-W1` is the first look.

## Acceptance checklist

Grades with n on one page, "too few to judge" under 30: yes (the audit report's "Second search" line). "No benefit" ends the card and the switch goes off:
the rule says so; a session does it at `PR-044-R1`. Undated or later item never read, cap holds, prompt identical with the switch off: yes, tested.
The daily review of held stocks is the card's second step: not in this build, and only if the rule says "helps".

## Production verification (`PR-044-W1`, after the push and deploy)

Read only, after the first Saturday run on the deploy: that day's rows of `dives.jsonl`, `dive_reads.jsonl` and `search_shadow.jsonl`, the `second_search` rows of
`llm_calls`, and the run's log. **Pass:** both halves are there; one read row for each dive not in the control half; every item read has a strong date
within 30 days; `exa:failed` on at most 1 in 5 of the reading half; no dive lost to `UnicodeEncodeError`; one Exa call a reading dive.
Record the counts, the seconds and the cost. **`PR-044-R1`** reads the rule's answer in the audit report.

## Follow-up, 24 Dec (autopilot `1224-0703-p2`): the change-list line (B-338)

`config/decision_changes.yaml` now marks PR-044 on 26 Dec, the first discovery run it can act in. Test
`test_the_second_search_split_is_marked_from_its_first_saturday`, seen failing first. A data row: no screen code changed, so
`ui:screens` was not run. Sonnet 5.6, light; the Opus check is named in the PAPER-3 receipt.

## Production: `PR-044-W1` passed (30 Dec 2026)

Autopilot 1230-0101-p9, read-only. 25 dives, 13 control and 12 reading; the 12 read rows are exactly the non-control dives (arm rule recounted); 33 items, all strong-dated, 0 to 25 days old; exa:failed 0 of 12; no UnicodeEncodeError; 12 second_search calls, all ok; 101.7 s, USD 0.089.
