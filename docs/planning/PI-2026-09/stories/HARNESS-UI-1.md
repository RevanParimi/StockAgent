# HARNESS-UI-1 — The harness's Tonight page, with real data

Priority: **P2** · Scope: **planned** · Estimate: **5 points** (four slices, one phase or more each) · Lane: **light**
(the harness's own page: no buy, sell, size, grade, ledger or product access change).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 10 Dec 2026: "build the harness UI's
Tonight page with real data, in the locked design".

**Order (the inbox line):** after any P0, due production check or waiting fresh review, then before the other todo cards.

**The brief is on the code-server only:** `/home/coder/project/harness-ui/TONIGHT-BRIEF.md`, with the locked design beside it
(`DESIGN.md`, `4-glass.html`, `src/`). Read it whole before building. The code goes into the autopilot's own repository
(`autopilot/ui/`), which is public: code and invented demo data only, never a row, a question, a summary or a screenshot from
the harness log. Only Tonight and its session detail are approved; the other pages wait for the owner's word.

## Slices, each usable when it ends

1. The night's data as JSON, read-only from the harness log, with tests on a small invented database and the rules written down.
2. The page on real data.
3. Filters, hours, search, earlier nights, session detail.
4. Phone, empty and running nights, speed; a fresh design review (`DESIGN-REVIEWER.md`) and its fixes; then the mock-up's port.

## Done when

The numbers of three real nights match SQL, the tests pass, the fresh reviewer says "accept", and the owner's link shows last
night. This repository changes only in its records.
