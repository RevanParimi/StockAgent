# CTX-1: the context-cost model and the square-root reset rule (research)

Autopilot `1223-0826-p12`, 23 Dec 2026, Sonnet 5.6 at high. Light lane, accepted without a fresh-session review.
Read-only: the harness log on the box only (calls and phases before 23 Dec 02:48:49 UTC); no live change. Base: StockAgent `e39bdf94`.

## Answer

- **The square-root rule holds on paper, in form.** Reset every `m* = sqrt(2K / (g x w))` useful calls: `K` the
  cost of one reset in cache-read tokens, `g` the context added per call, `w` the read weight with cache misses
  (about 1.07). On 25,716 real per-call steps, simulated resets bottom out at 170K / 255K / 280K / 337K / 350K
  against the formula's 164K / 240K / 275K / 332K / 338K (the five cases below). This shows that lumpy growth does
  not move the minimum; it is not independent proof, since both use the same reset charges and the same calls.
- **The first writing of it, `sqrt(2k(F+R)/g)` (k = write price over read price, 40), is incomplete.** It counts
  the whole fixed start `F` as newly written (about half is a cache read on a new session) and leaves out the
  re-gathering calls' reads and output and the handover notes. It agrees at small `R` and undershoots at large `R`.
- **Where to reset depends on `R`, the re-reading a reset forces, and `R` is not known.** At today's real hand-over
  point (about 222K) the cost is within 4% of the best if `R` is 10K to 62K, and 14% to 17% over it if `R` is 80K
  to 93K. Keep 200K; measure `R` before any replay.

## The fitted model

A session of `n` calls has context `C_i = F + g·i`; prompt tokens `n·F + g·n(n-1)/2`; writes = the first call's new
part, the growth, and missed cache; output `o` per call. All phases: F 46.5K (22.3K of it a cache read on a new
session), g 2.5K, output 1.1K a call, missed cache 0.19% of re-read context, all writes 1-hour. Within a session
the context grows almost linearly (phases, median R² 0.95). Growth per call by context: 9.1K below 50K, 4.2K from
50K to 100K, then 2.2K to 2.8K up to 800K (two thin bins at 1.9K and 3.8K).

**Error on sessions not fitted to** (fitted before 15 Dec, tested from it, from the call count alone). The fair
simple rule is "tokens per call x calls", priced at each session's own model:

| sessions (train / test) | model: median / 90th / bias, cost | simple rule: median / 90th / bias |
|---|---|---|
| phases (300 / 85) | 28.0% / 58% / -11% | 27.8% / 78% / +11% |
| subagents (115 / 60) | 30.9% / 56% / -29% | 21.4% / 51% / -11% |
| manual chats (70 / 20) | 20.6% / 54% / -29% | 31.4% / 109% / +2% |
| bench (37 / 143) | 28.9% / 58% / -17% | 43.7% / 63% / -1% |

- **On phase cost the model is no better than the simple rule at the median**, only at the tail; it is better on
  phase prompt tokens (27.6% against 37.8%). It is worse on subagents.
- A second form with the start fitted too (`Fe`; phases 109K, g 1.7K) gives phases 25.0% (90th 72%, bias +5%) and
  subagents 21.0%, and is much worse on short manual and bench sessions. **It was tried after seeing the first
  form's held-out error, so its figures are not a clean test.**
- So the call count alone does not predict one session: half the phases miss by more than 28% and one in ten by
  more than 58%.
- Where logged phase cost went (subagents not included, $1,678 at API prices): cache writes 32%, grown context
  re-read 32%, output 25%, the fixed start re-read 11%.

## The reset rule on the real steps

Replay: every phase's later calls joined into one stream (real growth and output), reset when the context would
pass the budget; each reset writes 3 handover calls and 4K of notes, writes the new start and `R`, and spends `q`
calls re-gathering. Cost per useful call over the best budget:

| reset case (R re-gathered, q calls) | best | 150K | 175K | 200K | 225K | 250K | 300K | 400K | 500K |
|---|---|---|---|---|---|---|---|---|---|
| low, assumed (10K, 3) | 170K | +0.7% | 0 | +0.5% | +1.5% | +3.6% | +8.4% | +19% | +31% |
| middle, assumed (40K, 10) | 255K | +20% | +8% | +2.9% | +0.9% | 0 | +1.0% | +7% | +16% |
| proxy, wide rule (62K, 9) | 280K | +51% | +21% | +9.0% | +3.6% | +1.1% | 0 | +3.8% | +11% |
| high, assumed (80K, 20) | 337K | | +59% | +28% | +14% | +6.7% | +0.8% | 0 | +4.7% |
| proxy, certain changes (93K, 14) | 350K | | +89% | +36% | +17% | +8.2% | +1.0% | 0 | +4.6% |

(Percentages are over the best of the budgets in the table; "best" is found on a 5K grid.)

- **`R` decides it and the log does not give it.** The proxy is the context added before the first file change in the
  phase after a handed-over one. Counting any inline script that opens a file as a change: 41K / 62K / 97K
  (quartiles) over 6 / 9 / 11 calls, 125 phases. Counting only visible writes: 65K / 93K / 120K over 10 / 14 / 23,
  119 phases (the check's wider list of writes: 59K / 89K / 117K). It is neither an upper nor a lower bound: it holds reading the new work needs anyway, a change may be
  a scratch file under the first rule, and the log keeps only a command's first 300 characters.
- **Today's real point is the 225K column, not the 200K one:** the budget is asked after the first call over it, and
  the 129 handed-over phases peaked at a median of 222K.
- A budget only reaches phases that hand over: 114 of 220 since 7 Dec, 66% of phase cost.

## Literature

Two searches and four pages (two are one study); no square-root reset rule stated as such for LLM agents, though
LangWatch's formula has the same square-root optimum, for compaction. The rule is not new.

- [LangWatch, "Finding the optimal context window"](https://langwatch.ai/research/finding-the-optimal-context-window)
  (2 Aug 2026; a blog-style case study, one engineer's 287,748 calls): best window 220K, within 10% from 170K to
  316K, on compaction, not a fresh session. Its formula on its own inputs does bottom out at 220K. It reports more
  corrections right after a compaction (42% against 18%), a quality cost this model leaves out.
- [arXiv 2611.22238](https://arxiv.org/html/2611.22238v1) (preprint): a break-even rule for dropping old tool
  results under prefix caching; no reset interval. Read in part.
- "When Does Context Compaction Pay in Long-Horizon Agents?" (ResearchGate): refused the fetch; not read.
- The square-root form itself is old: the economic order quantity (Harris 1913) and the optimal checkpoint interval
  (Young 1974, Daly 2006). From general knowledge; those papers were not re-read.

## The replay card: not now

- A live replay would have to hold quality at a larger context, which the log cannot show, for a gain the log does
  not settle: from today's point the best budget saves about 1% to 4% (`R` 10K to 62K) or 12% to 15% (`R` 80K to
  93K) on the phases that hand over. At `R` 10K the best budget is lower (170K), so raising it would lose: about 2%
  more at 250K, 7% more at 300K.
- **The next step is to measure `R`, read-only** (BACKLOG B-331): in handed-over pairs, the full transcripts say
  which files the second phase read again. If redundant re-reading is 60K or more, write the replay card for a
  larger budget; if it is near zero, a smaller one is worth the look; between, 200K stays.
- The budget stays 200K meanwhile (CLAUDE.md section 9: the full setup until parity is proven).
- For EFF-50: the large shares are cache writes, re-read of the grown context and output. Which lever pays most
  was not computed here.

## Limits

One box, one product, mostly one way of working. `g` and `R` are taken as independent of where the reset falls.
Quality is not modelled. Start-up reading is counted twice in the replay (the first calls' load is in the stream and
again in `R`); the check's recomputation without calls 1-9 gives bests 160K / 240K / 270K / 340K for the first four
cases and +6.3% instead of +9.2% at the proxy's 200K. Opus and Sonnet share the price ratios, not the growth (2.2K
against 3.0K a call, the check's figures). Claude Code's compaction has the same form with another `K`; not measured.

## Files and checks

In the agent-harness repository (commit `45c6869`, pushed): `autopilot/analysis/ctx1/ctx_model.py` (`python3 analysis/ctx1/ctx_model.py`
prints the figures above, except those marked as the check's) and `autopilot/tests/test_ctx1.py` (14 tests on
sessions built to a known law; pass). No StockAgent code changed, so no StockAgent suite.

**Opus check** (fresh subagent, Opus at xhigh, two passes, then one on the last edits): the arithmetic held and
every table figure matched; three claims did not, all corrected above.

| finding | done |
|---|---|
| the simple rule was priced at one average price, which flattered the model | priced at each session's model; both printed |
| the re-gathering proxy was called an upper figure, and matched read-only scripts | two rules, neither a bound; a fifth case at 93K |
| today's budget was read from the 200K column; the saving overstated or understated | the real point (222K) used; "not now, measure R" |
| start-up reading counted twice; the replay not independent of the formula | said under Answer and Limits |
| 7 of 11 deliberate breaks passed the tests | 5 tests added: one reset and `K` by hand, mixed prices, the proxy's two rules, the shares |
| the handover's reads left `R` out of `K`; no end date on the data; 3 figures not printed | fixed (`h x (F+R)`, `--until`, R², the handover peak, LangWatch's formula) |
| second pass: a taken backlog number, one self-contradicting line, the literature line, the data not pinned, 3 breaks unseen | B-331; reworded; pinned to 02:48:49 for calls and phases (same figures); 2 tests added and 1 extended |
