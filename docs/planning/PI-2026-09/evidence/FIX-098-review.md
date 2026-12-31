# FIX-098 — fresh-session reviews

Story: [FIX-098](../stories/FIX-098.md) · implementation receipt: [FIX-098](FIX-098-implementation.md) · lane: decision path (the text every analysis
scores). Two fresh reviews, the newest first.

## Second review: accepted at `e54ee87b`

**Fresh session:** autopilot `1231-1034-p8`, Opus 5.6, 31 Dec 2026; it built none of the story and did not write the first review.
**Verdict: accepted.** The first review's two findings are gone, the figures are right, and three low findings are BACKLOG B-416.

**Input:** `story/FIX-098` at `e54ee87b` against its merge base `fe4d0301`; `git diff main...story/FIX-098 | sha256sum` = `5563932a6ab5f243…`.
The code, tests and documents were read whole, with the functions around them and every reader of the changed fields; of the generated map only its diff.
Main's code had not moved since. The full suite passed on that commit (13,081 and 59, 31 Dec 10:29, read from `autopilot.sh suite result`).

### What was checked, with examples of the reviewer's own

| Question | How | Result |
|---|---|---|
| Does the filter still take out the company's own facts (F1)? | production's 57 rows that name a buyback replayed, each on its own day with the 1,000 characters a dive reads, and compared word for word | 7 changed, each right or harmless. EMCURE and GULFOILLUB keep headline and link; METROPOLIS and SHARDAMOTR are whole |
| Does "Dec. 1" end a sentence (F2)? | ALIVUS's row | no: the whole sentence goes, nothing is left over |
| Do the marks claim something unchecked? | read: "[left out]", "[amount unclear]" | no. How a model reads the short mark was not tried (the replay of session 3 had the longer one); the watch looks at it |
| Is growth a year's growth? | eleven statements made by hand: whole, newest quarter blank, half-yearly, one column, a year-ago quarter without depreciation, no profit row, no revenue row, a loss, empty cells, a lender, a year end 24 days off | each figure as worked out by hand, or "not available"; the statuses the gate reads are right |
| Is it right on real statements? | Yahoo read live for SUZLON, WELSPUNLIV, DALMIASUG, VRLLOG, SBIN, BAJFINANCE, TCS | the figures in the receipt and TECHNICAL_DESIGN; a bank and a lender show net interest income and no margin |
| Can "none filed" be wrong after a symbol change? | NSE's lists read live | ETERNAL (once ZOMATO) reaches back to 2021, LTM to 2016, TMPV to 2004: the 12 months are covered |
| Does it reach the prompt, and only it? | read: the prefetch runs before the bundle; both callers; the provenance's reason is stored and changes no status | yes; the search shadow keeps the raw rows |
| Can it hang or break a line? | 3,000 random texts, each with a filing and without; six built to be slow | slowest 0.015 s and 0.34 s; no line lost its start |
| Do the tests catch faults? | 27 faults planted one at a time (NSE's rows, the window, headlines, the word rules, the limits, both callers, the year, the quarter before, each profit line's name) | 27 of 27 caught. A 28th broke the file's syntax; it was planted again properly and is counted once |

`autopilot.sh proof main..story/FIX-098`: proven. The four story test files: 175 passed. CI's guards and the map's: all eight pass.

### Findings: none critical, high or medium

| # | Severity | Where | What happens | Where it goes |
|---|---|---|---|---|
| R1 | low | `buyback_check.py`, `_ONE` | Another company's "buybacks worth ₹700 crore", "buys back" or "bought back shares" passes; a company's own "gold buyback policy" or "60% buyback after three years" is taken out | B-416 (a), (b) |
| R2 | low, by design | `_judge` | A sentence with the company's own profit and a peer's buyback goes whole | B-416 (c) |
| R3 | low, older | `question_researcher.py::_search_question` | The searches behind a stock's dossier are not checked, and every analysis reads the dossier. Production, read only: 0 of 56 dossiers name a buyback | B-416 (d) |

None of the three stands in production's rows. They are accepted because the mark now claims nothing, so a wrong removal costs one sentence.

### The card

| Done when | Verdict |
|---|---|
| Each fact checked against the company's filing | met (the receipt's table; NITINSPIN's is wording, both its facts are right) |
| For a wrong one, how it passed and whether it changed the buy | met: two causes in our code, two in the news. No sign that it did; the receipt says what the replay cannot show |
| A wrong figure that can pass again gets a failing test, then a fix | met for growth, margin, another company's buyback and an impossible amount. An undated old article still passes: B-414 |

**Left for production:** `FIX-098-W1`, after Saturday's discovery run on a deploy that carries this.

## First review: changes requested on `7a80a019`

Story: [FIX-098](../stories/FIX-098.md) · implementation receipt: [FIX-098](FIX-098-implementation.md) · lane: decision path (the text every analysis
scores). **Fresh session:** autopilot `1231-0934-p4`, Opus 5.6, 31 Dec 2026; it built none of the story.
**Verdict: changes requested on `7a80a019`.** The buyback filter also deletes the company's own news and tells the analyst it is another company's (F1).

### Input

`story/FIX-098` at `7a80a019` against its merge base `fe4325fc`; `git diff fe4325fc 7a80a019 | sha256sum` = `a7cf64cbaf0422d6…`.
Outside planning records main has not moved since. The code, test and document changes were read (the generated map files were not), with the
functions around them and every reader of the changed fields.

### F1 — high, confirmed: the filter takes out the company's own facts

**How it was checked.** Production's search records (`search_shadow.jsonl`, read only, 20 Nov to 30 Dec: 1,708 searches, 200 stocks) hold 57 rows
that name a buyback, of 18 companies. Each company's NSE lists were read with the branch's `_buyback_filed`; the branch's `check_buybacks` then ran
on each line with its own day. NSE's lists are today's; the companies below have no buyback filing in the 12 months before their line.

Seven different sentences were removed where an analyst reads: company news, or a second-search page with a sure date. Four hold the company's own facts:

| Stock, day | Taken out as "[left out: not this company's]" | Why |
|---|---|---|
| EMCURE, 8 Dec (second search) | the headline "Emcure confident of 20% FY27 growth as domestic business and global pipeline gain traction" and its link | the page's text begins with SIS Limited's buyback, and nothing ends the title before it |
| GULFOILLUB, 21 Dec (second search) | the headline "Gulf Oil to invest ₹55 crore in expansion as plants run near full capacity" and its link | the same text on that site's page |
| METROPOLIS, 19 Dec (company news) | "Metropolis Healthcare's Ameera Shah pledged all her company shares to secure a Rs 600 crore loan at 20% interest and buy back Warburg Pincus' stake" | "buy back" as a verb is no share buyback |
| SHARDAMOTR, 12 Dec (company news) | "Sharda Motor Industries' (NSEI:SHARDAMOTR) dividend yield is 1.74%" | the title "Dividends and Buybacks" is joined to it |

The other three: DALMIASUG (right, the card's case), PARAS (a picture's caption, harmless), ALIVUS (F2). VRLLOG's impossible amount goes and the rest
of its line stays: right.

**Why it is high.** The card asks that a wrong figure cannot pass again. In these 40 days the filter stops one false buyback and tells the analyst four
times that the company's own growth, spending, pledge or dividend is not its own. No score was run with these lines, so whether a buy would move is not
known. Whether the two second-search pages were in the half of dives that reads them was not checked.

**Reproduce:** `check_buybacks("• [Date: 2026-12-08] Emcure confident of 20% FY27 growth - CNBC TV18 (https://x): SIS Limited will also consider a share
buyback", "EMCURE", {"buyback": {"filings_read": 237, "newest": None}})`. Expected: the headline stays. Observed: only the note is left.

**What the rework must show** (the way is the builder's choice):

- The title is judged apart from the text. The finished line does not say where a title ends, so the check needs the title from the rows, or a sure mark.
- "Buy back" with an object that is not the company's own shares is not a buyback.
- The words left in place claim nothing that was not checked, and still give no reason to score.
- Tests on the four real lines above, seen failing first, beside the DALMIASUG and VRLLOG tests, which must still pass.

### F2 — low, confirmed: a month's short form ends a sentence

ALIVUS, 28 Dec: "Buyback opens Dec. 1 and closes Dec. 7." leaves "[left out: not this company's] 1 and closes Dec. 7.". Fix it with F1.

### Leads, by reading only

- A sentence after the removed one that does not say "buyback" ("The offer price is an 18% premium") stays, and still tells of the other company's offer.
- Only lines that start with a bullet are checked. A company-news snippet with a line break inside would pass; none of the 10 rows had one.

### What else was covered

- **Growth and the profit line** (`fundamentals.py`): read whole, no fault found. No other code reads the renamed or emptied fields; `get_peer_margins`
  has no caller. Not checked with figures of the reviewer's own.
- **NSE's list** (`_buyback_filed`): of the 18 companies it dates a buyback within 12 months for five (VRLLOG, WELSPUNLIV, PVRINOX, AUROPHARMA and PHOENIXLTD,
  whose filing is a subsidiary's buyback), an older one for four, and none for nine.
- **The suite** on `7a80a019`: 13,049 and 59 passed (read from `autopilot.sh suite result`; not run by this review).
- **Not done:** the story's tests, `proof` and the guards were not run here, and no fault was planted in the code. F1 decides the verdict without them.

The next review is a new session's: it reads the whole diff again and uses this file only as leads.

Raw data and scripts (git-ignored): `analysis_data/fix098-review/`: `r2.py` (production's rows), `read_filings.py` (NSE's lists), `replay.py` (the replay).
The last two import the branch from a worktree at `/home/coder/work/fix098r/StockAgent`: make it again with `git worktree add --detach`.
