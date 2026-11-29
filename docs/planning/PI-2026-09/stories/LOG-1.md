# LOG-1 — Keep every log a redeploy erases

Priority: **P1** · Scope: **owner request** of 2026-11-29 ("lets also ap [keep] these logs which gets
erased in redeploy because we need proof on our journey ... lets make sure we are not deleting
any logs or data") · Estimate: **3 points** · Lane: **light** (operations logging; no buy, sell,
size or grade; production read-only at the owner's standing word, CLAUDE.md section 9)

Status lives in [STATE.json](../STATE.json), not this card. Dependencies: none.

## Why

`configure_logging` (`services/data/stores/log_store.py`) prints INFO and above to the console
and keeps only WARNING and above in `telemetry.db.app_logs`. Lost on every redeploy today:

```
Lost on redeploy
├── console INFO lines ...... e.g. jobs starting, the boot self-checks' "all good" lines
├── web request logs ........ uvicorn's access log and Railway's HTTP log (console only)
└── outputs/llm_log/*.jsonl . the container's own folder (a copy of telemetry.db.llm_calls)
```

Railway still holds older deployments' logs for some days (`railway logs <DEPLOYMENT_ID>
--lines N`, also `--http`), so most past logs can still be saved now.

## What it does

1. **Save what Railway still holds**, read-only: list the deployments, and for each fetch its
   deploy logs and HTTP logs. Measure how far back Railway keeps them. Save them on this box
   under `analysis_data/railway-logs/` (git-ignored: logs can hold account data), gzipped, one
   file per deployment, with a manifest (deployment id, commit, dates, lines, bytes).
2. **Measure before changing:** bytes of console log a day (from step 1), and the volume's size
   and free space (read-only `df` in production).
3. **Keep the console on the volume:** a second handler writes every record at INFO and above,
   uvicorn's access log included, to `data/logs/console/YYYY-MM-DD.log`; the day before is
   gzipped. **Never deleted.** No secret ever written: mask tokens, keys and passwords, with a
   test. Write `outputs/llm_log/` to `data/logs/llm_log/` instead.
4. **Space watch:** the 06:30 watchdog warns the owner when the archive passes a size the
   receipt sets from step 2. It never deletes; what to do then is the owner's call.
5. Check the nightly backup covers the new folder or say why not (size), in the receipt.
6. Update KT (logging), M12.5's curated tree and the map, docs/modules/README.md's pointer.

## Acceptance

- Step 1's archive exists with its manifest; the retention Railway gives is stated.
- Tests: the handler writes, rotates and gzips by IST day, survives two workers, never raises,
  masks secrets; a failing-case test for each. Full guarded suite passes.
- Production watch LOG-1-W1 after the deploy: the day's file grows on the volume, yesterday's is
  gzipped, and `/health` is fine.
- Opus subagent check of the diff.
