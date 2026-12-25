# PORT-UI-4: "Are the newer picks better than the Nifty?"

Story: [PORT-UI-4](../stories/PORT-UI-4.md), P1. Origin: the owner's inbox, 14 Dec 2026 (brief part C). Profit-path step: **measure**.
Lane: **light** (a read-only screen and a read-only endpoint: no buy, sell, size, grade, ledger or access change). Built in autopilot
`1216-0350-p7` (Sonnet 5.5, high, handed over at the context budget); screen fixes, the final Opus check, the suite and the records in
`1216-0418-p8` (Sonnet 5.5, high), 16 Dec 2026. Base revision `9f0058b`. **Accepted without a fresh-session review**, after two Opus
checks of the diff (below).

## Change (as shipped)

- `core/portfolio/buys_view.py` (new, read only): each stock the autopilot bought, followed through the ledger oldest shares first
  (splits, changed company codes) to its sales after charges, its dividends and the shares still held at the last settled close;
  beside it the same money in the Nifty 50 over the same days. Sold stocks stay in; a pick that cannot be valued is named with its
  reason and left out of both sides. Months and the verdict are money-weighted. PR-020 reads the same `build`.
- `services/api/routes/portfolio_api.py`: `GET /portfolio/buys`, the signed-in user's own ledger. `costs._as_written` is now
  `costs.as_written` (a rename, no behaviour change).
- `portfolio-compare.jsx`, `portfolio.jsx`, `styles.css`, `sw.js` (v22): a folded row, asked for on its first tap. "Too early to
  judge" until 30 buys made at least 30 trading days ago can be valued; "The Nifty 50 could not be read" without the index; a
  stock valued at an older close names that day; only buys old enough to be judged are coloured ahead or behind.
- Docs: TECHNICAL_DESIGN, AUTOPILOT_GUIDE, guide row 11-W; map regenerated, viewer and Atlas rebuilt.

## Opus checks (fresh subagents, xhigh), read only

1. On the first build (`1216-0350-p7`): CHANGES, 2 must-fix, both fixed in the backend with tests first; its screen points were
   done in the finishing session, the browser tests seen failing first (5 of 6 failed, then 6 of 6 passed).
2. On the whole final diff (`1216-0418-p8`): **ACCEPT**, nothing must-fix. It worked six further cases by hand (a sale over
   hand-added shares and part of a pick, a demerger with an older close, a same-day sale, a dividend after a split among them);
   all matched. Six nice-to-have findings are B-297; two earlier points are B-296. No code changed after it.

## Tests

- `tests/unit/test_buys_view_portui4.py`: 36, every figure worked by hand (a sold stock stays in; 29 buys say "too early"; the same
  money and days as the index).
- `tests/frontend/no_invented_figures.test.mjs`: 6 for this row (no request until the tap, verdict states, left-out count, no
  Nifty, the older close's day, a failed request and its retry).
- Full suite through the memory guard on the final tree: **PASS** (10,642 passed, 5 skipped, 1 xfailed; browser step 62 passed; peak anon 1,444 MB; 16 Dec 05:04 IST).

## Screenshots (demo data; not committed)

Phone (390 px) and PC, light and dark, seen by the builder: verdict first, the months, a sold and a part-sold stock, a stock that
could not be valued; no sideways scroll at either size. No separate design reader beyond the Opus checks (light lane).

## Production watch

`PORT-UI-4-W1` (STATE `pending_production_checks`): opened on a phone-size browser after the deploy that carries it, by 24 Dec.

## Production read, 25 Dec 2026 (B-307; read-only, CLAUDE.md section 9)

`PORT-UI-4-W1`, about 10:00 to 10:30 IST, autopilot 1225-0952-p15. Not read, for `PORT-UI-3-W1`'s reason; the same replay reads it. Extended to 31 Dec.

## Production read, 25 Dec 2026, replay (B-307; read-only, CLAUDE.md section 9)

`PORT-UI-4-W1`, about 10:30 IST, autopilot 1225-1030-p16. The app ran on this box at HEAD `a233a5b` (no Portfolio code differs from the deployed `faf433b`), with no background work, over a read-only copy of the primary book's folder and the two size-list files from production, in Chromium at 390 px; market closes were fetched live. The live page itself was not opened (it needs a sign-in no session holds). The copy was deleted after.

Pass. The row opens with no error; "Too early to judge", 16 of 30 buys old enough; 70 buys over six months, each month and buy with its result, the Nifty 50 and the points (76 of each); sold stocks show their sale date; 0 unpriced; no sideways scroll with a month open; no story id.
