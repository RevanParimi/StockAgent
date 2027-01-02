"""DATA-3: a run log's closed months go to the bucket, 90 days stay close by,
and one reader sees both. In doubt nothing is removed."""
from __future__ import annotations

import base64
import json
import re
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

from core.config import settings
from core.ops import metrics_bridge
from core.ops.watchdog import checks
from core.portfolio import provenance
from scripts.ops import run_cost
from services.data import offsite
from services.data.stores import history, log_store, metrics_cards, metrics_store
from services.data.stores.store_classes import CLASSES, STORES, TABLES, class_of, unclassed

ROOT = Path(__file__).resolve().parents[3]
IST = timezone(timedelta(hours=5, minutes=30))
LOGS = Path("data/logs")
START = date(2026, 11, 20)
LIVE = LOGS / "search_shadow.jsonl"


@pytest.fixture(autouse=True)
def bucket(tmp_path, monkeypatch):
    """A folder outside data/ as the bucket."""
    monkeypatch.delenv("LOGS_DIR", raising=False)
    folder = tmp_path / "offsite"
    for name, value in {"BACKUP_OFFSITE_TARGET": "dir", "BACKUP_OFFSITE_DIR": str(folder),
                        "BACKUP_ENCRYPTION_KEY": base64.b64encode(b"k" * 32).decode(),
                        "HISTORY_ENABLED": True, "HISTORY_VOLUME_DAYS": 90}.items():
        monkeypatch.setattr(settings, name, value, raising=False)
    return folder / "history"


def at(day: date, hour: int = 12) -> str:
    return datetime(day.year, day.month, day.day, hour, tzinfo=IST).astimezone(timezone.utc).isoformat()


def write(path: Path, *lines) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "ab") as stream:
        for line in lines:
            stream.write(line if isinstance(line, bytes) else json.dumps(line).encode() + b"\n")


def searches(start: date, days: int, path: Path = LIVE) -> None:
    write(path, *({"time": at(start + timedelta(days=n)), "ticker": "MARUTI", "n": n, "what": "रु 1,200"}
                  for n in range(days)))


def night(day: date, *, confirmed: bool = True) -> dict:
    """23:40 IST of `day`, after the backup."""
    return history.run(datetime(day.year, day.month, day.day, 23, 40, tzinfo=IST), backup_confirmed=confirmed)


def morning(day: date) -> dict:
    return metrics_bridge.run_bridge(datetime(day.year, day.month, day.day, 6, 30, tzinfo=IST))


def rows(name: str = "search_shadow", start: date = date(2026, 1, 1), end: date = date(2027, 12, 31)) -> list:
    return list(history.history(name, start, end))


def files(folder: Path = LOGS) -> dict[str, bytes]:
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def archived(month_days: int = 41) -> dict[str, bytes]:
    """search_shadow.2026-12.jsonl (20 Nov to 30 Dec) on the volume and in the
    bucket, each of its days counted, and January's rows in the live file."""
    searches(START, month_days)
    night(date(2027, 1, 2))                         # rolls
    searches(date(2027, 1, 3), 3)
    done = night(date(2027, 1, 3))                  # archives
    assert done["archived"] == ["stockagent-history-search_shadow-2026-12.parquet"] and not done["faults"]
    morning(date(2027, 1, 6))
    return files()


LATER = date(2027, 4, 20)       # more than 90 days after the last row of the month


# -- a month's way from the volume to the bucket ------------------------------------------------

def test_every_reader_sees_the_same_before_and_after_a_month_has_left(bucket):
    searches(START, 41)
    searches(date(2027, 1, 1), 5)
    morning(date(2027, 1, 6))
    lines = LIVE.read_bytes()
    before = rows(), metrics_store.query("search_shadow", 60, today=date(2027, 1, 6))

    assert night(date(2027, 1, 6))["rolled"] == ["search_shadow.jsonl"]
    assert files() == {"search_shadow.2026-12.jsonl": lines}
    assert rows() == before[0]
    night(date(2027, 1, 7))
    assert files() == {"search_shadow.2026-12.jsonl": lines}        # 90 days stay close by
    done = night(LATER)

    assert done["left"] == ["stockagent-history-search_shadow-2026-12.parquet"]
    assert done["freed_bytes"] == len(lines) and not done["faults"] and not done["waiting"]
    assert files() == {}
    assert rows() == before[0]
    assert metrics_store.query("search_shadow", 60, today=date(2027, 1, 6)) == before[1]
    assert sorted(p.name for p in bucket.iterdir()) == [
        "stockagent-history-search_shadow-2026-12.parquet.enc",
        "stockagent-history-search_shadow-2026-12.parquet.json.enc"]


def test_every_line_comes_back_byte_for_byte_whatever_its_shape():
    odd = [b"{ torn\n", b"\n", b'{"no": "time"}\n', b"\xff\xfe not text\n", b'{"time": "soon"}\n', b"[1, 2]\n",
           b'{"time":  "2026-12-05T10:00:00+00:00",  "spaced": 1.50}\r\n']
    searches(START, 3)
    write(LIVE, *odd)
    write(LIVE, b'{"time": "2026-12-30T10:00:00+00:00", "ends": "without a newline"}')
    lines = LIVE.read_bytes()
    for day in (date(2027, 1, 2), date(2027, 1, 3)):
        night(day)
    LIVE.with_name("search_shadow.2026-12.jsonl").unlink()
    entry = history._index(Path("data"))[0]
    store, key = history._bucket(Path("data"))
    plain = history._fetch(store, key, entry, Path("."))
    assert b"".join(line for _, line in history._lines_in(plain)) == lines
    assert len(rows()) == 5


def test_a_row_written_while_the_file_is_renamed_is_kept():
    searches(START, 41)
    with open(LIVE, "ab") as writer:                            # open since before the roll
        night(date(2027, 1, 2))
        writer.write(json.dumps({"time": at(date(2027, 1, 2), 23), "n": "late"}).encode() + b"\n")
    searches(date(2027, 1, 3), 1)
    night(date(2027, 1, 3))
    morning(date(2027, 1, 6))
    night(LATER)
    assert not (LOGS / "search_shadow.2026-12.jsonl").exists()
    assert [row["n"] for _, row in rows()][-2:] == ["late", 0]
    assert len(rows()) == 43


def test_a_second_run_in_a_night_changes_nothing(bucket):
    archived()
    held, kept = files(), files(bucket)
    again = night(date(2027, 1, 3))
    assert not again["archived"] and not again["rolled"] and not again["left"] and not again["faults"]
    assert files() == held and files(bucket) == kept


def test_a_file_with_only_this_months_rows_is_not_rolled():
    searches(date(2027, 1, 1), 5)
    assert night(date(2027, 1, 6))["rolled"] == []
    assert list(files()) == ["search_shadow.jsonl"]


def test_a_late_row_never_closes_a_month_over_the_file_that_holds_it(monkeypatch):
    """The first row after the roll is dated last month, and the bucket is silent: a second
    rename would write over the month's only other copy."""
    searches(START, 41)
    night(date(2027, 1, 2))
    held = files()
    searches(date(2026, 12, 31), 1)
    with monkeypatch.context() as quiet:
        quiet.setattr(offsite.DirStore, "put", lambda *a: (_ for _ in ()).throw(offsite.OffsiteError("no answer")))
        assert night(date(2027, 1, 3))["rolled"] == []
    assert files() == {**held, "search_shadow.jsonl": LIVE.read_bytes()}
    assert len(rows()) == 42


def test_a_late_row_never_takes_the_name_of_a_month_in_the_bucket(monkeypatch):
    """A file of that name on the volume would hide the bucket's rows from the reader."""
    archived()
    LIVE.unlink()
    monkeypatch.setattr(settings, "HISTORY_VOLUME_DAYS", 30)
    assert night(date(2027, 1, 30))["left"] and files() == {}
    searches(date(2026, 12, 31), 1)
    assert night(date(2027, 1, 31))["rolled"] == []
    assert len(rows()) == 42


VERSIONS = Path("data/archive/predictions")


def versions() -> list:
    """Older versions of two stocks' files from December and of one from January."""
    for ticker, month in (("MARUTI", 12), ("TCS", 12), ("INFY", 1)):
        write(VERSIONS / f"x/{ticker}/{ticker}_dossier.dropped.jsonl",
              {"archived_at": at(date(2026 if month == 12 else 2027, month, 2)), "what": ticker})
    return rows("prediction_versions")


def test_the_older_versions_of_a_stocks_files_move_with_their_folders():
    before = versions()
    night(date(2027, 1, 4))
    done = night(date(2027, 1, 5))
    assert done["archived"] == ["stockagent-history-prediction_versions-2026-12.parquet"]
    assert night(date(2027, 2, 1))["rolled"] == ["x/INFY/INFY_dossier.dropped.jsonl"]
    assert night(date(2027, 3, 20))["left"] == done["archived"]
    assert [p.name for p in VERSIONS.rglob("*.jsonl")] == ["INFY_dossier.dropped.2027-01.jsonl"]
    assert sorted(rows("prediction_versions"), key=str) == sorted(before, key=str)
    assert {name for name, _ in before} == {f"x/{t}/{t}_dossier.dropped.jsonl" for t in ("MARUTI", "TCS", "INFY")}


# -- in doubt nothing is removed ------------------------------------------------------------------

def _cut(path: Path) -> None:
    path.write_bytes(path.read_bytes()[:-20])


def _flip(path: Path) -> None:
    body = bytearray(path.read_bytes())
    body[len(body) // 2] ^= 1
    path.write_bytes(bytes(body))


@pytest.mark.parametrize("harm", [_cut, _flip, Path.unlink])
def test_a_copy_cut_short_changed_or_gone_removes_nothing(bucket, harm):
    held = archived()
    harm(bucket / "stockagent-history-search_shadow-2026-12.parquet.enc")
    done = night(LATER)
    assert done["left"] == [] and "stockagent-history-search_shadow-2026-12.parquet" in done["faults"]
    assert files()["search_shadow.2026-12.jsonl"] == held["search_shadow.2026-12.jsonl"]


def test_a_bucket_that_holds_other_rows_removes_nothing(bucket, tmp_path):
    """The object is whole and opens with the key, but a row in it differs."""
    held = archived()
    index = next(Path("data/archive/history").glob("stockagent-history-*.json"))
    entry = json.loads(index.read_text())
    other = tmp_path / "other.jsonl"
    other.write_bytes(held["search_shadow.2026-12.jsonl"].replace(b'"n": 7,', b'"n": 8,'))
    plain = tmp_path / entry["object"]
    history._write_parquet(history.store("search_shadow"), {"search_shadow.2026-12.jsonl": other}, plain)
    entry["encrypted"] = offsite.encrypt_file(plain, bucket / (entry["object"] + ".enc"), b"k" * 32)
    index.write_text(json.dumps(entry))
    done = night(LATER)
    assert done["left"] == [] and "not the volume's" in done["faults"][entry["object"]]
    assert files()["search_shadow.2026-12.jsonl"] == held["search_shadow.2026-12.jsonl"]


@pytest.mark.parametrize("method", ["put", "get", "head"])
def test_a_silent_bucket_archives_nothing_and_is_tried_again(monkeypatch, method):
    def silent(*args, **kwargs):
        raise offsite.OffsiteError("no answer")

    searches(START, 41)
    night(date(2027, 1, 2))
    held = files()
    with monkeypatch.context() as quiet:
        quiet.setattr(offsite.DirStore, method, silent)
        done = night(date(2027, 1, 3))
        assert done["archived"] == [] and "search_shadow: archive" in done["faults"]
        assert not list(Path("data/archive/history").glob("stockagent-history-*"))
        assert night(LATER)["left"] == []
    assert files() == held
    assert len(night(LATER)["archived"]) == 1


def test_a_copy_that_arrives_short_is_not_indexed(monkeypatch):
    searches(START, 41)
    night(date(2027, 1, 2))
    real = offsite.DirStore.get
    monkeypatch.setattr(offsite.DirStore, "get", lambda self, name, dst: (real(self, name, dst), _cut(dst)))
    done = night(date(2027, 1, 3))
    assert done["archived"] == [] and "cut short" in done["faults"]["search_shadow: archive"]
    assert history._index(Path("data")) == []


def test_nothing_leaves_without_tonights_backup():
    held = archived()
    done = night(LATER, confirmed=False)
    assert done["left"] == [] and "backup" in done["waiting"]["stockagent-history-search_shadow-2026-12.parquet"]
    assert files().items() >= {"search_shadow.2026-12.jsonl": held["search_shadow.2026-12.jsonl"]}.items()


def test_nothing_leaves_while_one_of_its_days_is_not_counted():
    searches(START, 41)
    night(date(2027, 1, 2))
    night(date(2027, 1, 3))
    done = night(LATER)
    name = "stockagent-history-search_shadow-2026-12.parquet"
    assert done["left"] == [] and "2026-11-20 is not counted" in done["waiting"][name]
    morning(LATER)
    assert night(LATER)["left"] == [name]


def test_a_month_changed_after_it_was_archived_stays():
    archived()
    write(LOGS / "search_shadow.2026-12.jsonl", {"time": at(date(2026, 12, 30)), "n": "added"})
    done = night(LATER)
    assert done["left"] == [] and "changed after" in done["faults"]["stockagent-history-search_shadow-2026-12.parquet"]
    assert rows()[41][1]["n"] == "added"


def test_a_crash_between_the_index_and_the_removal_is_finished_the_next_night(monkeypatch):
    """Killed after the first of the month's two files is gone."""
    before = versions()
    night(date(2027, 1, 4))
    name = night(date(2027, 1, 5))["archived"]
    real = Path.unlink

    def unlink(path, missing_ok=False):
        if path.name.startswith("TCS_dossier") and path.is_relative_to(VERSIONS):
            raise OSError("killed")
        real(path, missing_ok=missing_ok)

    with monkeypatch.context() as crash:
        crash.setattr(Path, "unlink", unlink)
        assert night(date(2027, 3, 20))["left"] == []
    assert [p.name for p in VERSIONS.rglob("*.2026-12.jsonl")] == ["TCS_dossier.dropped.2026-12.jsonl"]
    assert sorted(rows("prediction_versions"), key=str) == sorted(before, key=str)
    assert night(date(2027, 3, 21))["left"] == name
    assert not list(VERSIONS.rglob("*.2026-12.jsonl"))
    assert sorted(rows("prediction_versions"), key=str) == sorted(before, key=str)


def test_an_index_that_cannot_be_read_stops_the_night_and_the_reader():
    held = archived()
    next(Path("data/archive/history").glob("stockagent-history-*.json")).write_text("{ torn")
    done = night(LATER)
    assert not done["left"] and not done["rolled"] and not done["archived"] and "index" in done["faults"]
    assert files() == held
    with pytest.raises(history.HistoryError, match="cannot be read"):
        rows()


def test_an_object_in_the_bucket_is_never_written_over(bucket):
    """A volume restored from an older backup has an older index."""
    archived()
    held = files(bucket)
    for path in Path("data/archive/history").glob("stockagent-history-*"):
        path.unlink()
    assert night(date(2027, 1, 4))["archived"] == ["stockagent-history-search_shadow-2026-12-2.parquet"]
    assert files(bucket).items() >= held.items()


def test_a_row_that_names_an_account_is_refused(bucket):
    searches(START, 3)
    write(LIVE, {"time": at(date(2026, 12, 1)), "user_id": "u1"})
    night(date(2027, 1, 2))
    done = night(date(2027, 1, 3))
    assert done["archived"] == [] and "user_id" in done["faults"]["search_shadow: archive"]
    assert files(bucket) == {} if bucket.exists() else True
    assert (LOGS / "search_shadow.2026-12.jsonl").exists()


def test_one_stores_fault_does_not_stop_the_others():
    searches(START, 3)
    write(LIVE, {"time": at(date(2026, 12, 1)), "email": "x@y.z"})
    write(LOGS / "agent_calls.jsonl", {"ts": at(date(2026, 12, 1)), "phase": "agent"})
    night(date(2027, 1, 2))
    done = night(date(2027, 1, 3))
    assert done["archived"] == ["stockagent-history-agent_calls-2026-12.parquet"]
    assert list(done["faults"]) == ["search_shadow: archive"]


def test_the_switch_off_moves_nothing_and_what_left_stays_readable(monkeypatch):
    archived()
    night(LATER)
    before = rows()
    searches(date(2027, 4, 21), 2)
    monkeypatch.setattr(settings, "HISTORY_ENABLED", False)
    held = files()
    done = night(date(2027, 9, 9))
    assert done["state"] == "off" and files() == held
    assert rows()[:len(before)] == before


def test_no_bucket_moves_nothing_and_a_month_in_the_bucket_is_never_left_out_unsaid(monkeypatch):
    archived()
    night(LATER)
    monkeypatch.setattr(settings, "BACKUP_OFFSITE_TARGET", "")
    held = files()
    assert night(date(2027, 9, 9))["state"] == "no bucket" and files() == held
    with pytest.raises(history.HistoryError, match="no bucket is set"):
        rows()
    assert len(rows(start=date(2027, 2, 1))) == 0             # days that are all on the volume need none


def test_a_silent_bucket_stops_the_reader_before_its_first_row(monkeypatch):
    archived()
    night(LATER)
    monkeypatch.setattr(offsite.DirStore, "get",
                        lambda *a: (_ for _ in ()).throw(offsite.OffsiteError("no answer")))
    with pytest.raises(offsite.OffsiteError):
        next(iter(history.history("search_shadow", date(2026, 1, 1), date(2027, 12, 31))))


def test_a_month_closed_while_it_is_read_is_never_left_out_unsaid(monkeypatch):
    """The night renames the live file while the reader waits for the bucket."""
    archived()
    night(LATER)
    searches(date(2027, 4, 21), 3)
    whole = rows()
    real = offsite.DirStore.get

    def slow(self, name, dst):
        real(self, name, dst)
        history.roll(today=date(2027, 5, 1))

    with monkeypatch.context() as meanwhile:
        meanwhile.setattr(offsite.DirStore, "get", slow)
        with pytest.raises(history.HistoryError, match="closed while it was read"):
            rows()
    assert rows() == whole


@pytest.mark.parametrize("asked, held", [(0, 30), (45, 45)])
def test_a_slip_in_the_setting_still_keeps_30_days(monkeypatch, asked, held):
    archived()
    monkeypatch.setattr(settings, "HISTORY_VOLUME_DAYS", asked)
    last = date(2026, 12, 30)
    assert night(last + timedelta(days=held))["left"] == []
    assert len(night(last + timedelta(days=held + 1))["left"]) == 1


# -- the daily figures read a log's months as one file ------------------------------------------------

def test_the_figures_go_on_over_a_roll_and_an_undated_row_is_doubted_as_in_one_file():
    day = date(2027, 1, 2)
    searches(START, 41)
    write(LIVE, b"{ torn\n")
    morning(day)
    whole = metrics_store.days_of("search_shadow")
    night(day)
    assert not LIVE.exists()
    metrics_store.db_path().unlink()
    morning(day)                                                # the live file is not there yet
    assert metrics_store.days_of("search_shadow") == whole
    searches(date(2027, 1, 3), 1)
    read = list(metrics_cards._run_log("search_shadow.jsonl")(None))
    assert read.count(metrics_cards.NEXT_FILE) == 1 and read[-1] is metrics_cards.NEXT_FILE
    assert read[41] is None and len(read) == 44
    LIVE.unlink()
    (LOGS / "search_shadow.2026-12.jsonl").unlink()
    with pytest.raises(metrics_cards.Missing):
        list(metrics_cards._run_log("search_shadow.jsonl")(None))


def test_a_log_whose_months_have_all_left_is_quiet_not_missing():
    """A log with no new row: its file was there and had nothing new, and that is what it still is."""
    archived()
    LIVE.unlink()                                               # no row since December
    assert night(LATER)["left"] and not files()
    kept = metrics_store.days_of("search_shadow")
    assert "search_shadow" not in morning(LATER + timedelta(days=1))["failed"]
    days = metrics_store.days_of("search_shadow")
    assert {d: days[d] for d in kept} == kept and days[LATER.isoformat()]["read"] == 0
    next(Path("data/archive/history").glob("stockagent-history-*.json")).write_text("{ torn")
    assert "search_shadow" in morning(LATER + timedelta(days=2))["failed"]      # not known is not quiet


# -- step 2: a table of telemetry.db -----------------------------------------------------------------------------

TELEMETRY = Path("data/telemetry.db")
NOV, DEC, DEC2, DEC3 = (f"stockagent-history-request_attempts-2026-{part}.parquet"
                        for part in ("11", "12", "12-2", "12-3"))
JAN = "stockagent-history-request_attempts-2027-01.parquet"
RUNS = ("run-11-25", "run-12-31", "midnight", "no-summary", "run-01-03")
APRIL = date(2027, 4, 1)            # the first night all of December is older than 90 days


@pytest.fixture()
def table(monkeypatch):
    """telemetry.db as the product makes it."""
    monkeypatch.setattr(settings, "TELEMETRY_DB_PATH", str(TELEMETRY), raising=False)
    TELEMETRY.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(TELEMETRY, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(log_store._SCHEMA)
    yield conn
    conn.close()


def insert(conn, name: str, **row) -> None:
    conn.execute(f"INSERT INTO {name} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", tuple(row.values()))


def send(conn, when: str, run_id: str | None = None, **more) -> None:
    insert(conn, "request_attempts", **{"ts": when, "kind": "search", "provider": "serper", "outcome": "ok",
                                        "run_id": run_id, "cost_usd": 0.1 + 0.2, **more})


def season(conn) -> list:
    """20 Nov to 5 Jan, two requests a day, every day counted: 11 days of November, all of December."""
    for n in range(47):
        day = START + timedelta(days=n)
        run = f"run-{day:%m-%d}"
        send(conn, at(day), run)
        send(conn, at(day, 13), run, kind="model", provider="openrouter", model="vendor/m", input_tokens=n)
        insert(conn, "run_summaries", ts=at(day, 13), run_id=run, ticker="MARUTI", total_cost_usd=0.01)
        if run == "run-12-10":
            send(conn, at(day, 14), "no-summary")
        if run == "run-12-31":
            send(conn, "2026-12-31T18:29:59+00:00", "midnight")         # 23:59:59 IST
            send(conn, "2026-12-31T18:30:00+00:00", "midnight")         # 00:00 IST, January
            insert(conn, "run_summaries", ts="2026-12-31T18:31:00+00:00", run_id="midnight", ticker="TCS",
                   total_cost_usd=0.02)
    morning(date(2027, 1, 6))
    return rows("request_attempts")


def walk(run_id: str) -> dict:
    """From an idea's buy to its analysis and its searches. One run's analysis is not in the history."""
    def analyses(symbol: str) -> list[dict]:
        known = {"run-11-25": "2026-11-25T06:30:00", "run-12-31": "2026-12-31T06:30:00",
                 "midnight": "2026-12-31T18:31:00", "run-01-03": "2027-01-03T06:30:00"}
        return [{"ticker": symbol, "run_at": when, "report_json": json.dumps({"decision_gate": {"run_id": run}})}
                for run, when in known.items()]
    return provenance.walk_back({"symbol": "MARUTI", "source_run_id": run_id}, [], analyses, TELEMETRY)


def answers() -> dict:
    return {"rows": rows("request_attempts"),
            "days": metrics_store.days_of("request_attempts"),
            "figures": metrics_store.query("request_attempts.cost_usd", 47, today=date(2027, 1, 6)),
            "costs": {run: run_cost.run_report(TELEMETRY, run) for run in RUNS},
            "latest": run_cost.latest_runs(TELEMETRY),
            "walks": {run: walk(run) for run in RUNS}}


def held(conn, month: str = "") -> int:
    return conn.execute("SELECT COUNT(*) FROM request_attempts WHERE ts LIKE ?", (f"{month}%",)).fetchone()[0]


def test_a_tables_months_leave_and_every_reader_answers_as_before(table, bucket):
    season(table)
    before = answers()
    stored = [{k: row[k] for k in row.keys() if row[k] is not None}
              for row in table.execute("SELECT * FROM request_attempts ORDER BY id")]
    assert before["rows"] == [("request_attempts", row) for row in stored] and len(stored) == 97
    assert [before["costs"][run]["kinds"]["search"]["requests"] for run in RUNS] == [1, 1, 2, 1, 1]
    assert [len(before["walks"][run]["runs"][0]["searches"]) for run in RUNS] == [1, 1, 2, 1, 1]

    assert night(date(2027, 2, 28))["archived"] == [] and held(table) == 97     # 90 days stay close by
    assert night(date(2027, 3, 1))["left"] == [NOV] and held(table, "2026-11") == 0
    assert night(APRIL - timedelta(days=1))["archived"] == []
    done = night(APRIL)
    assert done["archived"] == done["left"] == [DEC] and not done["faults"] and not done["waiting"]
    assert [row["run_id"] for row in table.execute("SELECT run_id FROM request_attempts ORDER BY id LIMIT 2")] == [
        "midnight", "run-01-01"]
    assert held(table) == 11
    assert answers() == before
    assert files(bucket).keys() == {f"{name}{end}" for name in (NOV, DEC) for end in (".enc", ".json.enc")}
    again = night(APRIL + timedelta(days=1))
    assert not again["archived"] and not again["left"] and not again["faults"]


def test_a_late_row_of_an_archived_month_goes_into_an_object_of_its_own(table):
    season(table)
    assert night(APRIL, confirmed=False)["archived"] == [NOV, DEC]
    send(table, at(date(2026, 12, 30)), "late")                 # archived already, not yet removed
    before = rows("request_attempts")
    done = night(APRIL + timedelta(days=1))
    assert done["archived"] == [DEC2] and sorted(done["left"]) == sorted([NOV, DEC, DEC2]) and not done["faults"]
    assert rows("request_attempts") == before
    send(table, at(date(2026, 12, 30)), "later")                # the month has left
    before = rows("request_attempts")
    done = night(APRIL + timedelta(days=2))
    assert done["archived"] == done["left"] == [DEC3] and held(table) == 11
    assert rows("request_attempts") == before
    assert [row["run_id"] for _, row in before][-2:] == ["late", "later"]


def test_a_column_added_after_the_archive_changes_nothing(table):
    before = season(table)
    night(APRIL, confirmed=False)
    table.execute("ALTER TABLE request_attempts ADD COLUMN region TEXT")
    send(table, at(APRIL), "new", region="in")
    assert night(APRIL + timedelta(days=1))["left"] == [NOV, DEC]
    after = rows("request_attempts")
    assert after[:-1] == before and after[-1][1]["region"] == "in"


def test_a_removal_that_stops_halfway_removes_nothing_and_is_done_the_next_night(table):
    before = season(table)
    table.execute("CREATE TRIGGER stop BEFORE DELETE ON request_attempts WHEN old.id = 50 "
                  "BEGIN SELECT RAISE(ABORT, 'killed'); END")
    done = night(APRIL)
    assert done["left"] == [NOV] and "killed" in done["faults"][DEC]
    assert held(table) == 97 - 22 and rows("request_attempts") == before
    table.execute("DROP TRIGGER stop")
    done = night(APRIL + timedelta(days=1))
    assert done["archived"] == [] and done["left"] == [DEC] and held(table) == 11
    assert rows("request_attempts") == before


@pytest.mark.parametrize("doubt, said", [
    (lambda conn, kept: metrics_store.db_path().unlink(), ("waiting", "is not counted")),
    (lambda conn, kept: _cut(kept / f"{DEC}.enc"), ("faults", "cut short")),
    (lambda conn, kept: (kept / f"{DEC}.enc").unlink(), ("faults", "")),
    (lambda conn, kept: conn.execute("UPDATE request_attempts SET cost_usd = 9 WHERE id = 50"), ("faults", "changed")),
    (lambda conn, kept: conn.execute("DELETE FROM request_attempts WHERE id = 50"), ("faults", "changed")),
], ids=["a day not counted", "a copy cut short", "a copy gone", "a row changed", "a row gone"])
def test_in_doubt_no_row_leaves_the_table(table, bucket, doubt, said):
    season(table)
    done = night(APRIL, confirmed=False)
    assert done["left"] == [] and "backup" in done["waiting"][DEC] and held(table) == 97
    doubt(table, bucket)
    there = held(table, "2026-12")
    done = night(APRIL + timedelta(days=1))
    assert DEC not in done["left"] and said[1] in done[said[0]][DEC]
    assert held(table, "2026-12") == there > 60


def test_a_row_with_no_readable_time_stays_in_the_table(table):
    before = season(table)
    for when in ("soon", "2026-12-05 later", ""):
        send(table, when, "undated")
    assert night(APRIL)["left"] == [NOV, DEC]
    assert held(table) == 11 + 3 and rows("request_attempts") == before


def test_a_silent_bucket_is_never_told_as_no_requests(table, monkeypatch, capsys):
    season(table)
    night(APRIL)
    monkeypatch.setattr(offsite.DirStore, "get",
                        lambda *a: (_ for _ in ()).throw(offsite.OffsiteError("no answer")))
    for run in ("run-11-25", "midnight", "no-summary"):         # half of `midnight` is still in the table
        assert run_cost.main([run]) == run_cost.UNREADABLE
        said = capsys.readouterr()
        assert said.out == "" and "bucket" in said.err
        assert walk(run)["runs"][0]["searches"] is None
    assert walk("run-11-25")["runs"][0]["model_calls"] == []    # that table was read
    assert run_cost.main(["never-run"]) == run_cost.NO_ROWS     # the index names each month's runs
    assert run_cost.main(["run-01-03"]) == run_cost.OK          # its days need no bucket
    assert len(walk("run-01-03")["runs"][0]["searches"]) == 1


def test_a_reader_that_began_before_the_removal_sees_every_row_once(table):
    before = season(table)
    reading = history.history("request_attempts", date(2026, 1, 1), date(2027, 12, 31))
    first = next(reading)
    assert night(APRIL)["left"] == [NOV, DEC]
    assert [first, *reading] == before == rows("request_attempts")


def test_a_month_that_leaves_while_the_index_is_read_is_not_lost(table, monkeypatch):
    before = season(table)
    real = history._index

    def slow(data_dir):
        monkeypatch.setattr(history, "_index", real)
        assert night(APRIL)["left"] == [NOV, DEC]
        return real(data_dir)

    monkeypatch.setattr(history, "_index", slow)
    assert rows("request_attempts") == before
    assert held(table) == 11


@pytest.mark.parametrize("month_changed", [False, True], ids=["another row", "a row of the month"])
def test_a_writer_never_waits_for_the_comparing_and_its_row_counts(table, monkeypatch, month_changed):
    """A writer waits 5 s at most and then loses its row (log_store.py); comparing a month takes seconds."""
    before = season(table)
    night(APRIL, confirmed=False)
    writer = sqlite3.connect(TELEMETRY, timeout=0, isolation_level=None)        # cannot wait at all
    real, seen = history._month_lines, []

    def compared(conn, moved, month, ids):
        yield from real(conn, moved, month, ids)
        if month not in seen:
            seen.append(month)
            send(writer, at(APRIL), f"meanwhile-{month}")
            if month_changed and month == "2026-12":
                writer.execute("UPDATE request_attempts SET cost_usd = 9 WHERE id = 50")

    monkeypatch.setattr(history, "_month_lines", compared)
    done = night(APRIL + timedelta(days=1))
    writer.close()
    assert seen == ["2026-11", "2026-12"]
    assert [row["run_id"] for row in table.execute("SELECT run_id FROM request_attempts ORDER BY id DESC LIMIT 2")] == [
        "meanwhile-2026-12", "meanwhile-2026-11"]
    if month_changed:
        assert done["left"] == [NOV] and "changed" in done["faults"][DEC] and held(table) == 97 - 22 + 2
    else:
        assert done["left"] == [NOV, DEC] and not done["faults"] and held(table) == 11 + 2
        assert rows("request_attempts")[:-2] == before


def test_a_new_table_whose_ids_start_again_hides_no_month_of_the_bucket(table):
    season(table)
    old = rows("request_attempts", end=date(2026, 12, 31))
    cost = run_cost.run_report(TELEMETRY, "run-11-25")
    night(APRIL)
    table.execute("DELETE FROM request_attempts")
    table.execute("DELETE FROM sqlite_sequence")
    for n in range(40):
        send(table, at(APRIL), f"new-{n}")
    assert rows("request_attempts", end=date(2026, 12, 31)) == old and len(old) == 86
    assert run_cost.run_report(TELEMETRY, "run-11-25") == cost


def test_a_run_asked_about_again_weeks_later_keeps_its_whole_cost(table):
    """The reason judge (core/audit/reasons.py) asks about a dive 30 sessions later, under the dive's run id."""
    season(table)
    send(table, at(date(2027, 2, 3)), "run-12-20", kind="model", provider="openrouter", model="vendor/judge")
    morning(date(2027, 2, 10))
    cost, steps = run_cost.run_report(TELEMETRY, "run-12-20"), walk("run-12-20")
    assert cost["kinds"]["model"]["requests"] == 2 and len(steps["runs"][0]["searches"]) == 1
    for day, left in ((APRIL, 11 + 1), (date(2027, 6, 1), 0)):  # December leaves, then January and February
        done = night(day)
        assert not done["faults"] and not done["waiting"]
        assert held(table) == left
        assert run_cost.run_report(TELEMETRY, "run-12-20") == cost and walk("run-12-20") == steps


def test_the_latest_runs_stay_the_same_when_an_old_run_is_asked_about_again(table, monkeypatch, capsys):
    """A holding bought on the analysis of 20 Dec is sold in May, and the reason judge asks under that run's id: in
    the table its oldest row is then May's. It is still no run of May."""
    season(table)
    for n in range(12):
        send(table, at(date(2027, 5, 1) + timedelta(days=n)), f"may-{n}")
    send(table, at(date(2027, 5, 1)), "may-11")                 # written after a row it began before
    send(table, at(date(2027, 5, 20)), "run-12-20", kind="model", provider="openrouter", model="vendor/judge")
    morning(date(2027, 5, 21))
    before = run_cost.latest_runs(TELEMETRY)
    assert [(run["run_id"], run["requests"]) for run in before] == [
        ("may-11", 2), *((f"may-{n}", 1) for n in range(10, 1, -1))]
    assert before[0]["first"] == at(date(2027, 5, 1))
    everyone = run_cost.latest_runs(TELEMETRY, limit=100)
    assert night(date(2027, 5, 21), confirmed=False)["left"] == [] and run_cost.latest_runs(TELEMETRY) == before
    assert night(date(2027, 5, 22))["left"][:2] == [NOV, DEC] and held(table) == 14
    assert run_cost.latest_runs(TELEMETRY, limit=100) == everyone and len(everyone) == 47 + 2 + 12
    monkeypatch.setattr(offsite.DirStore, "get",
                        lambda *a: (_ for _ in ()).throw(offsite.OffsiteError("no answer")))
    assert run_cost.latest_runs(TELEMETRY) == before            # none of the ten needs the bucket
    assert run_cost.main([]) == run_cost.OK and "run-12-20" not in capsys.readouterr().out


MIDNIGHT = "2026-12-31T18:29:59+00:00", "2026-12-31T18:30:01+00:00"            # December and January, in India


@pytest.mark.parametrize("written", [
    [("first", at(date(2026, 12, 30))), ("second", at(date(2026, 12, 30), 13)), ("first", at(date(2026, 12, 30), 14))],
    [("first", at(date(2026, 12, 30))), ("second", at(date(2026, 12, 30), 13)), ("first", at(date(2027, 1, 10)))],
    [("first", MIDNIGHT[1]), ("second", MIDNIGHT[1]), ("first", MIDNIGHT[0])],
], ids=["it writes again in its month", "it is asked about again in January", "two processes write at midnight"])
def test_a_run_whose_months_have_all_left_is_still_listed_by_its_first_row(table, written):
    season(table)
    for run_id, when in written:
        send(table, when, run_id)
    morning(date(2027, 5, 21))
    before = run_cost.latest_runs(TELEMETRY, limit=100)
    assert [run["run_id"] for run in before[:2]] == ["second", "first"]                 # the one begun last comes first
    assert night(date(2027, 5, 22))["left"] == [NOV, DEC, JAN] and held(table) == 0
    assert run_cost.latest_runs(TELEMETRY, limit=100) == before


class _ModelDown:
    class chat:
        class completions:
            @staticmethod
            def create(**_):
                raise TimeoutError("provider down")


@pytest.mark.parametrize("typed, kept", [
    ("Should I sell the 200 shares of my father Ramesh Kumar", None), ("Ramesh", None), ("98480 22338", None),
    ("9848022338", None), ("maruti", "MARUTI")])
@pytest.mark.parametrize("listing", [True, False], ids=["", "no listing"])
def test_what_a_user_typed_never_reaches_the_bucket(table, bucket, monkeypatch, tmp_path, typed, kept, listing):
    """With the model down a run's stock is what the user typed (`_resolve_ticker`), and each of its requests names it."""
    import pyarrow.parquet as pq

    from backend.shared.pipeline.base_orchestrator import BaseSectorOrchestrator
    from services.data.fetchers import search_shadow
    if listing:
        write(Path(settings.DISCOVERY_DATA_DIR) / "listing.json",
              {"as_of": "2026-12-28", "securities": {"MARUTI": {"series": "EQ", "isin": "INE585B01010"}}})
    chat = type("Chat", (BaseSectorOrchestrator,), {"SECTOR_NAME": "generic", "_llm": _ModelDown,
                                                    "_managed_tickers": lambda self: set(),
                                                    "_tracked_tickers": lambda self: set()})
    monkeypatch.setattr(log_store, "_conn", None)
    monkeypatch.setattr(log_store, "_now", lambda: at(date(2026, 12, 29)))

    def search(**_):
        log_store.log_request_attempt(kind="search", provider="serper", outcome="ok")

    monkeypatch.setattr(search_shadow, "record_shadow", search)
    with log_store.run_context("typed"):
        stock = object.__new__(chat)._resolve_ticker(typed, "typed").ticker
        log_store.set_run_ticker(stock)
        assert log_store.current_ticker.get() == stock == typed.upper()         # the error log groups by it
        search()
    with log_store.run_context("again", stock):                                 # a second run of the same inputs
        search()
    search_shadow._job({"run_id": "typed", "ticker": stock})                    # its own thread: no run is open
    log_store._conn.close()
    season(table)
    done = night(APRIL)
    assert done["left"] == [NOV, DEC] and not done["faults"]
    lines = []
    for path in bucket.glob("*.parquet.enc"):
        offsite.decrypt_file(path, tmp_path / "plain", b"k" * 32)
        lines += pq.read_table(tmp_path / "plain").column("line").to_pylist()
    found = [row.get("ticker") for row in map(json.loads, lines) if row.get("run_id") in ("typed", "again")]
    assert found == [kept if listing else None] * 3
    assert kept or not [line for line in lines if typed.upper().encode() in line.upper()]


def test_a_download_that_breaks_off_names_the_bucket(table, monkeypatch, capsys, tmp_path):
    from requests.exceptions import ChunkedEncodingError
    season(table)
    night(APRIL)

    class Broken:
        status_code = 200

        def iter_content(self, size):
            yield b"half of it"
            raise ChunkedEncodingError("Connection broken: secret-of-the-bucket")

    store = offsite.S3Store(offsite.OffsiteConfig(
        target="s3", s3_endpoint="https://s3.example.test", s3_bucket="bk", s3_access_key_id="AKIDTEST",
        s3_secret_access_key="secret-of-the-bucket"), http=type("Http", (), {"request": lambda *a, **k: Broken()}))
    monkeypatch.setattr(offsite, "make_store", lambda *a, **k: store)
    assert run_cost.main(["run-11-25"]) == run_cost.UNREADABLE
    said = capsys.readouterr()
    assert said.out == "" and f"GET {NOV}.enc: ChunkedEncodingError" in said.err and "bucket" in said.err
    assert "telemetry.db could not be read" not in said.err and "secret-of-the-bucket" not in said.err
    assert walk("run-11-25")["runs"][0]["searches"] is None
    with pytest.raises(FileNotFoundError):                      # the volume's own fault is not the bucket's
        store.get("a", tmp_path / "no such folder" / "a")


def test_a_part_of_a_month_put_back_is_never_read_as_the_whole(table, monkeypatch):
    """An older telemetry.db is put back after December has left. It ends inside December, and the ids of the rows
    that left are given again."""
    season(table)
    old, runs = rows("request_attempts", end=date(2026, 12, 31)), ("run-12-05", "run-12-20", "run-12-31")
    searches_of = {run: run_cost.run_report(TELEMETRY, run)["kinds"]["search"]["requests"] for run in runs}
    table.execute("CREATE TABLE older AS SELECT * FROM request_attempts WHERE id <= 50")
    assert night(APRIL)["left"] == [NOV, DEC]
    table.execute("DELETE FROM request_attempts")
    table.execute("INSERT INTO request_attempts SELECT * FROM older")
    table.execute("UPDATE sqlite_sequence SET seq = 50 WHERE name = 'request_attempts'")
    for _ in range(40):
        send(table, at(APRIL), "run-12-20")
    assert rows("request_attempts", end=date(2026, 12, 31)) == old and len(old) == 86
    searches_of["run-12-20"] += 40
    assert {run: run_cost.run_report(TELEMETRY, run)["kinds"]["search"]["requests"] for run in runs} == searches_of
    assert {run: len(walk(run)["runs"][0]["searches"]) for run in runs} == searches_of
    done = night(APRIL + timedelta(days=1))
    assert {NOV, DEC} == done["faults"].keys() | set(done["left"]) and "changed" in done["faults"][DEC]
    monkeypatch.setattr(offsite.DirStore, "get",
                        lambda *a: (_ for _ in ()).throw(offsite.OffsiteError("no answer")))
    with pytest.raises(offsite.OffsiteError):
        rows("request_attempts", end=date(2026, 12, 31))


def test_a_day_of_the_table_is_the_indian_one(table):
    """00:00 to 05:29 in India is still the day before in UTC, as the rows keep it."""
    season(table)
    send(table, "2026-12-31T23:59:59+00:00", "05:29")
    for _ in range(2):
        for day, runs in ((date(2026, 12, 31), ["run-12-31", "run-12-31", "midnight"]),
                          (date(2027, 1, 1), ["midnight", "run-01-01", "run-01-01", "05:29"])):
            assert [row["run_id"] for _, row in rows("request_attempts", day, day)] == runs
        night(APRIL)
    assert held(table, "2026-12") == 2


def test_a_month_that_leaves_just_before_the_table_is_read_is_not_lost(table, monkeypatch):
    before = season(table)
    night(APRIL, confirmed=False)
    real = history._fetch_all

    def slow(*args):                                            # every month was still in the table
        monkeypatch.setattr(history, "_fetch_all", real)
        assert args[1] == [] and night(APRIL + timedelta(days=1))["left"] == [NOV, DEC]
        return real(*args)

    monkeypatch.setattr(history, "_fetch_all", slow)
    assert rows("request_attempts") == before
    assert held(table) == 11


def test_rows_of_two_months_written_in_turns_each_go_with_their_own(table):
    """Two processes at midnight: a row of December lies between two of November."""
    for day, hour in ((date(2026, 11, 30), 23), (date(2026, 12, 1), 0), (date(2026, 11, 30), 23)):
        send(table, at(day, hour), f"{day}")
    morning(date(2026, 12, 3))
    before = rows("request_attempts")
    assert night(date(2027, 3, 1))["left"] == [NOV] and held(table) == 1
    assert night(APRIL)["left"] == [DEC] and held(table) == 0
    assert rows("request_attempts") == before and len(before) == 3


def test_a_table_made_again_with_its_columns_in_another_order_is_the_same(table):
    before = season(table)
    night(APRIL, confirmed=False)
    names = [column["name"] for column in table.execute("PRAGMA table_info(request_attempts)")]
    table.execute(f"CREATE TABLE turned AS SELECT {', '.join(reversed(names))} FROM request_attempts ORDER BY id")
    table.execute("DROP TABLE request_attempts")
    table.execute("ALTER TABLE turned RENAME TO request_attempts")
    done = night(APRIL + timedelta(days=1))
    assert done["left"] == [NOV, DEC] and not done["faults"] and held(table) == 11
    assert rows("request_attempts") == before


# -- what the owner is told -------------------------------------------------------------------------------

@pytest.fixture()
def told(monkeypatch):
    def check(day: date):
        monkeypatch.setattr(checks, "_now_ist", lambda: datetime(day.year, day.month, day.day, 6, 30, tzinfo=IST))
        return checks.run_check("history_archive")
    return check


def test_the_check_names_a_night_not_run_a_fault_a_wait_and_a_store_in_no_class(told, bucket):
    assert told(date(2027, 1, 4)).state == "unknown"
    archived()
    assert told(date(2027, 1, 4)).state == "satisfied"
    late = told(date(2027, 1, 5))
    assert late.state == "pending" and "2027-01-03" in late.detail
    night(LATER, confirmed=False)
    waits = told(LATER + timedelta(days=1))
    assert waits.state == "pending" and "backup is not confirmed" in waits.detail
    (bucket / "stockagent-history-search_shadow-2026-12.parquet.enc").unlink()
    Path("data/something_new.db").write_text("")
    night(LATER)
    said = told(LATER + timedelta(days=1))
    assert said.state == "pending" and "something_new.db" in said.detail and "is not in the off-site" in said.detail


def test_the_check_is_quiet_when_it_is_off_or_there_is_no_bucket(told, monkeypatch):
    monkeypatch.setattr(settings, "BACKUP_OFFSITE_TARGET", "")
    night(date(2027, 1, 3))
    assert told(date(2027, 1, 4)).state == "satisfied"
    monkeypatch.setattr(settings, "HISTORY_ENABLED", False)
    assert told(date(2027, 3, 4)).state == "satisfied"


@pytest.mark.parametrize("backup, confirmed", [({"offsite_confirmed": True}, True),
                                               ({"offsite_confirmed": False}, False), (None, False)])
def test_the_nights_job_says_whether_its_backup_is_off_site(monkeypatch, backup, confirmed):
    from services.scheduler.python.scheduler import AutomobileScheduler

    def made():
        if backup is None:
            raise RuntimeError("drill failed")
        return backup

    heard = []
    monkeypatch.setattr("services.data.backup.run_backup_job", made)
    monkeypatch.setattr(history, "run", lambda *, backup_confirmed: heard.append(backup_confirmed))
    try:
        AutomobileScheduler._backup_job(object())
    except RuntimeError:
        assert backup is None
    assert heard == [confirmed]


# -- an analysis as plain text ------------------------------------------------------------------------------

def test_an_analysis_is_written_once_and_its_plain_text_is_made_on_request(capsys, monkeypatch):
    from scripts.ops import readable_analysis
    from services.data.stores import analysis_logger

    record = {"ts": at(date(2026, 12, 3)), "run_id": "abc12345", "date": "2026-12-03", "ticker": "MARUTI",
              "company_name": "Maruti", "price": {}, "verdict": "BUY", "final_score": 0.7,
              "investment_thesis": "Cars sell.", "conviction_drivers": [], "top_risks": [],
              "conflicts_resolved": [], "agent_breakdown": [], "valuation": {},
              "run_meta": {"duration_seconds": 2.0, "model": "m"}}
    write(LOGS / "analysis_rich.jsonl", record)
    for day in (date(2027, 1, 2), date(2027, 1, 3)):
        night(day)
    morning(LATER)
    assert night(LATER)["left"]
    assert readable_analysis.main(["maruti", "--from", "2026-12-01", "--to", "2026-12-31"]) == 0
    assert capsys.readouterr().out == analysis_logger.readable_block(record)
    assert readable_analysis.main(["TCS", "--from", "2026-12-01", "--to", "2026-12-31"]) == 2
    monkeypatch.setattr(settings, "BACKUP_OFFSITE_TARGET", "")
    assert readable_analysis.main(["MARUTI", "--from", "2026-12-01"]) == 1


# -- every store has a class ------------------------------------------------------------------------------------

def test_every_store_the_map_names_has_a_class():
    stores = yaml.safe_load((ROOT / "tools/architecture_map/model/curated/stores.yaml").read_text(encoding="utf-8"))
    stores = stores.get("stores", stores) if isinstance(stores, dict) else stores
    entries = stores.values() if isinstance(stores, dict) else stores
    named = {p for e in entries for p in re.findall(r"data/([\w.<>*/-]+)", str(e.get("path")))}
    assert len(named) > 20
    missing = sorted(p for p in named
                     if class_of(re.sub(r"<[^>]*>", "x", p) + ("x" if p.endswith("/") else "")) is None)
    assert missing == []


def test_every_data_path_in_the_code_has_a_class():
    named: set[str] = set()
    for top in ("core", "services", "src", "scripts"):
        for path in (ROOT / top).rglob("*.py"):
            named |= set(re.findall(r"""["'(]data/([\w.-]+)""", path.read_text(encoding="utf-8")))
    assert len(named) > 25
    assert sorted(n for n in named if class_of(n) is None and class_of(f"{n}/x") is None
                  and class_of(f"{n}x") is None) == []


def test_every_table_of_telemetry_has_a_class():
    conn = sqlite3.connect(":memory:")
    conn.executescript(log_store._SCHEMA)
    tables = {n for (n,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert tables - {"sqlite_sequence"} - set(TABLES) == set()
    assert {s.cls for s in STORES} | set(TABLES.values()) <= set(CLASSES)


@pytest.mark.parametrize("path, cls", [("user_profiles/x.json", "F"), ("prompt_deploy_status.json", "state")])
def test_what_removed_code_left_on_the_volume_has_a_class(path, cls):
    """Found on the copy of production's data: no code names them any more."""
    assert class_of(path).cls == cls


def test_a_store_in_no_class_is_named():
    searches(START, 1)
    Path("data/new_store").mkdir()
    Path("data/new_store/a.json").write_text("{}")
    Path("data/new.db").write_text("")
    assert unclassed() == ["new.db", "new_store"]


def test_every_store_that_moves_is_classed_as_a_run_log_or_an_older_version():
    for moved in history.MOVED:
        if moved.is_table:
            assert class_of(moved.folder) is not None and moved.live in TABLES
            continue
        folder = "logs" if moved.folder == "logs" else moved.folder
        live = moved.live.replace("**/*", "x/A/A_dossier")
        month = history.month_file(Path(live), "2026-12").as_posix()
        for name in (live, month):
            held = class_of(f"{folder}/{name}")
            assert held is not None and held.why.startswith("moved"), (name, held)
    for card in {m.counted_by for m in history.MOVED} - {None}:
        assert card in {c.source for c in metrics_cards.CARDS}
