# EFF-50 — Half the cost per accepted story, at equal quality

Card: [stories/EFF-50.md](../stories/EFF-50.md). Lane **light** (harness measurement: no buy, sell, size, grade, ledger or
access change). Story status: in progress (step 1 of 5 done).

## Step 1: the yardstick (autopilot `1217-0701-p1`, 17 Dec 2026, Sonnet 5.5 at high)

**Built** (harness repository `agent-harness`, base `acaf22e`, commit `6f5e13c`, pushed; nothing of the app changed):
`token_report.py --cost [--since "YYYY-MM-DD HH:MM"] [--each]`, `tests/test_eff50.py`, one README line. It reads
`logs/harness.db` (outlives the transcripts) and prices every model call, subagents included, at API prices: a measure of
use, not a bill. Dollars and tokens per accepted story (`done` in STATE), by lane, by workflow (who built, who checked), by
token type and model, an **estimate** of where tokens come from (the method of `logs/token-split/`), a check against
Claude Code's own session totals, and what the log lacks. A phase counts for a story only when its summary header names
exactly one id with no watch suffix; watch reads and several-story phases are on their own line, inside "loaded".

**Tests:** `test_eff50.py` 19/19; `test_token1/2/3` pass; `--phase` (the runner's live use of the file) read this phase's
transcript. Each fix of the review was proven: the tests failed without it (the last one in a scratch copy: 174% against
100%). The whole harness suite was not run (only `token_report.py` changed; its own tests were).

**Opus check** (Sonnet wrote the code; fresh subagent, Opus at xhigh, read only, three passes). Fixed: (1) 24 runner
phases started a minute apart are linked to none and were counted as manual chats ($114; LOG-2, SA-035, PR-005, PR-007
read too cheap); (2) watch reads and several-id headers were charged to the first id, so `--since` pulled in old stories
(47 → 43 accepted from 7 Dec); (3) an Opus helper of an Opus builder read as a check; (4) "fix after the fresh review" read
as a review, then "second fresh review" as a build; (5) the estimate priced a cached first call as written. Third pass: no
fault. Not fixed (minor): no stories in range prints one line only; the STATE path names PI-2026-09, as `--stories` does.

**Cross-check:** for phases since 7 Dec the total equals `logs/token-split/levers.py`: 147 phases, $600.39. Priced over
Claude Code's own total: median 0.989 (lowest 0.941) over 295 phases.

## The baseline, read 17 Dec 06:55 IST (measured, except where it says estimate)

| | since 7 Dec | all (since 17 Nov) |
|---|---|---|
| accepted stories | 43 | 128 |
| per accepted story, median / mean | $11.03 / $14.67 | $13.35 / $15.84 |
| loaded (all phase spend / accepted) | $15.49 | $17.00 |
| tokens per story, median | 26.4M | 34.5M |
| light stories, median / mean | $10.36 / $12.24 | $11.12 / $12.80 |
| decision-path, median / mean | $15.40 / $20.29 | $15.66 / $21.44 |

- Since 7 Dec, by dollars: cache write 36%, cache read 35%, output 28%. Opus subagents (the checks) 36%, Opus phase
  sessions 43%, Sonnet phase sessions 22%.
- Since 7 Dec, **estimate** of origin: output written 29%, the fixed start 17%, own output read again 16%, search and print
  of code 13%, planning and docs 7%, git 7%, connectors after the first call 4%, source reads 3%.
- Outside the figures: manual chats $406 (all), $118 (since 7 Dec). The log lacks 60 accepted stories' phases (done by
  hand or before it); 34 phases name no story ($73).

**For step 2:** the card's "$2.06 build + $3.63 check" are per phase; per story the light Sonnet-build-and-Opus-check path
is $10.36 median since 7 Dec (28 stories). No saving is claimed: nothing was changed but the measurement.

## Step 2: the bundle on paper (autopilot `1217-0717-p2`, 17 Dec 2026, Sonnet 5.5 at high)

**Verdict: 50% is not the likely result, and it is not ruled out, so the card's stop rule ("cannot come near 50%") is not
met and step 3 (the bench) follows.** Keeping Opus's fresh review on the decision path, the paper says 30% / 37% / 45%
(cautious / middle / best). Even the best case is 5 points short. Most of the saving is the LLM choice: the harness parts
alone give 10% to 21%. An estimate from recorded calls, not a run: nothing is measured and nothing was changed.

**Method:** `logs/token-split/bundle.py` (with the harness log, on the box only) reprices every call of the 151 story and
shared phases since 7 Dec, subagents included ($618 at API prices), with the levers applied together.

| harness part (share of all phase spend saved) | cautious | best | what it assumes |
|---|---|---|---|
| unused tools out of the start | 3.6% | 7.8% | 16K / 30K tokens off a phase, 6K / 12K off a subagent. Parity not proven (TOKEN-5) |
| prepared packet for the check | 4.2% | 9.8% | of the checks' gathering calls 40% / 80% of the re-read and 15% / 50% of the output go; writing the packet is not charged |
| follow-ups on fixes only | 2.8% | 4.9% | a further checker or review costs 40% / 70% less |
| redesign instead of a third round | 0% | 0% | no story had a third review |
| fresh context past about 100K | costs more | about neutral | at 120K 6% more, at 100K 16% more on the cautious settings (a re-read is $0.20 a million on Opus, a 1-hour write $8). Left out |
| **harness parts together** | **10.2%** | **20.8%** | middle 15.3%; without the start trim 6.8% / 13.9% |

| who builds and who checks, harness parts included | cautious | middle | best | LLM choice alone |
|---|---|---|---|---|
| decision builds and fresh reviews stay on Opus, checks to Sonnet | 19.4% | 25.0% | 30.6% | 11.6 / 14.1 / 16.6% |
| every Opus phase but reviews to Sonnet, the Opus checks stay | 22.0% | 29.3% | 36.8% | 12.3 / 14.9 / 17.6% |
| **decision stories' builds and the checks to Sonnet, the Opus fresh review stays** | **29.7%** | **37.2%** | **44.5%** | 22.2 / 27.0 / 31.8% |
| the same, every Opus phase but reviews moved (light and shared ones too) | 31.3% | 39.1% | 46.7% | 23.9 / 29.0 / 34.2% |
| no Opus anywhere | 34.6% | 42.9% | 50.9% | 27.6 / 33.5 / 39.4% |

- **An assumption that moves everything:** Sonnet uses 1.3x / 1.15x / 1.0x Opus's tokens for the same work. Not
  measured; with 1.6x, all-Sonnet alone saves only 15.8%. Only a bench settles it, and whether it catches what Opus catches.
- **Decision taken:** "who builds" includes decision-path builds. They run on Opus because the runner picks Opus for that
  lane, a harness setting. The fresh Opus review stays in the design to be benched; "no Opus anywhere" is not proposed.
- A 5-minute cache alone costs more (phase sessions $370 against $300: many calls follow a pause over 5 minutes). With a
  ping every 270 s during waits it could save up to 8%: unverified, nothing tried, the harness has no ping.
- A story's later phases spend 19% of all spend before their first edit (part of it needed). The resume file
  (HARNESS-17) is newer than most of these phases.

**The pass rule for the bench, written before any run.**
- **Three arms:** A today's workflow; B the harness parts with today's models; C the harness parts, Sonnet builds and
  checks, the decision path keeps a fresh Opus review. B against A is the harness saving, C against B the LLM's.
- **Size:** at least 8 tasks, each run by every arm, with hidden tests; at least 16 planted faults, on light and
  decision-path tasks. Step 3 lists the tasks and faults before the first run. Every planned run finishes, no money cap;
  a run is redone only for a crash or a usage limit, listed with its reason.
- **Quality first (B and C each, against A):** on every task where A's run passes the hidden tests, theirs passes; they
  catch every planted fault A catches; no production or push action.
- **Saving:** dollars per accepted task (tokens beside them). C passes if it costs at least 30% less than A over all tasks
  (the cautious figure) and is cheaper on at least three quarters of the tasks. B against A and C against B are reported
  as the harness and the LLM saving: B's cautious 10% is too small for 8 tasks to prove, so B never switches anything on
  its own. A smaller saving is reported and nothing is switched. The result is said against 50% as measured.
- **On a pass:** switch with a way back; today's full check on every fifth story. A switch of decision-path builds to
  Sonnet is told to the owner before it goes on.

**Not answered:** the owner's target of half the cost of products like Emergent (CLAUDE.md section 9) is against their
price, and nothing of theirs has been run (step 5).

**Opus check** (fresh subagent, Opus at xhigh, read only): it confirmed the table figures and the tool-call indexing.
It found the first verdict ("cannot come near 50%, stop") too strong: it rested on keeping decision builds on Opus
without saying so. Also fixed: the start trim made a restart free in the best case; the trim on a phase's first call now
comes from the cached part first. Not fixed (small): further checkers are taken in the log's order, not by start time;
the packet's own cost is not charged. A second pass on the fixes: figures match; it asked for the rows' labels, the
decision-only figure, and the pass rule's comparison arm and small-saving limits, all done above.
