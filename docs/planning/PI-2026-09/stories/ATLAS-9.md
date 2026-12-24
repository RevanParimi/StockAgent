# ATLAS-9 — Retire the 3D map once the owner has seen the Atlas

Priority: **P2** · Scope: **owner decision** of 2026-11-29 (section 11, question 4: "retire it
once the Atlas is accepted") · Estimate: **2 points** · Lane: **light**

Status lives in [STATE.json](../STATE.json), not this card. Dependencies: **ATLAS-7, ATLAS-8**.
**Starts at the owner's word** after they have seen the finished Atlas ("retire the 3D map");
until then it waits and other cards proceed.

## What it does

1. Remove the 3D viewer (`tools/architecture_map/viewer/`, `docs/architecture-map/index.html`,
   its browser tests and npm dependencies such as three.js) and make `atlas.html` the map's
   entry page. Keep the generator, model.json, TREES.md and `check.py`.
2. Update AGENTS.md's map rule, NEW-DEVICE.md ("Working from another device"), DESIGN.md (drop the 3D
   rules), the map's README and CI's browser steps.

## Acceptance

- The full guarded suite and CI pass; no reference to the 3D viewer is left (a grep in the
  receipt). The suite's run time and the page size before and after are stated.
