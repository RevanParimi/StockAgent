# Module deep dives

One file per module (M1 to M12), for digging deep into what is hard to see from the code or the
map: what each module stores, which logs it writes and where they go, what survives a redeploy,
what it deletes, how it fails and how to check it in production. Started at the owner's word,
29 Nov 2026 ("lets add details of each modules there like this logs etc ... so that we can dig
deep on complex understandings in each module separately"). Cards MOD-1 to MOD-12 write them.

**Logs that survive a redeploy** (LOG-1, 30 Nov 2026): the whole console is on the volume in
`data/logs/console/`, one file per IST day, finished days gzipped, never pruned
(`services/data/stores/console_archive.py`; [KT section 10](../TECHNICAL_DESIGN.md), "Console
archive"). Each module's "Logs it writes" section starts from it: a console line is now
kept, so what is still lost is `print()` output and uvicorn's supervisor lines. Logs Railway
still held on 29 Nov (30 Oct onwards) are saved on the build box, git-ignored, under
`analysis_data/railway-logs/`.

**What deletes logs or data** (LOG-2): [DELETIONS.md](DELETIONS.md) lists every delete, trim and
overwrite, what it removes and where each stands; a new delete fails CI until it is listed with
its reason. Each module's "What it deletes" section is checked against it.

These files are the deep source; the Atlas's chapters (ATLAS-4 to ATLAS-6) draw from them.

## How each file is written

- **Style (owner, 29 Nov 2026):** plain, well-formatted text for explanations: short paragraphs,
  bullets, small tables, bold for the key word. Crisp and simple, no padding. Use an ASCII tree
  only where structure or branching logic is the point (a module's parts, a decision); not
  everything needs a tree.
- Every fact cites its source: `file.py:line` or `file.py::function`, a setting, a job, or KT
  (TECHNICAL_DESIGN.md) section. Production values only from KT section 1, or from a read-only
  production read (CLAUDE.md section 9) named with its date.
- Mark what is measured, what is read from code, and what is inferred.

## The template (every file has these sections, in this order)

```
M<n> <Name>: deep dive
├── 1. In one tree ............ the module and its sub-modules, one line each
├── 2. Data it keeps .......... every file, folder, database and table it writes or reads,
│                               with its path, what one row is, who else reads it, and whether
│                               it is on the volume (survives a redeploy) or not
├── 3. Logs it writes ......... every log: console (which levels), telemetry.db tables,
│                               data/logs/*.jsonl, other files; which survive a redeploy and
│                               which are lost; where to read each one
├── 4. What it deletes ........ every delete, prune, truncate, overwrite or rotation, and why
├── 5. When it runs ........... its jobs and times (KT section 9), and what triggers it
├── 6. Settings ............... its switches: default, production value, what each changes
├── 7. How it fails ........... the known failure modes, what alerts on each, what does not
├── 8. Check it in production . read-only commands that show it is healthy
└── 9. Open questions ......... what is unclear or looks wrong; each becomes a BACKLOG entry
```

## Status

| Module | File | Card |
|---|---|---|
| M1 Platform and runtime | [M1-platform.md](M1-platform.md) (1 Dec 2026) | MOD-1 |
| M2 Data layer | [M2-data.md](M2-data.md) (1 Dec 2026) | MOD-2 |
| M3 Research engine | [M3-research.md](M3-research.md) (1 Dec 2026) | MOD-3 |
| M4 Learning loop | [M4-learning.md](M4-learning.md) (1 Dec 2026) | MOD-4 |
| M5 Portfolio | [M5-portfolio.md](M5-portfolio.md) (2 Dec 2026) | MOD-5 |
| M6 Discovery | [M6-discovery.md](M6-discovery.md) (2 Dec 2026) | MOD-6 |
| M7 Company events | [M7-events.md](M7-events.md) (2 Dec 2026) | MOD-7 |
| M8 IPO | [M8-ipo.md](M8-ipo.md) (2 Dec 2026) | MOD-8 |
| M9 Delivery | [M9-delivery.md](M9-delivery.md) (2 Dec 2026) | MOD-9 |
| M10 Interface | [M10-interface.md](M10-interface.md) (2 Dec 2026) | MOD-10 |
| M11 Measurement | [M11-measurement.md](M11-measurement.md) (3 Dec 2026) | MOD-11 |
| M12 Operations | [M12-operations.md](M12-operations.md) (3 Dec 2026) | MOD-12 |
