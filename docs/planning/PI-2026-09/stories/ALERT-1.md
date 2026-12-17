# ALERT-1 — The same alerts stop coming back

Priority: **P1** · Scope: **planned**, after PORT-UI-4 · Estimate: **3 points** (provisional) · Lane: **light**.

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 14 Dec 2026. The evening triage reads every day, weekends
too, and each alert from 8 to 13 Dec has a task, a backlog row or "noise". Two come back daily because their rows (B-193, B-194) wait in BACKLOG
and are in no queue. This card promotes them (and B-193, B-194 stay as the rows it closes).

## What to build

1. The triage marks what it handled in the app (`POST /ops/errors`).
2. A standing breach is sent when it starts, changes or ends, not every night.
3. `weight_adapter` logs ordinary learning steps at INFO, not WARNING (most of 14 Dec's "12 new kinds of warning").
4. Decide the level of `data_health ... degraded` (seen 14 Dec for six small and mid stocks).
5. With the code review's item 7: log text that reaches a phase is fenced as quoted data, not prose.

The hit rate alert itself (36.3% against a floor of 45%, n=691) is not an alert bug: it is the picks' result, and PORT-UI-3 and PORT-UI-4 show it.

## Done when

Tests for each change (a repeated standing breach sends once; a returned one sends again; learning steps log at INFO; the fence); the suite and
guards pass; two nights of the evening triage after the deploy show no repeat of B-193 or B-194.

## Seen again 15 Dec (evening triage, autopilot 1215-1831-p1)

The error-backlog notice (B-194) and two "new kinds of warning" alerts came again. Add to the work above:

6. `feedback_agent` "Dropping malformed miss factor" lines are a normal drop of a bad model answer: INFO, counted, with the drop rate in the weekly report (seen 15 Dec, ~5 in 90 minutes).
7. The 06:30 status ping (`core/ops/witness.py`, `ops.witness.status_green`) first warned on 15 Dec 06:30 IST. Inferred, not read (Railway keeps ~90 minutes of lines): the check `ops_status_green` does not exist at Healthchecks.io until SA-041's rollout, so the ping is answered with an error. It goes away with the rollout (`SA-041-W1`); until then it is one warning a day, expected. Read it again after the rollout; if it stays, fix the witness's wording or level.
8. `thesis_reviewer` warnings (from 15 Dec 16:32 IST) belong to B-133 (cut answers), not to this card.

## Seen again 16 Dec (evening triage, autopilot 1216-1831-p1)

Nothing new to build; counts for the items above, from production's stored warnings (15 Dec 18:30 to 16 Dec 18:30 IST, 140 rows).

- Item 2: the hit-rate breach was sent again (35.2%, n=727).
- Items 1 and 3: the error-backlog notice (13 issues, `weight_adapter` on top; 18 `weight_adapter` rows).
- Item 6: 57 "Dropping malformed miss factor" rows in one daily review, the largest kind (15 Dec's "~5" was a 90-minute window).
- Item 4: 7 `data_health ... degraded` rows. Decide the same way for a single NSE `ReadTimeout`: one each from `nse_announcements` (falls back to Serper) and `close_verifier` at 16:59 IST raised "new kinds of warning" by themselves.
- Item 7: the 06:30 ping still got a non-success answer on 16 Dec (SA-041's rollout is not done).

## Seen again 17 Dec (evening triage, worked by autopilot 1217-1733-p9)

Nothing new to build: the error-backlog notice again (8 issues; top: the 06:30 status ping, item 7, and `data_health`, item 4). The same day's bid-ladder alert is B-300.
