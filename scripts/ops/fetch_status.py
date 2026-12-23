"""Ask production whether it is healthy (SA-041): GET /ops/status, read-only.

    OPS_BASE_URL    the app's address, e.g. https://example.up.railway.app
    OPS_READ_TOKEN  the read-only token (the same value as the app's variable)

    python scripts/ops/fetch_status.py                  a summary
    python scripts/ops/fetch_status.py --json           the whole report
    python scripts/ops/fetch_status.py --watch-report   add the Sunday watch report

Exit code: 0 GREEN, 1 AMBER, 2 RED, 3 no answer (no network, a refused token, a
wrong address or argument, an answer that is not a status report). 3 says
nothing about production's health.

Only the standard library is used, so any Python 3.11 or later runs it. The
token goes to OPS_BASE_URL's host only: a redirect is refused, not followed, and
plain http is accepted only for this machine. It is never printed; of an error,
only the kind is.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from typing import NoReturn
from urllib.parse import urlsplit

EXIT = {"GREEN": 0, "AMBER": 1, "RED": 2}
NO_ANSWER = 3
MAX_BYTES = 2_000_000
_LOCAL = {"localhost", "127.0.0.1", "::1"}


class NoAnswer(Exception):
    """Why there is no status report, in words that hold no secret."""


class _Parser(argparse.ArgumentParser):
    """argparse leaves with 2, which here means RED, and repeats what was typed."""

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        raise NoAnswer("an argument was not understood")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None                    # the 3xx answer is then raised as an HTTPError


def _address(base: str) -> str:
    try:
        parts = urlsplit(base)
        host = parts.hostname
    except ValueError:
        host = None
    if not host or parts.username or parts.password or parts.query or parts.fragment:
        raise NoAnswer("OPS_BASE_URL is not a plain address like https://host")
    if parts.scheme != "https" and not (parts.scheme == "http" and host in _LOCAL):
        raise NoAnswer("OPS_BASE_URL must start with https://")
    return base.rstrip("/") + "/ops/status"


def fetch(base: str, token: str, *, timeout: float, watch_report: bool = False) -> dict:
    """The report. Raises NoAnswer."""
    url = _address(base) + ("?watch_report=true" if watch_report else "")
    handlers: list = [_NoRedirect]
    if url.lower().startswith("http:"):     # this machine: never through a proxy, which would read it
        handlers.append(urllib.request.ProxyHandler({}))
    request = urllib.request.Request(url, headers={"X-Ops-Token": token,
                                                   "Accept": "application/json"})
    try:
        with urllib.request.build_opener(*handlers).open(request, timeout=timeout) as answer:
            body = answer.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as exc:
        why = {401: "the token was refused, or the app has none set",
               404: "the status page is switched off, or this is not the app",
               429: "too many reads; wait a minute"}.get(exc.code, "")
        raise NoAnswer(f"HTTP {exc.code}" + (f": {why}" if why else "")) from None
    except Exception as exc:
        reason = getattr(exc, "reason", None)
        kind = type(reason if isinstance(reason, BaseException) else exc).__name__
        raise NoAnswer(f"the app could not be reached ({kind})") from None
    try:
        report = json.loads(body) if len(body) <= MAX_BYTES else None
    except ValueError:
        report = None
    if not isinstance(report, dict) or report.get("schema") != 1 or report.get("verdict") not in EXIT:
        raise NoAnswer("the answer is not a status report this version reads")
    return report


def _when(stamp: str | None) -> str:
    return f"{stamp[5:10]} {stamp[11:16]}" if stamp else "never"


def _section(value: object, text) -> str:
    """A section's line; a section that is off or unreadable says that word."""
    if isinstance(value, dict) and set(value) == {"state"}:
        value = value["state"]
    return value if isinstance(value, str) else text(value)


def _jobs(rows: list[dict]) -> str:
    critical = [r for r in rows if r["critical"]]
    fine = sum(r["state"] in ("ok", "skipped") for r in critical)
    last = max((r for r in rows if r["started"]), key=lambda r: r["started"], default=None)
    return f"{fine} of {len(critical)} critical jobs are up to date" + (
        f"; last run {last['id']} {_when(last['started'])} {last['result']}" if last else "")


def _background(value: dict) -> str:
    running = f"; now: {', '.join(value['running'])}" if value["running"] else ""
    return f"scheduler {value['state']} since {_when(value['since'])}{running}"


def _freshness(value: dict) -> str:
    ipo = value["ipo"]
    issues = _section(ipo, lambda i: ", ".join(
        f"{o['symbol']} {_when(o['captured'])}" for o in i["open"]) or "none open")
    return (f"prices {value['eod_prices']['newest']} · brief {value['morning_brief']['newest']}"
            f" · IPO captures: {issues}")


def _budgets(value: dict) -> str:
    def balance(b: dict) -> str:
        if b["remaining"] is None:
            return f"{b['provider']} unknown"
        days = f" (~{b['days_left']:g} days)" if b["days_left"] is not None else ""
        return f"{b['provider']} {b['remaining']:,} {b['unit']}{days}"
    parts = [_section(value["balances"], lambda rows: " · ".join(map(balance, rows))),
             _section(value["searches"], lambda rows: " · ".join(
                 f"{r['provider']} {r['calls']:,} of {r['budget']:,} searches" for r in rows))]
    return " · ".join(p for p in parts if p)


def summary(report: dict) -> str:
    """The report in a few lines, the faults last and whole."""
    deploy = report["deploy"]
    lines = [f"StockAgent status, {_when(report['generated_at'])} IST, deploy "
             f"{(deploy['id'] or 'unknown')[:8]} @ {(deploy['commit'] or 'unknown')[:8]}: "
             f"{report['verdict']}"]
    parts = {
        "jobs": _section(report["jobs"], _jobs),
        # An app deployed before SA-029 does not say who runs the jobs.
        "owner": _section(report.get("background", "not said"), _background),
        "sources": _section(report["sources"], lambda s: " · ".join(
            f"{r['source']} {r['today_ok']}/{r['today_calls']}"
            for r in s["sources"] if r["today_calls"]) or "none called yet today"),
        "warnings": _section(report["new_warnings"],
                             lambda w: f"{w['kinds']} new kinds in {w['hours']:g} h"),
        "fresh": _section(report["freshness"], _freshness),
        "budget": _section(report["budgets"], _budgets),
        "alerts": _section(report["alerts"], lambda rows: ", ".join(
            r["id"] + (" (standing)" if r["standing"] else "") for r in rows) or "none open"),
    }
    lines += [f"  {name:<9}{text}" for name, text in parts.items()]
    lines += [f"  {r['level']:<7}{r['line']}" for r in report["reasons"]]
    watches = report.get("watch_report")
    if isinstance(watches, dict) and "watches" in watches:
        lines += [f"  watches  {watches['headline']} ({_when(watches['generated_at'])})"]
        lines += [f"    {w['line']}" for w in watches["watches"]]
    return "\n".join(lines)


def _run(argv: list[str] | None) -> int:
    parser = _Parser(description="Is production healthy? Exit 0 GREEN, 1 AMBER, 2 RED, "
                                 "3 no answer.")
    parser.add_argument("--json", action="store_true", help="print the whole report")
    parser.add_argument("--watch-report", action="store_true",
                        help="add the Sunday production watch report")
    parser.add_argument("--timeout", type=float, default=20.0, help="seconds to wait (20)")
    args = parser.parse_args(argv)
    base = os.environ.get("OPS_BASE_URL", "").strip()
    token = os.environ.get("OPS_READ_TOKEN", "").strip()
    if not base or not token:
        raise NoAnswer("set OPS_BASE_URL and OPS_READ_TOKEN first")
    report = fetch(base, token, timeout=args.timeout, watch_report=args.watch_report)
    text = json.dumps(report, indent=2) if args.json else summary(report)
    print(text.replace(token, "[token]"))      # should an answer ever repeat it
    return EXIT[report["verdict"]]


def main(argv: list[str] | None = None) -> int:
    """Python itself leaves with 1 on an error, which here means AMBER, and its
    traceback could hold the request: every failure ends here as 3."""
    try:
        return _run(argv)
    except NoAnswer as exc:
        print(f"no answer: {exc}", file=sys.stderr)
    except KeyboardInterrupt:
        print("no answer: stopped", file=sys.stderr)
    except Exception as exc:
        print(f"no answer: {type(exc).__name__}", file=sys.stderr)
    return NO_ANSWER


if __name__ == "__main__":
    sys.exit(main())
