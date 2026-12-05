"""FIX-045 step 3: the replay of stored dossiers (scripts/fix045_replay.py).

Synthetic dossiers written as `<root>/<folder>/<TICKER>/<TICKER>_dossier.json`.
The "old" rule is the current module with `to_digest` replaced by the header
alone, so every count that differs between the rules is known by hand.
"""
from __future__ import annotations

import importlib.util
import pathlib

from backend.shared.schemas.dossier import DossierObservation, GuidanceItem, TickerDossier

ROOT = pathlib.Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location("fix045_replay", ROOT / "scripts" / "fix045_replay.py")
R = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(R)

NEW_SRC = (ROOT / "src" / "backend" / "shared" / "schemas" / "dossier.py").read_text(encoding="utf-8")
HEADER_ONLY_SRC = NEW_SRC + (
    "\n\nTickerDossier.to_digest = (lambda self, max_chars=2500, as_of=None:"
    " f'# {self.ticker} dossier (updated {self.last_updated}, v{self.version})')\n")
AS_OF = "2026-12-01"


def _write(root: pathlib.Path, folder: str, dossier: TickerDossier) -> None:
    d = root / folder / dossier.ticker
    d.mkdir(parents=True)
    (d / f"{dossier.ticker}_dossier.json").write_text(dossier.model_dump_json(), encoding="utf-8")


def _dossier(ticker: str, *, future_obs: bool = False) -> TickerDossier:
    obs = [DossierObservation(date="2026-11-20", observation="older"),
           DossierObservation(date="2026-11-28", observation="OBS-NEWEST-TEXT")]
    if future_obs:
        obs.append(DossierObservation(date="2026-12-20", observation="future"))
    return TickerDossier(
        ticker=ticker, sector="automobile", created_at="2026-06-01", last_updated="2026-11-30",
        business_summary="Makes two-wheelers.",
        guidance=[GuidanceItem(date="2026-11-10", source="call", guidance="margin 18%")],
        observations=obs)


def _run(tmp_path, old_src=HEADER_ONLY_SRC):
    old = R.load_rule("t045_old", old_src)
    new = R.load_rule("t045_new", NEW_SRC)
    return R.replay(old, new, tmp_path, AS_OF)


def test_counts_by_group_and_budget(tmp_path):
    _write(tmp_path, "automobile", _dossier("AAA", future_obs=True))
    _write(tmp_path, "generic", _dossier("BBB"))
    _write(tmp_path, "metals", _dossier("CCC"))           # a folder no path reads
    res = _run(tmp_path)
    assert set(res) == {("read", 1500), ("read", 2500), ("other", 1500), ("other", 2500)}
    r = res[("read", 1500)]
    assert r["dossiers"] == 2 and res[("other", 1500)]["dossiers"] == 1
    assert r["held"] == {"business": 2, "guidance": 2, "observations": 2}
    assert r["lines_held"]["observations"] == 4            # the future one is not held
    assert r["reach"]["old"] == {} and r["reach"]["new"] == r["held"]
    assert r["newest_held"] == {"guidance": 2, "observations": 2}
    assert r["newest"]["old"] == {} and r["newest"]["new"] == {"guidance": 2, "observations": 2}
    assert r["unchanged"] == 0 and r["over"] == {"old": 0, "new": 0}


def test_the_same_rule_twice_changes_nothing(tmp_path):
    _write(tmp_path, "automobile", _dossier("AAA"))
    r = _run(tmp_path, old_src=NEW_SRC)[("read", 1500)]
    assert r["unchanged"] == 1
    assert r["reach"]["old"] == r["reach"]["new"]
    assert r["length"]["old"] == r["length"]["new"]


def test_the_report_names_no_ticker_and_no_text(tmp_path):
    _write(tmp_path, "automobile", _dossier("ZZTICKER"))
    out = R.report(_run(tmp_path))
    assert "ZZTICKER" not in out
    for text in ("Makes two-wheelers", "OBS-NEWEST-TEXT", "margin 18%"):
        assert text not in out


def test_main_reads_the_sources_from_files(tmp_path, capsys):
    root = tmp_path / "predictions"
    _write(root, "automobile", _dossier("AAA"))
    old = tmp_path / "old_dossier.py"
    old.write_text(HEADER_ONLY_SRC, encoding="utf-8")
    assert R.main(["--old", str(old), "--new", str(ROOT / "src/backend/shared/schemas/dossier.py"),
                   "--root", str(root), "--as-of", AS_OF]) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"as of {AS_OF}")
    assert "== read folders, budget 1500: 1 dossiers" in out
    assert "newest observations: held by 1, in the digest old 0 new 1" in out
