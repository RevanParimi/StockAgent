"""How the ideas did against the Nifty: the report of the idea lanes (PR-017).

Pure: rows in, numbers out. At each horizon, for each group, the number of
graded ideas (n), the mean and median excess over the Nifty in points and the
share that beat it. Under MIN_N ideas a group reads "too few to judge"
(EDGE-ROADMAP rule 4); its figures are still shown, with their n.

The groups (the card's item 5):

- **BUY dives**: dives the analysis rated BUY or STRONG BUY at a conviction
  of at least the shelf's floor (`discovery.min_conviction`): the ideas the
  product would shelve.
- **Rejected dives**: every other dive whose verdict was recorded, NEUTRAL,
  SELL or under the floor, except an abstained one (INSUFFICIENT DATA, no
  judgement), which is only counted.
- **Screen only**: screen candidates the week's run did not dive.
- **The bare model's BUYs**.
- **BUY dives by graph**: native and generic (CLEAN-003's rule for the four
  sector prompts reads this split).

A dive seeded without its verdict (`dive_record`'s backfill) is in no group
and is counted (`verdict_not_recorded`). Paper research: no money moved.

**The conviction check** (PR-018) asks whether a higher conviction did better,
over the same `dive` rows at 30 sessions, at the conviction each dive was
issued with. Four groups: dives rejected under 0.55 (any recorded verdict), and
BUY dives at 0.55 to under 0.65, 0.65 to under 0.75, and 0.75 and above. A dive
at 0.55 or more that was not rated a BUY is in no group, since sizing by
conviction applies to buys; it is counted. "BUY" is the verdict the dive row
holds, the composite's band, as in the groups above; the shelf also asks for
the model's own BUY (PR-047), which the grade does not carry, so a BUY group can
hold a dive the shelf refused. Each group says how many stocks its dives are
of: a stock dived again each month counts once a dive.

**The rule**, written on 27 Nov 2026 before any check was read: conviction
"predicts" when the mean excess of BUY dives at 0.75 and above is at least 2
points over that of BUY dives at 0.55 to under 0.65, with 30 or more dives in
each, at two monthly looks in a row. The two means are judged as the line
shows them, to two places. A look is a monthly check at which each of the two
groups holds 30 or more graded dives that no other look has read; it judges
those alone and uses them up, so no row counts in two looks. A month without
that many is no look: it neither counts nor breaks the run. A look that does
not pass starts the run again. A pass, once stored, stays. After 300 graded
dives, while the rule has not passed, a gap under 2 points over all of them is
said plainly, with no conclusion while the latest look passed. The check
reports; it sizes and changes nothing. The owner may change the 2 points
before the first look; after it, a change is reviewed code, never a setting
tuned after a result.

**The second search** (PR-044) asks whether reading Exa's dated excerpts made
the dives' calls better. Since the switch half the dives read them and half,
the control, do not, in the same weeks on the same model. Three sides: the
dives before the switch (the unmarked ones issued before the first marked
one), those that read, and the control. A dive that was to read and could not
is on no side and is counted (`not_read`); an unmarked dive issued after the
switch is in no side. On each side the gap is the mean excess of BUY dives
less that of rejected dives, in the groups above but at the fixed 0.55, so a
moved shelf floor never moves a result.

**Its rule**, written on 23 Dec 2026 before any dive had read an excerpt: at 30
sessions, once BUY and rejected dives hold 30 or more grades on both the read
and the control side, the excerpts "help" when the read gap is at least 2
points above the control gap; otherwise "no benefit", and the switch goes off.
It is read once, on the first day the four cells hold 30, over the grades
written by then; later grades move the table, never the answer. Before that:
"too few to judge". The dives before the switch are shown and never judged,
since the analysis model may change between them and the rest.

**The challenge** (PR-024, shadow) asks whether the ideas a second call could
argue against with an unused hard fact did worse. A dive's return is the same at
either conviction, so nothing new is graded: the challenge record
(core/discovery/challenge.py) joins the `dive` rows by the dive's reference. Two
groups, challenged and stood. A challenge without an answer (the call failed or
could not be read) is in neither and is counted.

**Its rule**, written on 28 Dec 2026 before any challenge was asked, at 30
sessions, over the grades written by the day it is read, at most twice. First,
on the day both groups hold 30: "did worse" when the challenged mean is 2 points
or more under the stood mean; if not, recording goes on. Then, on the day the
challenged hold 100 (and the stood 30): "did worse", or "no difference", which
closes the card with the step switched off. Later grades move the table, never
the answer. "Did worse" changes nothing by itself: letting the lowered
conviction act is a separate, reviewed change.
"""
from __future__ import annotations

import statistics
from datetime import date, datetime
from typing import Iterable

MIN_N = 30
TOO_FEW = "too few to judge"
ABSTAINED = "INSUFFICIENT DATA"
BUY_VERDICTS = ("BUY", "STRONG BUY")
GROUPS = ("buy_dives", "rejected_dives", "screen_only", "bare_buys")
GRAPHS = ("native", "generic")
LABELS = {"buy_dives": "BUY dives", "rejected_dives": "rejected dives",
          "screen_only": "screen only", "bare_buys": "the bare model's BUYs",
          "native": "native", "generic": "generic"}
LINE_HORIZON_TD = 30

# The conviction check (PR-018; module docstring). The edges and the rule are
# fixed here, not read from `discovery.min_conviction`: a setting may move the
# shelf's floor, never the groups a result was judged in.
CHECK_HORIZON_TD = 30
BUY_FROM, MID_FROM, TOP_FROM = 0.55, 0.65, 0.75
CHECK_GROUPS = ("rejected", "buy_055", "buy_065", "buy_075")
CHECK_LABELS = {"rejected": "rejected, under 0.55", "buy_055": "BUY at 0.55 to under 0.65",
                "buy_065": "BUY at 0.65 to under 0.75", "buy_075": "BUY at 0.75 and above"}
LOW_GROUP, TOP_GROUP = "buy_055", "buy_075"
PREDICTS_MARGIN_POINTS = 2.0
LOOKS_IN_A_ROW = 2
FLAT_AFTER_DIVES = 300

# The second search's comparison (PR-044; module docstring). Fixed here, as the
# conviction check's numbers are.
SEARCH_SIDES = ("before", "read", "control")
SEARCH_LABELS = {"before": "before the switch", "read": "read the excerpts",
                 "control": "control, read none"}
SEARCH_CELLS = tuple((side, group) for side in ("read", "control")
                     for group in ("buy_dives", "rejected_dives"))
SEARCH_MARGIN_POINTS = 2.0
HELPS, NO_BENEFIT = "helps", "no benefit"

# The challenge's comparison (PR-024; module docstring). Fixed here too.
CHALLENGE_SIDES = ("challenged", "stood")
CHALLENGE_MARGIN_POINTS = 2.0
CHALLENGE_LAST_LOOK = 100
WORSE, NO_DIFFERENCE, GOES_ON = "did worse", "no difference", "recording goes on"


def _floor() -> float:
    """The shelf's conviction floor (`discovery.min_conviction`)."""
    from core.config import settings
    return float(settings.DISCOVERY_MIN_CONVICTION)


def is_buy_dive(row, floor: float) -> bool:
    return (row.verdict.strip().upper() in BUY_VERDICTS
            and row.conviction is not None and row.conviction >= floor)


def group_of(row, floor: float) -> str:
    """The row's group; "" for none."""
    if row.lane == "dive":
        verdict = row.verdict.strip().upper()
        if not verdict or verdict == ABSTAINED:
            return ""
        return "buy_dives" if is_buy_dive(row, floor) else "rejected_dives"
    if row.lane == "screen":
        return "screen_only" if "not_dived" in row.triggers else ""
    if row.lane == "bare":
        return "bare_buys" if row.verdict.strip().upper() == "BUY" else ""
    return ""


def stats(values: list[float], min_n: int = MIN_N) -> dict:
    n = len(values)
    if not n:
        return {"n": 0, "mean_excess_pct": None, "median_excess_pct": None,
                "beat_pct": None, "judge": TOO_FEW}
    return {"n": n, "mean_excess_pct": round(sum(values) / n, 4),
            "median_excess_pct": round(statistics.median(values), 4),
            "beat_pct": round(sum(1 for v in values if v > 0) / n * 100.0, 2),
            "judge": TOO_FEW if n < min_n else ""}


def idea_block(rows: Iterable, horizons: Iterable[int], *, as_of: date | None = None,
               floor: float | None = None, min_n: int = MIN_N) -> dict:
    """{"horizons": {h: {group: stats, "by_graph": {graph: stats}}}, counts}.
    With `as_of`, only grades whose horizon ended on or before it. One value
    per (reference, horizon): the first row written."""
    floor = _floor() if floor is None else floor
    first: dict[tuple[str, int], object] = {}
    for r in rows:
        if r.lane not in ("dive", "screen", "bare"):
            continue
        if as_of is not None and r.graded_on > as_of.isoformat():
            continue
        first.setdefault((r.ref, int(r.horizon_td)), r)
    out: dict = {"horizons": {}, "floor": floor, "min_n": min_n}
    for h in horizons:
        at = [r for (ref, hh), r in first.items() if hh == h]
        values: dict[str, list[float]] = {g: [] for g in GROUPS}
        graphs: dict[str, list[float]] = {g: [] for g in GRAPHS}
        for r in at:
            g = group_of(r, floor)
            if g:
                values[g].append(float(r.excess_pct))
            if g == "buy_dives" and r.graph in GRAPHS:
                graphs[r.graph].append(float(r.excess_pct))
        block = {g: stats(values[g], min_n) for g in GROUPS}
        block["by_graph"] = {g: stats(graphs[g], min_n) for g in GRAPHS}
        dives = [r for r in at if r.lane == "dive"]
        block["verdict_not_recorded"] = sum(1 for r in dives if not r.verdict.strip())
        block["abstained"] = sum(1 for r in dives if r.verdict.strip().upper() == ABSTAINED)
        block["buy_dives_graph_unknown"] = sum(
            1 for r in dives if is_buy_dive(r, floor) and r.graph not in GRAPHS)
        block["screen_dived_unknown"] = sum(
            1 for r in at if r.lane == "screen" and "dived_unknown" in r.triggers)
        out["horizons"][str(h)] = block
    return out


def dive_coverage(dive_rows: Iterable[dict], graded: Iterable, horizons: Iterable[int], *,
                  today: date) -> dict:
    """At each horizon, how many recorded dives have reached it by `today`
    and how many of those are graded: the rest have no price yet, or never
    will (no bar on the entry session, a basis that cannot be established).
    The card's "a dive with no price is skipped and counted"."""
    from core.intelligence.rl.nse_calendar import trading_days_after
    have = {(r.ref, int(r.horizon_td)) for r in graded if r.lane == "dive"}
    out: dict[str, dict] = {}
    rows = list(dive_rows)
    for h in horizons:
        reached = 0
        done = 0
        for row in rows:
            try:
                day = date.fromisoformat(str(row["dive_date"]))
            except (KeyError, ValueError):
                continue
            if trading_days_after(day, h) > today:
                continue
            reached += 1
            done += (row["ref"], h) in have
        out[str(h)] = {"reached": reached, "graded": done, "not_graded": reached - done}
    return out


def call_coverage(calls: Iterable, graded: Iterable, horizons: Iterable[int], *, lane: str,
                  today: date) -> dict:
    """`dive_coverage` for the screen and bare lanes (FIX-049): at each
    horizon, how many of the lane's calls (idea_lanes.Call, one per
    reference) have reached it by `today` and how many of those are graded."""
    from core.intelligence.rl.nse_calendar import trading_days_after
    have = {(r.ref, int(r.horizon_td)) for r in graded if r.lane == lane}
    issued: dict[str, date] = {}
    for call in calls:
        issued.setdefault(call.ref, call.issued)
    out: dict[str, dict] = {}
    for h in horizons:
        reached = [ref for ref, day in issued.items() if trading_days_after(day, h) <= today]
        done = sum((ref, h) in have for ref in reached)
        out[str(h)] = {"reached": len(reached), "graded": done,
                       "not_graded": len(reached) - done}
    return out


LANE_NOUNS = (("screen", "screen candidates"), ("bare", "bare-model answers"))


def _part(label: str, s: dict) -> str:
    if not s["n"]:
        return f"{label}: none graded yet"
    text = (f"{label} {s['mean_excess_pct']:+.1f} points mean, median "
            f"{s['median_excess_pct']:+.1f}, {s['beat_pct']:.0f}% beat it (n {s['n']}")
    return text + (f", {s['judge']})" if s["judge"] else ")")


def horizon_text(block: dict, horizon: int) -> str:
    """One sentence for one horizon."""
    h = block["horizons"].get(str(horizon))
    if h is None:
        return f"At {horizon} sessions: not graded."
    parts = [_part(LABELS[g], h[g]) for g in GROUPS]
    graph = "; ".join(_part(LABELS[g], h["by_graph"][g]) for g in GRAPHS)
    text = (f"At {horizon} sessions, from the next session's open: " + "; ".join(parts)
            + f". BUY dives by graph: {graph}.")
    cover = (block.get("coverage") or {}).get(str(horizon))
    if cover and cover["not_graded"]:
        text += (f" {cover['not_graded']} of {cover['reached']} dives that reached it have "
                 "no grade (no price yet, or none to be had).")
    others = []
    for lane, noun in LANE_NOUNS:
        c = ((block.get("lane_coverage") or {}).get(lane) or {}).get(str(horizon))
        if c and c["not_graded"]:
            others.append(f"{c['not_graded']} of {c['reached']} {noun}")
    if others:
        text += " " + " and ".join(others) + " that reached it have no grade."
    return text


def idea_line(block: dict, horizon: int = LINE_HORIZON_TD) -> str:
    """The scorecard's one line (paper research, against the Nifty)."""
    h = block["horizons"].get(str(horizon))
    if h is None or not any(h[g]["n"] for g in GROUPS):
        return (f"No deep dive, screen candidate or bare-model answer has reached "
                f"{horizon} sessions yet (paper research, against the Nifty).")
    return ("Ideas against the Nifty (paper research). " + horizon_text(block, horizon))


# -- Does conviction predict? (PR-018) -----------------------------------------

def conviction_group(row) -> str:
    """The dive row's group in the conviction check; "" for none."""
    verdict = row.verdict.strip().upper()
    if row.lane != "dive" or row.conviction is None or not verdict or verdict == ABSTAINED:
        return ""
    if row.conviction < BUY_FROM:
        return "rejected"
    if verdict not in BUY_VERDICTS:
        return ""
    if row.conviction < MID_FROM:
        return LOW_GROUP
    return "buy_065" if row.conviction < TOP_FROM else TOP_GROUP


def _check_dives(rows: Iterable, as_of: date | None) -> list:
    """The dive rows graded at 30 sessions by `as_of`, one a dive: the first
    written."""
    first: dict[str, object] = {}
    for r in rows:
        if r.lane != "dive" or int(r.horizon_td) != CHECK_HORIZON_TD:
            continue
        if as_of is not None and r.graded_on > as_of.isoformat():
            continue
        first.setdefault(r.ref, r)
    return list(first.values())


def _by_group(dives: Iterable) -> dict[str, list]:
    groups: dict[str, list] = {g: [] for g in CHECK_GROUPS}
    for r in dives:
        group = conviction_group(r)
        if group:
            groups[group].append(r)
    return groups


def _group_stats(rows: list) -> dict:
    """`stats` of one group's excess, with how many stocks its dives are of."""
    return {**stats([float(r.excess_pct) for r in rows]),
            "stocks": len({r.symbol for r in rows})}


def _gap(top: dict, low: dict) -> float:
    """The top group's mean minus the 0.55 group's, from the two means as the
    line shows them (two places), so a reader's own subtraction gives the figure
    judged. Example: 4.30 against 2.30 is 2.00, though the floats differ by
    1.9999999999999996."""
    return round(round(top["mean_excess_pct"], 2) - round(low["mean_excess_pct"], 2), 2)


def conviction_table(rows: Iterable, *, as_of: date | None = None) -> dict:
    """Each group's figures over every dive graded at 30 sessions (by `as_of`
    when given). The audit report and the monthly scorecard line both read this."""
    dives = _check_dives(rows, as_of)
    groups = _by_group(dives)
    verdicts = [r.verdict.strip().upper() for r in dives]
    return {
        "horizon_td": CHECK_HORIZON_TD,
        "graded_dives": len(dives),
        "groups": {g: _group_stats(groups[g]) for g in CHECK_GROUPS},
        "not_buy_at_floor": sum(
            1 for r, v in zip(dives, verdicts)
            if v and v != ABSTAINED and v not in BUY_VERDICTS
            and r.conviction is not None and r.conviction >= BUY_FROM),
        "verdict_not_recorded": sum(1 for v in verdicts if not v),
        "abstained": sum(1 for v in verdicts if v == ABSTAINED),
    }


def stored_looks(scorecards: Iterable[dict], *, week_start: str
                 ) -> tuple[list[dict], set[str], str | None]:
    """From the stored scorecard rows: the looks of weeks before `week_start`,
    oldest first; the dives any other week's look has read, later weeks
    included, so a week built late still reads no dive twice; and the day an
    earlier week said the rule had passed, or None. A stored pass stays one,
    even when a week built late afterwards would break its run."""
    earlier: list[tuple[str, dict]] = []
    used: set[str] = set()
    passed: list[str] = []
    for row in scorecards:
        check = row.get("conviction_check") if isinstance(row, dict) else None
        if not isinstance(check, dict) or row.get("week_start") == week_start:
            continue
        before = str(row.get("week_start") or "") < week_start
        if before and check.get("passed_on"):
            passed.append(str(check["passed_on"]))
        look = check.get("look")
        if not isinstance(look, dict):
            continue
        used.update(str(ref) for ref in look.get("refs") or [])
        if before:
            earlier.append((str(row.get("week_start") or ""), look))
    return ([look for _, look in sorted(earlier, key=lambda pair: pair[0])], used,
            min(passed, default=None))


def _run_of_passes(looks: list[dict]) -> tuple[int, str | None]:
    """(passes in a row at the end, the day the run first reached the two the
    rule needs, or None)."""
    streak, passed_on = 0, None
    for look in looks:
        streak = streak + 1 if look.get("passed") else 0
        if streak >= LOOKS_IN_A_ROW and passed_on is None:
            passed_on = look.get("on")
    return streak, passed_on


def _long_run(dives: list, passed_on: str | None) -> dict | None:
    """The card's other ending: 300 dives graded, the rule not passed, and the
    gap over all of them under the margin (flat) or below zero (negative).
    None otherwise."""
    if passed_on or len(dives) < FLAT_AFTER_DIVES:
        return None
    groups = _by_group(dives)
    top, low = _group_stats(groups[TOP_GROUP]), _group_stats(groups[LOW_GROUP])
    if min(top["n"], low["n"]) < MIN_N:
        return {"state": "too_few", "gap_points": None}
    gap = _gap(top, low)
    if gap >= PREDICTS_MARGIN_POINTS:
        return None
    return {"state": "negative" if gap < 0 else "flat", "gap_points": gap}


def conviction_check(rows: Iterable, *, as_of: date, earlier: Iterable[dict] = (),
                     used: Iterable[str] = (), passed_before: str | None = None) -> dict:
    """The monthly check as of `as_of`: the table over every graded dive, this
    month's look when there is one (module docstring), and where the rule
    stands. `earlier`, `used` and `passed_before` come from the stored rows
    (`stored_looks`)."""
    rows = list(rows)
    used = set(used)
    dives = _check_dives(rows, as_of)
    fresh = [r for r in dives if r.ref not in used]
    groups = _by_group(fresh)
    counts = {"top": len(groups[TOP_GROUP]), "low": len(groups[LOW_GROUP])}
    look = None
    if min(counts.values()) >= MIN_N:
        top, low = _group_stats(groups[TOP_GROUP]), _group_stats(groups[LOW_GROUP])
        gap = _gap(top, low)
        look = {"on": as_of.isoformat(), "top": top, "low": low, "gap_points": gap,
                "passed": gap >= PREDICTS_MARGIN_POINTS,
                "refs": sorted(r.ref for r in fresh)}
    looks = [*earlier, *([look] if look else [])]
    streak, passed_on = _run_of_passes(looks)
    passed_on = min((d for d in (passed_before, passed_on) if d), default=None)
    last = looks[-1] if looks else None
    return {
        **conviction_table(rows, as_of=as_of),
        "margin_points": PREDICTS_MARGIN_POINTS,
        "look": look,
        "fresh": counts,
        "looks": len(looks),
        "last_look": ({"on": last.get("on"), "passed": bool(last.get("passed"))}
                      if last else None),
        "streak": streak,
        "passed_on": passed_on,
        "long_run": _long_run(dives, passed_on),
    }


def _counted(s: dict) -> str:
    """ "n 34, 12 stocks": how many dives, and of how many stocks."""
    stocks = s["stocks"]
    return f"n {s['n']}, {stocks} stock{'' if stocks == 1 else 's'}"


def _group_text(group: str, s: dict) -> str:
    if not s["n"]:
        return f"{CHECK_LABELS[group]}: none graded yet"
    text = f"{CHECK_LABELS[group]}: {s['mean_excess_pct']:+.2f} ({_counted(s)}"
    return text + (f", {s['judge']})" if s["judge"] else ")")


def table_text(table: dict) -> str:
    """The four groups in one or two sentences, every figure with its n."""
    text = (f"At {table['horizon_td']} sessions, mean excess over the Nifty in points "
            "(paper research): "
            + "; ".join(_group_text(g, table["groups"][g]) for g in CHECK_GROUPS) + ".")
    left_out = [(table["not_buy_at_floor"], "at 0.55 or more not rated a BUY"),
                (table["verdict_not_recorded"], "with no recorded verdict"),
                (table["abstained"], "with insufficient data")]
    if any(n for n, _ in left_out):
        text += " In no group: " + ", ".join(f"{n} {why}" for n, why in left_out if n) + "."
    return text


def _long_day(iso) -> str:
    try:
        d = date.fromisoformat(str(iso))
    except ValueError:
        return str(iso)
    return f"{d.day} {d.strftime('%b %Y')}"


def _look_status(check: dict) -> str:
    look, last = check.get("look"), check.get("last_look")
    if look:
        top, low = look["top"], look["low"]
        text = (f" This month's look: {top['mean_excess_pct']:+.2f} ({_counted(top)}) against "
                f"{low['mean_excess_pct']:+.2f} ({_counted(low)}), a gap of "
                f"{look['gap_points']:+.2f} points: "
                f"{'passed' if look['passed'] else 'not passed'}.")
        if look["passed"] and not check.get("passed_on"):
            text += (f" {check['streak']} of the {LOOKS_IN_A_ROW} passes in a row the "
                     "rule needs.")
        return text
    fresh = check["fresh"]
    text = (f" No look this month: it needs {MIN_N} BUY dives at 0.75 and above and {MIN_N} "
            f"at 0.55 to under 0.65 that no other look has read; there are {fresh['top']} "
            f"and {fresh['low']}.")
    if last:
        text += (f" The last look, on {_long_day(last['on'])}, "
                 f"{'passed' if last['passed'] else 'did not pass'}.")
    return text


def _long_run_text(check: dict) -> str:
    long_run = check.get("long_run")
    if not long_run:
        return ""
    n = check["graded_dives"]
    top, low = check["groups"][TOP_GROUP], check["groups"][LOW_GROUP]
    if long_run["state"] == "too_few":
        return (f" {n} dives are graded, but BUY at 0.75 and above has {top['n']} and BUY at "
                f"0.55 to under 0.65 has {low['n']}: too few to judge whether conviction "
                "predicts.")
    short = ("so higher conviction did worse" if long_run["state"] == "negative" else
             f"short of the {PREDICTS_MARGIN_POINTS:g} the rule asks")
    text = (f" {n} dives are graded. Over all of them, BUY at 0.75 and above (n {top['n']}) "
            f"against BUY at 0.55 to under 0.65 (n {low['n']}) shows a gap of "
            f"{long_run['gap_points']:+.2f} points, {short}")
    if check.get("streak"):
        return text + (". The latest look passed, so there is no conclusion until the next "
                       "look.")
    return text + (": conviction is not shown to predict returns. For you to choose: an "
                   "independent challenge to every BUY, two runs that must agree, or a "
                   "better model.")


def conviction_line(check: dict) -> str:
    """The monthly scorecard line: the table, the rule, and where it stands."""
    text = (table_text(check)
            + f" Rule: conviction predicts when BUY at 0.75 and above beats BUY at 0.55 to "
              f"under 0.65 by {check['margin_points']:g} points or more, {MIN_N} or more "
              f"dives in each, at {LOOKS_IN_A_ROW} monthly looks in a row; each look reads "
              "only dives no other look has read.")
    text += _look_status(check)
    if check.get("passed_on"):
        text += (f" The rule passed on {_long_day(check['passed_on'])}: by this rule, "
                 "conviction predicts returns. Sizing buys by conviction is now yours to "
                 "decide; nothing changes until you do.")
        last = check.get("last_look")
        if last and not last["passed"]:
            text += f" The latest look, on {_long_day(last['on'])}, did not pass."
    return text + _long_run_text(check)


# -- Do the second search's excerpts help? (PR-044) ------------------------------

def _tagged(row, prefix: str) -> str:
    """The value of the row's `prefix:` trigger; "" when it has none."""
    return next((t[len(prefix) + 1:] for t in row.triggers if t.startswith(f"{prefix}:")), "")


def _graded_day(row) -> str:
    """The IST day the grade was written: `graded_at`, else `graded_on`."""
    from core.intelligence.rl.nse_calendar import IST
    try:
        at = datetime.fromisoformat(str(row.graded_at).replace("Z", "+00:00"))
    except ValueError:
        return str(row.graded_on)
    return (at if at.tzinfo is None else at.astimezone(IST)).date().isoformat()


def _search_cells(rows: Iterable, first_marked: str) -> tuple[dict[tuple[str, str], list], int]:
    """({(side, group): rows}, the dives that were to read and could not)."""
    cells: dict[tuple[str, str], list] = {
        (side, group): [] for side in SEARCH_SIDES for group in ("buy_dives", "rejected_dives")}
    not_read = 0
    for r in rows:
        mark = _tagged(r, "search")
        if mark.endswith(":failed"):
            not_read += 1
            continue
        if mark:
            side = "control" if mark == "control" else "read"
        elif not first_marked or r.issued_on < first_marked:
            side = "before"
        else:
            continue
        group = group_of(r, BUY_FROM)
        if group:
            cells[(side, group)].append(r)
    return cells, not_read


def _search_side(cells: dict, side: str) -> dict:
    """One side: its two groups, the gap between them and the models seen."""
    groups = {g: cells[(side, g)] for g in ("buy_dives", "rejected_dives")}
    out: dict = {g: _group_stats(rows) for g, rows in groups.items()}
    out["gap_points"] = (_gap(out["buy_dives"], out["rejected_dives"])
                         if all(groups.values()) else None)
    out["models"] = sorted({m for rows in groups.values() for r in rows
                            if (m := _tagged(r, "model"))})
    return out


def _search_reading(rows: list, first_marked: str) -> dict:
    """The rule's one reading over the grades at 30 sessions (module
    docstring): {answer, on, cells, over_control_points}."""
    def counts(cells: dict) -> dict[str, int]:
        return {f"{side}_{group.split('_')[0]}": len(cells[(side, group)])
                for side, group in SEARCH_CELLS}

    by_day = sorted(rows, key=_graded_day)
    cells, _ = _search_cells(by_day, first_marked)
    if min(counts(cells).values()) < MIN_N:
        return {"answer": TOO_FEW, "on": None, "cells": counts(cells), "over_control_points": None}
    # The day the slowest of the four cells reached 30.
    on = max(_graded_day(cells[cell][MIN_N - 1]) for cell in SEARCH_CELLS)
    cells, _ = _search_cells([r for r in by_day if _graded_day(r) <= on], first_marked)
    over = round(_search_side(cells, "read")["gap_points"]
                 - _search_side(cells, "control")["gap_points"], 2)
    return {"answer": HELPS if over >= SEARCH_MARGIN_POINTS else NO_BENEFIT, "on": on,
            "cells": counts(cells), "over_control_points": over}


def second_search_table(rows: Iterable, horizons: Iterable[int]) -> dict:
    """{"horizons": {h: {before, read, control: {buy_dives, rejected_dives,
    gap_points, models}, not_read}}, "reading": the rule's, "margin_points"}.
    One grade a dive and horizon: the first written."""
    first: dict[tuple[str, int], object] = {}
    for r in rows:
        if r.lane == "dive":
            first.setdefault((r.ref, int(r.horizon_td)), r)
    first_marked = min((r.issued_on for r in first.values() if _tagged(r, "search")), default="")
    at = {h: [r for (_, hh), r in first.items() if hh == h]
          for h in {*horizons, CHECK_HORIZON_TD}}
    out: dict = {"horizons": {}, "margin_points": SEARCH_MARGIN_POINTS,
                 "reading": _search_reading(at[CHECK_HORIZON_TD], first_marked)}
    for h in horizons:
        cells, not_read = _search_cells(at[h], first_marked)
        out["horizons"][str(h)] = {**{side: _search_side(cells, side) for side in SEARCH_SIDES},
                                   "not_read": not_read}
    return out


def _side_text(side: str, s: dict) -> str:
    buy, rejected = s["buy_dives"], s["rejected_dives"]
    if not buy["n"] and not rejected["n"]:
        return f"{SEARCH_LABELS[side]}: none graded yet"
    gap = "no gap yet" if s["gap_points"] is None else f"{s['gap_points']:+.2f}"
    parts = [f"{noun} n {g['n']}" + (f" at {g['mean_excess_pct']:+.2f}" if g["n"] else "")
             for noun, g in (("BUY", buy), ("rejected", rejected))]
    return (f"{SEARCH_LABELS[side]}: {gap} ({', '.join(parts)}; "
            f"model {', '.join(s['models']) or 'not recorded'})")


def second_search_text(table: dict) -> str:
    """The audit report's line: each side's gap at 30 sessions with its counts
    and models, and where the rule stands."""
    at = table["horizons"].get(str(CHECK_HORIZON_TD))
    if at is None:
        return f"Second search: not graded at {CHECK_HORIZON_TD} sessions."
    if not any(at[side][g]["n"] for side, g in SEARCH_CELLS):
        return (f"Second search: no dive of either half has reached {CHECK_HORIZON_TD} sessions, "
                "none graded yet (paper research).")
    reading = table["reading"]
    text = (f"Second search. At {CHECK_HORIZON_TD} sessions, BUY dives less rejected dives, "
            "excess over the Nifty in points (paper research): "
            + "; ".join(_side_text(side, at[side]) for side in SEARCH_SIDES) + ".")
    if at["not_read"]:
        text += f" {at['not_read']} more were to read and could not."
    rule = (f" Rule: the excerpts help when the gap of the dives that read is "
            f"{table['margin_points']:g} points or more over the control's, {MIN_N} or more in "
            "each of the four groups, read once.")
    if reading["answer"] == TOO_FEW:
        return text + rule + f" Now: {TOO_FEW}."
    return (text + rule + f" Read on {_long_day(reading['on'])}: {reading['answer']} "
            f"({reading['over_control_points']:+.2f} points over the control).")


# -- Did the challenged ideas do worse? (PR-024) ----------------------------------

def _challenge_sides(rows: Iterable, answers: dict[str, dict]) -> dict[str, list]:
    """The graded dives of each side; one without an answer is on neither."""
    sides: dict[str, list] = {side: [] for side in CHALLENGE_SIDES}
    for r in rows:
        answer = answers.get(r.ref)
        if answer is not None and answer.get("challenged") is not None:
            sides["challenged" if answer["challenged"] else "stood"].append(r)
    return sides


def _challenge_reading(rows: list, answers: dict[str, dict]) -> dict:
    """The rule's answer over the grades at 30 sessions (module docstring):
    {answer, on, under_points, looks: [{on, challenged, stood, under_points}]}."""
    sides = _challenge_sides(sorted(rows, key=_graded_day), answers)
    out: dict = {"answer": TOO_FEW, "on": None, "under_points": None, "looks": []}
    for need in (MIN_N, CHALLENGE_LAST_LOOK):
        if len(sides["challenged"]) < need or len(sides["stood"]) < MIN_N:
            break
        # The day the slower of the two sides had what this look needs.
        on = max(_graded_day(sides["challenged"][need - 1]),
                 _graded_day(sides["stood"][MIN_N - 1]))
        then = {side: _group_stats([r for r in found if _graded_day(r) <= on])
                for side, found in sides.items()}
        under = _gap(then["stood"], then["challenged"])
        out["looks"].append({"on": on, "challenged": then["challenged"]["n"],
                             "stood": then["stood"]["n"], "under_points": under})
        out.update(on=on, under_points=under)
        if under >= CHALLENGE_MARGIN_POINTS:
            out["answer"] = WORSE
            break
        out["answer"] = NO_DIFFERENCE if need == CHALLENGE_LAST_LOOK else GOES_ON
    return out


def challenge_table(rows: Iterable, challenges: Iterable[dict],
                    horizons: Iterable[int]) -> dict:
    """{"horizons": {h: {challenged, stood: stats with stocks and both mean
    convictions, no_answer, under_points}}, "reading": the rule's,
    "margin_points"}. One grade a dive and horizon, one answer a dive: the
    first written of each."""
    answers: dict[str, dict] = {}
    for c in challenges:
        if c.get("dive_ref"):
            answers.setdefault(str(c["dive_ref"]), c)
    first: dict[tuple[str, int], object] = {}
    for r in rows:
        if r.lane == "dive" and r.ref in answers:
            first.setdefault((r.ref, int(r.horizon_td)), r)
    at = {h: [r for (_, hh), r in first.items() if hh == h]
          for h in {*horizons, CHECK_HORIZON_TD}}

    def mean(found: list, field: str) -> float | None:
        values = [float(answers[r.ref][field]) for r in found]
        return round(sum(values) / len(values), 4) if values else None

    out: dict = {"horizons": {}, "margin_points": CHALLENGE_MARGIN_POINTS,
                 "reading": _challenge_reading(at[CHECK_HORIZON_TD], answers)}
    for h in horizons:
        sides = _challenge_sides(at[h], answers)
        block: dict = {side: {**_group_stats(found),
                              "mean_conviction": mean(found, "conviction"),
                              "mean_challenged_conviction": mean(found, "challenged_conviction")}
                       for side, found in sides.items()}
        block["no_answer"] = len(at[h]) - sum(map(len, sides.values()))
        block["under_points"] = (_gap(block["stood"], block["challenged"])
                                 if all(sides.values()) else None)
        out["horizons"][str(h)] = block
    return out


def _challenge_side_text(side: str, s: dict) -> str:
    if not s["n"]:
        return f"{side}: none graded yet"
    lowered = (f", lowered to {s['mean_challenged_conviction']:.2f}"
               if side == "challenged" else "")
    return (f"{side}: {s['mean_excess_pct']:+.2f} ({_counted(s)}, mean conviction "
            f"{s['mean_conviction']:.2f}{lowered})")


def challenge_text(table: dict) -> str:
    """The audit report's line: both sides at 30 sessions with their counts and
    convictions, and where the rule stands."""
    at = table["horizons"].get(str(CHECK_HORIZON_TD))
    if at is None:
        return f"Challenge to BUY dives: not graded at {CHECK_HORIZON_TD} sessions."
    if not any(at[side]["n"] for side in CHALLENGE_SIDES):
        return (f"Challenge to BUY dives: no challenged dive has reached {CHECK_HORIZON_TD} "
                "sessions, none graded yet (paper research, nothing acts on it).")
    text = (f"Challenge to BUY dives (paper research, nothing acts on it). At "
            f"{CHECK_HORIZON_TD} sessions, mean excess over the Nifty in points: "
            + "; ".join(_challenge_side_text(side, at[side]) for side in CHALLENGE_SIDES) + ".")
    if at["no_answer"]:
        text += f" {at['no_answer']} more had no answer from the challenger."
    text += (f" Rule: the challenged did worse when their mean is {table['margin_points']:g} "
             f"points or more under the rest, read when both hold {MIN_N} and once more when "
             f"the challenged hold {CHALLENGE_LAST_LOOK}.")
    reading = table["reading"]
    if reading["answer"] == TOO_FEW:
        return text + f" Now: {TOO_FEW}."
    return (text + f" Read on {_long_day(reading['on'])}: {reading['answer']} "
            f"({reading['under_points']:+.2f} points under the rest).")
