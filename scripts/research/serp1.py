"""
scripts/research/serp1.py - SERP-1: read-only research searches that use Serper credits
which lapse about 12 Dec 2026 (owner, 9 Dec 2026; CLAUDE.md section 9).

It SPENDS Serper credits (no model calls) and runs on production, where
SERPER_API_KEY lives. It imports no product module, opens nothing for writing
except its own output folder, and touches no store:

    railway ssh "echo $(base64 -w0 scripts/research/serp1.py) | base64 -d > /tmp/serp1.py"
    railway ssh "cd /app && python -B /tmp/serp1.py --plan"           # counts only
    railway ssh "cd /app && python -B /tmp/serp1.py --limit 6 --out /tmp/serp1_trial"
    railway ssh "cd /app && nohup setsid python -B /tmp/serp1.py --out /tmp/serp1 &"

Two datasets (raw answers, one JSON line each, in `<out>/results.jsonl`):

(a) **news**: for every stock held, sold or shelved since 1 Sep 2026 (the
    ledger's BUY and SELL symbols from that day, plus the managed tickers), two
    news searches per calendar week from Mon 1 Jun 2026 to today, each limited
    to that week by Google's custom date range (`tbs`). Labels for the events
    role and for the attribution study.
(b) **ipo**: for every issue in the IPO signal ledger (its symbols), two web
    searches limited to a window of 7 days around the issue's open and close:
    GMP, and subscription. Snippets for B-168's missing issues.

**Budget rules** (the owner's): at most `--cap` searches (default 5,000) in
all; production's own searches keep priority, so it stops when the account's
balance (GET /account, read every 100 searches, costs no credit) falls below
`--floor` (default 6,000). It stops at once on credit, auth or rate-limit
errors (402, 403, 429) and after 10 failures in a row. The output is
resumable: a search already in `results.jsonl` is not sent again.
At most `--workers` threads (default 4).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

sys.dont_write_bytecode = True

DATA = os.environ.get("SERP1_DATA", "/app/data")
URL_NEWS = "https://google.serper.dev/news"
URL_SEARCH = "https://google.serper.dev/search"
URL_ACCOUNT = "https://google.serper.dev/account"
SINCE_TRADES = "2026-09-01"
NEWS_FROM = date(2026, 6, 1)
STOP_STATUSES = (402, 403, 429)
IPO_PAD_DAYS = 7


def week_windows(start: date, end: date) -> list[tuple[date, date]]:
    """Monday-to-Sunday weeks from the week holding `start` up to `end`;
    the last window is cut at `end`."""
    first = start - timedelta(days=start.weekday())
    out = []
    d = first
    while d <= end:
        out.append((max(d, start), min(d + timedelta(days=6), end)))
        d += timedelta(days=7)
    return out


def tbs_range(a: date, b: date) -> str:
    """Google's custom date range, M/D/YYYY (the form the web UI sends)."""
    return f"cdr:1,cd_min:{a.month}/{a.day}/{a.year},cd_max:{b.month}/{b.day}/{b.year}"


def news_queries(sym: str, name: str) -> list[tuple[str, str]]:
    return [
        ("a", f'{name} {sym}'),
        ("b", f'{name} results OR order OR stake OR rating OR target OR probe'),
    ]


def load_stocks(data: str = DATA, since: str = SINCE_TRADES) -> dict[str, str]:
    """{NSE symbol: name} for the ledger's BUY and SELL symbols from `since`
    plus every managed ticker. Index funds are left out (no company news)."""
    names: dict[str, str] = {}
    try:
        for r in json.load(open(os.path.join(data, "managed_tickers.json"))):
            names[r["sym"]] = r.get("name") or r["sym"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        company = json.load(open(os.path.join(data, "company_names.json")))
    except (OSError, ValueError):
        company = {}
    path = os.path.join(data, "portfolio", "primary", "transactions.jsonl")
    for line in open(path):
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("side") in ("BUY", "SELL") and str(r.get("date"))[:10] >= since:
            sym = r["symbol"]
            names.setdefault(sym, (company.get(sym) if isinstance(company, dict) else None) or sym)
    names.pop("NIFTYBEES", None)
    return dict(sorted(names.items()))


def load_ipos(data: str = DATA) -> list[dict]:
    """One entry per issue symbol in the signal ledger: its open and close."""
    seen: dict[str, dict] = {}
    for line in open(os.path.join(data, "ipo", "ipo_signals.jsonl")):
        if not line.strip():
            continue
        r = json.loads(line)
        sym, a, b = r.get("symbol"), r.get("issue_start"), r.get("issue_end")
        if not sym or not a or not b:
            continue
        cur = seen.get(sym)
        if cur is None or (a, b) < (cur["start"], cur["end"]):
            seen[sym] = {"sym": sym, "start": a, "end": b}
    return sorted(seen.values(), key=lambda x: (x["start"], x["sym"]))


def build_plan(stocks: dict[str, str], ipos: list[dict], today: date) -> list[dict]:
    plan = []
    for a, b in week_windows(NEWS_FROM, today):
        for sym, name in stocks.items():
            for tag, q in news_queries(sym, name):
                plan.append({"key": f"news|{sym}|{a}|{tag}", "kind": "news", "sym": sym,
                             "q": q, "tbs": tbs_range(a, b), "url": URL_NEWS,
                             "week_start": str(a), "week_end": str(b)})
    for it in ipos:
        s = date.fromisoformat(it["start"]) - timedelta(days=IPO_PAD_DAYS)
        e = min(date.fromisoformat(it["end"]) + timedelta(days=IPO_PAD_DAYS), today)
        for tag, q in (("gmp", f'{it["sym"]} IPO GMP grey market premium'),
                       ("sub", f'{it["sym"]} IPO subscription status QIB retail')):
            plan.append({"key": f"ipo|{it['sym']}|{tag}", "kind": "ipo", "sym": it["sym"],
                         "q": q, "tbs": tbs_range(s, e), "url": URL_SEARCH,
                         "issue_start": it["start"], "issue_end": it["end"]})
    return plan


def read_balance(key: str, timeout: float = 15.0) -> int | None:
    req = urllib.request.Request(URL_ACCOUNT, headers={"X-API-KEY": key})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return int(json.loads(r.read())["balance"])
    except (urllib.error.URLError, OSError, ValueError, KeyError, TypeError):
        return None


class Runner:
    def __init__(self, key: str, out: str, cap: int, floor: int, workers: int):
        self.key, self.out, self.cap, self.floor, self.workers = key, out, cap, floor, workers
        self.lock = threading.Lock()
        self.sent = 0
        self.fails_in_row = 0
        self.stop_reason: str | None = None
        self.fh = None

    def _post(self, item: dict) -> dict:
        body = {"q": item["q"], "gl": "in", "hl": "en", "num": 10, "tbs": item["tbs"]}
        req = urllib.request.Request(
            item["url"], data=json.dumps(body).encode(),
            headers={"X-API-KEY": self.key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return {"status": r.status, "body": json.loads(r.read())}
        except urllib.error.HTTPError as e:
            return {"status": e.code, "body": None}
        except (urllib.error.URLError, OSError, ValueError):
            return {"status": 0, "body": None}

    def one(self, item: dict) -> None:
        with self.lock:
            if self.stop_reason or self.sent >= self.cap:
                return
            self.sent += 1
            n = self.sent
        if n % 100 == 1:
            bal = read_balance(self.key)
            with self.lock:
                if bal is not None and bal < self.floor:
                    self.stop_reason = f"balance {bal} below floor {self.floor}"
                    return
        ans = self._post(item)
        body = ans["body"] or {}
        rows = body.get("news") if item["kind"] == "news" else body.get("organic")
        rec = {k: v for k, v in item.items() if k != "url"}
        rec.update({"status": ans["status"], "n": len(rows or []), "results": rows or [],
                    "credits": body.get("credits"),
                    "fetched_at": datetime.now().isoformat(timespec="seconds")})
        with self.lock:
            self.fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            self.fh.flush()
            if ans["status"] in STOP_STATUSES:
                self.stop_reason = f"HTTP {ans['status']} on {item['key']}"
            self.fails_in_row = 0 if ans["status"] == 200 else self.fails_in_row + 1
            if self.fails_in_row >= 10:
                self.stop_reason = "10 failures in a row"

    def run(self, plan: list[dict]) -> None:
        os.makedirs(self.out, exist_ok=True)
        path = os.path.join(self.out, "results.jsonl")
        done = set()
        if os.path.exists(path):
            for line in open(path):
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if r.get("status") == 200:
                    done.add(r["key"])
        todo = [p for p in plan if p["key"] not in done]
        self.fh = open(path, "a", encoding="utf-8")
        with ThreadPoolExecutor(max_workers=self.workers) as ex:
            list(ex.map(self.one, todo))
        self.fh.close()
        print(json.dumps({"planned": len(plan), "already_done": len(done),
                          "sent": self.sent, "stop_reason": self.stop_reason}), flush=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/serp1")
    ap.add_argument("--cap", type=int, default=5000)
    ap.add_argument("--floor", type=int, default=6000)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0, help="send only the first N planned searches")
    ap.add_argument("--plan", action="store_true", help="print counts, send nothing")
    a = ap.parse_args(argv)
    a.workers = max(1, min(a.workers, 8))
    stocks, ipos = load_stocks(), load_ipos()
    plan = build_plan(stocks, ipos, date.today())
    if a.limit:
        # a spread across the plan, not only the first stock
        step = max(1, len(plan) // a.limit)
        plan = plan[::step][:a.limit]
    kinds = {k: sum(1 for p in plan if p["kind"] == k) for k in ("news", "ipo")}
    print(json.dumps({"stocks": len(stocks), "ipos": len(ipos), "planned": len(plan), **kinds}),
          flush=True)
    if a.plan:
        return 0
    key = os.environ.get("SERPER_API_KEY", "")
    if not key:
        print("no SERPER_API_KEY", file=sys.stderr)
        return 2
    bal = read_balance(key)
    print(json.dumps({"balance_before": bal}), flush=True)
    if bal is None or bal < a.floor:
        print("balance unreadable or below the floor: nothing sent", file=sys.stderr)
        return 3
    r = Runner(key, a.out, min(a.cap, len(plan)), a.floor, a.workers)
    r.run(plan)
    print(json.dumps({"balance_after": read_balance(key)}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
