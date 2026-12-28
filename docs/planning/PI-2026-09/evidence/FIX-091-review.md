# FIX-091: fresh-session review

**Verdict: accepted at `a18deb17` (`story/FIX-091`), and the one condition was met: the full suite passed (bcfb59ce, 12,732 and 62 passed); merged as `50a79a05`**. Fresh session, neither builder: autopilot `1227-1842-p23`, Opus 5.6 at xhigh, 27 Dec 2026. Lane: decision path (what is sold).

## Input

`git diff fe8ccd00..4cabd1be` (sha256 `fb7afc305d9de3a8`, first 16, as the receipt says), 14 files, five of them product files. `story/FIX-094` (`fe8ccd00`, with FIX-083 to 090) is in it, and `main` has no newer code. Read in full: the diff but the generated files, `sast_events`,
`recent_negative_events`, `exit_evidence`, the case bundle and the pillar review, the feed's store path, every reader of stored events (`grep` for the store and its `load`), and the documents' passages. Added by the review: eleven test cases (`a18deb17`; 72 in the file now); no product code, map or page changed.

## Contract, and what was traced

- **From NSE's row to the sale:** a father's sale of 4% goes into the event file on Thursday; Friday's review names it and sells. With the trust's purchase of the same shares filed Friday 09:00 the same review holds, and the file's first line is untouched. Filed at 15:30 or later it answers
  from the next close on. A purchase with no publication time answers nothing in a review, since nobody can say it was known.
- **The year, worked out again from NSE's own columns** (`rev/own.py`, no code of the story): 270 promoter sales of 2% or more by "Others" or in the market; 102 neutral, 4 under 2%, 164 still high. The story's code gives the same answer for each of the 270. The other side was public at the first close for 85 of the 106
  and came later for 21, as the receipt says.
- **Is any real exit hidden?** All 106 were read by seller and buyer. Most are wives, sons, family trusts, HUFs and holding firms. In about ten companies the buyer is new and became the promoter (CASTROLIND, BP's 51%; TBZ, STYLAMIND, KRONOX, SHREDIGCEM, AKG, TIKONA, LFIC, AAATECH, NAZARA). There the founders did leave, to one buyer who
  took the company, not to the public. Neutral is right for the exit rule, whose alarm is promoters selling to the market; NSE's "Inter-se transfer" has the same meaning since FIX-081. No case was found of shares that went to the public.
- **A second source agrees** (`rev/pit.py`, NSE's public insider filings, read only): for the 42 company days since May, the promoters' own insider filings call these moves gift, inheritance, inter-se, off-market or block deals. None is a high negative event, so the holding is not sold by that road either. The one high negative among them, THYROCARE, is another sale, in the market
  two days later (₹162.8 crore): it still sells, rightly.
- **"Both":** of the year's 199 rows, 85 hold only a sale, 95 only a purchase, 16 both and 3 neither. No row whose label names a side holds the other side's figures alone, so the rule for that case changes nothing seen.
- **It only takes away from a sale already high,** except for "Both": there 12 promoter sales a year now sell that did not. Those are the card's second point.

## Findings

| Severity | Finding | Disposition |
|---|---|---|
| Low, as before this story | Sixteen filings of six companies are family transfers that still sell: six because the two sides' days touch but differ by one (STARHEALTH, TIKONA, GALLANTT), ten because one sale was filed under two names. The receipt names seven of the ten; DSFCL's three have names that share no word | [BACKLOG](../BACKLOG.md) B-397, with a fix measured on the year for each: they answer exactly these sixteen |
| Low | A stored event does not say that its row was marked "Both", so the receipt's proposed watch could not be read from the event file | The watch in `rev/acc091.py` looks the filing up on NSE's list |
| Low | An event stored before the deploy from a "Both" row that held only a sale stays "acquired shares", positive. It has no number of shares, so it answers no sale, and its days in the exit rule are over soon | None |
| Test | Twelve of 15 extra planted faults were missed by the story's own file. The code was right in each place. Two change no answer (NSE spells its labels in full; no other source's event holds these facts). Ten were gaps: exactly 2% left, two sellers and one buyer, crossing 5%, a missing percentage, number of shares or time (two faults), a row whose shares and percentages disagree (two), a transfer beside a market sale | Eleven cases added; all ten are caught now |

## Commands and results, 27 Dec 2026, planting paused while they waited and ran

- `rev/test_rv091.py`, the reviewer's own 11 cases: all pass. One of them reads 400 random families (up to 8 filings, any mode, some sent twice, some after the close) against a model that adds up NSE's figures by itself: 180 sell, 220 hold, 53 sales are netted, no difference. At first it failed on its own last line (too few netted cases); no product code was at fault.
- On `4cabd1be`: the 19 test files that read stored events or these disclosures, 1,524 tests, pass. On `a18deb17`: the story's file, 72, passes; the map's check and two guards are clean.
- `rev/mut_rv.py`: the 15 faults, before and after the added cases.
- Proof on `fe8ccd00..a18deb17`: "proven FIX-091: fails without the fix (1 failed), passes with it (72 passed)"; 0 not proven.
- Taken from the builder's run on `4cabd1be`, not run again: the 40 planted faults, the map's browser runs and the other six guards. Only a test file changed since.
- **Not run:** the full suite, which is the condition. Production was not read.

## Acceptance

- A 4% "Others" sale with the promoters' matching purchase is neutral, and without one negative and high: met.
- A "Both" row with only `noOfShareSale` is a sale of its size, with only `noOfShareAcq` a purchase: met.
- The care: a purchase filed after the sale's event was stored is told in TECHNICAL_DESIGN section 6, in guide 02-W and in the tests: that evening's review sells on what was known, later ones do not.

## Production verification

Pending, once merged and deployed: watch `FIX-091-W1` (`rev/acc091.py` writes the records).
