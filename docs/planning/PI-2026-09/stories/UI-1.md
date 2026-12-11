# UI-1 — One script that screenshots every main screen, with design, speed and accessibility checks

Priority: **P2** · Scope: **planned** · Estimate: **5 points** (provisional) · Lane: **light** (the
autopilot's tooling; no buy, sell, size, grade, ledger or access change).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner, 9 Dec 2026 (code-server
CLAUDE.md section 9, bullet UI-1); filed from the owner's inbox on 11 Dec 2026.

**When:** after the planned work.

## What to build

- One script that screenshots every main screen at phone and PC size on demo data
  (`autopilot/tools/ui_shots_seed.js` is the seed). Every UI story runs it, and the reviewer reads the
  images against the UI checklist.
- The owner: "Yes, add web-design-guidelines, Lighthouse and axe-core to UI-1":
  web-design-guidelines (vercel-labs/agent-skills) as a pinned copy, no download per run; Lighthouse and
  axe-core on the installed Chromium, with scores before and after.
- Read each licence, and what each tool sends where, before adding it.
- It also opens the live app after each deploy as an installed phone would (FIX-062).

## Done when

One command leaves the screenshots and the scores in a folder, a test shows it fails loudly when a
screen does not render, and the receipt records each licence and what each tool sends.
