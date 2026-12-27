# FIX-082: fresh-session review (begun, no verdict yet)

**Status, 27 Dec 2026 05:35 IST:** autopilot `1227-0513-p36` (Opus 5.6), a session that built none of it, read the whole change and stopped at the context budget. **No verdict:** none of its
checks has run, because FIX-081's full suite held the box. By reading alone, nothing that blocks the story was found. The next reviewer (not the builders, `1225-1800-p19` and
`1226-1528-p9`) reads the diff again; these notes are leads, not findings.

## Read

- `git diff b57e236c..story/FIX-082` (`7eeb8688`), 16 files, +295 −50: all of it but `model.json` and the two generated pages. The receipt's sha256 was not recomputed.
- The rule and what it stands on: `recent_negative_events`, `exit_evidence`, `EvidenceReader`, `case_broken_reasons`, `case_broken_fires`, `decide`, `sessions_held`, the calendar's
  `trading_days_after` and `trading_days_ago`. `trading_days_after(bought, 14)` and `sessions_held` count the same sessions, a buy dated on a weekend included.
- Every reader of the list: the shadow row's `event_ids`, the screen's row and its "count only once it has been held 10 trading days", a sale's words, `explain_trades.py`, the guest book's reads.
  `waiting_cost` and the gate read verdicts, not events. The event store drops nothing with age, so a filing of session 1 is still there at session 14.
- KT, M5, M7, the guide's case 07-AM and the Atlas texts say what the code does.

## Leads

| # | Lead | What to do |
|---|---|---|
| 1 | It must not reach `main` before FIX-092: alone, it lets more of the model's loose "high" labels sell (21 of the 23 stored filings become watch items under FIX-092). The runner pushes whatever `main` holds | Merge the two together, once both are accepted |
| 2 | FIX-092's branch holds this one, and this one never goes live alone | Proposed: no full suite of its own; the one on FIX-092's final commit covers both. The reviewer decides |
| 3 | A buy never looks at stored filings (no reader of the event store in `core/discovery` or the buy code). The 16:30 job buys at the previous session's close, so a filing of that evening can already be stored; with this story the holding is then sold at session 10. MOTILALOFS, bought 26 Nov, had a SEBI order that evening. It was so before this story, and FIX-092 makes it rare | Likely low: one BACKLOG entry (next free number B-387); trigger: a `case_broken` sale whose filing is dated on or before the buy day |
| 4 | The receipt's question, 5 closes from session 10 or session 10 alone: 5 looks right, since FIX-075 can leave a stock alone on session 10 | Own cases cover a first look on session 12 |

## Ready to run, not run

In `analysis_data/fix082/rev/` (git-ignored, on this box): `SESSION=<session link> bash analysis_data/fix082/rev/go.sh`, once no suite and no push runs and FIX-081 is on `main` (it checks this).
Only its syntax was checked; the Python files have not been run at all, so a failure may be theirs. It merges `main` into the branch (a trial merge with `story/FIX-081` conflicts only in the four
generated map files), makes the map and both pages again, commits, then runs:

- `test_rr_fix082.py`: the real pipeline and autopilot, session by session over one book and one event store (a filing of session 2 must sell on 19 Oct and on no day before); news, a neutral transfer,
  a medium event and news from before the buy sell nothing; a first look on session 12; a stock bought again; FIX-077's lots; 3,000 random buys and filings against the rule restated as session
  numbers; the words on sessions 9 and 10. The same file runs on `main`'s code, where the cases that need the kept news must fail.
- `mut2.py`: 12 planted faults chosen apart from the builder's 13. Then the related tests, the eight guards, the proof, and the lines M5 and M7 point to.

**Then:** the verdict here, lead 2's choice, lead 3's entry, and the watch the resume file names.
