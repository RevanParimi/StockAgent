# YARD-1 — Judge skill against a size-matched index, beside the NIFTY 50

Priority: **P1** · Scope: **owner decision** of 2026-12-01 ("act on ATTR-1") · Estimate: **2 points** · Lane: **decision path** (it changes how ideas and the book are graded; Opus, fresh-session review)

Status lives in [STATE.json](../STATE.json), not this card. Dependencies: none. Evidence: [ATTR-1](../evidence/ATTR-1.md) and [its review](../evidence/ATTR-1-review.md) (F1: funds excluded; F3: one stock carries the dive's mean).

## Why

About 77% of the stocks the screen can pick are small or micro. Against the NIFTY 50 alone, skill
and the size cycle are mixed: from 29 Aug the universe trailed the NIFTY 50 by 7.7 points at 30
sessions, 7.1 of them from size (ATTR-1, R5).

## What it does

1. Reuse ATTR-1's construction: each idea and holding is compared with the index of its size bucket
   (NIFTY 100, MIDCAP 150, SMALLCAP 250, MICROCAP 250), companies only (no funds).
2. The auditor's grades (10, 30, 60 sessions) and the weekly scorecard show both: against the
   NIFTY 50 (the owner's bar) and against the size-matched index (skill).
3. No buy, sell or size reads it.

## Acceptance

Tests on made-up markets; the scorecard shows both lines; FLOOR-2 can read the size-matched figure.
