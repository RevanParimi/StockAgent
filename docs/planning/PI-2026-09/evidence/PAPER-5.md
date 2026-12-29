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
