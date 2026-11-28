"""tests/unit/test_job_outcomes.py — the last-run view (AUD-090d) as SA-036's
record_job_run keeps it: one entry per job id, the run's fields at the top and
the job's own fields under `detail`."""
import services.data.stores.job_outcomes as jo


def _record(job_id, status="ok", **kw):
    return jo.record_job_run(job_id, status=status, started_at="2026-11-30T11:00:00+00:00",
                             **kw)


def test_record_and_load_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(jo, "_OUTCOMES_PATH", tmp_path / "outcomes.json")
    _record("rl_daily_review", status="partial", expected={"reviews": 16},
            produced={"reviews": 13}, note="missing: failed timeout: TCS",
            detail={"stragglers": ["TCS"], "pipeline_ok": True})
    entry = jo.load_job_outcomes()["rl_daily_review"]
    assert (entry["status"], entry["expected"], entry["produced"]) == (
        "partial", {"reviews": 16}, {"reviews": 13})
    assert entry["detail"]["stragglers"] == ["TCS"]
    assert entry["started_at"] == "2026-11-30T11:00:00+00:00"
    assert entry["finished_at"]           # stamped


def test_record_overwrites_same_job_keeps_others(tmp_path, monkeypatch):
    monkeypatch.setattr(jo, "_OUTCOMES_PATH", tmp_path / "outcomes.json")
    _record("rl_daily_review", produced={"reviews": 1})
    _record("weekly_review", produced={"reviews": 2})
    _record("rl_daily_review", produced={"reviews": 3})
    data = jo.load_job_outcomes()
    assert data["rl_daily_review"]["produced"] == {"reviews": 3}
    assert data["weekly_review"]["produced"] == {"reviews": 2}


def test_load_missing_or_corrupt_is_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(jo, "_OUTCOMES_PATH", tmp_path / "outcomes.json")
    assert jo.load_job_outcomes() == {}
    (tmp_path / "outcomes.json").write_text("{torn", encoding="utf-8")
    assert jo.load_job_outcomes() == {}
    (tmp_path / "outcomes.json").write_text("[1, 2]", encoding="utf-8")
    assert jo.load_job_outcomes() == {}


def test_record_never_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(jo, "_OUTCOMES_PATH", tmp_path)   # a DIRECTORY — write fails
    _record("rl_daily_review", produced={"reviews": 1})   # must not raise


def test_scheduler_status_includes_last_runs(monkeypatch):
    import asyncio
    import services.api.routes.scheduler_api as sched_api
    monkeypatch.setattr(sched_api, "_resolve_tickers", lambda t: [])
    monkeypatch.setattr(
        "services.data.stores.job_outcomes.load_job_outcomes",
        lambda: {"rl_daily_review": {"status": "ok", "produced": {"reviews": 16}}},
    )
    # M0.1: scheduler_status takes the resolved owner (require_owner dep)
    out = asyncio.run(sched_api.scheduler_status(
        _owner={"user_id": "primary", "role": "owner"}))
    assert out["last_runs"]["rl_daily_review"]["produced"] == {"reviews": 16}
