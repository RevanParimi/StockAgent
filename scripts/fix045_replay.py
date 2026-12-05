"""FIX-045 step 3: replay every stored dossier's digest under the old and the new rule.

No model call, no write. Loads two copies of `src/backend/shared/schemas/dossier.py`
(the rule before FIX-045 and after) as separate modules, rebuilds each stored
dossier (`<root>/<folder>/<TICKER>/<TICKER>_dossier.json`) with each, and
counts, at the analyst's budget (1,500) and the curator's (2,500):
  - for each section, the dossiers holding it and those whose digest reaches it
    (a line of it is in the digest), and the lines held and reached;
  - the dossiers whose digest holds their newest open guidance item, and their
    newest observation (by date);
  - the digest's length, any digest over its budget, and digests unchanged.
Dossiers in the folders an analysis path reads are counted apart from the
others (SA-026: those are never read).

Self-contained on purpose: it imports no product module (BACKLOG B-41). The two
rule files import pydantic only and are loaded from their source, so the script
can be piped to production as a read-only probe with the sources set above it
as OLD_SRC and NEW_SRC (production holds only its deployed copy). Prints counts
and lengths only, never a ticker or a dossier's text.

    python scripts/fix045_replay.py --old OLD_dossier.py
        [--new src/backend/shared/schemas/dossier.py] [--root data/predictions]
        [--as-of YYYY-MM-DD]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys
import types

# The folders an analysis path reads (`_fetch_dossier`: <path>/<TICKER>).
READ_FOLDERS = ("automobile", "banking_bfsi", "it_sector", "renewable_energy", "generic")
BUDGETS = (1500, 2500)      # rl.dossier_agent_digest_chars, rl.dossier_digest_max_chars
SECTIONS = (
    ("## Business", "business"), ("## Thesis", "thesis"),
    ("## Response signatures", "signatures"), ("## Open guidance", "guidance"),
    ("## Recurring catalysts", "catalysts"), ("## Institutional flows", "flows"),
    ("## Open questions", "questions"), ("## Recent observations", "observations"),
)


def load_rule(name: str, source: str) -> types.ModuleType:
    """The dossier module from its source, under its own name."""
    mod = types.ModuleType(name)
    sys.modules[name] = mod             # pydantic resolves annotations through it
    exec(compile(source, name, "exec"), mod.__dict__)
    return mod


def section_lines(digest: str) -> dict[str, int]:
    """Lines under each `## ` title of a digest, by section key."""
    counts: dict[str, int] = {}
    key = None
    for line in digest.split("\n"):
        if line.startswith("## "):
            key = next((k for title, k in SECTIONS if line.startswith(title)), None)
        elif key and line:
            counts[key] = counts.get(key, 0) + 1
    return counts


def newest_lines(dossier, as_of: str) -> dict[str, str]:
    """The digest lines of the newest open guidance item and the newest observation."""
    out = {}
    open_g = dossier.open_guidance(as_of)
    if open_g:
        g = open_g[-1]
        out["guidance"] = f"- {g.date} ({g.source}): {g.guidance}"
    known = sorted((o for o in dossier.observations if o.date[:10] <= as_of),
                   key=lambda o: o.date)
    if known:
        o = known[-1]
        out["observations"] = (f"- {o.date}" + (f" ({o.source})" if o.source else "")
                               + f": {o.observation}")
    return out


def replay(old: types.ModuleType, new: types.ModuleType, root: pathlib.Path,
           as_of: str) -> dict:
    """Counts by group ("read", "other") and budget. No text, no ticker."""
    res: dict = {}
    for f in sorted(root.glob("*/*/*_dossier.json")):
        group = "read" if f.parts[-3] in READ_FOLDERS else "other"
        data = json.loads(f.read_text(encoding="utf-8"))
        d_old = old.TickerDossier.model_validate(data)
        d_new = new.TickerDossier.model_validate(data)
        held = section_lines(d_new.to_digest(10**9, as_of=as_of))
        newest = newest_lines(d_new, as_of)
        for budget in BUDGETS:
            r = res.setdefault((group, budget), {
                "dossiers": 0, "held": {}, "lines_held": {}, "reach": {"old": {}, "new": {}},
                "lines": {"old": {}, "new": {}}, "newest": {"old": {}, "new": {}},
                "newest_held": {}, "length": {"old": [], "new": []},
                "over": {"old": 0, "new": 0}, "unchanged": 0})
            r["dossiers"] += 1
            for key, n in held.items():
                r["held"][key] = r["held"].get(key, 0) + 1
                r["lines_held"][key] = r["lines_held"].get(key, 0) + n
            for key in newest:
                r["newest_held"][key] = r["newest_held"].get(key, 0) + 1
            digests = {"old": d_old.to_digest(budget, as_of=as_of),
                       "new": d_new.to_digest(budget, as_of=as_of)}
            r["unchanged"] += digests["old"] == digests["new"]
            for rule, digest in digests.items():
                r["length"][rule].append(len(digest))
                r["over"][rule] += len(digest) > budget
                for key, n in section_lines(digest).items():
                    r["reach"][rule][key] = r["reach"][rule].get(key, 0) + 1
                    r["lines"][rule][key] = r["lines"][rule].get(key, 0) + n
                digest_lines = set(digest.split("\n"))
                for key, line in newest.items():
                    if line in digest_lines:
                        r["newest"][rule][key] = r["newest"][rule].get(key, 0) + 1
    return res


def _spread(xs: list[int]) -> str:
    xs = sorted(xs)
    return f"min {xs[0]} median {xs[len(xs) // 2]} max {xs[-1]}" if xs else "none"


def report(res: dict) -> str:
    out = []
    for (group, budget), r in sorted(res.items()):
        out.append(f"== {group} folders, budget {budget}: {r['dossiers']} dossiers; "
                   f"unchanged {r['unchanged']}; over budget old {r['over']['old']} "
                   f"new {r['over']['new']}")
        out.append(f"   length old {_spread(r['length']['old'])}; "
                   f"new {_spread(r['length']['new'])}")
        out.append("   section       holding  reach old  reach new  lines held  old  new")
        for _, key in SECTIONS:
            out.append(f"   {key:13s} {r['held'].get(key, 0):7d} "
                       f"{r['reach']['old'].get(key, 0):10d} {r['reach']['new'].get(key, 0):10d}"
                       f" {r['lines_held'].get(key, 0):11d} {r['lines']['old'].get(key, 0):4d}"
                       f" {r['lines']['new'].get(key, 0):4d}")
        for key in ("guidance", "observations"):
            out.append(f"   newest {key}: held by {r['newest_held'].get(key, 0)}, in the digest "
                       f"old {r['newest']['old'].get(key, 0)} new {r['newest']['new'].get(key, 0)}")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="FIX-045: the dossier digest, old rule and new")
    ap.add_argument("--old", help="the rule before FIX-045 (a dossier.py)")
    ap.add_argument("--new", default="src/backend/shared/schemas/dossier.py")
    ap.add_argument("--root", default="data/predictions")
    ap.add_argument("--as-of", default=dt.date.today().isoformat())
    args = ap.parse_args(argv)
    old_src = globals().get("OLD_SRC") or (args.old and pathlib.Path(args.old).read_text())
    new_src = globals().get("NEW_SRC") or pathlib.Path(args.new).read_text()
    if not old_src:
        ap.error("--old is required (or OLD_SRC set above the script)")
    res = replay(load_rule("fix045_old_rule", old_src), load_rule("fix045_new_rule", new_src),
                 pathlib.Path(args.root), args.as_of)
    print(f"as of {args.as_of}")
    print(report(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
