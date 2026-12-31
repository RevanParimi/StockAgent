# FIX-098 — fresh-session review

Story: [FIX-098](../stories/FIX-098.md) · implementation receipt: [FIX-098](FIX-098-implementation.md) · lane: decision path (the text every analysis
scores). **Fresh session:** autopilot `1231-0934-p4`, Opus 5.6, 31 Dec 2026; it built none of the story.
**Verdict: changes requested on `7a80a019`.** The buyback filter also deletes the company's own news and tells the analyst it is another company's (F1).

## Input

`story/FIX-098` at `7a80a019` against its merge base `fe4325fc`; `git diff fe4325fc 7a80a019 | sha256sum` = `a7cf64cbaf0422d6…`.
Outside planning records main has not moved since. The code, test and document changes were read (the generated map files were not), with the
functions around them and every reader of the changed fields.

## F1 — high, confirmed: the filter takes out the company's own facts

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

## F2 — low, confirmed: a month's short form ends a sentence

ALIVUS, 28 Dec: "Buyback opens Dec. 1 and closes Dec. 7." leaves "[left out: not this company's] 1 and closes Dec. 7.". Fix it with F1.

## Leads, by reading only

- A sentence after the removed one that does not say "buyback" ("The offer price is an 18% premium") stays, and still tells of the other company's offer.
- Only lines that start with a bullet are checked. A company-news snippet with a line break inside would pass; none of the 10 rows had one.

## What else was covered

- **Growth and the profit line** (`fundamentals.py`): read whole, no fault found. No other code reads the renamed or emptied fields; `get_peer_margins`
  has no caller. Not checked with figures of the reviewer's own.
- **NSE's list** (`_buyback_filed`): of the 18 companies it dates a buyback within 12 months for five (VRLLOG, WELSPUNLIV, PVRINOX, AUROPHARMA and PHOENIXLTD,
  whose filing is a subsidiary's buyback), an older one for four, and none for nine.
- **The suite** on `7a80a019`: 13,049 and 59 passed (read from `autopilot.sh suite result`; not run by this review).
- **Not done:** the story's tests, `proof` and the guards were not run here, and no fault was planted in the code. F1 decides the verdict without them.

The next review is a new session's: it reads the whole diff again and uses this file only as leads.

Raw data and scripts (git-ignored): `analysis_data/fix098-review/`: `r2.py` (production's rows), `read_filings.py` (NSE's lists), `replay.py` (the replay).
The last two import the branch from a worktree at `/home/coder/work/fix098r/StockAgent`: make it again with `git worktree add --detach`.
