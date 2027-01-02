# PR-026: fresh review, accepted (2 Jan 2027)

**Verdict: accepted** at `022b34cf` (base `da3ebc2d`, diff digest `fffe21be73877b30`, worked out again and the same). One medium finding, confirmed and
measured: it does not turn the answer, and it is [FIX-107](../stories/FIX-107.md), to be done before the script answers its next question.
Three fresh sessions, none of which built the story: autopilot 0102-1404-p17 and 0102-1407-p18 (cut off by the usage limit, and by the context budget), and
0102-1445-p19 (Opus 5.6), which read the whole code and test diff itself, ran the checks below and gives the verdict.

## Contract checked

| Acceptance criterion | Verdict |
|---|---|
| No read of a day later than the day simulated, a guard that raises | met: `History._known` and `_move`; tests for a later session, action, deal and for the day's own close at its open; prices changed after a day change no decision before it |
| The live rules' replay since 16 Nov lands near the live book, each difference explained | met for the row with live's top-ups and switches given (+0.68 points over 32 sessions); run again, every figure the same |
| Survivors: a stock delisted since is in the history on its days | met: unknown companies are kept and counted, one that stops trading ends at its last close |
| Nothing writes to a production store | met: no write in either script, a test compares the folder before and after |
| Living documents | met: KT section 13, testing guide 06-AE, PRODUCT_MAP, CODEBASE, M11 and the map say what the code does |
| The weights question, by the rule written before the run | answered: **no gain shown, the weights stay** |

## The lead worked out again by other code

Plain matrices of sessions by stocks made from the 1,800 files by a loader of the review's own, its own holiday check, signals, ranks, floors, returns and t value; from the product only NSE's
action texts are read by the live `action_record`. Nothing of `rule_replay` is called.

| 282 clean weeks, B less A | 30 sessions | t | 10 sessions | Years ahead |
|---|---|---|---|---|
| the builder's stored answer | +0.318 | 1.47 | +0.017 | 4 of 6 |
| the review's code, as built | +0.318 | 1.47 | +0.017 | the same six figures |
| and a renamed company's splits and demergers matched | +0.327 | 1.50 | +0.013 | 4 of 6 |
| and the return followed into the new name | +0.329 | 1.50 | +0.012 | 4 of 6 |
| needed | +0.5 | 2 | above 0 | 4 of 6 |

Also the same: 314 screens of 1,215 to 2,190 companies, 65 holiday files, 36 and 42 picks that stopped trading, 26 and 35 left out, one week without deals, the later weeks' +1.293 and t 2.41.
B passes only if every line of the rule holds, so the two that fail here settle it, whatever the finding does to the two books, which were not run again.

## Findings

| Severity | What | Evidence | Disposition |
|---|---|---|---|
| medium | **Splits, bonuses and demergers of a company renamed since are not seen.** NSE's list names a company by its symbol of today, the price files by the symbol of their day; `History.actions` and `price_view._read_list` match by symbol | 18 splits and bonuses and 30 other changes find their old symbol (renames read from the price files: 321, where a new symbol's previous close is the close of one that just ended; else the ISIN's issuer code). COSMOFILMS -34% on 16 Jun 2022 and MINDAIND -49% on 7 Jul 2022 were bonuses. 20 of 12,690 picks of A and 12 of B change. In a book such a fall fires a stop that never was | [FIX-107](../stories/FIX-107.md): a question about stops or the band rests on the book |
| low | **A rename reads as the end of trading:** the return stops at the old name's last close, and a book sells the stock after 20 sessions | 18 (A) and 26 (B) of the picks that "stopped trading" were renamed | FIX-107 |
| low | `LIMITS` does not say that today's industry list stands in for every year, nor that a real fall of half or more with nothing on NSE's list costs a book nothing (no such case in the days replayed) | read in the code; 273 such falls checked by the second session | FIX-107 |

No finding in the live product: nothing in `core/`, `services/` or `src/` is changed by this story. Live's own price files start again at a rename too, which was so before.

## Traced by hand, from the day files to the book

Three trades of a replay of 29 Apr to 22 Jul 2022, one for each kind of exit, worked out from raw prices, the written rules and the charge rates: CHENNPETRO (three closes above its band, in it
on Fri 6 May, bought on 9 May, 1,151 shares at 282.00, trailing stop on 27 May, sold at 269.80), GREENPANEL (573 at 592.00, case broken on 18 May, sold at 501.00), ADANITRANS (119 at
2,703.00, stop on 12 May, sold at 2,231.00). Day, shares, price, charges to the paisa and reason are the book's in all three, and so is which of them keeps its invalidation price.
An idea from before a sale buys nothing back, as `shelf.resale_wait` has it for the shelf: the sale forgets it, and the next can come only from a later screen.

## Commands and results

| Check | Result |
|---|---|
| Full suite in the clean copy on `022b34cf` (`autopilot.sh suite result`) | passed: 13,683 passed, 5 skipped, 1 xfailed; browser step 59 passed. Main's code has not moved since |
| The story's two test files, through the guard (second session) | 59 passed |
| CI's nine document and code guards on `022b34cf` | all pass |
| `scripts/rule_replay_live.py --root <copy of production>` | the receipt's three rows, to the last digit |
| `proof` (the builder's run) | proven; the tests were read: expected values are worked by hand, and the blend is tested against the live `run_screen` |

Not exercised: the 26-minute run of both books was not repeated. The review's scripts are in the git-ignored `analysis_data/pr-026/review/`.

## State

Merged to main with `--no-ff`; both commits are in STATE. Production verification: not applicable, a report run by hand that no job calls. No weight, setting or live rule is changed, and nothing goes to
PR-014-R2 (11 Jan 2027).
