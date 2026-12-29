# PAPER-5: another provider's model scores the blind 20%

Story: [PAPER-5](../stories/PAPER-5.md), P1. Lane: **light** (research scripts under `/home/coder/project/paper/`, outside git; no
product code, nothing deploys). Autopilot `1229-1255-p1` (Opus 5.6, xhigh), 29 Dec 2026, handed over at the context budget.
**In progress: no model has been called yet, nothing is spent.**

## What exists (all in `paper/experiment/`; the files as they were are in `archive/paper-2026-12-29/*before-paper5*`)

- `second.py` (SHA-256 `2537335c…`): the way to the model. The key stays in production's container: `ask` sends the questions there over
  `railway ssh`, a standard-library program makes the calls and prints one marked line per reply; nothing is written there, no product
  code runs, no key or exception text is printed. **Not run yet, no tests yet.**
- `second_check.py` (`56bb4698…`): the short check that chooses the model. Its rule is in its docstring, **written before any call**.
- `runs/second-check/set.json` (`c97b5e031dc66aaebe363b8010315cb48660418c92d0524446866e28693780bc`): 76 questions from the pilot's reviews:
  38 with their own planted defect (35 caught, 3 missed), 23 with another defect of the same change, 15 with one of another change.

`score.py`, `expt.py` and amendment 3's draft are unchanged. **`expt.py` must stay unchanged:** amendments 1b and 2 quote its SHA-256.

## Read on the way

- Production has the key (yes or no was read, not the key); it has no limit, so its balance is unknown to the app.
- Candidates, newest first, from OpenRouter's public list of 29 Dec: `moonshotai/kimi-k3.2-flash` (21 Dec, effort medium),
  `google/gemini-helium` (18 Dec, medium), `deepseek/deepseek-v4.1-flash-1214` (14 Dec, high: it has no medium). Estimate for all three,
  asked twice: about $1.20; stop at $3.60.

## Build sheet (what is left)

1. **`score.py`:** `second_row(reply, model)` makes a ledger row's fields (`status`, `answer` by `answer_of`, `usd`, `tokens`, `model`,
   `provider`): failed when the model that answered is not the one asked (its dated name counts as the same) or the text is not one word.
   `second_check.py ask` needs it. An `{'error': …}` reply is no try: raise `expt.LimitReached`, as `call_judge` does.
2. **Tests of `second.py`** (a fake `run`): order kept, a torn or missing line, the ssh failing, the length refusal, no key in the command.
3. **The check:** `second_check.py ask <model> <effort> 1`, then `2`, newest candidate first; `read`. Take the first that passes all five.
   Read by hand every answer that is not as expected, and write the figures of each model here.
4. **`score.py second [--max N]`,** beside `judge` (same lock, same refusal of steered reviews, two tries, three failures stop it), rows of kind
   `second`. The sample: `expt.spot_list` with `plant.SEED` over the **scored reviews of main planted items** (`M..`; never a pilot item or a clean
   one, which has no planted defect to match). Refuse to draw while a main review or a judge call is still to come: the draw depends on the
   whole list. It asks the judge's own question (`expt.judge_prompt`, `JUDGE_SYSTEM`) about each sampled review that asks for changes.
   An accepted review is missed by the registered definition: counted apart, never as agreement.
5. **`score.py agreement`,** refused until every sampled review is answered: the count overall and by arm, the 2 by 2 table, every
   disagreement, and `expt.analyse` twice: with the primary scores, and with the second's in place of them on the sample.
6. **Amendment 3, section 2b:** fill `[FILL]` (model ID, effort, prompt, how it was chosen and the check's figures). Say two things the draft does
   not: the 20% is drawn from the planted items' reviews, and this replaces amendment 2's rule that the author's score stands. Then
   `EXPERIMENT-CARD.md` section 5, item 3. `BRIEF.md` keeps its wording ("20% are scored a second time" stays true).
7. The Opus check (`checker`): the packet tool needs git, so the brief names the files and the `before-paper5` copies to compare with.

## Build and Opus check, then the rule fixed before the first call (autopilot 1229-1304-p2, Sonnet 5.6, 29 Dec)

- Built build-sheet items 1, 2, 4 and `agreement` (item 5's code): `score.py second`, `second_row`, the sample, tests.
  Found on the way and fixed: `second.ask` crashed on a torn reply line; `second_check.py ask` dropped paid replies when one call
  of a batch failed; `judge` used the pilot's $285 stop in the main run (now `stop_of`: the main run's once it has an item).
- **Opus check (`checker`), before any model call: changes requested**, all fixed: the rule did not say which pass decides;
  DeepSeek's listed dated name differs from the name asked (its answers would all have been thrown away); no outcome for a
  refused model; newer candidates skipped without a reason; a swap of replies between questions went unseen by the tests; a
  clean control's review crashed `scores`, so `judge`, `second`, `status` and `report`; paid replies lost at the ssh time limit.
  Also: no redirect with the key, two scorers never mixed, the check's spend stop in code. Second look: all fixed; it asked for
  three wording changes to the rule and `nex-ic` out, made as asked (a refusal is confirmed 15 minutes later, not an hour).
- **The rule** is `second_check.py`'s docstring; it replaces the earlier three-candidate one, before any call. Nine candidates.
  `ask` now takes `MODEL PASS`; `probe MODEL` first.
- **Hashes before the first probe (29 Dec 13:20 IST):** `second_check.py` `6a55fb6d…`, `second.py` `67df8674…`, `set.json`
  `c97b5e03…` (unchanged), `expt.py` `e16ceea9…` (unchanged). Tests: 182 passed (`test_score`, `test_second`, `test_reviews`,
  `test_expt`, by name).

### The check's result (29 Dec, 13:20 to 13:30 IST): the second scorer is chosen

`tencent/hy4.1-flash` (listed dated name `tencent/hy4.1-flash-20261224`), effort **high**, the first candidate, **passes all five**:

| pass | own | same | other | answers | failed tries | not as expected |
|---|---|---|---|---|---|---|
| 1 | 38 of 38 | 23 of 23 | 15 of 15 | 76 of 76 | 0 | none |
| 2 | 38 of 38 | 23 of 23 | 15 of 15 | 76 of 76 | 1 (answered at the second try) | none |

- Steady: 76 of 76. About $0.03 in all (it is not in the experiment's ledger). The probe's one reply was not a single word (the
  text is not kept); the rule does not pass a candidate over for that.
- Every reply came under the plain name asked. Four hosts served it (DeepInfra, Featherless, SiliconFlow, Tencent): the host
  is not pinned, which amendment 3 should say.
- Ledgers: `paper/experiment/runs/second-check/` (`probe.jsonl`, two passes); copies of them and of the files in
  `archive/paper-2026-12-29/*after-1229-1304-p2*`.

**Left (handed over at the context budget):**
1. `score.py`: `SECOND_MODEL = 'tencent/hy4.1-flash'`, `SECOND_DATED = 'tencent/hy4.1-flash-20261224'`, `SECOND_EFFORT = 'high'`.
2. `paper/prereg/AMENDMENT-3-draft.md` section 2b, the `[FILL]`: that model, both names, effort, temperature 0, `JUDGE_SYSTEM` and
   `expt.judge_prompt`, the rule and the figures above, hosts not pinned. It must also say: the 20% is of the planted items'
   reviews (48 of 240, not the card's about 64 of 320), and this replaces amendment 2's rule that the author's score stands; an
   accepted review is not sent (missed by definition); a review's own text can show its arm (amendment 2's limitation, again);
   the check's expected answers come mostly from the Opus judge (33 of 38), so later agreement with it is not independent
   evidence; all three expected misses are one item (P07). Then `EXPERIMENT-CARD.md` section 5, item 3.
3. The Opus check of what changed after its second look (the rule's wording as it asked, `nex-ic` out, the added tests) and of
   items 1 and 2; then accept (light). One change from its wording to record: a refusal is confirmed after 15 minutes, not an hour.

## Finished and accepted (autopilot 1229-1329-p3, Sonnet 5.6, 29 Dec)

Accepted without a fresh-session review (light).

- `score.py`: `SECOND_MODEL`, `SECOND_DATED`, `SECOND_EFFORT` set (test seen to fail first: a run with no model named asks the
  chosen one). Amendment 3 section 2b and card section 5 filled; PAPER-3's card step 3 names the second scorer.
- **Opus check (`checker`), two looks: changes requested, all made.** First look, nine findings: the draft promised to publish the
  review texts and the key (the registration shares no planted code); it claimed zero-retention hosts (two of the four are not);
  it did not say that a three-candidate rule was replaced before any call; cutoff, fallback, which result counts, tries and host
  precision were missing; the probe sentence and the judge dependence were wrong or too weak; a draw test would fail from 12 Jan
  (fixed date now; the file also passes with the clock at 15 Jan); `agreement` did not check which model answered (new test seen
  to fail first); `OUTLINE` and `draft/09` still said the author checks. Second look: the new fallback needed a test for "no longer
  served" and a word on earlier answers; its text was taken as given.
- **A switch of scorer, should the model be passed over,** needs: the three `SECOND_*` constants; the literal model and effort in
  `test_unasked_the_second_scorer_is_the_one_its_check_chose`; the old `second` rows marked set aside, not deleted. The code
  refuses mixed scorers until then.
- Checks: `test_score`, `test_second`, `test_reviews`, `test_expt`: **184 passed**. No product code: no suite, no proof. The
  ledger, `expt.py`, `second_check.py` and `set.json` are unchanged; no model was called.
- SHA-256, first 12: `score.py` `b9103cdd22e5`, `second.py` `ad313fe5c7db` (one docstring line since the probe),
  `tests/test_score.py` `bbcd8f03ae81`, amendment 3's draft `b21f17378f33`. Copies: `archive/paper-2026-12-29/*1229-1329-p3*`.
- **Left, in PAPER-3:** add the key's hash to amendment 3 when planting ends; the owner files it before any main review.
